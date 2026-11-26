
from typing import Any

from app.agents.base_agent import BaseAgent


class PlannerAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            name="Planner",
            role="planner",
            description="Analyzes requests and plans tasks."
        )

    def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        self.status = "working"

        result = {
            "agent": self.name,
            "task": task.get("title", ""),
            "plan": [
                "Analyze the request",
                "Identify required operations",
                "Prepare execution steps"
            ]
        }

        self.status = "idle"
        return result
