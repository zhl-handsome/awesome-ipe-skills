"""VPEg WiKi（内网月报站，http://172.16.1.34）的最小 HTTP 客户端。

协议要点，改动前先读 references/vpeg-internals.md：

- 本站是 Express 应用，UTF-8，页面带 Django 风格的模板，没有 JSON API；
- 「本地登录」对普通账号已关闭，必须走统一身份认证
  （https://172.16.1.34/api/auth/login 收 JSON，再用票换本站会话）；
- 会话靠两个 cookie：认证站 sid（Secure，只走 https）换 ticket，
  ticket 换本站 connect.sid（走 http）；
- 表单一律 application/x-www-form-urlencoded + UTF-8，中文走 percent-encode；
- 文档用标题当 slug，中文标题就是中文路径。
"""

from __future__ import annotations

import html
import http.cookiejar
import json
import mimetypes
import os
import re
import ssl
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid

DEFAULT_WIKI = "http://172.16.1.34"
DEFAULT_SSO = "https://172.16.1.34"
UA = "Mozilla/5.0 (vpeg-wiki-summary)"


def load_profiles(env_path: str | None = None) -> dict[str, dict]:
    """读 .vpeg.env，返回 {账号名: {"user", "password"}}。

    文件里两种写法都认：不带方括号的 VPEG_USER/VPEG_PASSWORD 算 default 账号；
    `[zhanghaolei20]` 这种块，块名就是用户名，里面写 password= 即可。
    已存在的环境变量优先于文件。
    """
    path = env_path or os.environ.get("VPEG_ENV") or ".vpeg.env"
    profiles: dict[str, dict] = {}
    current: str | None = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    current = line[1:-1].strip()
                    profiles.setdefault(current, {})
                    continue
                if "=" not in line:
                    continue
                key, value = (part.strip() for part in line.split("=", 1))
                if current is None:
                    os.environ.setdefault(key, value)
                    continue
                if key.lower() in ("user", "username"):
                    profiles[current]["user"] = value
                elif key.lower() == "password":
                    profiles[current]["password"] = value
                else:  # 块里也能放 VPEG_WIKI 这类全局项
                    os.environ.setdefault(key, value)
    if os.environ.get("VPEG_USER"):
        default = profiles.setdefault("default", {})
        default["user"] = os.environ["VPEG_USER"]
        default["password"] = os.environ.get("VPEG_PASSWORD",
                                             default.get("password", ""))
    return profiles


class VpegError(RuntimeError):
    """登录、读取或提交失败。"""


def session_file(profile: str) -> str:
    """每个账号一个 cookie 缓存文件，下次直接复用会话。"""
    folder = os.path.join(tempfile.gettempdir(), "vpeg-sessions")
    os.makedirs(folder, exist_ok=True)
    safe = re.sub(r"[^0-9A-Za-z_.-]", "_", profile)
    return os.path.join(folder, safe + ".lwp")


def _clean(fragment: str) -> str:
    """去标签、解实体、压空白。"""
    text = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _html_to_text(page: str) -> str:
    """把预览页的 HTML 压成可读文本（块级标签换行，行内标签吞掉）。"""
    text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", page)
    text = re.sub(r"</(?:p|div|li|h[1-6]|tr|pre|blockquote)>|<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip()
             for line in html.unescape(text).splitlines()]
    return "\n".join(line for line in lines if line)


