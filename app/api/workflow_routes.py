from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.multi_agent_workflow import MultiAgentWorkflowService, WorkflowError
from app.core.registry_setup import agent_registry
from app.database.db import get_db


router = APIRouter()
workflow_service = MultiAgentWorkflowService(agent_registry)


class WorkflowCreate(BaseModel):
    task_id: int = Field(gt=0)
    agent_names: list[str] = Field(min_length=2, max_length=8)


class WorkflowResponse(BaseModel):
    response: str = Field(min_length=1, max_length=100000)


@router.post("/workflows", status_code=201)
def create_workflow(
    request: WorkflowCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return workflow_service.create(db, request.task_id, request.agent_names)
    except WorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/workflows/{workflow_id}")
def get_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return workflow_service.get(db, workflow_id)
    except WorkflowError as exc:
        status = 404 if str(exc) == "Workflow not found." else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.post("/workflows/{workflow_id}/response")
def submit_workflow_response(
    workflow_id: int,
    request: WorkflowResponse,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return workflow_service.submit_response(db, workflow_id, request.response)
    except WorkflowError as exc:
        status = 404 if str(exc) == "Workflow not found." else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
