from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import uuid

from app.models.models import Project
from app.core.auth import get_current_user
from app.core.database import get_db

router = APIRouter()


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    module: str = "civil"


@router.post("/")
async def create_project(
    req: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    project = Project(
        name=req.name,
        description=req.description,
        module=req.module,
        owner_id=uuid.UUID(current_user["id"]),
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return {"id": str(project.id), "name": project.name, "module": project.module}


@router.get("/")
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(Project).where(Project.owner_id == uuid.UUID(current_user["id"]))
    )
    projects = result.scalars().all()
    return [{"id": str(p.id), "name": p.name, "module": p.module} for p in projects]


@router.delete("/{project_id}")
async def delete_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(Project).where(Project.id == uuid.UUID(project_id)))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(404, "المشروع غير موجود")
    await db.delete(project)
    await db.commit()
    return {"message": "تم حذف المشروع"}
