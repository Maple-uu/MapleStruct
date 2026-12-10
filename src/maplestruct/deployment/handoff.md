# 从已确认设计交付可用系统

先看三份文件：`app-spec.json`（ade.app-spec/1：页面、数据模型、角色权限、流程、外部连接和 designLock）、`implementation.json`（组件 ID、字段和待实现的业务动作）、`private/design.json`（经用户批准的设计，SHA-256 即 designLock）。所有页面复用设计器的渲染器，所以运行中的页面就是批准的设计。设计里标为初始数据的导入表随包交付，其余业务表从空表开始。

1. 在导出目录运行 `python app.py check`。它逐个列出组件状态：implemented（已实现）、needs-connection（需要接入数据或外部系统）、needs-host（需要实现业务函数）、unsupported（设计本身无效）。表单、记录增删改、Excel/CSV 导入、按筛选统计的 KPI 和图表、账号和角色权限、流程事项与审批都有内置实现。`app-spec.json` 的 integrations 列出所有未接入的连接。
2. 第一次运行 `python app.py serve`（Windows 双击 start.cmd）时，窗口会显示一次性设置码；用浏览器打开地址，输入设置码创建管理员（密码至少 12 位）。其他账号由部署管理员创建：`python app.py user NAME --role ROLE`（角色以 app-spec.json 为准）。会话为 HttpOnly Cookie，保存在数据库中，服务重启后仍有效，8 小时过期。登录失败按 IP 限速。
3. 权限由服务器执行：每个账号只收到自己角色可见的页面、组件、列和数据；表格和表单的 editRoles 决定谁能写；流程步骤的 roles 决定谁能处理。浏览器里隐藏的东西不能代替这些检查，自己实现的处理函数也必须再次检查。
4. 用户自己的 AI 按 requiredHandlers 实现 functions.py。HANDLERS 用稳定组件 ID（含按钮和批处理后缀）映射到函数，签名 `handler(db, account, values)`。db 是当前事务，account 含已认证的 name 和 role，values 是不可信的字段或记录选择。处理函数必须验证参数、对每个目标记录和数据源授权、处理并发和失败；成功后由服务统一提交，失败抛 ValueError 或 PermissionError。KPI 处理函数只读并返回实际值。附件字段需另接受控的上传、存储和下载接口。
5. 数据：可编辑表格可导入 .xlsx 或 .csv（标准库解析，不需要额外依赖）。表头为设计字段 ID 或标签，数据行追加，每次至多 2,000 行，公式取 Excel 保存的值，类型错误按行列报告并整批拒绝。只读数据库绑定由部署管理员执行 `python app.py link-sqlite TABLE /absolute/path/db.sqlite VIEW`，源表或视图须提供所有设计列，至多 10,000 行；数据库变化后统计随页面更新。其他数据库需实现受控的数据适配器，连接信息只放在服务器环境，不写入设计、前端或日志。
6. 流程：事项、当前步骤、处理人和历史由服务器保存。条件和审批步骤由有权限的人选择出口；并行分支自动展开，合并步骤等待所有分支。Agent 步骤目前由人工“记录 Agent 结果”（历史中为 manual-complete），系统不会自动调用 Agent。接入真实 Agent 需要用户单独授权和适配器。
7. 用量与费用：把计量或账单数据转换成一行 JSON，经标准输入交给 `python app.py usage-event`。字段：agent、run_id（必填）；source（provider-api / meter / manual）；tokens 或 input_tokens + output_tokens；duration_ms、model、status、observed_at；有费用时必须同时给 cost、三位币种 currency 和 cost_type（provider-reported 账单 / calculated 用量×价格，须附 basis / estimated / subscription / local-infra）。未知的值留空，页面显示“—”，不会当作 0。同一 agent + run_id 重复发送相同内容会被忽略，内容不同会被拒绝；一个部署只用一种币种。`python app.py simulate-usage AGENT --runs 3` 只生成标为 simulated 的演示记录，不是真实费用。`python app.py agent-status NAME STATUS` 记录连接器报告的连接状态（notConnected / simulated / connected / error / unknown），不得把模拟写成 connected。
8. 本机服务绑定回环地址。多人部署使用受管理的 HTTPS 反向代理，保留预期 Host，运行 `python app.py serve --origin https://your-domain.example`。只代理应用服务，保护 private 目录和备份。替换设计前备份 private，按字段和稳定 ID 迁移已有数据。验收应包括授权账号从另一浏览器访问同一实例、写入、统计变化、跨角色拒绝和退出。
