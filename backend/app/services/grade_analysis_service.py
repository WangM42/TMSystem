"""成绩分析：看板聚合数据与课程目标达成计算表导出（教师本班 / 管理员全校）。"""
import math
from collections import defaultdict
from datetime import datetime
from statistics import mean, pstdev

from app.models.achievement import Achievement, _parse_indicator_scores_map
from app.models.grade import GradeMemberScore, GradeRecord
from app.models.task import StageTask, TaskSubmission
from app.models.team import Team, TeamMember
from app.models.topic import CourseOutline, IndicatorPoint, Topic, TopicSelection
from app.models.user import User
from app.services.grade_service import (
    _calc_level,
    _effective_three_weights,
    _member_total_score,
    _resolve_achievement_team_score,
    _resolve_stage_task_team_score,
)
from app.services.task_service import _team_topic_outline_id
from app.services.grade_objective_excel import build_workbook_from_outline_data
from app.services.team_service import _teacher_can_access_team

# 验证用户是否为教师/管理员
def _must_teacher(user_id):
    user = User.query.get(user_id)
    if not user or user.role not in {"teacher", "admin"}:
        from app.common.exception import BusinessError

        raise BusinessError("无权限操作", 403)
    return user

# 计算皮尔逊相关系数（衡量两个序列的线性相关程度）
def _pearson(xs, ys):
    n = len(xs)
    # 基本合法性检查：1. 至少需要2个点    2. 两个序列长度必须一致
    if n < 2 or n != len(ys):
        return None
    # 计算两个序列的均值
    mx = sum(xs) / n
    my = sum(ys) / n
    # 计算两个序列的协方差
    num = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    # 计算两个序列x的标准差
    denx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    # 计算两个序列y的标准差
    deny = math.sqrt(sum((y - my) ** 2 for y in ys))
    # 如果两个序列的标准差为0，则返回None
    if denx == 0 or deny == 0:
        return None
    # 计算皮尔逊相关系数:协方差 / 标准差乘积
    return round(num / (denx * deny), 4)

# 遍历可访问的团队
def _iter_accessible_teams(operator):
    teams = Team.query.filter(Team.review_status == "approved").order_by(Team.id.asc()).all()
    for team in teams:
        if _teacher_can_access_team(operator, team.id):
            yield team

# 获取团队课题
def _topic_for_team(team_id):
    # 获取团队课题审核状态为已批准的课题
    sel = TopicSelection.query.filter_by(team_id=team_id, status="approved").first()
    # 未找到已批准的课题，则获取审核状态为待批准的课题
    if not sel:
        sel = TopicSelection.query.filter_by(team_id=team_id, status="pending").first()
    # 未找到课题，则返回None
    if not sel or not sel.topic_id:
        return None
    return Topic.query.get(sel.topic_id)

# 获取成员班级名称
def _class_name_for_member(m):
    if m.user and m.user.class_info and m.user.class_info.class_name:
        return (m.user.class_info.class_name or "").strip() or "（未分班）"
    return "（未分班）"

# 构建分析用原始行与团队级数据
def _collect_payload(operator):
    member_rows = []
    team_snapshots = []
    # 遍历可访问的团队
    for team in _iter_accessible_teams(operator):
        # 获取团队评分记录
        rec = GradeRecord.query.filter_by(team_id=team.id).first()
        # 获取团队成果审核分
        ach = _resolve_achievement_team_score(team.id)
        # 获取团队阶段任务分
        st = _resolve_stage_task_team_score(team.id)
        # 获取团队权重
        wa, ws, wp = _effective_three_weights(rec)
        # 获取团队课题
        topic = _topic_for_team(team.id)
        # 获取团队课题大纲ID
        outline_id = _team_topic_outline_id(team.id)
        # 获取团队课题标题
        topic_title = (topic.title if topic else "") or "（无课题）"
        topic_id = topic.id if topic else None
        # 获取团队成果审核分
        achievement = Achievement.query.filter_by(team_id=team.id).first()
        # 获取团队指标点得分
        ind_map = _parse_indicator_scores_map(
            achievement.review_indicator_scores_json if achievement else None
        )
        # 获取团队成员
        members = TeamMember.query.filter_by(team_id=team.id).all()
        # 创建成员总分列表
        member_totals = []
        # 遍历成员
        for m in members:
            # 成员不存在
            if not m.user:
                continue
            # 获取成员评分记录
            ms = GradeMemberScore.query.filter_by(team_id=team.id, user_id=m.user_id).first()
            # 获取成员个人评分
            personal = ms.personal_score if ms else None
            # 创建成员总分
            total = None
            # 创建成员等级
            level = ""
            # 成员个人评分不为空，则计算成员总分/等级
            if personal is not None:
                total = _member_total_score(ach, st, personal, wa, ws, wp)
                level = _calc_level(total)
            # 创建成员行
            row = {
                "team_id": team.id,
                "team_name": team.team_name or f"团队{team.id}",
                "user_id": m.user_id,
                "name": (m.user.name or m.user.username or "").strip(),
                "student_no": (m.user.student_no or "").strip(),
                "class_name": _class_name_for_member(m),
                "topic_id": topic_id,
                "topic_title": topic_title,
                "outline_id": outline_id,
                "achievement_team_score": ach,
                "stage_task_team_score": st,
                "total_score": total,
                "level": level,
            }
            # 添加成员行
            member_rows.append(row)
            # 成员总分不为空，则添加成员总分
            if total is not None:
                member_totals.append(float(total))

        # 添加团队快照
        team_snapshots.append(
            {
                "team_id": team.id,
                "team_name": team.team_name or f"团队{team.id}",
                "topic_id": topic_id,
                "topic_title": topic_title,
                "outline_id": outline_id,
                "achievement": float(ach),
                "process": float(st),
                "member_totals": member_totals,
                "indicator_map": ind_map,
            }
        )

    return {"member_rows": member_rows, "team_snapshots": team_snapshots}

