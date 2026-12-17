"""知乎：照 .claude/skills/publish/platforms/zhihu.md 翻译。"""
from __future__ import annotations

import re
import time

from .base import (check_blocked, click_text, count_uploaded_imgs, find_text, html_text_len, human_pause, human_type,
                   mark_js, paste_html, paste_image_file, safe_click, select_token_and_clear, wait_text, wait_until)

NAME = "zhihu"
LOGIN_URL = "https://www.zhihu.com/signin"
WRITE = "https://zhuanlan.zhihu.com/write"
EDITOR = ".public-DraftEditor-content"
TITLE = "textarea[placeholder*='请输入标题']"


def is_logged_in(page) -> bool:
    return "signin" not in page.url and page.locator(EDITOR).count() > 0


def upload(ctx, page, data: dict, step) -> dict:
    with step("打开写文章页并确认已登录"):
        page.goto(WRITE)
        try:
            wait_until(lambda: is_logged_in(page), timeout=20, what="出现正文编辑器")
        except TimeoutError:
            check_blocked(page, NAME, always=True)

    with step("填标题"):
        t = page.locator(TITLE).first
        human_type(t, data["title"], clear=True)
        if t.input_value() != data["title"]:
            t.fill(data["title"])
        if t.input_value() != data["title"]:
            raise AssertionError("标题没填进去")

    with step("模拟粘贴正文 HTML"):
        want = html_text_len(data["html"])
        page.locator(EDITOR).first.click()
        human_pause(0.25, 0.55)
        paste_html(page, EDITOR, 0, data["html"])
        n = wait_until(lambda: (lambda k: k if k >= want * 0.9 else 0)(
            page.evaluate(f"() => document.querySelector('{EDITOR}').innerText.replace(/\\s+/g,'').length")),
            timeout=20, what=f"正文字数达到约 {want}")
        print(f"      正文 {n} 字（预期约 {want}）")

    images_uploaded = 0
    if data.get("body_images"):
        with step(f"上传 {len(data['body_images'])} 张正文配图"):
            for i, img_path in enumerate(data["body_images"]):
                before = count_uploaded_imgs(page, EDITOR, 0)
                select_token_and_clear(page, EDITOR, 0, f"[[IMG_{i}]]")
                paste_image_file(page, EDITOR, 0, img_path)
                def _wait_img(b=before):
                    if count_uploaded_imgs(page, EDITOR, 0) > b:
                        return True
                    retry = find_text(page, "重试", exact=True)
                    if retry:
                        try:
                            retry.click(timeout=2000)
                            human_pause(1.0, 1.5)
                        except Exception:
                            pass
                    return False

                wait_until(_wait_img,
                           timeout=75, what=f"第 {i + 1} 张正文配图上传到知乎图床")
                images_uploaded += 1
                print(f"      已插入正文配图 {i + 1}/{len(data['body_images'])}")
                human_pause(1.5, 2.5)
            leftover = page.evaluate(f"() => document.querySelector('{EDITOR}').innerText.includes('[[IMG_')")
            if leftover:
                raise AssertionError("正文中仍有未替换的图片占位符 [[IMG_...]]")

    with step("等待自动保存（底部出现“刚刚 · 草稿”）"):
        # 2026-11 实测：写作页地址会一直停在 /write，不再跳到 /p/<id>/edit，所以看底部状态
        wait_until(lambda: re.search(r"/p/\d+/edit", page.url) or find_text(page, "草稿", exact=False, near="刚刚"),
                   timeout=30, what="底部显示“刚刚 · 草稿”")

    def settings_ready():
        return find_text(page, "创作声明")  # 可见才算展开

    with step("展开发布设置"):
        if not settings_ready():
            click_text(page, "发布设置")  # 只展开设置区，ALLOWED 里放行
        wait_until(settings_ready, timeout=10, what="发布设置区展开（看到“创作声明”）")
        find_text(page, "创作声明").scroll_into_view_if_needed()

    if data.get("cover"):
        with step("上传文章封面"):
            # 等“草稿保存中”落稳再传封面，避免草稿同步期间丢弃封面请求
            wait_until(lambda: not find_text(page, "草稿保存中", exact=False), timeout=15, what="草稿保存稳定")
            label = wait_text(page, "添加文章封面", timeout=10)
            label.scroll_into_view_if_needed()
            human_pause(0.4, 0.8)
            box = mark_js(page, """
              const N = s => (s || '').replace(/[\\s\\u200b-\\u200d\\ufeff]+/g, '');
              const lab = [...document.querySelectorAll('*')].filter(e => e.offsetWidth && N(e.innerText) === '添加封面').pop();
              return lab ? lab.parentElement : null; """) or label

            def _has_cover():
                return box.evaluate(
                    "b => [...b.querySelectorAll('img')].some(i => i.complete && i.naturalWidth > 50)"
                    " || [...b.querySelectorAll('*')].some(e => /url\\(/.test(getComputedStyle(e).backgroundImage))"
                )

            for attempt in range(2):
                with page.expect_file_chooser(timeout=10_000) as fc:
                    safe_click(wait_text(page, "添加文章封面", timeout=10), label="添加文章封面")
                fc.value.set_files(data["cover"])
                try:
                    wait_until(_has_cover, timeout=20, what="封面预览出现")
                    break
                except TimeoutError:
                    if attempt == 1:
                        raise
                    human_pause(1.0, 1.8)

    if data.get("ai_generated"):
        with step("创作声明 → 包含 AI 辅助创作"):
            _declare_ai(page)

    with step("确认已自动保存为草稿"):
        time.sleep(3)
        wait_until(lambda: find_text(page, "刚刚", exact=False) or find_text(page, "已保存", exact=False),
                   timeout=20, what="底部显示“刚刚 · 草稿”或“已保存”")

    url = re.sub(r"[?#].*$", "", page.url)
    if not re.search(r"/p/\d+", url):
        with step("在草稿列表里按标题找到编辑链接"):
            lst = ctx.new_page()
            try:
                lst.goto("https://zhuanlan.zhihu.com/drafts")
                url = wait_until(lambda: lst.evaluate(
                    """t => { const a = [...document.querySelectorAll('a')].find(a => a.innerText.trim() === t && /\\/p\\/\\d+/.test(a.href));
                       return a ? a.href : ''; }""", data["title"]), timeout=15, what="草稿列表里出现这篇")
            finally:
                lst.close()
    return {"url": url, "page": page, "shown": url, "images_uploaded": images_uploaded}


