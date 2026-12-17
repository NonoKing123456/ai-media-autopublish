"""公众号：照 .claude/skills/publish/platforms/wechat_mp.md 翻译。"""
from __future__ import annotations

import re
import time

from .base import (check_blocked, clean_url, click_text, count_uploaded_imgs, find_text, html_text_len, human_pause,
                   human_type, mark_js, paste_html, paste_image_file, safe_click, select_token_and_clear, wait_text,
                   wait_until)

NAME = "wechat_mp"
LOGIN_URL = "https://mp.weixin.qq.com/"
HOME = "https://mp.weixin.qq.com/"


def is_logged_in(page) -> bool:
    return "token=" in page.url


def _close_tips(page, rounds=5):
    """关掉编辑器里的功能介绍弹窗（“我知道了”等）。"""
    for _ in range(rounds):
        loc = find_text(page, "我知道了") or find_text(page, "知道了")
        if not loc:
            return
        safe_click(loc, label="我知道了")
        time.sleep(0.5)


def upload(ctx, page, data: dict, step) -> dict:
    with step("打开公众号首页并确认已登录"):
        page.goto(HOME)
        try:
            wait_until(lambda: is_logged_in(page), timeout=15, what="跳转到带 token 的后台首页")
        except TimeoutError:
            check_blocked(page, NAME, always=True)
        wait_text(page, "新的创作", timeout=15)

    with step("新的创作 → 文章（编辑器在新标签页打开）"):
        entry = mark_js(page, """
          const N = s => (s || '').replace(/[\\s\\u200b-\\u200d\\ufeff]+/g, '');
          const c = [...document.querySelectorAll('*')].filter(e => N(e.innerText) === '文章' && e.offsetWidth);
          return c.find(e => { let p = e; for (let i = 0; i < 6 && p; i++, p = p.parentElement)
            if (N(p.innerText).includes('新的创作')) return true; return false; }) || null;
        """)
        with ctx.expect_page(timeout=20_000) as info:
            safe_click(entry, label="文章")
        ed = info.value
        ed.wait_for_load_state("domcontentloaded")
        wait_until(lambda: ed.locator(".ProseMirror").count() >= 2, timeout=30, what="编辑器加载出标题和正文两个 .ProseMirror")
        _close_tips(ed)

    with step("填标题"):
        title = ed.locator(".ProseMirror").nth(0)
        human_type(title, data["title"], clear=True)
        got = title.inner_text().strip()
        if got != data["title"]:
            raise AssertionError(f"标题框内容不对：{got[:40]!r}")

    with step("粘贴正文 HTML 到 .ProseMirror[1]"):
        want = html_text_len(data["html"])
        ed.locator(".ProseMirror").nth(1).click()
        human_pause(0.25, 0.55)
        paste_html(ed, ".ProseMirror", 1, data["html"])
        n = wait_until(lambda: (lambda k: k if k >= want * 0.9 else 0)(
            ed.evaluate("() => document.querySelectorAll('.ProseMirror')[1].innerText.replace(/\\s+/g,'').length")),
            timeout=15, what=f"正文字数达到约 {want}")
        print(f"      正文 {n} 字（预期约 {want}）")
        if ed.locator(".ProseMirror").nth(0).inner_text().strip() != data["title"]:
            raise AssertionError("标题框被改动了，正文可能贴进了标题")
        # 出现“检测到Markdown语法”横条时不点“转换”，保持原样即可

    images_uploaded = 0
    if data.get("body_images"):
        with step(f"上传 {len(data['body_images'])} 张正文配图"):
            for i, img_path in enumerate(data["body_images"]):
                before = count_uploaded_imgs(ed, ".ProseMirror", 1)
                select_token_and_clear(ed, ".ProseMirror", 1, f"[[IMG_{i}]]")
                paste_image_file(ed, ".ProseMirror", 1, img_path)
                wait_until(lambda b=before: count_uploaded_imgs(ed, ".ProseMirror", 1) > b,
                           timeout=45, what=f"第 {i + 1} 张正文配图上传到微信图床")
                images_uploaded += 1
                print(f"      已插入正文配图 {i + 1}/{len(data['body_images'])}")
                human_pause(0.6, 1.2)
            leftover = ed.evaluate("() => document.querySelectorAll('.ProseMirror')[1].innerText.includes('[[IMG_')")
            if leftover:
                raise AssertionError("正文中仍有未替换的图片占位符 [[IMG_...]]")

    with step("展开文章设置"):
        if not ed.locator("textarea[placeholder*='选填']").count():
            click_text(ed, "文章设置")
        wait_until(lambda: ed.locator("textarea[placeholder*='选填']").count(), timeout=10, what="摘要框出现")

    if data.get("digest"):
        with step("填摘要"):
            box = ed.locator("#js_description, textarea[placeholder*='选填']").first
            human_type(box, data["digest"], clear=True)  # 计数器靠按键事件更新，fill 不会触发
            if box.input_value() != data["digest"]:
                raise AssertionError("摘要没填进去")

    if data.get("cover"):
        with step("封面：从图片库选择 → 上传 → 下一步 → 确认"):
            # 页面上有多个 .js_cover_opr，前两个是隐藏的；空封面时可见的是 #js_cover_null
            area = wait_text(ed, "拖拽或选择封面", timeout=10)
            area.scroll_into_view_if_needed()
            with _suppress():
                area.hover()
            pick = mark_js(ed, """
              const groups = [...document.querySelectorAll('#js_cover_null, .js_cover_opr')];
              groups.sort((a, b) => (b.offsetWidth > 0) - (a.offsetWidth > 0));   // 可见的排前面
              for (const box of groups)
                for (const a of box.querySelectorAll('a.js_imagedialog, a')) if (a.innerText.trim() === '从图片库选择') return a;
              return null; """)
            safe_click(pick, js=True, label="从图片库选择")  # 按坐标点容易误点到“原创”
            dlg_sel = ".weui-desktop-dialog:visible"
            wait_until(lambda: ed.locator(f"{dlg_sel} input[type=file]").count(), timeout=15, what="图片库弹窗出现")
            ed.locator(f"{dlg_sel} input[type=file]").first.set_input_files(data["cover"])
            nxt = wait_text(ed, "下一步", timeout=10, root=None)
            # 新上传的图会自动选中；“下一步”还不可用时，手动点第一张图
            def ready():
                return not ed.evaluate("e => e.closest('button')?.className.includes('disabled') ?? false", nxt.element_handle())
            try:
                wait_until(ready, timeout=30, what="图片上传完成并被选中")
            except TimeoutError:
                first = mark_js(ed, "return document.querySelector('.weui-desktop-dialog .weui-desktop-img-picker__item') ")
                safe_click(first, label="第一张图片")
                wait_until(ready, timeout=10, what="选中图片后“下一步”可点")
            safe_click(find_text(ed, "下一步"), label="下一步")
            safe_click(wait_text(ed, "确认", timeout=15), label="确认")
            wait_until(lambda: not ed.locator(f"{dlg_sel}").count(), timeout=20, what="封面弹窗关闭")
            has = ed.evaluate("""() => [...document.querySelectorAll('.js_cover_opr')].some(b => {
                const root = b.parentElement || b;
                return [...root.querySelectorAll('*')].some(e => /url\\(/.test(getComputedStyle(e).backgroundImage)
                  || (e.tagName === 'IMG' && /mmbiz|qpic/.test(e.src))); })""")
            if not has:
                raise AssertionError("封面区没看到图片")

    if data.get("ai_generated"):
        with step("创作来源 → 内容由AI生成"):
            # 页面上有隐藏的同名行；只取可见的、文字以“创作来源”开头的最小那一行，再点它里面的“未添加”
            opener = mark_js(ed, """
              const N = s => (s || '').replace(/[\\s\\u200b-\\u200d\\ufeff]+/g, '');
              let rows = [...document.querySelectorAll('*')].filter(e => e.offsetWidth && N(e.innerText).startsWith('创作来源')
                 && N(e.innerText).length < 20);
              rows = rows.filter(e => !rows.some(o => o !== e && e.contains(o) && N(o.innerText).includes('未添加')));
              const row = rows.find(e => N(e.innerText).includes('未添加'));
              if (!row) return null;
              const v = [...row.querySelectorAll('*')].filter(e => e.offsetWidth && N(e.innerText) === '未添加').pop();
              return v || row; """)
            if opener is None:
                raise AssertionError("没找到可见的“创作来源 未添加”")
            opener.scroll_into_view_if_needed()
            safe_click(opener, label="创作来源")
            safe_click(wait_text(ed, "内容由AI生成", timeout=10), label="内容由AI生成")
            safe_click(wait_text(ed, "确认", timeout=10), label="确认")
            wait_until(lambda: find_text(ed, "内容由AI生成", near="创作来源"), timeout=10, what="设置区显示“内容由AI生成”")

    with step("保存为草稿"):
        before = ed.url
        click_text(ed, "保存为草稿")
        wait_until(lambda: ("appmsgid=" in ed.url and ed.url != before) or find_text(ed, "手动保存", exact=False)
                   or find_text(ed, "保存成功", exact=False),
                   timeout=30, what="出现“手动保存”记录、“保存成功”提示，或地址带上新的 appmsgid")
        m = re.search(r"appmsgid=(\d+)", ed.url) or re.search(r"appmsgid=(\d+)", before)

    # 编辑页链接里的 token 是会话凭证，不写进稿子；记一个草稿箱入口加 appmsgid
    appmsgid = m.group(1) if m else ""
    return {"url": "https://mp.weixin.qq.com/（草稿箱）" + (f" appmsgid={appmsgid}" if appmsgid else ""),
            "page": ed, "shown": clean_url(ed.url), "images_uploaded": images_uploaded}


