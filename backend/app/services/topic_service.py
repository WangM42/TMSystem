"""课题：课程大纲、指标点、课题、选题等业务逻辑。"""
import io
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from uuid import uuid4

import pandas as pd
from docx import Document
from sqlalchemy import text

from app.common.exception import BusinessError
from app.common.pagination import build_legacy_list_data, build_pagination_data, parse_pagination_args
from app.extensions.database import db
from app.models.team import Team, TeamMember
from app.models.topic import CourseOutline, IndicatorPoint, Topic, TopicSelection
from app.models.user import User
# 指标点导入缓存
INDICATOR_IMPORT_CACHE = {}
# 课程大纲导入缓存
OUTLINE_IMPORT_CACHE = {}
# Word AI 大纲导入预览缓存
OUTLINE_WORD_IMPORT_CACHE = {}

# 获取第一个非空值
def _first_non_empty(row, keys):
    for key in keys:
        value = row.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""

# 获取课程大纲列表
def list_outlines(user_id=None, page=1, page_size=10):
    # 获取课程大纲查询
    query = CourseOutline.query
    # 用户ID不为空，则过滤课程大纲
    if user_id is not None:
        # 获取用户
        user = User.query.get(user_id)
        # 用户是教师，则过滤课程大纲
        if user and user.role == "teacher":
            # 获取用户名称列表
            owner_names = {(user.name or "").strip(), (user.username or "").strip()}
            # 获取用户名称列表
            owner_names = {name for name in owner_names if name}
            # 用户名称列表不为空，则过滤课程大纲
            if owner_names:
                query = query.filter(CourseOutline.source_type.in_(list(owner_names)))
            # 用户名称列表为空，则过滤课程大纲
            else:
                query = query.filter(CourseOutline.id == -1)
    pagination = query.order_by(CourseOutline.id.desc()).paginate(
        page=page, per_page=page_size, error_out=False
    )
    page_items = [o.to_dict() for o in pagination.items]
    return {
        "items": page_items,
        "page": pagination.page,
        "page_size": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
        "list": page_items,
        "rows": page_items,
    }

# 获取学生选定的课程大纲
def get_student_selected_outline(user_id):
    # 获取学生团队
    try:
        team, _ = _get_team_of_student(user_id)
    except BusinessError:
        # 获取学生团队失败，则返回空
        return None
    # 学生团队不存在，则返回空
    if not team:
        return None
    # 获取学生选定的课程大纲
    selection = (
        TopicSelection.query.filter_by(team_id=team.id)
        .filter(TopicSelection.status.in_(["approved", "pending"]))
        .order_by(TopicSelection.id.desc())
        .first()
    )
    # 学生选定的课程大纲不存在，则返回空
    if not selection or not selection.topic_id:
        return None
    # 获取学生选定的课题
    topic = Topic.query.get(selection.topic_id)
    # 学生选定的课题不存在，则返回空
    if not topic or not topic.outline_id:
        return None
    # 获取学生选定的课程大纲
    outline = CourseOutline.query.get(topic.outline_id)
    # 学生选定的课程大纲不存在，则返回空
    return outline.to_dict() if outline else None

# 获取学生选定的课题
def get_student_selection(user_id):
    # 获取学生团队
    try:
        team, _ = _get_team_of_student(user_id)
    except BusinessError:
        # 获取学生团队失败
        return None
    # 学生团队不存在
    if not team:
        return None
    # 获取学生选定的课程大纲
    selection = TopicSelection.query.filter_by(team_id=team.id).first()
    # 学生选定的课程大纲不存在
    if not selection:
        return None
    # 获取学生选定的课题
    data = selection.to_dict()
    # 获取学生选定的课题
    topic = Topic.query.get(selection.topic_id) if selection.topic_id else None
    # 学生选定的课题存在，则更新数据
    if topic:
        # 获取学生选定的课题
        topic_dict = topic.to_dict()
        data.update(
            {
                "topic_title": topic_dict.get("title", ""),
                "topic_category": topic_dict.get("category", ""),
                "topic_difficulty": topic_dict.get("difficulty", ""),
                "topic_deadline": topic_dict.get("deadline", ""),
                "outline_id": topic_dict.get("outline_id"),
                "outline_course_name": topic_dict.get("outline_course_name", ""),
                "indicator_names": topic_dict.get("indicator_names", []),
            }
        )
    # 学生选定的课题不存在，则更新数据
    else:
        data.update(
            {
                "topic_title": "",
                "topic_category": "",
                "topic_difficulty": "",
                "topic_deadline": "",
                "outline_id": None,
                "outline_course_name": "",
                "indicator_names": [],
            }
        )
    # 设置团队名称
    data["team_name"] = team.team_name if team else ""
    # 返回数据
    return data

# 创建或更新课程大纲
def create_or_update_outline(payload, source_name=""):
    # 获取课程大纲ID
    outline_id = payload.get("id")
    # 获取课程名称
    course_name = (payload.get("course_name") or "").strip()
    # 获取课程代码
    course_code = (payload.get("course_code") or "").strip()
    # 获取学分
    credits_raw = payload.get("credits")
    # 获取总学时
    total_hours_raw = payload.get("total_hours")
    # 获取课程简介
    course_intro = (payload.get("course_intro") or "").strip()
    # 获取标题
    title = (payload.get("title") or course_name).strip()
    # 获取内容
    content = (payload.get("content") or course_intro).strip()
    # 获取来源类型
    source_type = (source_name or payload.get("source_type") or "online").strip()
    # 课程名称不存在
    if not course_name:
        raise BusinessError("课程名称不能为空", 400)
    # 获取学分
    credits = float(credits_raw) if credits_raw not in (None, "") else None
    # 获取总学时
    total_hours = int(total_hours_raw) if total_hours_raw not in (None, "") else None
    # 课程大纲ID存在，则更新课程大纲
    if outline_id:
        # 获取课程大纲
        outline = CourseOutline.query.get(outline_id)
        if not outline:
            raise BusinessError("课程大纲不存在", 404)
        outline.course_name = course_name
        outline.course_code = course_code
        outline.credits = credits
        outline.total_hours = total_hours
        outline.course_intro = course_intro
        outline.title = title
        outline.content = content
        outline.source_type = source_type
    else:
        outline = CourseOutline(
            course_name=course_name,
            course_code=course_code,
            credits=credits,
            total_hours=total_hours,
            course_intro=course_intro,
            title=title,
            content=content,
            source_type=source_type,
        )
        db.session.add(outline)
    db.session.commit()
    return outline