def _declare_ai(page):
    want = re.compile(r"AI\s*辅助")
    # 1) 原生 <select>
    sel = mark_js(page, """
      return [...document.querySelectorAll('select')].find(s => [...s.options].some(o => /AI\\s*辅助/.test(o.text))) || null; """)
    if sel is not None:
        label = sel.evaluate("s => [...s.options].find(o => /AI\\s*辅助/.test(o.text)).text")
        sel.select_option(label=label)
        if not want.search(sel.evaluate("s => s.options[s.selectedIndex].text")):
            raise AssertionError("下拉框没选中 AI 辅助")
        return
    # 2) 自绘下拉框：点开“创作声明”旁边的选择框，再点选项
    row = wait_text(page, "创作声明", timeout=10)
    row.scroll_into_view_if_needed()
    # 旁边的“?”会弹出说明框，先关掉；下拉框本身显示当前值“无声明”
    tip = find_text(page, "我知道了")
    if tip:
        safe_click(tip, label="我知道了")
        time.sleep(0.5)
    opener = find_text(page, "无声明", near="创作声明")
    if opener is None:
        raise AssertionError("没找到显示“无声明”的创作声明下拉框")
    safe_click(opener, label="创作声明下拉框")
    opt = wait_text(page, "AI 辅助", exact=False, timeout=10)
    safe_click(opt, label="包含 AI 辅助创作")
    wait_until(lambda: find_text(page, "AI 辅助", exact=False, near="创作声明"), timeout=10, what="创作声明显示 AI 辅助")


def publish(ctx, page, data: dict, step, res: dict) -> str:
    """仅 upload --publish 时调用。同时监听发布接口返回、页面提示和地址跳转，避免发完跳转查看页触发 40362 时误报失败。"""
    from .base import publish_click

    fallback_url = re.sub(r"/edit/?$", "", re.sub(r"[?#].*$", "", res.get("url") or ""))
    # 实测：停留在 /write 页直接点“发布”在多图场景下容易卡在“发布中...”；先跳到已存好的 /p/<id>/edit 页再点“发布”极稳
    edit_url = res.get("url") or ""
    if "/write" in page.url and re.search(r"/p/\d+", edit_url):
        with step("跳转到已保存草稿编辑页（避开 /write 页发布卡死）"):
            page.goto(edit_url)
            wait_until(lambda: page.get_by_role("button", name="发布", exact=True).count() > 0,
                       timeout=20, what="草稿编辑页加载出“发布”按钮")
            human_pause(0.8, 1.5)
    api_state = {"ok": False, "url": ""}

    def _on_resp(resp):
        try:
            if resp.status == 200 and re.search(r"/api/.*publish", resp.url, re.I):
                api_state["ok"] = True
                m = re.search(r"/articles/(\d+)", resp.url)
                if m:
                    api_state["url"] = f"https://zhuanlan.zhihu.com/p/{m.group(1)}"
        except Exception:
            pass

    page.on("response", _on_resp)
    try:
        with step("点底部“发布”"):
            btn = page.get_by_role("button", name="发布", exact=True).last
            publish_click(btn, label="发布")
        with step("确认发布成功（监听接口返回 / 地址变成 /p/<id>）"):
            def check_done():
                cur = re.sub(r"[?#].*$", "", page.url)
                if re.search(r"/p/\d+/?$", cur):
                    return cur
                if api_state["ok"]:
                    return api_state["url"] or fallback_url or cur
                if find_text(page, "发布成功", exact=False):
                    return fallback_url or cur
                return ""

            url = wait_until(check_done, timeout=60, what="发布接口返回 200、出现“发布成功”或地址变成 /p/<id>")
    finally:
        page.remove_listener("response", _on_resp)
    return url
