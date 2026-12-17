# 知乎：浏览器存草稿手册

2026-11-22 实测跑通。**每一步都先截图，再按截图里的位置点击**。

## 准备

```
python -m publisher paste <稿子> zhihu
```

## 步骤

1. 新开标签页，打开 `https://zhuanlan.zhihu.com/write`。右上角有头像说明已登录。
   - 刚跳转后立刻截图可能会报错，先调用 `tabs_context_mcp` 再截图。
2. **标题**：点“请输入标题（最多 100 个字）”，用 `type` 输入。
3. **正文**：点“请输入正文”，用 `type` 输入 `text` 字段，也就是 Markdown 原文。
   - 知乎开启了“Markdown 语法输入”：行首输入 `## ` 会自动变成小标题，实测有效。
   - 列表、加粗等其他 Markdown 语法预计也能转换，但还没逐项验证。长文输入后要截图检查一遍。
   - 也可以试公众号那种模拟粘贴 HTML 的方法（见 wechat_mp.md 第 5 步），但在知乎上**还没实测**。
4. **正文配图**：**还没实测**。工具栏里有“图片”按钮，用 `find` 找到 file-input，再用 `file_upload` 上传。
5. 输入正文后，知乎会**自动保存**：地址栏变成 `/p/<id>/edit`，底部显示“刚刚 · 草稿”，就说明已进草稿箱。
6. 如果是 AI 生成的稿子：底部“发布设置”里可能有创作声明选项（还没实测），截图确认后勾选“包含 AI 辅助创作”之类的选项。
7. **不要点“发布”**。
8. 登记状态：`python -m publisher mark <稿子> zhihu <编辑页链接> --state drafted`

## 2026-11-23 补充（正式稿实测）

- 正文：从公众号编辑器复制，在知乎正文区按真实按键 `ctrl+v`，**小标题能保留**，自动存草稿。
- 参考资料会挤成一段，需要在每个 `〔n〕`（n ≥ 2）前插入软换行。Draft.js 不认直接改 DOM 的结果，要先用 JS 把光标放到 `〔n〕` 的**最后一次出现处**（正文里也有同样的引用标号，不能用第一次出现的位置），再按真实按键 `shift+Return`。**每按一次等 1 秒**，按太快会丢失。做完要截图核对，并确认正文段落没有被误改。
  ```js
  window.caretLast = tok => { const root = document.querySelector('.public-DraftEditor-content');
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n, hit = null, idx = -1;
    while (n = w.nextNode()) { const i = n.data.lastIndexOf(tok); if (i >= 0) { hit = n; idx = i; } }
    if (!hit) return false; root.focus(); const r = document.createRange(); r.setStart(hit, idx); r.collapse(true);
    const s = getSelection(); s.removeAllRanges(); s.addRange(r); return hit.data.slice(idx, idx + 12); };
  ```
- 发布设置（点底部“发布设置”，或者滚到正文末尾）：
  - **添加封面**：用 `find` 找到“添加文章封面”对应的 file-input，直接用 `file_upload` 上传，不会弹出裁剪框。
  - **创作声明**：在下拉框里选 **“包含 AI 辅助创作，作者对内容负责”**。

## 2026-11-23 补充二（正式发表实测）

- **HTML 模拟粘贴在知乎上可以用**：先用临时 file input 把 html 传进页面（见 wechat_mp.md），点一下正文，再对 `.public-DraftEditor-content` 派发 ClipboardEvent('paste')。实测小标题、表格、有序列表、外链（“查看原文”）全部保留，参考资料也是逐行显示，不需要再补换行。**这是知乎首选的方法。**
- 设置项都用 `find` 拿到 ref：“添加文章封面”的 file-input 直接 `file_upload`；“创作声明”下拉框选 option “包含 AI 辅助创作 作者对内容负责”。
- 点“发布”后会弹出“发布成功”，地址变成 `/p/<id>`（不再带 /edit），不需要扫码。

## 2026-11-23 补充三（Playwright 脚本实测，`publisher/upload/zhihu.py`）

- 自动保存后**地址一直停在 `/write`**，不再跳到 `/p/<id>/edit`。看底部“刚刚 · 草稿”判断已保存；编辑链接到 `https://zhuanlan.zhihu.com/drafts` 按标题找。
- 页面文字里夹着**零宽空格 U+200B**，按文字匹配前要先去掉。
- “发布设置”默认折叠，点开后才看得到“创作声明”。
- 封面：点“添加文章封面”框，接住弹出的文件选择框再传文件（页面上有多个 file-input）。
- 创作声明：“创作声明”旁边的“?”会弹出说明框（“我知道了”），要点的是显示“无声明”的那个下拉框，再选“包含 AI 辅助创作 作者对内容负责”。
