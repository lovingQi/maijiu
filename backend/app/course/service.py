"""课程服务：CRUD、有序任务替换、指派（生成 TrainingAssignment）、我的课程进度。

进度复用 capability.service 的会话匹配逻辑，保证与定向训练完全一致。
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.capability.models import TrainingAssignment
from app.capability.service import _assignment_progress
from app.course.models import Course, CourseEnrollment, CourseTask, CourseTaskAssignment
from app.persona import registry


def _scene_name(key: str) -> str:
    s = registry.get_scene(key)
    return s.name if s else key


def _personality_name(key: str) -> str:
    p = registry.get_personality(key)
    return p.name if p else key


# ---------- 序列化 ----------


def _task_to_read(t: CourseTask) -> dict:
    return {
        "id": t.id,
        "order_index": t.order_index,
        "scene_key": t.scene_key,
        "scene_name": _scene_name(t.scene_key),
        "personality_key": t.personality_key,
        "personality_name": _personality_name(t.personality_key),
        "target_dims": t.target_dims or [],
        "required_count": t.required_count,
        "language": t.language,
        "note": t.note,
    }


def _course_tasks(db: Session, course_id: int) -> list[CourseTask]:
    return list(
        db.execute(
            select(CourseTask)
            .where(CourseTask.course_id == course_id)
            .order_by(CourseTask.order_index, CourseTask.id)
        ).scalars().all()
    )


def _course_to_read(db: Session, c: Course) -> dict:
    tasks = [_task_to_read(t) for t in _course_tasks(db, c.id)]
    return {
        "id": c.id,
        "title": c.title,
        "description": c.description,
        "active": c.active,
        "created_by": c.created_by,
        "created_at": c.created_at,
        "task_count": len(tasks),
        "tasks": tasks,
    }


# ---------- 课程 CRUD ----------


def list_courses(db: Session, include_inactive: bool = False) -> list[dict]:
    stmt = select(Course).order_by(Course.created_at.desc())
    if not include_inactive:
        stmt = stmt.where(Course.active.is_(True))
    rows = list(db.execute(stmt).scalars().all())
    return [_course_to_read(db, c) for c in rows]


def get_course(db: Session, course_id: int) -> Course | None:
    return db.get(Course, course_id)


def get_course_read(db: Session, course_id: int) -> dict | None:
    c = get_course(db, course_id)
    return _course_to_read(db, c) if c else None


def _replace_tasks(db: Session, course_id: int, tasks: list[dict]) -> None:
    existing = _course_tasks(db, course_id)
    for t in existing:
        db.delete(t)
    db.flush()
    for i, t in enumerate(tasks):
        db.add(
            CourseTask(
                course_id=course_id,
                order_index=i,
                scene_key=t["scene_key"],
                personality_key=t["personality_key"],
                target_dims=t.get("target_dims", []),
                required_count=t.get("required_count", 3),
                language=t.get("language", "zh"),
                note=t.get("note", ""),
            )
        )


def create_course(db: Session, data: dict, created_by: str | None) -> dict:
    c = Course(
        title=data["title"],
        description=data.get("description", ""),
        created_by=created_by,
        active=True,
    )
    db.add(c)
    db.flush()
    _replace_tasks(db, c.id, data.get("tasks", []))
    db.commit()
    db.refresh(c)
    return _course_to_read(db, c)


def update_course(db: Session, course_id: int, data: dict) -> dict | None:
    c = get_course(db, course_id)
    if c is None:
        return None
    for f in ("title", "description", "active"):
        if f in data and data[f] is not None:
            setattr(c, f, data[f])
    if data.get("tasks") is not None:
        _replace_tasks(db, course_id, data["tasks"])
    db.commit()
    db.refresh(c)
    return _course_to_read(db, c)


def delete_course(db: Session, course_id: int) -> dict | None:
    """软删除：active=False。"""
    c = get_course(db, course_id)
    if c is None:
        return None
    c.active = False
    db.commit()
    db.refresh(c)
    return _course_to_read(db, c)


# ---------- 指派 ----------


def assign_course(
    db: Session, course_id: int, sales_usernames: list[str], assigned_by: str | None
) -> dict | None:
    c = get_course(db, course_id)
    if c is None:
        return None
    tasks = _course_tasks(db, course_id)
    enroll_count = 0
    assign_count = 0
    for username in sales_usernames:
        enr = CourseEnrollment(
            course_id=course_id,
            sales_username=username,
            assigned_by=assigned_by,
            status="open",
        )
        db.add(enr)
        db.flush()
        for t in tasks:
            a = TrainingAssignment(
                sales_username=username,
                scene=t.scene_key,
                personality=t.personality_key,
                target_dims=t.target_dims or [],
                required_count=t.required_count,
                language=t.language,
                note=t.note or f"课程：{c.title}",
                status="open",
                created_by=assigned_by,
            )
            db.add(a)
            db.flush()
            db.add(
                CourseTaskAssignment(
                    enrollment_id=enr.id,
                    course_task_id=t.id,
                    assignment_id=a.id,
                )
            )
            assign_count += 1
        enroll_count += 1
    db.commit()
    return {"enrollments_created": enroll_count, "assignments_created": assign_count}


# ---------- 报名 / 进度 ----------


def _enrollment_progress(db: Session, enr: CourseEnrollment) -> tuple[list[dict], int, int]:
    """返回 (任务进度列表, 总任务数, 已完成任务数)。"""
    links = list(
        db.execute(
            select(CourseTaskAssignment).where(CourseTaskAssignment.enrollment_id == enr.id)
        ).scalars().all()
    )
    tasks: list[dict] = []
    completed = 0
    for link in links:
        ct = db.get(CourseTask, link.course_task_id)
        a = db.get(TrainingAssignment, link.assignment_id)
        if ct is None or a is None:
            continue
        progress, comp, _ = _assignment_progress(db, a)
        if comp:
            completed += 1
        tasks.append(
            {
                "order_index": ct.order_index,
                "scene_key": ct.scene_key,
                "scene_name": _scene_name(ct.scene_key),
                "personality_key": ct.personality_key,
                "personality_name": _personality_name(ct.personality_key),
                "required_count": ct.required_count,
                "language": ct.language,
                "assignment_id": a.id,
                "progress": progress,
                "completed": comp,
            }
        )
    tasks.sort(key=lambda x: x["order_index"])
    total = len(tasks)
    # 惰性写回报名完成状态
    if total > 0 and completed >= total and enr.status == "open":
        enr.status = "completed"
        enr.completed_at = datetime.now(timezone.utc)
        db.commit()
    return tasks, total, completed


def list_my_courses(db: Session, username: str) -> list[dict]:
    enrs = list(
        db.execute(
            select(CourseEnrollment)
            .where(CourseEnrollment.sales_username == username)
            .order_by(CourseEnrollment.created_at.desc())
        ).scalars().all()
    )
    out: list[dict] = []
    for enr in enrs:
        c = db.get(Course, enr.course_id)
        if c is None:
            continue
        tasks, total, completed = _enrollment_progress(db, enr)
        out.append(
            {
                "id": enr.id,
                "course_id": enr.course_id,
                "course_title": c.title,
                "course_description": c.description,
                "status": enr.status,
                "created_at": enr.created_at,
                "total_tasks": total,
                "completed_tasks": completed,
                "tasks": tasks,
            }
        )
    return out


def list_course_enrollments(db: Session, course_id: int) -> list[dict]:
    enrs = list(
        db.execute(
            select(CourseEnrollment)
            .where(CourseEnrollment.course_id == course_id)
            .order_by(CourseEnrollment.created_at.desc())
        ).scalars().all()
    )
    out: list[dict] = []
    for enr in enrs:
        _tasks, total, completed = _enrollment_progress(db, enr)
        out.append(
            {
                "id": enr.id,
                "sales_username": enr.sales_username,
                "status": enr.status,
                "created_at": enr.created_at,
                "total_tasks": total,
                "completed_tasks": completed,
            }
        )
    return out
