"""百家号：照 .claude/skills/publish/platforms/baijiahao.md 翻译。"""
from __future__ import annotations

import re
import time

from .base import (check_blocked, click_text, find_text, human_pause, human_type, mark_js, safe_click, wait_text,
                   wait_until)

NAME = "baijiahao"
LOGIN_URL = "https://baijiahao.baidu.com/"
EDIT = "https://baijiahao.baidu.com/builder/rc/edit?type=news"
UE = "window.UE_V2 && UE_V2.instants && UE_V2.instants.ueditorInstant0"

_TITLE_JS = """
  const c = [...document.querySelectorAll('[placeholder],[data-placeholder]')]
    .filter(e => /请输入标题/.test(e.getAttribute('placeholder') || e.getAttribute('data-placeholder') || ''));
  if (c.length) return c[0];
  const N = s => (s || '').replace(/[\\s\\u200b-\\u200d\\ufeff]+/g, '');
  return [...document.querySelectorAll('*')].filter(e => /^请输入标题/.test(N(e.innerText)) && e.offsetWidth)
    .filter((e, _, a) => !a.some(o => o !== e && e.contains(o)))[0] || null;
"""


def is_logged_in(page) -> bool:
    return "login" not in page.url and "passport" not in page.url and bool(page.evaluate(f"() => !!({UE})"))


def _close_popups(page):
    for t in ("我知道了", "知道了", "跳过"):
        loc = find_text(page, t)
        if loc:
            safe_click(loc, label=t)
            time.sleep(0.3)
    page.keyboard.press("Escape")


def _title_text(page) -> str:
    return page.evaluate("""() => { const c = [...document.querySelectorAll('[placeholder],[data-placeholder]')]
        .filter(e => /请输入标题/.test(e.getAttribute('placeholder') || e.getAttribute('data-placeholder') || ''));
        const e = c[0]; if (!e) return ''; return (e.value ?? e.innerText ?? '').trim(); }""")


