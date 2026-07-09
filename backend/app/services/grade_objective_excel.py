"""成绩分析：按「指标点 × 阶段任务」结构导出课程目标达成计算表（Excel）。"""
from collections import OrderedDict
from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart
from openpyxl.chart.series_factory import SeriesFactory
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from sqlalchemy import select

from app.extensions.database import db
from app.models.grade import GradeMemberScore, GradeRecord
from app.models.task import (
    StageTask,
    TaskSubmission,
    _task_submission_indicator_scores_dict,
    stage_task_indicator,
)
from app.models.topic import CourseOutline, IndicatorPoint

# 指标点达成值公式分母默认值（达成期望值，与第 5 行任务列一致；导出时可覆盖）
DEFAULT_ACHIEVE_EXPECT = 75

#校验并规范化达成期望值，默认 75，有效范围 (0, 100]。
def normalize_achieve_expect(value=None):
    from app.common.exception import BusinessError
    # 如果未传入值，则返回默认达成期望值
    if value is None:
        return float(DEFAULT_ACHIEVE_EXPECT)
    try:
        # 尝试将输入值转换为浮点数
        v = float(value)
    # 转换失败（类型错误或格式错误）
    except (TypeError, ValueError):
        raise BusinessError("达成期望值格式无效", 400) from None
    if v <= 0 or v > 100:
        raise BusinessError("达成期望值须在 1～100 之间", 400)
    return round(v, 4)

# Excel 公式中使用的期望值字面量
def _expect_in_formula(expect_val):
    #将达成期望值转换为公式中的字符串格式
    if expect_val == int(expect_val):
        return str(int(expect_val))
    return str(expect_val)
# 学生数据起始行（第 1–6 行为表头与参数行）
DATA_START_ROW = 7

# 散点图样式与布局
CHART_COLORS = (
    "4472C4",
    "ED7D31",
    "A5A5A5",
    "FFC000",
    "5B9BD5",
    "70AD47",
    "C00000",
    "7030A0",
)
CHARTS_PER_ROW = 3
CHART_COL_SPAN = 5
CHART_ROW_SPAN = 15
CHART_ROW_GAP = 1
CHART_COL_STARTS = (1, 6, 11)  # 每行 3 张：A–E / F–J / K–O，各宽 5 列
CHART_MARKER_SIZE = 5
# 达成值轴刻度交给 Excel 自动缩放，避免固定在 0–1.4。
CHART_X_MAJOR_UNIT = 0.2
# 纵轴刻度（序号/人数量级，默认约 0–16，按数据量动态扩展）
CHART_Y_MAJOR_UNIT = 2
CHART_Y_MIN = 0
CHART_Y_MAX = 16

