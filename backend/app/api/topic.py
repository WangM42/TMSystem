"""课题：大纲管理、指标点管理、课题发布、选题审核、统计导出等 REST 入口，业务在 topic_service。"""
from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.common.decorators import role_required
from app.common.exception import BusinessError
from app.common.pagination import parse_pagination_args
from app.common.response import success
from app.services.topic_service import (
    commit_outline_import,
    commit_indicators_import,
    cancel_topic_selection,
    create_indicator,
    create_or_update_outline,
    create_topic,
    assign_topic_to_team,
    export_outline_indicator_list_excel,
    export_topic_selection_stats_excel,
    export_topics_list_excel,
    export_all_topic_data_excel,
    delete_indicator,
    delete_topic,
    delete_outline,
    import_indicators_from_excel,
    commit_outline_word_import,
    preview_outline_from_word_deepseek,
    preview_indicators_from_excel,
    import_outline_from_excel,
    preview_outline_from_excel,
    indicator_template_bytes,
    outline_template_bytes,
    list_indicators,
    list_outlines,
    get_student_selected_outline,
    get_student_selection,
    list_topic_selections,
    list_topics,
    review_topic_selection,
    submit_topic_selection,
    update_indicator,
    update_topic,
)
from app.models.user import User
from app.utils.upload_util import save_upload_file

topic_bp = Blueprint("topic", __name__, url_prefix="/api/topic")

# 获取大纲列表
@topic_bp.get("/outlines")
@jwt_required()
def get_outlines():
    user_id = int(get_jwt_identity())
    if "page" not in request.args and "page_size" not in request.args:
        return success("查询成功", list_outlines(user_id, page=1, page_size=100000))
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_outlines(user_id, page=page, page_size=page_size))

# 获取我的选定大纲
@topic_bp.get("/outlines/my-selected")
@role_required("student")
def get_my_selected_outline():
    user_id = int(get_jwt_identity())
    return success("查询成功", get_student_selected_outline(user_id))


# 获取我的选题
@topic_bp.get("/selections/my")
@role_required("student")
def get_my_selection():
    user_id = int(get_jwt_identity())
    return success("查询成功", get_student_selection(user_id))

# 保存大纲
@topic_bp.post("/outlines")
@role_required("teacher")
def upsert_outline():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    source_name = (user.name or user.username) if user else "teacher"
    return success("保存成功", create_or_update_outline(request.get_json(silent=True) or {}, source_name).to_dict())

# 删除大纲
@topic_bp.delete("/outlines/<int:outline_id>")
@role_required("teacher")
def remove_outline(outline_id):
    user_id = int(get_jwt_identity())
    delete_outline(user_id, outline_id)
    return success("删除成功")

# 导入大纲Excel
@topic_bp.post("/outlines/import-excel")
@role_required("teacher")
def import_outline_excel():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取用户
    user = User.query.get(user_id)
    # 获取来源名称
    source_name = (user.name or user.username) if user else "teacher"
    # 保存文件
    file_path = save_upload_file(request.files.get("file"), "outline")
    # 预览大纲
    data = preview_outline_from_excel(file_path, source_name)
    # 返回成功信息
    return success("预览成功", data)

# 提交大纲Excel
@topic_bp.post("/outlines/import-excel/commit")
@role_required("teacher")
def commit_outline_excel():
    body = request.get_json(silent=True) or {}
    data = commit_outline_import(body.get("token", ""))
    return success("导入成功", data)

# 直接导入大纲Excel
@topic_bp.post("/outlines/import-excel/direct")
@role_required("teacher")
def import_outline_excel_direct():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取用户
    user = User.query.get(user_id)
    # 获取来源名称
    source_name = (user.name or user.username) if user else "teacher"
    # 保存文件
    file_path = save_upload_file(request.files.get("file"), "outline")
    # 导入大纲
    count = import_outline_from_excel(file_path, source_name)
    # 返回成功信息
    return success("导入成功", {"count": count})

# 预览大纲 Word AI 解析结果
@topic_bp.post("/outlines/import-word")
@role_required("teacher")
def import_outline_word():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    source_name = (user.name or user.username) if user else "teacher"
    file_path = save_upload_file(request.files.get("file"), "outline", allowed_exts=(".docx",))
    data = preview_outline_from_word_deepseek(file_path, source_name)
    return success("AI 识别完成", data)

# 确认导入 Word AI 解析结果
@topic_bp.post("/outlines/import-word/commit")
@role_required("teacher")
def commit_outline_word():
    body = request.get_json(silent=True) or {}
    data = commit_outline_word_import(body.get("token", ""))
    return success("Word AI 导入成功", data)

