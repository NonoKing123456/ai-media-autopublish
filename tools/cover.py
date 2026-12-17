"""用代码生成文章封面。

  python tools/cover.py <稿子文件夹> [--title 主标题] [--sub 副标题] [--kicker 角标]

默认读取稿子的 title，同时生成两张：
  images/cover.png      2.35:1，公众号
  images/cover_4x3.png  4:3，百家号
图案是“缺了第一级的台阶”加一束暖光，适合职场、成长类话题；其他主题可以另写 draw_motif。
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BOLD = "C:/Windows/Fonts/msyhbd.ttc"
REG = "C:/Windows/Fonts/msyh.ttc"

TOP = (16, 26, 44)        # 深夜蓝
BOTTOM = (30, 58, 74)     # 墨青
WARM = (243, 180, 92)     # 暖光
CREAM = (250, 245, 236)
MUTED = (150, 172, 186)

SS = 2  # 超采样倍数，最后缩小让边缘更平滑


def gradient(w, h):
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / (h - 1)
        row = tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = row
    return img


def glow(base, cx, cy, r, color, strength):
    layer = Image.new("RGB", base.size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 40
    for i in range(steps, 0, -1):
        rr = r * i / steps
        a = strength * (1 - i / steps) ** 1.6
        c = tuple(int(color[k] * a) for k in range(3))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=c)
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.08))
    from PIL import ImageChops

    return ImageChops.add(base, layer)


def light_beam(base, apex, spread, length, color, strength):
    """从右上角斜射下来的一束光。"""
    layer = Image.new("L", base.size, 0)
    d = ImageDraw.Draw(layer)
    ax, ay = apex
    ang = math.radians(128)
    left = (ax + length * math.cos(ang - spread), ay + length * math.sin(ang - spread))
    right = (ax + length * math.cos(ang + spread), ay + length * math.sin(ang + spread))
    d.polygon([apex, left, right], fill=int(255 * strength))
    layer = layer.filter(ImageFilter.GaussianBlur(base.size[0] * 0.03))
    tint = Image.new("RGB", base.size, color)
    return Image.composite(tint, base, layer)


def draw_stairs(d, x0, y_floor, step_w, step_h, n, missing_first=True):
    """台阶：第一级只画虚线轮廓，表示“被抽掉的第一级”。"""
    for i in range(n):
        x = x0 + i * step_w
        top = y_floor - (i + 1) * step_h
        box = [x, top, x + step_w, y_floor]
        if i == 0 and missing_first:
            dash = step_w / 10
            for k in range(0, int(step_w), int(dash * 2)):
                d.line([x + k, top, x + k + dash, top], fill=MUTED, width=SS * 2)
            for k in range(0, int(y_floor - top), int(dash * 2)):
                d.line([x, top + k, x, top + k + dash], fill=MUTED, width=SS * 2)
                d.line([x + step_w, top + k, x + step_w, top + k + dash], fill=MUTED, width=SS * 2)
            continue
        shade = 0.55 + 0.45 * i / max(1, n - 1)
        fill = tuple(int(CREAM[k] * shade * 0.42 + BOTTOM[k] * (1 - shade * 0.42)) for k in range(3))
        d.rectangle(box, fill=fill)
        d.line([x, top, x + step_w, top], fill=WARM, width=SS * 3)


def draw_person(d, x, y_feet, h):
    """台阶顶端一个小小的人影（头 + 身体）。"""
    head = h * 0.16
    d.ellipse([x - head / 2, y_feet - h, x + head / 2, y_feet - h + head], fill=CREAM)
    body_top = y_feet - h + head * 1.15
    d.rounded_rectangle([x - h * 0.11, body_top, x + h * 0.11, y_feet - h * 0.35], radius=h * 0.06, fill=CREAM)
    d.line([x - h * 0.05, y_feet - h * 0.36, x - h * 0.07, y_feet], fill=CREAM, width=int(h * 0.07))
    d.line([x + h * 0.05, y_feet - h * 0.36, x + h * 0.07, y_feet], fill=CREAM, width=int(h * 0.07))


def fit_font(path, text, max_w, start, draw):
    size = start
    while size > 10:
        f = ImageFont.truetype(path, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(path, size)


def compose(w, h, title, sub, kicker, layout):
    W, H = w * SS, h * SS
    img = gradient(W, H)
    img = light_beam(img, (W * 1.02, -H * 0.1), 0.16, W * 1.1, WARM, 0.16)
    img = glow(img, W * 0.86, H * 0.12, H * 0.9, WARM, 0.55)
    d = ImageDraw.Draw(img)

    # 很淡的点阵纹理
    g = int(H / 16)
    dot = tuple(min(255, c + 22) for c in TOP)
    for x in range(g, W, g):
        for y in range(g, H, g):
            d.ellipse([x - SS, y - SS, x + SS, y + SS], fill=dot)

    if layout == "wide":
        n = 5
        step_w, step_h = W * 0.07, H * 0.105
        x0 = W * 0.60
        floor = H * 0.86
        text_x, text_w = W * 0.07, W * 0.50
        title_size, ty = int(H * 0.15), H * 0.30
    else:
        n = 5
        step_w, step_h = W * 0.11, H * 0.075
        x0 = W * 0.36
        floor = H * 0.90
        text_x, text_w = W * 0.09, W * 0.82
        title_size, ty = int(H * 0.105), H * 0.20

    d.line([W * 0.04, floor, W * 0.96, floor], fill=tuple(c + 25 for c in BOTTOM), width=SS * 2)
    draw_stairs(d, x0, floor, step_w, step_h, n)
    top_x = x0 + (n - 0.5) * step_w
    draw_person(d, top_x, floor - n * step_h, step_h * 1.9)

    # 文字
    fk = ImageFont.truetype(REG, int(title_size * 0.32))
    d.text((text_x, ty - title_size * 0.75), kicker, fill=WARM, font=fk)
    d.line([text_x, ty - title_size * 0.18, text_x + title_size * 0.9, ty - title_size * 0.18], fill=WARM, width=SS * 3)

    # 主标题按逗号拆两行
    lines = [s for s in title.replace("，", "，\n").split("\n") if s]
    ft = fit_font(BOLD, max(lines, key=len), text_w, title_size, d)
    y = ty
    for ln in lines:
        d.text((text_x, y), ln, fill=CREAM, font=ft)
        y += ft.size * 1.22
    fs = ImageFont.truetype(REG, int(ft.size * 0.36))
    d.text((text_x, y + ft.size * 0.25), sub, fill=MUTED, font=fs)

    return img.resize((w, h), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("post")
    ap.add_argument("--title")
    ap.add_argument("--sub", default="")
    ap.add_argument("--kicker", default="")
    a = ap.parse_args()

    from publisher.post import Post

    post = Post.load(a.post)
    title = a.title or post.meta.get("title", "")
    out = post.dir / "images"
    out.mkdir(exist_ok=True)
    compose(1175, 500, title, a.sub, a.kicker, "wide").save(out / "cover.png", optimize=True)
    compose(1200, 900, title, a.sub, a.kicker, "tall").save(out / "cover_4x3.png", optimize=True)
    print("已生成", out / "cover.png", out / "cover_4x3.png")


if __name__ == "__main__":
    main()
