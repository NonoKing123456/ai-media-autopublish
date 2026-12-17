"""导出各平台的成稿到 content/out/<稿子>/，方便复制粘贴或用 Wechatsync 同步。"""
from __future__ import annotations

from pathlib import Path

from ..post import OUT, Post


def format_tags(platform: str, tags: list[str]) -> str:
    if not tags:
        return ""
    if platform == "weibo":
        return " ".join(f"#{t}#" for t in tags)
    if platform in ("xiaohongshu", "douyin", "channels"):
        return " ".join(f"#{t}" for t in tags)
    return "标签：" + "、".join(tags)


def render_html(md_text: str) -> str | None:
    try:
        import markdown
    except ImportError:
        return None
    # nl2br：段落里的单个换行（如参考资料列表）保留为换行
    return markdown.markdown(md_text, extensions=["extra", "sane_lists", "nl2br"])


def wechat_style(html: str) -> str:
    """公众号会丢掉 h2/h3 的默认样式（发表后和正文一样 16px 不加粗）。
    把小标题改成带内联样式的段落：字号、加粗、颜色、上下间距都写死在 style 里。"""
    import re

    h2 = ('<p style="margin:32px 0 12px;"><span style="font-size:20px;color:#1f3a5f;">'
          '<strong>{}</strong></span></p>')
    h3 = ('<p style="margin:24px 0 8px;"><span style="font-size:17px;color:#b8641e;">'
          '<strong>{}</strong></span></p>')

    def sub(tag, tpl):
        def repl(m):
            inner = re.sub(r"</?strong>", "", m.group(1)).strip()
            return tpl.format(inner)
        return re.sub(rf"<{tag}[^>]*>(.*?)</{tag}>", repl, html, flags=re.S)

    html = sub("h2", h2)
    html = sub("h3", h3)
    html = re.sub(r"<h[1456][^>]*>(.*?)</h[1456]>", lambda m: h3.format(m.group(1)), html, flags=re.S)
    return html


def export(post: Post, platform: str, cfg: dict) -> Path:
    out = OUT / post.slug
    out.mkdir(parents=True, exist_ok=True)
    title = post.title_for(platform)
    body = post.body_for(platform)
    tags = format_tags(platform, post.tags_for(platform))

    parts = [f"【标题】{title}"] if title else []
    parts += ["", body]
    if tags:
        parts += ["", tags]
    media = []
    if post.meta.get("cover"):
        media.append(f"封面：{post.path(post.meta['cover'])}")
    for rel in post.meta.get("images") or []:
        media.append(f"图片：{post.path(rel)}")
    if post.meta.get("video"):
        media.append(f"视频：{post.path(post.meta['video'])}")
    if media:
        parts += ["", "---- 素材 ----", *media]

    f = out / f"{platform}.txt"
    f.write_text("\n".join(parts) + "\n", encoding="utf-8")

    if post.meta.get("kind", "article") == "article":
        html = render_html(body)
        if html:
            (out / f"{platform}.html").write_text(
                f"<!doctype html><meta charset='utf-8'><title>{title}</title>"
                f"<base href='{post.dir.as_uri()}/'><h1>{title}</h1>\n{html}",
                encoding="utf-8",
            )
    return f
