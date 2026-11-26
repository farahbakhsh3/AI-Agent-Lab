

from abc import ABC, abstractmethod
from typing import Any


class BaseAgent(ABC):
    def __init__(
        self,
        name: str,
        role: str,
        description: str
    ) -> None:
        self.name = name
        self.role = role
        self.description = description
        self.status = "idle"

    @abstractmethod
    def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Execute an assigned task.
        """
        raise NotImplementedError

    def get_info(self) -> dict[str, str]:
        return {
            "name": self.name,
            "role": self.role,
            "description": self.description,
            "status": self.status
        }
