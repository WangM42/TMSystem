"""后端启动与运维入口：创建 Flask 应用、注册 CLI 命令"""
from app import create_app
from app.extensions.database import db
from app.models import User
from dotenv import load_dotenv

load_dotenv()

app = create_app()


def _init_schema():
    """根据 ORM 模型在数据库中创建缺失的表（不自动删改已有表结构）。"""
    with app.app_context():
        db.create_all()


@app.cli.command("init-db")
def init_db():
    """首次部署：建表。"""
    _init_schema()
    print("Database initialized.")


@app.cli.command("migrate-doc-check-shingles")
def migrate_doc_check_shingles():
    """将 doc_check_doc.shingles_json 扩为 LONGTEXT（修复大文档入库失败）。"""
    from sqlalchemy import inspect, text

    with app.app_context():
        insp = inspect(db.engine)
        if not insp.has_table("doc_check_doc"):
            db.create_all()
            print("doc_check_doc created.")
            return
        col = insp.get_columns("doc_check_doc")
        shingles = next((c for c in col if c["name"] == "shingles_json"), None)
        if shingles:
            col_type = str(shingles.get("type", "")).upper()
            if "LONGTEXT" in col_type:
                print("shingles_json already LONGTEXT, skip.")
                return
        db.session.execute(
            text(
                "ALTER TABLE doc_check_doc "
                "MODIFY COLUMN shingles_json LONGTEXT NOT NULL"
            )
        )
        db.session.commit()
        print("doc_check_doc.shingles_json migrated to LONGTEXT.")


@app.cli.command("migrate-task-member-score")
def migrate_task_member_score():
    """创建阶段任务个人评分表（如不存在）。"""
    with app.app_context():
        db.create_all()
        print("task_member_score table ensured.")


@app.cli.command("migrate-achievement-member-score")
def migrate_achievement_member_score():
    """创建成果队员个人评分表（如不存在）。"""
    with app.app_context():
        db.create_all()
        print("achievement_member_score table ensured.")


@app.cli.command("migrate-attendance-checkin-code")
def migrate_attendance_checkin_code():
    """为签到规则表添加签到码字段（如不存在）。"""
    from sqlalchemy import inspect, text

    with app.app_context():
        db.create_all()
        insp = inspect(db.engine)
        if not insp.has_table("attendance_rule"):
            print("attendance_rule table created.")
            return
        columns = {c["name"] for c in insp.get_columns("attendance_rule")}
        if "checkin_code" in columns:
            print("attendance_rule.checkin_code already exists, skip.")
            return
        db.session.execute(
            text(
                "ALTER TABLE attendance_rule "
                "ADD COLUMN checkin_code VARCHAR(50) NOT NULL DEFAULT ''"
            )
        )
        db.session.commit()
        print("attendance_rule.checkin_code column added.")


@app.cli.command("migrate-stage-task-allow-withdraw")
def migrate_stage_task_allow_withdraw():
    """为阶段任务表添加是否允许收回字段（如不存在）。"""
    from sqlalchemy import inspect, text

    with app.app_context():
        db.create_all()
        insp = inspect(db.engine)
        if not insp.has_table("stage_task"):
            print("stage_task table created.")
            return
        columns = {c["name"] for c in insp.get_columns("stage_task")}
        if "allow_withdraw" in columns:
            print("stage_task.allow_withdraw already exists, skip.")
            return
        db.session.execute(
            text(
                "ALTER TABLE stage_task "
                "ADD COLUMN allow_withdraw BOOLEAN NOT NULL DEFAULT TRUE"
            )
        )
        db.session.commit()
        print("stage_task.allow_withdraw column added.")


@app.cli.command("seed-admin")
def seed_admin():
    """若不存在用户名为 admin 的账号则创建管理员（默认密码 123456）。"""
    from flask_bcrypt import generate_password_hash

    username = "admin"
    existed = User.query.filter_by(username=username).first()
    if existed:
        print("Admin already exists (username=%s)." % username)
        return

    pwd = "123456"
    user = User(
        username=username,
        student_no=username,
        name="系统管理员",
        password=generate_password_hash(pwd).decode("utf-8"),
        role="admin",
        phone=None,
        avatar_path=None,
        is_active=True,
        class_id=None,
    )
    db.session.add(user)
    db.session.commit()
    print("Admin created: username=%s password=%s" % (username, pwd))


if __name__ == "__main__":
    # 开发调试：监听所有网卡，便于局域网访问
    app.run(host="0.0.0.0", port=5000)
