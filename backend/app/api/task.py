"""任务：创建、修改、删除、提交、审核、反馈等 REST 入口，业务在 task_service。"""
from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from app.common.decorators import role_required
from app.common.exception import BusinessError
from app.common.response import success
from app.services.task_service import (
    complete_feedback,
    create_stage_task,
    create_team_member_task,
    delete_team_member_task,
    delete_stage_task,
    get_team_member_task_file_path,
    get_submission_file_path,
    get_task_progress,
    get_team_task_panel,
    list_stage_tasks,
    list_tasks_for_student,
    list_my_team_member_tasks,
    overdue_reminders,
    reject_submission,
    review_team_member_task,
    reply_submission,
    run_task_submission_file_check,
    submit_task,
    submit_team_member_task,
    update_stage_task,
    withdraw_team_member_task,
    withdraw_submission,
)
from app.utils.upload_util import save_upload_file

task_bp = Blueprint("task", __name__, url_prefix="/api/tasks")

# 创建任务
@task_bp.post("")
@role_required("teacher")
def create_task_api():
    user_id = int(get_jwt_identity())
    item = create_stage_task(user_id, request.get_json(silent=True) or {})
    return success("任务创建成功", item.to_dict())

# 修改任务
@task_bp.put("/<int:task_id>")
@role_required("teacher")
def update_task_api(task_id):
    user_id = int(get_jwt_identity())
    item = update_stage_task(user_id, task_id, request.get_json(silent=True) or {})
    return success("任务修改成功", item.to_dict())

# 删除任务
@task_bp.delete("/<int:task_id>")
@role_required("teacher")
def delete_task_api(task_id):
    user_id = int(get_jwt_identity())
    delete_stage_task(user_id, task_id)
    return success("任务删除成功")

# 获取任务列表
@task_bp.get("")
@jwt_required()
def list_task_api():
    role = get_jwt().get("role", "")
    user_id = int(get_jwt_identity())
    # 如果用户是学生，则获取学生任务列表，否则获取教师任务列表
    if role == "student":
        data = list_tasks_for_student(user_id)
    elif role == "admin":
        raise BusinessError("管理员无权访问阶段任务", 403)
    else:
        outline_id = request.args.get("outline_id", type=int)
        data = list_stage_tasks(user_id, outline_id=outline_id)
    return success("查询成功", data)

# 提交任务
@task_bp.post("/<int:task_id>/submit")
@role_required("student")
def submit_task_api(task_id):
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取内容
    content = request.form.get("content", "")
    # 获取文件
    files = request.files.getlist("files")
    # 初始化文件路径列表
    file_paths = []
    # 遍历文件
    for f in files:
        # 如果文件不存在或者文件名不存在，则跳过
        if not f or not f.filename:
            continue
        # 保存文件
        saved_path = save_upload_file(f, "task_files", allowed_exts=None)
        # 添加文件路径
        file_paths.append({"stored_path": saved_path, "original_name": f.filename})
    # 提交任务
    item = submit_task(user_id, task_id, content=content, file_paths=file_paths)
    # 返回成功信息
    return success("任务提交成功", item.to_dict())

# 收回任务
@task_bp.post("/<int:task_id>/withdraw")
@role_required("student")
def withdraw_task_api(task_id):
    user_id = int(get_jwt_identity())
    item = withdraw_submission(user_id, task_id)
    return success("任务撤回成功", item.to_dict())

# 小组任务完成面板
@task_bp.get("/team-panel")
@role_required("teacher")
def team_task_panel_api():
    user_id = int(get_jwt_identity())
    team_id = request.args.get("team_id", type=int)
    if not team_id:
        raise BusinessError("请指定团队", 400)
    outline_id = request.args.get("outline_id", type=int)
    data = get_team_task_panel(user_id, team_id, outline_id=outline_id)
    return success("查询成功", data)

# 获取逾期提醒
@task_bp.get("/reminders/overdue")
@role_required("teacher")
def overdue_reminder_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", overdue_reminders(user_id))

# 获取任务进度
@task_bp.get("/<int:task_id>/progress")
@role_required("teacher")
def task_progress_api(task_id):
    user_id = int(get_jwt_identity())
    return success("查询成功", get_task_progress(user_id, task_id))

