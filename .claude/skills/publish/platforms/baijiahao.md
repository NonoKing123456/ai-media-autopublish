# 百家号：浏览器存草稿手册

2026-11-23 实测跑通，包括标题、带格式的正文、封面和 AI 声明。**每一步都先截图，再按截图里的位置点击**。

## 准备

```
python -m publisher paste <稿子> baijiahao
```

## 步骤

1. 新开标签页，直接打开发文页面 `https://baijiahao.baidu.com/builder/rc/edit?type=news`。右上角有头像说明已登录。
2. 页面上可能有“AI 智能标题”的气泡提示，以及右下角的打分弹窗，点 × 关掉。
3. **标题**：点“请输入标题（2 - 64字）”，用 `type` 输入。
4. **正文**：正文编辑器是放在 iframe 里的 UEditor，**模拟粘贴不起作用**（实测无效）。要改用编辑器自己的接口写入：
   ```js
   const ed = UE_V2.instants.ueditorInstant0;
   ed.setContent(<paste 输出的 html，JSON 字符串>);
   ed.fireEvent('contentchange');
   ed.getContentTxt().length      // 返回正文字数，大于 0 就说明写进去了
   ```
   写入后底部的字数会更新，小标题会显示成加粗的标题样式。
5. **正文配图**：**还没实测**。工具栏里有图片按钮，`find` 能找到正文区域的 file-input（属于“正文 插入 点击上传”）。
6. 往下滚动到“基础信息”区域：
   - **设置封面**：保持“单图”，点“选择封面”，弹窗打开后在“正文/本地上传”页签，用 `find` 找到“点击本地上传”对应的 file-input，用 `file_upload` 上传 cover。系统会自动裁成 4:3，确认无误后点 **“确定”**。
   - **创作声明**：AI 生成的稿子要勾选 **“采用AI生成内容”**。
   - “智能创作 → 自动生成播客”默认是勾选的，保持默认即可。
7. 点底部 **“存草稿”**。顶部出现“内容已存入草稿箱”的提示，同时地址栏多出 `article_id=...`，就说明保存成功。其实正文输入后底部就会显示“已保存”（自动保存），但还是要手动点一次存草稿。
8. **不要点“发布”或“定时发布”**。
9. 登记状态：`python -m publisher mark <稿子> baijiahao <编辑页链接> --state drafted`

## 2026-11-23 补充（正式稿实测）

- 正文更快的写法：从公众号编辑器复制（见 wechat_mp.md），点百家号正文区后按真实按键 `ctrl+v`。
- 用这种方法粘贴后，**小标题会变成普通段落**，参考资料也会挤成一段。粘贴后用 UEditor 修正：
  ```js
  const ed = UE_V2.instants.ueditorInstant0, doc = ed.document;
  const heads = [/* 正文里所有 ## 小标题的文字 */];
  doc.body.querySelectorAll('p').forEach(p => { const t = p.innerText.trim();
    if (heads.includes(t)) { const h = doc.createElement('h2'); h.textContent = t; p.replaceWith(h); } });
  doc.body.querySelectorAll('p').forEach(p => { if (p.innerText.includes('〔1〕') && p.innerText.includes('〔2〕'))
    p.innerHTML = p.innerHTML.replace(/(?:<br\s*\/?>)?\s*〔(\d+)〕/g, (m, n) => (n === '1' ? '' : '<br>') + '〔' + n + '〕'); });
  ed.fireEvent('contentchange');
  ```
- 长文的设置区很靠下，滚轮滚动太慢。用 `find` 找到“选择封面”和“采用AI生成内容”，再用 `scroll_to` 或者按 ref 直接点击。
- 封面用 `cover_4x3.png`（稿子的 `variants.baijiahao.cover`），4:3 裁切后正好完整显示。

## 2026-11-23 补充三（Playwright 脚本实测，`publisher/upload/baijiahao.py`）

- **标题框换成了 Lexical 编辑器**：`.input-box [data-lexical-editor]`，占位文字“请输入标题”盖在上面，点占位文字会被拦截。直接点这个 contenteditable 再输入。正文仍是 UEditor（`UE_V2.instants.ueditorInstant0`）。
- 发文页会**恢复上次没存的内容**，标题要先 `ctrl+a` 再输入，否则会接在旧标题后面。
- 封面弹窗的确认按钮文字是 **“确定 (1)”**（括号里是选中张数）。确定后封面区先转圈，要等图片加载出来再判断成功。