# 构建分析仪表盘
def build_analysis_dashboard(operator_id, outline_id_for_trend=None):
    operator = _must_teacher(operator_id)
    # 教师未绑定班级
    if operator.role == "teacher" and not operator.class_id:
        from app.common.exception import BusinessError

        raise BusinessError("未绑定班级，无法查看成绩分析", 403)
    # 收集原始数据
    payload = _collect_payload(operator)
    # 获取成员行
    member_rows = payload["member_rows"]
    # 获取团队快照
    team_snapshots = payload["team_snapshots"]
    # 获取分析范围
    scope = "school" if operator.role == "admin" else "class"
    # 获取成员总分
    scores = [float(r["total_score"]) for r in member_rows if r["total_score"] is not None]
    # 创建等级分布
    level_dist = defaultdict(int)
    # 遍历成员行
    for r in member_rows:
        if r.get("level"):
            level_dist[r["level"]] += 1
    # 创建概览
    overview = {
        "student_count_with_score": len(scores),
        "mean": round(mean(scores), 2) if scores else None,
        "max": round(max(scores), 2) if scores else None,
        "min": round(min(scores), 2) if scores else None,
        "stdev": round(pstdev(scores), 2) if len(scores) > 1 else (0.0 if scores else None),
        "level_distribution": dict(level_dist),
    }

    # 课题：成员综合分均值
    topic_agg = defaultdict(lambda: {"scores": [], "title": ""})
    # 遍历成员行
    for r in member_rows:
        # 成员总分不为空
        if r["total_score"] is None:
            continue
        # 获取课题ID
        tid = r["topic_id"] if r["topic_id"] is not None else -1
        # 添加成员总分
        topic_agg[tid]["scores"].append(float(r["total_score"]))
        # 添加课题标题
        topic_agg[tid]["title"] = r["topic_title"]
    # 创建课题比较
    topic_comparison = []
    # 遍历课题
    for tid, v in topic_agg.items():
        # 获取成员总分
        sc = v["scores"]
        # 添加课题比较
        topic_comparison.append(
            {
                "topic_id": tid if tid != -1 else None,
                "topic_title": v["title"],
                "avg_total": round(mean(sc), 2) if sc else None,
                "member_count": len(sc),
            }
        )
    # 排序课题比较
    topic_comparison.sort(key=lambda x: (-(x["member_count"] or 0), x["topic_title"] or ""))

    # 班级排名
    class_agg = defaultdict(list)
    # 遍历成员行
    for r in member_rows:
        # 成员总分不为空
        if r["total_score"] is None:
            continue
        # 添加成员总分
        class_agg[r["class_name"]].append(float(r["total_score"]))
    # 创建班级排名
    class_ranking = []
    # 遍历班级
    for cls, sc in class_agg.items():
        # 添加班级排名
        class_ranking.append(
            {
                "class_name": cls,
                "avg_total": round(mean(sc), 2) if sc else None,
                "student_count": len(sc),
            }
        )
    # 排序班级排名
    class_ranking.sort(key=lambda x: -(x["avg_total"] or 0))

    # 创建散点图
    scatter = [
        {
            "team_id": t["team_id"],
            "team_name": t["team_name"],
            "process": t["process"],
            "achievement": t["achievement"],
        }
        for t in team_snapshots
    ]
    # 获取过程分
    proc_vals = [t["process"] for t in team_snapshots]
    # 获取成果分
    ach_vals = [t["achievement"] for t in team_snapshots]
    # 计算皮尔逊相关系数
    corr = _pearson(proc_vals, ach_vals) if len(proc_vals) == len(ach_vals) and proc_vals else None

    # 课题成果均值（用于风险团队）
    topic_ach_avg = defaultdict(list)
    # 遍历团队快照
    for t in team_snapshots:
        # 课题ID不为空
        if t["topic_id"] is not None:
            # 添加成果分
            topic_ach_avg[t["topic_id"]].append(t["achievement"])
    # 创建课题成果均值
    topic_ach_mean = {k: mean(v) for k, v in topic_ach_avg.items() if v}
    # 创建告警
    alerts = {"low_score_members": [], "high_member_variance_teams": [], "risk_teams": []}
    # 遍历成员行
    for r in member_rows:
        # 成员总分不为空
        if r["total_score"] is None:
            continue
        # 获取成员总分
        tot = float(r["total_score"])
        # 成员总分小于60或等级为不及格
        if tot < 60 or r.get("level") == "不及格":
            # 添加低分成员
            alerts["low_score_members"].append(
                {
                    "student_no": r["student_no"],
                    "name": r["name"],
                    "class_name": r["class_name"],
                    "team_name": r["team_name"],
                    "total_score": tot,
                    "level": r.get("level") or "",
                }
            )

    # 遍历团队快照
    for t in team_snapshots:
        # 获取成员总分
        mt = t["member_totals"]
        # 成员总分大于等于2
        if len(mt) >= 2:
            # 计算标准差
            sd = pstdev(mt)
            # 标准差大于12
            if sd > 12:
                # 添加高成员变异团队
                alerts["high_member_variance_teams"].append(
                    {
                        "team_id": t["team_id"],
                        "team_name": t["team_name"],
                        "topic_title": t["topic_title"],
                        "std_dev": round(sd, 2),
                        "member_count": len(mt),
                    }
                )
        # 获取课题ID
        tid = t["topic_id"]
        # 课题ID不为空且在课题成果均值中
        if tid is not None and tid in topic_ach_mean:
            # 获取课题成果均值
            avg_ach = topic_ach_mean[tid]
            # 成果分大于1且成果分低于同课题平均水平的85%且过程分不低于55
            if avg_ach > 1 and t["achievement"] < avg_ach * 0.85 and t["process"] >= 55:
                # 添加风险团队
                alerts["risk_teams"].append(
                    {
                        "team_id": t["team_id"],
                        "team_name": t["team_name"],
                        "topic_title": t["topic_title"],
                        "achievement": t["achievement"],
                        "process": t["process"],
                        "topic_avg_achievement": round(avg_ach, 2),
                        "note": "成果分低于同课题平均水平且过程分不低（非历史退步，仅风险提示）",
                    }
                )

    # 大纲列表（阶段趋势）
    outline_ids = sorted({t["outline_id"] for t in team_snapshots if t["outline_id"] is not None})
    # 创建大纲列表
    outlines_meta = []
    # 遍历大纲ID
    for oid in outline_ids:
        # 获取指标点
        inds = (
            IndicatorPoint.query.filter_by(outline_id=int(oid))
            .order_by(IndicatorPoint.sort_order, IndicatorPoint.id)
            .all()
        )
        # 获取课程大纲
        ol = CourseOutline.query.get(int(oid))
        # 创建标签
        label = ""
        # 课程大纲存在
        if ol:
            # 添加课程大纲名称
            label = (ol.course_name or ol.title or "").strip() or f"大纲{oid}"
        else:
            # 添加大纲ID
            label = f"大纲{oid}"
        # 添加大纲元数据
        outlines_meta.append({"outline_id": int(oid), "label": label, "indicator_count": len(inds)})

    # 获取趋势大纲ID
    if outline_id_for_trend is None and outline_ids:
        # 设置趋势大纲ID
        outline_id_for_trend = outline_ids[0]
    # 趋势大纲ID不为空
    elif outline_id_for_trend is not None:
        try:
            # 转换趋势大纲ID
            outline_id_for_trend = int(outline_id_for_trend)
        except (TypeError, ValueError):
            # 设置趋势大纲ID
            outline_id_for_trend = outline_ids[0] if outline_ids else None
        # 趋势大纲ID不在大纲ID列表中
        if outline_id_for_trend not in outline_ids:
            # 设置趋势大纲ID
            outline_id_for_trend = outline_ids[0] if outline_ids else None
    # 创建阶段趋势
    stage_trends_by_outline = {}
    # 遍历大纲ID
    for oid in outline_ids:
        # 获取阶段任务
        tasks = (
            StageTask.query.filter_by(outline_id=int(oid))
            .order_by(StageTask.deadline, StageTask.id)
            .all()
        )
        # 创建任务标签
        task_labels = [(t.title or f"任务{t.id}")[:40] for t in tasks]
        # 创建团队系列
        team_series = []
        # 创建总分列表
        sums = [0.0] * len(tasks)
        # 创建计数列表
        counts = [0] * len(tasks)
        # 遍历团队快照
        for t in team_snapshots:
            # 团队大纲ID不等于当前大纲ID
            if t["outline_id"] != oid:
                continue
            # 创建对齐得分列表
            scores_align = []
            # 遍历阶段任务
            for task in tasks:
                # 获取任务提交
                sub = TaskSubmission.query.filter_by(task_id=task.id, team_id=t["team_id"]).first()
                # 任务提交存在且评分不为空
                if sub and sub.review_score is not None:
                    val = float(sub.review_score)
                    scores_align.append(val)
                else:
                    scores_align.append(None)
            # 遍历对齐得分列表
            for i, val in enumerate(scores_align):
                # 评分不为空
                if val is not None:
                    # 添加总分
                    sums[i] += val
                    # 添加计数
                    counts[i] += 1
            # 添加团队系列
            team_series.append(
                {
                    "team_id": t["team_id"],
                    "team_name": t["team_name"],
                    "scores": scores_align,
                }
            )
        # 创建班级平均分列表
        class_avg = []
        # 遍历阶段任务
        for i in range(len(tasks)):
            # 计数不为空
            if counts[i]:
                # 添加班级平均分
                class_avg.append(round(sums[i] / counts[i], 2))
            else:
                class_avg.append(None)
        # 添加阶段趋势
        stage_trends_by_outline[str(oid)] = {
            "outline_id": int(oid),
            "task_labels": task_labels,
            "class_avg_per_task": class_avg,
            "team_series": team_series,
        }

    # 获取选定趋势
    selected_trend = (
        stage_trends_by_outline.get(str(outline_id_for_trend)) if outline_id_for_trend else None
    )

    # 指标点：按 outline 分桶
    heatmaps_by_outline = {}
    # 创建指标点雷达
    indicator_radar_by_outline = {}
    # 创建课程目标
    course_objectives_by_outline = {}

    # 遍历大纲ID
    for oid in outline_ids:
        # 获取指标点
        inds = (
            IndicatorPoint.query.filter_by(outline_id=int(oid))
            .order_by(IndicatorPoint.sort_order, IndicatorPoint.id)
            .all()
        )
        # 获取指标点ID列表
        ind_ids = [i.id for i in inds]
        # 获取指标点标签列表
        ind_labels = [
            ((i.indicator_no or "") + " " + (i.description or i.name or "")).strip()[:60] for i in inds
        ]
        # 团队热力图行
        heat_rows = []
        # 创建指标点总分列表
        sum_by_ind = defaultdict(float)
        # 创建指标点计数列表
        cnt_by_ind = defaultdict(int)
        # 遍历团队快照
        for t in team_snapshots:
            # 团队大纲ID不等于当前大纲ID或指标映射不存在
            if t["outline_id"] != oid or not t["indicator_map"]:
                continue
            # 创建得分列表
            row_scores = []
            # 遍历指标点ID
            for iid in ind_ids:
                # 获取指标点ID字符串
                sid = str(iid)
                # 获取指标点映射
                raw = t["indicator_map"].get(sid)
                # 指标点映射不存在
                if raw is None:
                    raw = t["indicator_map"].get(iid)
                # 指标点映射不存在
                if raw is None:
                    # 添加得分列表
                    row_scores.append(None)
                else:
                    # 计算得分
                    v = round(float(raw), 2)
                    # 添加得分列表
                    row_scores.append(v)
                    # 添加指标点总分
                    sum_by_ind[iid] += v
                    # 添加指标点计数
                    cnt_by_ind[iid] += 1
            # 得分列表不为空
            if any(x is not None for x in row_scores):
                # 添加团队得分列表
                heat_rows.append(
                    {"team_id": t["team_id"], "team_name": t["team_name"], "scores": row_scores}
                )

        # 创建雷达平均分列表
        radar_avg = []
        # 遍历指标点ID
        for iid in ind_ids:
            if cnt_by_ind[iid]:
                # 计算雷达平均分
                radar_avg.append(round(sum_by_ind[iid] / cnt_by_ind[iid], 2))
            else:
                radar_avg.append(None)

        # 课程目标：按 course_objective 加权（组内指标点 weight）
        obj_team_vals = defaultdict(list)
        # 遍历团队快照
        for t in team_snapshots:
            # 团队大纲ID不等于当前大纲ID或指标映射不存在
            if t["outline_id"] != oid or not t["indicator_map"]:
                continue
            # 创建对象得分列表
            obj_scores = defaultdict(lambda: {"w": 0.0, "ws": 0.0})
            # 遍历指标点
            for ind in inds:
                # 创建对象键
                key = (ind.course_objective or "").strip() or "（未填写课程目标）"
                # 获取指标点ID字符串
                sid = str(ind.id)
                raw = t["indicator_map"].get(sid)
                # 指标点映射不存在
                if raw is None:
                    # 获取指标点ID
                    raw = t["indicator_map"].get(ind.id)
                if raw is None:
                    continue
                # 计算权重
                wt = float(ind.weight or 0) or 1.0
                # 添加对象得分
                obj_scores[key]["w"] += wt
                # 添加对象得分权重
                obj_scores[key]["ws"] += wt * float(raw)
            # 遍历对象得分列表
            for key, agg in obj_scores.items():
                # 权重大于0
                if agg["w"] > 0:
                    obj_team_vals[key].append(agg["ws"] / agg["w"])
        # 创建课程目标列表
        course_objectives = []
        # 遍历对象得分列表
        for obj, vals in sorted(obj_team_vals.items(), key=lambda x: x[0]):
            # 添加课程目标
            course_objectives.append(
                {
                    "objective": obj,
                    "avg_across_teams": round(mean(vals), 2) if vals else None,
                    "team_count": len(vals),
                }
            )
        # 添加指标点热力图
        heatmaps_by_outline[str(oid)] = {
            "outline_id": int(oid),
            "indicator_ids": ind_ids,
            "indicator_labels": ind_labels,
            "rows": heat_rows,
        }
        # 添加指标点雷达
        indicator_radar_by_outline[str(oid)] = {
            "outline_id": int(oid),
            "indicator_ids": ind_ids,
            "indicator_labels": ind_labels,
            "avg_scores": radar_avg,
        }
        # 添加课程目标
        course_objectives_by_outline[str(oid)] = {"outline_id": int(oid), "items": course_objectives}

    return {
        "scope": scope,
        "operator_role": operator.role,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "outlines_for_trend": outlines_meta,
        "selected_outline_id_for_trend": outline_id_for_trend,
        "stage_trend_selected": selected_trend,
        "stage_trends_by_outline": stage_trends_by_outline,
        "overview": overview,
        "topic_comparison": topic_comparison[:30],
        "class_ranking": class_ranking,
        "scatter_process_vs_achievement": scatter,
        "correlation_process_achievement": corr,
        "alerts": alerts,
        "heatmaps_by_outline": heatmaps_by_outline,
        "indicator_radar_by_outline": indicator_radar_by_outline,
        "course_objectives_by_outline": course_objectives_by_outline,
        "thresholds": {
            "low_score": 60,
            "member_variance_std": 12,
            "risk_achievement_ratio": 0.85,
            "risk_process_min": 55,
        },
    }