# 下载提交文件
@task_bp.get("/submissions/<int:submission_id>/files/<int:file_index>")
@role_required("teacher")
def download_submission_file_api(submission_id, file_index):
    file_path, original_name = get_submission_file_path(submission_id, file_index)
    return send_file(file_path, as_attachment=True, download_name=original_name)


@task_bp.get("/submissions/<int:submission_id>/files/<int:file_index>/doc-check")
@role_required("teacher")
def check_submission_file_api(submission_id, file_index):
    user_id = int(get_jwt_identity())
    return success("查重完成", run_task_submission_file_check(user_id, submission_id, file_index))

# 回复提交
@task_bp.post("/submissions/<int:submission_id>/reply")
@role_required("teacher")
def reply_submission_api(submission_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    item = reply_submission(
        user_id,
        submission_id,
        body.get("feedback", ""),
        body.get("review_score"),
        body.get("feedback_completed"),
        body.get("review_indicator_scores"),
        body.get("member_scores"),
    )
    return success("回复成功", item.to_dict())

# 驳回提交
@task_bp.post("/submissions/<int:submission_id>/reject")
@role_required("teacher")
def reject_submission_api(submission_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    item = reject_submission(user_id, submission_id, body.get("feedback", ""))
    return success("驳回成功", item.to_dict())

# 反馈已完成
@task_bp.post("/submissions/<int:submission_id>/feedback-complete")
@role_required("teacher")
def complete_feedback_api(submission_id):
    user_id = int(get_jwt_identity())
    item = complete_feedback(user_id, submission_id)
    return success("反馈已完成", item.to_dict())

# 创建队内任务
@task_bp.post("/team-member")
@role_required("student")
def create_team_member_task_api():
    user_id = int(get_jwt_identity())
    item = create_team_member_task(user_id, request.get_json(silent=True) or {})
    return success("队内任务发布成功", item)

# 获取队内任务列表
@task_bp.get("/team-member")
@role_required("student")
def list_team_member_task_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", list_my_team_member_tasks(user_id))

# 提交队内任务
@task_bp.post("/team-member/<int:task_id>/submit")
@role_required("student")
def submit_team_member_task_api(task_id):
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取内容
    content = request.form.get("content", "")
    # 获取文件
    files = request.files.getlist("files")
    # 初始化文件路径列表
    file_paths = []
    # 遍历文件
    for f in files:
        # 如果文件不存在或者文件名不存在，则跳过
        if not f or not f.filename:
            continue    
        # 保存文件
        saved_path = save_upload_file(f, "team_member_task_files", allowed_exts=None)
        # 添加文件路径
        file_paths.append({"stored_path": saved_path, "original_name": f.filename})
    # 提交队内任务
    item = submit_team_member_task(user_id, task_id, content=content, file_paths=file_paths)
    # 返回成功信息
    return success("提交成功", item)

# 收回队内任务
@task_bp.post("/team-member/<int:task_id>/withdraw")
@role_required("student")
def withdraw_team_member_task_api(task_id):
    user_id = int(get_jwt_identity())
    item = withdraw_team_member_task(user_id, task_id)
    return success("撤回成功", item)

# 审核队内任务
@task_bp.post("/team-member/<int:task_id>/review")
@role_required("student")
def review_team_member_task_api(task_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    item = review_team_member_task(user_id, task_id, body.get("action", ""), body.get("feedback", ""))
    return success("审核成功", item)

# 下载队内任务文件
@task_bp.get("/team-member/<int:task_id>/files/<int:file_index>")
@role_required("student")
def download_team_member_task_file_api(task_id, file_index):
    user_id = int(get_jwt_identity())
    file_path, original_name = get_team_member_task_file_path(user_id, task_id, file_index)
    return send_file(file_path, as_attachment=True, download_name=original_name)

# 删除队内任务
@task_bp.delete("/team-member/<int:task_id>")
@role_required("student")
def delete_team_member_task_api(task_id):
    user_id = int(get_jwt_identity())
    delete_team_member_task(user_id, task_id)
    return success("删除成功")
