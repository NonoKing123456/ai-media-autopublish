"""Playwright 公共部分：浏览器、点击保护、登录检测、按文字找元素。

安全约定：
- 默认只存草稿。普通点击都走 safe_click()；按钮文字里有“发布 / 发表 / 定时发布 / 原创”就直接抛异常。
- 只有用户明确用 upload --publish 时，各平台的 publish() 才会通过 publish_click() 点发布按钮；
  publish_click 只放行 PUBLISH_OK 里的按钮，“定时发布”“原创”永远不点。
- 不处理密码、二维码、验证码：遇到就抛 LoginRequired，提示用户先运行 login。
- 不做伪造指纹或绕过验证码；只保留自然的操作节奏（随机停顿、平滑移动鼠标、逐字输入短文本），让交互更稳、给前端框架留足同步时间。设环境变量 PUBLISHER_FAST=1 可跳过停顿。
"""
from __future__ import annotations

import contextlib
import os
import random
import re
import time

from ..post import ROOT

PROFILE = ROOT / "cookies" / "browser-profile"

# 绝不能点的按钮文字。命中任意一个（包含即算）就抛异常。
FORBIDDEN = ("发布", "发表", "定时发布", "原创")
# 含有上面的字但已知安全的按钮（精确匹配）。只是展开设置区，不会发出去。
ALLOWED = {"发布设置"}

# 页面上出现这些字样，说明需要用户本人处理（登录、扫码、验证）
BLOCK_TEXTS = ("扫码登录", "微信扫一扫", "使用账号登录", "安全验证", "请完成验证", "拖动滑块", "短信验证", "请输入验证码")


class LoginRequired(RuntimeError):
    pass


class ForbiddenClick(RuntimeError):
    pass


class StepFailed(RuntimeError):
    def __init__(self, step: str, err: Exception):
        super().__init__(f"[{step}] {type(err).__name__}: {err}")
        self.step = step
        self.err = err


def _norm(s: str) -> str:
    return re.sub(r"[\s\u200b-\u200d\ufeff]+", "", s or "")


def guard(text: str) -> None:
    t = _norm(text)
    if t in ALLOWED:
        return
    for w in FORBIDDEN:
        if w in t:
            raise ForbiddenClick(f"拒绝点击“{text.strip()[:30]}”：含有“{w}”。脚本只存草稿，发布由用户自己点。")


def launch(pw):
    """打开带持久登录状态的本机浏览器（有界面）。默认 Edge，设环境变量 PUBLISHER_BROWSER=chrome 可换成 Chrome。
    注意：用的是 cookies/browser-profile/ 这个独立配置，不共用日常浏览器的登录，要先 login 一次。"""
    import os

    PROFILE.mkdir(parents=True, exist_ok=True)
    channel = os.environ.get("PUBLISHER_BROWSER", "msedge")
    try:
        ctx = pw.chromium.launch_persistent_context(
            str(PROFILE), channel=channel, headless=False, viewport=None, args=["--start-maximized"]
        )
    except Exception as e:
        if "ProcessSingleton" in str(e) or "user data directory is already in use" in str(e):
            raise RuntimeError("cookies/browser-profile 正被另一个 Chrome 窗口占用，先关掉上次 login/upload 打开的窗口") from e
        raise
    ctx.set_default_timeout(15_000)
    return ctx


# ---------- 在页面里按文字找元素 ----------
# 返回“最内层”的匹配元素，跳过编辑器正文（contenteditable）里的内容，避免误中正文文字。
_FIND_JS = r"""
([text, exact, root, hidden, near]) => {
  const N = s => (s || '').replace(/[\s\u200b-\u200d\ufeff]+/g, '');
  const want = N(text);
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const base = root ? document.querySelector(root) : document.body;
  if (!base) return null;
  let all = [...base.querySelectorAll('*')].filter(e => {
    if (e.closest('[contenteditable="true"]') || ['SCRIPT', 'STYLE'].includes(e.tagName)) return false;
    const t = N(e.innerText || e.textContent);
    return exact ? t === want : t.includes(want);
  });
  all = all.filter(e => !all.some(o => o !== e && e.contains(o)));
  if (!hidden) all = all.filter(vis);
  if (near) all = all.filter(e => { let p = e; for (let i = 0; i < 6 && p; i++, p = p.parentElement)
    if (N(p.innerText).includes(N(near))) return true; return false; });
  if (!all.length) return null;
  const el = all[all.length - 1];           // 弹窗一般追加在最后，取最后一个
  const id = 'm' + Math.random().toString(36).slice(2);
  el.setAttribute('data-pw', id);
  return id;
}
"""


def find_text(page, text: str, *, exact=True, root=None, hidden=False, near=None):
    """按可见文字找元素，返回 Locator；找不到返回 None。"""
    mid = page.evaluate(_FIND_JS, [text, exact, root, hidden, near])
    return page.locator(f'[data-pw="{mid}"]') if mid else None


def wait_text(page, text: str, timeout=15, **kw):
    end = time.time() + timeout
    while time.time() < end:
        loc = find_text(page, text, **kw)
        if loc:
            return loc
        time.sleep(0.5)
    raise TimeoutError(f"{timeout}s 内没找到“{text}”")


