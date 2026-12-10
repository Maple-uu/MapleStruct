/* ADE preview content (Phase 08). Synthetic business scenarios in English and Chinese. Every person, item, organisation
   and figure is fictional. All candidates of one workspace render the SAME scenario, language and data, so only the
   design differs. Selection: ?scenario=&lang= (Gallery / review) > site-config.js (written by `ade design start`) >
   procurement / en (the Phase 02–07 demo, unchanged). Builds window.ADE_DATA (data) and window.ADE_T (text). */
(function () {
  "use strict";
  var MONTHS = {en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
                zh: ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"]};
  var PEOPLE = {en: ["A. Rivera", "B. Okafor", "C. Lindqvist", "D. Tanaka", "E. Moreau", "F. Haddad"],
                zh: ["李明", "王芳", "陈静", "赵磊", "刘洋", "周婷"]};
  var TASK_DATES = [["2026-12-02", "09:30", 1, true], ["2026-12-04", "14:00", 3, false], ["2026-12-08", "10:00", 0, false],
                    ["2026-12-09", "16:00", 4, false], ["2026-12-11", "08:00", 5, false], ["2026-12-15", "13:00", 2, false],
                    ["2026-12-17", "11:00", 0, false], ["2026-12-18", "15:00", 3, false], ["2026-12-22", "10:30", 4, false]];

  // Interface text shared by every scenario. [en, zh]
  var UI = {
    overview: ["Overview", "总览"], export: ["Export", "导出"], exportDone: ["Export prepared (demo: no file written)", "已准备导出（演示：未写入文件）"],
    viewAll: ["View all", "查看全部"], scheduleLink: ["Schedule", "日程"], cancel: ["Cancel", "取消"], continue: ["Continue", "继续"],
    change: ["Change", "修改"], submitting: ["Submitting…", "正在提交…"], selected: ["{n} selected", "已选 {n} 项"],
    batchRegion: ["Batch actions", "批量操作"], filterStatus: ["Filter by status", "按状态筛选"], all: ["All", "全部"],
    clearFilters: ["clear filters", "清除筛选"], tryAnother: ["Try another search or ", "换个关键词，或"],
    showing: ["Showing {a}–{b} of {n}", "第 {a}–{b} 条，共 {n} 条"], page: ["Page {p} of {n}", "第 {p} / {n} 页"],
    prevPage: ["Previous page", "上一页"], nextPage: ["Next page", "下一页"], selectAll: ["Select all on this page", "全选本页"],
    selectRow: ["Select {id}", "选择 {id}"], today: ["Today", "今天"], tasks: ["Tasks", "任务"], open: ["{n} open", "{n} 项未完成"],
    noTasks: ["No tasks this month", "本月没有任务"], prevMonth: ["Previous month", "上个月"], nextMonth: ["Next month", "下个月"],
    agenda: ["Agenda", "日程列表"], viewTable: ["View as table", "以表格查看"], noData: ["no data", "无数据"], gap: ["gap", "缺失"],
    month: ["Month", "月份"], problem: ["There is a problem", "请修改以下问题"], optional: [" (optional)", "（选填）"],
    signedIn: ["Signed in as {u} · demo data", "当前用户：{u} · 演示数据"], openNav: ["Open navigation", "打开导航"],
    mainNav: ["Main", "主导航"], keyFigures: ["Key figures", "关键指标"], collapse: ["Collapse navigation", "收起导航"],
    expand: ["Expand navigation", "展开导航"], search: ["Search", "搜索"], searchAll: ["Search everything", "全局搜索"],
    notifications: ["Notifications", "通知"], details: ["Details", "详情"], noneSelected: ["Select a row to see its details", "选择一行查看详情"],
    activity: ["Activity", "动态"], week: ["Week", "周"], monthView: ["Month", "月"], list: ["List", "列表"],
    step: ["Step {a} of {b}", "第 {a} / {b} 步"], stepDetails: ["Details", "填写信息"], stepReview: ["Review", "核对"], stepDone: ["Submitted", "已提交"],
    secWhat: ["What you need", "需要什么"], secWhen: ["When", "时间"], secWhy: ["Notes for the reviewer", "给审核人的说明"],
    target: ["Target", "目标"], ofTarget: ["{p}% of target", "达成 {p}%"], trend: ["12-month trend", "12 个月趋势"],
    group: ["{n} items", "{n} 项"], components: ["Components", "组件"], sort: ["Sort", "排序"], done: ["Done", "已完成"],
    componentsSub: ["Component states in this design: status, feedback, loading, empty and error", "本设计中的组件状态：状态、反馈、加载、空状态与错误"],
    statusH: ["Status indicators", "状态标识"], feedbackH: ["Notifications", "通知"], loadingH: ["Loading", "加载中"],
    loadingNote: ["Content placeholders while data loads", "数据加载时的占位内容"], emptyH: ["Empty state", "空状态"],
    errorH: ["Error state", "错误状态"], errorMsg: ["The list could not be loaded. Your filters are kept.", "列表加载失败，筛选条件已保留。"],
    retry: ["Try again", "重试"], dialogH: ["Dialog", "对话框"], openDialog: ["Open confirmation dialog", "打开确认对话框"],
    dialogTitle: ["Approve {n} items?", "批准 {n} 项？"], dialogBody: ["They move to the next step and the requesters are notified.", "这些条目将进入下一步，并通知相关人员。"],
    confirm: ["Approve", "批准"], buttonsH: ["Buttons and inputs", "按钮与输入"], primary: ["Primary", "主要按钮"],
    secondary: ["Secondary", "次要按钮"], placeholder: ["Type to search", "输入关键词"],
    dow: [["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], ["一", "二", "三", "四", "五", "六", "日"]]
  };

  // Scenario packs. t: [en, zh] text; cat: category labels; catalog: [en, zh, category, value]; status labels by tone.
  var S = {};
  S.procurement = {
    better: "down", label: ["Finance & procurement", "财务与采购"], measure: "money",
    brand: ["Meridian Ops", "子午运营"], brandSub: ["Research lab · synthetic", "研究实验室 · 合成数据"], user: ["A. Rivera (admin)", "李明（管理员）"],
    idPrefix: "PO-", idStart: 2611,
    status: {pending: ["Pending", "待审批"], approved: ["Approved", "已批准"], ordered: ["Ordered", "已下单"], received: ["Received", "已到货"], rejected: ["Rejected", "已驳回"]},
    cat: {c: ["Consumables", "耗材"], r: ["Reagents", "试剂"], e: ["Equipment", "设备"]},
    catalog: [["Pipette tips 200 µL (rack ×10)", "移液器吸头 200 µL（10 盒）", "c", 92.5], ["Nitrile gloves M (box)", "丁腈手套 M 号（盒）", "c", 45],
      ["Agarose 100 g", "琼脂糖 100 g", "r", 620], ["PCR master mix 5 mL", "PCR 预混液 5 mL", "r", 1180], ["Centrifuge tubes 50 mL", "离心管 50 mL", "c", 138],
      ["Ethanol 99.8% 2.5 L", "无水乙醇 99.8% 2.5 L", "r", 214], ["Cell culture flask T75", "T75 细胞培养瓶", "c", 356], ["Microscope slide set", "显微镜载玻片套装", "e", 89],
      ["Benchtop timer", "台式计时器", "e", 64], ["Filter units 0.22 µm", "0.22 µm 过滤器", "c", 412], ["DNA ladder 1 kb", "1 kb DNA 分子量标准", "r", 540],
      ["Cryo labels (roll)", "冻存标签（卷）", "c", 76]],
    spend: [18240, 21510, 19880, 24620, 22310, 26870, 25120, 23950, 28410, null, 30120, 27480],
    target: [24000, 24000, 24000, 26000, 26000, 26000, 28000, 28000, 28000, 30000, 30000, 30000],
    tasks: [["Freezer −80 °C inventory", "−80 °C 冰箱盘点", "Inventory", "库存"], ["Biosafety cabinet certification", "生物安全柜年检", "Compliance", "合规"],
      ["Quarterly reagent audit", "季度试剂审计", "Inventory", "库存"], ["Lab meeting — procurement review", "组会：采购复盘", "Meeting", "会议"],
      ["Waste pickup", "危废回收", "Facilities", "设施"], ["Centrifuge maintenance", "离心机保养", "Equipment", "设备"],
      ["Order year-end consumables", "订购年末耗材", "Procurement", "采购"], ["Safety induction (new members)", "新成员安全培训", "Compliance", "合规"],
      ["Budget close for 2026", "2026 年度预算结算", "Finance", "财务"]],
    t: {
      nav: [["Overview", "总览"], ["Purchase orders", "采购订单"], ["New request", "新建申请"], ["Schedule", "日程"], ["Spend analytics", "支出分析"]],
      dashSub: ["December 2026 · all figures synthetic", "2026 年 12 月 · 全部为合成数据"], newAction: ["New request", "新建申请"],
      kpi1: ["Spend · December", "12 月支出"], delta: ["{p}% vs November", "较 11 月 {p}%"], kpi2: ["Pending approvals", "待审批"],
      kpi3: ["Open tasks", "未完成任务"], kpi4: ["Budget used · 2026", "2026 预算使用率"], kpi4Sub: ["of {v} annual budget", "年度预算 {v}"],
      periodsH: ["Spend by period", "分期支出"], periodsNote: ["Horizontal comparison (preference P-006)", "横向对比（偏好 P-006）"],
      perMonth: ["Month · Dec", "月 · 12 月"], perQuarter: ["Quarter · Q4 (Oct missing)", "季度 · 第四季度（缺 10 月）"], perYear: ["Year · 2026", "年 · 2026"],
      recentH: ["Recent requests", "最近申请"], upcomingH: ["Upcoming", "即将到来"], chartH: ["Monthly spend vs budget", "月度支出与预算"],
      s1: ["Spend", "支出"], s0: ["Budget", "预算"],
      listTitle: ["Purchase orders", "采购订单"], listSub: ["Search, filter, sort and act on requests", "搜索、筛选、排序并处理申请"],
      searchLabel: ["Search orders", "搜索订单"], searchPh: ["Search order, item or requester", "搜索订单号、物品或申请人"],
      cols: [["Order", "订单号"], ["Item", "物品"], ["Requester", "申请人"], ["Date", "日期"], ["Status", "状态"], ["Qty", "数量"], ["Total", "金额"]],
      caption: ["Purchase orders, {n} results", "采购订单，共 {n} 条"], empty: ["No orders match", "没有匹配的订单"],
      batch: ["Approve pending", "批准待审批项"], batchDone: ["Pending items in selection approved", "已批准所选的待审批项"],
      formTitle: ["New purchase request", "新建采购申请"], formSub: ["Requests are reviewed by an administrator before ordering", "申请需经管理员审核后才会下单"],
      fItem: ["Item", "物品"], fItemHint: ["Prices are captured when you submit", "价格以提交时为准"], fChoose: ["Choose an item", "请选择物品"],
      fQty: ["Quantity", "数量"], fQtyHint: ["Whole number, 1 to 500", "1 到 500 的整数"], fDate: ["Needed by", "需要日期"],
      fUrg: ["Urgency", "紧急程度"], urg: [["Standard", "普通"], ["Urgent", "紧急"]],
      fOpt: ["Preferred vendor", "首选供应商"], fOptHint: ["Only administrators can see this after submission", "提交后仅管理员可见"],
      fNote: ["Justification", "申请理由"], fNoteHint: ["One or two sentences for the approver", "给审批人的一两句话"],
      eQty: ["Enter a quantity", "请输入数量"], eQtyRange: ["Quantity must be a whole number from 1 to 500", "数量必须是 1 到 500 的整数"],
      eDate: ["Enter the date you need the item by", "请输入需要日期"], eDatePast: ["Needed-by date must be today or later", "需要日期不能早于今天"],
      eNote: ["Enter a justification", "请填写申请理由"],
      asideH: ["Before you submit", "提交前请注意"], aside: [["Amounts use the catalogue price at submission time.", "金额按提交时的目录价格计算。"],
        ["Fields marked “(optional)” can be left blank.", "标注“选填”的字段可以留空。"], ["You will review the request before it is sent.", "发送前你会再核对一次。"]],
      reviewH: ["Check your request", "核对申请"], unit: ["Unit price", "单价"], snapshot: [" (snapshot)", "（提交时价格）"], total: ["Total", "合计"],
      optGiven: ["Provided (hidden after submission)", "已填写（提交后隐藏）"], optNone: ["Not provided", "未填写"],
      submit: ["Submit request", "提交申请"], submitted: ["Request {id} submitted for approval", "申请 {id} 已提交审批"],
      schedSub: ["Lab tasks and bookings", "实验室任务与预约"],
      anTitle: ["Spend analytics", "支出分析"], anSub: ["2026 · CNY · synthetic", "2026 · 人民币 · 合成数据"],
      anChart: ["Spend vs budget by month", "按月支出与预算"], anTrend: ["Spend trend", "支出趋势"], anTrendNote: ["October not reported", "10 月未上报"],
      anCat: ["Orders by category", "按类别统计"], anCatNote: ["Current list", "当前列表"], anCaption: ["Monthly spend and budget, 2026", "2026 年月度支出与预算"],
      barAria: ["Bar chart of monthly spend against budget, 2026", "2026 年月度支出与预算柱状图"],
      lineAria: ["Line chart of monthly spend trend, 2026; October missing", "2026 年月度支出趋势折线图，缺 10 月"]
    }
  };
  S.lab = {
    better: null, label: ["Research lab management", "科研实验室管理"], measure: "hours",
    brand: ["Helix Bench", "启明实验平台"], brandSub: ["Molecular biology lab · synthetic", "分子生物学实验室 · 合成数据"], user: ["A. Rivera (PI)", "李明（课题负责人）"],
    idPrefix: "EXP-", idStart: 1040,
    status: {pending: ["Submitted", "已提交"], approved: ["Approved", "已批准"], ordered: ["Running", "运行中"], received: ["Completed", "已完成"], rejected: ["Failed QC", "质检未通过"]},
    cat: {s: ["Sequencing", "测序"], i: ["Imaging", "成像"], m: ["Molecular", "分子实验"]},
    catalog: [["qPCR panel — liver tissue", "qPCR 检测 — 肝组织", "m", 1.5], ["Western blot — HEK293 lysate", "Western Blot — HEK293 裂解液", "m", 3],
      ["Confocal z-stack — organoids", "共聚焦 Z 轴扫描 — 类器官", "i", 2.5], ["RNA-seq library prep", "RNA-seq 文库制备", "s", 6], ["Flow cytometry — PBMC", "流式细胞术 — PBMC", "i", 2],
      ["Plasmid miniprep batch", "质粒小提批次", "m", 1], ["Live-cell time-lapse", "活细胞延时成像", "i", 8], ["Sanger sequencing run", "Sanger 测序", "s", 1.5],
      ["Gel imaging — PCR check", "凝胶成像 — PCR 验证", "i", 0.5], ["ATAC-seq library", "ATAC-seq 文库", "s", 7], ["CRISPR knockout screen", "CRISPR 敲除筛选", "m", 12],
      ["ELISA — cytokine panel", "ELISA — 细胞因子检测", "m", 4]],
    spend: [212, 246, 231, 268, 255, 289, 274, 262, 301, null, 318, 296], target: [280, 280, 280, 300, 300, 300, 320, 320, 320, 340, 340, 340],
    tasks: [["Freezer −80 °C inventory", "−80 °C 冰箱盘点", "Inventory", "库存"], ["Biosafety cabinet certification", "生物安全柜年检", "Compliance", "合规"],
      ["Sequencer calibration", "测序仪校准", "Instrument", "仪器"], ["Journal club — CRISPR screens", "文献汇报：CRISPR 筛选", "Meeting", "会议"],
      ["Confocal booking — Okafor", "共聚焦预约 — 王芳", "Booking", "预约"], ["Centrifuge maintenance", "离心机保养", "Instrument", "仪器"],
      ["Submit ethics renewal", "提交伦理审查续期", "Compliance", "合规"], ["Safety induction (new members)", "新成员安全培训", "Compliance", "合规"],
      ["Year-end data backup", "年末数据备份", "Data", "数据"]],
    t: {
      nav: [["Overview", "总览"], ["Experiments", "实验记录"], ["New experiment", "新建实验"], ["Bookings", "仪器预约"], ["Instrument usage", "仪器使用分析"]],
      dashSub: ["December 2026 · all figures synthetic", "2026 年 12 月 · 全部为合成数据"], newAction: ["New experiment", "新建实验"],
      kpi1: ["Instrument hours · December", "12 月仪器机时"], delta: ["{p}% vs November", "较 11 月 {p}%"], kpi2: ["Awaiting approval", "待批准实验"],
      kpi3: ["Open tasks", "未完成任务"], kpi4: ["Capacity used · 2026", "2026 机时使用率"], kpi4Sub: ["of {v} annual capacity", "年度可用机时 {v}"],
      periodsH: ["Instrument hours by period", "分期机时"], periodsNote: ["Same periods, side by side", "同期横向对比"],
      perMonth: ["Month · Dec", "月 · 12 月"], perQuarter: ["Quarter · Q4 (Oct missing)", "季度 · 第四季度（缺 10 月）"], perYear: ["Year · 2026", "年 · 2026"],
      recentH: ["Recent experiments", "最近实验"], upcomingH: ["Upcoming", "即将到来"], chartH: ["Monthly hours vs capacity", "月度机时与可用机时"],
      s1: ["Hours used", "已用机时"], s0: ["Capacity", "可用机时"],
      listTitle: ["Experiments", "实验记录"], listSub: ["Search, filter, sort and review experiment runs", "搜索、筛选、排序并审核实验"],
      searchLabel: ["Search experiments", "搜索实验"], searchPh: ["Search ID, protocol or researcher", "搜索编号、实验方案或研究员"],
      cols: [["ID", "编号"], ["Protocol", "实验方案"], ["Researcher", "研究员"], ["Date", "日期"], ["Status", "状态"], ["Samples", "样本数"], ["Hours", "机时"]],
      caption: ["Experiments, {n} results", "实验记录，共 {n} 条"], empty: ["No experiments match", "没有匹配的实验"],
      batch: ["Approve submitted", "批准已提交项"], batchDone: ["Submitted experiments in selection approved", "已批准所选实验"],
      formTitle: ["New experiment request", "新建实验申请"], formSub: ["The PI approves runs before instrument time is booked", "课题负责人批准后才会预约仪器"],
      fItem: ["Protocol", "实验方案"], fItemHint: ["Hours per sample come from the facility schedule", "每个样本的机时来自平台收费表"], fChoose: ["Choose a protocol", "请选择实验方案"],
      fQty: ["Samples", "样本数"], fQtyHint: ["Whole number, 1 to 500", "1 到 500 的整数"], fDate: ["Run by", "完成日期"],
      fUrg: ["Priority", "优先级"], urg: [["Standard", "普通"], ["Urgent", "加急"]],
      fOpt: ["Preferred instrument", "首选仪器"], fOptHint: ["Visible to facility staff only", "仅平台工作人员可见"],
      fNote: ["Purpose", "实验目的"], fNoteHint: ["One or two sentences for the PI", "给课题负责人的一两句话"],
      eQty: ["Enter the number of samples", "请输入样本数"], eQtyRange: ["Samples must be a whole number from 1 to 500", "样本数必须是 1 到 500 的整数"],
      eDate: ["Enter the date the run is needed by", "请输入完成日期"], eDatePast: ["Run-by date must be today or later", "完成日期不能早于今天"],
      eNote: ["Describe the purpose", "请填写实验目的"],
      asideH: ["Before you submit", "提交前请注意"], aside: [["Instrument hours are estimated from the protocol.", "机时按实验方案估算。"],
        ["Fields marked “(optional)” can be left blank.", "标注“选填”的字段可以留空。"], ["You will review the request before it is sent.", "发送前你会再核对一次。"]],
      reviewH: ["Check your experiment", "核对实验申请"], unit: ["Hours per sample", "每样本机时"], snapshot: [" (estimate)", "（估算）"], total: ["Total hours", "合计机时"],
      optGiven: ["Provided", "已填写"], optNone: ["Not provided", "未填写"],
      submit: ["Submit experiment", "提交实验"], submitted: ["Experiment {id} submitted for approval", "实验 {id} 已提交审批"],
      schedSub: ["Instrument bookings and lab duties", "仪器预约与实验室值日"],
      anTitle: ["Instrument usage", "仪器使用分析"], anSub: ["2026 · instrument hours · synthetic", "2026 · 仪器机时 · 合成数据"],
      anChart: ["Hours used vs capacity by month", "按月已用机时与可用机时"], anTrend: ["Usage trend", "使用趋势"], anTrendNote: ["October not reported", "10 月未上报"],
      anCat: ["Hours by technique", "按技术统计机时"], anCatNote: ["Current list", "当前列表"], anCaption: ["Monthly instrument hours and capacity, 2026", "2026 年月度机时与可用机时"],
      barAria: ["Bar chart of monthly instrument hours against capacity, 2026", "2026 年月度机时与可用机时柱状图"],
      lineAria: ["Line chart of monthly instrument hours, 2026; October missing", "2026 年月度机时折线图，缺 10 月"]
    }
  };
  S.company = {
    better: "up", label: ["Small company management", "小型公司管理"], measure: "money",
    brand: ["Lumen & Co.", "明川工作室"], brandSub: ["Design consultancy · synthetic", "设计咨询公司 · 合成数据"], user: ["A. Rivera (owner)", "李明（负责人）"],
    idPrefix: "INV-", idStart: 3120,
    status: {pending: ["To approve", "待审核"], approved: ["Sent", "已发送"], ordered: ["Part paid", "部分回款"], received: ["Paid", "已回款"], rejected: ["Overdue", "已逾期"]},
    cat: {d: ["Design", "设计"], v: ["Development", "开发"], c: ["Consulting", "咨询"]},
    catalog: [["Brand workshop (day)", "品牌工作坊（天）", "c", 6800], ["UX audit", "体验评估", "c", 4200], ["Landing page design", "落地页设计", "d", 3600],
      ["Design system sprint", "设计系统冲刺", "d", 9800], ["Front-end build (week)", "前端开发（周）", "v", 12500], ["Copy editing (page)", "文案校对（页）", "c", 380],
      ["Illustration set", "插画套图", "d", 5400], ["Usability test session", "可用性测试", "c", 2600], ["Hosting setup", "托管配置", "v", 1200],
      ["CMS integration", "CMS 集成", "v", 7600], ["Icon set (24 glyphs)", "图标集（24 个）", "d", 2200], ["Analytics review", "数据分析复盘", "c", 3100]],
    spend: [86400, 92100, 78800, 104200, 98600, 112400, 96300, 101800, 118900, null, 124300, 109700],
    target: [95000, 95000, 95000, 100000, 100000, 100000, 105000, 105000, 105000, 110000, 110000, 110000],
    tasks: [["Payroll run", "发放工资", "Finance", "财务"], ["Client review — Northfield", "客户评审 — 北原", "Client", "客户"],
      ["Quarterly VAT filing", "季度增值税申报", "Finance", "财务"], ["Team retrospective", "团队复盘会", "Meeting", "会议"],
      ["Laptop refresh pickup", "领取新笔记本电脑", "Office", "行政"], ["Proposal due — Harbor Labs", "提案截止 — 港湾实验室", "Sales", "销售"],
      ["Renew design tool licences", "续订设计软件授权", "Office", "行政"], ["Onboarding — new designer", "新设计师入职", "People", "人事"],
      ["Year-end accounts close", "年末结账", "Finance", "财务"]],
    t: {
      nav: [["Overview", "总览"], ["Invoices", "发票"], ["New invoice", "新建发票"], ["Team calendar", "团队日历"], ["Revenue", "营收分析"]],
      dashSub: ["December 2026 · all figures synthetic", "2026 年 12 月 · 全部为合成数据"], newAction: ["New invoice", "新建发票"],
      kpi1: ["Revenue · December", "12 月营收"], delta: ["{p}% vs November", "较 11 月 {p}%"], kpi2: ["Invoices to approve", "待审核发票"],
      kpi3: ["Open tasks", "未完成任务"], kpi4: ["Annual target · 2026", "2026 年度目标完成率"], kpi4Sub: ["of {v} annual target", "年度目标 {v}"],
      periodsH: ["Revenue by period", "分期营收"], periodsNote: ["Same periods, side by side", "同期横向对比"],
      perMonth: ["Month · Dec", "月 · 12 月"], perQuarter: ["Quarter · Q4 (Oct missing)", "季度 · 第四季度（缺 10 月）"], perYear: ["Year · 2026", "年 · 2026"],
      recentH: ["Recent invoices", "最近发票"], upcomingH: ["Upcoming", "即将到来"], chartH: ["Monthly revenue vs target", "月度营收与目标"],
      s1: ["Revenue", "营收"], s0: ["Target", "目标"],
      listTitle: ["Invoices", "发票"], listSub: ["Search, filter, sort and follow up invoices", "搜索、筛选、排序并跟进发票"],
      searchLabel: ["Search invoices", "搜索发票"], searchPh: ["Search invoice, service or owner", "搜索发票号、服务或负责人"],
      cols: [["Invoice", "发票号"], ["Service", "服务"], ["Owner", "负责人"], ["Date", "日期"], ["Status", "状态"], ["Units", "数量"], ["Amount", "金额"]],
      caption: ["Invoices, {n} results", "发票，共 {n} 条"], empty: ["No invoices match", "没有匹配的发票"],
      batch: ["Approve drafts", "审核通过"], batchDone: ["Invoices in selection approved", "已审核所选发票"],
      formTitle: ["New invoice", "新建发票"], formSub: ["The owner approves invoices before they are sent", "负责人审核后才会发送"],
      fItem: ["Service", "服务"], fItemHint: ["Rates come from the 2026 rate card", "单价来自 2026 年报价单"], fChoose: ["Choose a service", "请选择服务"],
      fQty: ["Units", "数量"], fQtyHint: ["Whole number, 1 to 500", "1 到 500 的整数"], fDate: ["Due date", "付款截止日"],
      fUrg: ["Payment terms", "付款条件"], urg: [["30 days", "30 天"], ["14 days", "14 天"]],
      fOpt: ["Client PO number", "客户订单号"], fOptHint: ["Printed on the invoice if provided", "填写后会印在发票上"],
      fNote: ["Description", "说明"], fNoteHint: ["One or two sentences the client will read", "客户会看到的一两句话"],
      eQty: ["Enter the number of units", "请输入数量"], eQtyRange: ["Units must be a whole number from 1 to 500", "数量必须是 1 到 500 的整数"],
      eDate: ["Enter a due date", "请输入付款截止日"], eDatePast: ["Due date must be today or later", "截止日不能早于今天"],
      eNote: ["Enter a description", "请填写说明"],
      asideH: ["Before you submit", "提交前请注意"], aside: [["Amounts use the rate card at submission time.", "金额按提交时的报价单计算。"],
        ["Fields marked “(optional)” can be left blank.", "标注“选填”的字段可以留空。"], ["You will review the invoice before it is sent.", "发送前你会再核对一次。"]],
      reviewH: ["Check your invoice", "核对发票"], unit: ["Rate", "单价"], snapshot: [" (rate card)", "（报价单）"], total: ["Amount", "金额"],
      optGiven: ["Provided", "已填写"], optNone: ["Not provided", "未填写"],
      submit: ["Submit invoice", "提交发票"], submitted: ["Invoice {id} submitted for approval", "发票 {id} 已提交审核"],
      schedSub: ["Team calendar and deadlines", "团队日历与截止日期"],
      anTitle: ["Revenue analytics", "营收分析"], anSub: ["2026 · CNY · synthetic", "2026 · 人民币 · 合成数据"],
      anChart: ["Revenue vs target by month", "按月营收与目标"], anTrend: ["Revenue trend", "营收趋势"], anTrendNote: ["October not reported", "10 月未上报"],
      anCat: ["Revenue by service line", "按服务线统计"], anCatNote: ["Current list", "当前列表"], anCaption: ["Monthly revenue and target, 2026", "2026 年月度营收与目标"],
      barAria: ["Bar chart of monthly revenue against target, 2026", "2026 年月度营收与目标柱状图"],
      lineAria: ["Line chart of monthly revenue, 2026; October missing", "2026 年月度营收折线图，缺 10 月"]
    }
  };
  S.project = {
    better: null, label: ["Project collaboration", "项目协作"], measure: "hours",
    brand: ["Orbit", "轨道协作"], brandSub: ["Product team workspace · synthetic", "产品团队工作区 · 合成数据"], user: ["A. Rivera (lead)", "李明（项目负责人）"],
    idPrefix: "ISS-", idStart: 482,
    status: {pending: ["Triage", "待分诊"], approved: ["Planned", "已计划"], ordered: ["In progress", "进行中"], received: ["Done", "已完成"], rejected: ["Blocked", "受阻"]},
    cat: {f: ["Frontend", "前端"], b: ["Backend", "后端"], d: ["Design", "设计"]},
    catalog: [["Fix date picker keyboard focus", "修复日期选择器键盘焦点", "f", 3], ["Export report as CSV", "报表导出为 CSV", "b", 5],
      ["Empty state illustrations", "空状态插画", "d", 4], ["Rate-limit the search API", "搜索接口限流", "b", 8], ["Onboarding checklist", "新手引导清单", "f", 6],
      ["Dark theme contrast pass", "深色主题对比度检查", "d", 3], ["Webhook retries", "Webhook 重试机制", "b", 7], ["Table column resize", "表格列宽调整", "f", 5],
      ["Notification settings page", "通知设置页", "f", 4], ["Audit log retention", "审计日志保留策略", "b", 6], ["Icon refresh", "图标更新", "d", 2],
      ["Bulk edit for tasks", "任务批量编辑", "f", 9]],
    spend: [412, 468, 436, 502, 488, 531, 497, 476, 544, null, 562, 518], target: [520, 520, 520, 540, 540, 540, 560, 560, 560, 580, 580, 580],
    tasks: [["Sprint 23 review", "第 23 迭代评审", "Sprint", "迭代"], ["Security review — auth", "安全评审 — 登录", "Review", "评审"],
      ["Sprint 24 planning", "第 24 迭代规划", "Sprint", "迭代"], ["Design critique", "设计评审会", "Meeting", "会议"],
      ["Release 4.2 freeze", "4.2 版本冻结", "Release", "发布"], ["Customer interview — ops team", "用户访谈 — 运营团队", "Research", "调研"],
      ["Release 4.2", "发布 4.2 版本", "Release", "发布"], ["Accessibility audit", "无障碍审计", "Review", "评审"], ["Year-end retrospective", "年度复盘", "Meeting", "会议"]],
    t: {
      nav: [["Overview", "总览"], ["Issues", "问题"], ["New issue", "新建问题"], ["Milestones", "里程碑"], ["Delivery", "交付分析"]],
      dashSub: ["December 2026 · all figures synthetic", "2026 年 12 月 · 全部为合成数据"], newAction: ["New issue", "新建问题"],
      kpi1: ["Hours logged · December", "12 月投入工时"], delta: ["{p}% vs November", "较 11 月 {p}%"], kpi2: ["Issues in triage", "待分诊问题"],
      kpi3: ["Open tasks", "未完成任务"], kpi4: ["Capacity used · 2026", "2026 产能使用率"], kpi4Sub: ["of {v} annual capacity", "年度产能 {v}"],
      periodsH: ["Hours by period", "分期工时"], periodsNote: ["Same periods, side by side", "同期横向对比"],
      perMonth: ["Month · Dec", "月 · 12 月"], perQuarter: ["Quarter · Q4 (Oct missing)", "季度 · 第四季度（缺 10 月）"], perYear: ["Year · 2026", "年 · 2026"],
      recentH: ["Recently updated issues", "最近更新的问题"], upcomingH: ["Upcoming", "即将到来"], chartH: ["Monthly hours vs capacity", "月度工时与产能"],
      s1: ["Hours", "工时"], s0: ["Capacity", "产能"],
      listTitle: ["Issues", "问题"], listSub: ["Search, filter, sort and triage issues", "搜索、筛选、排序并分诊问题"],
      searchLabel: ["Search issues", "搜索问题"], searchPh: ["Search ID, title or assignee", "搜索编号、标题或负责人"],
      cols: [["ID", "编号"], ["Title", "标题"], ["Assignee", "负责人"], ["Updated", "更新日期"], ["Status", "状态"], ["Points", "故事点"], ["Hours", "工时"]],
      caption: ["Issues, {n} results", "问题，共 {n} 条"], empty: ["No issues match", "没有匹配的问题"],
      batch: ["Plan selected", "加入计划"], batchDone: ["Issues in triage moved to planned", "已将待分诊问题加入计划"],
      formTitle: ["New issue", "新建问题"], formSub: ["New issues start in triage; the lead plans them into a sprint", "新问题先进入分诊，由负责人排入迭代"],
      fItem: ["Template", "问题模板"], fItemHint: ["Each template carries a starting estimate", "每个模板带有初始估时"], fChoose: ["Choose a template", "请选择模板"],
      fQty: ["Story points", "故事点"], fQtyHint: ["Whole number, 1 to 500", "1 到 500 的整数"], fDate: ["Due", "截止日期"],
      fUrg: ["Priority", "优先级"], urg: [["Normal", "普通"], ["High", "高"]],
      fOpt: ["Linked issue", "关联问题"], fOptHint: ["For example ISS-482", "例如 ISS-482"],
      fNote: ["Description", "描述"], fNoteHint: ["What should change, and why", "需要改变什么，以及原因"],
      eQty: ["Enter story points", "请输入故事点"], eQtyRange: ["Story points must be a whole number from 1 to 500", "故事点必须是 1 到 500 的整数"],
      eDate: ["Enter a due date", "请输入截止日期"], eDatePast: ["Due date must be today or later", "截止日期不能早于今天"],
      eNote: ["Enter a description", "请填写描述"],
      asideH: ["Before you submit", "提交前请注意"], aside: [["Hours are estimated from the template.", "工时按模板估算。"],
        ["Fields marked “(optional)” can be left blank.", "标注“选填”的字段可以留空。"], ["You will review the issue before it is created.", "创建前你会再核对一次。"]],
      reviewH: ["Check your issue", "核对问题"], unit: ["Hours per point", "每点工时"], snapshot: [" (estimate)", "（估算）"], total: ["Estimated hours", "预计工时"],
      optGiven: ["Provided", "已填写"], optNone: ["Not provided", "未填写"],
      submit: ["Create issue", "创建问题"], submitted: ["Issue {id} created in triage", "问题 {id} 已创建，进入分诊"],
      schedSub: ["Milestones, releases and meetings", "里程碑、发布与会议"],
      anTitle: ["Delivery analytics", "交付分析"], anSub: ["2026 · hours · synthetic", "2026 · 工时 · 合成数据"],
      anChart: ["Hours vs capacity by month", "按月工时与产能"], anTrend: ["Hours trend", "工时趋势"], anTrendNote: ["October not reported", "10 月未上报"],
      anCat: ["Hours by team", "按团队统计工时"], anCatNote: ["Current list", "当前列表"], anCaption: ["Monthly hours and capacity, 2026", "2026 年月度工时与产能"],
      barAria: ["Bar chart of monthly hours against capacity, 2026", "2026 年月度工时与产能柱状图"],
      lineAria: ["Line chart of monthly hours, 2026; October missing", "2026 年月度工时折线图，缺 10 月"]
    }
  };
  S.analytics = {
    better: "down", label: ["Data analytics platform", "数据分析平台"], measure: "credits",
    brand: ["Quanta", "量衡数据"], brandSub: ["Analytics workspace · synthetic", "分析工作区 · 合成数据"], user: ["A. Rivera (data lead)", "李明（数据负责人）"],
    idPrefix: "JOB-", idStart: 7310,
    status: {pending: ["Queued", "排队中"], approved: ["Scheduled", "已排程"], ordered: ["Running", "运行中"], received: ["Succeeded", "成功"], rejected: ["Failed", "失败"]},
    cat: {w: ["Warehouse", "数据仓库"], e: ["Events", "事件流"], c: ["CRM", "客户系统"]},
    catalog: [["Daily revenue rollup", "每日营收汇总", "w", 18], ["Session funnel rebuild", "会话漏斗重建", "e", 42], ["Churn model features", "流失模型特征", "c", 65],
      ["Marketing attribution", "营销归因", "e", 55], ["Inventory snapshot", "库存快照", "w", 12], ["Cohort retention table", "留存分群表", "e", 30],
      ["Lead scoring refresh", "线索评分刷新", "c", 24], ["Finance close extract", "财务结账抽取", "w", 16], ["Product usage cube", "产品使用多维表", "e", 48],
      ["Support ticket topics", "客服工单主题", "c", 36], ["Data quality checks", "数据质量检查", "w", 8], ["Experiment readout", "实验结果分析", "e", 22]],
    spend: [8420, 9180, 8760, 10240, 9910, 11360, 10480, 10020, 11940, null, 12610, 11580],
    target: [10000, 10000, 10000, 11000, 11000, 11000, 12000, 12000, 12000, 13000, 13000, 13000],
    tasks: [["Warehouse cost review", "数仓成本复盘", "Cost", "成本"], ["Schema migration — events v3", "事件表 v3 结构迁移", "Engineering", "工程"],
      ["Quarterly metric review", "季度指标评审", "Review", "评审"], ["Analytics guild meeting", "分析小组例会", "Meeting", "会议"],
      ["Rotate service credentials", "轮换服务凭证", "Security", "安全"], ["Dashboard deprecation", "下线旧看板", "Engineering", "工程"],
      ["Data retention audit", "数据保留审计", "Compliance", "合规"], ["Onboarding — analysts", "分析师入职培训", "People", "人事"],
      ["Year-end KPI freeze", "年末指标冻结", "Review", "评审"]],
    t: {
      nav: [["Overview", "总览"], ["Data jobs", "数据任务"], ["New job", "新建任务"], ["Job schedule", "任务排程"], ["Usage", "用量分析"]],
      dashSub: ["December 2026 · all figures synthetic", "2026 年 12 月 · 全部为合成数据"], newAction: ["New job", "新建任务"],
      kpi1: ["Compute credits · December", "12 月计算点数"], delta: ["{p}% vs November", "较 11 月 {p}%"], kpi2: ["Jobs queued", "排队任务"],
      kpi3: ["Open tasks", "未完成任务"], kpi4: ["Credit budget · 2026", "2026 点数预算使用率"], kpi4Sub: ["of {v} annual budget", "年度预算 {v}"],
      periodsH: ["Credits by period", "分期计算点数"], periodsNote: ["Same periods, side by side", "同期横向对比"],
      perMonth: ["Month · Dec", "月 · 12 月"], perQuarter: ["Quarter · Q4 (Oct missing)", "季度 · 第四季度（缺 10 月）"], perYear: ["Year · 2026", "年 · 2026"],
      recentH: ["Recent jobs", "最近任务"], upcomingH: ["Upcoming", "即将到来"], chartH: ["Monthly credits vs budget", "月度点数与预算"],
      s1: ["Credits", "点数"], s0: ["Budget", "预算"],
      listTitle: ["Data jobs", "数据任务"], listSub: ["Search, filter, sort and re-run pipeline jobs", "搜索、筛选、排序并重跑数据任务"],
      searchLabel: ["Search jobs", "搜索任务"], searchPh: ["Search job, pipeline or owner", "搜索任务号、管道或负责人"],
      cols: [["Job", "任务号"], ["Pipeline", "数据管道"], ["Owner", "负责人"], ["Date", "日期"], ["Status", "状态"], ["Runs", "运行次数"], ["Credits", "点数"]],
      caption: ["Data jobs, {n} results", "数据任务，共 {n} 条"], empty: ["No jobs match", "没有匹配的任务"],
      batch: ["Schedule queued", "排程排队任务"], batchDone: ["Queued jobs in selection scheduled", "已排程所选的排队任务"],
      formTitle: ["New data job", "新建数据任务"], formSub: ["Jobs above the daily credit limit need the data lead's approval", "超过每日点数上限的任务需数据负责人批准"],
      fItem: ["Pipeline", "数据管道"], fItemHint: ["Credits per run come from the last 30 days", "每次运行点数取近 30 天均值"], fChoose: ["Choose a pipeline", "请选择数据管道"],
      fQty: ["Runs", "运行次数"], fQtyHint: ["Whole number, 1 to 500", "1 到 500 的整数"], fDate: ["Deadline", "截止时间"],
      fUrg: ["Priority", "优先级"], urg: [["Batch", "批处理"], ["Interactive", "交互优先"]],
      fOpt: ["Notify channel", "通知频道"], fOptHint: ["Where to post the result", "结果发布到哪里"],
      fNote: ["Purpose", "用途"], fNoteHint: ["Who uses the result, and for what", "谁会使用结果，用于什么"],
      eQty: ["Enter the number of runs", "请输入运行次数"], eQtyRange: ["Runs must be a whole number from 1 to 500", "运行次数必须是 1 到 500 的整数"],
      eDate: ["Enter a deadline", "请输入截止时间"], eDatePast: ["Deadline must be today or later", "截止时间不能早于今天"],
      eNote: ["Describe the purpose", "请填写用途"],
      asideH: ["Before you submit", "提交前请注意"], aside: [["Credits are estimated from recent runs.", "点数按近期运行估算。"],
        ["Fields marked “(optional)” can be left blank.", "标注“选填”的字段可以留空。"], ["You will review the job before it is queued.", "排队前你会再核对一次。"]],
      reviewH: ["Check your job", "核对任务"], unit: ["Credits per run", "每次点数"], snapshot: [" (estimate)", "（估算）"], total: ["Estimated credits", "预计点数"],
      optGiven: ["Provided", "已填写"], optNone: ["Not provided", "未填写"],
      submit: ["Queue job", "提交任务"], submitted: ["Job {id} queued", "任务 {id} 已进入队列"],
      schedSub: ["Scheduled pipeline runs and maintenance", "计划运行与维护窗口"],
      anTitle: ["Usage analytics", "用量分析"], anSub: ["2026 · compute credits · synthetic", "2026 · 计算点数 · 合成数据"],
      anChart: ["Credits vs budget by month", "按月点数与预算"], anTrend: ["Credit trend", "点数趋势"], anTrendNote: ["October not reported", "10 月未上报"],
      anCat: ["Credits by source", "按数据源统计"], anCatNote: ["Current list", "当前列表"], anCaption: ["Monthly credits and budget, 2026", "2026 年月度点数与预算"],
      barAria: ["Bar chart of monthly credits against budget, 2026", "2026 年月度点数与预算柱状图"],
      lineAria: ["Line chart of monthly credits, 2026; October missing", "2026 年月度点数折线图，缺 10 月"]
    }
  };
  S.cms = {
    better: "up", label: ["Content management", "内容管理"], measure: "views",
    brand: ["Folio", "拾页"], brandSub: ["Online magazine · synthetic", "线上杂志 · 合成数据"], user: ["A. Rivera (editor)", "李明（主编）"],
    idPrefix: "ART-", idStart: 905,
    status: {pending: ["In review", "审阅中"], approved: ["Approved", "已通过"], ordered: ["Scheduled", "已排期"], received: ["Published", "已发布"], rejected: ["Needs changes", "需修改"]},
    cat: {n: ["News", "新闻"], f: ["Features", "专题"], g: ["Guides", "指南"]},
    catalog: [["City cycling lanes, one year on", "城市自行车道一周年", "n", 1800], ["Inside a seed bank", "走进种子库", "f", 4200], ["How to read a nutrition label", "如何读懂营养标签", "g", 2600],
      ["The quiet return of night trains", "夜行列车悄然回归", "f", 5100], ["Weekend market guide", "周末市集指南", "g", 2200], ["Library opening hours extended", "图书馆延长开放时间", "n", 900],
      ["Repairing instead of replacing", "修理而非替换", "f", 3800], ["Starter guide to home composting", "家庭堆肥入门", "g", 2900], ["New ferry timetable", "新版轮渡时刻表", "n", 1300],
      ["Portraits of local makers", "本地手艺人群像", "f", 4600], ["Choosing a first telescope", "如何选购第一台望远镜", "g", 2400], ["Riverside park reopens", "滨江公园重新开放", "n", 1100]],
    spend: [182000, 214000, 196000, 238000, 221000, 264000, 247000, 233000, 281000, null, 302000, 276000],
    target: [220000, 220000, 220000, 240000, 240000, 240000, 260000, 260000, 260000, 280000, 280000, 280000],
    tasks: [["Issue 48 sign-off", "第 48 期签发", "Issue", "刊期"], ["Photo shoot — makers", "拍摄 — 手艺人", "Production", "制作"],
      ["Editorial meeting", "选题会", "Meeting", "会议"], ["Style guide update", "更新写作规范", "Standards", "规范"],
      ["Newsletter send", "发送邮件简报", "Distribution", "分发"], ["Fact-check — seed bank", "事实核查 — 种子库", "Standards", "规范"],
      ["Holiday issue planning", "节日特刊策划", "Issue", "刊期"], ["Contributor payments", "支付作者稿费", "Finance", "财务"], ["Year in review draft", "年度回顾初稿", "Issue", "刊期"]],
    t: {
      nav: [["Overview", "总览"], ["Articles", "文章"], ["New article", "新建文章"], ["Editorial calendar", "编辑日历"], ["Audience", "读者分析"]],
      dashSub: ["December 2026 · all figures synthetic", "2026 年 12 月 · 全部为合成数据"], newAction: ["New article", "新建文章"],
      kpi1: ["Page views · December", "12 月浏览量"], delta: ["{p}% vs November", "较 11 月 {p}%"], kpi2: ["Awaiting review", "待审阅"],
      kpi3: ["Open tasks", "未完成任务"], kpi4: ["Annual goal · 2026", "2026 年度目标完成率"], kpi4Sub: ["of {v} annual goal", "年度目标 {v}"],
      periodsH: ["Page views by period", "分期浏览量"], periodsNote: ["Same periods, side by side", "同期横向对比"],
      perMonth: ["Month · Dec", "月 · 12 月"], perQuarter: ["Quarter · Q4 (Oct missing)", "季度 · 第四季度（缺 10 月）"], perYear: ["Year · 2026", "年 · 2026"],
      recentH: ["Recent articles", "最近文章"], upcomingH: ["Upcoming", "即将到来"], chartH: ["Monthly page views vs goal", "月度浏览量与目标"],
      s1: ["Page views", "浏览量"], s0: ["Goal", "目标"],
      listTitle: ["Articles", "文章"], listSub: ["Search, filter, sort and review articles", "搜索、筛选、排序并审阅文章"],
      searchLabel: ["Search articles", "搜索文章"], searchPh: ["Search ID, headline or author", "搜索编号、标题或作者"],
      cols: [["ID", "编号"], ["Headline", "标题"], ["Author", "作者"], ["Date", "日期"], ["Status", "状态"], ["Images", "配图"], ["Views", "浏览量"]],
      caption: ["Articles, {n} results", "文章，共 {n} 条"], empty: ["No articles match", "没有匹配的文章"],
      batch: ["Approve in review", "通过审阅"], batchDone: ["Articles in review approved", "已通过所选文章"],
      formTitle: ["New article", "新建文章"], formSub: ["An editor reviews every article before it is scheduled", "每篇文章都由编辑审阅后排期"],
      fItem: ["Format", "体裁"], fItemHint: ["Expected views come from similar articles", "预计浏览量参考同类文章"], fChoose: ["Choose a format", "请选择体裁"],
      fQty: ["Images", "配图数量"], fQtyHint: ["Whole number, 1 to 500", "1 到 500 的整数"], fDate: ["Publish by", "发布日期"],
      fUrg: ["Placement", "版位"], urg: [["Standard", "普通"], ["Front page", "头版"]],
      fOpt: ["Source notes", "信息来源"], fOptHint: ["Visible to editors only", "仅编辑可见"],
      fNote: ["Summary", "摘要"], fNoteHint: ["Two sentences readers will see first", "读者最先看到的两句话"],
      eQty: ["Enter the number of images", "请输入配图数量"], eQtyRange: ["Images must be a whole number from 1 to 500", "配图数量必须是 1 到 500 的整数"],
      eDate: ["Enter a publish date", "请输入发布日期"], eDatePast: ["Publish date must be today or later", "发布日期不能早于今天"],
      eNote: ["Enter a summary", "请填写摘要"],
      asideH: ["Before you submit", "提交前请注意"], aside: [["Expected views are an estimate, not a target.", "预计浏览量只是估计，不是考核目标。"],
        ["Fields marked “(optional)” can be left blank.", "标注“选填”的字段可以留空。"], ["You will review the article before it is sent.", "提交前你会再核对一次。"]],
      reviewH: ["Check your article", "核对文章"], unit: ["Expected views per image", "每张配图预计浏览量"], snapshot: [" (estimate)", "（估算）"], total: ["Expected views", "预计浏览量"],
      optGiven: ["Provided", "已填写"], optNone: ["Not provided", "未填写"],
      submit: ["Submit for review", "提交审阅"], submitted: ["Article {id} submitted for review", "文章 {id} 已提交审阅"],
      schedSub: ["Editorial calendar and production", "编辑日历与制作安排"],
      anTitle: ["Audience analytics", "读者分析"], anSub: ["2026 · page views · synthetic", "2026 · 浏览量 · 合成数据"],
      anChart: ["Page views vs goal by month", "按月浏览量与目标"], anTrend: ["Readership trend", "阅读趋势"], anTrendNote: ["October not reported", "10 月未上报"],
      anCat: ["Views by section", "按栏目统计浏览量"], anCatNote: ["Current list", "当前列表"], anCaption: ["Monthly page views and goal, 2026", "2026 年月度浏览量与目标"],
      barAria: ["Bar chart of monthly page views against goal, 2026", "2026 年月度浏览量与目标柱状图"],
      lineAria: ["Line chart of monthly page views, 2026; October missing", "2026 年月度浏览量折线图，缺 10 月"]
    }
  };

  var UNITS = {money: ["", ""], hours: [" h", " 小时"], credits: [" cr", " 点"], views: ["", " 次"]};
  var IDS = Object.keys(S), LANGS = ["en", "zh"];
  var q = new URLSearchParams(location.search), cfg = window.ADE_SITE || {};
  var pick = function (v, list, d) { return list.indexOf(v) >= 0 ? v : d; };
  var sid = pick(q.get("scenario"), IDS, pick(cfg.scenario, IDS, "procurement"));
  var lang = pick(q.get("lang"), LANGS, pick(cfg.lang, LANGS, "en"));
  var sc = S[sid], li = lang === "zh" ? 1 : 0;
  function tx(pair) { return Array.isArray(pair) && pair.length === 2 && typeof pair[0] === "string" ? pair[li] : pair; }
  function deep(o) {
    if (Array.isArray(o)) return o.length === 2 && typeof o[0] === "string" && typeof o[1] === "string" ? o[li] : o.map(deep);
    if (o && typeof o === "object") { var r = {}; Object.keys(o).forEach(function (k) { r[k] = deep(o[k]); }); return r; }
    return o;
  }
  var T = deep(sc.t);
  Object.keys(UI).forEach(function (k) { T[k] = k === "dow" ? UI.dow[li] : UI[k][li]; });
  T.brand = tx(sc.brand); T.brandSub = tx(sc.brandSub); T.user = tx(sc.user); T.scenarioLabel = tx(sc.label);
  T.status = {}; Object.keys(sc.status).forEach(function (k) { T.status[k] = sc.status[k][li]; });
  T.fmt = function (s, v) { return String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && k in v ? v[k] : m; }); };

  var people = PEOPLE[lang], items = sc.catalog.map(function (c) { return [c[li], sc.cat[c[2]][li], c[3]]; });
  var statuses = ["pending", "approved", "ordered", "received", "rejected"], orders = [];
  var dp = sc.measure === "money" ? 100 : 1;
  for (var i = 0; i < 26; i++) {
    var it = items[(i * 5) % items.length], qty = 1 + ((i * 7) % 6);
    orders.push({
      id: sc.idPrefix + String(sc.idStart + i), item: it[0], category: it[1], requester: people[(i * 3) % people.length],
      qty: qty, unitPrice: it[2], total: Math.round(it[2] * qty * dp) / dp,
      status: statuses[(i * 11) % statuses.length],
      date: i < 20 ? "2026-" + (i < 10 ? "10" : "11") + "-" + String(1 + ((i * 9) % 28)).padStart(2, "0") : "2026-12-0" + (1 + (i % 5))
    });
  }
  var tasks = sc.tasks.map(function (t, n) {
    var d = TASK_DATES[n];
    return {id: "T-" + (n + 1), title: t[li], date: d[0], time: d[1], owner: people[d[2]], tag: t[2 + li], done: d[3]};
  });
  var fmt2 = new Intl.NumberFormat("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  var fmt0 = new Intl.NumberFormat("en-US", {maximumFractionDigits: 1});
  window.ADE_T = T;
  window.ADE_DATA = {orders: orders, spend: sc.spend.slice(), budget: sc.target.slice(), months: MONTHS[lang], tasks: tasks, people: people,
                     items: items, today: "2026-12-05", currency: "CNY", scenario: sid, lang: lang, measure: sc.measure, idPrefix: sc.idPrefix,
                     idStart: sc.idStart, better: sc.better, scenarios: IDS.map(function (k) { return {id: k, label: S[k].label}; }),
                     value: function (v) { return sc.measure === "money" ? "¥" + fmt2.format(v) : fmt0.format(v) + UNITS[sc.measure][li]; }};
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
})();