def _extract_word_text(file_path):
    if not file_path or not os.path.isfile(file_path):
        raise BusinessError("Word 文件不存在", 404)
    ext = os.path.splitext(file_path)[1].lower()
    if ext != ".docx":
        raise BusinessError("仅支持 .docx Word 文档", 400)
    try:
        doc = Document(file_path)
    except Exception as exc:
        raise BusinessError(f"Word 文档解析失败：{exc}", 400) from exc
    parts = []
    for p in doc.paragraphs:
        text_val = (p.text or "").strip()
        if text_val:
            parts.append(text_val)
    for table in doc.tables:
        for row in table.rows:
            row_text = []
            for cell in row.cells:
                text_val = (cell.text or "").strip()
                if text_val:
                    row_text.append(text_val)
            if row_text:
                parts.append(" | ".join(row_text))
    text_content = "\n".join(parts).strip()
    if len(text_content) < 20:
        raise BusinessError("Word 文档内容过少，无法解析课程大纲", 400)
    return text_content[:20000]


def _json_from_deepseek_text(text_value):
    raw = (text_value or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.S)
        if not match:
            raise BusinessError("DeepSeek 未返回有效 JSON", 502)
        return json.loads(match.group(0))


def _call_deepseek_for_outline(word_text):
    api_key = (os.getenv("DEEPSEEK_API_KEY") or os.getenv("DEEPSEEK_API_KEY2") or "").strip()
    if not api_key:
        raise BusinessError("未配置 DEEPSEEK_API_KEY 或 DEEPSEEK_API_KEY2，无法使用 Word AI 导入", 500)
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    endpoint = f"{base_url}/chat/completions"
    schema_hint = {
        "outline": {
            "course_name": "课程名称，必填",
            "course_code": "课程编号，可为空",
            "credits": "学分，数字或空",
            "total_hours": "总学时，整数或空",
            "course_intro": "课程简介/大纲内容",
            "title": "大纲标题，可与课程名称一致",
            "content": "完整课程大纲正文",
        },
        "indicators": [
            {
                "indicator_no": "指标点编号",
                "description": "指标点描述，必填",
                "course_objective": "所属课程目标",
                "capability_dimension": "关联能力维度",
                "weight": "权重百分比，0-100",
                "sort_order": "排序号，整数",
            }
        ],
    }
    timeout_seconds = int(os.getenv("DEEPSEEK_TIMEOUT_SECONDS", "90"))
    payload = {
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是课程大纲结构化抽取助手。只返回严格 JSON，不要 Markdown。"
                    "根据用户提供的 Word 文本抽取新增课程大纲和指标点所需数据。"
                    "指标点权重总和不要超过100；没有明确权重时可按指标点数量平均分配。"
                ),
            },
            {
                "role": "user",
                "content": (
                    "请按以下 JSON 结构返回：\n"
                    f"{json.dumps(schema_hint, ensure_ascii=False)}\n\n"
                    "Word 文本如下：\n"
                    f"{word_text}"
                ),
            },
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise BusinessError(f"DeepSeek 调用失败：{detail or exc.reason}", 502) from exc
    except TimeoutError as exc:
        raise BusinessError(f"DeepSeek 请求超时（{timeout_seconds}s），请稍后重试", 504) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        if "timed out" in str(reason).lower():
            raise BusinessError(f"DeepSeek 请求超时（{timeout_seconds}s），请稍后重试", 504) from exc
        raise BusinessError(f"DeepSeek 请求失败：{reason}", 502) from exc
    data = json.loads(body)
    content = (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
    )
    return _json_from_deepseek_text(content)


def _normalize_deepseek_outline_payload(data):
    outline_data = data.get("outline") if isinstance(data, dict) else None
    if not isinstance(outline_data, dict):
        raise BusinessError("DeepSeek 返回缺少 outline 对象", 502)
    course_name = (outline_data.get("course_name") or outline_data.get("title") or "").strip()
    if not course_name:
        raise BusinessError("DeepSeek 返回缺少课程名称", 502)
    indicators_data = data.get("indicators") or []
    if not isinstance(indicators_data, list):
        raise BusinessError("DeepSeek 返回 indicators 格式无效", 502)
    indicators = []
    for idx, row in enumerate(indicators_data, start=1):
        if not isinstance(row, dict):
            continue
        description = (row.get("description") or row.get("name") or "").strip()
        if not description:
            continue
        try:
            weight = float(row.get("weight") or 0)
        except (TypeError, ValueError):
            weight = 0.0
        try:
            sort_order = int(float(row.get("sort_order") or idx))
        except (TypeError, ValueError):
            sort_order = idx
        indicators.append(
            {
                "indicator_no": (row.get("indicator_no") or "").strip(),
                "description": description,
                "course_objective": (row.get("course_objective") or "").strip(),
                "capability_dimension": (row.get("capability_dimension") or "").strip(),
                "weight": max(0.0, weight),
                "sort_order": sort_order,
            }
        )
    if indicators and sum(float(i["weight"] or 0) for i in indicators) <= 0:
        avg = round(100.0 / len(indicators), 2)
        for item in indicators:
            item["weight"] = avg
    total_weight = sum(float(i["weight"] or 0) for i in indicators)
    if total_weight > 100 + 1e-6:
        scale = 100.0 / total_weight
        for item in indicators:
            item["weight"] = round(float(item["weight"] or 0) * scale, 2)
    return {
        "outline": {
            "course_name": course_name,
            "course_code": (outline_data.get("course_code") or "").strip(),
            "credits": outline_data.get("credits"),
            "total_hours": outline_data.get("total_hours"),
            "course_intro": (outline_data.get("course_intro") or outline_data.get("content") or "").strip(),
            "title": (outline_data.get("title") or course_name).strip(),
            "content": (outline_data.get("content") or outline_data.get("course_intro") or "").strip(),
        },
        "indicators": indicators,
    }


def _optional_float(value, field_name):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise BusinessError(f"{field_name}必须为数字", 502)


