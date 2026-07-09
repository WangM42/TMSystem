"""班级：班级信息、班级成员等业务逻辑。"""
from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.class_model import ClassModel
from app.models.user import User


# 获取班级列表
def list_classes():
    return [item.to_dict() for item in ClassModel.query.order_by(ClassModel.id.desc()).all()]

# 创建班级
def create_class(payload):
    # 清理班级名称
    class_name = (payload.get("class_name") or "").strip()
    # 清理专业
    major = (payload.get("major") or "").strip()
    # 清理年级
    grade = (payload.get("grade") or "").strip()
    # 班级名称为空
    if not class_name:
        # 抛出错误
        raise BusinessError("班级名称不能为空", 400)
    # 班级名称重复
    if ClassModel.query.filter_by(class_name=class_name).first():
        # 抛出错误
        raise BusinessError("班级名称不可重复", 409)
    # 创建班级
    item = ClassModel(class_name=class_name, major=major, grade=grade)
    # 添加班级到数据库
    db.session.add(item)
    # 提交事务
    db.session.commit()
    # 返回班级
    return item

# 更新班级
def update_class(class_id, payload):
    # 获取班级
    item = ClassModel.query.get(class_id)
    # 班级不存在
    if not item:
        raise BusinessError("班级不存在", 404)
    # 清理班级名称
    class_name = payload.get("class_name")
    if class_name is not None:
        # 清理班级名称
        class_name = class_name.strip()
        # 班级名称为空
        if not class_name:
            raise BusinessError("班级名称不能为空", 400)
        # 班级名称重复
        if ClassModel.query.filter(ClassModel.class_name == class_name, ClassModel.id != class_id).first():
            raise BusinessError("班级名称不可重复", 409)
        # 设置班级名称
        item.class_name = class_name
    # 清理专业
    if payload.get("major") is not None:
        # 清理专业
        major = (payload.get("major") or "").strip()
        # 专业为空
        if not major:
            raise BusinessError("专业不能为空", 400)
        # 设置专业
        item.major = major
    # 清理年级
    if payload.get("grade") is not None:
        item.grade = (payload.get("grade") or "").strip()
    # 提交事务
    db.session.commit()
    return item

# 删除班级
def delete_class(class_id):
    # 获取班级
    item = ClassModel.query.get(class_id)
    # 班级不存在
    if not item:
        raise BusinessError("班级不存在", 404)
    # 获取班级成员数量
    member_count = User.query.filter_by(class_id=class_id).count()
    # 班级成员数量大于0
    if member_count > 0:
        raise BusinessError("班级下存在学生，禁止删除", 400)
    # 删除班级
    db.session.delete(item)
    # 提交事务
    db.session.commit()

# 获取班级成员
def get_class_members(class_id):
    # 获取班级
    item = ClassModel.query.get(class_id)
    # 班级不存在
    if not item:
        raise BusinessError("班级不存在", 404)
    # 获取班级成员
    members = (
        User.query.filter_by(class_id=class_id)
        .order_by(User.id.desc())
        .all()
    )
    return [m.to_dict() for m in members]