# 根据数据量动态计算散点图纵轴上限。
def _dynamic_chart_y_max(student_count):
    if student_count is None or student_count <= 0:
        return CHART_Y_MAX
    # 至少保留默认范围，超过默认值时按 2 的倍数向上取整，避免刻度过于拥挤
    return max(CHART_Y_MAX, int(((student_count + CHART_Y_MAJOR_UNIT - 1) // CHART_Y_MAJOR_UNIT) * CHART_Y_MAJOR_UNIT))

# 全表统一细边框
def _thin_border():
    s = Side(style="thin", color="000000")
    return Border(left=s, right=s, top=s, bottom=s)

# 合并单元格并写入居中样式（单格时仅设样式不合并）
def _merge(ws, r1, c1, r2, c2, value=None, bold=False, wrap=True):
    # 防止结束行小于开始行
    if r2 < r1:
        r2 = r1
    # 防止结束列小于开始列
    if c2 < c1:
        c2 = c1
    # 如果是多单元格区域，则执行合并
    if r1 != r2 or c1 != c2:
        ws.merge_cells(start_row=r1, start_column=c1, end_row=r2, end_column=c2)
    # 获取左上角单元格并写入内容
    cell = ws.cell(row=r1, column=c1, value=value)
    # 水平居中、垂直居中、可自动换行
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=wrap)
    if bold:
        cell.font = Font(bold=True)
    return cell

# 表头用指标点文案：编号 + 描述，过长截断。
def _indicator_label(ind):
    # 获取指标点编号（若为空则使用空字符串，并去除首尾空格）
    no = (ind.indicator_no or "").strip()
    # 获取指标点描述
    desc = (ind.description or ind.name or "").strip()
    # 编号和描述都存在
    if no and desc and desc not in no:
        # 拼接“编号 + 描述”作为标签
        return f"{no} {desc}"[:48]
    # 编号/描述/指标+ID
    return (no or desc or f"指标{ind.id}")[:48]


# 阶段任务列标题
def _task_label(task):
    return (task.title or f"任务{task.id}")[:32]


def _student_no_sort_key(row):
    student_no = str(row.get("student_no") or "").strip()
    if student_no.isdigit():
        return (0, int(student_no), student_no)
    return (1, student_no)


def _round2_or_none(value):
    if value is None or value == "":
        return None
    return round(float(value), 2)

# 构建指标点与阶段任务的映射结构
def _build_indicator_blocks(inds, tasks_by_ind):
    blocks = []
    # 遍历所有指标点
    for ind in inds:
        # 根据指标点 ID 获取关联任务列表
        tasks = list(tasks_by_ind.get(ind.id) or [])
        # 构建指标点与任务的组合结构
        blocks.append({"ind": ind, "tasks": tasks})
    return blocks

# 从 stage_task_indicator 关联表加载每个指标点下的全部阶段任务（去重、排序）。
def _load_tasks_by_indicator(outline_id, inds):
    # 没有指标点，直接返回空的有序字典
    if not inds:
        return OrderedDict()
    # 提取所有指标点ID
    ind_ids = [i.id for i in inds]
    # 初始化：每个指标点对应一个任务列表
    tasks_by_ind = OrderedDict((i.id, []) for i in inds)
    # 用于去重：记录每个指标点已经加入过的任务ID
    seen = {i.id: set() for i in inds}
    # 查询“指标点-任务关联表”，获取显式绑定关系
    link_rows = db.session.execute(
        select(
            stage_task_indicator.c.indicator_id,
            stage_task_indicator.c.task_id,
        ).where(stage_task_indicator.c.indicator_id.in_(ind_ids))
    ).all()
    # 获取所有通过关联表绑定的任务ID
    linked_task_ids = {int(r[1]) for r in link_rows}
    # 获取当前课程大纲下的所有阶段任务
    outline_tasks = StageTask.query.filter_by(outline_id=int(outline_id)).all()
    # 合并任务来源：1. 关联表绑定任务 2. 属于该课程大纲的任务
    all_task_ids = linked_task_ids | {t.id for t in outline_tasks}
    #没有任何任务，直接返回空结构
    if not all_task_ids:
        return tasks_by_ind
    # 查询所有任务，并按截止时间 + id排序
    tasks = (
        StageTask.query.filter(StageTask.id.in_(all_task_ids))
        .order_by(StageTask.deadline, StageTask.id)
        .all()
    )
    # 将任务列表转换为字典，方便 O(1) 查找
    task_by_id = {t.id: t for t in tasks}

    # 优先：关联表显式绑定的任务
    for ind_id, task_id in link_rows:
        iid, tid = int(ind_id), int(task_id)
        # 指标或任务不存在则跳过
        if iid not in tasks_by_ind or tid not in task_by_id:
            continue
        # 去重：避免重复添加
        if tid in seen[iid]:
            continue
        # 标记已加入
        seen[iid].add(tid)
        # 将任务加入对应指标点
        tasks_by_ind[iid].append(task_by_id[tid])

    # 兼容：任务已设 outline 且 indicators 关系未写入关联表时，按 task.indicators 补全
    for task in tasks:
        for ind in task.indicators or []:
            iid = ind.id
            if iid not in tasks_by_ind:
                continue
            if task.id in seen[iid]:
                continue
            seen[iid].add(task.id)
            tasks_by_ind[iid].append(task)

    # 对每个指标点的任务排序
    def _sort_key(t):
        return (t.deadline or datetime.min, t.id)

    # 对每个指标点下的任务列表排序
    for iid in tasks_by_ind:
        tasks_by_ind[iid].sort(key=_sort_key)

    return tasks_by_ind

# 导出范围内各团队成绩管理三维权重的算术平均（成果/阶段任务/个人）。
def _resolve_export_grade_weights(team_ids):
    from app.services.grade_service import _effective_three_weights
    # 默认权重（成果34%、过程33%、个人33%）
    if not team_ids:
        return 34.0, 33.0, 33.0
    #权重
    sums = [0.0, 0.0, 0.0]
    # 统计有效团队数量
    n = 0
    for tid in team_ids:
        # 查询该团队对应的成绩记录
        rec = GradeRecord.query.filter_by(team_id=int(tid)).first()
        # 计算该团队的三项权重
        wa, ws, wp = _effective_three_weights(rec)
        sums[0] += float(wa)
        sums[1] += float(ws)
        sums[2] += float(wp)
        n += 1
    # 没有有效记录，返回默认权重
    if n <= 0:
        return 34.0, 33.0, 33.0
    return round(sums[0] / n, 4), round(sums[1] / n, 4), round(sums[2] / n, 4)

# 散点系列：圆点、无连线、指定填充色。
def _style_scatter_series(series, color_hex):
    # 设置散点图的点样式为圆形
    series.marker.symbol = "circle"
    # 设置散点大小
    series.marker.size = CHART_MARKER_SIZE
    # 去掉数据点之间的连线
    series.graphicalProperties.line.noFill = True
    # 设置散点的填充颜色
    series.marker.graphicalProperties.solidFill = color_hex


# 设置散点图坐标轴标题与刻度范围。
def _configure_scatter_axes(chart, *, x_title, y_title, y_max=None):
    # 设置X轴标题
    chart.x_axis.title = x_title
    # 设置Y轴标题
    chart.y_axis.title = y_title
    # 设置X轴主刻度间隔
    chart.x_axis.majorUnit = CHART_X_MAJOR_UNIT
    # 设置Y轴主刻度间隔
    chart.y_axis.majorUnit = CHART_Y_MAJOR_UNIT
    # 设置Y轴显示范围最小值
    chart.y_axis.scaling.min = CHART_Y_MIN
    # 设置Y轴显示范围最大值
    chart.y_axis.scaling.max = y_max if y_max is not None else CHART_Y_MAX


# 按网格布局锚定图表：每行 3 张，每张默认占 CHART_ROW_SPAN 行 × CHART_COL_SPAN 列。
def _place_chart(ws, chart, base_row, index_in_layout, col_span=None):
    # 计算当前图表所在的行位置
    row_start = base_row + (index_in_layout // CHARTS_PER_ROW) * (
        CHART_ROW_SPAN + CHART_ROW_GAP
    )
    # 计算当前图表所在的列起始位置
    col_start = CHART_COL_STARTS[index_in_layout % CHARTS_PER_ROW]
    col0 = col_start - 1
    row0 = row_start - 1
    span = col_span or CHART_COL_SPAN
    # 设置图表锚点（左上角 + 右下角），定义图表在单元格中的占位范围
    chart.anchor = TwoCellAnchor(
        _from=AnchorMarker(col=col0, row=row0, colOff=0, rowOff=0),
        to=AnchorMarker(
            col=col0 + span - 1,
            row=row0 + CHART_ROW_SPAN - 1,
            colOff=0,
            rowOff=0,
        ),
    )
    # 将图表添加到工作表
    ws.add_chart(chart)


# 在汇总行下方插入散点图：每个有任务列的指标点一张，多指标时再一张多系列对比图。
def _add_achievement_scatter_charts(ws, blocks, end_row, student_count, last_data_row):
    # 无学生数据，则不生成图表
    if student_count <= 0:
        return
    # 过滤出包含“任务列/达成值列”的指标块
    achieve_blocks = [b for b in blocks if b.get("task_cols")]
    if not achieve_blocks:
        return

    base_row = end_row + 2
    # X：A 列序号；Y：该指标点「指标点达成值」列
    xvalues = Reference(ws, min_col=1, min_row=DATA_START_ROW, max_row=last_data_row)
    y_max = _dynamic_chart_y_max(student_count)
    layout_idx = 0
    # 逐指标点生成散点图
    for i, block in enumerate(achieve_blocks):
        ach_col = block["ach_col"]
        title = _indicator_label(block["ind"])[:31]
        yvalues = Reference(ws, min_col=ach_col, min_row=DATA_START_ROW, max_row=last_data_row)

        chart = ScatterChart()
        chart.title = title
        chart.style = 2
        chart.legend = None
        _configure_scatter_axes(chart, x_title="指标点达成值", y_title="序号", y_max=y_max)
        # 创建数据系列（X=序号，Y=达成值）
        ser = SeriesFactory(yvalues, xvalues, title=title)
        # 设置样式（颜色 + 点样式）
        _style_scatter_series(ser, CHART_COLORS[i % len(CHART_COLORS)])
        chart.series.append(ser)
        # 将图表按网格布局插入工作表
        _place_chart(ws, chart, base_row, layout_idx)
        layout_idx += 1
    # 多指标点对比图（汇总）
    if len(achieve_blocks) > 1:
        chart = ScatterChart()
        chart.title = "各指标点达成值对比"
        chart.style = 2
        _configure_scatter_axes(chart, x_title="指标点达成值", y_title="序号", y_max=y_max)

        for i, block in enumerate(achieve_blocks):
            ach_col = block["ach_col"]
            title = _indicator_label(block["ind"])[:31]
            yvalues = Reference(ws, min_col=ach_col, min_row=DATA_START_ROW, max_row=last_data_row)
            ser = SeriesFactory(yvalues, xvalues, title=title)
            _style_scatter_series(ser, CHART_COLORS[i % len(CHART_COLORS)])
            chart.series.append(ser)

        _place_chart(ws, chart, base_row, layout_idx, col_span=CHART_COL_SPAN * 2)

# 从任务提交中解析某指标点得分：优先指标分明细，否则退回审核总分。
def _resolve_task_score(sub, ind_id, task_max):
    # 提交记录不存在，无法计算得分
    if not sub:
        return None
    # 获取任务中按指标拆分的评分字典
    ind_scores = _task_submission_indicator_scores_dict(sub)
    # 优先尝试字符串key
    raw = ind_scores.get(str(ind_id))
    # 兼容整数key
    if raw is None:
        raw = ind_scores.get(ind_id)
    # 存在指标级评分，直接返回
    if raw is not None:
        return round(float(raw), 2)
    # 无指标级评分，则使用任务整体评分兜底
    if sub.review_score is not None:
        return round(float(sub.review_score), 2)
    return None

# 生成成绩分析Excel文件
def build_indicator_stage_workbook(
    *,
    outline,
    blocks,
    students,
    class_label,
    grade_weights=None,
    achieve_expect=None,
):
    # 初始化工作簿与工作表
    wb = Workbook()
    ws = wb.active
    ws.title = "成绩分析"[:31]
    # 构建列结构（指标点 + 阶段任务/成果 + 汇总列）
    col_plan = []
    col = 4
    for block in blocks:
        ind = block["ind"]
        tasks = block["tasks"]
        task_cols = []
        # 每个任务分配一列
        for task in tasks:
            col_plan.append({"kind": "task", "ind_id": ind.id, "task": task, "col": col})
            task_cols.append(col)
            col += 1
        if block.get("include_achievement"):
            col_plan.append({"kind": "achievement", "ind_id": ind.id, "col": col})
            task_cols.append(col)
            col += 1
        # 指标点“达成值列”（任务汇总列）
        ach_col = col
        col_plan.append({"kind": "achieve", "ind_id": ind.id, "col": ach_col, "task_cols": task_cols})
        col += 1
        block["task_cols"] = task_cols
        block["ach_col"] = ach_col
    # 汇总列定义（仅保留总分）
    total_col = col
    last_col = total_col
    # 权重与期望值处理
    expect_val = normalize_achieve_expect(achieve_expect)
    expect_formula = _expect_in_formula(expect_val)
    # 设置列宽
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 10
    for c in range(4, last_col + 1):
        ws.column_dimensions[get_column_letter(c)].width = 11
    # 课程基础信息
    course_name = (outline.course_name or outline.title or "").strip() or f"大纲{outline.id}"
    course_code = (outline.course_code or "").strip() or "—"
    credits = outline.credits if outline.credits is not None else ""

    # 第 1 行：课程元信息
    _merge(ws, 1, 1, 1, 2, f"班级：{class_label or '—'}")
    _merge(ws, 1, 3, 1, 4, f"课程名称：{course_name}")
    _merge(ws, 1, 5, 1, 6, f"课程编号：{course_code}")
    _merge(ws, 1, 7, 1, 8, f"学分：{credits}")

    # 第 2–3 行：固定列 + 各指标点合并表头 + 右侧总分
    _merge(ws, 2, 1, 3, 1, "序号", bold=True)
    _merge(ws, 2, 2, 3, 2, "学号", bold=True)
    _merge(ws, 2, 3, 3, 3, "学生姓名", bold=True)
    # 指标点合并表头
    for block in blocks:
        ind = block["ind"]
        start = block["task_cols"][0] if block["task_cols"] else block["ach_col"]
        end = block["ach_col"]
        _merge(ws, 2, start, 2, end, _indicator_label(ind), bold=True)
    # 汇总列
    _merge(ws, 2, total_col, 3, total_col, "总分", bold=True)
    # 任务名 + 指标达成列标题
    for block in blocks:
        for task, tc in zip(block["tasks"], block["task_cols"]):
            ws.cell(row=3, column=tc, value=_task_label(task))
        if block.get("include_achievement"):
            ws.cell(row=3, column=block["task_cols"][-1], value="成果分")
        ws.cell(row=3, column=block["ach_col"], value="指标点达成值")

    # 第 4–6 行：任务满分、达成期望、权重
    _merge(ws, 4, 1, 4, 3, "阶段任务分值", bold=True)
    _merge(ws, 5, 1, 5, 3, "达成期望值", bold=True)
    _merge(ws, 6, 1, 6, 3, "权重", bold=True)
    # 写入任务满分 & 期望值
    for item in col_plan:
        c = item["col"]
        if item["kind"] == "task":
            task = item["task"]
            max_score = float(task.score or 0) or 100.0
            ws.cell(row=4, column=c, value=round(max_score, 2))
            ws.cell(row=5, column=c, value=expect_val)
        elif item["kind"] == "achievement":
            ws.cell(row=4, column=c, value=100.0)
            ws.cell(row=5, column=c, value=expect_val)
    # 指标达成值计算 + 权重写入
    for block in blocks:
        ach_c = block["ach_col"]
        task_cols = block["task_cols"]
        # 指标点达成值列第 5 行：各任务「期望×权重/100」之和（无任务列时用指标权重推算）
        if task_cols:
            expect_parts = [
                f"{get_column_letter(tc)}$5*{get_column_letter(tc)}$6/100"
                for tc in task_cols
            ]
            ws.cell(row=5, column=ach_c, value=f"={'+'.join(expect_parts)}")
        else:
            ind_w = float(block["ind"].weight or 0)
            ws.cell(
                row=5,
                column=ach_c,
                value=round(expect_val * ind_w / 100.0, 4) if ind_w > 0 else expect_val,
            )
        # 第 6 行：指标点关联的任务列均使用该指标点自身权重。
        for tc in task_cols:
            ws.cell(row=6, column=tc, value=float(block["ind"].weight or 0))
        ws.cell(row=6, column=ach_c, value="")

    # 学生数据行
    for i, stu in enumerate(students):
        r = DATA_START_ROW + i
        ws.cell(row=r, column=1, value=stu.get("seq", i + 1))
        ws.cell(row=r, column=2, value=stu.get("student_no", ""))
        ws.cell(row=r, column=3, value=stu.get("name", ""))

        task_scores = stu.get("task_scores") or {}
        for item in col_plan:
            if item["kind"] == "achievement":
                ws.cell(row=r, column=item["col"], value=_round2_or_none(stu.get("team_score")))
                continue
            if item["kind"] != "task":
                continue
            tid = item["task"].id
            iid = item["ind_id"]
            val = task_scores.get((tid, iid))
            if val is None:
                val = task_scores.get((str(tid), iid))
            if val is None:
                val = task_scores.get(tid)
            if val is None:
                val = task_scores.get(str(tid))
            ws.cell(row=r, column=item["col"], value=val if val is not None else "")
        # 指标达成值计算
        for block in blocks:
            ach_c = block["ach_col"]
            task_cols = block["task_cols"]
            if not task_cols:
                # 无关联任务时：用快照指标达成值除以期望值写入
                pre = (stu.get("indicator_achieve") or {}).get(block["ind"].id)
                if pre is not None:
                    ws.cell(row=r, column=ach_c, value=round(float(pre) / expect_val, 4))
                continue
            # 指标点达成值 = 任务得分平均 / 期望值（或单列直接除期望值）
            task_refs = [f"{get_column_letter(tc)}{r}" for tc in task_cols]
            if len(task_refs) == 1:
                ws.cell(row=r, column=ach_c, value=f"={task_refs[0]}/{expect_formula}")
            else:
                ws.cell(
                    row=r,
                    column=ach_c,
                    value=f"=AVERAGE({','.join(task_refs)})/{expect_formula}",
                )

        ws.cell(row=r, column=total_col, value=_round2_or_none(stu.get("total_score")))

    student_count = len(students)
    last_data_row = DATA_START_ROW + student_count - 1 if student_count else DATA_START_ROW
    summary_start = DATA_START_ROW + student_count if student_count else DATA_START_ROW
    r_avg = summary_start
    r_avgw = summary_start + 1
    r_achieve = summary_start + 2

    _merge(ws, r_avg, 1, r_avg, 3, "平均分", bold=True)
    _merge(ws, r_avgw, 1, r_avgw, 3, "平均分*权重", bold=True)
    _merge(ws, r_achieve, 1, r_achieve, 3, "课程目标达成值", bold=True)

    # 汇总：阶段任务列 — 平均分、平均分×权重（指标点达成值列不在此循环处理）
    for item in col_plan:
        c = item["col"]
        if item["kind"] not in {"task", "achievement"} or not student_count:
            continue
        letter = get_column_letter(c)
        wt_ref = f"{letter}$6"
        rng = f"{letter}{DATA_START_ROW}:{letter}{last_data_row}"
        ws.cell(row=r_avg, column=c, value=f"=AVERAGE({rng})")
        ws.cell(row=r_avgw, column=c, value=f"=AVERAGE({rng})*{wt_ref}/100")

    # 汇总：各指标点达成值列 — 平均分×权重行写达标人数 COUNTIF(>=1)；课程目标达成值 = 达标人数/班级人数
    for block in blocks:
        task_cols = block["task_cols"]
        if not task_cols or not student_count:
            continue
        ach_c = block["ach_col"]
        ach_letter = get_column_letter(ach_c)
        ach_rng = f"{ach_letter}{DATA_START_ROW}:{ach_letter}{last_data_row}"
        ws.cell(row=r_avgw, column=ach_c, value=f'=COUNTIF({ach_rng},">=1")')
        ws.cell(
            row=r_achieve,
            column=ach_c,
            value=f"={ach_letter}{r_avgw}/{student_count}",
        )

    # 汇总：右侧总分 — 仅平均分
    if student_count:
        letter = get_column_letter(total_col)
        rng = f"{letter}{DATA_START_ROW}:{letter}{last_data_row}"
        ws.cell(row=r_avg, column=total_col, value=f"=AVERAGE({rng})")

    end_row = r_achieve
    for r in range(1, max(end_row, 6) + 1):
        for c in range(1, last_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = _thin_border()
            if r >= 2:
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            if r >= 4 and c >= 4 and cell.value not in (None, ""):
                cell.number_format = "0.00"

    _add_achievement_scatter_charts(ws, blocks, end_row, student_count, last_data_row)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    safe = course_name.replace("/", "_").replace("\\", "_")[:40]
    fname = f"{safe}_成绩分析_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, fname

# 从成绩分析看板快照组装学生行并导出 Excel。
def build_workbook_from_outline_data(
    outline_id, team_snapshots, member_rows, scope_label, achieve_expect=None
):
    from app.common.exception import BusinessError

    outline = CourseOutline.query.get(int(outline_id))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)

    inds = (
        IndicatorPoint.query.filter_by(outline_id=int(outline_id))
        .order_by(IndicatorPoint.sort_order, IndicatorPoint.id)
        .all()
    )
    if not inds:
        raise BusinessError("该课程大纲下无指标点，无法导出", 400)

    tasks_by_ind = _load_tasks_by_indicator(int(outline_id), inds)
    blocks = _build_indicator_blocks(inds, tasks_by_ind)
    max_weight_ind = max(inds, key=lambda x: (float(x.weight or 0), -int(x.sort_order or 0), -int(x.id)))
    for block in blocks:
        block["include_achievement"] = block["ind"].id == max_weight_ind.id
    if not any(b["tasks"] for b in blocks):
        raise BusinessError("该课程大纲下指标点未关联阶段任务，无法导出", 400)

    all_stage_tasks = []
    seen_task_ids = set()
    for task_list in tasks_by_ind.values():
        for t in task_list:
            if t.id not in seen_task_ids:
                seen_task_ids.add(t.id)
                all_stage_tasks.append(t)

    team_ids = {int(m["team_id"]) for m in member_rows if m.get("outline_id") == int(outline_id)}
    submissions = {}
    if team_ids and all_stage_tasks:
        task_ids = [t.id for t in all_stage_tasks]
        subs = TaskSubmission.query.filter(
            TaskSubmission.team_id.in_(team_ids),
            TaskSubmission.task_id.in_(task_ids),
        ).all()
        for sub in subs:
            submissions[(sub.team_id, sub.task_id)] = sub

    # 团队维度：成果分、过程分、各指标点达成快照
    team_achievement_scores = {}
    team_stage_scores = {}
    team_achieve_map = {}
    for t in team_snapshots:
        if t.get("outline_id") != int(outline_id):
            continue
        tid = int(t["team_id"])
        ach = float(t.get("achievement") or 0)
        proc = float(t.get("process") or 0)
        team_stage_scores[tid] = round(proc, 2)
        team_achievement_scores[tid] = round(ach, 2)
        team_achieve_map[tid] = t.get("indicator_map") or {}

    class_names = sorted(
        {
            (m.get("class_name") or "").strip()
            for m in member_rows
            if m.get("outline_id") == int(outline_id) and (m.get("class_name") or "").strip()
        }
    )
    if len(class_names) == 1:
        class_label = class_names[0]
    elif len(class_names) > 1:
        class_label = "、".join(class_names[:5])
        if len(class_names) > 5:
            class_label += "等"
    else:
        class_label = scope_label

    students = []
    outline_member_rows = [
        m for m in member_rows if m.get("outline_id") == int(outline_id)
    ]
    outline_member_rows.sort(key=_student_no_sort_key)
    for seq, m in enumerate(outline_member_rows, start=1):
        tid = int(m["team_id"])
        task_scores = {}
        for block in blocks:
            ind_id = block["ind"].id
            for task in block["tasks"]:
                sub = submissions.get((tid, task.id))
                sc = _resolve_task_score(sub, ind_id, task.score)
                if sc is not None:
                    task_scores[(task.id, ind_id)] = sc

        ms = GradeMemberScore.query.filter_by(team_id=tid, user_id=m["user_id"]).first()
        personal_score = ms.personal_score if ms and ms.personal_score is not None else None

        imap = team_achieve_map.get(tid) or {}
        indicator_achieve = {}
        for ind in inds:
            raw = imap.get(str(ind.id))
            if raw is None:
                raw = imap.get(ind.id)
            if raw is not None:
                indicator_achieve[ind.id] = round(float(raw), 2)

        students.append(
            {
                "seq": seq,
                "student_no": m.get("student_no", ""),
                "name": m.get("name", ""),
                "team_id": tid,
                "task_scores": task_scores,
                "indicator_achieve": indicator_achieve,
                "stage_task_score": team_stage_scores.get(
                    tid,
                    m.get("stage_task_team_score"),
                ),
                "team_score": team_achievement_scores.get(tid),
                "personal_score": personal_score,
                "total_score": m.get("total_score"),
            }
        )

    if not students:
        raise BusinessError("当前大纲下无学生成绩数据", 400)

    wa, ws, wp = _resolve_export_grade_weights(team_ids)
    return build_indicator_stage_workbook(
        outline=outline,
        blocks=blocks,
        students=students,
        class_label=class_label,
        grade_weights={
            "achievement_weight": wa,
            "stage_task_weight": ws,
            "member_weight": wp,
        },
        achieve_expect=achieve_expect,
    )