def _optional_int(value, field_name):
    if value in (None, ""):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        raise BusinessError(f"{field_name}必须为整数", 502)


def _create_outline_with_indicators(outline_payload, indicators, source_name=""):
    outline = CourseOutline(
        course_name=outline_payload["course_name"],
        course_code=outline_payload["course_code"],
        credits=_optional_float(outline_payload["credits"], "学分"),
        total_hours=_optional_int(outline_payload["total_hours"], "总学时"),
        course_intro=outline_payload["course_intro"],
        title=outline_payload["title"] or outline_payload["course_name"],
        content=outline_payload["content"] or outline_payload["course_intro"],
        source_type=(source_name or "word-ai").strip(),
    )
    db.session.add(outline)
    db.session.flush()
    indicator_rows = []
    for row in indicators:
        indicator_rows.append(
            IndicatorPoint(
                outline_id=outline.id,
                indicator_no=row["indicator_no"] or None,
                description=row["description"],
                course_objective=row["course_objective"],
                capability_dimension=row["capability_dimension"],
                name=row["description"],
                weight=row["weight"],
                sort_order=row["sort_order"],
            )
        )
    db.session.add_all(indicator_rows)
    db.session.commit()
    return outline, indicator_rows


def preview_outline_from_word_deepseek(file_path, source_name=""):
    word_text = _extract_word_text(file_path)
    raw_data = _call_deepseek_for_outline(word_text)
    data = _normalize_deepseek_outline_payload(raw_data)
    outline_payload = data["outline"]
    indicators = data["indicators"]
    token = uuid4().hex
    OUTLINE_WORD_IMPORT_CACHE[token] = {
        "outline": outline_payload,
        "indicators": indicators,
        "source_name": (source_name or "word-ai").strip(),
    }
    total_weight = sum(float(item.get("weight") or 0) for item in indicators)
    course_intro = outline_payload.get("course_intro") or ""
    return {
        "token": token,
        "outline": {
            "course_name": outline_payload["course_name"],
            "course_code": outline_payload.get("course_code") or "",
            "credits": outline_payload.get("credits"),
            "total_hours": outline_payload.get("total_hours"),
            "course_intro": course_intro,
            "course_intro_preview": course_intro[:300] + ("..." if len(course_intro) > 300 else ""),
        },
        "indicators": indicators,
        "indicator_count": len(indicators),
        "total_weight": round(total_weight, 2),
    }


def commit_outline_word_import(token):
    cached = OUTLINE_WORD_IMPORT_CACHE.get(token)
    if not cached:
        raise BusinessError("导入预览已过期，请重新上传", 400)
    outline_payload = cached.get("outline") or {}
    indicators = cached.get("indicators") or []
    if not outline_payload.get("course_name"):
        raise BusinessError("预览数据无效，请重新上传", 400)
    outline, indicator_rows = _create_outline_with_indicators(
        outline_payload,
        indicators,
        cached.get("source_name") or "word-ai",
    )
    OUTLINE_WORD_IMPORT_CACHE.pop(token, None)
    return {
        "outline": outline.to_dict(),
        "indicator_count": len(indicator_rows),
        "indicators": [item.to_dict() for item in indicator_rows],
    }


def import_outline_from_word_deepseek(file_path, source_name=""):
    preview = preview_outline_from_word_deepseek(file_path, source_name)
    return commit_outline_word_import(preview["token"])

# 删除课程大纲
def delete_outline(user_id, outline_id):
    # 获取课程大纲
    outline = CourseOutline.query.get(outline_id)
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    # 获取来源类型
    source_name = (outline.source_type or "").strip()
    # 获取用户名称列表
    owner_names = {(user.name or "").strip(), (user.username or "").strip()}
    # 获取旧来源类型列表
    legacy_sources = {"online", "excel", "word"}
    if user.role != "admin" and source_name not in owner_names and source_name not in legacy_sources:
        raise BusinessError("仅上传该大纲的老师本人或管理员可删除", 403)
    # 解除指标点与课程大纲的关联
    db.session.execute(
        text("UPDATE indicator_point SET outline_id = NULL WHERE outline_id = :outline_id"),
        {"outline_id": outline_id},
    )
    # 删除课程大纲
    db.session.execute(
        text("DELETE FROM course_outline WHERE id = :outline_id"),
        {"outline_id": outline_id},
    )
    db.session.commit()

# 从Excel导入课程大纲
def import_outline_from_excel(file_path, source_name=""):
    # 读取Excel文件
    df = pd.read_excel(file_path, engine="openpyxl").fillna("")
    # 获取行数据
    rows = df.to_dict(orient="records")
    # 如果行数据为空，则抛出错误
    if not rows:
        raise BusinessError("Excel 无有效数据", 400)
    # 创建数量
    created = 0
    # 遍历行数据
    for row in rows:
        course_name = _first_non_empty(row, ["course_name", "课程名称", "课程名", "title", "大纲标题"])
        if not course_name:
            continue
        course_code = _first_non_empty(row, ["course_code", "课程代码", "课程编号"])
        credits_text = _first_non_empty(row, ["credits", "学分"])
        total_hours_text = _first_non_empty(row, ["total_hours", "总学时", "学时"])
        course_intro = _first_non_empty(row, ["course_intro", "课程简介", "简介", "content", "大纲内容"])
        # 获取学分
        credits = float(credits_text) if credits_text else None
        # 获取总学时
        total_hours = int(float(total_hours_text)) if total_hours_text else None
        # 添加课程大纲
        db.session.add(
            CourseOutline(
                course_name=course_name,
                course_code=course_code,
                credits=credits,
                total_hours=total_hours,
                course_intro=course_intro,
                title=course_name,
                content=course_intro,
                source_type=(source_name or "excel"),
            )
        )
        # 增加创建数量
        created += 1
    # 提交事务
    db.session.commit()
    return created

