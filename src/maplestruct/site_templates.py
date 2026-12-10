"""Starting points for the site builder (Phase 08.2): defaults for new elements, section templates, page templates and the
small sample tables they use. Text is written in both languages ({"zh": …, "en": …}); one is picked when a template is
used. Templates are only starting points: once inserted, everything is ordinary, editable content. All data is synthetic.

D-111: a page template may suggest `roles` (who sees the page); they are applied only when the site has those roles.
DEFAULT_ROLES are the usual pair offered by the builder: administrator and employee (sample users from the sample data).
"""


def Z(zh, en):
    return {"zh": zh, "en": en}


DEFAULT_ROLES = [{"id": "admin", "name": {"zh": "管理员", "en": "Administrator"}, "user": {"zh": "王芳", "en": "B. Okafor"}},
                 {"id": "employee", "name": {"zh": "员工", "en": "Employee"}, "user": {"zh": "李明", "en": "A. Rivera"}}]
# Common account types offered by the roles dialog; designers add any custom role as well.
ROLE_PRESETS = [{"id": "admin", "name": Z("管理员", "Administrator")}, {"id": "manager", "name": Z("经理", "Manager")},
                {"id": "employee", "name": Z("员工", "Employee")}, {"id": "researcher", "name": Z("研究员", "Researcher")},
                {"id": "agent-operator", "name": Z("Agent 运维", "Agent operator")}, {"id": "viewer", "name": Z("只读访客", "Viewer")}]

BLOCK_DEFAULTS = {
    "header": {"title": Z("页面标题", "Page title"), "subtitle": Z("一句话说明这个页面的用途", "One line about what this page is for"), "actions": []},
    "heading": {"text": Z("标题", "Heading"), "level": "h2", "align": "left", "color": ""},
    "text": {"text": Z("双击这里编辑文字。", "Double-click here to edit this text."), "size": "md", "weight": "regular", "align": "left", "color": "", "list": "none"},
    "kpi": {"label": Z("指标名称", "Metric"), "value": "128", "note": Z("较上月 +12%", "+12% vs last month"), "trend": "up", "tone": "good"},
    "summary": {"title": Z("数据摘要", "Summary"), "note": "",
                "items": [{"label": Z("本月", "This month"), "value": "24"}, {"label": Z("本季度", "This quarter"), "value": "71"},
                          {"label": Z("全年", "This year"), "value": "286"}]},
    "list": {"title": Z("列表", "List"), "linkLabel": "",
             "items": [{"title": Z("第一项", "First item"), "meta": Z("补充说明", "Details")},
                       {"title": Z("第二项", "Second item"), "meta": Z("补充说明", "Details")},
                       {"title": Z("第三项", "Third item"), "meta": Z("补充说明", "Details")}]},
    "table": {"title": "", "source": "sample-records",
              "columns": [{"key": "id", "emphasis": True}, {"key": "title"}, {"key": "owner"}, {"key": "date"}, {"key": "status"}, {"key": "amount"}],
              "search": True, "searchPlaceholder": Z("搜索编号、名称或负责人", "Search ID, name or owner"), "filter": True, "pageSize": 8,
              "selectable": False, "emptyText": Z("暂无记录", "No records yet")},  # shown when nothing is stored; a search without results says so itself
    "chart": {"title": Z("按月统计", "By month"), "note": "", "kind": "bar", "source": "sample-monthly", "x": "month", "y": "value", "target": "target",
              "agg": "none", "legend": True, "dataTable": False},
    "form": {"title": "", "fields": [
        {"id": "name", "label": Z("姓名", "Name"), "type": "text", "required": True, "w": 6},
        {"id": "date", "label": Z("日期", "Date"), "type": "date", "required": True, "w": 6},
        {"id": "note", "label": Z("说明", "Notes"), "type": "textarea", "required": False, "w": 12}],
        "submitLabel": Z("提交", "Submit"), "cancelLabel": "", "successText": Z("已提交（原型：数据只保存在本机）", "Submitted (prototype: data stays on this computer)"),
        "review": False},
    "button": {"label": Z("按钮", "Button"), "style": "primary", "icon": "", "align": "left", "full": False},
    "calendar": {"title": "", "source": "sample-events", "month": "2026-12"},
    "tasks": {"title": Z("任务", "Tasks"), "source": "sample-events"},
    "image": {"src": "", "alt": "", "fit": "cover", "caption": "", "rounded": True},
    "icon": {"name": "star", "size": 40, "color": "accent", "label": "", "align": "center"},
    "card": {"title": Z("卡片标题", "Card title"), "text": Z("卡片内容。双击编辑。", "Card text. Double-click to edit."), "list": "none", "image": "", "tone": "default"},
    "tabs": {"tabs": [{"label": Z("概览", "Overview"), "text": Z("第一个标签页的内容。", "Content of the first tab.")},
                      {"label": Z("详情", "Details"), "text": Z("第二个标签页的内容。", "Content of the second tab.")}]},
    "notice": {"title": Z("公告", "Notice"), "text": Z("在这里写公告内容。", "Write the announcement here."), "tone": "info", "date": ""},
    "divider": {"style": "line"},
}
# Sample tables an element needs when it is inserted into a site that has none of its own yet.
NEEDS = {"table": "sample-records", "chart": "sample-monthly", "calendar": "sample-events", "tasks": "sample-events"}

