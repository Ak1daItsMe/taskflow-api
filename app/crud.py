"""Общие функции роутеров: поиск записи и безопасное сохранение изменений."""

import logging
import re

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.database import Base

logger = logging.getLogger(__name__)

UNIQUE_CONFLICTS = {
    "uq_users_email": "User with this email already exists",
    "uq_labels_name": "Label with this name already exists",
}
MISSING_REFERENCES = {
    "fk_tasks_project_id_projects": "project",
    "fk_tasks_assignee_id_users": "user",
    "fk_tasks_label_id_labels": "label",
    "fk_comments_task_id_tasks": "task",
    "fk_comments_author_id_users": "user",
}


def get_or_404[ModelT: Base](db: Session, model: type[ModelT], item_id: int, title: str) -> ModelT:
    item = db.get(model, item_id)
    if item is None:
        logger.debug("%s id=%s not found", title, item_id)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{title} not found")
    return item


def save(db: Session) -> None:
    """Сохраняет изменения; конфликты ограничений БД превращает в 409."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        detail = _conflict_detail(exc)
        log_conflict(detail, exc)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail) from exc


def delete(db: Session, item: models.Base, title: str) -> None:
    try:
        db.delete(item)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        detail = f"{title} is referenced by other records and cannot be deleted"
        log_conflict(detail, exc)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail) from exc


def log_conflict(detail: str, exc: IntegrityError) -> None:
    logger.warning("Conflict while saving: %s", detail)
    logger.debug("Integrity error from the database: %s", exc.orig)


def _conflict_detail(exc: IntegrityError) -> str:
    # Текст исключения не отдаётся клиенту: по имени ограничения выбирается понятная фраза.
    message = str(exc.orig)
    constraint = _constraint_name(exc, message)
    if constraint in UNIQUE_CONFLICTS:
        return UNIQUE_CONFLICTS[constraint]
    if constraint in MISSING_REFERENCES:
        return f"Related {MISSING_REFERENCES[constraint]} does not exist"
    if "unique" in message.lower():
        return "Duplicate value: a record with the same unique field already exists"
    return "Invalid reference or conflicting data"


def _constraint_name(exc: IntegrityError, message: str) -> str:
    diag = getattr(getattr(getattr(exc, "orig", None), "diag", None), "constraint_name", None)
    if diag:
        return diag
    match = re.search(r'constraint "(\w+)"', message)
    if match:
        return match.group(1)
    # SQLite сообщает о дубликате без имени ограничения — только таблицей и колонкой.
    match = re.search(r"UNIQUE constraint failed: (\w+)\.(\w+)", message)
    return f"uq_{match.group(1)}_{match.group(2)}" if match else ""
