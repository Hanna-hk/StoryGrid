from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.edition_view import project_out
from app.models import Brand, Project
from app.schemas import ProjectOut

router = APIRouter(prefix="/api", tags=["projects"])


class ProjectIn(BaseModel):
    brand_id: int
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)) -> list[ProjectOut]:
    rows = db.execute(select(Project, Brand).join(Brand, Brand.id == Project.brand_id).order_by(Project.name))
    return [project_out(project, brand) for project, brand in rows]


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(payload: ProjectIn, db: Session = Depends(get_db)) -> ProjectOut:
    brand = db.get(Brand, payload.brand_id)
    if brand is None:
        raise HTTPException(status_code=404, detail="Brand not found.")
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name is required.")
    project = Project(brand_id=brand.id, name=name, description=payload.description.strip())
    db.add(project)
    db.commit()
    return project_out(project, brand)