# 预览课程大纲从Excel
def preview_outline_from_excel(file_path, source_name=""):
    # 读取Excel文件
    df = pd.read_excel(file_path, engine="openpyxl").fillna("")
    # 获取行数据
    rows = df.to_dict(orient="records")
    # 行数据为空
    if not rows:
        raise BusinessError("Excel 无有效数据", 400)
    # 创建有效行列表
    valid_rows = []
    # 创建错误行列表
    error_rows = []
    # 遍历行数据
    for idx, row in enumerate(rows, start=2):
        course_name = _first_non_empty(row, ["course_name", "课程名称", "课程名", "title", "大纲标题"])
        course_code = _first_non_empty(row, ["course_code", "课程代码", "课程编号"])
        credits_text = _first_non_empty(row, ["credits", "学分"])
        total_hours_text = _first_non_empty(row, ["total_hours", "总学时", "学时"])
        course_intro = _first_non_empty(row, ["course_intro", "课程简介", "简介", "content", "大纲内容"])
        reason = ""
        credits = None
        total_hours = None
        if not course_name:
            reason = "课程名称不能为空"
        try:
            credits = float(credits_text) if credits_text else None
        except Exception:
            reason = reason or "学分必须为数字"
        try:
            total_hours = int(float(total_hours_text)) if total_hours_text else None
        except Exception:
            reason = reason or "总学时必须为数字"
        item = {
            "row_no": idx,
            "course_name": course_name,
            "course_code": course_code,
            "credits": credits,
            "total_hours": total_hours,
            "course_intro": course_intro,
            "source_type": (source_name or "excel"),
        }
        if reason:
            item["error"] = reason
            error_rows.append(item)
        else:
            valid_rows.append(item)
    # 生成token
    token = uuid4().hex
    # 设置缓存
    OUTLINE_IMPORT_CACHE[token] = {"valid_rows": valid_rows, "error_rows": error_rows}
    return {
        "token": token,
        "total": len(rows),
        "valid_count": len(valid_rows),
        "error_count": len(error_rows),
        "valid_rows": valid_rows[:50],
        "error_rows": error_rows[:50],
    }

# 提交课程大纲导入
def commit_outline_import(token):
    # 获取缓存
    cached = OUTLINE_IMPORT_CACHE.get(token)
    # 缓存不存在
    if not cached:
        raise BusinessError("导入预览已过期，请重新上传", 400)
    # 获取有效行列表
    valid_rows = cached.get("valid_rows", [])
    # 有效行列表为空
    if not valid_rows:
        raise BusinessError("无可导入数据", 400)
    db.session.add_all(
        [
            CourseOutline(
                course_name=row["course_name"],
                course_code=row["course_code"],
                credits=row["credits"],
                total_hours=row["total_hours"],
                course_intro=row["course_intro"],
                title=row["course_name"],
                content=row["course_intro"],
                source_type=row["source_type"],
            )
            for row in valid_rows
        ]
    )
    db.session.commit()
    return {
        "imported_count": len(valid_rows),
        "error_count": len(cached.get("error_rows", [])),
    }

# 获取指标点列表
def list_indicators(outline_id=None):
    q = IndicatorPoint.query
    if outline_id is not None:
        q = q.filter(IndicatorPoint.outline_id == int(outline_id))
    rows = q.order_by(IndicatorPoint.sort_order.asc(), IndicatorPoint.id.asc())
    return [r.to_dict() for r in rows]


# 检查指标点总权重（按课程大纲分别累计，同一 outline 下合计不超过 100%）
def _check_weight_total(outline_id, exclude_id=None, new_weight=None):
    q = IndicatorPoint.query
    if outline_id is None:
        q = q.filter(IndicatorPoint.outline_id.is_(None))
    else:
        q = q.filter(IndicatorPoint.outline_id == outline_id)
    if exclude_id:
        q = q.filter(IndicatorPoint.id != exclude_id)
    total = sum(float(item.weight or 0) for item in q.all())
    if new_weight is not None:
        total += float(new_weight)
    if total > 100 + 1e-6:
        raise BusinessError("同一课程大纲下指标点总权重不能超过100%", 400)


# 创建指标点
def create_indicator(payload):
    # 获取描述
    description = (payload.get("description") or payload.get("name") or "").strip()
    # 描述不存在
    if not description:
        raise BusinessError("指标点描述不能为空", 400)
    outline_id_raw = payload.get("outline_id")
    if outline_id_raw in (None, ""):
        raise BusinessError("请选择所属课程大纲", 400)
    outline = CourseOutline.query.get(int(outline_id_raw))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    # 获取权重
    weight = float(payload.get("weight") or 0)
    # 检查权重总和
    _check_weight_total(outline.id, new_weight=weight)
    # 创建指标点
    item = IndicatorPoint(
        outline_id=outline.id,
        indicator_no=(payload.get("indicator_no") or "").strip() or None,
        description=description,
        course_objective=(payload.get("course_objective") or "").strip(),
        capability_dimension=(payload.get("capability_dimension") or "").strip(),
        name=description,
        sort_order=int(payload.get("sort_order") or 0),
        weight=weight,
    )
    db.session.add(item)
    db.session.commit()
    return item


# 更新指标点
def update_indicator(indicator_id, payload):
    # 获取指标点
    item = IndicatorPoint.query.get(indicator_id)
    # 指标点不存在
    if not item:
        raise BusinessError("指标点不存在", 404)
    # 获取名称
    name = payload.get("name")
    # 获取描述
    description = payload.get("description")
    # 获取权重
    weight = payload.get("weight")
    if name is not None:
        item.name = name.strip()
    if description is not None:
        item.description = description.strip()
        item.name = description.strip()
    if payload.get("indicator_no") is not None:
        item.indicator_no = (payload.get("indicator_no") or "").strip() or None
    if payload.get("course_objective") is not None:
        item.course_objective = (payload.get("course_objective") or "").strip()
    if payload.get("capability_dimension") is not None:
        item.capability_dimension = (payload.get("capability_dimension") or "").strip()
    if payload.get("sort_order") is not None:
        item.sort_order = int(payload.get("sort_order"))
    if payload.get("outline_id") is not None:
        oid = payload.get("outline_id")
        item.outline_id = int(oid) if oid else None
    if weight is not None:
        # 检查权重总和
        _check_weight_total(
            item.outline_id,
            exclude_id=indicator_id,
            new_weight=float(weight),
        )
        item.weight = float(weight)
    db.session.commit()
    return item

# 删除指标点
def delete_indicator(indicator_id):
    item = IndicatorPoint.query.get(indicator_id)
    if not item:
        raise BusinessError("指标点不存在", 404)
    db.session.delete(item)
    db.session.commit()

