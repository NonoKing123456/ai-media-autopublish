"""《AI时代洞见》栏目自动审稿闸门脚本。

用法：
  python tools/audit_post.py <稿子文件夹名或路径>
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from publisher.__main__ import paste_data
from publisher.post import Post, check, load_platforms

BANNED_LABELS = ("荒诞", "黑色幽默", "黑色喜剧", "冷幽默", "魔幻", "地狱笑话", "冷汗", "发凉")
BANNED_META = ("资深撰稿人", "作为一名撰稿人", "深呼吸三秒", "泡了杯茶", "手心冒汗", "绷不住")
SOFT_LIMIT_1 = ("连夜", "扎心", "重灾区")
CLICHE_SUBLIMATION = (
    "癌症靶点", "可控核聚变", "人类文明总设计师", "推动文明跃迁",
    "成为稀缺高端货", "人机协作才是未来", "拼AI抄不走的人味", "拼人味", "审美把关人",
)


def audit(post_ref: str) -> int:
    platforms = load_platforms()
    post = Post.load(post_ref)
    errors: list[str] = []
    warnings: list[str] = []

    # 1. 基础 publisher check
    for issue in check(post, platforms):
        errors.append(f"[check] {issue}")

    body = post.body
    full_text = f"{post.meta.get('title', '')}\n{post.meta.get('digest', '')}\n{body}"

    # 2. 禁用情绪标签与出戏旁白检测
    for w in BANNED_LABELS:
        c = full_text.count(w)
        if c:
            errors.append(f"[文风] 出现禁用标签词“{w}” {c} 次（须清零，让事实和场景自己说话）")
    for w in BANNED_META:
        if w in full_text:
            errors.append(f"[文风] 出现出戏旁白“{w}”")
    for w in SOFT_LIMIT_1:
        c = full_text.count(w)
        if c > 1:
            warnings.append(f"[文风] 高频词“{w}”出现 {c} 次（建议 ≤1 次）")
    for w in CLICHE_SUBLIMATION:
        if w in body:
            warnings.append(f"[文风] 疑似套路化生硬升华词“{w}”，建议改落回具体生活画面")

    # 3. 引用与链接合规检测
    urls = re.findall(r"https?://[^\s)\]>\"']+", body)
    if len(urls) < 4:
        warnings.append(f"[引用] 参考链接偏少（仅 {len(urls)} 条，建议 ≥5 条权威出处）")
    for u in urls:
        if "vertexaisearch.cloud.google.com" in u or "utm_source=chatgpt" in u:
            errors.append(f"[引用] 禁止残留中转/追踪链接：{u[:80]}")

    # 4. 正文手机端配图密度/比例检测（ai_generated 由发布前按用户偏好决定）
    local_imgs = [m for m in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", body) if not m.startswith("http")]
    if len(local_imgs) < 3:
        warnings.append(f"[配图] 正文仅 {len(local_imgs)} 张图（建议 4–5 张，以 4:3 漫画 + 1:1 手机大字方图拉高移动端可读性）")
    for rel in local_imgs:
        ip = post.path(rel)
        if ip.exists():
            with Image.open(ip) as im:
                if im.width / im.height > 1.55:
                    warnings.append(f"[配图] {rel} 过宽（{im.width}x{im.height}，像大屏PPT），手机阅读建议用 4:3 或 1:1")

    # 5. 三平台专属封面比例检测
    plats = post.meta.get("platforms") or []
    cover_specs = [
        ("wechat_mp", post.meta.get("cover"), 2.1, 2.55, "2.35:1"),
        ("zhihu", post.variant("zhihu").get("cover"), 1.5, 1.9, "16:9 居中"),
        ("baijiahao", post.variant("baijiahao").get("cover"), 1.25, 1.45, "4:3 居中"),
    ]
    for pname, rel, lo, hi, desc in cover_specs:
        if pname not in plats:
            continue
        if not rel:
            errors.append(f"[封面] {pname} 未配置专属封面（要求 {desc}）")
            continue
        p = post.path(rel)
        if not p.exists():
            errors.append(f"[封面] {pname} 封面文件不存在：{rel}")
            continue
        with Image.open(p) as im:
            ratio = im.width / im.height
            if not (lo <= ratio <= hi):
                errors.append(f"[封面] {pname} 封面 {rel} 宽高比 {ratio:.2f} 不符合 {desc} 规范")

    # 6. HTML 转换洁净度检测
    for pname in plats:
        if pname not in ("wechat_mp", "zhihu", "baijiahao"):
            continue
        html = paste_data(post, pname)["html"] or ""
        for bad in ("**", "##", "![", "<!--"):
            if bad in html:
                errors.append(f"[HTML] {pname} 渲染结果残留原始语法“{bad}”")

    # 汇报结果
    print(f"=== 自动审稿报告：{post.slug} ===")
    for w in warnings:
        print("  ⚠", w)
    for e in errors:
        print("  ✗", e)
    if errors:
        print(f"✗ 审稿未通过（{len(errors)} 项阻断问题，须修改后重审）")
        return 1
    print(f"✓ 自动审稿全部通过（{len(urls)} 条直达引用，{len(local_imgs)} 张正文配图，封面比例全部合规）")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("用法：python tools/audit_post.py <稿子文件夹名或路径>")
    sys.exit(audit(sys.argv[1]))
