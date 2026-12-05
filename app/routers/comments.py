import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app import crud, models, schemas
from app.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("", response_model=list[schemas.CommentRead])
def list_comments(task_id: int | None = None, db: Session = Depends(get_db)):
    logger.debug("Listing comments with filters: task_id=%s", task_id)
    statement = select(models.Comment)
    if task_id is not None:
        statement = statement.where(models.Comment.task_id == task_id)
    return db.scalars(statement.order_by(models.Comment.id)).all()


@router.get("/{comment_id}", response_model=schemas.CommentRead)
def get_comment(comment_id: int, db: Session = Depends(get_db)):
    return crud.get_or_404(db, models.Comment, comment_id, "Comment")


@router.post("", response_model=schemas.CommentRead, status_code=HTTP_201_CREATED)
def create_comment(payload: schemas.CommentCreate, db: Session = Depends(get_db)):
    comment = models.Comment(**payload.model_dump())
    db.add(comment)
    crud.save(db)
    db.refresh(comment)
    return comment


@router.patch("/{comment_id}", response_model=schemas.CommentRead)
def update_comment(
    comment_id: int,
    payload: schemas.CommentUpdate,
    db: Session = Depends(get_db),
):
    comment = crud.get_or_404(db, models.Comment, comment_id, "Comment")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(comment, field, value)
    crud.save(db)
    db.refresh(comment)
    return comment


@router.delete("/{comment_id}", status_code=HTTP_204_NO_CONTENT)
def delete_comment(comment_id: int, db: Session = Depends(get_db)) -> None:
    comment = crud.get_or_404(db, models.Comment, comment_id, "Comment")
    crud.delete(db, comment, "Comment")