class Vpeg:
    def __init__(self, wiki: str | None = None, sso: str | None = None,
                 user: str | None = None, password: str | None = None,
                 profile: str | None = None, timeout: int = 60) -> None:
        self.profiles = load_profiles()
        self.wiki = (wiki or os.environ.get("VPEG_WIKI") or DEFAULT_WIKI).rstrip("/")
        self.sso = (sso or os.environ.get("VPEG_SSO") or DEFAULT_SSO).rstrip("/")
        self.profile = profile or os.environ.get("VPEG_PROFILE") or self.default_profile()
        creds = self.profiles.get(self.profile) or {}
        if profile and not creds:
            known = "、".join(sorted(self.profiles)) or "（一个都没配）"
            raise VpegError(f"没有这个账号：{profile}；已配置的有：{known}")
        self.user = user or creds.get("user") or self.profile
        self.password = password or creds.get("password")
        self.timeout = timeout
        self.jar = http.cookiejar.LWPCookieJar(session_file(self.profile))
        if os.path.exists(session_file(self.profile)):
            try:
                self.jar.load(ignore_discard=True)
            except Exception:  # 缓存坏了就当没有，重新登录
                self.jar.clear()
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # 内网站点自签证书
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=ctx),
        )
        self.opener.addheaders = [("User-Agent", UA)]

    def default_profile(self) -> str:
        """没指定时用哪个：VPEG_PROFILE > default > 只有一个账号就用它。"""
        if os.environ.get("VPEG_PROFILE"):
            return os.environ["VPEG_PROFILE"]
        if "default" in self.profiles:
            return "default"
        if len(self.profiles) == 1:
            return next(iter(self.profiles))
        if not self.profiles:
            raise VpegError("没有账号：在工作区写 .vpeg.env（VPEG_USER/VPEG_PASSWORD 或 [账号] 块）")
        raise VpegError("配了多个账号，用 --as <账号> 或 VPEG_PROFILE 指定一个")

    # ---- 基础请求 ---------------------------------------------------
    def _open(self, url: str, data: bytes | None = None,
              headers: dict | None = None):
        req = urllib.request.Request(url, data=data)
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                return resp.status, resp.read(), resp.geturl()
        except urllib.error.HTTPError as exc:
            # 403/404 的正文仍然有用（例如「该账号请使用统一身份认证登录」）
            return exc.code, exc.read(), url

    def text(self, path: str) -> str:
        status, raw, _ = self._open(self.wiki + path)
        page = raw.decode("utf-8", "replace")
        if status == 401:
            raise VpegError("未登录或会话已过期，先跑 login")
        return page

    @staticmethod
    def path(slug: str, suffix: str = "") -> str:
        return "/wiki/" + urllib.parse.quote(slug, safe="") + suffix

    # ---- 登录 -------------------------------------------------------
    def login(self, force: bool = False) -> str:
        """登录，返回登录用户名。默认先试缓存的会话，省一次 SSO。"""
        self.reused_session = False
        if not force and self.session_alive():
            self.reused_session = True
            return self.whoami()
        if not self.user or not self.password:
            raise VpegError(
                f"账号 {self.profile} 没配密码：在 .vpeg.env 里加 [{self.profile}] "
                f"一节写 password=…")
        body = json.dumps({"username": self.user,
                           "password": self.password}).encode("utf-8")
        status, raw, _ = self._open(
            self.sso + "/api/auth/login", body,
            {"Content-Type": "application/json"})
        if status != 200:
            try:
                detail = json.loads(raw.decode("utf-8")).get("detail", "")
            except Exception:
                detail = raw.decode("utf-8", "replace")[:120]
            raise VpegError(f"统一认证登录失败（账号 {self.profile}）：{detail}")
        try:
            user = json.loads(raw.decode("utf-8")).get("user", {})
        except json.JSONDecodeError as exc:
            raise VpegError(f"登录返回的不是 JSON：{raw[:200]!r}") from exc
        # 认证站发 ticket 并 302 到本站 /sso/login?ticket=...，本站种 connect.sid
        status, raw, _ = self._open(self.sso + "/subsystem/viwiki")
        if status != 200:
            raise VpegError(f"换取本站会话失败：HTTP {status}")
        page = self.text("/")
        if "退出" not in page:
            raise VpegError("登录后仍是游客视图，会话没拿到")
        self.save_session()
        return user.get("username") or self.user

    def session_alive(self) -> bool:
        """缓存的 cookie 还能不能用——看首页是不是登录视图。"""
        try:
            return "退出" in self.text("/")
        except VpegError:
            return False

    def save_session(self) -> None:
        try:
            self.jar.save(ignore_discard=True)
        except Exception:  # 缓存写不进去不影响本次使用
            pass

    def whoami(self) -> str:
        page = self.text("/")
        if "退出" not in page:
            return ""
        match = re.search(r'<i class="bi bi-person-circle"></i>\s*([^<]+)', page)
        return _clean(match.group(1)) if match else ""

    # ---- 板块 -------------------------------------------------------
    def boards(self) -> list[tuple[int, str]]:
        """首页左侧的板块列表：[(section_id, 名称)]，保持页面顺序。"""
        page = self.text("/")
        found: dict[int, str] = {}
        for match in re.finditer(
                r'<a href="\?section=(\d+)"[^>]*>([\s\S]*?)</a>', page):
            name = _clean(match.group(2))
            found.setdefault(int(match.group(1)), name)
        return list(found.items())

    def board_state(self, section: int) -> dict:
        """板块名 + 是否还能投稿。关闭时页面会出现「禁止投稿」按钮。"""
        page = self.text(f"/?section={section}")
        closed = "禁止投稿" in page and "已关闭更新" in page
        name = ""
        match = re.search(r"板块「([^」]+)」", page)
        if match:
            name = match.group(1)
        return {"section": section, "name": name,
                "posting": "closed" if closed else "open"}

    # ---- 文档列表 ---------------------------------------------------
    def docs(self, section: int | None = None, page: int = 1) -> list[dict]:
        path = "/" + (f"?section={section}" if section else "?")
        if page > 1:
            path += f"&page={page}"
        body = self.text(path)
        out = []
        for row in re.findall(r"<tr>([\s\S]*?)</tr>", body):
            link = re.search(
                r'<a href="/wiki/([^"]+)"[^>]*>([\s\S]*?)</a>', row)
            if not link:
                continue
            slug = urllib.parse.unquote(link.group(1))
            cells = re.findall(r"<td[^>]*>([\s\S]*?)</td>", row)
            out.append({
                "slug": slug,
                "title": _clean(link.group(2)),
                "author": _clean(cells[1]) if len(cells) > 1 else "",
                "date": _clean(cells[2]) if len(cells) > 2 else "",
                "board": _clean(cells[3]) if len(cells) > 3 else "",
                "comments": _clean(cells[4]) if len(cells) > 4 else "",
            })
        return out

    def find_doc(self, keyword: str) -> list[dict]:
        """按标题关键词搜全部板块，返回命中的行。"""
        hits = []
        for section, _ in self.boards():
            page = 1
            while True:
                rows = self.docs(section, page)
                hits += [r for r in rows if keyword in r["title"]]
                if len(rows) < 20:  # 一页 20 条，不满就是最后一页
                    break
                page += 1
        return hits

    # ---- 单篇 -------------------------------------------------------
    def doc(self, slug: str) -> dict:
        page = self.text(self.path(slug))
        title = re.search(
            r'<h1 class="card-title[^"]*"[^>]*>([\s\S]*?)(?:<span class="badge|</h1>)',
            page)
        board = re.search(r'<i class="bi bi-collection"></i>\s*([^<]+)</span>', page)
        author = re.search(
            r'<i class="bi bi-person"></i>\s*([^<]+?)\s*·', page)
        date = re.search(r'<i class="bi bi-clock"></i>\s*([^<]+?)\s*</small>', page)
        body = self._body_html(page)
        return {
            "slug": slug,
            "title": _clean(title.group(1)) if title else "",
            "board": _clean(board.group(1)) if board else "",
            "author": _clean(author.group(1)) if author else "",
            "date": _clean(date.group(1)) if date else "",
            "body_html": body,
            "body_text": _clean(body),
            "attachments": self._attachments(page),
            "comments": self._comments(page),
        }

    @staticmethod
    def _body_html(page: str) -> str:
        start = page.find('<div class="card-body wiki-content">')
        if start < 0:
            return ""
        text = page[start + len('<div class="card-body wiki-content">'):]
        # 正文卡片到附件/评价卡片为止
        cuts = [i for i in (text.find("bi-paperclip"), text.find('id="comments"'))
                if i > 0]
        if cuts:
            text = text[:min(cuts)]
            text = text.rsplit("<div", 1)[0]
        # 去掉标题行和作者行
        text = re.sub(r"<h1[\s\S]*?</h1>", "", text, count=1)
        text = re.sub(r'<div class="d-flex justify-content-between align-items-baseline mb-3">[\s\S]*?</div>',
                      "", text, count=1)
        return text.strip()

    @staticmethod
    def _attachments(page: str) -> list[dict]:
        out = []
        for item in re.findall(r'<li class="list-group-item[\s\S]*?</li>', page):
            download = re.search(r'/attachments/(\d+)/download', item)
            if not download:
                continue
            name = re.search(r'<i class="bi bi-file-earmark[^"]*"></i>\s*([^<]+)', item)
            ppt = re.search(r'/ppt/(\d+)', item)
            markdown = re.search(r'/markdown/(\d+)', item)
            out.append({
                "id": download.group(1),
                "name": _clean(name.group(1)) if name else "",
                "ppt_id": ppt.group(1) if ppt else "",
                "markdown_id": markdown.group(1) if markdown else "",
            })
        return out

    @staticmethod
    def _comments(page: str) -> list[dict]:
        start = page.find('id="comments"')
        if start < 0:
            return []
        text = page[start:]
        # 回复块嵌在一级评价块内部，所以先按一级切开，再在每块里找回复
        top = '<div class="d-flex mb-2 border-top pt-2">'
        nested = '<div class="d-flex mt-1 ms-3 ps-3 border-start">'
        out = []
        for segment in text.split(top)[1:]:
            parent_id = Vpeg._comment_id(segment, prefer_reply_form=True)
            out.append(Vpeg._parse_comment(segment, prefer_reply_form=True))
            for reply in segment.split(nested)[1:]:
                item = Vpeg._parse_comment(reply)
                item["parent"] = parent_id
                out.append(item)
        return out

    @staticmethod
    def _comment_id(block: str, prefer_reply_form: bool = False) -> str:
        """评价 id：优先回复表单里的 parent_id，其次删除表单的路径。"""
        forms = ([r'id="reply-form-(\d+)"', r"/comments/(\d+)/delete"]
                 if prefer_reply_form else
                 [r"/comments/(\d+)/delete", r'id="reply-form-(\d+)"'])
        for pattern in forms:
            found = re.search(pattern, block)
            if found:
                return found.group(1)
        return ""

    @staticmethod
    def _parse_comment(block: str, prefer_reply_form: bool = False) -> dict:
        author = re.search(r"<strong>([\s\S]*?)</strong>", block)
        body = re.search(r'<p class="mb-1 me-3">([\s\S]*?)</p>', block)
        when = re.search(r'<small class="text-muted me-2">([\s\S]*?)</small>', block)
        name = _clean(author.group(1)) if author else ""
        name = name.strip("【】： ")  # 回复里的作者写作「【张浩磊】：」
        text_html = body.group(1) if body else ""
        text_html = re.sub(r"<strong>[\s\S]*?</strong>", "", text_html, count=1)
        text_html = re.sub(r'<span class="badge[^"]*">[\s\S]*?</span>', "",
                           text_html, count=1)
        return {
            # id 既是删除用的，也是回复时 parent_id 要填的
            # 一级评价块里嵌着回复，删除表单属于回复，所以一级要优先认回复表单
            "id": Vpeg._comment_id(block, prefer_reply_form),
            "author": name,
            "text": _clean(text_html),
            "time": _clean(when.group(1)) if when else "",
        }

    def markdown_of(self, attachment_id: str) -> str:
        """附件被服务端转成的 Markdown 预览（PPT/PDF 才有）。"""
        page = self.text(f"/markdown/{attachment_id}")
        return _html_to_text(page)

    def source(self, slug: str) -> str:
        """取文档的 Markdown 源稿（编辑页里回填的那份）。

        原文是 HTML 实体转义过的，这里解回来。板块文档在
        /wiki/<slug>/edit 的隐藏域里，「我的空间」的文档在 /space/<slug>/edit。
        """
        page = self.text(self.path(slug, "/edit"))
        match = re.search(
            r'<textarea id="content-hidden" name="content" class="d-none">([\s\S]*?)</textarea>',
            page)
        if not match:
            page = self.text("/space/" + urllib.parse.quote(slug, safe="") + "/edit")
            match = re.search(r'<textarea name="content"[^>]*>([\s\S]*?)</textarea>', page)
        return html.unescape(match.group(1)) if match else ""

    # ---- 写：评价与回复 ---------------------------------------------
    def comment(self, slug: str, content: str, parent_id: str | None = None) -> None:
        form = {"content": content}
        if parent_id:
            form["parent_id"] = str(parent_id)
        status, raw, _ = self._open(
            self.wiki + self.path(slug, "/comments"),
            urllib.parse.urlencode(form).encode("utf-8"),
            {"Content-Type": "application/x-www-form-urlencoded"})
        if status not in (200, 302) or b"<form" not in raw and status == 200:
            if status >= 400:
                raise VpegError(f"评价提交失败：HTTP {status}")

    def delete_comment(self, comment_id: str, slug: str) -> bool:
        """删一条评价（只能删自己的；作者和管理员都能删）。

        删一级评价会连同它下面的回复一起删；这种情况下服务端仍返回 404，
        所以不能只看状态码，删完回文档核一遍：id 不在了就是删掉了。
        """
        status, _, _ = self._open(
            self.wiki + f"/comments/{comment_id}/delete", b"",
            {"Content-Type": "application/x-www-form-urlencoded"})
        left = {c["id"] for c in self.doc(slug)["comments"]}
        if comment_id in left:
            raise VpegError(f"删除评价失败：HTTP {status}，#{comment_id} 还在")
        return status < 400
    # ---- 写：新建与更新 ---------------------------------------------
    def create(self, section: int, title: str, content: str = "") -> str:
        """在板块下新建文档，返回 slug。"""
        status, raw, final = self._open(
            self.wiki + "/wiki/new",
            urllib.parse.urlencode({
                "section_id": str(section), "title": title,
                "content": content}).encode("utf-8"),
            {"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 400:
            raise VpegError(f"新建失败：HTTP {status}（板块可能已关闭投稿）")
        slug = self._slug_from(final)
        if not slug:  # 有的路由建完回列表，按标题认领
            for row in self.docs(section):
                if row["title"] == title:
                    slug = row["slug"]
                    break
        if not slug:
            raise VpegError(f"新建后没拿到文档地址：{final}")
        return slug

    def update(self, slug: str, title: str, content: str) -> None:
        status, _, _ = self._open(
            self.wiki + self.path(slug, "/edit"),
            urllib.parse.urlencode({"title": title, "content": content}).encode("utf-8"),
            {"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 400:
            raise VpegError(f"保存失败：HTTP {status}")

    def space_new(self, title: str, content: str = "",
                  visibility: str = "private", guests: list[int] | None = None) -> str:
        """在「我的空间」新建（默认私有），返回 slug。

        提交后站内跳到 /space 列表而不是文档页，所以建完要回列表按标题认领。
        """
        pairs = [("title", title), ("content", content),
                 ("visibility", visibility)]
        pairs += [("guests", str(g)) for g in (guests or [])]
        body = "&".join(
            urllib.parse.quote(k) + "=" + urllib.parse.quote(v) for k, v in pairs)
        status, _, _ = self._open(
            self.wiki + "/space/new", body.encode("utf-8"),
            {"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 400:
            raise VpegError(f"新建空间文档失败：HTTP {status}")
        for row in self.space_docs():
            if row["title"] == title:
                return row["slug"]
        raise VpegError("新建成功但列表里没找到这篇，用 space 命令核一下")

    def space_docs(self) -> list[dict]:
        """我的空间里的文档（私有，别人看不到）。"""
        page = self.text("/space")
        out = []
        for row in re.findall(r"<tr>([\s\S]*?)</tr>", page):
            link = re.search(r'<a href="/wiki/([^"]+)"[^>]*>([\s\S]*?)</a>', row)
            if not link:
                continue
            when = re.search(r'<small class="text-muted">([^<]+)</small>', row)
            out.append({
                "slug": urllib.parse.unquote(link.group(1)),
                "title": _clean(link.group(2)),
                "date": _clean(when.group(1)) if when else "",
            })
        return out

    def space_delete(self, slug: str) -> None:
        status, _, _ = self._open(
            self.wiki + "/space/" + urllib.parse.quote(slug, safe="") + "/delete",
            b"", {"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 400:
            raise VpegError(f"删除失败：HTTP {status}")

    def space_set_visibility(self, slug: str, visibility: str = "public",
                             guests: list[int] | None = None) -> None:
        """改「我的空间」文档的访问权限：private / guests / public。

        编辑页是一个整体表单（title + content + visibility + guests[]），
        所以这里先取回正文再整篇提交，避免把内容冲掉。
        """
        if visibility not in ("private", "guests", "public"):
            raise VpegError(f"visibility 只能是 private / guests / public：{visibility}")
        content = self.source(slug)
        title = self.doc(slug).get("title") or ""
        pairs = [("title", title), ("content", content), ("visibility", visibility)]
        pairs += [("guests", str(g)) for g in (guests or [])]
        body = urllib.parse.urlencode(pairs).encode("utf-8")
        status, _, _ = self._open(
            self.wiki + "/space/" + urllib.parse.quote(slug, safe="") + "/edit",
            body, {"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 400:
            raise VpegError(f"改权限失败：HTTP {status}")

    @staticmethod
    def _slug_from(url: str) -> str:
        match = re.search(r"/wiki/([^/?#]+)$", url or "")
        return urllib.parse.unquote(match.group(1)) if match else ""

    # ---- 写：附件 ---------------------------------------------------
    def upload(self, slug: str, path: str) -> None:
        """传附件。服务端按 Content-Type 判类型，不看扩展名：
        pptx/pdf/docx/md 这些要用对应的 MIME，缺省 application/octet-stream
        会被拒（HTTP 500「不支持的文件类型」）。图片不要走这里，见 upload_image。
        """
        # 板块文档走 /wiki/<slug>/attachments；「我的空间」的文档只在
        # /space/<slug>/attachments 上收，打错地方会 500。
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        last = 0
        for prefix in ("/wiki/", "/space/"):
            boundary = "----vpeg" + uuid.uuid4().hex
            with open(path, "rb") as fh:
                data = fh.read()
            name = os.path.basename(path)
            head = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                f'filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n'
            ).encode("utf-8")
            payload = head + data + f"\r\n--{boundary}--\r\n".encode("ascii")
            status, _, _ = self._open(
                self.wiki + prefix + urllib.parse.quote(slug, safe="") + "/attachments",
                payload,
                {"Content-Type": "multipart/form-data; boundary=" + boundary})
            if status < 400:
                return
            last = status
        raise VpegError(f"附件上传失败：HTTP {last}")

    def upload_image_as(self, path: str, ctype: str = "image/png",
                        name: str | None = None) -> str:
        """把任意文件按指定 MIME 传到 /vditor/upload，返回站点绝对路径。

        服务端只按 Content-Type 判类型、不校验内容，所以 js / glb / 字体
        这类「不是图片」的资产也能以 image/png 存下来，正文里用 fetch 取回。
        注意文件名扩展名也要在 png/jpg/gif/webp/bmp 里，否则回
        「不支持图片文件」。
        用法与边界见 references/rich-content.md。
        """
        boundary = "----vpeg" + uuid.uuid4().hex
        with open(path, "rb") as fh:
            data = fh.read()
        filename = name or os.path.basename(path)
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file[]"; '
            f'filename="{filename}"\r\nContent-Type: {ctype}\r\n\r\n'
        ).encode("utf-8")
        payload = head + data + f"\r\n--{boundary}--\r\n".encode("ascii")
        status, raw, _ = self._open(
            self.wiki + "/vditor/upload", payload,
            {"Content-Type": "multipart/form-data; boundary=" + boundary})
        if status >= 400:
            raise VpegError(f"上传失败：HTTP {status}")
        try:
            result = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise VpegError(f"上传返回的不是 JSON：{raw[:200]!r}") from exc
        succ = (result.get("data") or {}).get("succMap") or {}
        if not succ:
            message = result.get("msg") or result
            raise VpegError(f"上传被拒：{message}")
        return next(iter(succ.values()))

    def upload_image(self, path: str) -> str:
        """给正文插图：走 Vditor 的上传口，字段名是 file[]，返回站点绝对路径。"""
        ctype = mimetypes.guess_type(path)[0] or "image/png"
        return self.upload_image_as(path, ctype)

    def delete_attachment(self, attachment_id: str) -> None:
        status, _, _ = self._open(
            self.wiki + f"/attachments/{attachment_id}/delete", b"",
            {"Content-Type": "application/x-www-form-urlencoded"})
        if status >= 400:
            raise VpegError(f"删除附件失败：HTTP {status}")