# 从Excel导入指标点（写入指定课程大纲）
def import_indicators_from_excel(file_path, outline_id):
    outline = CourseOutline.query.get(int(outline_id))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    df = pd.read_excel(file_path, engine="openpyxl").fillna("")
    rows = df.to_dict(orient="records")
    if not rows:
        raise BusinessError("Excel 无有效数据", 400)
    existing_total = sum(
        float(i.weight or 0)
        for i in IndicatorPoint.query.filter_by(outline_id=outline.id).all()
    )
    to_create = []
    for idx, row in enumerate(rows, start=2):
        indicator_no = _first_non_empty(row, ["指标点编号", "编号", "indicator_no"])
        description = _first_non_empty(row, ["指标点描述", "description", "指标点名称", "name"])
        objective = _first_non_empty(row, ["所属课程目标", "课程目标", "course_objective"])
        capability_dim = _first_non_empty(row, ["关联能力维度", "能力维度", "capability_dimension"])
        weight_text = _first_non_empty(row, ["weight", "权重"])
        sort_text = _first_non_empty(row, ["sort_order", "排序", "指标点编号", "编号"])
        weight = float(weight_text) if weight_text else 0
        sort_order = int(float(sort_text)) if sort_text else 0
        if not description:
            raise BusinessError(f"第{idx}行 指标点描述不能为空", 400)
        existing_total += weight
        if existing_total > 100 + 1e-6:
            raise BusinessError("导入后该课程大纲下指标点总权重超过100%", 400)
        to_create.append(
            IndicatorPoint(
                outline_id=outline.id,
                indicator_no=indicator_no or None,
                description=description,
                course_objective=objective,
                capability_dimension=capability_dim,
                name=description,
                weight=weight,
                sort_order=sort_order,
            )
        )
    db.session.add_all(to_create)
    db.session.commit()
    return len(to_create)


# 预览指标点从Excel
def preview_indicators_from_excel(file_path, outline_id):
    outline = CourseOutline.query.get(int(outline_id))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    df = pd.read_excel(file_path, engine="openpyxl").fillna("")
    rows = df.to_dict(orient="records")
    if not rows:
        raise BusinessError("Excel 无有效数据", 400)
    existing_total = sum(
        float(i.weight or 0)
        for i in IndicatorPoint.query.filter_by(outline_id=outline.id).all()
    )
    valid_rows = []
    error_rows = []
    for idx, row in enumerate(rows, start=2):
        description = _first_non_empty(row, ["指标点描述", "description", "指标点名称", "name"])
        indicator_no = _first_non_empty(row, ["指标点编号", "编号", "indicator_no"])
        objective = _first_non_empty(row, ["所属课程目标", "课程目标", "course_objective"])
        capability_dim = _first_non_empty(row, ["关联能力维度", "能力维度", "capability_dimension"])
        weight_raw = _first_non_empty(row, ["weight", "权重"])
        sort_raw = _first_non_empty(row, ["sort_order", "排序", "指标点编号", "编号"])
        reason = ""
        try:
            weight = float(weight_raw or 0)
        except Exception:
            weight = 0
            reason = "权重必须为数字"
        try:
            sort_order = int(float(sort_raw or 0))
        except Exception:
            sort_order = 0
            reason = reason or "排序/编号必须为整数"
        if not reason and not description:
            reason = "指标点描述不能为空"
        if not reason:
            if existing_total + weight > 100 + 1e-6:
                reason = "导入后该课程大纲下指标点总权重超过100%"
            else:
                existing_total += weight
        item = {
            "row_no": idx,
            "indicator_no": indicator_no,
            "description": description,
            "name": description,
            "course_objective": objective,
            "capability_dimension": capability_dim,
            "weight": weight,
            "sort_order": sort_order,
        }
        if reason:
            item["error"] = reason
            error_rows.append(item)
        else:
            valid_rows.append(item)
    token = uuid4().hex
    INDICATOR_IMPORT_CACHE[token] = {
        "valid_rows": valid_rows,
        "error_rows": error_rows,
        "outline_id": outline.id,
    }
    return {
        "token": token,
        "total": len(rows),
        "valid_count": len(valid_rows),
        "error_count": len(error_rows),
        "valid_rows": valid_rows[:50],
        "error_rows": error_rows[:50],
    }


# 提交指标点导入
def commit_indicators_import(token):
    cached = INDICATOR_IMPORT_CACHE.get(token)
    if not cached:
        raise BusinessError("导入预览已过期，请重新上传", 400)
    valid_rows = cached.get("valid_rows", [])
    if not valid_rows:
        raise BusinessError("无可导入数据", 400)
    outline_id = cached.get("outline_id")
    if not outline_id:
        raise BusinessError("导入数据缺少课程大纲信息，请重新预览", 400)
    outline = CourseOutline.query.get(int(outline_id))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    db.session.add_all(
        [
            IndicatorPoint(
                outline_id=outline.id,
                indicator_no=(row.get("indicator_no") or "").strip() or None,
                description=row.get("description") or row["name"],
                course_objective=row.get("course_objective", ""),
                capability_dimension=row.get("capability_dimension", ""),
                name=row.get("description") or row["name"],
                weight=row["weight"],
                sort_order=row["sort_order"],
            )
            for row in valid_rows
        ]
    )
    db.session.commit()
    return {
        "imported_count": len(valid_rows),
        "error_count": len(cached.get("error_rows", [])),
    }

# 指标点模板Excel
def indicator_template_bytes():
    # 创建字节流
    buf = io.BytesIO()
    # 创建DataFrame
    df = pd.DataFrame(
        [
            {
                "指标点编号": 1,
                "指标点描述": "能够完成需求分析并形成规范文档",
                "所属课程目标": "课程目标1：具备软件需求分析能力",
                "权重": 20,
                "关联能力维度": "工程知识, 问题分析",
            },
            {
                "指标点编号": 2,
                "指标点描述": "能够基于设计原则完成系统概要设计",
                "所属课程目标": "课程目标2：具备系统设计能力",
                "权重": 25,
                "关联能力维度": "设计/开发解决方案",
            },
        ]
    )
    df.to_excel(buf, index=False, engine="openpyxl")
    buf.seek(0)
    return buf