def upload(ctx, page, data: dict, step) -> dict:
    with step("打开发文页并确认已登录"):
        page.goto(EDIT)
        try:
            wait_until(lambda: is_logged_in(page), timeout=25, what="正文编辑器 UE_V2 加载完成")
        except TimeoutError:
            check_blocked(page, NAME, always=True)
        time.sleep(1)
        _close_popups(page)

    with step("填标题"):
        # 2026-11 实测：标题框换成了 Lexical 编辑器（.input-box 里的 [data-lexical-editor]），占位文字盖在上面点不到
        # 标题框是输入框不是按钮，直接点（标题里可能有“发布”二字，不能走 safe_click 的按钮检查）
        # 页面会恢复上次没存的草稿，所以先全选再输入，覆盖掉旧标题
        box = page.locator(".input-box [data-lexical-editor]").first
        target = box if box.count() else mark_js(page, _TITLE_JS)
        human_type(target, data["title"], clear=True)
        got = (box.inner_text().strip() if box.count() else _title_text(page))
        if got != data["title"]:
            target.click()
            page.keyboard.press("Control+A")
            page.keyboard.insert_text(data["title"])
            got = (box.inner_text().strip() if box.count() else _title_text(page))
        if got != data["title"]:
            raise AssertionError(f"标题框内容不对：{got[:40]!r}")

    with step("用 UEditor setContent 写入正文"):
        human_pause(0.3, 0.7)
        n = page.evaluate(f"""(html) => {{ const ed = UE_V2.instants.ueditorInstant0;
            ed.setContent(html); ed.fireEvent('contentchange'); return ed.getContentTxt().length; }}""", data["html"])
        if n <= 0:
            raise AssertionError("正文写入后字数为 0")
        print(f"      正文 {n} 字")

    images_uploaded = 0
    if data.get("body_images"):
        with step(f"上传 {len(data['body_images'])} 张正文配图"):
            def _ue_img_count() -> int:
                return page.evaluate("""() => {
                    const ed = UE_V2.instants.ueditorInstant0;
                    return [...ed.document.body.querySelectorAll('img')].filter(im => {
                        const s = (im.getAttribute('src') || im.src || '').trim();
                        return /^https?:\\/\\//i.test(s) && (!im.complete || im.naturalWidth > 20);
                    }).length;
                }""")

            for i, img_path in enumerate(data["body_images"]):
                token = f"[[IMG_{i}]]"
                before = _ue_img_count()
                ok = page.evaluate("""(tok) => {
                    const ed = UE_V2.instants.ueditorInstant0;
                    const doc = ed.document;
                    const p = [...doc.body.querySelectorAll('p, div')].find(x => (x.textContent || '').trim() === tok);
                    if (!p) return false;
                    p.textContent = '\u200b';
                    ed.focus();
                    const rng = ed.selection.getRange();
                    rng.setStart(p.firstChild, 0).collapse(true).select(true);
                    return true;
                }""", token)
                if not ok:
                    raise AssertionError(f"百家号正文中没找到图片占位符 {token}")
                human_pause(0.25, 0.5)
                safe_click(page.locator(".edui-for-insertimage").first, label="插入图片")
                inp = wait_until(lambda: mark_js(page, """
                    const list = [...document.querySelectorAll('input[type=file]')].filter(i => /image/i.test(i.accept || ''));
                    return list[list.length - 1] || null;
                """), timeout=15, what="正文插图弹窗出现（image file-input）")
                inp.set_input_files(img_path)
                confirm = page.get_by_role("button", name=re.compile(r"^\s*确\s*[认定]")).last
                confirm.wait_for(state="visible", timeout=30_000)
                wait_until(lambda: confirm.is_enabled(), timeout=30, what="正文插图“确认”按钮可点")
                time.sleep(1.0)
                safe_click(confirm, label="确认")
                wait_until(lambda b=before: _ue_img_count() > b, timeout=45,
                           what=f"第 {i + 1} 张正文配图插入百家号正文")
                page.evaluate("() => UE_V2.instants.ueditorInstant0.fireEvent('contentchange')")
                images_uploaded += 1
                print(f"      已插入正文配图 {i + 1}/{len(data['body_images'])}")
                human_pause(0.6, 1.2)
            leftover = page.evaluate("() => UE_V2.instants.ueditorInstant0.getContentTxt().includes('[[IMG_')")
            if leftover:
                raise AssertionError("正文中仍有未替换的图片占位符 [[IMG_...]]")

    if data.get("cover"):
        with step("封面：选择封面 → 本地上传 → 确定"):
            pick = wait_text(page, "选择封面", timeout=10)
            safe_click(pick, label="选择封面")
            # 正文无图时按钮文字是“点击本地上传”，正文有图时左下角按钮文字是“本地上传”
            wait_text(page, "免费正版图库", exact=False, timeout=15)
            def _modal_img_count() -> int:
                return page.evaluate("""() => {
                    const m = [...document.querySelectorAll('.cheetah-modal, [role=dialog], div')].filter(
                        e => e.offsetWidth && /免费正版图库/.test(e.innerText || '') && /封面预览/.test(e.innerText || '')
                    ).pop();
                    return m ? [...m.querySelectorAll('img')].filter(im => im.naturalWidth > 20).length : 0;
                }""")
            before_thumbs = _modal_img_count()
            inp = wait_until(lambda: mark_js(page, """
              const N = s => (s || '').replace(/[\\s\\u200b-\\u200d\\ufeff+]+/g, '');
              const label = [...document.querySelectorAll('*')].filter(e => N(e.innerText).includes('本地上传') && !N(e.innerText).includes('正文/本地上传') && e.offsetWidth).pop();
              for (let p = label; p; p = p.parentElement) { const i = p.querySelector('input[type=file]'); if (i) return i; }
              const anyImg = [...document.querySelectorAll('input[type=file]')].filter(i => /image/i.test(i.accept || ''));
              return anyImg[anyImg.length - 1] || null; """), timeout=15, what="封面弹窗的本地上传 file-input")
            inp.set_input_files(data["cover"])
            # 等新上传的封面图出现在弹窗里（避免正文有图时旧的“确定(1)”立刻被点掉）
            wait_until(lambda: _modal_img_count() > before_thumbs, timeout=30, what="本地封面图片上传完成")
            # 按钮文字是“确定 (1)”（括号里是选中张数）
            ok = page.get_by_role("button", name=re.compile(r"^\s*确\s*定")).last
            ok.wait_for(state="visible", timeout=30_000)
            wait_until(lambda: ok.is_enabled(), timeout=30, what="“确定”按钮可点（图片上传完成）")
            time.sleep(1.5)  # 等裁切框加载完
            safe_click(ok, label="确定")
            wait_until(lambda: not find_text(page, "免费正版图库", exact=False), timeout=20, what="封面弹窗关闭")
            # 确定后封面区会先转圈再出图，等图真正加载出来（标签文字是“* 设置封面 ?”）
            wait_until(lambda: page.evaluate("""() => { const N = s => (s || '').replace(/[\\s\\u200b-\\u200d\\ufeff*?]+/g, '');
                const lab = [...document.querySelectorAll('*')].filter(e => e.offsetWidth && N(e.innerText) === '设置封面').pop();
                for (let p = lab, i = 0; p && i < 6; p = p.parentElement, i++)
                  if ([...p.querySelectorAll('img')].some(im => im.src && im.complete && im.naturalWidth > 50 && !/svg|icon/.test(im.src))
                      || [...p.querySelectorAll('*')].some(e => /url\\(/.test(getComputedStyle(e).backgroundImage))) return true;
                return false; }"""), timeout=30, what="封面区显示出图片")

    if data.get("ai_generated"):
        with step("勾选“采用AI生成内容”"):
            lab = wait_text(page, "采用AI生成内容", exact=False, timeout=10)
            lab.scroll_into_view_if_needed()
            checked = lambda: lab.evaluate("""e => { for (let p = e, i = 0; p && i < 4; p = p.parentElement, i++) {
                const c = p.querySelector('input[type=checkbox]'); if (c) return c.checked;
                if (/checked/.test(p.className)) return true; } return false; }""")
            if not checked():
                safe_click(lab, label="采用AI生成内容")
            wait_until(checked, timeout=5, what="“采用AI生成内容”已勾选")

    with step("点“存草稿”"):
        click_text(page, "存草稿")
        wait_until(lambda: "article_id=" in page.url or find_text(page, "内容已存入草稿箱", exact=False),
                   timeout=30, what="出现“内容已存入草稿箱”或地址带上 article_id")
        wait_until(lambda: "article_id=" in page.url, timeout=10, what="地址带上 article_id")

    return {"url": page.url, "page": page, "shown": page.url, "images_uploaded": images_uploaded}


def publish(ctx, page, data: dict, step, res: dict) -> str:
    """仅 upload --publish 时调用。⚠ 百家号的发布流程手册里没实测过，第一次用要盯着看。"""
    from .base import PUBLISH_OK, publish_click

    with step("点底部“发布”"):
        btn = page.get_by_role("button", name="发布", exact=True).last
        publish_click(btn, label="发布")
    with step("处理确认弹窗并等待发布成功"):
        def done():
            # 有二次确认弹窗时，只点 PUBLISH_OK 里的按钮（publish_click 会拒绝其他按钮）
            for name in sorted(PUBLISH_OK):
                b = page.locator(".cheetah-modal:visible, [role=dialog]:visible").get_by_role("button", name=name, exact=True)
                if b.count():
                    publish_click(b.last, label=name)
                    return False
            return ("/builder/rc/content" in page.url or "/builder/rc/edit" not in page.url
                    or find_text(page, "发布成功", exact=False) or find_text(page, "提交成功", exact=False))
        wait_until(done, timeout=40, interval=1, what="跳到内容管理页或出现“发布成功”")
    return res["url"]
