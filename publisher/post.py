"""读取、校验、保存稿子（post.md = YAML 头 + Markdown 正文）。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DRAFTS = ROOT / "content" / "drafts"
PUBLISHED = ROOT / "content" / "published"
OUT = ROOT / "content" / "out"
CONFIG = ROOT / "config" / "platforms.yaml"

_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.S)


class _Dumper(yaml.SafeDumper):
    pass


def _str(dumper, s):
    # 多行文字（各平台正文）保存成易读的 | 块，而不是带引号的一长行
    style = "|" if "\n" in s else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", s, style=style)


_Dumper.add_representer(str, _str)


def load_platforms() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["platforms"]


def load_env() -> dict:
    env = {}
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


@dataclass
class Post:
    dir: Path
    meta: dict
    body: str

    @property
    def file(self) -> Path:
        return self.dir / "post.md"

    @property
    def slug(self) -> str:
        return self.dir.name

    @classmethod
    def load(cls, path: str | Path) -> "Post":
        p = Path(path)
        if not p.is_absolute() and not p.exists():
            p = DRAFTS / p
        if p.is_file():
            p = p.parent
        f = p / "post.md"
        if not f.exists():
            raise FileNotFoundError(f"找不到 {f}")
        m = _FM.match(f.read_text(encoding="utf-8"))
        if not m:
            raise ValueError(f"{f} 缺少 --- 包裹的 YAML 头")
        meta = yaml.safe_load(m.group(1)) or {}
        return cls(p.resolve(), meta, m.group(2).strip() + "\n")

    def save(self) -> None:
        head = yaml.dump(self.meta, Dumper=_Dumper, allow_unicode=True, sort_keys=False)
        self.file.write_text(f"---\n{head}---\n\n{self.body}", encoding="utf-8")

    # ---- 取各平台版本 ----
    def variant(self, platform: str) -> dict:
        return (self.meta.get("variants") or {}).get(platform) or {}

    def title_for(self, platform: str) -> str:
        return str(self.variant(platform).get("title") or self.meta.get("title") or "").strip()

    def body_for(self, platform: str) -> str:
        return str(self.variant(platform).get("body") or self.body).strip()

    def tags_for(self, platform: str) -> list[str]:
        return list(self.variant(platform).get("tags") or self.meta.get("tags") or [])

    def path(self, rel: str | None) -> Path | None:
        return (self.dir / rel) if rel else None

    def platform_state(self, platform: str) -> str:
        rec = (self.meta.get("published") or {}).get(platform)
        return rec.get("state", "") if isinstance(rec, dict) else ""

    def record(self, platform: str, state: str, **info) -> None:
        from datetime import datetime

        pub = self.meta.get("published") or {}
        pub[platform] = {"state": state, "at": datetime.now().strftime("%Y-%m-%d %H:%M"), **info}
        self.meta["published"] = pub


def plain_len(text: str) -> int:
    """粗略去掉 Markdown 标记后的字数。"""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"[#*>`_\-\s]", "", t)
    return len(t)


def check(post: Post, platforms: dict) -> list[str]:
    """返回问题列表，空列表表示通过。"""
    issues: list[str] = []
    meta = post.meta
    kind = meta.get("kind", "article")
    targets = meta.get("platforms") or []
    if not targets:
        issues.append("platforms 为空")
    if "<!-- 配图" in post.body:
        issues.append("正文里还有待补的配图提示 <!-- 配图：... -->")

    for rel in [meta.get("cover"), meta.get("video"), *(meta.get("images") or [])]:
        if rel and not post.path(rel).exists():
            issues.append(f"文件不存在：{rel}")

    for name in targets:
        cfg = platforms.get(name)
        if not cfg:
            issues.append(f"未知平台 {name}（不在 config/platforms.yaml 里）")
            continue
        label = cfg.get("name", name)
        if kind not in cfg.get("kinds", [kind]):
            issues.append(f"{label} 不支持 kind={kind}")
        title = post.title_for(name)
        if cfg.get("title_max") and len(title) > cfg["title_max"]:
            issues.append(f"{label} 标题 {len(title)} 字，超过 {cfg['title_max']}：{title}")
        if cfg.get("body_max"):
            n = plain_len(post.body_for(name))
            if n > cfg["body_max"]:
                issues.append(f"{label} 正文约 {n} 字，超过 {cfg['body_max']}")
        if cfg.get("digest_max") and len(str(meta.get("digest", ""))) > cfg["digest_max"]:
            issues.append(f"{label} 摘要超过 {cfg['digest_max']} 字")
        if cfg.get("tags_max") and len(post.tags_for(name)) > cfg["tags_max"]:
            issues.append(f"{label} 标签超过 {cfg['tags_max']} 个")
        if cfg.get("images_max") and len(meta.get("images") or []) > cfg["images_max"]:
            issues.append(f"{label} 图片超过 {cfg['images_max']} 张")
        if cfg.get("needs_cover") and not meta.get("cover"):
            issues.append(f"{label} 需要封面图 cover")
        if cfg.get("needs_video") and not meta.get("video"):
            issues.append(f"{label} 需要视频 video")
        if cfg.get("needs_media") and not (meta.get("images") or meta.get("video")):
            issues.append(f"{label} 需要图片 images 或视频 video")
    return issues