# 课程大纲模板Excel
def outline_template_bytes():
    # 创建字节流
    buf = io.BytesIO()
    # 创建DataFrame
    df = pd.DataFrame(
        [
            {
                "course_name": "软件工程课程设计",
                "course_code": "SE001",
                "credits": 3.0,
                "total_hours": 48,
                "course_intro": "本课程面向软件工程实践，强调团队协作与项目交付能力。",
            }
        ]
    )
    df.to_excel(buf, index=False, engine="openpyxl")
    buf.seek(0)
    return buf

# 创建课题
def create_topic(teacher_id, payload):
    teacher = User.query.get(teacher_id)
    if not teacher or teacher.role not in {"teacher", "admin"}:
        raise BusinessError("仅教师或管理员可发布课题", 403)
    title = (payload.get("title") or "").strip()
    if not title:
        raise BusinessError("课题标题不能为空", 400)
    outline_id = payload.get("outline_id")
    if not outline_id:
        raise BusinessError("请选择所属课程大纲", 400)
    outline = CourseOutline.query.get(int(outline_id))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    # 获取截止时间
    deadline = payload.get("deadline")
    # 转换截止时间
    deadline_dt = datetime.fromisoformat(deadline) if deadline else None
    # 创建课题
    topic = Topic(
        title=title,
        description=(payload.get("description") or "").strip(),
        category=(payload.get("category") or "").strip(),
        difficulty=(payload.get("difficulty") or "").strip(),
        outline_id=outline.id,
        max_teams=int(payload.get("max_teams") or 1),
        deadline=deadline_dt,
        teacher_id=teacher_id,
    )
    # 添加课题
    db.session.add(topic)
    # 提交事务
    db.session.commit()
    return topic

# 分配课题到团队
def assign_topic_to_team(operator_id, topic_id, team_id):
    operator = User.query.get(operator_id)
    if not operator or operator.role not in {"teacher", "admin"}:
        raise BusinessError("仅教师或管理员可分配课题", 403)
    topic = Topic.query.get(topic_id)
    if not topic:
        raise BusinessError("课题不存在", 404)
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    # 获取选题
    selection = TopicSelection.query.filter_by(team_id=team_id).first()
    if selection and selection.status == "approved" and selection.topic_id != topic_id:
        raise BusinessError("该团队已有已通过课题，无法重复分配", 400)
    # 获取已通过选题数量
    approved_count = TopicSelection.query.filter_by(topic_id=topic_id, status="approved").count()
    # 选题存在且状态为已通过，则减少已通过选题数量
    if selection and selection.topic_id == topic_id and selection.status == "approved":
        approved_count = max(0, approved_count - 1)
    if approved_count >= int(topic.max_teams or 1):
        raise BusinessError("课题人数已满，无法分配", 400)
    # 选题不存在，则创建选题
    if not selection:
        selection = TopicSelection(team_id=team_id, topic_id=topic_id, status="approved")
        db.session.add(selection)
    # 选题存在，则更新选题
    else:
        selection.topic_id = topic_id
        selection.status = "approved"
        selection.reject_reason = ""
    db.session.commit()
    return selection

# 更新课题
def update_topic(teacher_id, topic_id, payload):
    # 获取课题
    topic = Topic.query.get(topic_id)
    if not topic:
        raise BusinessError("课题不存在", 404)
    operator = User.query.get(teacher_id)
    if not operator or operator.role not in {"teacher", "admin"}:
        raise BusinessError("无权编辑该课题", 403)
    if payload.get("title") is not None:
        topic.title = payload.get("title").strip()
    if payload.get("description") is not None:
        topic.description = payload.get("description").strip()
    if payload.get("category") is not None:
        topic.category = payload.get("category").strip()
    if payload.get("difficulty") is not None:
        topic.difficulty = payload.get("difficulty").strip()
    if payload.get("outline_id") is not None:
        if not payload.get("outline_id"):
            raise BusinessError("请选择所属课程大纲", 400)
        outline = CourseOutline.query.get(int(payload.get("outline_id")))
        if not outline:
            raise BusinessError("课程大纲不存在", 404)
        topic.outline_id = outline.id
    # 获取最大团队数量
    if payload.get("max_teams") is not None:
        topic.max_teams = int(payload.get("max_teams"))
    # 获取截止时间
    if payload.get("deadline") is not None:
        topic.deadline = (
            datetime.fromisoformat(payload.get("deadline")) if payload.get("deadline") else None
        )
    # 提交事务
    db.session.commit()
    return topic

# 删除课题
def delete_topic(teacher_id, topic_id):
    topic = Topic.query.get(topic_id)
    if not topic:
        raise BusinessError("课题不存在", 404)
    operator = User.query.get(teacher_id)
    if not operator or operator.role not in {"teacher", "admin"}:
        raise BusinessError("无权删除该课题", 403)
    if TopicSelection.query.filter_by(topic_id=topic_id).filter(
        TopicSelection.status.in_(["pending", "approved"])
    ).count():
        raise BusinessError("课题已被选题，禁止删除", 400)
    db.session.delete(topic)
    db.session.commit()

# 获取课题列表
def list_topics(filters):
    user_id = filters.get("user_id")
    query = Topic.query
    if user_id:
        viewer = User.query.get(int(user_id))
        if viewer and viewer.role == "teacher":
            query = query.filter(Topic.teacher_id == viewer.id)
        elif viewer and viewer.role == "student":
            if not viewer.class_id:
                query = query.filter(Topic.id == -1)
            else:
                teacher_ids = [
                    item.id
                    for item in User.query.filter_by(role="teacher", class_id=viewer.class_id).all()
                ]
                if teacher_ids:
                    query = query.filter(Topic.teacher_id.in_(teacher_ids))
                else:
                    query = query.filter(Topic.id == -1)
    # 获取分类
    if filters.get("category"):
        # 设置分类
        query = query.filter(Topic.category == filters["category"])
    # 获取难度
    if filters.get("difficulty"):
        # 设置难度
        query = query.filter(Topic.difficulty == filters["difficulty"])
    keyword = (filters.get("keyword") or "").strip()
    if keyword:
        like = f"%{keyword}%"
        query = query.outerjoin(CourseOutline, CourseOutline.id == Topic.outline_id).filter(
            db.or_(Topic.title.like(like), CourseOutline.course_name.like(like))
        )
    # 按课程（课程大纲）筛选
    outline_id_raw = filters.get("outline_id")
    if outline_id_raw:
        try:
            oid = int(outline_id_raw)
        except (TypeError, ValueError):
            oid = None
        if oid is not None:
            query = query.filter(Topic.outline_id == oid)
    page = filters.get("page")
    page_size = filters.get("page_size")
    if page and page_size:
        pagination = query.order_by(Topic.id.desc()).paginate(
            page=int(page), per_page=int(page_size), error_out=False
        )
        items = pagination.items
    else:
        items = query.order_by(Topic.id.desc()).all()
    # 创建数据列表
    data = []
    # 遍历课题列表
    for topic in items:
        # 获取选题数量
        row = topic.to_dict()
        row["selected_count"] = TopicSelection.query.filter_by(
            topic_id=topic.id, status="approved"
        ).count()
        data.append(row)
    if page and page_size:
        return build_legacy_list_data(data, pagination.page, pagination.per_page, pagination.total)
    return data

