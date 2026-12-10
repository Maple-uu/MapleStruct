# 端到端检查

在真实的 Edge / Chrome 里，用鼠标和键盘操作工作台，检查功能是否正常、浏览器控制台有没有错误，以及无障碍（axe-core，WCAG 2.2 A/AA）。

```
python checks/builder_e2e.py      系统搭建：编辑、页面、插入、多选、试用、版本审批、设计风格、深色模式、
                                  AI 助手（本地替身）、任意模型连接、考勤与请假模板、角色、
                                  新建系统（模块组合与 AI 生成整个系统，本地替身）
python checks/workspace_e2e.py    经典工作区 /classic
python checks/management_e2e.py   验收场景 A 团队 / B Agent / C 混合：新建、响应式、撤销重做、角色预览、
                                  功能状态、Excel 导入、流程模拟、AI 修改（本地替身）、草稿恢复、批准与回滚；
                                  导出后独立运行：首次设置、多角色登录、页面与设计一致、权限拒绝、增删改、
                                  应用内导入、SQLite 绑定、流程审批、用量与费用（模拟器）、重启后数据保留
```

`management_e2e.py` 每项结果记为 Passed / Failed / Blocked（前一步失败时），写入 `checks/results/management-e2e/results.json`。它需要 openpyxl 生成 Excel 测试文件（只用于测试；搭建平台和导出的应用本身不需要）。Agent 相关步骤只使用内置模拟器，不连接任何真实 Agent、模型或付费服务。

## 准备

- Node.js 18 或更高。
- Microsoft Edge 或 Google Chrome。
- 在 `tools/js` 目录运行 `npm ci --ignore-scripts`（版本由 `package-lock.json` 固定）。

## 说明

- 检查在 `.sandbox/` 里的示例会话副本上运行，不会改动 `examples/` 里的示例。
- 截图和结果写入 `checks/results/`，这个目录被 git 忽略。
- AI 相关步骤使用本地替身（`tests/fixtures/fake_claude_cli.py`、`fake_codex_cli.py`、`fake_model_server.py`）：不联网，不需要任何账户，也不产生费用。
