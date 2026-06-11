"""销售能力管理 API。

- 个人档案：本人可看自己；admin/trainer 可看任意学员。
- 团队视图/销售名单/指派管理：仅 admin/trainer。
- 训练任务列表：销售只看自己的；admin/trainer 可看全部或按学员过滤。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.auth.models import User
from app.capability import service
from app.capability.schemas import (
    AssignmentCreate,
    AssignmentList,
    AssignmentRead,
    AssignmentUpdate,
    ProfileRead,
    SalesList,
    TeamOverview,
)
from app.db.session import get_db

router = APIRouter(prefix="/capability", tags=["capability"])

_manager = require_role("admin", "trainer")
_MANAGER_ROLES = {"admin", "trainer"}


@router.get("/profile", response_model=ProfileRead)
def my_profile(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.build_profile(db, user.username)


@router.get("/profile/{username}", response_model=ProfileRead, dependencies=[Depends(_manager)])
def profile_of(username: str, db: Session = Depends(get_db)):
    return service.build_profile(db, username)


@router.get("/team", response_model=TeamOverview, dependencies=[Depends(_manager)])
def team_overview(db: Session = Depends(get_db)):
    return service.build_team_overview(db)


@router.get("/sales", response_model=SalesList, dependencies=[Depends(_manager)])
def sales_list(db: Session = Depends(get_db)):
    return SalesList(items=service.list_sales(db))


@router.post(
    "/assignments", response_model=AssignmentRead, status_code=201
)
def create_assignment(
    payload: AssignmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_manager),
):
    return service.create_assignment(db, payload.model_dump(), created_by=user.username)


@router.get("/assignments", response_model=AssignmentList)
def list_assignments(
    sales: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    if role not in _MANAGER_ROLES:
        # 销售只能看自己的任务
        sales = user.username
    total, items = service.list_assignments(db, sales=sales, status=status)
    return AssignmentList(total=total, items=items)


@router.patch(
    "/assignments/{assignment_id}",
    response_model=AssignmentRead,
    dependencies=[Depends(_manager)],
)
def update_assignment(
    assignment_id: int, payload: AssignmentUpdate, db: Session = Depends(get_db)
):
    row = service.update_assignment(db, assignment_id, payload.model_dump(exclude_unset=True))
    if row is None:
        raise HTTPException(status_code=404, detail="指派不存在")
    return row