#导出成绩分析 Excel（指标点×阶段任务表头结构）。
def build_grade_analysis_report_excel(
    operator_id, outline_id_for_trend=None, achieve_expect=None
):

    from app.common.exception import BusinessError

    operator = _must_teacher(operator_id)
    if operator.role == "teacher" and not operator.class_id:
        raise BusinessError("未绑定班级，无法导出达成计算表", 403)
    # 收集有效数据
    payload = _collect_payload(operator)
    # 获取大纲ID列表
    outline_ids = sorted(
        {int(m["outline_id"]) for m in payload["member_rows"] if m.get("outline_id") is not None}
    )
    if not outline_ids:
        raise BusinessError("暂无团队选题或课程大纲数据，无法导出", 400)
    # 获取趋势大纲ID
    oid = None
    if outline_id_for_trend is not None:
        try:
            oid = int(outline_id_for_trend)
        except (TypeError, ValueError):
            oid = None
    if oid is None or oid not in outline_ids:
        oid = outline_ids[0]
        
    scope_label = "全校已通过审核团队" if operator.role == "admin" else "本班已通过审核团队"

    return build_workbook_from_outline_data(
        oid,
        payload["team_snapshots"],
        payload["member_rows"],
        scope_label,
        achieve_expect=achieve_expect,
    )
