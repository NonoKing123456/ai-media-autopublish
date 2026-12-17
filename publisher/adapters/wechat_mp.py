"""微信公众号：上传封面和正文图片，把文章推到草稿箱。

接口文档：https://developers.weixin.qq.com/doc/offiaccount/Draft_Box/Add_draft.html
前提：.env 里填好 WECHAT_APPID / WECHAT_SECRET，并在后台把本机公网 IP 加入白名单。
"""
from __future__ import annotations

import json
import re

import requests

from ..post import Post, load_env

API = "https://api.weixin.qq.com/cgi-bin"


class WechatError(RuntimeError):
    pass


def _check(resp: requests.Response) -> dict:
    data = resp.json()
    if data.get("errcode"):
        hint = {40164: "本机 IP 不在白名单里", 40125: "AppSecret 不对", 40001: "access_token 无效",
                48001: "这个公众号没有该接口权限（常见于个人号或未认证号）",
                53500: "这个公众号没有草稿接口权限（未认证号可能如此）",
                40007: "素材 media_id 无效", 45166: "正文内容不合法，检查是否有外链图片或特殊标签"}
        raise WechatError(f"{data.get('errcode')} {data.get('errmsg')} {hint.get(data['errcode'], '')}")
    return data


def get_token(env: dict) -> str:
    appid, secret = env.get("WECHAT_APPID"), env.get("WECHAT_SECRET")
    if not appid or not secret:
        raise WechatError("请先在 .env 里填 WECHAT_APPID 和 WECHAT_SECRET")
    r = requests.post(
        f"{API}/stable_token",
        json={"grant_type": "client_credential", "appid": appid, "secret": secret},
        timeout=15,
    )
    return _check(r)["access_token"]


def upload_cover(token: str, path) -> str:
    with open(path, "rb") as fp:
        r = requests.post(
            f"{API}/material/add_material",
            params={"access_token": token, "type": "image"},
            files={"media": (path.name, fp)},
            timeout=60,
        )
    return _check(r)["media_id"]


def upload_inline(token: str, path) -> str:
    """正文图片，要求 jpg/png 且小于 1MB。"""
    with open(path, "rb") as fp:
        r = requests.post(
            f"{API}/media/uploadimg",
            params={"access_token": token},
            files={"media": (path.name, fp)},
            timeout=60,
        )
    return _check(r)["url"]


def build_html(post: Post, token: str) -> str:
    import markdown

    html = markdown.markdown(post.body_for("wechat_mp"), extensions=["extra", "sane_lists"])
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)

    def repl(m: re.Match) -> str:
        src = m.group(1)
        if src.startswith(("http://", "https://")):
            return m.group(0)
        return m.group(0).replace(src, upload_inline(token, post.path(src)))

    return re.sub(r'<img[^>]*src="([^"]+)"', repl, html)


def publish(post: Post, cfg: dict) -> dict:
    env = load_env()
    token = get_token(env)
    article = {
        "title": post.title_for("wechat_mp"),
        "author": env.get("WECHAT_AUTHOR", ""),
        "digest": str(post.meta.get("digest", "")),
        "content": build_html(post, token),
        "thumb_media_id": upload_cover(token, post.path(post.meta["cover"])),
        "need_open_comment": 1,
    }
    # 必须 ensure_ascii=False，否则中文会以 \uXXXX 显示在文章里
    r = requests.post(
        f"{API}/draft/add",
        params={"access_token": token},
        data=json.dumps({"articles": [article]}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        timeout=30,
    )
    media_id = _check(r)["media_id"]
    return {"state": "drafted", "media_id": media_id, "note": "已进公众号草稿箱，请到后台点发表"}
