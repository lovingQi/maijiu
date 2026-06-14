"""课程 API。

- 课程 CRUD / 指派 / 报名列表：admin/trainer。
- 我的课程：任意登录用户（销售查看自身课程进度）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.auth.models import User
from app.course import service
from app.course.schemas import (
    CourseAssignIn,
    CourseAssignResult,
    CourseCreate,
    CourseRead,
    CourseUpdate,
    EnrollmentSummary,
    MyCourseRead,
)
from app.db.session import get_db

router = APIRouter(prefix="/courses", tags=["courses"])

_manager = require_role("admin", "trainer")


# 注意：/my 必须在 /{course_id} 之前声明，避免被整型路径转换拦截。
@router.get("/my", response_model=list[MyCourseRead])
def my_courses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_my_courses(db, user.username)


@router.get("", response_model=list[CourseRead], dependencies=[Depends(_manager)])
def list_courses(include_inactive: bool = Query(default=False), db: Session = Depends(get_db)):
    return service.list_courses(db, include_inactive=include_inactive)


@router.post("", response_model=CourseRead, status_code=201)
def create_course(
    payload: CourseCreate,
    user: User = Depends(_manager),
    db: Session = Depends(get_db),
):
    return service.create_course(db, payload.model_dump(), created_by=user.username)


@router.get("/{course_id}", response_model=CourseRead, dependencies=[Depends(_manager)])
def get_course(course_id: int, db: Session = Depends(get_db)):
    row = service.get_course_read(db, course_id)
    if row is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    return row


@router.patch("/{course_id}", response_model=CourseRead, dependencies=[Depends(_manager)])
def update_course(course_id: int, payload: CourseUpdate, db: Session = Depends(get_db)):
    row = service.update_course(db, course_id, payload.model_dump(exclude_unset=True))
    if row is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    return row


@router.delete("/{course_id}", response_model=CourseRead, dependencies=[Depends(_manager)])
def delete_course(course_id: int, db: Session = Depends(get_db)):
    row = service.delete_course(db, course_id)
    if row is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    return row


@router.post("/{course_id}/assign", response_model=CourseAssignResult)
def assign_course(
    course_id: int,
    payload: CourseAssignIn,
    user: User = Depends(_manager),
    db: Session = Depends(get_db),
):
    res = service.assign_course(db, course_id, payload.sales_usernames, assigned_by=user.username)
    if res is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    return res


@router.get(
    "/{course_id}/enrollments",
    response_model=list[EnrollmentSummary],
    dependencies=[Depends(_manager)],
)
def list_enrollments(course_id: int, db: Session = Depends(get_db)):
    return service.list_course_enrollments(db, course_id)
