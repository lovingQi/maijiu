"""课程 CRUD / 指派 / 我的课程 Schemas。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CourseTaskIn(BaseModel):
    scene_key: str = Field(min_length=1, max_length=64)
    personality_key: str = Field(min_length=1, max_length=64)
    target_dims: list[str] = Field(default_factory=list)
    required_count: int = 3
    language: str = "zh"
    note: str = ""


class CourseTaskRead(BaseModel):
    id: int
    order_index: int
    scene_key: str
    scene_name: str
    personality_key: str
    personality_name: str
    target_dims: list[str]
    required_count: int
    language: str
    note: str


class CourseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    description: str = ""
    tasks: list[CourseTaskIn] = Field(default_factory=list)


class CourseUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    active: bool | None = None
    tasks: list[CourseTaskIn] | None = None


class CourseRead(BaseModel):
    id: int
    title: str
    description: str
    active: bool
    created_by: str | None
    created_at: datetime
    task_count: int
    tasks: list[CourseTaskRead]


class CourseAssignIn(BaseModel):
    sales_usernames: list[str] = Field(min_length=1)


class CourseAssignResult(BaseModel):
    enrollments_created: int
    assignments_created: int


class MyCourseTask(BaseModel):
    order_index: int
    scene_key: str
    scene_name: str
    personality_key: str
    personality_name: str
    required_count: int
    language: str
    assignment_id: int
    progress: int
    completed: bool


class MyCourseRead(BaseModel):
    id: int
    course_id: int
    course_title: str
    course_description: str
    status: str
    created_at: datetime
    total_tasks: int
    completed_tasks: int
    tasks: list[MyCourseTask]


class EnrollmentSummary(BaseModel):
    id: int
    sales_username: str
    status: str
    created_at: datetime
    total_tasks: int
    completed_tasks: int
