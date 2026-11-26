
from typing import Any

from sqlalchemy.orm import Session

from app.core.agent_registry import AgentRegistry
from app.database.models import Task, TaskExecution
from app.providers.manual_cloud import ManualCloudProvider
from app.core.memory_service import retrieve_memory_context


class Orchestrator:

    def __init__(
        self,
        registry: AgentRegistry
    ) -> None:

        self.registry = registry
        self.provider = ManualCloudProvider()

    def prepare_manual_task(
        self,
        db: Session,
        task_id: int,
        agent_name: str
    ) -> dict[str, Any]:

        task = db.query(Task).filter(
            Task.id == task_id
        ).first()

        if task is None:
            raise ValueError("Task not found.")

        agent = self.registry.get(agent_name)

        if agent is None:
            raise ValueError(
                f"Agent '{agent_name}' not found."
            )

        existing = db.query(TaskExecution).filter(
            TaskExecution.task_id == task.id
        ).first()

        if existing is not None:
            raise ValueError(
                "This task already has an execution."
            )

        agent_info = agent.get_info()
        
        memory_context = retrieve_memory_context(
            db=db,
            task=task,
            agent_name=agent_name
        )
        
        prompt = self.provider.build_prompt(
            agent_name=agent_name,
            agent_info=agent_info,
            task={
                "task_id": task.id,
                "title": task.title,
                "description": task.description
            },
            memory_context=memory_context
        )
        
        execution = TaskExecution(
            task_id=task.id,
            prompt=prompt
        )

        task.status = "awaiting_input"

        db.add(execution)
        db.commit()
        db.refresh(execution)

        return {
            "task_id": task.id,
            "status": task.status,
            "agent_name": agent_name,
            "prompt": execution.prompt
        }

    def submit_response(
        self,
        db: Session,
        task_id: int,
        response: str
    ) -> dict[str, Any]:

        task = db.query(Task).filter(
            Task.id == task_id
        ).first()

        if task is None:
            raise ValueError("Task not found.")

        execution = db.query(TaskExecution).filter(
            TaskExecution.task_id == task_id
        ).first()

        if execution is None:
            raise ValueError("Task execution not found.")

        if task.status != "awaiting_input":
            raise ValueError(
                "Task is not waiting for a response."
            )

        execution.result = response
        task.status = "completed"

        db.commit()

        return {
            "task_id": task.id,
            "status": task.status,
            "result": response
        }
