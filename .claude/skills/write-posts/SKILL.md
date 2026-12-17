---
name: write-posts
description: 批量写社交媒体稿子。用户说“写几篇/生成稿子/出一批内容”时使用。按 CLAUDE.md 的账号定位和平台写法，在 content/drafts/ 下生成符合模板的稿子并通过校验。
---

# 批量写稿

1. 读 `CLAUDE.md`（双栏目定位、各平台写法）、`config/ai_insights_playbook.md`（文风标杆样本、漫画与大字图规范、6 道审稿闸门）、`config/platforms.yaml`（限制）和 `content/drafts/_template/post.md`（格式）。
2. 用户没说清楚的，先问一次：所属栏目（《AI时代洞见》或《AI新闻近报》）、选题方向、篇数、发哪些平台。定时任务或已明确要求的直接执行。
3. 每篇单独建 `content/drafts/YYYY-MM-DD-短标题/post.md`，日期用今天。先用 `python -m publisher list` 并检查 `content/published/`，严禁和旧稿撞题。
4. 正文写长文版，`variants` 写知乎专属标题与封面（`cover_zhihu.png`）、百家号专属封面（`cover_4x3.png`）；小红书/微博等短平台仅在列入 `platforms` 时改写。
5. 严禁编造数据、案例或亲身经历。所有事实经联网核实并解析为原始直达 URL；正文用代码生成高密度手机端漫画插图（3–4 张 4:3）+ 手机大字方图（1 张 1:1）+ 三平台专属封面，并逐张目视核查。
6. 每写完一篇必须运行 `python tools/audit_post.py <文件夹>`（含 `publisher check`），改到退出码为 0 为止。
7. 人工审稿模式 `status` 保持 `draft`；无人值守定时任务且全部审稿闸门通过后改为 `ready` 再执行上传。
8. 最后给用户列一张表：每篇的标题、栏目、目标平台、配图数量与审稿/上传结果。
