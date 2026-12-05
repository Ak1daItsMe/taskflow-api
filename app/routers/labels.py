from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app import crud, models, schemas
from app.database import get_db

router = APIRouter()


@router.get("", response_model=list[schemas.LabelRead])
def list_labels(db: Session = Depends(get_db)):
    return db.scalars(select(models.Label).order_by(models.Label.id)).all()


@router.get("/{label_id}", response_model=schemas.LabelRead)
def get_label(label_id: int, db: Session = Depends(get_db)):
    return crud.get_or_404(db, models.Label, label_id, "Label")


@router.post("", response_model=schemas.LabelRead, status_code=HTTP_201_CREATED)
def create_label(payload: schemas.LabelCreate, db: Session = Depends(get_db)):
    label = models.Label(**payload.model_dump())
    db.add(label)
    crud.save(db)
    db.refresh(label)
    return label


@router.patch("/{label_id}", response_model=schemas.LabelRead)
def update_label(
    label_id: int,
    payload: schemas.LabelUpdate,
    db: Session = Depends(get_db),
):
    label = crud.get_or_404(db, models.Label, label_id, "Label")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(label, field, value)
    crud.save(db)
    db.refresh(label)
    return label


@router.delete("/{label_id}", status_code=HTTP_204_NO_CONTENT)
def delete_label(label_id: int, db: Session = Depends(get_db)) -> None:
    label = crud.get_or_404(db, models.Label, label_id, "Label")
    crud.delete(db, label, "Label")
