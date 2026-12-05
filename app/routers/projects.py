from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app import crud, models, schemas
from app.database import get_db

router = APIRouter()


@router.get("", response_model=list[schemas.ProjectRead])
def list_projects(db: Session = Depends(get_db)):
    return db.scalars(select(models.Project).order_by(models.Project.id)).all()


@router.get("/{project_id}", response_model=schemas.ProjectRead)
def get_project(project_id: int, db: Session = Depends(get_db)):
    return crud.get_or_404(db, models.Project, project_id, "Project")


@router.post("", response_model=schemas.ProjectRead, status_code=HTTP_201_CREATED)
def create_project(payload: schemas.ProjectCreate, db: Session = Depends(get_db)):
    project = models.Project(**payload.model_dump())
    db.add(project)
    crud.save(db)
    db.refresh(project)
    return project


@router.patch("/{project_id}", response_model=schemas.ProjectRead)
def update_project(
    project_id: int,
    payload: schemas.ProjectUpdate,
    db: Session = Depends(get_db),
):
    project = crud.get_or_404(db, models.Project, project_id, "Project")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    crud.save(db)
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: Session = Depends(get_db)) -> None:
    project = crud.get_or_404(db, models.Project, project_id, "Project")
    crud.delete(db, project, "Project")
