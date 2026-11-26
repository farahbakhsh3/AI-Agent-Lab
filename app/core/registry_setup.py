
from app.core.agent_registry import AgentRegistry
from app.core.orchestrator import Orchestrator

from app.agents.planner import PlannerAgent
from app.agents.architect import ArchitectAgent
from app.agents.developer import DeveloperAgent


def create_registry() -> AgentRegistry:
    registry = AgentRegistry()

    registry.register(PlannerAgent())
    registry.register(ArchitectAgent())
    registry.register(DeveloperAgent())

    return registry


agent_registry = create_registry()
orchestrator = Orchestrator(agent_registry)
