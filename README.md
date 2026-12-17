# AI Media AutoPublish · 多平台 AI 自媒体全自动生产与分发工作区

一套开箱即用的**多平台自媒体内容生产 + 自动审稿 + Playwright 浏览器全自动分发 + 每日定时无人值守**完整工程，实测跑通**微信公众号 · 知乎专栏 · 百家号**三平台封面与正文多图全自动上传，并支持多平台成稿一键导出。

## 核心亮点

- **全链路自动化发布引擎 (`publisher/`)**：
  - 基于本机 Edge / Chrome + Playwright 持久登录态（`cookies/browser-profile/`），无需额外下载 Chromium。
  - **三平台浏览器自动化适配器 (`publisher/upload/`)**：
    - `wechat_mp.py`：微信公众号（自动填标题、内联彩色小标题 HTML 粘贴、自动替换 `[[IMG_i]]` 上传正文配图至微信图床、摘要、封面裁切、AI 创作来源声明、存草稿 / `--publish` 发表）。
    - `zhihu.py`：知乎专栏（HTML 模拟粘贴保留标题/表格/外链、自动重试上传正文配图、展开发布设置上传封面、勾选“包含 AI 辅助创作”、自动检测草稿保存与跳转草稿编辑页直发）。
    - `baijiahao.py`：百家号（适配 Lexical 标题编辑器 + UEditor `setContent` 正文写入、UEditor 插图弹窗上传正文配图、单图 4:3 封面上传、勾选“采用AI生成内容”、存草稿 / `--publish` 发布）。
  - **内置点击安全护栏 (`publisher/upload/base.py`)**：普通点击一律经过 `safe_click()`，按钮含“发布 / 发表 / 定时发布 / 原创”立即拦截；仅 `--publish` 模式放行白名单按钮，“定时发布”和“原创”**永远拦截**。
  - **微信公众号官方 API 适配器 (`publisher/adapters/wechat_mp.py`)** 与 **多平台导出器 (`publisher/adapters/export.py`)**（覆盖小红书、微博、今日头条、抖音、B站、视频号）。
- **内容质检与视觉资产自动化工具 (`tools/`)**：
  - `tools/audit_post.py`：**6 道自动审稿闸门**（基础字段与字数校验、禁用情绪词/出戏旁白清零、权威引用直达 URL 合规检测、手机端正文配图密度与比例检查、三平台封面比例检查、HTML 渲染洁净度检查）。
  - `tools/render_assets.py`：无人值守视觉资产工具——`html` 子命令用 Playwright 2x DPI 渲染定制漫画/数据方图，`cover` 子命令将新闻实拍图或无字漫画智能裁切为三平台专属封面（2.35:1 / 16:9 / 4:3）。
  - `tools/cover.py`：基于 Pillow 2x 超采样的代码化封面生成器。
- **每日无人值守定时自动化 (`automation/`)**：
  - `automation/daily-ai-media-publish/sidecar.json`：每天北京时间 `08:00`（`CRON_TZ=Asia/Shanghai 0 8 * * *`）自动执行“防撞题检索 → 联网调研 → 写稿 → 封面与漫画出图 → 6 道自动审稿 → 三平台直发”闭环。
- **完整内容人设、写作/发布 Agent Skills 与实测作品库**：
  - `CLAUDE.md`、`config/ai_insights_playbook.md`、`config/platforms.yaml`：双栏目（《AI时代洞见》《AI新闻近报》）写作铁律与平台配置。
  - `.claude/skills/`：包含 `write-posts` 与 `publish` 技能及三平台实测 DOM 手册（`wechat_mp.md`、`zhihu.md`、`baijiahao.md`）。
  - `content/published/` & `content/drafts/`：含新稿模板 `_template/` 及多篇实测完整图文成稿。

---

## 目录结构

