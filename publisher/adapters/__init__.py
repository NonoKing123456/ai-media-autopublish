"""按 platforms.yaml 里的 method 选择发布方式。"""
from __future__ import annotations

from ..post import Post
from . import export as _export

PENDING = {
    "xhs_mcp": "小红书自动发布需要先装 xiaohongshu-mcp；现在已导出成稿，可手动发布",
    "sau": "视频平台自动上传需要先装 social-auto-upload；现在已导出成稿，可手动上传",
    "browser": "已导出；运行 python -m publisher upload <稿子> 存草稿（失败再按 .claude/skills/publish/platforms/ 手册手动操作）",
}


def run(post: Post, platform: str, cfg: dict) -> dict:
    method = cfg.get("method", "export")
    if method == "wechat_api":
        from . import wechat_mp

        return wechat_mp.publish(post, cfg)
    f = _export.export(post, platform, cfg)
    return {"state": "exported", "file": str(f), "note": PENDING.get(method, "已导出，复制粘贴即可发布")}
