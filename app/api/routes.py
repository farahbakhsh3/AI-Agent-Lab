
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import Task, TaskExecution
from app.core.registry_setup import agent_registry, orchestrator


router = APIRouter()


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    agent_name: str = "Planner"


class TaskResponse(BaseModel):
    response: str = Field(min_length=1, max_length=100000)


@router.get("/agents")
def get_agents() -> list[dict[str, str]]:
    return agent_registry.get_all()


@router.get("/agents/{agent_name}")
def get_agent(agent_name: str) -> dict[str, Any]:

    agent = agent_registry.get(agent_name)

    if agent is None:
        raise HTTPException(
            status_code=404,
            detail="Agent not found."
        )

    return agent.get_info()


@router.post("/tasks", status_code=201)
def create_task(
    request: TaskCreate,
    db: Session = Depends(get_db)
) -> dict[str, Any]:

    agent = agent_registry.get(request.agent_name)

    if agent is None:
        raise HTTPException(
            status_code=404,
            detail="Selected agent does not exist."
        )

    task = Task(
        title=request.title,
        description=request.description,
        status="pending"
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    try:
        return orchestrator.prepare_manual_task(
            db=db,
            task_id=task.id,
            agent_name=request.agent_name
        )

    except Exception as exc:
        db.rollback()

        task.status = "failed"
        db.commit()

        raise HTTPException(
            status_code=500,
            detail=str(exc)
        ) from exc


@router.post("/tasks/{task_id}/response")
def submit_task_response(
    task_id: int,
    request: TaskResponse,
    db: Session = Depends(get_db)
) -> dict[str, Any]:

    try:
        return orchestrator.submit_response(
            db=db,
            task_id=task_id,
            response=request.response
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc


@router.get("/tasks")
def get_tasks(
    db: Session = Depends(get_db)
) -> list[dict[str, Any]]:

    tasks = db.query(Task).order_by(
        Task.id.desc()
    ).all()

    return [
        {
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "status": task.status,
            "agent_id": task.agent_id
        }
        for task in tasks
    ]


@router.get("/tasks/{task_id}")
def get_task(
    task_id: int,
    db: Session = Depends(get_db)
) -> dict[str, Any]:

    task = db.query(Task).filter(
        Task.id == task_id
    ).first()

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found."
        )

    execution = db.query(TaskExecution).filter(
        TaskExecution.task_id == task.id
    ).first()

    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "agent_id": task.agent_id,
        "prompt": execution.prompt if execution else None,
        "result": execution.result if execution else None,
        "error": execution.error if execution else None
    }
