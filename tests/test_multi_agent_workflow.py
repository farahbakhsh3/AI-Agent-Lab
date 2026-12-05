import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.multi_agent_workflow import MultiAgentWorkflowService, WorkflowError
from app.core.registry_setup import create_registry
from app.database.db import Base
from app.database.models import AgentWorkflow, Task


class MultiAgentWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.registry = create_registry()
        self.service = MultiAgentWorkflowService(self.registry)
        self.task = Task(title="Build a small API", description="Create a documented API.")
        self.session.add(self.task)
        self.session.commit()
        self.session.refresh(self.task)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_agents_run_sequentially_with_previous_output(self):
        result = self.service.create(
            self.session, self.task.id, ["Planner", "Architect", "Developer"]
        )
        self.assertEqual(result["status"], "awaiting_input")
        self.assertEqual(result["steps"][0]["agent_name"], "Planner")
        self.assertEqual(result["steps"][0]["status"], "awaiting_input")
        self.assertEqual(result["steps"][1]["status"], "pending")

        result = self.service.submit_response(
            self.session, result["id"], "Plan: define endpoints and data models."
        )
        self.assertEqual(result["steps"][0]["status"], "completed")
        self.assertEqual(result["steps"][1]["agent_name"], "Architect")
        self.assertEqual(result["steps"][1]["status"], "awaiting_input")
        self.assertIn("Plan: define endpoints and data models.", result["steps"][1]["prompt"])

        result = self.service.submit_response(
            self.session, result["id"], "Architecture: FastAPI with service layer."
        )
        self.assertEqual(result["steps"][2]["agent_name"], "Developer")
        self.assertEqual(result["steps"][2]["status"], "awaiting_input")
        self.assertIn("Architecture: FastAPI with service layer.", result["steps"][2]["prompt"])

        result = self.service.submit_response(
            self.session, result["id"], "Implementation proposal: main.py"
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(self.task.status, "completed")
        self.assertTrue(all(step["status"] == "completed" for step in result["steps"]))

    def test_rejects_unknown_duplicate_or_too_few_agents(self):
        with self.assertRaises(WorkflowError):
            self.service.create(self.session, self.task.id, ["Planner"])
        with self.assertRaises(WorkflowError):
            self.service.create(self.session, self.task.id, ["Planner", "Planner"])
        with self.assertRaises(WorkflowError):
            self.service.create(self.session, self.task.id, ["Planner", "Unknown"])

    def test_prevents_second_workflow_for_same_task(self):
        self.service.create(self.session, self.task.id, ["Planner", "Developer"])
        with self.assertRaises(WorkflowError):
            self.service.create(self.session, self.task.id, ["Planner", "Architect"])

    def test_rejects_empty_response(self):
        result = self.service.create(self.session, self.task.id, ["Planner", "Developer"])
        with self.assertRaises(WorkflowError):
            self.service.submit_response(self.session, result["id"], "   ")

    def test_rejects_response_over_limit(self):
        result = self.service.create(self.session, self.task.id, ["Planner", "Developer"])
        with self.assertRaises(WorkflowError):
            self.service.submit_response(self.session, result["id"], "x" * 100001)


if __name__ == "__main__":
    unittest.main()
