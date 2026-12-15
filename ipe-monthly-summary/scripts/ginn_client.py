"""ginn（内网月度总结系统）的最小 HTTP 客户端。

协议要点，改动前先读 references/ginn-internals.md：

- 站点 charset=gbk，中文必须 GBK 编码后 percent-encode；
- 登录与保存都是 application/x-www-form-urlencoded，表单体只在 Python 里拼；
- 保存成功的响应是「提示信息」跳转页，不是 302；
- 图片走 UEditor 的 uploadimage 接口，返回 JSON。
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

DEFAULT_BASE = "http://192.168.1.3/ginn/"
LOGIN_BUTTON = "登  录"  # 登录按钮值，中间是两个空格
SAVE_BUTTON = "保存"


def load_env(env_path: str = ".ginn.env") -> None:
    """把 KEY=VALUE 读进环境变量（已存在的环境变量优先）。"""
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


class GinnError(RuntimeError):
    """登录、保存或上传失败。"""


class Ginn:
    def __init__(self, base: str | None = None, user: str | None = None,
                 password: str | None = None, timeout: int = 120) -> None:
        load_env()
        self.base = (base or os.environ.get("GINN_BASE") or DEFAULT_BASE).rstrip("/") + "/"
        self.user = user or os.environ.get("GINN_USER")
        self.password = password or os.environ.get("GINN_PASSWORD")
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar))
        self.opener.addheaders = [("User-Agent", "Mozilla/5.0 (ipe-monthly-summary)")]

    # ---- 编码与请求 ------------------------------------------------
    @staticmethod
    def q(text: str) -> str:
        try:
            raw = text.encode("gbk")
        except UnicodeEncodeError as exc:
            raise GinnError(f"字符不在 GBK 内，无法提交：{exc}") from exc
        return urllib.parse.quote_plus(raw, safe="")

    def _open(self, path: str, data: bytes | None = None):
        req = urllib.request.Request(self.base + path, data=data)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            # left_menu.php 之类会返回 500 但正文正常，按 200 处理正文
            return exc.code, exc.read()

    def text(self, path: str) -> str:
        _, raw = self._open(path)
        return raw.decode("gb2312", "replace")

    # ---- 会话 ------------------------------------------------------
    def login(self) -> bool:
        if not self.user or not self.password:
            raise GinnError(
                "缺少账号：设置 GINN_USER / GINN_PASSWORD，或在工作区写 .ginn.env")
        self._open("login.php")
        body = "&".join([
            "js_autodetect_results=0",
            "user_id=" + self.q(self.user),
            "password=" + self.q(self.password),
            "login=" + self.q(LOGIN_BUTTON),
        ]).encode("ascii")
        _, raw = self._open("login.php", body)
        page = raw.decode("gb2312", "replace")
        if "登陆成功" not in page:
            raise GinnError("登录失败：账号或密码不对（返回页没有「登陆成功」）")
        return True

    # ---- 月度总结 --------------------------------------------------
    def list_page(self) -> str:
        return self.text("yueduzongjie_list.php")

    def find_serial(self, period: str) -> str | None:
        """按年月找记录 serial；当月未提交时返回 '-1'，找不到该行返回 None。"""
        for row in re.findall(r"<tr[^>]*>[\s\S]*?</tr>", self.list_page()):
            if f">{period}<" not in row:
                continue
            match = re.search(r"yueduzongjie\.php\?serial=(-?\d+)", row)
            if match:
                return match.group(1)
        return None

    def detail(self, serial: str) -> str:
        return self.text(f"yueduzongjie_detail.php?serial={serial}")

    def save(self, serial: str, key_work: str, year_month: str,
             summary_html: str, plan_html: str) -> bool:
        fields = [
            ("key_work", key_work),
            ("year_month", year_month),
            ("serial", str(serial)),
            ("save", SAVE_BUTTON),
            ("month_summary", summary_html),
            ("next_month_plan", plan_html),
        ]
        body = "&".join(k + "=" + self.q(v) for k, v in fields).encode("ascii")
        status, raw = self._open(
            "yueduzongjie.php?serial=" + urllib.parse.quote(str(serial), safe=""), body)
        page = raw.decode("gb2312", "replace")
        if "提示信息" not in page:
            raise GinnError(
                f"保存未生效：HTTP {status}，返回 {len(page)} 字节，不是跳转页")
        return True

    # ---- 图片 ------------------------------------------------------
    def upload_image(self, path: str) -> str:
        boundary = "----ginn" + uuid.uuid4().hex
        with open(path, "rb") as fh:
            data = fh.read()
        name = os.path.basename(path)
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="upfile"; '
            f'filename="{name}"\r\nContent-Type: image/png\r\n\r\n'
        ).encode("utf-8")
        payload = head + data + f"\r\n--{boundary}--\r\n".encode("ascii")
        req = urllib.request.Request(
            self.base + "ueditor/php/controller.php?action=uploadimage", data=payload)
        req.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
        with self.opener.open(req, timeout=self.timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
        try:
            result = json.loads(body)
        except json.JSONDecodeError as exc:
            raise GinnError(f"图片上传返回的不是 JSON：{body[:200]}") from exc
        if result.get("state") != "SUCCESS":
            raise GinnError(f"图片上传失败：{result}")
        return result["url"]
