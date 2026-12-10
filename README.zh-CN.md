<p align="center"><img src="docs/brand/maplestruct.svg" width="104" alt="MapleStruct 图标：叶脉连成结构的枫叶"></p>

<h1 align="center">MapleStruct</h1>

<p align="center"><b>Your people. Your agents. Your structure.</b></p>

<p align="center">面向人员、AI Agent 与混合团队的 AI 原生可视化管理系统搭建工具。</p>

<p align="center"><a href="../../archive/refs/heads/main.zip"><b>⬇ 下载 ZIP</b></a>（无需 Git）· <a href="#快速开始">git clone</a> · <a href="README.md">English</a> · <a href="docs/USER_GUIDE.zh.md">使用指南</a> · <a href="RELEASE_NOTES.md">发布说明</a> · <a href="docs/SECURITY.zh-CN.md">安全与隐私</a> · <a href="CONTRIBUTING.md">参与贡献</a> · <a href="LICENSE">Apache-2.0</a></p>

---

**快速、简单、省 token，搭出适合自己的管理系统。**

面向企业、团队和个人：一句话描述需求或勾选模块，在画布上调整，然后导出一个真正可用的应用，带账号、权限、数据库和流程。不用写代码，不用云账号，不用搭服务器。

- **快**：一句话或点几下，就生成完整系统（页面、记录表、表单、关键指标、角色、流程）；再点一次即可导出。
- **简单**：所有内容都在画布上修改，可以设置每一部分谁能看、谁能改；批准前可以用任意角色试用。
- **省 token**：AI 只写一份简短的计划，从不写代码，其余都由 MapleStruct 自己生成。在自带示例中，约 1,000 字符的计划生成了 5 个页面的系统和 23 个文件、约 470 KB 的应用。用起点、模块新建和画布上的修改完全不用 AI。
- **真能用，标注如实**：表单保存记录，指标按记录计算，权限由服务器检查；仍需连接或写代码的部分都会明确标出。
- **本机运行**：只需 Python 3.10+ 和浏览器；除非你自己连接 AI 服务，否则不联网。

