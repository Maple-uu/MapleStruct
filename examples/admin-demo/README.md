# 示例：实验室管理系统（合成数据）

打开工作台时使用的演示设计会话。所有人员、物品、金额、日期都是虚构的。

| 文件夹 | 内容 |
|---|---|
| `design/` | 需求（`brief.json`）、参考卡片与偏好示例 |
| `design-session/` | 设计会话：候选方向、版本、审批记录。`workspace/` 里是你本机的草稿和 AI 对话，不会提交到 git |
| `design-system/` | 从已批准版本导出的设计系统：tokens、CSS 变量、DESIGN.md |
| `site/` | 示例页面的内容与样式（6 个场景 × 中英文），第一次打开时会被转换成可编辑的系统 |
| `gallery/`、`studio/` | 浏览、比较、微调设计方向的工具页面 |

打开：在仓库根目录双击 `Open-MapleStruct.cmd`，或运行 `python scripts/maplestruct.py design workspace open examples/admin-demo/design-session`。

改了 `site/app.css` 或 `site/app.js` 之后，运行 `python examples/admin-demo/make_asset_manifest.py` 更新素材哈希。
