"""Reusable visual asset helper for unattended scheduled publishing.

Subcommands:
  html  <in.html> <out.png> <width> <height>
      Render an HTML/SVG visual to PNG at 2x DPI using system Edge Playwright.
  cover <source_url_or_path> <out_images_dir> [--y-bias 0.25]
      Fetch (if URL) or open a local photo and smart-crop into 3 platform covers:
      - cover.png       (1800x766, 2.35:1 WeChat MP)
      - cover_zhihu.png (1800x1012, 16:9 Zhihu)
      - cover_4x3.png   (1800x1350, 4:3 Baijiahao)
"""
from __future__ import annotations

import argparse
import io
import urllib.request
from pathlib import Path

UA = "EditorialCoverResearch/1.0 (https://example.org; contact@example.org)"


def cmd_html(args: argparse.Namespace) -> None:
    from playwright.sync_api import sync_playwright

    src = Path(args.input).resolve()
    dst = Path(args.output).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except Exception:
            browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport={"width": args.width, "height": args.height},
            device_scale_factor=2,
        )
        page.goto(src.as_uri(), wait_until="networkidle")
        page.wait_for_timeout(200)
        page.screenshot(path=str(dst))
        page.close()
        browser.close()
    print(f"Rendered: {dst} ({args.width}x{args.height} @2x)")


def _smart_crop(img, target_w: int, target_h: int, y_bias: float):
    from PIL import Image

    w, h = img.size
    target_ratio = target_w / target_h
    src_ratio = w / h
    if src_ratio > target_ratio:
        new_w = int(round(h * target_ratio))
        left = (w - new_w) // 2
        box = (left, 0, left + new_w, h)
    else:
        new_h = int(round(w / target_ratio))
        max_top = max(0, h - new_h)
        top = int(round(max_top * max(0.0, min(1.0, y_bias))))
        box = (0, top, w, top + new_h)
    return img.crop(box).resize((target_w, target_h), Image.Resampling.LANCZOS)


def cmd_cover(args: argparse.Namespace) -> None:
    from PIL import Image, ImageEnhance

    src = args.source
    if src.startswith(("http://", "https://")):
        req = urllib.request.Request(src, headers={"User-Agent": UA})
        raw = urllib.request.urlopen(req, timeout=30).read()
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    else:
        img = Image.open(Path(src)).convert("RGB")

    img = ImageEnhance.Brightness(img).enhance(1.04)
    img = ImageEnhance.Contrast(img).enhance(1.05)
    img = ImageEnhance.Sharpness(img).enhance(1.10)

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("cover.png", 1800, 766),
        ("cover_zhihu.png", 1280, 720),
        ("cover_4x3.png", 1600, 1200),
    ]
    for name, tw, th in specs:
        cropped = _smart_crop(img, tw, th, args.y_bias)
        p = out_dir / name
        cropped.save(p, format="PNG", optimize=True)
        print(f"Saved: {p} ({tw}x{th})")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_html = sub.add_parser("html")
    p_html.add_argument("input")
    p_html.add_argument("output")
    p_html.add_argument("width", type=int)
    p_html.add_argument("height", type=int)
    p_html.set_defaults(func=cmd_html)

    p_cov = sub.add_parser("cover")
    p_cov.add_argument("source")
    p_cov.add_argument("out_dir")
    p_cov.add_argument("--y-bias", type=float, default=0.25)
    p_cov.set_defaults(func=cmd_cover)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
