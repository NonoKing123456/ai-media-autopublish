"""命令行入口。

  python -m publisher list                      列出所有稿子和各平台状态
  python -m publisher wechat-check              测试公众号 AppID/Secret/IP 白名单是否可用
  python -m publisher check  <稿子>             校验字数、素材是否齐全
  python -m publisher export <稿子>             导出各平台成稿到 content/out/
  python -m publisher publish <稿子> [-p 平台]  发布（公众号进草稿箱，其余先导出）
  python -m publisher mark <稿子> <平台> [链接] [--state drafted]  登记发布状态
  python -m publisher paste <稿子> <平台>       输出浏览器填稿用的标题/HTML/图片路径（JSON）
  python -m publisher publish --all-ready       发布所有 status: ready 的稿子
  python -m publisher login [平台...]           打开登录页，由你自己扫码/登录（Playwright 用）
  python -m publisher upload <稿子> [平台...]   用 Playwright 存进公众号/知乎/百家号草稿箱；加 --publish 直接发布

<稿子> 可以是文件夹名（如 2026-11-22-示例），也可以是路径。
"""
from __future__ import annotations

import argparse
import shutil
import sys

from . import adapters
from .adapters import export as _export
from .post import DRAFTS, PUBLISHED, Post, check, load_platforms

DONE_STATES = {"published"}          # 只有真正发表了才算完成
SKIP_STATES = {"published", "drafted"}  # 已进草稿箱的不再重复处理


def all_drafts() -> list[Post]:
    return [Post.load(d) for d in sorted(DRAFTS.iterdir()) if d.is_dir() and not d.name.startswith("_") and (d / "post.md").exists()]


def cmd_list(_args, platforms):
    posts = all_drafts()
    if not posts:
        print("content/drafts/ 里还没有稿子")
    for p in posts:
        states = []
        for name in p.meta.get("platforms") or []:
            label = platforms.get(name, {}).get("name", name)
            states.append(f"{label}:{p.platform_state(name) or '-'}")
        print(f"[{p.meta.get('status', 'draft'):5}] {p.slug}  {'  '.join(states)}")


def cmd_check(args, platforms) -> int:
    post = Post.load(args.post)
    issues = check(post, platforms)
    if issues:
        print(f"✗ {post.slug} 有 {len(issues)} 个问题：")
        for i in issues:
            print("  -", i)
        return 1
    print(f"✓ {post.slug} 校验通过")
    return 0


def cmd_export(args, platforms):
    post = Post.load(args.post)
    for name in post.meta.get("platforms") or []:
        print("导出", _export.export(post, name, platforms[name]))


def publish_one(post: Post, platforms: dict, only: list[str] | None, force: bool) -> bool:
    if post.meta.get("status") != "ready" and not force:
        print(f"跳过 {post.slug}：status 不是 ready（确认无误后改成 ready，或加 --force）")
        return False
    issues = check(post, platforms)
    if issues and not force:
        print(f"跳过 {post.slug}：校验没通过，先运行 check 查看")
        return False
    ok = True
    for name in post.meta.get("platforms") or []:
        if only and name not in only:
            continue
        state = post.platform_state(name)
        if state in SKIP_STATES:
            print(f"  {name}: 已是 {state}，跳过")
            continue
        try:
            info = adapters.run(post, name, platforms[name])
            post.record(name, **info)
            print(f"  {platforms[name]['name']}: {info.get('note', info['state'])}")
        except Exception as e:  # 单个平台失败不影响其他平台
            ok = False
            post.record(name, "failed", error=str(e))
            print(f"  {platforms[name]['name']}: 失败 - {e}")
    finalize(post)
    return ok


def finalize(post: Post):
    targets = post.meta.get("platforms") or []
    if targets and all(post.platform_state(n) in DONE_STATES for n in targets):
        post.meta["status"] = "done"
        post.save()
        PUBLISHED.mkdir(parents=True, exist_ok=True)
        dest = PUBLISHED / post.slug
        shutil.move(str(post.dir), str(dest))
        post.dir = dest  # 之后再 save 也写到新位置，不会在 drafts 里留下空壳
        print(f"  全部平台已完成，已移到 {dest}")
    else:
        post.save()


def cmd_publish(args, platforms) -> int:
    only = args.platform or None
    if args.all_ready:
        posts = [p for p in all_drafts() if p.meta.get("status") == "ready"]
    elif args.post:
        posts = [Post.load(args.post)]
    else:
        print("请指定稿子，或用 --all-ready")
        return 2
    ok = True
    for p in posts:
        print(f"发布 {p.slug}")
        ok = publish_one(p, platforms, only, args.force) and ok
    return 0 if ok else 1


def mark(post: Post, platform: str, state: str, url: str, platforms: dict) -> bool:
    """登记某平台的状态（mark 命令和 upload 命令共用）。"""
    if platform not in (post.meta.get("platforms") or []):
        print(f"{platform} 不在这篇稿子的 platforms 里")
        return False
    post.record(platform, state, url=url or "")
    print(f"已登记 {post.slug} → {platforms[platform]['name']}：{state}")
    finalize(post)
    return True


def cmd_mark(args, platforms):
    post = Post.load(args.post)
    return 0 if mark(post, args.platform, args.state, args.url, platforms) else 1


