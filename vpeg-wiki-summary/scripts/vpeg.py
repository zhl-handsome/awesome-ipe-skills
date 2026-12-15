"""vpeg.py —— VPEg WiKi 月报站（http://172.16.1.34）的命令行。

只读命令（boards / ls / find / show / md）不写任何东西；
写命令（comment / new / update / upload / delete-attachment）都支持 --dry-run，
先看要发什么、发给谁，再决定要不要真提交。

    检查登录      python vpeg.py check
    看配了哪些账号 python vpeg.py users
    以别人身份读  python vpeg.py --as lisi show 某篇
    看板块        python vpeg.py boards
    看某月列表    python vpeg.py ls 13
    搜我的文档    python vpeg.py find 烟丝
    看一篇        python vpeg.py show 烟丝气力输送与平行键破碎耦合模拟
    看附件正文    python vpeg.py md 905
    回复评价      python vpeg.py comment <slug> -m "..." --parent 718
    发评价        python vpeg.py comment <slug> -m "..."
    新建（板块）  python vpeg.py new --section 13 --title "..." --body-file body.md
    更新          python vpeg.py update <slug> --body-file body.md
    传附件        python vpeg.py upload <slug> 张浩磊-12月总结.ppsx
    传富内容资产  python vpeg.py rich-upload echarts.min.js --verify

账号从 .vpeg.env 读（VPEG_USER / VPEG_PASSWORD / VPEG_WIKI / VPEG_SSO），
不要写进命令行，也不要贴进对话。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse

from vpeg_client import Vpeg, VpegError, load_profiles, session_file


def resolve_slug(client: Vpeg, arg: str) -> str:
    """接受完整 URL、slug 或标题片段（标题片段要求唯一命中）。"""
    if arg.startswith("http"):
        match = re.search(r"/wiki/([^/?#]+)", arg)
        return match.group(1) if match else arg
    if "%" in arg:
        import urllib.parse
        return urllib.parse.unquote(arg)
    if "/wiki/" in arg:
        return arg.split("/wiki/", 1)[1].split("/")[0]
    hits = client.find_doc(arg)
    if len(hits) == 1:
        return hits[0]["slug"]
    if len(hits) > 1:
        raise VpegError("标题片段命中多篇，请写全一点：\n" + "\n".join(
            f"  {h['slug']}  （{h['board']}, {h['author']}）" for h in hits))
    return arg  # 当作本来就是 slug


def read_body(args) -> str:
    if args.body_file:
        with open(args.body_file, encoding="utf-8") as fh:
            return fh.read()
    return args.body or ""


def cmd_check(client: Vpeg, args) -> int:
    who = client.login()
    source = "复用缓存会话" if getattr(client, "reused_session", False) else "新登录"
    print(f"登录成功：{who}（账号 {client.profile}，{source}，{client.wiki}）")
    for section, name in client.boards():
        state = client.board_state(section)["posting"]
        print(f"  section={section:<3} {name:<12} {state}")
    return 0


def cmd_whoami(client: Vpeg, args) -> int:
    print(f"{client.login()}（账号 {client.profile}）")
    return 0


def cmd_users(client: Vpeg, args) -> int:
    profiles = load_profiles()
    if not profiles:
        print("没有配账号：在工作区写 .vpeg.env")
        return 1
    default = os.environ.get("VPEG_PROFILE") or (
        "default" if "default" in profiles else
        (next(iter(profiles)) if len(profiles) == 1 else "（需 --as 指定）"))
    for name, creds in sorted(profiles.items()):
        mark = "  <- 默认" if name == default else ""
        state = "有密码" if creds.get("password") else "缺密码"
        session = "有会话缓存" if os.path.exists(session_file(name)) else "无缓存"
        print(f"{name:<24} {state}  {session}{mark}")
    return 0


def cmd_boards(client: Vpeg, args) -> int:
    client.login()
    for section, name in client.boards():
        state = client.board_state(section)["posting"]
        print(f"section={section:<3} {name:<12} {state}")
    return 0


def cmd_ls(client: Vpeg, args) -> int:
    client.login()
    rows = client.docs(args.section, args.page)
    for row in rows:
        print(f"{row['date']:<12} {row['author']:<8} 评{row['comments']:<3} {row['slug']}")
    if not rows:
        print("（这一页没有文档）")
    return 0


def cmd_find(client: Vpeg, args) -> int:
    client.login()
    for row in client.find_doc(args.keyword):
        print(f"{row['board']:<12} {row['date']:<12} {row['author']:<8} {row['slug']}")
    return 0


def cmd_show(client: Vpeg, args) -> int:
    client.login()
    doc = client.doc(resolve_slug(client, args.doc))
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2))
        return 0
    print(f"# {doc['title']}\n板块：{doc['board']}   作者：{doc['author']}   {doc['date']}")
    if doc["body_text"]:
        print("\n【正文】" + doc["body_text"])
    print("\n【附件】")
    for item in doc["attachments"]:
        print(f"  id={item['id']}  {item['name']}"
              + (f"  md={item['markdown_id']}" if item["markdown_id"] else ""))
    print("\n【评价】")
    for index, comment in enumerate(doc["comments"], 1):
        tag = f"#{comment['id']}" if comment["id"] else "（无 id）"
        kind = "↳ 回复" if comment.get("parent") else "评价"
        print(f"  {index}. {kind} {tag} {comment['author']} · {comment['time']}\n     {comment['text']}")
    return 0


def cmd_md(client: Vpeg, args) -> int:
    client.login()
    print(client.markdown_of(args.attachment_id))
    return 0


def cmd_comment(client: Vpeg, args) -> int:
    client.login()
    slug = resolve_slug(client, args.doc)
    message = args.message
    if args.message_file:
        with open(args.message_file, encoding="utf-8") as fh:
            message = fh.read().strip()
    if not message:
        raise VpegError("没有内容：-m 或 --message-file 给一个")
    target = f"{slug} 的回复 #{args.parent}" if args.parent else f"{slug} 的评价区"
    if args.dry_run:
        print(f"[dry-run] 将 POST /wiki/{slug}/comments")
        print(f"  parent_id={args.parent or '（无，作为新评价）'}")
        print(f"  content={message}")
        return 0
    client.comment(slug, message, args.parent)
    print(f"已提交到{target}")
    for comment in client.doc(slug)["comments"]:
        if comment["author"] and message[:12] in comment["text"]:
            print(f"回读确认：{comment['author']} · {comment['time']} {comment['text'][:60]}")
            break
    return 0


def cmd_new(client: Vpeg, args) -> int:
    client.login()
    body = read_body(args)
    state = client.board_state(args.section)
    if state["posting"] == "closed":
        print(f"板块 section={args.section}「{state['name']}」已关闭投稿，新建会被拒。",
              file=sys.stderr)
    if args.dry_run:
        print(f"[dry-run] 将 POST /wiki/new  section_id={args.section} title={args.title}")
        print(f"  正文 {len(body)} 字")
        return 0
    slug = client.create(args.section, args.title, body)
    print(f"已新建：{slug}")
    return 0


def cmd_update(client: Vpeg, args) -> int:
    client.login()
    slug = resolve_slug(client, args.doc)
    doc = client.doc(slug)
    title = args.title or doc["title"]
    body = read_body(args)
    if args.dry_run:
        print(f"[dry-run] 将 POST /wiki/{slug}/edit  title={title}  正文 {len(body)} 字")
        return 0
    client.update(slug, title, body)
    after = client.doc(slug)
    print(f"已保存：{slug}（正文 {len(after['body_text'])} 字，"
          f"附件 {len(after['attachments'])} 个）")
    return 0


def cmd_upload(client: Vpeg, args) -> int:
    client.login()
    slug = resolve_slug(client, args.doc)
    if not os.path.exists(args.file):
        raise VpegError(f"文件不存在：{args.file}")
    size = os.path.getsize(args.file)
    if args.dry_run:
        print(f"[dry-run] 将上传 {args.file}（{size} 字节）到 {slug} 的附件区")
        return 0
    client.upload(slug, args.file)
    names = [a["name"] for a in client.doc(slug)["attachments"]]
    print(f"已上传：{os.path.basename(args.file)}（{size} 字节）；当前附件：{names}")
    return 0


def cmd_upload_image(client: Vpeg, args) -> int:
    client.login()
    if not os.path.exists(args.file):
        raise VpegError(f"文件不存在：{args.file}")
    if args.dry_run:
        print(f"[dry-run] 将上传图片 {args.file} 到 /vditor/upload，拿正文用的 URL")
        return 0
    url = client.upload_image(args.file)
    print(url)
    print(f"写进正文：![图注]({url})", file=sys.stderr)
    return 0


def cmd_rich_upload(client: Vpeg, args) -> int:
    """把 js / glb / 字体这类资产按 image/png 存到正文资产区。

    服务端只按 Content-Type 判类型、不校验内容；正文里用 fetch 取回后用
    间接 eval 执行（经典脚本）或做成 Blob URL。边界见 references/rich-content.md。
    """
    client.login()
    if not os.path.exists(args.file):
        raise VpegError(f"文件不存在：{args.file}")
    size = os.path.getsize(args.file)
    name = args.name
    if name is None and args.mime.startswith("image/"):
        base = os.path.basename(args.file)
        if os.path.splitext(base)[1].lower() not in {
                ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}:
            name = base + ".png"  # 服务端按扩展名判图片，内容不校验
    if args.dry_run:
        print(f"[dry-run] 将把 {args.file}（{size} 字节）以 {name or os.path.basename(args.file)}"
              f"、{args.mime} 传到 /vditor/upload")
        return 0
    url = client.upload_image_as(args.file, args.mime, name)
    print(url)
    print(f"正文里取回：fetch('{url}')", file=sys.stderr)
    if args.verify:
        with client.opener.open(client.wiki + url, timeout=client.timeout) as resp:
            got = len(resp.read())
        if got != size:
            raise VpegError(f"回读字节数不符：本地 {size}，站点 {got}")
        print(f"回读校验通过：{got} 字节", file=sys.stderr)
    return 0


def cmd_delete_comment(client: Vpeg, args) -> int:
    client.login()
    slug = resolve_slug(client, args.doc)
    if args.dry_run:
        print(f"[dry-run] 将删除 {slug} 下的评价 #{args.comment_id}")
        return 0
    client.delete_comment(args.comment_id, slug)
    print(f"已删除评价 #{args.comment_id}")
    return 0


def cmd_delete_attachment(client: Vpeg, args) -> int:
    client.login()
    if args.dry_run:
        print(f"[dry-run] 将删除附件 id={args.attachment_id}")
        return 0
    client.delete_attachment(args.attachment_id)
    print(f"已删除附件 id={args.attachment_id}")
    return 0


def cmd_space_visibility(client: Vpeg, args) -> int:
    """改「我的空间」文档的可见性：private / guests / public。"""
    client.login()
    slug = resolve_slug(client, args.doc)
    if args.visibility == "guests" and not args.guest:
        raise VpegError("guests 模式需要至少一个 --guest <用户id>")
    if args.dry_run:
        print(f"[dry-run] 将把 /space/{slug} 设为 {args.visibility}"
              + (f"，访客 {args.guest}" if args.guest else ""))
        return 0
    client.space_set_visibility(slug, args.visibility, args.guest)
    page = client.text("/space/" + urllib.parse.quote(slug, safe="") + "/edit")
    tag = re.search(r'<input[^>]*id="vis-' + args.visibility + r'"[^>]*>', page)
    if not tag or "checked" not in tag.group(0):
        raise VpegError(f"提交后回读没看到 vis-{args.visibility} 被选中")
    print(f"已设为 {args.visibility}：/space/{slug}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vpeg", description="VPEg WiKi 月报站命令行")
    parser.add_argument("--as", dest="profile", metavar="账号",
                        help="以哪个账号操作（默认 VPEG_PROFILE 或 default）")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="登录并打印板块状态").set_defaults(func=cmd_check)
    sub.add_parser("whoami", help="打印当前账号").set_defaults(func=cmd_whoami)
    sub.add_parser("users", help="列出配好的账号").set_defaults(func=cmd_users)
    sub.add_parser("boards", help="列出板块").set_defaults(func=cmd_boards)

    p = sub.add_parser("ls", help="列某月/某板块的文档")
    p.add_argument("section", type=int)
    p.add_argument("--page", type=int, default=1)
    p.set_defaults(func=cmd_ls)

    p = sub.add_parser("find", help="按标题关键词搜文档")
    p.add_argument("keyword")
    p.set_defaults(func=cmd_find)

    p = sub.add_parser("show", help="看一篇文档（正文/附件/评价）")
    p.add_argument("doc")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("md", help="把附件转出的 Markdown 打出来")
    p.add_argument("attachment_id")
    p.set_defaults(func=cmd_md)

    p = sub.add_parser("comment", help="发评价或回复评价")
    p.add_argument("doc")
    p.add_argument("-m", "--message")
    p.add_argument("--message-file", help="从文件读内容（长文推荐，避开命令行编码问题）")
    p.add_argument("--parent", help="被回复的评价 id（show 不直接给，见 references）")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_comment)

    p = sub.add_parser("new", help="在板块下新建文档")
    p.add_argument("--section", type=int, required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--body-file")
    p.add_argument("--body")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("update", help="更新已有文档（整篇覆盖）")
    p.add_argument("doc")
    p.add_argument("--title")
    p.add_argument("--body-file")
    p.add_argument("--body")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("upload", help="给文档传附件")
    p.add_argument("doc")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_upload)

    p = sub.add_parser("space-visibility",
                       help="改空间文档可见性：private / guests / public")
    p.add_argument("doc")
    p.add_argument("--visibility", required=True,
                   choices=["private", "guests", "public"])
    p.add_argument("--guest", action="append", type=int, default=[],
                   help="guests 模式下勾选的用户 id，可重复")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_space_visibility)

    p = sub.add_parser("upload-image", help="传正文插图，打印可用在 Markdown 里的 URL")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_upload_image)

    p = sub.add_parser("rich-upload",
                       help="把任意文件按 image/png 传进正文资产区（js/glb/字体等）")
    p.add_argument("file")
    p.add_argument("--mime", default="image/png",
                   help="请求时声明的 Content-Type，默认 image/png")
    p.add_argument("--name", help="存下来的文件名（默认用原文件名，建议以 .png 结尾）")
    p.add_argument("--verify", action="store_true",
                   help="传完回读一次，核对字节数")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_rich_upload)

    p = sub.add_parser("delete-comment", help="删自己发的评价/回复")
    p.add_argument("doc")
    p.add_argument("comment_id")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_delete_comment)

    p = sub.add_parser("delete-attachment", help="删附件")
    p.add_argument("attachment_id")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_delete_attachment)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "users":
        return cmd_users(None, args)
    try:
        client = Vpeg(profile=args.profile)
        return args.func(client, args)
    except VpegError as exc:
        print(f"出错：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