# 获取大纲模板
@topic_bp.get("/outlines/template")
@role_required("teacher")
def outline_template():
    # 获取大纲模板
    buf = outline_template_bytes()
    # 返回文件
    return send_file(
        buf,
        as_attachment=True,
        download_name="outline_template.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 获取指标点列表（可选 outline_id：仅该课程大纲下的指标点）
@topic_bp.get("/indicators")
@jwt_required()
def get_indicators():
    outline_id = request.args.get("outline_id", type=int)
    return success("查询成功", list_indicators(outline_id))

# 新增指标点
@topic_bp.post("/indicators")
@role_required("teacher")
def add_indicator():
    item = create_indicator(request.get_json(silent=True) or {})
    return success("新增成功", item.to_dict())

# 修改指标点
@topic_bp.put("/indicators/<int:indicator_id>")
@role_required("teacher")
def edit_indicator(indicator_id):
    item = update_indicator(indicator_id, request.get_json(silent=True) or {})
    return success("编辑成功", item.to_dict())

# 删除指标点
@topic_bp.delete("/indicators/<int:indicator_id>")
@role_required("teacher")
def remove_indicator(indicator_id):
    delete_indicator(indicator_id)
    return success("删除成功")

# 导入指标点Excel（表单字段 outline_id 必填）
@topic_bp.post("/indicators/import-excel")
@role_required("teacher")
def import_indicator_excel():
    outline_id = request.form.get("outline_id", type=int)
    if not outline_id:
        raise BusinessError("请选择课程大纲（outline_id）后再导入指标点", 400)
    file_path = save_upload_file(request.files.get("file"), "indicator")
    count = import_indicators_from_excel(file_path, outline_id)
    return success("导入成功", {"count": count})

# 预览指标点Excel（表单字段 outline_id 必填）
@topic_bp.post("/indicators/import-excel/preview")
@role_required("teacher")
def preview_indicator_excel():
    outline_id = request.form.get("outline_id", type=int)
    if not outline_id:
        raise BusinessError("请选择课程大纲（outline_id）后再预览导入", 400)
    file_path = save_upload_file(request.files.get("file"), "indicator")
    data = preview_indicators_from_excel(file_path, outline_id)
    return success("预览成功", data)


# 提交指标点Excel
@topic_bp.post("/indicators/import-excel/commit")
@role_required("teacher")
def commit_indicator_excel():
    # 获取请求数据
    body = request.get_json(silent=True) or {}
    # 提交指标点
    data = commit_indicators_import(body.get("token", ""))
    return success("导入成功", data)

# 获取指标点模板
@topic_bp.get("/indicators/template")
@role_required("teacher")
def indicator_template():
    # 获取指标点模板
    buf = indicator_template_bytes()
    # 返回文件
    return send_file(
        buf,
        as_attachment=True,
        download_name="indicator_template.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 获取课题列表
@topic_bp.get("/topics")
@jwt_required()
def get_topics():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    page, page_size = parse_pagination_args(request.args)
    # 获取请求数据
    filters = {
        "user_id": user_id,
        "keyword": (request.args.get("keyword") or "").strip(),
        "category": (request.args.get("category") or "").strip(),
        "difficulty": (request.args.get("difficulty") or "").strip(),
        "outline_id": (request.args.get("outline_id") or "").strip(),
        "page": page,
        "page_size": page_size,
    }
    return success("查询成功", list_topics(filters))

# 导出课题列表
@topic_bp.get("/topics/export")
@role_required("teacher", "admin")
def export_topics():
    stream, filename = export_topics_list_excel()
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 导出选题统计
@topic_bp.get("/selections/export")
@role_required("teacher", "admin")
def export_topic_selection_stats():
    stream, filename = export_topic_selection_stats_excel()
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 导出大纲指标点列表
@topic_bp.get("/outlines-indicators/export")
@role_required("teacher", "admin")
def export_outline_indicator_list():
    stream, filename = export_outline_indicator_list_excel()
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 导出所有课题数据
@topic_bp.get("/export-all")
@role_required("teacher", "admin")
def export_all_topic_data():
    stream, filename = export_all_topic_data_excel()
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 发布课题
@topic_bp.post("/topics")
@role_required("teacher")
def add_topic():
    user_id = int(get_jwt_identity())
    item = create_topic(user_id, request.get_json(silent=True) or {})
    return success("发布课题成功", item.to_dict())

# 分配课题到团队
@topic_bp.post("/topics/<int:topic_id>/assign-team")
@role_required("teacher")
def assign_topic_team_api(topic_id):
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取请求数据
    body = request.get_json(silent=True) or {}
    # 获取团队ID
    team_id = int(body.get("team_id") or 0)
    # 如果团队ID不存在，则抛出错误
    if not team_id:
        raise BusinessError("请选择团队", 400)
    # 分配课题到团队
    item = assign_topic_to_team(user_id, topic_id, team_id)
    # 返回成功信息
    return success("分配成功", item.to_dict())

# 修改课题
@topic_bp.put("/topics/<int:topic_id>")
@role_required("teacher")
def edit_topic(topic_id):
    user_id = int(get_jwt_identity())
    item = update_topic(user_id, topic_id, request.get_json(silent=True) or {})
    return success("编辑成功", item.to_dict())

# 删除课题
@topic_bp.delete("/topics/<int:topic_id>")
@role_required("teacher")
def remove_topic(topic_id):
    user_id = int(get_jwt_identity())
    delete_topic(user_id, topic_id)
    return success("删除成功")

# 提交选题
@topic_bp.post("/selections")
@role_required("student")
def submit_selection():
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    item = submit_topic_selection(user_id, int(body.get("topic_id")))
    return success("提交选题成功", item.to_dict())

# 撤销选题
@topic_bp.post("/selections/cancel")
@role_required("student")
def cancel_selection():
    user_id = int(get_jwt_identity())
    item = cancel_topic_selection(user_id)
    return success("撤销成功", item.to_dict())

# 获取选题列表
@topic_bp.get("/selections")
@role_required("teacher", "admin")
def get_selections():
    user_id = int(get_jwt_identity())
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_topic_selections(user_id, page=page, page_size=page_size))

# 审核选题
@topic_bp.post("/selections/<int:selection_id>/review")
@role_required("teacher")
def review_selection(selection_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    item = review_topic_selection(user_id, selection_id, body.get("action"), body.get("reason", ""))
    return success("审核完成", item.to_dict())