```text
.
├── publisher/                     # 多平台发布 CLI 与自动化脚本
│   ├── __main__.py                # 命令行入口 (list/check/export/paste/publish/mark/login/upload)
│   ├── post.py                    # post.md (YAML Frontmatter + Markdown) 解析与校验
│   ├── adapters/                  # 官方 API（wechat_mp.py）与通用导出器（export.py）
│   └── upload/                    # Playwright 三平台浏览器自动化上传/发布脚本
│       ├── base.py                # 浏览器启动、点击安全护栏、人类节奏、HTML/图片粘贴
│       ├── wechat_mp.py           # 微信公众号自动化
│       ├── zhihu.py               # 知乎专栏自动化
│       └── baijiahao.py           # 百家号自动化
├── tools/                         # 审稿与视觉资产渲染脚本
│   ├── audit_post.py              # 6 道自动审稿闸门
│   ├── render_assets.py           # HTML 2x 截图渲染 + 三平台智能封面裁切
│   └── cover.py                   # Pillow 代码生成封面
├── automation/                    # 每日定时无人值守自动化模板
│   └── daily-ai-media-publish/
│       └── sidecar.json           # Antigravity Cron 定时任务配置模板
├── .claude/skills/                # AI Agent 写稿与发布技能及三平台 DOM 实测手册
├── config/
│   ├── platforms.yaml             # 9 大平台发布方式与字数/素材上限配置
│   └── ai_insights_playbook.md    # 双栏目人设标杆、主编思考协议与审稿规范
├── content/
│   ├── drafts/_template/          # 新稿标准模板
│   ├── drafts/                    # 草稿与测试稿
│   └── published/                 # 已完成三平台发布的完整图文稿件
├── assets/logos/                  # 账号品牌视觉 Logo 方案
├── CLAUDE.md                      # 工作区总规则
├── .env.example                   # 环境变量模板（公众号官方 API 可选）
└── requirements.txt               # Python 依赖
```

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

> 默认调用本机已安装的 **Microsoft Edge**（无需执行 `playwright install`）。如需使用 Chrome，设置环境变量 `PUBLISHER_BROWSER=chrome`。

### 2. 首次扫码登录（仅需一次）

```bash
python -m publisher login
# 或指定单个平台：
python -m publisher login wechat_mp zhihu baijiahao
```

脚本会打开独立浏览器窗口，请自行扫码登录各平台，全部登好后关闭窗口即可。登录态保存在本地 `cookies/browser-profile/`（已被 `.gitignore` 严格忽略，不会提交到仓库）。

### 3. 写稿、出图与自动审稿

1. 复制 `content/drafts/_template/` 为 `content/drafts/YYYY-MM-DD-短标题/` 并编辑 `post.md`。
2. 生成三平台专属封面与正文配图：
   ```bash
   # 将实拍图或本地图片智能裁切为公众号(2.35:1)、知乎(16:9)、百家号(4:3)封面
   python tools/render_assets.py cover <图片URL或本地路径> content/drafts/<稿子>/images

   # 将定制 HTML/SVG 漫画或数据方图按 2x DPI 渲染为高清 PNG
   python tools/render_assets.py html chart.html content/drafts/<稿子>/images/1.png 800 620
   ```
3. 运行 6 道自动审稿闸门：
   ```bash
   python tools/audit_post.py <稿子文件夹名>
   ```

### 4. 自动上传至三平台草稿箱 / 直发

```bash
# 查看所有草稿与各平台发布状态
python -m publisher list

# 仅存草稿箱（默认安全模式，护栏拦截所有发布按钮）
python -m publisher upload <稿子文件夹名>

# 只上传指定平台，并在完成后保持浏览器打开供核对
python -m publisher upload <稿子文件夹名> wechat_mp zhihu --keep-open

# 存完草稿后直接公开发布（需明确传入 --publish）
python -m publisher upload <稿子文件夹名> --publish

# 导出小红书/微博/头条等平台可直接粘贴的文本与 HTML
python -m publisher export <稿子文件夹名>
```

> 如需跳过拟人停顿加速调试，可设置环境变量 `PUBLISHER_FAST=1`。

### 5. 启用每日定时无人值守任务（可选）

将 [`automation/daily-ai-media-publish/sidecar.json`](automation/daily-ai-media-publish/sidecar.json) 中的 `<WORKSPACE_PATH>` 替换为你的本机工作区绝对路径，复制到 `~/.gemini/config/sidecars/daily-ai-media-publish/sidecar.json` 并在 Automations 面板启用，即可每天北京时间 8:00 自动完成选题、调研、写稿、配图、审稿与三平台发布。

---

## 安全与合规声明

- **零敏感信息入库**：`.env`（公众号 AppID/Secret）和 `cookies/`（浏览器登录态与 Cookie）均在 `.gitignore` 中严格排除，本仓库不包含任何个人凭证或会话信息。
- **默认只存草稿**：`publisher/upload/base.py` 内置点击保护，未显式传入 `--publish` 时拒绝点击任何含“发布 / 发表”字样的按钮，“定时发布”“原创”在任何模式下均强制拦截。
- **合规标识**：`post.md` 支持 `ai_generated` 字段，三平台脚本均已对接官方“AI 生成内容 / AI 辅助创作”声明控件，按需配置即可。
