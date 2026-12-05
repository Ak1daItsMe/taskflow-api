from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

UserRole = Literal["operator", "admin"]
TaskStatus = Literal["open", "in_progress", "done"]
TaskPriority = Literal["low", "medium", "high"]

COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"


class _Input(BaseModel):
    """Общие правила для схем запроса: служебные поля не принимаются."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# users


class UserCreate(_Input):
    email: EmailStr = Field(max_length=255)
    display_name: str = Field(min_length=1, max_length=255)
    role: UserRole = "operator"


class UserUpdate(_Input):
    email: EmailStr | None = Field(default=None, max_length=255)
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    role: UserRole | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: UserRole
    created_at: datetime


# projects


class ProjectCreate(_Input):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class ProjectUpdate(_Input):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    created_at: datetime


# labels


class LabelCreate(_Input):
    name: str = Field(min_length=1, max_length=64)
    color: str = Field(default="#6b7280", pattern=COLOR_PATTERN)


class LabelUpdate(_Input):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    color: str | None = Field(default=None, pattern=COLOR_PATTERN)


class LabelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str


# tasks


class TaskCreate(_Input):
    project_id: int
    assignee_id: int | None = None
    label_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus = "open"
    priority: TaskPriority = "medium"


class TaskUpdate(_Input):
    project_id: int | None = None
    assignee_id: int | None = None
    label_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    assignee_id: int | None
    label_id: int | None
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    created_at: datetime
    updated_at: datetime


# comments


class CommentCreate(_Input):
    task_id: int
    author_id: int
    body: str = Field(min_length=1)


class CommentUpdate(_Input):
    task_id: int | None = None
    author_id: int | None = None
    body: str | None = Field(default=None, min_length=1)


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    author_id: int
    body: str
    created_at: datetime