# 导出课题列表Excel
def export_topics_list_excel():
    # 获取课题列表
    rows = list_topics({})
    # 创建数据行列表
    data_rows = []
    for row in rows:
        data_rows.append(
            {
                "课题ID": row.get("id"),
                "课题标题": row.get("title", ""),
                "课程名称": row.get("outline_course_name", ""),
                "分类": row.get("category", ""),
                "难度": row.get("difficulty", ""),
                "人数上限(队)": row.get("max_teams", 0),
                "已选团队数": row.get("selected_count", 0),
                "截止时间": row.get("deadline", ""),
                "课程大纲指标点": "、".join(row.get("indicator_names") or []),
            }
        )
    # 创建DataFrame
    df = pd.DataFrame(data_rows)
    # 创建字节流
    buf = io.BytesIO()
    # 导出Excel文件
    df.to_excel(buf, index=False, engine="openpyxl")
    # 设置指针到开始
    buf.seek(0)
    # 生成文件名
    filename = f"topics_list_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, filename

# 导出选题结果统计表Excel
def export_topic_selection_stats_excel():
    selections = TopicSelection.query.order_by(TopicSelection.id.desc()).all()
    data_rows = []
    for item in selections:
        team = Team.query.get(item.team_id)
        topic = Topic.query.get(item.topic_id) if item.topic_id else None
        data_rows.append(
            {
                "选题记录ID": item.id,
                "团队ID": item.team_id,
                "团队名称": team.team_name if team else "",
                "课题ID": item.topic_id,
                "课题标题": topic.title if topic else "",
                "课程名称": topic.outline.course_name if topic and topic.outline else "",
                "选题状态": item.status,
                "驳回原因": item.reject_reason or "",
                "提交时间": item.created_at.isoformat() if item.created_at else "",
            }
        )
    df = pd.DataFrame(data_rows)
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    buf.seek(0)
    filename = f"topic_selection_stats_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, filename

# 导出课程大纲及指标点清单Excel
def export_outline_indicator_list_excel():
    outlines = CourseOutline.query.order_by(CourseOutline.id.desc()).all()
    data_rows = []
    for outline in outlines:
        indicators = (
            IndicatorPoint.query.filter_by(outline_id=outline.id)
            .order_by(IndicatorPoint.sort_order.asc(), IndicatorPoint.id.asc())
            .all()
        )
        if not indicators:
            data_rows.append(
                {
                    "课程大纲ID": outline.id,
                    "课程名称": outline.course_name or outline.title,
                    "课程代码": outline.course_code or "",
                    "学分": outline.credits,
                    "总学时": outline.total_hours,
                    "指标点编号": "",
                    "指标点描述": "",
                    "所属课程目标": "",
                    "关联能力维度": "",
                    "权重(%)": "",
                    "排序": "",
                }
            )
            continue
        for indicator in indicators:
            data_rows.append(
                {
                    "课程大纲ID": outline.id,
                    "课程名称": outline.course_name or outline.title,
                    "课程代码": outline.course_code or "",
                    "学分": outline.credits,
                    "总学时": outline.total_hours,
                    "指标点编号": indicator.indicator_no or "",
                    "指标点描述": indicator.description or indicator.name or "",
                    "所属课程目标": indicator.course_objective or "",
                    "关联能力维度": indicator.capability_dimension or "",
                    "权重(%)": indicator.weight,
                    "排序": indicator.sort_order,
                }
            )
    df = pd.DataFrame(data_rows)
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    buf.seek(0)
    filename = f"outline_indicator_list_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, filename

# 导出所有课题数据Excel
def export_all_topic_data_excel():
    topics = list_topics({})
    topic_rows = []
    for row in topics:
        topic_rows.append(
            {
                "课题ID": row.get("id"),
                "课题标题": row.get("title", ""),
                "课程名称": row.get("outline_course_name", ""),
                "分类": row.get("category", ""),
                "难度": row.get("difficulty", ""),
                "人数上限(队)": row.get("max_teams", 0),
                "已选团队数": row.get("selected_count", 0),
                "截止时间": row.get("deadline", ""),
                "课程大纲指标点": "、".join(row.get("indicator_names") or []),
            }
        )
    topic_df = pd.DataFrame(topic_rows)

    selections = TopicSelection.query.order_by(TopicSelection.id.desc()).all()
    selection_rows = []
    for item in selections:
        team = Team.query.get(item.team_id)
        topic = Topic.query.get(item.topic_id) if item.topic_id else None
        selection_rows.append(
            {
                "选题记录ID": item.id,
                "团队ID": item.team_id,
                "团队名称": team.team_name if team else "",
                "课题ID": item.topic_id,
                "课题标题": topic.title if topic else "",
                "课程名称": topic.outline.course_name if topic and topic.outline else "",
                "选题状态": item.status,
                "驳回原因": item.reject_reason or "",
                "提交时间": item.created_at.isoformat() if item.created_at else "",
            }
        )
    selection_df = pd.DataFrame(selection_rows)

    outlines = CourseOutline.query.order_by(CourseOutline.id.desc()).all()
    outline_indicator_rows = []
    for outline in outlines:
        indicators = (
            IndicatorPoint.query.filter_by(outline_id=outline.id)
            .order_by(IndicatorPoint.sort_order.asc(), IndicatorPoint.id.asc())
            .all()
        )
        if not indicators:
            outline_indicator_rows.append(
                {
                    "课程大纲ID": outline.id,
                    "课程名称": outline.course_name or outline.title,
                    "课程代码": outline.course_code or "",
                    "学分": outline.credits,
                    "总学时": outline.total_hours,
                    "指标点编号": "",
                    "指标点描述": "",
                    "所属课程目标": "",
                    "关联能力维度": "",
                    "权重(%)": "",
                    "排序": "",
                }
            )
            continue
        for indicator in indicators:
            outline_indicator_rows.append(
                {
                    "课程大纲ID": outline.id,
                    "课程名称": outline.course_name or outline.title,
                    "课程代码": outline.course_code or "",
                    "学分": outline.credits,
                    "总学时": outline.total_hours,
                    "指标点编号": indicator.indicator_no or "",
                    "指标点描述": indicator.description or indicator.name or "",
                    "所属课程目标": indicator.course_objective or "",
                    "关联能力维度": indicator.capability_dimension or "",
                    "权重(%)": indicator.weight,
                    "排序": indicator.sort_order,
                }
            )
    outline_indicator_df = pd.DataFrame(outline_indicator_rows)

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        topic_df.to_excel(writer, index=False, sheet_name="课题列表")
        selection_df.to_excel(writer, index=False, sheet_name="选题结果统计表")
        outline_indicator_df.to_excel(writer, index=False, sheet_name="课程大纲及指标点清单")
    buf.seek(0)
    filename = f"topic_all_export_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, filename