_MONTHS = (["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"],
           ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
_PEOPLE = (["李明", "王芳", "陈静", "赵磊", "刘洋", "周婷"], ["A. Rivera", "B. Okafor", "C. Lindqvist", "D. Tanaka", "E. Moreau", "F. Haddad"])
_THINGS = (["离心机使用", "共聚焦显微镜", "PCR 仪预约", "流式细胞仪", "超低温冰箱", "凝胶成像", "通风橱", "测序文库"],
           ["Centrifuge session", "Confocal microscope", "PCR cycler booking", "Flow cytometer", "−80 °C freezer", "Gel imager", "Fume hood", "Sequencing library"])
_ST = ["pending", "approved", "received", "approved", "rejected", "pending"]

SAMPLE_TABLES = {
    "sample-records": {
        "name": Z("示例记录", "Sample records"),
        "columns": [{"key": "id", "label": Z("编号", "ID"), "type": "text"}, {"key": "title", "label": Z("名称", "Name"), "type": "text"},
                    {"key": "owner", "label": Z("负责人", "Owner"), "type": "text"}, {"key": "date", "label": Z("日期", "Date"), "type": "date"},
                    {"key": "status", "label": Z("状态", "Status"), "type": "status"}, {"key": "amount", "label": Z("数量", "Amount"), "type": "number"}],
        "statuses": [{"key": "pending", "label": Z("待处理", "Pending"), "tone": "pending"}, {"key": "approved", "label": Z("已批准", "Approved"), "tone": "approved"},
                     {"key": "received", "label": Z("已完成", "Done"), "tone": "received"}, {"key": "rejected", "label": Z("已驳回", "Rejected"), "tone": "rejected"}],
        "rows": [{"id": f"R-{101 + i}", "title": Z(_THINGS[0][i % 8], _THINGS[1][i % 8]), "owner": Z(_PEOPLE[0][(i * 5) % 6], _PEOPLE[1][(i * 5) % 6]),
                  "date": f"2026-12-{1 + (i * 3) % 27:02d}", "status": _ST[i % 6], "amount": 1 + (i * 7) % 9} for i in range(14)],
    },
    "sample-monthly": {
        "name": Z("示例月度数据", "Sample monthly figures"),
        "columns": [{"key": "month", "label": Z("月份", "Month"), "type": "text"}, {"key": "value", "label": Z("数值", "Value"), "type": "number"},
                    {"key": "target", "label": Z("目标", "Target"), "type": "number"}],
        "rows": [{"month": Z(_MONTHS[0][i], _MONTHS[1][i]), "value": v, "target": t}
                 for i, (v, t) in enumerate(zip([42, 51, 47, 58, 61, 55, 66, 63, 70, 74, 69, 78], [50, 50, 50, 55, 55, 55, 60, 60, 60, 65, 65, 65]))],
    },
    "sample-events": {
        "name": Z("示例日程", "Sample schedule"),
        "columns": [{"key": "date", "label": Z("日期", "Date"), "type": "date"}, {"key": "time", "label": Z("时间", "Time"), "type": "time"},
                    {"key": "title", "label": Z("事项", "Event"), "type": "text"}, {"key": "owner", "label": Z("负责人", "Owner"), "type": "text"},
                    {"key": "tag", "label": Z("类别", "Category"), "type": "text"}, {"key": "done", "label": Z("已完成", "Done"), "type": "bool"}],
        "rows": [{"date": d, "time": t, "title": Z(a, b), "owner": Z(_PEOPLE[0][o], _PEOPLE[1][o]), "tag": Z(c, e), "done": dn}
                 for d, t, a, b, o, c, e, dn in [
                     ("2026-12-02", "09:30", "组会", "Lab meeting", 0, "会议", "Meeting", True),
                     ("2026-12-04", "14:00", "设备保养", "Equipment service", 3, "设备", "Equipment", False),
                     ("2026-12-08", "10:00", "安全培训", "Safety training", 1, "培训", "Training", False),
                     ("2026-12-10", "15:00", "样品交接", "Sample hand-over", 4, "实验", "Lab work", False),
                     ("2026-12-15", "13:00", "季度盘点", "Quarterly inventory", 2, "库存", "Inventory", False),
                     ("2026-12-18", "11:00", "文献讨论", "Journal club", 5, "会议", "Meeting", False),
                     ("2026-12-22", "10:30", "年终总结", "Year-end review", 0, "会议", "Meeting", False)]],
    },
}


# Attendance and leave (D-109): synthetic people and dates; statuses list the default for new records first.
_DEPT = {"李明": ("研发部", "R&D"), "王芳": ("实验室", "Lab"), "陈静": ("行政部", "Admin"), "赵磊": ("实验室", "Lab"), "刘洋": ("财务部", "Finance"), "周婷": ("研发部", "R&D")}
_EN = dict(zip(_PEOPLE[0], _PEOPLE[1]))


def _hours(a, b):
    if not a or not b:
        return None
    m = (int(b[:2]) * 60 + int(b[3:])) - (int(a[:2]) * 60 + int(a[3:])) - 60  # one hour lunch break
    return round(m / 60, 1)


SAMPLE_TABLES["sample-attendance"] = {
    "name": Z("考勤记录", "Attendance records"),
    "columns": [{"key": "date", "label": Z("日期", "Date"), "type": "date"}, {"key": "person", "label": Z("姓名", "Name"), "type": "text"},
                {"key": "dept", "label": Z("部门", "Team"), "type": "text"}, {"key": "clockIn", "label": Z("上班打卡", "Clock in"), "type": "time"},
                {"key": "clockOut", "label": Z("下班打卡", "Clock out"), "type": "time"}, {"key": "hours", "label": Z("工时（小时）", "Hours"), "type": "number"},
                {"key": "status", "label": Z("状态", "Status"), "type": "status"}],
    "statuses": [{"key": "normal", "label": Z("正常", "On time"), "tone": "approved"}, {"key": "late", "label": Z("迟到", "Late"), "tone": "pending"},
                 {"key": "early", "label": Z("早退", "Left early"), "tone": "pending"}, {"key": "missing", "label": Z("缺卡", "Missed punch"), "tone": "rejected"},
                 {"key": "leave", "label": Z("请假", "On leave"), "tone": "neutral"}],
    "rows": [{"date": d, "person": Z(n, _EN[n]), "dept": Z(*_DEPT[n]), "clockIn": a, "clockOut": b, "hours": _hours(a, b), "status": st}
             for d, n, a, b, st in [
                 ("2026-12-08", "李明", "08:56", "", "normal"), ("2026-12-08", "王芳", "08:49", "", "normal"), ("2026-12-08", "陈静", "09:07", "", "late"),
                 ("2026-12-07", "李明", "08:58", "18:12", "normal"), ("2026-12-07", "王芳", "08:51", "17:20", "early"), ("2026-12-07", "陈静", "08:47", "18:03", "normal"),
                 ("2026-12-04", "李明", "", "", "leave"), ("2026-12-04", "王芳", "08:55", "18:30", "normal"), ("2026-12-04", "陈静", "08:59", "18:01", "normal"),
                 ("2026-12-03", "李明", "08:52", "18:40", "normal"), ("2026-12-03", "王芳", "08:57", "18:05", "normal"), ("2026-12-03", "陈静", "08:50", "", "missing"),
                 ("2026-12-02", "李明", "08:54", "19:10", "normal"), ("2026-12-02", "王芳", "09:12", "18:20", "late"), ("2026-12-02", "陈静", "08:46", "18:00", "normal"),
                 ("2026-12-01", "李明", "08:57", "18:06", "normal"), ("2026-12-01", "王芳", "08:53", "18:02", "normal"), ("2026-12-01", "陈静", "08:58", "18:15", "normal")]],
}
# the signed-in person's own records (the demo user is 李明 / A. Rivera) for the clock-in page
SAMPLE_TABLES["sample-my-attendance"] = {**SAMPLE_TABLES["sample-attendance"], "name": Z("我的打卡记录", "My attendance"),
                                         "rows": [r for r in SAMPLE_TABLES["sample-attendance"]["rows"] if r["person"]["zh"] == "李明"]}
SAMPLE_TABLES["sample-leave"] = {
    "name": Z("请假记录", "Leave requests"),
    "columns": [{"key": "id", "label": Z("单号", "No."), "type": "text"}, {"key": "person", "label": Z("申请人", "Applicant"), "type": "text"},
                {"key": "type", "label": Z("类型", "Type"), "type": "text"}, {"key": "start", "label": Z("开始", "From"), "type": "date"},
                {"key": "end", "label": Z("结束", "To"), "type": "date"}, {"key": "days", "label": Z("天数", "Days"), "type": "number"},
                {"key": "reason", "label": Z("事由", "Reason"), "type": "text"}, {"key": "status", "label": Z("状态", "Status"), "type": "status"}],
    "statuses": [{"key": "pending", "label": Z("待审批", "Waiting"), "tone": "pending"}, {"key": "approved", "label": Z("已批准", "Approved"), "tone": "approved"},
                 {"key": "rejected", "label": Z("已驳回", "Declined"), "tone": "rejected"}, {"key": "withdrawn", "label": Z("已撤回", "Withdrawn"), "tone": "neutral"}],
    "rows": [{"id": i, "person": Z(n, _EN[n]), "type": Z(*t), "start": a, "end": b, "days": dd, "reason": Z(*r), "status": st}
             for i, n, t, a, b, dd, r, st in [
                 ("L-208", "刘洋", ("年假", "Annual leave"), "2026-12-21", "2026-12-25", 5, ("年底回家探亲", "Visiting family at year end"), "pending"),
                 ("L-207", "赵磊", ("调休", "Time off in lieu"), "2026-12-11", "2026-12-11", 1, ("周末加班调休", "Weekend overtime"), "pending"),
                 ("L-206", "陈静", ("事假", "Personal leave"), "2026-12-10", "2026-12-10", 0.5, ("办理证件", "Paperwork appointment"), "pending"),
                 ("L-205", "李明", ("年假", "Annual leave"), "2026-12-04", "2026-12-04", 1, ("家中有事", "Family matter"), "approved"),
                 ("L-204", "王芳", ("病假", "Sick leave"), "2026-11-27", "2026-11-28", 2, ("感冒发烧", "Flu"), "approved"),
                 ("L-203", "周婷", ("事假", "Personal leave"), "2026-11-18", "2026-11-18", 1, ("搬家", "Moving house"), "rejected"),
                 ("L-202", "李明", ("病假", "Sick leave"), "2026-11-09", "2026-11-09", 1, ("看牙", "Dentist"), "approved"),
                 ("L-201", "王芳", ("调休", "Time off in lieu"), "2026-11-02", "2026-11-02", 0.5, ("项目加班调休", "Project overtime"), "withdrawn")]],
}


def _b(type_, at, props=None, name=None):
    out = {"type": type_, "at": at}
    if props:
        out["props"] = props
    if name:
        out["name"] = name
    return out


SECTIONS = {
    "blank": {"name": Z("空白板块", "Blank section"), "icon": "page", "kind": "basic", "blocks": [], "minH": 14},
    "page-header": {"name": Z("页面标题", "Page header"), "icon": "header", "kind": "basic", "blocks": [_b("header", [0, 0, 24, 8])]},
    "kpis": {"name": Z("统计卡片组", "Key figures"), "icon": "kpi", "kind": "admin", "blocks": [
        _b("kpi", [0, 0, 6, 14], {"label": Z("本月新增", "New this month"), "value": "48", "note": Z("较上月 +9%", "+9% vs last month"), "trend": "up", "tone": "good"}, Z("指标 1", "Figure 1")),
        _b("kpi", [6, 0, 6, 14], {"label": Z("待处理", "Waiting"), "value": "12", "note": Z("需要今天处理 3 项", "3 due today"), "trend": "none", "tone": "neutral"}, Z("指标 2", "Figure 2")),
        _b("kpi", [12, 0, 6, 14], {"label": Z("已完成", "Completed"), "value": "214", "note": Z("全年累计", "This year"), "trend": "none", "tone": "neutral"}, Z("指标 3", "Figure 3")),
        _b("kpi", [18, 0, 6, 14], {"label": Z("完成率", "Completion"), "value": "86%", "note": Z("目标 90%", "Target 90%"), "trend": "down", "tone": "bad"}, Z("指标 4", "Figure 4"))]},
    "table": {"name": Z("筛选 + 表格", "Filter + table"), "icon": "table", "kind": "admin", "tables": ["sample-records"],
              "blocks": [_b("table", [0, 0, 24, 60])]},
    "form-aside": {"name": Z("表单 + 说明", "Form + notes"), "icon": "form", "kind": "admin", "blocks": [
        _b("form", [0, 0, 16, 60]),
        _b("card", [16, 0, 8, 22], {"title": Z("填写说明", "Before you submit"), "tone": "note", "list": "bullet",
                                     "text": Z("带 * 的字段必须填写。\n提交后可以在列表里查看进度。", "Fields marked * are required.\nYou can follow the request in the list afterwards.")})]},
    "notice": {"name": Z("公告栏", "Notice"), "icon": "megaphone", "kind": "admin", "blocks": [
        _b("notice", [0, 0, 24, 12], {"title": Z("公告", "Notice"), "text": Z("12 月 20 日起，大型仪器需要提前 2 天预约。", "From 20 December, large instruments must be booked 2 days ahead."),
                                       "tone": "info", "date": "2026-12-08"})]},
    "charts": {"name": Z("图表组", "Charts"), "icon": "chart", "kind": "admin", "tables": ["sample-monthly", "sample-records"], "blocks": [
        _b("chart", [0, 0, 16, 40], {"title": Z("按月统计", "By month")}),
        _b("chart", [16, 0, 8, 40], {"title": Z("按状态", "By status"), "kind": "donut", "source": "sample-records", "x": "", "y": "", "target": "",
                                      "by": "status", "agg": "count", "legend": True})]},
    "schedule": {"name": Z("日程", "Schedule"), "icon": "calendar", "kind": "admin", "tables": ["sample-events"], "blocks": [
        _b("calendar", [0, 0, 16, 56]), _b("tasks", [16, 0, 8, 56])]},
    "text-image": {"name": Z("两栏图文", "Text + image"), "icon": "image", "kind": "web", "blocks": [
        _b("heading", [0, 0, 12, 5], {"text": Z("我们做什么", "What we do")}),
        _b("text", [0, 6, 12, 16], {"text": Z("用两三句话介绍你的团队或项目。\n双击即可编辑，右侧可以换成你自己的图片。",
                                              "Introduce your team or project in two or three sentences.\nDouble-click to edit; replace the picture on the right with your own.")}),
        _b("image", [12, 0, 12, 30], {"alt": Z("示意图片", "Illustration")})]},
    "hero": {"name": Z("大标题区", "Hero"), "icon": "star", "kind": "web", "pad": "l", "bg": "subtle", "blocks": [
        _b("heading", [0, 2, 14, 8], {"text": Z("欢迎来到我们的实验室", "Welcome to our lab"), "level": "h1"}),
        _b("text", [0, 11, 14, 8], {"text": Z("我们研究细胞如何感知环境，并开发新的成像方法。", "We study how cells sense their environment and build new imaging methods."), "size": "lg"}),
        _b("button", [0, 21, 5, 5], {"label": Z("了解更多", "Learn more"), "style": "primary", "icon": "right"}),
        _b("image", [14, 0, 10, 30], {"alt": Z("实验室照片", "Photo of the lab")})]},
    "members": {"name": Z("成员卡片", "Team members"), "icon": "users", "kind": "web", "blocks": [
        _b("heading", [0, 0, 24, 5], {"text": Z("团队成员", "Our team")})] + [
        _b("card", [6 * i, 6, 6, 30], {"title": Z(n, e), "text": Z(r, s), "image": "", "alt": Z(n + " 的照片", "Photo of " + e)}, Z(f"成员 {i + 1}", f"Member {i + 1}"))
        for i, (n, e, r, s) in enumerate([("李明", "A. Rivera", "课题负责人", "Principal investigator"), ("王芳", "B. Okafor", "博士后", "Postdoctoral fellow"),
                                          ("陈静", "C. Lindqvist", "博士研究生", "PhD student"), ("赵磊", "D. Tanaka", "实验员", "Lab technician")])]},
    "news": {"name": Z("新闻列表", "News"), "icon": "megaphone", "kind": "web", "blocks": [
        _b("list", [0, 0, 24, 30], {"title": Z("最新动态", "Latest news"), "items": [
            {"title": Z("论文被期刊接收", "Paper accepted"), "meta": Z("细胞成像新方法", "A new cell imaging method"), "date": "2026-12-03"},
            {"title": Z("新成员加入", "New member joins"), "meta": Z("欢迎陈静", "Welcome C. Lindqvist"), "date": "2026-11-20"},
            {"title": Z("开放日活动", "Open day"), "meta": Z("12 月 15 日下午", "15 December, afternoon"), "date": "2026-11-12"}]})]},
    "contact": {"name": Z("联系我们", "Contact"), "icon": "mail", "kind": "web", "blocks": [
        _b("card", [0, 0, 10, 22], {"title": Z("联系方式", "Contact details"), "list": "none",
                                     "text": Z("地址：生命科学楼 3 层 301\n邮箱：lab@example.org\n电话：010-0000 0000", "Address: Life Sciences Building, room 301\nEmail: lab@example.org\nPhone: +00 000 000 000")}),
        _b("form", [10, 0, 14, 50], {"fields": [
            {"id": "name", "label": Z("姓名", "Name"), "type": "text", "required": True, "w": 6},
            {"id": "email", "label": Z("邮箱", "Email"), "type": "text", "required": True, "w": 6},
            {"id": "message", "label": Z("留言", "Message"), "type": "textarea", "required": True, "w": 12}],
            "submitLabel": Z("发送", "Send"), "successText": Z("已发送（原型：不会真的发出）", "Sent (prototype: nothing is actually sent)")})]},
    "divider": {"name": Z("分隔线", "Divider"), "icon": "minus", "kind": "basic", "blocks": [_b("divider", [0, 0, 24, 3])]},
    # ---- attendance and leave (D-109)
    "clock-in": {"name": Z("打卡", "Clock in"), "icon": "clock", "kind": "hr", "blocks": [
        _b("card", [0, 0, 10, 31], {"title": Z("今天 · 12 月 8 日 周二", "Today · Tue 8 Dec"), "tone": "accent", "list": "none",
                                     "text": Z("上班时间 09:00 – 18:00\n上班：08:56 已打卡\n下班：还没有打卡\n打卡地点：研发楼 3 层", "Working hours 09:00 – 18:00\nClock in: 08:56 ✓\nClock out: not yet\nLocation: R&D building, floor 3")},
           Z("今日打卡", "Today")),
        _b("button", [10, 0, 7, 6], {"label": Z("上班打卡", "Clock in"), "style": "primary", "icon": "clock", "full": True,
                                      "message": Z("上班打卡成功：08:56（原型：不会真的记录时间）", "Clocked in at 08:56 (prototype: nothing is recorded)")}, Z("上班打卡", "Clock in")),
        _b("button", [17, 0, 7, 6], {"label": Z("下班打卡", "Clock out"), "style": "secondary", "icon": "check", "full": True,
                                      "message": Z("下班打卡成功：18:05（原型：不会真的记录时间）", "Clocked out at 18:05 (prototype: nothing is recorded)")}, Z("下班打卡", "Clock out")),
        _b("kpi", [10, 8, 7, 11], {"label": Z("本月出勤", "Days worked"), "value": Z("5 天", "5 days"), "note": Z("应出勤 6 天", "6 working days so far"), "trend": "none", "tone": "neutral"}),
        _b("kpi", [17, 8, 7, 11], {"label": Z("迟到", "Late"), "value": Z("0 次", "0"), "note": Z("本月", "This month"), "trend": "none", "tone": "good"}),
        _b("kpi", [10, 20, 7, 11], {"label": Z("缺卡", "Missed punches"), "value": Z("0 次", "0"), "note": Z("每月可补卡 2 次", "2 corrections a month"), "trend": "none", "tone": "neutral"}),
        _b("kpi", [17, 20, 7, 11], {"label": Z("加班", "Overtime"), "value": Z("2.5 小时", "2.5 h"), "note": Z("可申请调休", "Can be taken as time off"), "trend": "none", "tone": "neutral"})]},
    "attendance-mine": {"name": Z("我的打卡记录", "My attendance"), "icon": "table", "kind": "hr", "tables": ["sample-my-attendance"], "blocks": [
        _b("table", [0, 0, 24, 50], {"title": Z("我的打卡记录", "My attendance"), "source": "sample-my-attendance",
                                      "columns": [{"key": "date", "emphasis": True}, {"key": "clockIn"}, {"key": "clockOut"}, {"key": "hours"}, {"key": "status"}],
                                      "search": False, "pageSize": 8, "emptyText": Z("没有打卡记录", "No records")})]},
    "attendance-table": {"name": Z("打卡记录", "Attendance records"), "icon": "table", "kind": "hr", "tables": ["sample-attendance"], "blocks": [
        _b("table", [0, 0, 24, 60], {"title": Z("打卡记录", "Attendance records"), "source": "sample-attendance",
                                      "columns": [{"key": "date", "emphasis": True}, {"key": "person"}, {"key": "dept"}, {"key": "clockIn"}, {"key": "clockOut"},
                                                  {"key": "hours"}, {"key": "status"}],
                                      "searchPlaceholder": Z("搜索姓名或部门", "Search name or team"), "pageSize": 8, "emptyText": Z("没有打卡记录", "No records")})]},
    "attendance-kpis": {"name": Z("考勤概览", "Attendance overview"), "icon": "kpi", "kind": "hr", "blocks": [
        _b("kpi", [0, 0, 6, 14], {"label": Z("今日出勤", "In today"), "value": "3 / 3", "note": Z("出勤率 100%", "100% attendance"), "trend": "none", "tone": "good",
                                   "meter": 100}, Z("今日出勤", "In today")),
        _b("kpi", [6, 0, 6, 14], {"label": Z("今日迟到", "Late today"), "value": "1", "note": Z("陈静 09:07", "C. Lindqvist 09:07"), "trend": "none", "tone": "bad"}, Z("今日迟到", "Late today")),
        _b("kpi", [12, 0, 6, 14], {"label": Z("本月缺卡", "Missed punches"), "value": "1", "note": Z("待补卡 1 条", "1 correction pending"), "trend": "none", "tone": "neutral"}, Z("缺卡", "Missed")),
        _b("kpi", [18, 0, 6, 14], {"label": Z("本月请假", "Leave this month"), "value": Z("1 天", "1 day"), "note": Z("年假 1 天", "1 day annual leave"), "trend": "none", "tone": "neutral"}, Z("请假", "On leave"))]},
    "attendance-charts": {"name": Z("考勤图表", "Attendance charts"), "icon": "chart", "kind": "hr", "tables": ["sample-attendance"], "blocks": [
        _b("chart", [0, 0, 12, 32], {"title": Z("本月工时（按人）", "Hours this month (by person)"), "kind": "hbar", "source": "sample-attendance", "x": "person", "y": "hours",
                                      "target": "", "agg": "sum", "legend": False, "note": Z("已扣除午休 1 小时", "Minus a one-hour lunch break")}),
        _b("chart", [12, 0, 12, 32], {"title": Z("打卡状态（次数）", "Punch status (count)"), "kind": "hbar", "source": "sample-attendance", "x": "status", "y": "",
                                       "target": "", "by": "status", "agg": "count", "legend": False}),
        _b("summary", [0, 33, 24, 14], {"title": Z("本月汇总", "This month"), "note": Z("根据下方打卡记录计算", "From the records below"),
                                         "items": [{"label": Z("平均工时", "Average day"), "value": Z("8.3 小时", "8.3 h")}, {"label": Z("迟到", "Late"), "value": Z("2 次", "2")},
                                                   {"label": Z("早退", "Left early"), "value": Z("1 次", "1")}, {"label": Z("缺卡", "Missed punches"), "value": Z("1 次", "1")}]})]},
    "leave-balance": {"name": Z("假期余额", "Leave balance"), "icon": "calendar", "kind": "hr", "blocks": [
        _b("summary", [0, 0, 24, 14], {"title": Z("我的假期余额", "My leave balance"), "note": Z("按入职日期计算（示例数据）", "Based on start date (sample data)"),
                                        "items": [{"label": Z("年假剩余", "Annual leave left"), "value": Z("5 天", "5 days")},
                                                  {"label": Z("调休剩余", "Time off in lieu"), "value": Z("1.5 天", "1.5 days")},
                                                  {"label": Z("今年病假", "Sick leave this year"), "value": Z("3 天", "3 days")},
                                                  {"label": Z("今年已请假", "Leave taken this year"), "value": Z("9.5 天", "9.5 days")}]})]},
    "leave-form": {"name": Z("请假表单 + 规则", "Leave form + rules"), "icon": "form", "kind": "hr", "tables": ["sample-leave"], "blocks": [
        _b("form", [0, 0, 16, 56], {"title": Z("填写请假申请", "Request leave"), "target": "sample-leave", "review": True,
                                     "reviewTitle": Z("确认请假信息", "Check your request"), "confirmLabel": Z("确认提交", "Submit request"), "changeLabel": Z("返回修改", "Change"),
                                     "submitLabel": Z("下一步", "Next"), "successText": Z("已提交请假申请 {id}，等待审批", "Leave request {id} submitted for approval"),
                                     "fields": [
                                         {"id": "person", "label": Z("申请人", "Applicant"), "type": "text", "required": True, "w": 6},
                                         {"id": "type", "label": Z("请假类型", "Leave type"), "type": "select", "required": True, "w": 6,
                                          "options": [Z("年假", "Annual leave"), Z("事假", "Personal leave"), Z("病假", "Sick leave"), Z("调休", "Time off in lieu"),
                                                      Z("婚假", "Marriage leave"), Z("产假 / 陪产假", "Parental leave"), Z("丧假", "Bereavement leave")]},
                                         {"id": "start", "label": Z("开始日期", "From"), "type": "date", "required": True, "w": 4},
                                         {"id": "end", "label": Z("结束日期", "To"), "type": "date", "required": True, "w": 4},
                                         {"id": "days", "label": Z("天数", "Days"), "type": "number", "required": True, "min": 0.5, "max": 30, "w": 4,
                                          "placeholder": Z("可填半天，如 0.5", "e.g. 0.5")},
                                         {"id": "reason", "label": Z("请假事由", "Reason"), "type": "textarea", "required": True, "w": 12},
                                         {"id": "proof", "label": Z("证明材料（病假需要）", "Supporting document (sick leave)"), "type": "file", "required": False, "w": 12}]},
           Z("请假表单", "Leave form")),
        _b("card", [16, 0, 8, 34], {"title": Z("请假规则", "Leave rules"), "tone": "note", "list": "bullet",
                                     "text": Z("年假需提前 3 个工作日申请\n病假超过 1 天需上传证明\n3 天以上需部门负责人和人事审批\n审批结果会通知到你",
                                               "Annual leave: apply 3 working days ahead\nSick leave over 1 day needs a document\nOver 3 days: team lead and HR approve\nYou are told the result")})]},
    "leave-table": {"name": Z("请假记录", "Leave records"), "icon": "table", "kind": "hr", "tables": ["sample-leave"], "blocks": [
        _b("table", [0, 0, 24, 56], {"title": Z("请假记录", "Leave records"), "source": "sample-leave",
                                      "columns": [{"key": "id", "emphasis": True}, {"key": "person"}, {"key": "type"}, {"key": "start"}, {"key": "end"}, {"key": "days"},
                                                  {"key": "status"}],
                                      "searchPlaceholder": Z("搜索单号、申请人或类型", "Search number, applicant or type"), "pageSize": 6, "emptyText": Z("没有请假记录", "No leave requests"),
                                      "ownRows": "person"})]},
    "leave-kpis": {"name": Z("审批概览", "Approval overview"), "icon": "kpi", "kind": "hr", "blocks": [
        _b("kpi", [0, 0, 6, 14], {"label": Z("待我审批", "Waiting for me"), "value": "3", "note": Z("最早一条已等 2 天", "Oldest: 2 days"), "trend": "none", "tone": "bad"}, Z("待审批", "Waiting")),
        _b("kpi", [6, 0, 6, 14], {"label": Z("本月已批准", "Approved this month"), "value": "1", "note": Z("共 1 天", "1 day in all"), "trend": "none", "tone": "neutral"}, Z("已批准", "Approved")),
        _b("kpi", [12, 0, 6, 14], {"label": Z("即将请假", "Off soon"), "value": Z("3 人", "3"), "note": Z("12 月 10 日起，待审批", "From 10 Dec, waiting"), "trend": "none", "tone": "neutral"}, Z("即将请假", "Off soon")),
        _b("kpi", [18, 0, 6, 14], {"label": Z("平均审批用时", "Average approval time"), "value": Z("0.6 天", "0.6 days"), "note": Z("目标 1 天内", "Target: within 1 day"), "trend": "down", "tone": "good"},
           Z("审批用时", "Approval time"))]},
    "leave-approval": {"name": Z("请假审批表", "Leave approvals"), "icon": "check", "kind": "hr", "tables": ["sample-leave"], "blocks": [
        _b("table", [0, 0, 24, 60], {"title": Z("待我审批", "Waiting for my approval"), "source": "sample-leave",
                                      "columns": [{"key": "id", "emphasis": True}, {"key": "person"}, {"key": "type"}, {"key": "start"}, {"key": "end"}, {"key": "days"},
                                                  {"key": "reason"}, {"key": "status"}],
                                      "selectable": True, "batchLabel": Z("批准所选", "Approve selected"),
                                      "batchMessage": Z("已批准所选申请（原型：不会真的通知申请人）", "Selected requests approved (prototype: nobody is notified)"),
                                      "searchPlaceholder": Z("搜索申请人或类型", "Search applicant or type"), "pageSize": 8, "emptyText": Z("没有需要审批的申请", "Nothing to approve")})]},
}

PAGES = {
    "blank": {"name": Z("空白页", "Blank page"), "icon": "page", "kind": "basic", "sections": ["blank"]},
    "form": {"name": Z("表单页", "Form page"), "icon": "form", "kind": "admin", "sections": ["page-header", "form-aside"]},
    "list": {"name": Z("列表页", "List page"), "icon": "table", "kind": "admin", "sections": ["page-header", "table"]},
    "detail": {"name": Z("详情页", "Detail page"), "icon": "file", "kind": "admin", "sections": ["page-header", "detail"]},
    "dashboard": {"name": Z("仪表盘", "Dashboard"), "icon": "dashboard", "kind": "admin", "sections": ["page-header", "kpis", "charts"]},
    "calendar": {"name": Z("日历页", "Calendar page"), "icon": "calendar", "kind": "admin", "sections": ["page-header", "schedule"]},
    "analytics": {"name": Z("图表分析页", "Analytics page"), "icon": "chart", "kind": "admin", "sections": ["page-header", "charts", "table"]},
    "home": {"name": Z("网站首页", "Website home"), "icon": "home", "kind": "web", "sections": ["hero", "text-image", "news"]},
    "about": {"name": Z("介绍页", "About page"), "icon": "info", "kind": "web", "sections": ["page-header", "text-image"]},
    "members": {"name": Z("成员页", "Team page"), "icon": "users", "kind": "web", "sections": ["page-header", "members"]},
    "news": {"name": Z("新闻页", "News page"), "icon": "megaphone", "kind": "web", "sections": ["page-header", "news"]},
    "contact": {"name": Z("联系我们", "Contact page"), "icon": "mail", "kind": "web", "sections": ["page-header", "contact"]},
    # attendance and leave (D-109); `subtitle` fills the page header's subtitle
    "clock-in": {"name": Z("打卡", "Clock in"), "icon": "clock", "kind": "hr", "sections": ["page-header", "clock-in", "attendance-mine"],
                 "subtitle": Z("上班、下班打卡；迟到、早退和缺卡会自动标出", "Clock in and out; late, early and missed punches are flagged")},
    "attendance": {"name": Z("考勤统计", "Attendance overview"), "icon": "chart", "kind": "hr", "roles": ["admin"],
                   "sections": ["page-header", "attendance-kpis", "attendance-charts", "attendance-table"],
                   "subtitle": Z("全员出勤、迟到、缺卡和工时一览", "Attendance, lateness, missed punches and hours for everyone")},
    "leave-request": {"name": Z("请假申请", "Request leave"), "icon": "file", "kind": "hr", "sections": ["page-header", "leave-balance", "leave-form", "leave-table"],
                      "subtitle": Z("查看假期余额，提交请假，跟踪审批进度", "See your balance, request leave and follow the approval")},
    "leave-approval": {"name": Z("请假审批", "Leave approvals"), "icon": "check", "kind": "hr", "roles": ["admin"],
                       "sections": ["page-header", "leave-kpis", "leave-approval"],
                       "subtitle": Z("审批团队的请假申请", "Approve your team's leave requests")},
}

SECTIONS["detail"] = {"name": Z("详情", "Details"), "icon": "file", "kind": "admin", "blocks": [
    _b("summary", [0, 0, 24, 14], {"title": Z("基本信息", "Overview"), "items": [
        {"label": Z("编号", "ID"), "value": "R-104"}, {"label": Z("负责人", "Owner"), "value": Z("赵磊", "D. Tanaka")},
        {"label": Z("状态", "Status"), "value": Z("已批准", "Approved")}, {"label": Z("日期", "Date"), "value": "2026-12-10"}]}),
    _b("card", [0, 16, 16, 24], {"title": Z("说明", "Description"), "text": Z("在这里写这条记录的详细说明。", "Describe this record here.")}),
    _b("list", [16, 16, 8, 30], {"title": Z("处理记录", "History"), "items": [
        {"title": Z("已提交", "Submitted"), "meta": Z("李明 · 12-08 09:10", "A. Rivera · 12-08 09:10")},
        {"title": Z("已批准", "Approved"), "meta": Z("王芳 · 12-08 14:32", "B. Okafor · 12-08 14:32")}]})]}


# A management module is a table, a record form and one or more projections.
def _management_module(key, title, kind, columns, examples):
    fields = [{"key": k, "label": Z(zh, en), "type": "text"} for k, zh, en in columns]
    SAMPLE_TABLES[key] = {"name": title, "columns": fields,
                          "rows": [dict(zip((c["key"] for c in fields), row)) for row in examples]}
    inputs = [{"id": c["key"], "label": c["label"], "type": "text", "w": 6, "required": i == 0}
              for i, c in enumerate(fields)]
    SECTIONS[key] = {"name": title, "kind": kind, "icon": "table", "tables": [key], "blocks": [
        _b("table", [0, 0, 24, 30], {"title": title, "source": key, "editable": True, "search": True, "filter": False,
                                     "searchPlaceholder": Z("搜索记录", "Search records"),
                                     "columns": [{"key": c["key"]} for c in fields]}),
        _b("form", [0, 31, 24, 30], {"title": Z("新增记录", "Add record"), "target": key, "fields": inputs,
                                    "submitLabel": Z("保存", "Save"), "successText": Z("已添加记录", "Record added")})]}
    PAGES[key] = {"name": title, "kind": kind, "icon": "table", "sections": [key]}


_management_module("resources", Z("Agent 与资源登记", "Agent and resource registry"), "agent",
                   [("name", "资源名称", "Name"), ("kind", "类型", "Kind"), ("offers", "提供能力", "Provides"),
                    ("needs", "所需能力", "Requires"), ("protocol", "连接协议", "Protocol"), ("connection", "连接状态", "Connection"),
                    ("checkedAt", "状态时间", "Checked at")],
                   [("Research Agent (demo)", "agent", "", "search", "MCP", "notConnected", ""),
                    ("Index (demo)", "tool", "search", "", "MCP", "notConnected", ""),
                    ("Local model (demo)", "model", "chat", "", "HTTP", "notConnected", ""),
                    ("Review (demo)", "skill", "review", "", "file", "notConnected", ""),
                    ("Catalog (demo)", "mcp", "search", "", "MCP", "notConnected", "")])
# Connection status is reported by a connector or the simulator, never typed as "connected" by the designer.
SAMPLE_TABLES["resources"]["columns"][5]["type"] = "status"
SAMPLE_TABLES["resources"]["statuses"] = [
    {"key": "notConnected", "label": Z("未连接", "Not connected"), "tone": "neutral"},
    {"key": "simulated", "label": Z("模拟", "Simulated"), "tone": "pending"},
    {"key": "connected", "label": Z("已连接", "Connected"), "tone": "approved"},
    {"key": "error", "label": Z("连接错误", "Error"), "tone": "rejected"},
    {"key": "unknown", "label": Z("未知", "Unknown"), "tone": "neutral"}]
_res_form = SECTIONS["resources"]["blocks"][1]["props"]
_res_form["fields"] = [f for f in _res_form["fields"] if f["id"] not in ("connection", "checkedAt")]
_res_form["fields"][1].update(type="select", options=["agent", "model", "skill", "mcp", "tool"], required=True)
SECTIONS["resources"]["blocks"][0]["props"]["filter"] = True
_management_module("work-items", Z("任务队列", "Task queue"), "admin",
                   [("name", "任务", "Task"), ("owner", "执行人或 Agent", "Assignee"), ("state", "手动状态", "Manual status")],
                   [("Review (demo)", "Research Agent (demo)", "Planned")])
_management_module("projects", Z("项目", "Projects"), "admin",
                   [("name", "项目", "Project"), ("owner", "负责人", "Owner"), ("phase", "阶段", "Stage")], [])
_management_module("people", Z("人员登记", "People directory"), "admin",
                   [("name", "姓名", "Name"), ("team", "团队", "Team"), ("role", "岗位", "Role")], [])
# Suggested data permissions (site.fit_roles keeps only the account types a system has; none = no restriction).
for _key, _who in (("people", ["admin", "manager"]), ("resources", ["admin", "agent-operator"])):
    for _blk in SECTIONS[_key]["blocks"]:
        _blk["props"]["editRoles"] = list(_who)
BLOCK_DEFAULTS["matches"] = {"title": Z("资源能力匹配", "Capability matches"), "source": "resources"}
SECTIONS["matches"] = {"name": BLOCK_DEFAULTS["matches"]["title"], "kind": "agent", "icon": "layers",
                       "tables": ["resources"], "blocks": [_b("matches", [0, 0, 24, 22])]}
PAGES["resources"]["sections"].append("matches")

def _wf(nodes, edges):
    """nodes: (name, kind, assignee[, roles who may act]); edges: (from, to, label)."""
    return {"nodes": [dict(zip(("name", "kind", "assignee", "roles"), n)) for n in nodes],
            "edges": [dict(zip(("from", "to", "label"), e)) for e in edges]}


# A plain left-to-right flow with one two-way choice: the default for a new workflow element.
BLOCK_DEFAULTS["workflow"] = {"title": Z("工作流", "Workflow"), **_wf(
    [(Z("提交", "Submit"), "start", ""), (Z("处理", "Process"), "task", ""), (Z("审批", "Approve"), "approval", ""),
     (Z("完成", "Done"), "end", ""), (Z("退回", "Returned"), "end", "")],
    [(Z("提交", "Submit"), Z("处理", "Process"), ""), (Z("处理", "Process"), Z("审批", "Approve"), ""),
     (Z("审批", "Approve"), Z("完成", "Done"), Z("通过", "Approve")), (Z("审批", "Approve"), Z("退回", "Returned"), Z("驳回", "Reject"))])}
# Agent pipeline: parallel Agent steps joined by a merge, then a human approval with two outcomes.
SECTIONS["workflow"] = {"name": Z("Agent 工作流", "Agent workflow"), "kind": "agent", "icon": "layers",
                        "blocks": [_b("workflow", [0, 0, 24, 26], {"title": Z("Agent 工作流", "Agent workflow"), **_wf(
                            [(Z("接收任务", "Receive task"), "start", "", ["admin", "agent-operator"]), (Z("并行处理", "Split"), "parallel", ""),
                             ("Research Agent", "agent", "Research Agent (demo)", ["admin", "agent-operator"]),
                             ("Review skill", "agent", "Review (demo)", ["admin", "agent-operator"]),
                             (Z("汇总", "Merge"), "merge", ""), (Z("人工审核", "Human review"), "approval", "", ["admin", "manager"]),
                             (Z("发布", "Publish"), "end", ""), (Z("退回修改", "Send back"), "end", "")],
                            [(Z("接收任务", "Receive task"), Z("并行处理", "Split"), ""),
                             (Z("并行处理", "Split"), "Research Agent", Z("检索", "Search")),
                             (Z("并行处理", "Split"), "Review skill", Z("评审", "Review")),
                             ("Research Agent", Z("汇总", "Merge"), ""), ("Review skill", Z("汇总", "Merge"), ""),
                             (Z("汇总", "Merge"), Z("人工审核", "Human review"), ""),
                             (Z("人工审核", "Human review"), Z("发布", "Publish"), Z("通过", "Approve")),
                             (Z("人工审核", "Human review"), Z("退回修改", "Send back"), Z("驳回", "Reject"))])})]}
PAGES["resources"]["sections"].append("workflow")
# Human and Agent work in one flow: a person submits, an Agent drafts, a condition branches, a manager approves.
SECTIONS["workflow-hybrid"] = {"name": Z("人员与 Agent 协作流程", "People and Agent workflow"), "kind": "agent", "icon": "layers",
                               "blocks": [_b("workflow", [0, 0, 24, 26], {"title": Z("人员与 Agent 协作流程", "People and Agent workflow"), **_wf(
                                   [(Z("研究员提交", "Researcher submits"), "start", Z("研究员", "Researcher"), ["researcher", "manager", "admin"]),
                                    (Z("Agent 检索资料", "Agent gathers sources"), "agent", "Research Agent (demo)", ["agent-operator", "admin"]),
                                    (Z("资料是否充分", "Enough sources?"), "condition", "", ["researcher", "manager", "admin"]),
                                    (Z("研究员补充", "Researcher adds details"), "human", Z("研究员", "Researcher"), ["researcher", "admin"]),
                                    (Z("负责人审批", "Manager approves"), "approval", Z("负责人", "Manager"), ["manager"]),
                                    (Z("归档", "Archive"), "end", ""), (Z("退回", "Returned"), "end", "")],
                                   [(Z("研究员提交", "Researcher submits"), Z("Agent 检索资料", "Agent gathers sources"), ""),
                                    (Z("Agent 检索资料", "Agent gathers sources"), Z("资料是否充分", "Enough sources?"), ""),
                                    (Z("资料是否充分", "Enough sources?"), Z("负责人审批", "Manager approves"), Z("充分", "Yes")),
                                    (Z("资料是否充分", "Enough sources?"), Z("研究员补充", "Researcher adds details"), Z("不足", "No")),
                                    (Z("研究员补充", "Researcher adds details"), Z("负责人审批", "Manager approves"), ""),
                                    (Z("负责人审批", "Manager approves"), Z("归档", "Archive"), Z("通过", "Approve")),
                                    (Z("负责人审批", "Manager approves"), Z("退回", "Returned"), Z("驳回", "Reject"))])})]}
# Work assigned to a person or an Agent, side by side in one queue.
_management_module("assignments", Z("人员与 Agent 任务分配", "Tasks for people and Agents"), "agent",
                   [("name", "任务", "Task"), ("assigneeType", "执行者类型", "Assignee type"), ("assignee", "执行者", "Assignee"),
                    ("due", "截止日期", "Due"), ("state", "状态", "Status")],
                   [(Z("文献综述（示例）", "Literature review (sample)"), Z("Agent", "Agent"), "Research Agent (demo)", "2026-12-18", "planned"),
                    (Z("实验记录核对（示例）", "Check lab notes (sample)"), Z("人员", "Person"), Z("李明", "A. Rivera"), "2026-12-16", "doing")])
for _c in SAMPLE_TABLES["assignments"]["columns"]:
    _c["type"] = {"due": "date", "state": "status"}.get(_c["key"], "text")
SAMPLE_TABLES["assignments"]["statuses"] = [
    {"key": "planned", "label": Z("计划中", "Planned"), "tone": "pending"}, {"key": "doing", "label": Z("进行中", "In progress"), "tone": "ordered"},
    {"key": "done", "label": Z("已完成", "Done"), "tone": "received"}, {"key": "blocked", "label": Z("受阻", "Blocked"), "tone": "rejected"}]
_asg = SECTIONS["assignments"]["blocks"]
_asg[0]["props"]["filter"] = True
for _f in _asg[1]["props"]["fields"]:
    if _f["id"] == "assigneeType":
        _f.update(type="select", options=[Z("人员", "Person"), Z("Agent", "Agent")], required=True)
    if _f["id"] == "due":
        _f["type"] = "date"
_asg[1]["props"]["fields"] = [f for f in _asg[1]["props"]["fields"] if f["id"] != "state"]
SECTIONS["assignments"]["blocks"] = [
    _b("kpi", [0, 0, 8, 14], {"label": Z("全部任务", "All tasks"), "source": "assignments", "aggregate": "count", "note": "", "trend": "none"}),
    _b("kpi", [8, 0, 8, 14], {"label": Z("Agent 任务", "Agent tasks"), "source": "assignments", "aggregate": "count",
                              "filterKey": "assigneeType", "filterValue": "Agent", "note": "", "trend": "none"}),
    _b("kpi", [16, 0, 8, 14], {"label": Z("人员任务", "Tasks for people"), "source": "assignments", "aggregate": "count",
                               "filterKey": "assigneeType", "filterValue": Z("人员", "Person"), "note": "", "trend": "none"}),
    dict(_asg[0], at=[0, 15, 24, 30]), dict(_asg[1], at=[0, 46, 24, 30])]
PAGES["assignments"]["sections"].append("workflow-hybrid")

_management_module("bindings", Z("Agent 配置", "Agent configuration"), "agent",
                   [("name", "配置名称", "Configuration"), ("agent", "Agent", "Agent"), ("model", "模型", "Model"),
                    ("skill", "Skill", "Skill"), ("mcp", "MCP 服务", "MCP server"), ("tool", "工具", "Tool")], [])
SECTIONS["bindings"]["tables"].append("resources")
for field in SECTIONS["bindings"]["blocks"][1]["props"]["fields"][1:]:
    field.update(type="select", optionsSource="resources", valueKey="name", filterKey="kind", filterValue=field["id"])
_management_module("run-log", Z("运行日志（手动登记）", "Run log (manual)"), "agent",
                   [("name", "事件", "Event"), ("resource", "资源", "Resource"), ("time", "时间", "Time"),
                    ("detail", "详情", "Details")], [])
_management_module("knowledge", Z("知识库", "Knowledge base"), "agent",
                   [("name", "标题", "Title"), ("source", "来源", "Source"), ("summary", "摘要", "Summary")], [])
_management_module("review-queue", Z("审批记录", "Approval records"), "agent",
                   [("name", "事项", "Item"), ("reviewer", "审核人", "Reviewer"), ("decision", "决定", "Decision")], [])
# Usage / Cost record (ade.usage-record/1): every figure says what it is (costType) and where it came from (source).
# Empty means Unknown, never zero. Records arrive from `app.py usage-event` (a connector or meter) or the labelled simulator.
_management_module("usage", Z("Agent 用量与费用", "Agent usage and cost"), "agent",
                   [("name", "Agent", "Agent"), ("run_id", "运行 ID", "Run ID"), ("model", "模型", "Model"),
                    ("inputTokens", "输入 Token", "Input tokens"), ("outputTokens", "输出 Token", "Output tokens"),
                    ("tokens", "Token 合计", "Tokens"), ("durationMs", "耗时（毫秒）", "Duration (ms)"), ("status", "结果", "Result"),
                    ("cost", "费用", "Cost"), ("currency", "币种", "Currency"), ("costType", "费用类型", "Cost type"),
                    ("source", "数据来源", "Source"), ("observedAt", "记录时间", "Observed at"), ("basis", "计算依据", "Basis")], [])
for column in SAMPLE_TABLES["usage"]["columns"]:
    if column["key"] in ("tokens", "inputTokens", "outputTokens", "durationMs", "cost"):
        column["type"] = "number"
usage_table = SECTIONS["usage"]["blocks"][0]
usage_table["props"].update(editable=False, columns=[{"key": k} for k in ("name", "run_id", "tokens", "cost", "currency")]
                            + [{"key": "costType", "sub": "basis"}] + [{"key": k} for k in ("source", "observedAt")],  # how a cost was worked out, under its type
                            emptyText=Z("尚无用量记录。未连接计量来源时不显示任何估算。", "No usage records yet. Nothing is estimated while no meter is connected."))
SECTIONS["usage"]["blocks"] = [
    _b("kpi", [0, 0, 6, 14], {"label": Z("运行次数", "Runs"), "source": "usage", "aggregate": "count", "note": "", "trend": "none"}),
    _b("kpi", [6, 0, 6, 14], {"label": Z("Token 合计（已报告）", "Tokens (reported)"), "source": "usage", "aggregate": "sum", "metric": "tokens", "note": "", "trend": "none"}),
    _b("kpi", [12, 0, 6, 14], {"label": Z("服务商报告的费用", "Provider-reported cost"), "source": "usage", "aggregate": "sum", "metric": "cost",
                               "filterKey": "costType", "filterValue": "provider-reported", "note": "", "trend": "none"}),
    _b("kpi", [18, 0, 6, 14], {"label": Z("估算费用", "Estimated cost"), "source": "usage", "aggregate": "sum", "metric": "cost",
                               "filterKey": "costType", "filterValue": "estimated", "note": "", "trend": "none"}),
    dict(usage_table, at=[0, 15, 24, 30]),
    _b("chart", [0, 46, 24, 30], {
        "title": Z("按 Agent 汇总服务商报告的费用", "Provider-reported cost by agent"), "kind": "hbar", "source": "usage", "x": "name",
        "y": "cost", "agg": "sum", "target": "", "legend": False, "filterKey": "costType", "filterValue": "provider-reported",
        "note": Z("只汇总服务商实际返回的费用；估算与模拟分开显示。", "Only costs reported by the provider; estimates and simulations are shown separately.")})]
PAGES["usage"]["roles"] = ["admin", "agent-operator"]
SECTIONS["attendance-live"] = {"name": Z("考勤记录与统计","Attendance records and totals"), "kind":"hr", "icon":"table",
    "tables":["sample-attendance"], "blocks":[
    _b("kpi",[0,0,8,14],{"label":Z("考勤记录","Attendance records"),"source":"sample-attendance","aggregate":"count","note":"","trend":"none"}),
    _b("kpi",[8,0,8,14],{"label":Z("累计工时","Total hours"),"source":"sample-attendance","aggregate":"sum","metric":"hours","note":"","trend":"none"}),
    _b("kpi",[16,0,8,14],{"label":Z("平均工时","Average hours"),"source":"sample-attendance","aggregate":"avg","metric":"hours","note":"","trend":"none"}),
    _b("chart",[0,15,24,30],{"title":Z("各成员工时","Hours per person"),"kind":"bar","source":"sample-attendance","x":"person","y":"hours",
        "agg":"sum","target":"","legend":False,"note":Z("按姓名汇总工时；导入或修改记录后自动更新。","Hours summed per person; updates when records change.")}),
    _b("table",[0,46,24,36],{"title":Z("考勤明细","Attendance ledger"),"source":"sample-attendance","editable":True,"search":True,
        "columns":[{"key":c["key"]} for c in SAMPLE_TABLES["sample-attendance"]["columns"]]})]}
PAGES["attendance-live"] = {"name":Z("考勤统计","Attendance"),"icon":"clock","kind":"hr","roles":["admin","manager"],"sections":["attendance-live"]}
