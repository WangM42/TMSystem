"""课程成果：上传/提交、队长与教师审核、成果库与优秀展示等 REST 入口，业务在 achievement_service。"""
from flask import Blueprint, Response, request, send_file
from flask_jwt_extended import get_jwt_identity

from app.common.decorators import role_required
from app.common.pagination import parse_pagination_args
from app.common.response import success
from app.services.achievement_service import (
    archive_achievement,
    delete_achievement,
    delete_achievement_from_library,
    delete_achievement_version,
    get_achievement_download,
    get_achievement_package_file_download,
    get_achievement_package_file_preview,
    get_achievement_preview,
    get_achievement_version_download,
    get_achievement_version_preview,
    get_my_achievement,
    list_member_achievement_submissions_for_leader,
    list_achievement_library,
    list_achievement_showcase,
    list_review_achievements,
    reject_achievement,
    reject_member_achievement_by_leader,
    receive_achievement_by_leader,
    receive_achievement_by_teacher,
    reupload_achievement,
    review_achievement,
    run_achievement_document_check,
    set_achievement_showcase,
    submit_achievement,
    submit_achievement_to_leader,
    upload_achievement_package,
    upload_achievement,
)
# 成果管理蓝图
achievement_bp = Blueprint("achievement", __name__, url_prefix="/api/achievements")

# 上传成果
@achievement_bp.post("/upload")
@role_required("student")
def upload_achievement_api():
    user_id = int(get_jwt_identity())
    file_storage = request.files.get("file")
    item = upload_achievement(user_id, file_storage)
    return success("上传成功", item.to_dict())

# 修改上传成果
@achievement_bp.put("/reupload")
@role_required("student")
def reupload_achievement_api():
    user_id = int(get_jwt_identity())
    file_storage = request.files.get("file")
    item = reupload_achievement(user_id, file_storage)
    return success("修改上传成功", item.to_dict())

# 上传成果包
@achievement_bp.post("/upload-package")
@role_required("student")
def upload_achievement_package_api():
    user_id = int(get_jwt_identity())
    files_map = {
        "document": request.files.get("document"),
        "source": request.files.get("source"),
        "video": request.files.get("video"),
        "ppt": request.files.get("ppt"),
    }
    item = upload_achievement_package(user_id, files_map)
    return success("成果包上传成功", item.to_dict())

# 提交成果
@achievement_bp.post("/submit")
@role_required("student")
def submit_achievement_api():
    user_id = int(get_jwt_identity())
    item = submit_achievement(user_id)
    return success("成果提交成功", item.to_dict())

# 提交成果给队长
@achievement_bp.post("/submit-to-leader")
@role_required("student")
def submit_achievement_to_leader_api():
    user_id = int(get_jwt_identity())
    item = submit_achievement_to_leader(user_id)
    return success("已提交给队长确认", item.to_dict())

# 队长接收成果
@achievement_bp.post("/leader-receive")
@role_required("student")
def leader_receive_achievement_api():
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    version_id = payload.get("version_id")
    item = receive_achievement_by_leader(user_id, version_id)
    return success("队长已接收成果", item.to_dict())

# 队长查看队员成果
@achievement_bp.get("/leader/member-submissions")
@role_required("student")
def leader_member_submissions_api():
    user_id = int(get_jwt_identity())
    data = list_member_achievement_submissions_for_leader(user_id)
    return success("查询成功", data)

# 队长驳回队员成果
@achievement_bp.post("/leader/member-submissions/<int:version_id>/reject")
@role_required("student")
def leader_reject_member_submission_api(version_id):
    user_id = int(get_jwt_identity())
    item = reject_member_achievement_by_leader(user_id, version_id)
    return success("队长已驳回队员成果", item.to_dict())

# 队员查看自己的成果
@achievement_bp.get("/me")
@role_required("student")
def my_achievement_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", get_my_achievement(user_id))

# 删除成果
@achievement_bp.delete("/<int:achievement_id>")
@role_required("student")
def delete_achievement_api(achievement_id):
    user_id = int(get_jwt_identity())
    delete_achievement(user_id, achievement_id)
    return success("删除成功")

# 删除成果版本
@achievement_bp.delete("/versions/<int:version_id>")
@role_required("student")
def delete_achievement_version_api(version_id):
    user_id = int(get_jwt_identity())
    delete_achievement_version(user_id, version_id)
    return success("历史版本删除成功")

# 教师查看成果审核列表
@achievement_bp.get("/review-list")
@role_required("teacher")
def review_list_api():
    user_id = int(get_jwt_identity())
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_review_achievements(user_id, page=page, page_size=page_size))

