"""python -m publisher upload / login：用 Playwright 把稿子存进各平台草稿箱。

只存草稿，绝不点发布（见 base.py 的 guard）。每个平台一个 adapter，照
.claude/skills/publish/platforms/<平台>.md 的实测步骤翻译。
"""
from __future__ import annotations

import importlib

from ..post import OUT, Post
from .base import ForbiddenClick, LoginRequired, StepFailed, Steps, human_pause, launch

ADAPTERS = ("wechat_mp", "zhihu", "baijiahao")


def _adapter(name: str):
    return importlib.import_module(f".{name}", __name__)


def _sync_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("还没装 Playwright：pip install -r requirements.txt（本机已装 Edge 即可，不用 playwright install）")
    return sync_playwright


def run_login(names: list[str]) -> int:
    names = names or list(ADAPTERS)
    bad = [n for n in names if n not in ADAPTERS]
    if bad:
        print(f"不支持的平台：{', '.join(bad)}（可选：{', '.join(ADAPTERS)}）")
        return 2
    with _sync_playwright()() as pw:
        ctx = launch(pw)
        pages = list(ctx.pages)
        for i, n in enumerate(names):
            page = pages[i] if i < len(pages) else ctx.new_page()
            page.goto(_adapter(n).LOGIN_URL)
        print("已打开登录页：" + "、".join(names))
        print("请在浏览器里自己扫码或登录（脚本不碰密码和验证码）。都登好后，直接关掉这个浏览器窗口即可。")
        ctx.wait_for_event("close", timeout=0)
    print("浏览器已关闭，登录状态保存在 cookies/browser-profile/。")
    return 0