class _suppress:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return True


def publish(ctx, ed, data: dict, step, res: dict) -> str:
    """仅 upload --publish 时调用。流程见 wechat_mp.md「补充二」：发表 → 弹窗里发表 → 继续发表 → 管理员扫码。"""
    from .base import publish_click

    with step("点底部“发表”"):
        publish_click(find_text(ed, "发表"), label="发表")
        wait_until(lambda: ed.locator(".weui-desktop-dialog:visible").count(), timeout=15, what="发表弹窗出现")

    with step("弹窗里点“发表”（不碰定时发表、原创）"):
        dlg = ed.locator(".weui-desktop-dialog:visible").last
        publish_click(dlg.get_by_role("button", name="发表", exact=True).last, label="发表")
        # 群发通知二次确认弹窗有时超过 2 秒才渲染，循环等最多 8 秒
        for _ in range(8):
            time.sleep(1)
            try:
                if "appmsg_edit" not in ed.url:
                    break
                cont = find_text(ed, "继续发表")
                if cont:
                    publish_click(cont, label="继续发表")
                    break
            except Exception:
                break

    with step("等待发表完成（含免扫码直发或管理员扫码确认）"):
        def _done():
            try:
                if "appmsg_edit" not in ed.url:
                    return True
                return bool(find_text(ed, "发表成功", exact=False) or find_text(ed, "已发表", exact=False))
            except Exception:
                return "appmsg_edit" not in ed.url

        wait_until(_done, timeout=300, interval=2, what="发表成功（编辑页跳走或出现“发表成功”）")
    return res["url"].replace("（草稿箱）", "（已发表）")