# 获取学生团队
def _get_team_of_student(user_id):
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    if not binding:
        raise BusinessError("请先加入团队后再选题", 400)
    return Team.query.get(binding.team_id), binding

# 提交选题
def submit_topic_selection(user_id, topic_id):
    team, _binding = _get_team_of_student(user_id)
    topic = Topic.query.get(topic_id)
    if not topic:
        raise BusinessError("课题不存在", 404)
    student = User.query.get(user_id)
    if not student or student.role != "student":
        raise BusinessError("仅学生可选题", 403)
    if not student.class_id:
        raise BusinessError("当前学生未分配班级，无法选题", 400)
    teacher = User.query.get(topic.teacher_id) if topic.teacher_id else None
    if not teacher or teacher.role != "teacher" or teacher.class_id != student.class_id:
        raise BusinessError("仅可选择本班级老师发布的课题", 403)
    if topic.deadline and datetime.utcnow() > topic.deadline:
        raise BusinessError("已超过选题截止时间", 400)
    approved_count = TopicSelection.query.filter_by(topic_id=topic_id, status="approved").count()
    if approved_count >= topic.max_teams:
        raise BusinessError("课题人数已满", 400)
    # 获取选题
    selection = TopicSelection.query.filter_by(team_id=team.id).first()
    if not selection:
        selection = TopicSelection(team_id=team.id, topic_id=topic_id, status="pending")
        db.session.add(selection)
    else:
        if selection.status == "approved":
            raise BusinessError("一个团队仅允许一个已通过课题，无法再次提交", 400)
        selection.topic_id = topic_id
        selection.status = "pending"
        selection.reject_reason = ""
    db.session.commit()
    return selection

# 审核选题
def review_topic_selection(operator_id, selection_id, action, reason=""):
    # 获取选题
    selection = TopicSelection.query.get(selection_id)
    if not selection:
        raise BusinessError("选题记录不存在", 404)
    # 教师仅可审核本班团队的选题（管理员历史行为：仅可查看，不可审核——上层路由已限制）
    operator = User.query.get(operator_id)
    if not operator:
        raise BusinessError("无权操作", 403)
    if operator.role == "teacher":
        # 局部导入避免循环依赖
        from app.services.team_service import _teacher_can_access_team
        if not _teacher_can_access_team(operator, selection.team_id):
            raise BusinessError("无权审核非本班团队的选题", 403)
    if action == "approve":
        # 获取已通过选题数量
        approved_count = TopicSelection.query.filter_by(
            topic_id=selection.topic_id, status="approved"
        ).count()
        # 获取课题
        topic = Topic.query.get(selection.topic_id)
        if approved_count >= topic.max_teams:
            raise BusinessError("课题人数已满，无法通过", 400)
        selection.status = "approved"
        selection.reject_reason = ""
    elif action == "reject":
        selection.status = "rejected"
        selection.reject_reason = (reason or "").strip() or "审核未通过"
    else:
        raise BusinessError("审核动作非法", 400)
    db.session.commit()
    return selection

# 撤销选题
def cancel_topic_selection(user_id):
    # 获取学生团队
    team, _ = _get_team_of_student(user_id)
    # 获取选题
    selection = TopicSelection.query.filter_by(team_id=team.id).first()
    if not selection:
        raise BusinessError("当前无选题记录", 404)
    if selection.status == "approved":
        raise BusinessError("已通过选题不能撤销，请联系教师", 400)
    selection.status = "cancelled"
    db.session.commit()
    return selection

# 获取选题列表
def list_topic_selections(operator_id=None, page=None, page_size=None):
    # 获取选题列表（教师仅能看到本班团队的选题记录；管理员可查看全部）
    rows = TopicSelection.query.order_by(TopicSelection.id.desc()).all()
    # 教师 / 学生过滤：按团队成员的班级判定
    operator = User.query.get(operator_id) if operator_id is not None else None
    if operator and operator.role == "teacher":
        if not operator.class_id:
            return []
        # 局部导入避免循环依赖
        from app.services.team_service import _teacher_can_access_team
        rows = [r for r in rows if _teacher_can_access_team(operator, r.team_id)]
    # 创建数据列表
    data = []
    # 遍历选题列表
    for r in rows:
        item = r.to_dict()
        item["topic_title"] = r.topic.title if r.topic else ""
        item["team_name"] = Team.query.get(r.team_id).team_name if Team.query.get(r.team_id) else ""
        data.append(item)
    if page and page_size:
        total = len(data)
        start = max(int(page) - 1, 0) * int(page_size)
        end = start + int(page_size)
        return build_legacy_list_data(data[start:end], int(page), int(page_size), total)
    return data