def mark_js(page, js: str, arg=None):
    """用一段 JS 找元素（JS 要 return 元素或 null），返回 Locator 或 None。"""
    mid = page.evaluate(
        "([src, arg]) => { const el = (new Function('arg', src))(arg); if (!el) return null;"
        " const id = 'm' + Math.random().toString(36).slice(2); el.setAttribute('data-pw', id); return id; }",
        [js, arg],
    )
    return page.locator(f'[data-pw="{mid}"]') if mid else None


def _texts(loc) -> list[str]:
    """元素本身和它所在按钮的文字、value、aria-label、title。"""
    return loc.evaluate(
        "e => { const b = e.closest('button,a,[role=button]') || e;"
        " return [e.innerText, e.value, e.getAttribute('aria-label'), e.title, b.innerText, b.getAttribute('aria-label')]"
        ".filter(x => typeof x === 'string' && x.trim()); }"
    ) or []


# ---------- 自然操作节奏（随机停顿、平滑移动鼠标、逐字输入） ----------

def human_pause(lo: float = 0.6, hi: float = 1.6) -> None:
    """在操作之间加入小幅随机停顿，让节奏更稳、给前端留出状态同步时间。"""
    if os.environ.get("PUBLISHER_FAST"):
        return
    time.sleep(random.uniform(lo, hi))


def _human_move_to(loc) -> None:
    """把鼠标平滑移动到目标元素内部的随机位置（不乱点页面其他地方，避免误触）。"""
    if os.environ.get("PUBLISHER_FAST"):
        return
    try:
        box = loc.bounding_box(timeout=3_000)
    except Exception:
        return
    if not box or box["width"] < 2 or box["height"] < 2:
        return
    x = box["x"] + box["width"] * random.uniform(0.25, 0.75)
    y = box["y"] + box["height"] * random.uniform(0.25, 0.75)
    page = loc.page
    # 先在附近做一个轻量过渡移动，再滑到目标按钮上
    mid_x = max(1.0, x + random.uniform(-45, 45))
    mid_y = max(1.0, y + random.uniform(-30, 30))
    with contextlib.suppress(Exception):
        page.mouse.move(mid_x, mid_y, steps=random.randint(4, 8))
        time.sleep(random.uniform(0.05, 0.14))
        page.mouse.move(x, y, steps=random.randint(6, 14))
        time.sleep(random.uniform(0.08, 0.22))


def _human_click(loc) -> None:
    """滚入视野 → 短暂停顿 → 平滑移动鼠标 → 点击。"""
    loc.scroll_into_view_if_needed()
    human_pause(0.2, 0.5)
    _human_move_to(loc)
    loc.click()
    human_pause(0.25, 0.6)


def human_type(loc, text: str, *, clear: bool = False) -> None:
    """带自然打字节奏的输入（适合标题、摘要等短文本）。"""
    _human_click(loc)
    if clear:
        loc.page.keyboard.press("Control+A")
        human_pause(0.08, 0.18)
        loc.page.keyboard.press("Backspace")
        human_pause(0.08, 0.2)
    delay = 0 if os.environ.get("PUBLISHER_FAST") else random.randint(25, 65)
    loc.press_sequentially(text, delay=delay)
    human_pause(0.25, 0.6)


# 只有 upload --publish 时才允许点的按钮（精确匹配）。定时发布、原创无论如何都不点。
PUBLISH_OK = {"发布", "发表", "继续发表", "确认发表", "确定发表", "确认发布", "确定发布", "立即发布"}
NEVER = ("定时", "原创")


def publish_click(loc, *, label=""):
    """发布专用的点击：只放行 PUBLISH_OK 里的按钮，含“定时 / 原创”一律拒绝。"""
    if loc is None:
        raise RuntimeError(f"没找到要点的元素：{label}")
    texts = [_norm(t) for t in _texts(loc)]
    for t in texts:
        for w in NEVER:
            if w in t:
                raise ForbiddenClick(f"拒绝点击“{t[:30]}”：含有“{w}”")
    if not any(t in PUBLISH_OK for t in texts):
        raise ForbiddenClick(f"发布步骤只允许点 {sorted(PUBLISH_OK)}，这个按钮是 {texts[:2]}")
    _human_click(loc)


def safe_click(loc, *, js=False, label=""):
    """普通点击入口：先检查按钮文字，再点击。js=True 时用 element.click()（适合隐藏菜单项）。"""
    if loc is None:
        raise RuntimeError(f"没找到要点的元素：{label}")
    for t in _texts(loc) or [label]:
        guard(t)
    if js:
        human_pause(0.2, 0.45)
        loc.evaluate("e => e.click()")
        human_pause(0.25, 0.55)
    else:
        _human_click(loc)


def click_text(page, text: str, *, js=False, **kw):
    safe_click(find_text(page, text, **kw), js=js, label=text)


