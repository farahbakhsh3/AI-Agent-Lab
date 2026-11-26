
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import MemoryEntry, Project


router = APIRouter()


VALID_SCOPES = {"global", "project", "agent"}


class MemoryCreate(BaseModel):
    scope: str
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    tags: str = ""
    project_id: int | None = None
    agent_name: str | None = None


class MemoryUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    tags: str = ""


def validate_memory_scope(
    scope: str,
    project_id: int | None,
    agent_name: str | None,
    db: Session
) -> None:

    if scope not in VALID_SCOPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid memory scope."
        )

    if scope == "global":
        if project_id is not None or agent_name is not None:
            raise HTTPException(
                status_code=400,
                detail="Global memory cannot have a project or agent."
            )

    elif scope == "project":
        if project_id is None or agent_name is not None:
            raise HTTPException(
                status_code=400,
                detail="Project memory requires project_id only."
            )

        project = db.query(Project).filter(
            Project.id == project_id
        ).first()

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found."
            )

    elif scope == "agent":
        if not agent_name or not agent_name.strip():
            raise HTTPException(
                status_code=400,
                detail="Agent memory requires agent_name."
            )


def serialize_memory(memory: MemoryEntry) -> dict[str, Any]:
    return {
        "id": memory.id,
        "scope": memory.scope,
        "project_id": memory.project_id,
        "agent_name": memory.agent_name,
        "title": memory.title,
        "content": memory.content,
        "tags": memory.tags,
        "created_at": memory.created_at,
        "updated_at": memory.updated_at
    }


@router.post("/memory", status_code=201)
def create_memory(
    request: MemoryCreate,
    db: Session = Depends(get_db)
) -> dict[str, Any]:

    validate_memory_scope(
        request.scope,
        request.project_id,
        request.agent_name,
        db
    )

    memory = MemoryEntry(
        scope=request.scope,
        project_id=request.project_id,
        agent_name=(
            request.agent_name.strip()
            if request.agent_name else None
        ),
        title=request.title.strip(),
        content=request.content.strip(),
        tags=request.tags.strip()
    )

    db.add(memory)
    db.commit()
    db.refresh(memory)

    return serialize_memory(memory)


@router.get("/memory")
def get_memories(
    scope: str | None = None,
    project_id: int | None = None,
    agent_name: str | None = None,
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db)
) -> list[dict[str, Any]]:

    query = db.query(MemoryEntry)

    if scope is not None:
        if scope not in VALID_SCOPES:
            raise HTTPException(
                status_code=400,
                detail="Invalid memory scope."
            )

        query = query.filter(MemoryEntry.scope == scope)

    if project_id is not None:
        query = query.filter(
            MemoryEntry.project_id == project_id
        )

    if agent_name is not None:
        query = query.filter(
            MemoryEntry.agent_name == agent_name
        )

    if q and q.strip():
        term = f"%{q.strip()}%"

        query = query.filter(
            or_(
                MemoryEntry.title.ilike(term),
                MemoryEntry.content.ilike(term),
                MemoryEntry.tags.ilike(term)
            )
        )

    memories = query.order_by(
        MemoryEntry.updated_at.desc()
    ).limit(limit).all()

    return [
        serialize_memory(memory)
        for memory in memories
    ]


@router.put("/memory/{memory_id}")
def update_memory(
    memory_id: int,
    request: MemoryUpdate,
    db: Session = Depends(get_db)
) -> dict[str, Any]:

    memory = db.query(MemoryEntry).filter(
        MemoryEntry.id == memory_id
    ).first()

    if memory is None:
        raise HTTPException(
            status_code=404,
            detail="Memory not found."
        )

    memory.title = request.title.strip()
    memory.content = request.content.strip()
    memory.tags = request.tags.strip()

    db.commit()
    db.refresh(memory)

    return serialize_memory(memory)


@router.delete("/memory/{memory_id}")
def delete_memory(
    memory_id: int,
    db: Session = Depends(get_db)
) -> dict[str, Any]:

    memory = db.query(MemoryEntry).filter(
        MemoryEntry.id == memory_id
    ).first()

    if memory is None:
        raise HTTPException(
            status_code=404,
            detail="Memory not found."
        )

    db.delete(memory)
    db.commit()

    return {
        "message": "Memory deleted successfully.",
        "memory_id": memory_id
    }
