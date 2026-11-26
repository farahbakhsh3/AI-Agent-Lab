
from app.agents.base_agent import BaseAgent


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        if agent.name in self._agents:
            raise ValueError(
                f"Agent '{agent.name}' is already registered."
            )

        self._agents[agent.name] = agent

    def get(self, name: str) -> BaseAgent | None:
        return self._agents.get(name)

    def get_by_role(self, role: str) -> list[BaseAgent]:
        return [
            agent
            for agent in self._agents.values()
            if agent.role == role
        ]

    def get_all(self) -> list[dict[str, str]]:
        return [
            agent.get_info()
            for agent in self._agents.values()
        ]

    def unregister(self, name: str) -> bool:
        if name not in self._agents:
            return False

        del self._agents[name]
        return True