def cmd_paste(args, platforms) -> int:
    """输出浏览器填稿要用的 JSON：标题、摘要、正文 HTML、封面和正文图片的绝对路径。"""
    import json

    data = paste_data(Post.load(args.post), args.platform, out=args.out)
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0


def paste_data(post: Post, name: str, out=None) -> dict:
    """浏览器填稿用的数据（paste 命令和 upload 命令共用）。out 不为空时把正文 HTML 另存为文件。"""
    import re

    from .adapters.export import render_html

    body = post.body_for(name)
    images: list[str] = []

    def _replace_local_img(m: re.Match) -> str:
        rel = m.group(1)
        if rel.startswith("http"):
            return m.group(0)
        idx = len(images)
        images.append(str(post.path(rel)))
        return f"\n\n[[IMG_{idx}]]\n\n"

    body_no_img = re.sub(r"!\[[^\]]*\]\(([^)\s]+)\)", _replace_local_img, body)
    body_no_img = re.sub(r"<!--.*?-->", "", body_no_img, flags=re.S)
    html = render_html(body_no_img)
    if name in ("wechat_mp", "baijiahao"):
        # 这两个平台不允许外链：[文字](url) → 文字：url
        body_links = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                            lambda m: m.group(2) if m.group(1) in ("查看原文", "原文", "链接") else f"{m.group(1)}：{m.group(2)}",
                            body_no_img)
        html = render_html(body_links)
    if name in ("wechat_mp", "baijiahao"):  # 用户偏好：小标题一律用带颜色的样式
        from .adapters.export import wechat_style

        html = wechat_style(html)
    if out:
        from pathlib import Path as _P

        _P(out).parent.mkdir(parents=True, exist_ok=True)
        _P(out).write_text(html, encoding="utf-8")
    return {
        "post": post.slug,
        "platform": name,
        "title": post.title_for(name),
        "digest": str(post.meta.get("digest", "")),
        "tags": post.tags_for(name),
        "html": html,
        "text": body_no_img.strip(),
        "cover": (lambda c: str(post.path(c)) if c else None)(post.variant(name).get("cover") or post.meta.get("cover")),
        "body_images": images,
        "images": [str(post.path(i)) for i in post.meta.get("images") or []],
        "ai_generated": bool(post.meta.get("ai_generated", True)),
    }


def cmd_login(args, _platforms) -> int:
    from .upload import run_login

    return run_login(args.platforms)


def cmd_upload(args, platforms) -> int:
    from .upload import run_upload

    return run_upload(Post.load(args.post), args.platforms, platforms,
                      force=args.force, yes=args.yes, keep_open=args.keep_open,
                      publish=args.publish)


def cmd_wechat_check(_args, _platforms) -> int:
    from .adapters import wechat_mp
    from .post import load_env

    try:
        wechat_mp.get_token(load_env())
    except Exception as e:
        print(f"✗ 公众号接口连不通：{e}")
        return 1
    print("✓ 公众号接口连通，AppID、Secret、IP 白名单都没问题")
    return 0


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="publisher", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("wechat-check")
    pp = sub.add_parser("paste")
    pp.add_argument("post")
    pp.add_argument("platform")
    pp.add_argument("--out", help="把正文 HTML 另存为文件（浏览器填稿时用 file_upload 传入页面）")
    for name in ("check", "export"):
        sub.add_parser(name).add_argument("post")
    p = sub.add_parser("publish")
    p.add_argument("post", nargs="?")
    p.add_argument("-p", "--platform", action="append", help="只发这个平台，可重复")
    p.add_argument("--all-ready", action="store_true")
    p.add_argument("--force", action="store_true", help="忽略 status 和校验")
    m = sub.add_parser("mark")
    m.add_argument("post")
    m.add_argument("platform")
    m.add_argument("url", nargs="?")
    m.add_argument("--state", default="published", choices=["published", "drafted", "failed"],
                   help="drafted=已存进平台草稿箱，published=已正式发表（默认）")
    lg = sub.add_parser("login", help="打开登录页，由用户自己登录；登好后关掉浏览器窗口")
    lg.add_argument("platforms", nargs="*", help="wechat_mp / zhihu / baijiahao，默认全部")
    up = sub.add_parser("upload", help="用 Playwright 存进各平台草稿箱（只存草稿，不点发布）")
    up.add_argument("post")
    up.add_argument("platforms", nargs="*", help="只传这些平台，默认稿子里所有支持的平台")
    up.add_argument("-y", "--yes", action="store_true", help="不再询问确认（已经给用户看过清单时用）")
    up.add_argument("--force", action="store_true", help="忽略 status/校验，已存过草稿的平台也重新存")
    up.add_argument("--keep-open", action="store_true", help="做完后浏览器保持打开，关窗口才退出")
    up.add_argument("--publish", action="store_true",
                    help="存完草稿后直接公开发布（公众号需管理员扫码）。不加时只存草稿")
    args = ap.parse_args()

    platforms = load_platforms()
    fn = {"list": cmd_list, "check": cmd_check, "export": cmd_export, "publish": cmd_publish, "mark": cmd_mark, "wechat-check": cmd_wechat_check, "paste": cmd_paste, "login": cmd_login, "upload": cmd_upload}[args.cmd]
    return fn(args, platforms) or 0


if __name__ == "__main__":
    sys.exit(main())