def check_blocked(page, platform: str, *, always=False):
    """页面上有登录框、二维码、验证码时抛 LoginRequired。always=True 时即使没认出是哪种也抛。"""
    body = ""
    with contextlib.suppress(Exception):
        body = page.evaluate("() => document.body ? document.body.innerText.slice(0, 5000) : ''")
    for t in BLOCK_TEXTS:
        if t in body:
            raise LoginRequired(f"页面要求“{t}”，请先运行：python -m publisher login {platform}")
    if always:
        raise LoginRequired(f"没进到已登录的页面（当前 {clean_url(page.url)[:80]}），请先运行：python -m publisher login {platform}")


def clean_url(url: str) -> str:
    """去掉链接里的会话参数（公众号的 token 等），这类参数不打印、不写进稿子。"""
    return re.sub(r"([?&])(token|ticket|bduss|stoken)=[^&#]*&?", r"\1", url or "", flags=re.I).rstrip("?&")


def paste_html(page, selector: str, index: int, html: str) -> int:
    """对编辑器派发模拟粘贴事件（ClipboardEvent + DataTransfer），返回粘贴后编辑器的字数。"""
    return page.evaluate(
        """([sel, idx, html]) => {
          const el = document.querySelectorAll(sel)[idx];
          if (!el) throw new Error('找不到编辑器 ' + sel + '[' + idx + ']');
          el.focus();
          const dt = new DataTransfer();
          dt.setData('text/html', html);
          dt.setData('text/plain', html.replace(/<[^>]+>/g, ''));
          el.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
          return (el.innerText || '').replace(/\\s+/g, '').length;
        }""",
        [selector, index, html],
    )


def select_token_and_clear(page, selector: str, index: int, token: str) -> None:
    """在 contenteditable 编辑器里定位占位符 token，选中并用 Backspace 删掉，把光标留在原地。"""
    found = page.evaluate(
        """([sel, idx, token]) => {
          const root = document.querySelectorAll(sel)[idx];
          if (!root) return false;
          const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          let n;
          while ((n = w.nextNode())) {
            const pos = n.data.indexOf(token);
            if (pos >= 0) {
              const el = n.parentElement;
              if (el) el.scrollIntoView({ block: 'center' });
              root.focus();
              const r = document.createRange();
              r.setStart(n, pos);
              r.setEnd(n, pos + token.length);
              const s = getSelection();
              s.removeAllRanges();
              s.addRange(r);
              return true;
            }
          }
          return false;
        }""",
        [selector, index, token],
    )
    if not found:
        raise AssertionError(f"正文中没找到图片占位符 {token}")
    human_pause(0.15, 0.3)
    page.keyboard.press("Backspace")
    human_pause(0.15, 0.3)


def paste_image_file(page, selector: str, index: int, img_path: str) -> None:
    """把本地图片文件封装为 DataTransfer File，派发 paste 事件到编辑器当前光标处。"""
    import base64
    import mimetypes
    from pathlib import Path

    p = Path(img_path)
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    ok = page.evaluate(
        """([sel, idx, b64, fname, mime]) => {
          const el = document.querySelectorAll(sel)[idx];
          if (!el) return false;
          el.focus();
          const bin = atob(b64);
          const arr = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          const file = new File([arr], fname, { type: mime });
          const dt = new DataTransfer();
          dt.items.add(file);
          el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
          return true;
        }""",
        [selector, index, b64, p.name, mime],
    )
    if not ok:
        raise AssertionError(f"找不到编辑器 {selector}[{index}]，无法粘贴图片 {p.name}")


def count_uploaded_imgs(page, selector: str, index: int) -> int:
    """统计编辑器正文里已完成上传（src 为 http/https 且非 blob/data）的图片数量。"""
    return page.evaluate(
        """([sel, idx]) => {
          const root = document.querySelectorAll(sel)[idx];
          if (!root) return 0;
          return [...root.querySelectorAll('img')].filter(im => {
            const s = (im.getAttribute('src') || im.src || '').trim();
            return /^https?:\\/\\//i.test(s) && (!im.complete || im.naturalWidth > 20);
          }).length;
        }""",
        [selector, index],
    )


def html_text_len(html: str) -> int:
    import html as _h

    return len(re.sub(r"\s+", "", _h.unescape(re.sub(r"<[^>]+>", "", html))))


def wait_until(fn, timeout=15, interval=0.5, what="条件"):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        with contextlib.suppress(Exception):
            last = fn()
            if last:
                return last
        time.sleep(interval)
    raise TimeoutError(f"{timeout}s 内没等到：{what}")


class Steps:
    """记录当前步骤；出错时把异常包成 StepFailed，方便汇报是哪一步失败。"""

    def __init__(self, platform: str):
        self.platform = platform
        self.current = "开始"
        self.warnings: list[str] = []

    @contextlib.contextmanager
    def __call__(self, name: str):
        self.current = name
        print(f"    · {name}", flush=True)
        try:
            yield
        except (LoginRequired, ForbiddenClick, StepFailed):
            raise
        except Exception as e:
            raise StepFailed(name, e) from e
        human_pause(0.7, 1.8)

    def warn(self, msg: str):
        print(f"    ! {msg}", flush=True)
        self.warnings.append(msg)
