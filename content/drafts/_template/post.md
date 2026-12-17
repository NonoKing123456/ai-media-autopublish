---
# 复制整个 _template 文件夹，改名为 日期-短标题（如 2026-11-22-ai效率工具），再填写下面的字段。
title: 主标题（公众号/知乎/头条用）
kind: article          # article 长文 | note 图文笔记 | video 视频
platforms: [wechat_mp, zhihu, toutiao, xiaohongshu, weibo]
tags: [标签1, 标签2]
digest: 一两句摘要，公众号列表和分享卡片会显示
cover: images/cover.png   # 相对本文件夹的路径
images: []                # 图文笔记的配图，按顺序列出，如 [images/1.png, images/2.png]
video: ""                 # 视频文件路径，如 video.mp4
ai_generated: true        # AI 生成的稿子，发布时要在平台上声明“AI 生成”
status: draft             # draft 写作中 | ready 可以发布 | done 已全部发布

# 各平台的改写版本。没写的平台就用上面的 title 和下面的正文。
variants:
  xiaohongshu:
    title: 小红书标题≤20字
    body: |
      小红书风格的正文……
  weibo:
    body: |
      微博正文……
  douyin:
    title: 抖音视频标题/文案

# 发布记录，由 publisher 自动写入，不用手改
published: {}
---

这里写长文正文（Markdown）。

图片这样插入：![说明](images/1.png)
