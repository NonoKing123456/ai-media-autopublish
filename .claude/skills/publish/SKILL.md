---
name: publish
description: 把 content/drafts/ 里 status 为 ready 的稿子发到各平台草稿箱。用户说“发布/发出去/一键发/存到草稿箱”时使用。
---

# 一键发布（存草稿）

总原则：**默认只存草稿**，由用户自己点发布。只有用户在当次请求里明确要“直接发布”时，才在 upload 后面加 `--publish`（见 2.1），并且要先在清单里写明“会公开发布”、得到确认。**“定时发布”“原创”在任何情况下都不点。**

## 1. 选稿和校验

1. 运行 `python -m publisher list`，找出 `status: ready` 的稿子。用户指定了哪篇就只发那篇。
2. 逐篇运行 `python -m publisher check <稿子>`。没通过的不发，告诉用户原因。
3. 运行 `python -m publisher publish <稿子>`。这一步会导出各平台成稿到 `content/out/`；如果配置了 wechat_api，会直接走接口。
4. **给用户看清单并等确认**：列出每篇的标题，以及要存草稿的平台和各自的方式（浏览器 / 接口 / 只导出）。

## 2. 浏览器平台（platforms.yaml 里 method: browser）

### 2.1 优先用脚本：`python -m publisher upload`

公众号、知乎、百家号已经写成 Playwright 脚本（`publisher/upload/`），比 Claude in Chrome 逐步截图快得多、也便宜得多。

- 首次使用：`pip install -r requirements.txt`（用本机 Edge，**不需要** `playwright install`；想换 Chrome 就设环境变量 `PUBLISHER_BROWSER=chrome`）。
- 登录：`python -m publisher login [wechat_mp zhihu baijiahao]`，会打开登录页，**由用户自己扫码/登录**，登好后关掉浏览器窗口。登录状态存在 `cookies/browser-profile/`（独立配置，**不共用日常 Edge 的登录**；Claude 不读这个目录）。脚本报“需要登录”时，请用户运行这条命令。
- 存草稿：第 1 步清单得到用户确认后，运行
  `python -m publisher upload <稿子> [平台...] --yes`
  （不带 `--yes` 时脚本会自己再问一次 y/N；加 `--keep-open` 可以做完后不关浏览器，方便用户检查）。
- 默认只存草稿：所有点击都过一道保护，按钮文字含“发布 / 发表 / 定时发布 / 原创”会直接抛异常（“发布设置”除外，它只是展开设置区）。
- **直接发布**：`upload <稿子> --publish --yes`。存完草稿后，再用单独的 `publish_click` 点发布，它只放行“发布 / 发表 / 继续发表 / 确认发布”等按钮，“定时 / 原创”照样拦截。成功后登记为 published，并保存截图 `upload-<平台>-published.png`。
  - 公众号发表会弹出二维码，要**管理员用手机微信扫码**，脚本最多等 5 分钟。
  - 正文有本地配图没上传时，不会发布，只留草稿。
  - ⚠ 发布这一步还没用脚本真机测过，百家号的发布流程连手动都没实测过，第一次用要盯着看。
- 每步都会校验（字数、地址变化、成功提示）。成功的平台自动 `mark --state drafted` 并附链接（公众号链接里的 token 不记录，只记 appmsgid，去草稿箱打开）。失败的平台打印失败的步骤，截图在 `content/out/<稿子>/upload-<平台>-fail.png`，然后继续下一个平台，最后打印汇总表。
- 已是 drafted 的平台默认跳过；要重新存一份加 `--force`（会在平台上多出一份草稿）。
- **正文本地配图已支持全自动上传**（2026-11-23 三平台实测跑通）：`paste_data` 会将本地 `![...](images/...)` 转为 `[[IMG_i]]` 占位符，公众号与知乎通过定位占位符并派发图片 `File` 粘贴事件上传，百家号通过 UEditor 光标定位 + 工具栏插图弹窗上传。若全部传齐则不再阻断 `--publish`；如有遗漏仍会在汇总中提示。

### 2.2 脚本失败的平台：回退到 Claude in Chrome 手动操作

先看失败截图和失败的步骤，再按下面的手册只补做那个平台。**手动跑通后，把页面变化同步改进 `publisher/upload/<平台>.py`，并更新手册**，下次继续用脚本。

先读 `anthropic-skills:chrome-browser` 技能，再加载 Claude in Chrome 工具。用 `list_connected_browsers` 确认浏览器已连接；没连上就告诉用户，并停下来。

然后逐个平台按手册操作，**动手前先读对应手册**：

| 平台 | 手册 | 状态 |
|---|---|---|
| 公众号 wechat_mp | [platforms/wechat_mp.md](platforms/wechat_mp.md) | ✅ 已实测；upload 脚本 2026-11-23 跑通 |
| 知乎 zhihu | [platforms/zhihu.md](platforms/zhihu.md) | ✅ 已实测；upload 脚本 2026-11-23 跑通 |
| 百家号 baijiahao | [platforms/baijiahao.md](platforms/baijiahao.md) | ✅ 已实测；upload 脚本 2026-11-23 跑通 |

推荐顺序：**先做公众号**（用 HTML 粘贴，格式最完整），再从公众号编辑器复制正文，粘贴到知乎和百家号，这样最快。
封面：稿子没有封面时，用 `python tools/cover.py <稿子> --sub 副标题 --kicker 角标` 生成，会同时生成 2.35:1 和 4:3 两种比例。

通用规则：
- 每个平台新开一个标签页，操作中每一步都截图核对，不要凭记忆里的坐标盲点。
- 填稿用的数据一律取自 `python -m publisher paste <稿子> <平台>` 的输出，不要手抄正文。
- AI 生成的稿子，要在平台的“创作来源 / 创作声明”里声明是 AI 生成。
- 遇到登录页、二维码、验证码或短信验证，**停下来请用户处理**，不要自己尝试。
- 某个平台同一步骤连续失败 2–3 次，就跳过这个平台，记为失败，继续做下一个，最后统一汇报。
- 存草稿成功后运行 `python -m publisher mark <稿子> <平台> [链接] --state drafted` 登记状态。
- 编辑页标签页留着，方便用户检查；中间开的其他标签页用完就关掉。

## 3. 其他平台

- **xhs_mcp / sau**：工具还没装，先用导出的成稿，告诉用户文件位置。
- **export**：告诉用户 `content/out/<稿子>/<平台>.txt` 的位置，由用户手动发布。

## 4. 用户发表之后

用户说某个平台已经发表了，就运行 `python -m publisher mark <稿子> <平台> [链接]`（默认登记为 published）。全部平台都登记为 published 后，稿子会自动移到 `content/published/`。

## 5. 汇报

用一张表汇报每篇稿子在每个平台的结果：已存草稿（附链接）、失败（附原因）、需要用户手动操作。

## 跑通新平台后

把实测有效的步骤写成 `platforms/<平台>.md`，把 platforms.yaml 里该平台的 method 改成 `browser`，并更新上面的表格。
