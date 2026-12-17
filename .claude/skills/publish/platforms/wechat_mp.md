# 微信公众号：浏览器存草稿手册

2026-11-22 实测跑通。坐标会随窗口大小变化，**每一步都先截图，再按截图里的位置点击**，下面给的位置只作参考。

## 准备

```
python -m publisher paste <稿子> wechat_mp
```
拿到 title、digest、html、cover、body_images。

## 步骤

1. 新开标签页，打开 `https://mp.weixin.qq.com/`。看到首页（左侧有“内容管理”）说明已登录；如果出现登录二维码，停下来请用户扫码。
2. 在“新的创作”里点 **“文章”**。编辑器会在**新标签页**打开，用 `tabs_context_mcp` 拿到新的 tabId。
3. 编辑器可能先弹出一到多个功能介绍弹窗，点“我知道了”或右上角 ×，直到看见“请在这里输入标题”。
4. **标题**：点标题框，用 `type` 输入（≤64 字）。
5. **正文**：点“从这里开始写正文”使编辑器获得焦点，再用 `javascript_tool` 模拟粘贴 HTML。这样加粗、小标题、列表、引用的格式都能保留：
   ```js
   const html = <paste 输出的 html，JSON 字符串>;
   const el = document.activeElement;   // 应该是 DIV.ProseMirror
   const dt = new DataTransfer();
   dt.setData('text/html', html);
   dt.setData('text/plain', html.replace(/<[^>]+>/g, ''));
   el.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
   [el.className, el.isContentEditable]
   ```
   返回值里如果没有 `ProseMirror`，说明焦点不对，重新点一下正文区域再试。
6. **正文配图**（body_images 非空时）：本地图片不能直接放进 HTML。**尚未实测**，预计做法：把光标放到要插图的位置，点工具栏“图片 → 本地上传”，用 `find` 找到 file-input（“本地上传”），再用 `file_upload` 上传。
7. 点右下角 **“文章设置”** 展开设置区：
   - **摘要**：点摘要框（“选填，不填写则默认抓取正文开头……”），输入 digest（≤120 字）。
   - **封面**：鼠标悬停在“拖拽或选择封面”上，弹出菜单后点 **“从图片库选择”** → 用 `find` 找到弹窗里的 file-input（就在“上传文件”旁边）→ `file_upload` 上传 cover → 选中图片 → **“下一步”** → 裁剪页面直接点 **“确认”**。
   - **创作来源**：稿子是 AI 生成的（ai_generated 为 true）时，点“创作来源”声明 AI 生成。平台按《人工智能生成合成内容标识办法》要求这样做。**这一步还没实测选项内容**，先截图看清楚再选。
8. 点底部 **“保存为草稿”**。左侧“历史版本”里出现一条“手动保存”记录，就说明保存成功。
9. **不要点“发表”**。
10. 登记状态：`python -m publisher mark <稿子> wechat_mp --state drafted`

## 已知问题

- `navigate` 刚跳转后立刻截图，可能报“page navigated to a different domain”，这是因为页面还在跳转。先调用 `tabs_context_mcp`，再截图即可。
- 打开编辑器的那个首页标签页，用完后可以关掉。编辑器标签页留着，方便用户检查。

## 2026-11-23 补充（正式稿实测）

- 长文（6000 字级）用第 5 步的 HTML 模拟粘贴完全可用，参考资料的换行要先把 `\n〔` 换成 `<br>〔`（现在 render_html 已经开启 nl2br，会自动处理）。
- **创作来源**：点“创作来源 → 未添加”，弹窗里选 **“内容由AI生成”**，再点“确认”。设置区会显示“内容由AI生成”。
- 封面在 1:1 分享卡片里会被裁成正方形，tools/cover.py 生成的封面标题在左侧，裁切后仍然能看清。
- **公众号存完草稿后，就是其他平台的正文来源**：在正文里点一下，按 `ctrl+a`、`ctrl+c`（真实按键），到其他平台按 `ctrl+v`。这样比再传一次 HTML 快得多。

## 2026-11-23 补充二（正式发表实测）

- **把正文传进页面最快的办法**：用 JS 在页面上临时加一个 `<input type=file id=__claude_src>`，用 `file_upload` 把 `paste` 生成的 html 文件传进去，再用 `window.__src_html = await input.files[0].text()` 读出来。这样不用在脚本里内嵌上万字。
- **坑**：编辑器页面上有**两个** `.ProseMirror`，`[0]` 是标题，`[1]` 是正文。粘贴时一定要用 `document.querySelectorAll('.ProseMirror')[1]`，不要用 `activeElement`，否则正文会被贴进标题框。
- 公众号不允许外链，`[查看原文](url)` 要先换成纯文本网址。
- 粘贴后如果出现“检测到Markdown语法 / 转换格式”横条，直接关掉，**不要点转换**。
- 悬停封面框后，用 `find` 找“从图片库选择”再按 ref 点击，不要按坐标点。按坐标容易误点到“原创”，会弹出原创声明。原创声明需要同意协议，必须由用户自己决定。
- **发表流程**：先“保存为草稿”，再点“发表” → 弹窗里“群发通知”默认开启（个人号每天 1 次）→ 点“发表” → “继续发表” → **弹出微信验证二维码，必须由管理员用手机扫码**。这一步 Claude 做不了，要请用户扫码。

## 2026-11-23 补充三（小标题样式，重要）

- **公众号会丢掉 `<h2>/<h3>` 的默认样式**：编辑器里看着正常，发表后小标题变成 16px、不加粗，和正文没有区别。
- 现在 `python -m publisher paste <稿子> wechat_mp --out <文件>` 会自动调用 `wechat_style()`，把小标题改成带内联样式的段落：
  - 二级标题：20px、加粗、深蓝 #1f3a5f、上间距 32px
  - 三级标题：17px、加粗、橙色 #b8641e、上间距 24px
  同时会把外链改成纯文本网址。**公众号一律使用 `--out` 生成的 html，不要用 render_html 的原始输出。**
- **验证方法**：存草稿后，在草稿箱点卡片标题，会打开读者视角的预览页（`/s?__biz=...&tempkey=...`）。在 `#js_content` 里检查小标题的 computed fontSize 和 fontWeight，这就是读者最终看到的样式。深色模式下颜色会被自动调浅，属于正常现象。
- 悬停封面框后，菜单经常在点击前就消失，结果点到下面的“原创”。改用 JS 直接点击：在 `.js_cover_opr` 里找文字是“从图片库选择”的 `<a>`，调用 `.click()`。
- 编辑页的地址不能去掉 token，否则会跳到“请重新登录”。要重新打开草稿，从草稿箱进入。

## 2026-11-23 补充四（Playwright 脚本实测，`publisher/upload/wechat_mp.py`）

- 页面上有 3 个 `.js_cover_opr`，前两个是隐藏的；空封面时可见的是 `#js_cover_null`，“从图片库选择”是其中的 `a.js_imagedialog`。
- 摘要框是 `#js_description`，计数器靠按键事件更新，要逐字输入（fill 后显示 0/120）。
- 创作来源也有隐藏的同名行，要点可见的那一行里的“未添加”。