def run_upload(post: Post, names: list[str], platforms: dict, *, force=False, yes=False, keep_open=False,
               publish=False) -> int:
    from ..__main__ import SKIP_STATES, mark, paste_data
    from ..post import check

    targets = [n for n in (post.meta.get("platforms") or []) if n in ADAPTERS]
    if names:
        bad = [n for n in names if n not in targets]
        if bad:
            print(f"这篇稿子的 platforms 里没有、或不支持脚本上传：{', '.join(bad)}（支持：{', '.join(ADAPTERS)}）")
            return 2
        targets = [n for n in targets if n in names]
    if post.meta.get("status") != "ready" and not force:
        print(f"跳过 {post.slug}：status 不是 ready（确认无误后改成 ready，或加 --force）")
        return 1
    issues = check(post, platforms)
    if issues and not force:
        print(f"跳过 {post.slug}：校验没通过，先运行 python -m publisher check {post.slug}")
        return 1

    todo = []
    skip = {"published"} if publish else SKIP_STATES
    for n in targets:
        st = post.platform_state(n)
        if st in skip and not force:
            print(f"  {platforms[n]['name']}: 已是 {st}，跳过（要重新做一份加 --force）")
        else:
            if publish and st == "drafted":
                print(f"  {platforms[n]['name']}: 之前存过草稿，这次会新建一份并发布，旧草稿请自己删")
            todo.append(n)
    if not todo:
        print("没有要处理的平台")
        return 0

    ai = "会声明" if post.meta.get("ai_generated", True) else "稿子标记为非 AI 生成，不声明"
    if publish:
        print(f"⚠ 将把《{post.meta.get('title', post.slug)}》**直接公开发布**到：" + "、".join(platforms[n]["name"] for n in todo))
        print(f"（AI 生成声明：{ai}；公众号发表需要管理员手机扫码；不会点定时发布、原创）")
    else:
        print(f"将把《{post.meta.get('title', post.slug)}》存进草稿箱：" + "、".join(platforms[n]["name"] for n in todo))
        print(f"（只存草稿，不会点发布；AI 生成声明：{ai}）")
    if not yes:
        if input("确认开始？[y/N] ").strip().lower() not in ("y", "yes"):
            print("已取消")
            return 1

    out_dir = OUT / post.slug
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []  # (平台, 结果, 说明)
    with _sync_playwright()() as pw:
        ctx = launch(pw)
        first = ctx.pages[0] if ctx.pages else ctx.new_page()
        for i, n in enumerate(todo):
            if i > 0:
                human_pause(2.0, 4.5)
            label = platforms[n]["name"]
            print(f"\n▶ {label}")
            page = first if i == 0 else ctx.new_page()
            step = Steps(n)
            data = paste_data(post, n, out=out_dir / f"{n}.html")
            try:
                res = _adapter(n).upload(ctx, page, data, step)
                note = "已存草稿"
                total_imgs = len(data["body_images"])
                uploaded_imgs = int(res.get("images_uploaded", 0))
                missing_imgs = max(0, total_imgs - uploaded_imgs)
                if missing_imgs:
                    step.warn(f"正文里有 {missing_imgs} 张本地配图没有自动上传，请在编辑页手动补")
                elif total_imgs:
                    note += f"（已自动上传 {uploaded_imgs} 张正文配图）"
                if step.warnings:
                    note += "；" + "；".join(step.warnings)
                ok_shot = out_dir / f"upload-{n}-ok.png"
                try:  # 存草稿成功的证据
                    res["page"].screenshot(path=str(ok_shot))
                    note += f"  截图：{ok_shot.name}"
                except Exception:
                    pass
                mark(post, n, "drafted", res["url"], platforms)
                if not publish:
                    results.append((label, "✓ 已存草稿", res.get("shown") or res["url"], note))
                    continue
                if missing_imgs:  # 正文配图没传齐，发出去就是残缺的，只留草稿
                    results.append((label, "△ 只存了草稿", res.get("shown") or res["url"],
                                    "正文配图还没补齐，没有发布；补完图后在平台上自己点发布"))
                    continue
                human_pause(1.2, 2.5)
                pub_url = _adapter(n).publish(ctx, res["page"], data, step, res)
                pub_shot = out_dir / f"upload-{n}-published.png"
                try:
                    res["page"].screenshot(path=str(pub_shot))
                except Exception:
                    pass
                mark(post, n, "published", pub_url, platforms)
                results.append((label, "✓ 已发布", pub_url, f"截图：{pub_shot.name}"))
            except Exception as e:
                shot = out_dir / f"upload-{n}-fail.png"
                where = getattr(e, "step", step.current)
                for p in reversed(ctx.pages):  # 截出错时最前面的那个页（公众号编辑器在新标签页）
                    try:
                        p.screenshot(path=str(shot), full_page=False)
                        break
                    except Exception:
                        continue
                kind = ("需要登录" if isinstance(e, LoginRequired) else
                        "拦截了危险点击" if isinstance(e, ForbiddenClick) else "失败")
                msg = str(e.err if isinstance(e, StepFailed) else e).split("\nCall log")[0].strip()
                print(f"  ✗ {label} 在「{where}」这一步{kind}：{msg}")
                print(f"    截图：{shot}")
                results.append((label, f"✗ {kind}", f"步骤：{where}", f"{msg[:120]}  截图：{shot.name}"))

        _summary(results)
        if keep_open:
            print("\n浏览器保持打开，方便检查草稿；检查完关掉窗口即可。")
            ctx.wait_for_event("close", timeout=0)
        else:
            ctx.close()
    return 0 if all(r[1].startswith("✓") for r in results) else 1


def _summary(rows):
    print("\n==== 上传汇总 ====")
    w = max(len(r[0]) for r in rows) + 2
    for name, res, link, note in rows:
        print(f"{name:<{w}}{res:<10}{link}")
        if note and note != "已存草稿":
            print(f"{'':<{w}}{'':<10}{note}")
    if any("已存草稿" in r[1] or "只存了草稿" in r[1] for r in rows):
        print("提醒：标为“已存草稿”的平台还没发布，请到平台检查后自己点“发布 / 发表”。")