# 教师审核成果
@achievement_bp.post("/<int:achievement_id>/review")
@role_required("teacher")
def review_achievement_api(achievement_id):
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    item = review_achievement(user_id, achievement_id, payload)
    return success("审核成功", item.to_dict())

# 教师接收成果
@achievement_bp.post("/<int:achievement_id>/receive")
@role_required("teacher")
def receive_achievement_api(achievement_id):
    user_id = int(get_jwt_identity())
    item = receive_achievement_by_teacher(user_id, achievement_id)
    return success("老师已接收成果", item.to_dict())

# 教师驳回成果
@achievement_bp.post("/<int:achievement_id>/reject")
@role_required("teacher")
def reject_achievement_api(achievement_id):
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    item = reject_achievement(user_id, achievement_id, payload.get("comment", ""))
    return success("驳回成功", item.to_dict())

# 教师归档成果
@achievement_bp.post("/<int:achievement_id>/archive")
@role_required("teacher")
def archive_achievement_api(achievement_id):
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    item = archive_achievement(user_id, achievement_id, payload.get("category", ""))
    return success("成果归档成功", item.to_dict())

# 教师查看成果库
@achievement_bp.get("/library")
@role_required("teacher", "admin")
def achievement_library_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", list_achievement_library(user_id))


# 教师/管理员从成果库删除归档成果
@achievement_bp.delete("/library/<int:achievement_id>")
@role_required("teacher", "admin")
def delete_achievement_from_library_api(achievement_id):
    user_id = int(get_jwt_identity())
    delete_achievement_from_library(user_id, achievement_id)
    return success("已从成果库删除")


# 教师设置优秀成果展示
@achievement_bp.post("/<int:achievement_id>/showcase")
@role_required("teacher", "admin")
def set_achievement_showcase_api(achievement_id):
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    item = set_achievement_showcase(user_id, achievement_id, payload)
    return success("优秀成果展示设置成功", item.to_dict())

# 教师查看优秀成果展示
@achievement_bp.get("/showcase")
@role_required("teacher", "admin", "student")
def achievement_showcase_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", list_achievement_showcase(user_id))

# 教师下载成果
@achievement_bp.get("/<int:achievement_id>/download")
@role_required("teacher", "admin", "student")
def download_achievement_api(achievement_id):
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取文件键
    file_key = (request.args.get("file_key") or "").strip()
    # 有文件键则下载成果包的单个文件，否则下载成果文件
    if file_key:
        file_path, original_name = get_achievement_package_file_download(user_id, achievement_id, file_key)
    else:
        file_path, original_name = get_achievement_download(user_id, achievement_id)
    return send_file(file_path, as_attachment=True, download_name=original_name)

# 教师下载成果版本
@achievement_bp.get("/versions/<int:version_id>/download")
@role_required("teacher", "admin", "student")
def download_achievement_version_api(version_id):
    user_id = int(get_jwt_identity())
    file_path, original_name = get_achievement_version_download(user_id, version_id)
    return send_file(file_path, as_attachment=True, download_name=original_name)

# 教师预览成果版本
@achievement_bp.get("/versions/<int:version_id>/preview")
@role_required("teacher", "admin", "student")
def preview_achievement_version_api(version_id):
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取成果版本预览结果
    result = get_achievement_version_preview(user_id, version_id)
    # 如果模式为文本，则返回文本内容
    if result["mode"] == "text":
        return Response(result["content"], mimetype="text/plain; charset=utf-8")
    # 否则返回文件
    return send_file(
        result["file_path"],
        as_attachment=result["as_attachment"],
        download_name=result["download_name"],
    )

# 教师预览成果
@achievement_bp.get("/<int:achievement_id>/preview")
@role_required("teacher", "admin", "student")
def preview_achievement_api(achievement_id):
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取文件键
    file_key = (request.args.get("file_key") or "").strip()
    # 有文件键则预览成果包的单个文件，否则预览成果文件
    if file_key:
        result = get_achievement_package_file_preview(user_id, achievement_id, file_key)
    # 否则预览成果文件
    else:
        result = get_achievement_preview(user_id, achievement_id)
    # 如果模式为文本，则返回文本内容
    if result["mode"] == "text":
        return Response(result["content"], mimetype="text/plain; charset=utf-8")
    return send_file(
        result["file_path"],
        as_attachment=result["as_attachment"],
        download_name=result["download_name"],
    )


@achievement_bp.get("/<int:achievement_id>/doc-check")
@role_required("teacher", "admin")
def check_achievement_document_api(achievement_id):
    user_id = int(get_jwt_identity())
    return success("查重完成", run_achievement_document_check(user_id, achievement_id))


