/* MapleStruct — system builder (Phase 08.2) — shared pieces: DOM helpers, dialogs, menus, the builder's own text (中文 / English),
   the local server API, document operations and the undo history. The builder edits ONE ade.site/0.1 document; the
   renderer (site-render.js) draws it, the same code that draws the preview and the export. */
(function () {
  "use strict";
  var B = window.ADEB = {};
  var SR = window.MAPLESTRUCT_SITE_RENDER, RL = SR.layout, RD = SR.doc;
  B.SR = SR; B.RL = RL; B.RD = RD;
  var $ = B.$ = function (s, r) { return (r || document).querySelector(s); };
  B.$$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var clone = B.clone = function (x) { return x === undefined ? undefined : JSON.parse(JSON.stringify(x)); };
  var clamp = B.clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };

  // ---------------------------------------------------------------- builder text ([中文, English])
  var TXT = {
    app: ["MapleStruct", "MapleStruct"], product: ["MapleStruct · 用模块和 AI 搭建管理系统与网站", "MapleStruct · build management systems and websites from modules and AI"], pages: ["页面", "Pages"], insert: ["插入", "Insert"], layers: ["图层", "Layers"], props: ["属性", "Properties"], style: ["样式", "Style"],
    undo: ["撤销", "Undo"], redo: ["重做", "Redo"], desktop: ["电脑", "Desktop"], tablet: ["平板", "Tablet"], mobile: ["手机", "Mobile"],
    device: ["设备", "Device"], zoom: ["缩放", "Zoom"], fit: ["适合窗口", "Fit"], tryIt: ["试用", "Try it"], stopTry: ["结束试用", "Stop trying"],
    tryHint: ["试用模式：可以点导航、筛选表格、提交表单（只改本页的样本数据）。按 Esc 回到编辑。", "Try mode: use the navigation, tables and forms (only this page's sample data changes). Esc returns to editing."],
    openPreview: ["在新标签页预览", "Preview in a new tab"], more: ["更多", "More"], lang: ["English", "中文"], langTip: ["切换界面语言", "Switch interface language"],
    saved: ["已自动保存 {t}", "Saved {t}"], saving: ["正在保存…", "Saving…"], notSaved: ["尚未修改", "No changes yet"],
    saveFail: ["保存失败：{e}", "Not saved: {e}"], offline: ["连接中断：修改保留在本页，恢复后自动保存", "Connection lost: changes are kept here and saved when it is back"],
    propose: ["提交为新版本…", "Propose as a version…"], proposeTitle: ["提交为待批准版本", "Propose as a version"],
    proposeBody: ["把当前系统（全部页面、元素和样本数据）提交为待批准的修改。批准前不会成为正式版本；批准后也可以回滚。", "Proposes the current system (all pages, elements and sample data) as a pending change. Nothing becomes official before you approve it, and an approved version can be rolled back."],
    note: ["说明（可选）", "Note (optional)"], submit: ["提交", "Propose"], cancel: ["取消", "Cancel"], close: ["关闭", "Close"], ok: ["确定", "OK"],
    pendingBar: ["待批准的修改 {id}（{n} 项改动）", "Pending change {id} ({n} changes)"], approve: ["批准…", "Approve…"], reject: ["拒绝…", "Reject…"],
    viewDiff: ["查看改动", "View changes"], approveTitle: ["批准这个版本？", "Approve this version?"],
    approveBody: ["批准后，它会成为正式的已批准版本（可在历史中回滚）。只有你本人可以做这个决定。", "Once approved it becomes the official version (it can be rolled back from the history). Only you can make this decision."],
    approveBtn: ["批准", "Approve"], rejectTitle: ["拒绝这个修改？", "Reject this change?"], rejectBtn: ["拒绝", "Reject"], reason: ["原因（可选）", "Reason (optional)"],
    approved: ["已批准为 {v}", "Approved as {v}"], rejected: ["已拒绝", "Rejected"], proposed: ["已提交：{id}", "Proposed: {id}"],
    pendingBlocks: ["已有待批准的修改 {id}：先批准或拒绝它", "Change {id} is pending: approve or reject it first"],
    nothingNew: ["与已批准版本相同，无需提交", "Same as the approved version: nothing to propose"],
    conflict: ["设计在别处（命令行、Agent 或另一个窗口）被修改了。没有覆盖任何内容，已重新读取。", "The design changed elsewhere (CLI, Agent or another window). Nothing was overwritten; it has been reloaded."],
    recovered: ["已恢复上次未提交的编辑（自动保存于 {t}）。", "Restored your unsubmitted edits (autosaved {t})."], discardDraft: ["丢弃这些编辑", "Discard these edits"],
    discardTitle: ["丢弃未提交的编辑？", "Discard unsubmitted edits?"], discardBody: ["回到{what}。可以用“撤销”找回。", "Go back to {what}. You can undo this."],
    whatApproved: ["已批准的版本", "the approved version"], whatPending: ["待批准的版本", "the pending version"], whatDemo: ["示例页面", "the demo pages"],
    baseChanged: ["注意：这些编辑开始后，已批准的版本变了（现在是 {v}）。", "Note: the approved version changed after these edits began (now {v})."],
    fromDemo: ["这是把示例页面转换成的可编辑系统（{s} · {l}）。所有文字双击即可修改。", "These are the demo pages converted into an editable system ({s} · {l}). Double-click any text to change it."],
    changeDemo: ["换示例场景…", "Other demo…"], startBlank: ["从空白开始…", "Start blank…"], dismiss: ["知道了", "Got it"],
    demoTitle: ["从示例页面开始", "Start from the demo pages"], scenario: ["场景", "Scenario"], siteLang: ["系统语言", "System language"],
    replaceWarn: ["会替换当前的全部页面（可以撤销）。", "Replaces all current pages (you can undo this)."], use: ["使用", "Use"],
    blankTitle: ["从空白系统开始？", "Start with a blank system?"], blankName: ["系统名称", "System name"], create: ["创建", "Create"],
    classic: ["经典工作区（08.1）", "Classic workspace (08.1)"], shortcuts: ["快捷键", "Keyboard shortcuts"], help: ["使用说明", "How it works"],
    // pages
    newPage: ["新建页面", "New page"], newPageTitle: ["新建页面", "New page"], pageName: ["页面名称", "Page name"], tplBasic: ["基础", "Basic"],
    tplAgent: ["Agent 管理", "Agent management"], tplAdmin: ["管理系统", "Admin system"], tplHr: ["考勤与请假", "Attendance & leave"], tplWeb: ["对外展示页", "Public pages"], rename: ["重命名", "Rename"], duplicate: ["创建副本", "Duplicate"],
    setHome: ["设为首页", "Set as home page"], home: ["首页", "Home"], hideNav: ["在导航中隐藏", "Hide from navigation"], showNav: ["在导航中显示", "Show in navigation"],
    hiddenNav: ["导航中隐藏", "hidden from nav"], moveUp: ["上移", "Move up"], moveDown: ["下移", "Move down"], del: ["删除", "Delete"],
    moveToGroup: ["移到分组", "Move to group"], noGroup: ["不分组", "No group"], newGroup: ["新建分组…", "New group…"], groupName: ["分组名称", "Group name"],
    renameGroup: ["重命名分组", "Rename group"], deleteGroup: ["删除分组（页面保留）", "Delete group (keeps its pages)"],
    delPageTitle: ["删除页面“{n}”？", "Delete page “{n}”?"], delPageBody: ["页面上的 {b} 个元素会一起删除；指向它的链接会被清除。可以用“撤销”恢复。", "Its {b} elements go with it and links to it are cleared. You can undo this."],
    lastPage: ["系统至少要有一个页面", "A system needs at least one page"], copySuffix: ["副本", "copy"], pageMenu: ["页面操作", "Page actions"],
    // insert
    elements: ["元素", "Elements"], shapes: ["装饰形状", "Shapes"], sectionTpls: ["板块模板", "Section templates"],
    insertHint: ["单击插入到所选板块，或拖到画布上的任意位置。", "Click to add to the selected section, or drag onto the canvas."],
    rect: ["矩形", "Rectangle"], ellipse: ["椭圆", "Ellipse"], line: ["线条", "Line"], arrow: ["箭头", "Arrow"], path: ["手绘", "Drawing"],
    inserted: ["已插入：{n}", "Added: {n}"], sectionAdded: ["已添加板块：{n}", "Section added: {n}"],
    // layers
    section: ["板块", "Section"], deco: ["装饰", "Decoration"], hiddenOn: ["在{d}隐藏", "hidden on {d}"], lockedTag: ["已锁定", "locked"],
    show: ["显示", "Show"], hide: ["隐藏", "Hide"], lock: ["锁定", "Lock"], unlock: ["解锁", "Unlock"],
    // selection / actions
    copy: ["复制", "Copy"], cut: ["剪切", "Cut"], paste: ["粘贴", "Paste"], group: ["组合", "Group"], ungroup: ["取消组合", "Ungroup"],
    editText: ["编辑文字", "Edit text"], selectSection: ["选择所在板块", "Select its section"], hideHere: ["在此设备隐藏", "Hide on this device"],
    showHere: ["在此设备显示", "Show on this device"], toFront: ["置于顶层", "Bring to front"], toBack: ["置于底层", "Send to back"],
    forward: ["上移一层", "Bring forward"], backward: ["下移一层", "Send backward"], align: ["对齐", "Align"],
    alignLeft: ["左对齐", "Align left"], alignCenter: ["水平居中", "Align centres"], alignRight: ["右对齐", "Align right"],
    alignTop: ["顶端对齐", "Align top"], alignMiddle: ["垂直居中", "Align middles"], alignBottom: ["底端对齐", "Align bottom"],
    distH: ["水平等距分布", "Distribute horizontally"], distV: ["垂直等距分布", "Distribute vertically"],
    selected: ["已选 {n} 项", "{n} selected"], lockedNoMove: ["已锁定，不能移动（在属性里解锁）", "Locked: it cannot move (unlock it in Properties)"],
    lockedNoDel: ["锁定的元素没有删除", "Locked elements were not deleted"], copied: ["已复制 {n} 项", "Copied {n}"], pasted: ["已粘贴 {n} 项", "Pasted {n}"],
    clipEmpty: ["剪贴板是空的", "Nothing copied yet"], needTwo: ["至少选择 2 个元素", "Select at least 2 elements"], needThree: ["至少选择 3 个元素", "Select at least 3 elements"],
    sameSection: ["只能组合同一板块中的元素", "Only elements of one section can be grouped"],
    addSection: ["添加板块", "Add section"], dupSection: ["复制板块", "Duplicate section"], delSection: ["删除板块", "Delete section"],
    delSecTitle: ["删除板块“{n}”？", "Delete section “{n}”?"], delSecBody: ["其中的 {b} 个元素会一起删除。可以撤销。", "Its {b} elements go with it. You can undo this."],
    resetDevice: ["恢复{d}的自动排列", "Back to automatic {d} layout"], ownLayout: ["此板块在{d}上使用单独的排列", "This section has its own {d} arrangement"],
    autoLayout: ["{d}排列由电脑排列自动生成（按阅读顺序）", "The {d} arrangement follows the desktop one (reading order)"],
    // properties
    pageProps: ["页面", "Page"], siteProps: ["系统", "System"], secProps: ["板块", "Section"], position: ["位置与大小", "Position and size"],
    visibility: ["显示在", "Visible on"], name: ["名称", "Name"], nameHint: ["只在编辑器中显示，用于图层和说明", "Shown in the editor only (layers, notes)"],
    moreSettings: ["更多设置", "More settings"], addItem: ["添加", "Add"], removeItem: ["删除这一项", "Remove this item"], dragToSort: ["拖动排序", "Drag to reorder"],
    upload: ["选择图片…", "Choose picture…"], uploading: ["正在上传…", "Uploading…"], removeImage: ["移除图片", "Remove picture"],
    imageRule: ["PNG、JPEG 或 WebP，最大 3 MB，保存在本机。", "PNG, JPEG or WebP up to 3 MB, stored on this computer."],
    noLink: ["无链接", "No link"], linkPage: ["站内页面", "A page"], linkUrl: ["网址或邮箱", "Web or mail address"],
    urlRule: ["只允许 https://、http:// 或 mailto:", "Only https://, http:// or mailto:"], badUrl: ["这个地址不允许：{e}", "Address not allowed: {e}"],
    chooseIcon: ["选择图标", "Choose icon"], noIcon: ["无图标", "No icon"], themeColor: ["主题色", "Theme colour"], custom: ["自定义", "Custom"],
    defaultOpt: ["默认", "Default"], table: ["数据表", "Data table"], none: ["无", "None"], rows: ["行", "rows"], cols: ["列", "columns"],
    xLabel: ["列（X）", "Column (X)"], yLabel: ["行（Y）", "Row (Y)"], wLabel: ["宽（列）", "Width (columns)"], hLabel: ["最小高度（行，1 行 = 8 px）", "Min height (rows, 1 row = 8 px)"],
    rot: ["旋转（度）", "Rotation (°)"], layer: ["层", "Layer"], layerBack: ["元素后面", "Behind elements"], layerFront: ["元素前面", "In front of elements"],
    siteLangHint: ["系统内置文字（分页、筛选、日期）的语言；不会翻译你写的内容", "Language of the built-in texts (paging, filters, dates); your own text is not translated"],
    sampleNote: ["编辑和试用时使用样本数据；导出的应用把记录保存在自己的数据库里（⋯ → 编辑数据表 / 导入 Excel / CSV）", "While editing and trying, tables use sample data; the exported app keeps its records in its own database (⋯ → Edit data table / Import Excel / CSV)"],
    nothingSel: ["在画布上单击元素来选择它；双击文字直接修改。", "Click an element on the canvas to select it; double-click text to change it."],
    width4: ["1/4", "1/4"], width3: ["1/3", "1/3"], width2: ["1/2", "1/2"], width23: ["2/3", "2/3"], width1: ["整行", "Full"],
    options: ["选项（每行一个）", "Options (one per line)"], fieldsHint: ["拖动排序；宽度按表单的 12 列计算", "Drag to reorder; widths are out of the form's 12 columns"],
    editHint1: ["Enter 确认 · Esc 取消", "Enter to confirm · Esc to cancel"], editHint2: ["Ctrl+Enter 确认 · Esc 取消 · Enter 换行", "Ctrl+Enter to confirm · Esc to cancel · Enter for a new line"],
    stepCount: ["{n} 步", "{n} steps"], fatal: ["无法打开搭建器：{e}", "The builder could not start: {e}"],
    // editor appearance (D-100) and site themes (08.2b)
    uiTheme: ["界面外观", "Editor appearance"], uiLight: ["浅色", "Light"], uiDark: ["深色", "Dark"], uiSystem: ["跟随电脑设置", "Match this computer"],
    uiThemeTip: ["编辑器的浅色 / 深色外观（不改变所搭建系统的风格）", "Light or dark editor (the style of the system you build is not changed)"],
    designStyle: ["设计风格", "Design style"], themeTitle: ["选择设计风格", "Choose a design style"],
    themeHint: ["每张缩略图都是你当前页面换上这种风格的样子。风格只改变外观（字体、配色、导航、组件、密度、背景、图表），不会改动内容和摆放，可以撤销。", "Each preview is your current page in that style. A style changes appearance only (type, colour, navigation, components, density, background, charts) — never content or arrangement — and can be undone."],
    applySite: ["整个系统使用", "Use for the whole system"], applyPage: ["仅当前页面", "This page only"], siteStyleNow: ["整个系统在用", "System style"],
    pageStyleNow: ["本页在用", "This page"], followSite: ["跟随整个系统", "Same as the system"], noStyle: ["未选风格（设计系统默认）", "No style (design system default)"], noStyleShort: ["未选风格", "no style"],
    siteTheme: ["系统风格", "System style"], pageTheme: ["本页风格", "Page style"], themeApplied: ["已换成“{n}”风格", "Style changed to “{n}”"],
    themeAppliedPage: ["本页换成“{n}”风格（其他页面不变）", "This page now uses “{n}” (other pages unchanged)"],
    themeClearedPages: ["，并取消了 {k} 个页面的单独风格", "; {k} page-only styles were removed"], dark: ["深色", "dark"],
    previewOf: ["“{n}”风格预览", "Preview of “{n}”"], styleDims: ["8 个维度", "8 dimensions"], moreAbout: ["这种风格的特点", "What this style is like"],
    pageOwnStyle: ["本页使用单独的风格“{n}”", "This page has its own style “{n}”"],
    dimNav: ["导航", "Navigation"], dimType: ["字体", "Type"], dimColor: ["配色", "Colour"], dimSurface: ["表面", "Surfaces"], dimDensity: ["密度", "Density"],
    dimComponents: ["组件", "Components"], dimComposition: ["构图", "Composition"], dimGraphics: ["图表与装饰", "Charts and decoration"],
    // AI assistant (D-105)
    ai: ["AI 助手", "AI assistant"], aiTip: ["和 AI 对话，让它直接修改系统", "Chat with AI and let it change the system"],
    aiIntroTitle: ["连接 AI", "Connect an AI"],
    aiIntro1: ["使用这台电脑上已安装的 Claude Code（{v}）和你自己的 Claude 登录，消耗你的订阅额度。不使用 API key：如果发现会按 API 单独计费，会在发出请求前停止。", "Uses Claude Code installed on this computer ({v}) with your own Claude sign-in and your subscription usage. No API key: if a run would be billed through an API key, it stops before any request."],
    aiIntro2: ["本机 Claude Code 会将指令和设计上下文发送到 Anthropic。", "Local Claude Code sends instructions and design context to Anthropic."],
    aiIntro3: ["AI 只能修改草稿：不能运行命令、读取文件或上网。每次修改都可以一步撤销；正式版本仍需要你本人批准。", "The AI can only change the draft: it cannot run commands, read files or browse. Every change can be undone in one step; versions still need your own approval."],
    aiEnable: ["启用 AI 助手", "Turn on the AI assistant"], aiDisable: ["关闭 AI 助手", "Turn off the AI assistant"],
    aiNoCli: ["没有找到 Claude Code（claude 命令）。安装并登录 Claude Code 后，重新打开本窗口即可使用 AI 助手。", "Claude Code (the claude command) was not found. Install Claude Code and sign in, then reopen this window to use the assistant."],
    aiModel: ["模型", "Model"], aiModel_sonnet: ["Sonnet（推荐，速度与质量均衡）", "Sonnet (recommended, balanced)"], aiModel_opus: ["Opus（最强，较慢、耗额度多）", "Opus (strongest, slower, uses more)"],
    aiModel_haiku: ["Haiku（最快，适合小改动）", "Haiku (fastest, small edits)"], aiClear: ["清空对话", "Clear chat"],
    aiPlaceholder: ["告诉 AI 你想怎么改，例如：加一个“仪器申请”页面，包含仪器、日期、时段和用途", "Tell the AI what to change, e.g. add an “Instrument request” page with instrument, date, time and purpose"],
    aiSend: ["发送", "Send"], aiSendTip: ["Enter 发送 · Shift+Enter 换行", "Enter to send · Shift+Enter for a new line"], aiStop: ["停止", "Stop"],
    aiWorking: ["AI 正在修改… {s} 秒", "The AI is working… {s} s"], aiRepair: ["AI 正在修正自己的回答… {s} 秒", "The AI is correcting its answer… {s} s"],
    aiContext: ["当前页：{p}", "Page: {p}"], aiContextSel: ["当前页：{p} · 已选 {n} 个元素", "Page: {p} · {n} selected"],
    aiYou: ["你", "You"], aiName: ["AI", "AI"], aiChanged: ["已修改草稿：", "Changed the draft:"], aiNoChange: ["没有修改内容。", "Nothing was changed."],
    aiUndo: ["撤销这次修改", "Undo this change"], aiUndone: ["已撤销", "Undone"], aiUndoLater: ["之后又有新的修改，请用顶栏的“撤销”逐步撤回", "Later edits exist: use Undo in the top bar step by step"],
    aiFull: ["整页查看", "Full-page view"], aiFullExit: ["退出整页查看", "Exit full-page view"], aiApplied: ["AI 已修改 {n} 处 · 可撤销", "AI made {n} changes · undoable"],
    aiOverwritten: ["你在 AI 工作时也改了：{p}。AI 的版本已替换它们，可撤销。", "You also edited {p} while the AI worked; the AI's version replaced it (undoable)."],
    aiSkipped: ["有 {n} 处修改因草稿已变化而跳过。", "{n} changes were skipped because the draft had changed."],
    aiCancelled: ["已停止。", "Stopped."], aiErr: ["出错了：{e}", "Something went wrong: {e}"],
    aiErr_login: ["Claude Code 还没有登录。在终端运行 claude，输入 /login 登录后再试。", "Claude Code is not signed in. Run claude in a terminal, sign in with /login, then try again."],
    aiErr_limit: ["Claude 用量已达上限，请稍后再试（可以换用 Haiku 模型节省额度）。", "Claude usage limit reached. Try again later (Haiku uses less)."],
    aiErr_busy: ["Claude 服务繁忙，请稍后再试。", "Claude is busy. Try again in a moment."],
    aiErr_apikey: ["已停止：这次运行会使用 API key（另行计费）。请在 Claude Code 中改用你的订阅账号登录。", "Stopped: this run would use an API key (billed separately). Sign in to Claude Code with your subscription instead."],
    aiErr_timeout: ["AI 太久没有回应，已停止。可以把需求拆小一点再试。", "The AI took too long and was stopped. Try a smaller request."],
    aiErr_invalid: ["AI 两次给出的修改都不符合系统格式，没有应用。可以换个说法再试。", "The AI's change did not fit the system format twice and was not applied. Try rephrasing."],
    aiHello: ["你好！告诉我你想要的系统，我会直接改草稿，你可以随时撤销。", "Hi! Tell me what your system needs; I change the draft directly and you can always undo."],
    aiTry1: ["生成一个完整的实验室管理系统：人员、仪器预约（需审批）、采购申请和库存，管理员与研究员两种账号", "Build a complete lab management system: people, instrument bookings (with approval), purchase requests and inventory, with administrator and researcher accounts"],
    aiTry2: ["把总览的关键指标改成：待审批、本周预约、设备故障、库存预警", "Make the overview key figures: pending approvals, bookings this week, faults, low stock"],
    aiTry3: ["给当前页面加一个“最新公告”板块，放在最上面", "Add a “Latest notices” section at the top of this page"],
    aiSum_added: ["新增元素", "elements added"], aiSum_removed: ["删除元素", "elements removed"], aiSum_text: ["改了文字", "text edited"],
    aiSum_moved: ["移动或调整大小", "moved or resized"], aiSum_other: ["其他设置", "other settings"], aiSum_pageAdded: ["新增页面", "page added"],
    aiSum_pageRemoved: ["删除页面", "page removed"], aiSum_order: ["页面顺序", "page order"], aiSum_data: ["样本数据", "sample data"],
    aiSum_secAdded: ["新增板块", "sections added"], aiSum_secRemoved: ["删除板块", "sections removed"], aiSum_secOrder: ["板块顺序", "section order"],
    // roles (D-111)
    roleView: ["查看身份", "View as"], roleAllShort: ["所有人", "Everyone"],
    roleViewTip: ["查看身份：以某个角色的身份预览系统（设计时看不到的部分会淡化，试用时完全按该身份显示）", "View as: preview the system as one role (faded while designing, exact in try mode)"],
    langItem: ["界面语言：English", "Interface language: 中文"], aiBusyTip: ["AI 正在工作…", "The AI is working…"], zoomTip: ["画布缩放", "Canvas zoom"], roleAll: ["所有人（设计视图）", "Everyone (design view)"], roleAs: ["以“{r}”身份查看", "As “{r}”"],
    roleManage: ["管理角色…", "Manage roles…"], roleSetup: ["设置角色…", "Set up roles…"],
    rolesTitle: ["角色与权限", "Roles and permissions"],
    rolesHint: ["角色就是账户类型，例如管理员、员工。给页面、板块、元素、表格列、表单字段或按钮选择“谁能看到”，就能为不同账户分别设计系统。顶栏“查看身份”可以切换预览：设计时，看不到的内容会淡化并标出；试用时会完全按这个身份显示。", "A role is an account type such as administrator or employee. Choose “who can see” for pages, sections, elements, table columns, form fields or buttons to design the system per account. Use “View as” in the top bar: while designing, what a role cannot see is faded and labelled; in try mode the system appears exactly as that role sees it."],
    rolesSecurity: ["注意：这里决定的是界面上显示什么。真正的权限还必须由系统后台检查（例如员工不能通过接口读到别人的记录）；导出实现说明时会把这些规则列成后台要求。", "Note: this decides what the interface shows. Real permissions must also be enforced by the system's server (an employee must not read others' records through the API); the implementation notes list these rules as server requirements."],
    roleName: ["角色名称", "Role name"], roleUser: ["示例账户（用于预览）", "Sample person (for previews)"], roleHome: ["登录后首页", "Home page"],
    roleHomeDefault: ["跟随系统首页", "Same as the system"], roleAdd: ["添加角色", "Add role"], roleCommon: ["添加常用角色：管理员 + 员工", "Add the usual roles: administrator + employee"],
    roleDel: ["删除角色", "Delete role"], roleNew: ["新角色", "New role"], rolesNone: ["还没有角色：现在所有内容对所有人可见。", "No roles yet: everything is visible to everyone."],
    whoSees: ["谁能看到", "Who can see this"], whoSeesHint: ["都不勾选 = 所有人都能看到", "None ticked = everyone"], whoSeesSetup: ["先设置角色", "Set up roles first"],
    pageHiddenForRole: ["“{r}”看不到这个页面：设计时仍然显示，试用时不会出现在导航里。", "“{r}” cannot see this page: it stays visible while designing but is left out in try mode."],
    roleChanged: ["角色已更新", "Roles updated"], ownRowsNote: ["配合角色使用：每个账户只看到这一列等于自己姓名的记录（试用时按示例账户显示）。", "With roles: each account sees only the rows whose value in this column is their name (try mode uses the sample person)."],
    // any model (D-107)
    aiConn: ["AI 连接", "AI connection"], aiManage: ["管理 AI 连接…", "Manage AI connections…"], aiConnTitle: ["AI 连接", "AI connections"],
    aiConnHint: ["可以连接本机的 Claude Code / Codex（用你的订阅登录），任何兼容 OpenAI 或 Anthropic 接口的模型服务（用你的 API key），或本机运行的模型（Ollama、LM Studio）。密钥加密保存在这台电脑上，不会显示在页面里。", "Connect Claude Code / Codex on this computer (your subscription sign-in), any model service with an OpenAI- or Anthropic-compatible API (your API key), or a local model (Ollama, LM Studio). Keys are stored encrypted on this computer and never shown in the page."],
    aiAdd: ["添加连接", "Add connection"], aiEdit: ["编辑", "Edit"], aiDelete: ["删除连接", "Delete connection"], aiService: ["服务", "Service"],
    aiName2: ["名称", "Name"], aiAddress: ["接口地址", "API address"], aiKey: ["API key", "API key"], aiKeyStored: ["已保存（{h}），留空则不变", "Saved ({h}); leave empty to keep it"],
    aiKeyNone: ["本机模型一般不需要 key", "Local models usually need no key"], aiKeySource: ["密钥来源", "Key from"], aiKeyTyped: ["直接填写（加密保存在本机）", "Typed here (stored encrypted)"],
    aiKeyEnv: ["环境变量", "Environment variable"], aiKeyEnvName: ["环境变量名称", "Variable name"], aiModelName: ["模型名称", "Model"],
    aiFetchModels: ["保存并获取模型列表", "Save and list models"], aiModelsFound: ["找到 {n} 个模型", "{n} models found"], aiMaxTokens: ["最长回答（tokens，可留空）", "Longest answer (tokens, optional)"],
    aiJsonMode: ["要求只返回 JSON（大多数服务支持；不支持时自动改用普通模式）", "Ask for JSON only (most services support it; falls back automatically)"],
    aiAdvanced: ["高级设置", "Advanced"], aiSaveConn: ["保存", "Save"], aiSaved: ["已保存连接", "Connection saved"], aiDeleted: ["已删除连接", "Connection deleted"],
    aiDelConfirm: ["删除连接“{n}”？保存的密钥也会删除。", "Delete “{n}”? Its saved key is deleted too."], aiBuiltin: ["本机程序", "On this computer"], aiYours: ["你添加的连接", "Your connections"],
    aiStatusReady: ["可用", "ready"], aiStatusMissing: ["未安装", "not installed"], aiStatusNoKey: ["缺少 API key", "no API key"], aiStatusNoModel: ["未选模型", "no model"],
    aiStatusLogin: ["未登录", "not signed in"], aiStatusApiKey: ["用的是 API key（会单独计费，已禁止）", "uses an API key (billed separately; refused)"],
    aiCostSub: ["订阅额度", "subscription"], aiCostApi: ["按用量计费", "pay per use"], aiCostFree: ["自托管", "self-hosted"],
    aiIntroCodex: ["使用这台电脑上的 Codex（{v}）和你的 ChatGPT 登录，消耗你的订阅额度。如果 Codex 用的是 API key（另行计费），会拒绝运行。Codex 的命令、文件、浏览器、联网等工具全部关闭。", "Uses Codex on this computer ({v}) with your ChatGPT sign-in and subscription usage. If Codex is signed in with an API key (billed separately), it refuses to run. All of Codex's tools (commands, files, browser, web) are turned off."],
    aiIntroApi: ["使用你在“{n}”的 API key，按用量由服务商收费（每条消息会发送整份草稿，通常是几千到几万 tokens）。", "Uses your API key for “{n}”; the service bills per use (each message sends the whole draft, usually thousands to tens of thousands of tokens)."],
    aiIntroLocal: ["构建器只向你指定的本机端点 {h} 发送请求。模型服务的上游与计费由其配置决定。", "Requests go to the configured loopback endpoint {h}. Its upstream and billing depend on its configuration."],
    aiIntroSend: ["发送目标为 {h}。选中元素时提供选区上下文，整页任务可能发送草稿和记录。", "Destination: {h}. Selection edits use selected objects. Page tasks may include the draft and its records."],
    aiNotReady: ["这个连接还不能用：{p}", "This connection is not ready: {p}"], aiPickConn: ["选择要使用的 AI", "Choose the AI to use"],
    aiErr_offline: ["连不上这个服务：如果是本机模型，请先启动 Ollama / LM Studio。", "Cannot reach the service: if it is a local model, start Ollama / LM Studio first."],
    aiErr_model: ["服务找不到这个模型：在“管理 AI 连接”里获取模型列表后重新选择。", "The service does not know this model: list the models in “Manage AI connections” and choose again."],
    aiErr_truncated: ["回答太长被截断了：把需求拆小一点，或在连接设置里调大“最长回答”。", "The answer was cut off: ask for less at once, or raise “Longest answer” in the connection settings."],
    aiErr_network: ["网络出错：{e}", "Network problem: {e}"], aiErr_loginApi: ["API key 无效或没有保存：在“管理 AI 连接”里重新填写。", "The API key is missing or invalid: enter it again in “Manage AI connections”."],
    aiErr_loginCodex: ["Codex 还没有登录：在终端运行 codex login，用 ChatGPT 账号登录后再试。", "Codex is not signed in: run codex login in a terminal and sign in with ChatGPT."],
    aiErr_apikeyCodex: ["已停止：Codex 现在用的是 API key（另行计费）。请用 codex login 改为 ChatGPT 账号登录。", "Stopped: Codex is signed in with an API key (billed separately). Run codex login and sign in with ChatGPT."],
    aiErr_tools: ["已停止：AI 试图使用工具（运行命令、读文件等），这是不允许的。", "Stopped: the AI tried to use a tool (commands, files…), which is not allowed."],
    aiErr_region: ["服务商拒绝了这个网络（所在地区或代理不被支持）。平台会自动使用电脑的系统代理；如果你的代理工具没有设为系统代理，请打开它的“系统代理”，然后重新打开本平台再试。", "The service refused this network (region or proxy not supported). The platform uses this computer's system proxy; if your proxy tool is not set as the system proxy, turn that on, reopen the platform and try again."]
  };
  B.lang = (function () { try { return localStorage.getItem("ade.builder.lang") === "en" ? "en" : "zh"; } catch (e) { return "zh"; } })();
  B.setLang = function (l) { B.lang = l === "en" ? "en" : "zh"; try { localStorage.setItem("ade.builder.lang", B.lang); } catch (e) { /* private mode */ } document.documentElement.lang = B.lang === "en" ? "en" : "zh-CN"; };
  // Editor appearance: light / dark / follow the system. Only the editor chrome; the canvas shows the site's own theme.
  var MQ = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  B.uiTheme = (function () { try { var v = localStorage.getItem("ade.builder.ui-theme"); return v === "light" || v === "dark" ? v : "system"; } catch (e) { return "system"; } })();
  B.applyUiTheme = function () {
    var dark = B.uiTheme === "dark" || (B.uiTheme === "system" && !!(MQ && MQ.matches));
    document.documentElement.setAttribute("data-ui-theme", dark ? "dark" : "light");
    return dark;
  };
  B.setUiTheme = function (v) {
    B.uiTheme = v === "light" || v === "dark" ? v : "system";
    try { localStorage.setItem("ade.builder.ui-theme", B.uiTheme); } catch (e) { /* private mode */ }
    return B.applyUiTheme();
  };
  if (MQ) { var onMq = function () { if (B.uiTheme === "system") B.applyUiTheme(); }; if (MQ.addEventListener) MQ.addEventListener("change", onMq); else if (MQ.addListener) MQ.addListener(onMq); }
  B.applyUiTheme();
  var t = B.t = function (k, v) {
    var s = TXT[k] ? TXT[k][B.lang === "en" ? 1 : 0] : k;
    return v ? String(s).replace(/\{(\w+)\}/g, function (m, x) { return x in v ? v[x] : m; }) : s;
  };
  B.L = function (pair) { return pair && typeof pair === "object" ? pair[B.lang === "en" ? "en" : "zh"] || pair.zh || "" : pair || ""; };
  B.devName = function (d) { return t(d); };
  // site themes (08.2b): the local library the server sends with the state
  B.themes = function () { return ((B.state || {}).site || {}).themes || []; };
  B.themeMap = function () { var m = {}; B.themes().forEach(function (x) { m[x.id] = x.css; }); return m; };
  B.themeById = function (id) { return B.themes().filter(function (x) { return x.id === id; })[0] || null; };
  B.themeName = function (id) { var x = B.themeById(id); return x ? B.L(x.name) : t("noStyle"); };

  // ---------------------------------------------------------------- icons (builder chrome)
  var ICONS = {
    undo: "M9 14L4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3", redo: "M15 14l5-5-5-5M20 9H9a5 5 0 0 0 0 10h3",
    desktop: "M3 5h18v11H3zM8 20h8M12 16v4", tablet: "M6 3h12v18H6zM11 18h2", mobile: "M8 3h8v18H8zM11 18h2",
    eye: "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    eyeOff: "M3 3l18 18M10.6 6.1A10 10 0 0 1 12 6c6.5 0 10 6 10 6a16 16 0 0 1-3.3 3.9M6.6 6.6C3.7 8.4 2 12 2 12s3.5 6 10 6a9.6 9.6 0 0 0 4.1-.9M9.9 9.9a3 3 0 0 0 4.2 4.2",
    lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3", unlock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 6.7-1.4", check: "M5 12.5l4.5 4.5L19 7.5",
    play: "M7 5l12 7-12 7z", stop: "M6 6h12v12H6z", external: "M14 4h6v6M20 4l-9 9M18 14v6H4V6h6", layers: "M12 4l9 5-9 5-9-5zM3 14l9 5 9-5",
    pages: "M7 3h7l5 5v13H7zM14 3v5h5", plus: "M12 6v12M6 12h12", trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13", copy: "M8 8h12v12H8zM16 8V4H4v12h4",
    more: "M5 12h.01M12 12h.01M19 12h.01", x: "M6 6l12 12M18 6L6 18", chevDown: "M6 9l6 6 6-6", chevRight: "M9 6l6 6-6 6", up: "M12 19V5M6 11l6-6 6 6",
    down: "M12 5v14M6 13l6 6 6-6", home: "M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-6h4v6", folder: "M3 6h7l2 2h9v11H3z",
    alignLeft: "M4 3v18M8 7h12v4H8zM8 14h7v4H8z", alignCenter: "M12 3v18M6 7h12v4H6zM8.5 14h7v4h-7z", alignRight: "M20 3v18M4 7h12v4H4zM9 14h7v4H9z",
    alignTop: "M3 4h18M7 8h4v12H7zM14 8h4v7h-4z", alignMiddle: "M3 12h18M7 6h4v12H7zM14 8.5h4v7h-4z", alignBottom: "M3 20h18M7 4h4v12H7zM14 9h4v7h-4z",
    distH: "M4 4v16M20 4v16M10 8h4v8h-4z", distV: "M4 4h16M4 20h16M8 10h8v4H8z", group: "M3 3h4M17 3h4v4M21 17v4h-4M7 21H3v-4M3 7v0M7 7h10v10H7z",
    grip: "M9 6h.01M15 6h.01M9 12h.01M15 12h.01M9 18h.01M15 18h.01", info: "M12 8h.01M11 12h1v5h1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z",
    warn: "M12 4l9 16H3zM12 10v4M12 17h.01", save: "M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6", image: "M4 5h16v14H4zM4 15l5-5 4 4 3-3 4 4M15 9h.01",
    globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9S9.5 5.5 12 3z",
    keyboard: "M3 7h18v10H3zM7 11h.01M11 11h.01M15 11h.01M7 14h10", section: "M3 5h18v6H3zM3 14h18v5H3z",
    sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
    spark: "M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8zM18.5 14.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z",
    send: "M4 12L20 4l-6 16-2.5-6.5zM11.5 13.5L20 4",
    user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 20c.8-3.4 3.9-5.5 7.5-5.5s6.7 2.1 7.5 5.5",
    zoom: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4M8 11h6M11 8v6",
    moon: "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z", monitor: "M3 5h18v11H3zM8 20h8M12 16v4M8 10.5l2.5 2.5L16 8",
    palette: "M12 3a9 9 0 0 0 0 18c1.1 0 1.6-.8 1.6-1.6 0-1.3-1.1-1.6-1.1-2.7 0-.9.7-1.5 1.6-1.5H16a5 5 0 0 0 5-5c0-4-4-7.2-9-7.2zM7.5 12h.01M9 8h.01M13 6.5h.01M17 9h.01",
    // element types
    "t-header": "M4 6h16M4 10h10M4 15h16v4H4z", "t-heading": "M6 4v16M18 4v16M6 12h12", "t-text": "M5 7V5h14v2M12 5v14M9 19h6",
    "t-kpi": "M4 18h4v-8H4zM10 18h4V6h-4zM16 18h4v-5h-4z", "t-summary": "M4 6h16M4 12h16M4 18h10", "t-list": "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
    "t-table": "M3 5h18v14H3zM3 10h18M3 15h18M9 5v14", "t-chart": "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3", "t-form": "M5 4h14v16H5zM8 8h8M8 12h8M8 16h4",
    "t-button": "M3 8h18v8H3zM8 12h8", "t-calendar": "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", "t-tasks": "M4 6l2 2 3-3M11 7h9M4 13l2 2 3-3M11 14h9M11 20h9",
    "t-image": "M4 5h16v14H4zM4 15l5-5 4 4 3-3 4 4M15 9h.01", "t-icon": "M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8L3.5 9.7l5.9-.8z",
    "t-card": "M4 5h16v14H4zM4 10h16", "t-tabs": "M3 8h6V5h6v3h6v11H3z", "t-notice": "M4 10v4h3l8 4V6L7 10zM18 9a4 4 0 0 1 0 6",
    "t-divider": "M4 12h16", "d-rect": "M4 6h16v12H4z", "d-ellipse": "M12 5c4.4 0 8 3.1 8 7s-3.6 7-8 7-8-3.1-8-7 3.6-7 8-7z", "d-line": "M5 19L19 5",
    "d-arrow": "M5 19L19 5M10 5h9v9", "d-path": "M3 17c3-6 6 2 9-4s6 2 9-4"
  };
  var icon = B.icon = function (name, cls) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("class", "i" + (cls ? " " + cls : "")); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true"); s.setAttribute("focusable", "false");
    var p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", ICONS[name] || ICONS.info); s.appendChild(p);
    return s;
  };
  // the site's own icon set (for the icon picker): drawn from the renderer's list
  B.siteIcon = function (name) {
    var s = icon("info"), d = SR.iconPath(name);
    if (d) s.firstChild.setAttribute("d", d);
    return s;
  };

  // ---------------------------------------------------------------- DOM helpers
  var el = B.el = function (tag, a) {
    var e = document.createElement(tag);
    if (a) Object.keys(a).forEach(function (k) {
      var v = a[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "text") e.textContent = v;
      else if (k === "class") e.className = v;
      else if (k === "style") e.style.cssText = v;
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    });
    for (var i = 2; i < arguments.length; i++) add(e, arguments[i]);
    return e;
  };
  var add = B.add = function (e, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) c.forEach(function (x) { add(e, x); });
    else e.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
  };
  B.clear = function (e) { while (e.firstChild) e.removeChild(e.firstChild); return e; };
  // a button; label is the accessible name, text (optional) is shown next to the icon
  B.btn = function (label, o) {
    o = o || {};
    return el("button", {"class": "btn" + (o.cls ? " " + o.cls : "") + (o.icon && !o.text ? " icon" : ""), type: "button", "aria-label": o.text ? null : label,
                         title: o.tip === false ? null : (o.tip || label) + (o.kbd ? " (" + o.kbd + ")" : ""), onclick: o.on, id: o.id || null,
                         "aria-pressed": o.pressed === undefined ? null : String(!!o.pressed), disabled: o.disabled, "data-act": o.act || null},
              o.icon ? icon(o.icon) : null, o.text ? el("span", {text: o.text}) : null);
  };

  // ---------------------------------------------------------------- toast, dialog, menu
  B.toast = function (msg, bad) {
    var box = $("#toasts");
    if (!box) return;
    var n = el("div", {"class": "toast" + (bad ? " bad" : ""), role: bad ? "alert" : "status"}, icon(bad ? "warn" : "check"), el("span", {text: msg}));
    box.appendChild(n);
    setTimeout(function () { n.remove(); }, bad ? 7000 : 3000);
  };
  B.dialog = function (title, body, actions, o) {
    o = o || {};
    var prev = document.activeElement;
    var scrim = el("div", {"class": "scrim"});
    var dlg = el("div", {"class": "dialog" + (o.wide ? " wide" : "") + (o.xl ? " xl" : ""), role: "dialog", "aria-modal": "true", "aria-labelledby": "dlg-title"},
      el("header", null, el("h2", {id: "dlg-title", text: title}), B.btn(t("close"), {icon: "x", on: close, cls: "ghost"})),
      el("div", {"class": "db"}, body),
      el("footer", null, (actions || []).map(function (a) {
        return el("button", {"class": "btn " + (a.cls || ""), type: "button", "data-act": a.act || null, disabled: a.disabled,
                             onclick: function () { var r = a.on && a.on(); if (r !== false) close(); }}, a.label);
      })));
    function close() {
      scrim.remove(); document.removeEventListener("keydown", keys, true);
      if (o.onclose) o.onclose();
      if (prev && prev.focus && document.contains(prev)) prev.focus();
    }
    function keys(e) {
      if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); return; }
      if (e.key === "Enter" && o.enter && e.target.tagName !== "TEXTAREA" && e.target.tagName !== "BUTTON") { e.preventDefault(); var r = o.enter(); if (r !== false) close(); return; }
      if (e.key === "Tab") {
        var f = B.$$("button:not([disabled]), input:not([disabled]), select, textarea, [tabindex='0']", dlg);
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
    }
    scrim.addEventListener("pointerdown", function (e) { if (e.target === scrim) close(); });
    document.addEventListener("keydown", keys, true);
    scrim.appendChild(dlg); document.body.appendChild(scrim);
    var first = $(".db input, .db textarea, .db select", dlg) || $("footer .btn:last-child", dlg);
    if (first) { first.focus(); if (first.select && first.type === "text") first.select(); }
    return {close: close, el: dlg};
  };
  B.confirm = function (title, body, label, fn, danger) {
    return B.dialog(title, el("p", {text: body}), [{label: t("cancel")}, {label: label, cls: danger ? "danger" : "primary", act: "confirm", on: fn}]);
  };
  B.prompt = function (title, label, value, fn) {
    var inp = el("input", {"class": "input", type: "text", value: value || "", maxlength: "60", "aria-label": label});
    function go() { var v = inp.value.trim(); if (!v) { inp.focus(); return false; } fn(v); return true; }
    return B.dialog(title, el("label", {"class": "field"}, el("span", {text: label}), inp), [{label: t("cancel")}, {label: t("ok"), cls: "primary", act: "confirm", on: go}], {enter: go});
  };
  B.closeMenus = function () { B.$$(".menu").forEach(function (m) { m.remove(); }); };
  // items: {label, on, icon, kbd, disabled, checked} | "-" | {head: "label"}
  B.menuAt = function (x, y, items, anchor) {
    B.closeMenus();
    var m = el("div", {"class": "menu", role: "menu"}, items.filter(Boolean).map(function (it) {
      if (it === "-") return el("div", {"class": "sep", role: "separator"});
      if (it.head) return el("div", {"class": "mhead", text: it.head});
      return el("button", {"class": "item", role: it.checked === undefined ? "menuitem" : "menuitemradio", "aria-checked": it.checked === undefined ? null : String(!!it.checked),
                           type: "button", disabled: it.disabled, "data-act": it.act || null,
                           onclick: function () { m.remove(); it.on(); }},
        it.icon ? icon(it.icon) : el("span", {"class": "i"}), el("span", {"class": "name", text: it.label}), it.kbd ? el("span", {"class": "kbd", text: it.kbd}) : null);
    }));
    document.body.appendChild(m);
    m.style.left = clamp(x, 6, innerWidth - m.offsetWidth - 6) + "px";
    m.style.top = (y + m.offsetHeight < innerHeight - 6 ? y : Math.max(6, y - m.offsetHeight)) + "px";
    var first = $('.item[aria-checked="true"]', m) || $(".item:not([disabled])", m); if (first) first.focus();
    function off(e) { if (!m.contains(e.target)) { m.remove(); document.removeEventListener("pointerdown", off, true); } }
    setTimeout(function () { document.addEventListener("pointerdown", off, true); });
    m.addEventListener("keydown", function (e) {
      var its = B.$$(".item:not([disabled])", m), i = its.indexOf(document.activeElement);
      if (e.key === "ArrowDown") { e.preventDefault(); its[(i + 1) % its.length].focus(); }
      if (e.key === "ArrowUp") { e.preventDefault(); its[(i - 1 + its.length) % its.length].focus(); }
      if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); m.remove(); if (anchor && anchor.focus) anchor.focus(); }
    });
    return m;
  };
  B.menu = function (anchor, items) { var r = anchor.getBoundingClientRect(); return B.menuAt(r.left, r.bottom + 4, items, anchor); };

  // ---------------------------------------------------------------- server API
  B.etag = null; B.csrf = null; B.online = true;
  B.api = function (method, path, body, keepalive) {
    return fetch(path, {method: method, credentials: "same-origin", keepalive: !!keepalive,
                        headers: method === "POST" ? {"Content-Type": "application/json", "X-ADE-CSRF": B.csrf} : {},
                        body: body ? JSON.stringify(body) : undefined}).then(function (r) {
      return r.json().catch(function () { return {error: "HTTP " + r.status}; }).then(function (j) {
        B.online = true;
        if (!r.ok) { var e = new Error(j.error || ("HTTP " + r.status)); e.status = r.status; e.body = j; throw e; }
        return j;
      });
    }, function (e) { B.online = false; e.offline = true; throw e; });
  };
  B.act = function (name, body, keepalive) {
    body = body || {};
    if (body.etag === undefined) body.etag = B.etag;
    return B.api("POST", "/api/" + name, body, keepalive).then(function (r) { if (r && r.etag) B.etag = r.etag; return r; });
  };
  B.loadState = function () {
    return B.api("GET", "/api/state").then(function (st) { B.state = st; B.etag = st.etag; B.csrf = st.csrf; return st; });
  };

  // ---------------------------------------------------------------- document operations (pure: they change the doc given)
  var Ops = B.Ops = {};
  Ops.loc = function (v, doc) { return RD.localise(v, doc.lang); };
  Ops.page = function (doc, id) { return (doc.pages || []).filter(function (p) { return p.id === id; })[0] || null; };
  Ops.sec = function (doc, sid) {
    for (var i = 0; i < doc.pages.length; i++) {
      var ss = doc.pages[i].sections || [];
      for (var j = 0; j < ss.length; j++) if (ss[j].id === sid) return {page: doc.pages[i], sec: ss[j], index: j};
    }
    return null;
  };
  // where an element (block or decoration) lives
  Ops.find = function (doc, id) {
    for (var i = 0; i < doc.pages.length; i++) {
      var ss = doc.pages[i].sections || [];
      for (var j = 0; j < ss.length; j++) {
        var s = ss[j], k;
        for (k = 0; k < (s.blocks || []).length; k++) if (s.blocks[k].id === id) return {page: doc.pages[i], sec: s, item: s.blocks[k], kind: "block", list: s.blocks, index: k};
        for (k = 0; k < (s.decos || []).length; k++) if (s.decos[k].id === id) return {page: doc.pages[i], sec: s, item: s.decos[k], kind: "deco", list: s.decos, index: k};
      }
    }
    return null;
  };
  Ops.taken = function (doc) { return RD.idsOf(doc); };
  Ops.ensureTable = function (doc, reg, tid) {
    doc.data = doc.data || {tables: {}};
    doc.data.tables = doc.data.tables || {};
    if (tid && !doc.data.tables[tid] && reg.sampleTables[tid]) doc.data.tables[tid] = Ops.loc(clone(reg.sampleTables[tid]), doc);
  };
  Ops.newBlock = function (doc, reg, type, taken) {
    var spec = reg.blocks[type];
    var props = Ops.loc(clone(spec.defaults || {}), doc);
    if (props.source) Ops.ensureTable(doc, reg, props.source);
    if (props.target) Ops.ensureTable(doc, reg, props.target);
    return {id: RD.uid("b", taken), name: Ops.loc(spec.label, doc), type: type, props: props, place: {desktop: {x: 0, y: 0, w: spec.size[0], h: spec.size[1]}}};
  };
  Ops.newDeco = function (kind, taken) {
    var st = {rect: {fill: "accent", opacity: 0.12, radius: 12}, ellipse: {fill: "accent", opacity: 0.14}, line: {stroke: "muted", strokeWidth: 2},
              arrow: {stroke: "accent", strokeWidth: 3}}[kind] || {};
    var flat = kind === "line" || kind === "arrow";
    return {id: RD.uid("d", taken), name: t(kind), kind: kind, style: st, layer: flat ? "front" : "back",
            place: {desktop: {x: 30, y: 16, w: flat ? 24 : 30, h: flat ? 24 : 120}}};
  };
  // Suggested roles of a template (who may change data, who acts on a workflow step) are kept only when the system has
  // those account types; none left means no restriction (site.py fit_roles does the same).
  Ops.fitRoles = function (props, doc) {
    var have = (doc.roles || []).map(function (r) { return r.id; });
    function keep(o, k) {
      if (!o[k]) return;
      var left = o[k].filter(function (x) { return have.indexOf(x) >= 0; });
      if (left.length) o[k] = left; else delete o[k];
    }
    keep(props, "editRoles");
    (props.nodes || []).forEach(function (n) { keep(n, "roles"); });
    return props;
  };
  Ops.newSection = function (doc, reg, tplId, taken) {
    var tpl = reg.sections[tplId];
    var sec = {id: RD.uid("s", taken), name: Ops.loc(tpl.name, doc), blocks: [], decos: []};
    ["bg", "pad", "minH"].forEach(function (k) { if (k in tpl) sec[k] = tpl[k]; });
    (tpl.blocks || []).forEach(function (b) {
      var spec = reg.blocks[b.type];
      var props = Ops.loc(clone(spec.defaults || {}), doc), extra = Ops.loc(clone(b.props || {}), doc);
      Object.keys(extra).forEach(function (k) { props[k] = extra[k]; });
      Ops.fitRoles(props, doc);
      sec.blocks.push({id: RD.uid("b", taken), name: Ops.loc(b.name || spec.label, doc), type: b.type, props: props,
                       place: {desktop: {x: b.at[0], y: b.at[1], w: b.at[2], h: b.at[3]}}});
    });
    (tpl.tables || []).forEach(function (tid) { Ops.ensureTable(doc, reg, tid); });
    sec.blocks.forEach(function (b) { if (b.props.source) Ops.ensureTable(doc, reg, b.props.source); });
    return sec;
  };
  Ops.newPage = function (doc, reg, tplId, name, at) {
    var tpl = reg.pages[tplId], taken = Ops.taken(doc);
    var title = name || Ops.loc(tpl.name, doc);
    var p = {id: RD.uid("p", taken), title: title, nav: title, icon: tpl.icon || "page", width: tpl.width || "standard", sections: []};
    tpl.sections.forEach(function (sid) {
      var sec = Ops.newSection(doc, reg, sid, taken);
      if (sec.blocks[0] && sec.blocks[0].type === "header") {
        if (name) sec.blocks[0].props.title = name;
        if (tpl.subtitle) sec.blocks[0].props.subtitle = Ops.loc(tpl.subtitle, doc);
      }
      p.sections.push(sec);
    });
    var have = (doc.roles || []).map(function (r) { return r.id; });
    var keepR = (tpl.roles || []).filter(function (r) { return have.indexOf(r) >= 0; }); // D-111: the suggested roles the system has
    if (keepR.length) p.roles = keepR;
    doc.pages.splice(at === undefined ? doc.pages.length : at, 0, p);
    return p;
  };
  // fresh ids for a copied block / decoration / section / page (group ids stay shared inside the copy)
  Ops.reId = function (o, taken, gmap) {
    var c = clone(o);
    (function walk(x, prefix) {
      if (x.id) x.id = RD.uid(prefix, taken);
      if (x.group) { if (!gmap[x.group]) gmap[x.group] = RD.uid("g", taken); x.group = gmap[x.group]; }
      (x.sections || []).forEach(function (s) { walk(s, "s"); });
      (x.blocks || []).forEach(function (b) { walk(b, "b"); });
      (x.decos || []).forEach(function (d) { walk(d, "d"); });
    })(c, c.sections ? "p" : c.blocks ? "s" : c.kind ? "d" : "b");
    return c;
  };
  Ops.countBlocks = function (o) {
    if (o.sections) return o.sections.reduce(function (a, s) { return a + Ops.countBlocks(s); }, 0);
    return (o.blocks || []).length + (o.decos || []).length;
  };
  Ops.removeLinksTo = function (doc, pid) {
    (function walk(x) {
      if (Array.isArray(x)) { x.forEach(walk); return; }
      if (!x || typeof x !== "object") return;
      Object.keys(x).forEach(function (k) {
        var v = x[k];
        if (v && typeof v === "object" && !Array.isArray(v) && Object.keys(v).length === 1 && v.page === pid) delete x[k];
        else walk(v);
      });
    })(doc.pages);
  };
  // placements on a device: {id: {x, y, w, h}} for every block visible there (copies)
  // `without`: ids left out (blocks that are arriving or moving must not push the others around while we measure)
  Ops.eff = function (sec, dev, without) {
    var m = {};
    if (without && without.length) sec = Object.assign({}, sec, {blocks: (sec.blocks || []).filter(function (b) { return without.indexOf(b.id) < 0; })});
    RL.placements(sec, dev).forEach(function (it) { m[it.id] = {x: it.p.x, y: it.p.y, w: it.p.w, h: it.p.h}; });
    return m;
  };
  Ops.fix = function (p) {
    var w = clamp(Math.round(p.w), 1, RL.COLS);
    return {x: clamp(Math.round(p.x), 0, RL.COLS - w), y: clamp(Math.round(p.y), 0, 4000), w: w, h: clamp(Math.round(p.h), 1, 600)};
  };
  // store a device's arrangement: the `first` ids keep their place, the rest move down where they would overlap.
  // On tablet / mobile this gives every visible block of the section its own placement there (the section is then
  // arranged by hand on that device; "back to automatic" removes them again).
  Ops.write = function (sec, dev, map, first) {
    var items = Object.keys(map).map(function (id) { return {id: id, p: Ops.fix(map[id])}; });
    RL.resolve(items, first || []);
    items.forEach(function (it) {
      var b = (sec.blocks || []).filter(function (x) { return x.id === it.id; })[0];
      if (b) b.place[dev] = {x: it.p.x, y: it.p.y, w: it.p.w, h: it.p.h};
    });
  };
  Ops.bottom = function (map) { return Object.keys(map).reduce(function (m, k) { return Math.max(m, map[k].y + map[k].h); }, 0); };
  Ops.freeSpot = function (map, w, h, skip) {
    var ps = Object.keys(map).filter(function (k) { return !skip || skip.indexOf(k) < 0; }).map(function (k) { return map[k]; });
    var end = Ops.bottom(map);
    for (var y = 0; y <= end; y++) {
      for (var x = 0; x + w <= RL.COLS; x++) {
        var c = {x: x, y: y, w: w, h: h};
        if (!ps.some(function (p) { return RL.overlaps(c, p); })) return c;
      }
    }
    return {x: 0, y: end + (end ? 2 : 0), w: w, h: h};
  };
  Ops.hasOwn = function (sec, dev) { return dev !== "desktop" && (sec.blocks || []).some(function (b) { return b.place[dev]; }); };

  // ---------------------------------------------------------------- history: every change is one step; pages that did not
  // change share their stored text with the previous step, so long histories stay small
  function History(max) { this.undo = []; this.redo = []; this.max = max || 2000; this.prev = null; }
  History.prototype.snap = function (doc, meta) {
    var rest = {}, p = this.prev;
    Object.keys(doc).forEach(function (k) { if (k !== "pages" && k !== "data") rest[k] = doc[k]; });
    var s = {rest: JSON.stringify(rest), data: JSON.stringify(doc.data || {}), pages: doc.pages.map(function (pg) { return JSON.stringify(pg); }), meta: meta};
    if (p) {
      if (s.data === p.data) s.data = p.data;
      if (s.rest === p.rest) s.rest = p.rest;
      s.pages = s.pages.map(function (x, i) {
        if (p.pages[i] === x) return p.pages[i];
        for (var j = 0; j < p.pages.length; j++) if (p.pages[j] === x) return p.pages[j];
        return x;
      });
    }
    this.prev = s;
    return s;
  };
  History.prototype.restore = function (s) {
    var d = JSON.parse(s.rest);
    d.data = JSON.parse(s.data);
    d.pages = s.pages.map(function (x) { return JSON.parse(x); });
    return d;
  };
  History.prototype.push = function (s) { this.undo.push(s); if (this.undo.length > this.max) this.undo.shift(); this.redo = []; };
  History.prototype.reset = function () { this.undo = []; this.redo = []; this.prev = null; };
  B.History = History;
})();