**适合谁**：想要一套自己的系统、又不想请开发人员的中小企业、部门、实验室、工作室和个人。用于敏感数据或大量用户之前，请先看[已知限制](#已知限制)。

<p align="center"><img src="docs/screenshots/zh/builder.png" alt="MapleStruct 编辑器：页面列表、带关键指标、记录表、表单和流程的画布，以及属性面板"></p>

## 功能

| | |
|---|---|
| **一步新建系统** | 从起点开始（小型团队、行政与人事、实验室、Agent 管理、实验室与 Agent、网站），或从 28 个模块中自选，其中 22 个在导出应用中完全可用 |
| **让 AI 生成** | 一句话描述；AI 挑选并配置模块、数据表和流程，结果先经校验再写入草稿 |
| **可视化画布** | 24 列网格：拖动、调整大小、多选、对齐、组合、复制、撤销 / 重做、自由形状、双击改文字 |
| **角色权限** | 每个页面、板块、元素、列、字段、按钮谁能看到；每个表格、表单谁能修改，每个流程步骤谁能处理；可按任意角色预览 |
| **流程** | 任务、人工、Agent、审批、条件、并行、合并 |
| **数据** | 可编辑的数据表；Excel / CSV 导入先检查再写入；指标和图表按记录计算 |
| **设计风格** | 8 套风格（2 套深色），可用于整个系统或单页；电脑、平板、手机布局 |
| **版本** | 草稿自动保存；只有你本人能批准版本；随时可以回滚 |
| **导出** | 双击即可启动的文件夹：账号、权限、SQLite、流程、导入、用量记录 |

<table>
<tr><td width="50%"><img src="docs/screenshots/zh/new-system.png" alt="新建系统对话框：描述需求让 AI 生成，或选择起点、账号类型和模块"></td>
<td width="50%"><img src="docs/screenshots/zh/workflow.png" alt="流程设计：人员与 Agent 步骤、条件与审批，每一步可设置处理角色"></td></tr>
<tr><td><sub>新建系统：一句话描述，或选择起点和模块。</sub></td><td><sub>流程设计，每一步设置处理角色。</sub></td></tr>
<tr><td><img src="docs/screenshots/zh/try-it.png" alt="试用：系统可以点击，流程以标注的模拟方式运行"></td>
<td><img src="docs/screenshots/zh/styles.png" alt="设计风格：当前页面在 8 种风格下的预览"></td></tr>
<tr><td><sub>试用：导航、表格、表单和模拟的流程运行。</sub></td><td><sub>8 种设计风格，直接用你的页面预览。</sub></td></tr>
</table>

## 人员、Agent 与混合管理

- **人员**：人员登记、项目、任务、考勤、请假、预约、采购、库存、报修，每个都带按状态统计的指标、可编辑的记录表、表单，合适时还有日历或图表。表格可以设置为每个账号只看自己的记录。
- **Agent**：登记 Agent、模型、Skill、MCP 服务和工具，并做能力匹配；Agent 配置、运行日志、审批记录、知识库，以及必须写明来源的用量与费用记录。MapleStruct **不会自行运行或连接 Agent**：Agent 步骤由人工记录结果，模拟的用量始终标为“模拟”。
- **混合**：工作可以分配给人员或 Agent；流程可以混合人工、Agent、审批和条件步骤，每一步只允许指定角色处理。

## 可视化编辑

页面就是导航标签。元素（文字、指标、表格、图表、表单、日历、按钮、图片、流程……）吸附在 24 列网格上，互不重叠；装饰形状可以自由摆放。平板和手机布局跟随电脑布局，也可以单独调整。点 **试用**，画布就变成可以操作的系统。

## AI 对话与实时预览

直接说需求，例如“加一个仪器预约页面”“只有经理能修改库存”“生成一个完整的设备报修系统”。画布会跳到改动处并高亮，一步即可撤销。AI 的回答写入前都会先检查格式和安全规则。

**为什么省 token**：AI 只回复计划或少量修改，从不写代码或 HTML。先选中元素再提问时只发送选中的元素；系统较大时，其他页面只发送提纲。用自带的模拟回答实测“生成一个设备报修系统”：请求约 15,000 字符，回答约 1,000 字符。真实模型会有差异，系统越大，请求越长。

| 连接（由你选择，默认不预设） | 使用方式 |
|---|---|
| Claude Code、Codex（本机命令行） | 使用你自己的订阅登录，不用 API key；如果会按 API 单独计费，会先停止；AI 没有任何工具 |
| OpenAI 兼容接口 | DeepSeek、通义千问、Kimi、智谱、Gemini、OpenAI、OpenRouter 或任何兼容地址；key 用 Windows DPAPI 加密保存 |
| Anthropic 接口 | 使用你自己的 key，规则同上 |
| 本机模型 | Ollama、LM Studio、vLLM 或自定义本机端点 |
| Agent 宿主（Skill） | 安装了 MapleStruct Skill 的 Claude Code 或 Codex 可以领取编辑器里的请求，并回传经过校验的修改 |

每个新的连接目的地都要先经你同意，并写明发送什么（你的消息和草稿）。自动测试只用本地替身，不连接任何 AI 服务，所以你第一次真实使用，就是该服务的第一次实测。

## 真实功能与数据连接

在**导出的应用**里，无需写代码：

- 表单把记录保存到 SQLite；表格可以搜索、排序、翻页、新增、编辑、删除；
- Excel（.xlsx）/ CSV 导入：选工作表、对应字段，追加 / 按关键字段更新 / 替换，写入前逐行列出问题；
- 指标（数量、合计、平均，可筛选）和图表按记录重新计算；未知值显示“—”，不会编造成 0；
- 流程保存每个事项的当前步骤和历史，审批时选择分支；
- 只读绑定外部 SQLite 表或视图（`python app.py link-sqlite`）；用量记录可以用 JSON 写入（`python app.py usage-event`）。

`python app.py check` 和编辑器里的“功能实现状态”会列出仍需连接或写代码的部分；`AI_HANDOFF.md` 是给开发者或 AI 的接入说明。

## 快速开始

需要 **Python 3.10+**（[python.org](https://www.python.org/downloads/)，Windows 安装时勾选 *Add python.exe to PATH*）和 **Microsoft Edge 或 Google Chrome**，无需安装其他东西。

1. **下载**：点 [**⬇ 下载 ZIP**](../../archive/refs/heads/main.zip)，或点绿色的 **Code** 按钮 → **Download ZIP**。使用 Git：
   ```
   git clone https://github.com/Maple-uu/MapleStruct.git
   ```
   带 SHA-256 校验的版本包在 [Releases](../../releases) 页面。
2. **解压**到任意位置（用 `git clone` 下载的无需解压）。
3. **启动**：Windows 双击 `Open-MapleStruct.cmd`（如果 Windows 对下载的文件弹出安全提示，选择“运行”）。macOS / Linux：`python3 scripts/maplestruct.py design workspace open examples/admin-demo/design-session`
4. 浏览器会打开编辑器，里面是一个示例系统（合成数据）。点 **新建系统** 创建你自己的系统。
5. **提交为新版本…** → 你本人批准 → **⋯ → 导出已批准的应用 (.zip)**。

## 安装、更新与卸载

- **安装**：解压到任意位置；除下面的设置目录外，不会写入文件夹以外的位置。
- **更新**：把新版本解压到旧版本旁边，再把你的设计会话（`examples/admin-demo/design-session`，含 `workspace/`）复制过去。设置和 AI 连接会自动保留。
- **卸载**：删除文件夹。如需同时删除设置和加密保存的 key，再删除 `%APPDATA%\MapleStruct` 和 `%LOCALAPPDATA%\MapleStruct`（Windows），或 `~/.config/maplestruct` 和 `~/.local/share/maplestruct`。

**作为 Claude Code / Codex 的 Agent Skill：**
```
python tools/package_skill.py                     # → dist/maplestruct-skill-1.0.0/
dist/maplestruct-skill-1.0.0/install.ps1 -Agent claude -Project <你的项目>     # 或：install.sh --host codex …
python <skill>/scripts/skill_manager.py update    --host claude --scope project --project <目录>
python <skill>/scripts/skill_manager.py uninstall --host claude --scope project --project <目录>
```
安装器会校验每个文件的哈希，不会覆盖其他 Skill，也不会修改宿主设置。`-Scope user -Yes` 对你所有项目生效。

## 导出应用与部署

1. 解压导出的应用，运行 `start.cmd`（Windows）或 `sh start.sh`。
2. 用窗口里显示的一次性设置码创建管理员（密码至少 12 位）。
3. 用 `python app.py user 姓名 --role 角色ID` 添加账号。每个账号只看到自己角色可见的内容，无权的修改会被服务器拒绝。
4. 数据保存在 `private/application.sqlite3`，请定期备份 `private` 文件夹。
5. 应用只监听 127.0.0.1。多人使用时，请放在 HTTPS 反向代理之后，并用 `python app.py serve --origin https://你的域名` 启动。

## 已知限制

- 在 Windows 11 + Microsoft Edge 上测试；macOS / Linux 和 Chrome 预计可用，但不在自动测试范围内。
- AI 连接在自动测试中只用本地替身验证。效果取决于你连接的模型；本机小模型可能通不过格式检查（不合格的修改不会写入）。
- MapleStruct 只记录 Agent 步骤和用量，不运行、不监控 Agent。
- 数据：内置 SQLite，以及只读绑定外部 SQLite 表或视图。其他数据库、API 和附件需要写代码。
- 导出的应用是适合小团队内部使用的基础账号与权限框架，没有单点登录、多因素认证、审计导出或加密备份；对外开放前需要审查。
- 编辑器是单人本机工具，不是多用户网站。
- 内部标识保留历史前缀 `ade`（`ade.site/0.1`、`--ade-*`、生成的设计文件头部 “Generated by ADE”），不会出现在界面上。

## 路线图

- 真实 Agent、模型和 MCP 服务的连接器，逐项授权。
- 更多数据源（其他数据库、HTTP API）和附件存储。
- 导出应用的单点登录、多因素认证、审计导出和加密备份；跨设计版本的数据迁移。
- 在 macOS 和 Linux 上运行自动测试。
- 界面细节，例如页面列表中长页面名与角色标签并排时的显示。

## 许可证

[Apache License 2.0](LICENSE)（`SPDX-License-Identifier: Apache-2.0`），另见 [NOTICE](NOTICE) 和 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。可以免费使用、修改和分发，包括商业用途。导出的应用包含按同一许可证授权的 MapleStruct 运行时文件（`LICENSES/` 文件夹里附有副本）；你的设计、数据和处理函数代码归你所有。
