import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app import crud, models, schemas
from app.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("", response_model=list[schemas.TaskRead])
def list_tasks(
    project_id: int | None = None,
    status: schemas.TaskStatus | None = None,
    db: Session = Depends(get_db),
):
    logger.debug("Listing tasks with filters: project_id=%s status=%s", project_id, status)
    statement = select(models.Task)
    if project_id is not None:
        statement = statement.where(models.Task.project_id == project_id)
    if status is not None:
        statement = statement.where(models.Task.status == status)
    return db.scalars(statement.order_by(models.Task.id)).all()


@router.get("/{task_id}", response_model=schemas.TaskRead)
def get_task(task_id: int, db: Session = Depends(get_db)):
    return crud.get_or_404(db, models.Task, task_id, "Task")


@router.post("", response_model=schemas.TaskRead, status_code=HTTP_201_CREATED)
def create_task(payload: schemas.TaskCreate, db: Session = Depends(get_db)):
    task = models.Task(**payload.model_dump())
    db.add(task)
    crud.save(db)
    db.refresh(task)
    return task


@router.patch("/{task_id}", response_model=schemas.TaskRead)
def update_task(
    task_id: int,
    payload: schemas.TaskUpdate,
    db: Session = Depends(get_db),
):
    task = crud.get_or_404(db, models.Task, task_id, "Task")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    crud.save(db)
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db)) -> None:
    task = crud.get_or_404(db, models.Task, task_id, "Task")
    crud.delete(db, task, "Task")
