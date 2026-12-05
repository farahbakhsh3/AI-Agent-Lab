from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.database.db import Base


def utc_now():
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    description = Column(Text, default="")
    project_type = Column(String(30), default="new")
    workspace_path = Column(String(500), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class Agent(Base):
    __tablename__ = "agents"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    role = Column(String(100), nullable=False)
    description = Column(Text, default="")
    status = Column(String(30), default="idle")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class Task(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    status = Column(String(30), default="pending")
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    agent_id = Column(Integer, ForeignKey("agents.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class TaskExecution(Base):
    __tablename__ = "task_executions"
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, unique=True)
    prompt = Column(Text, nullable=True)
    result = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class CodeArtifact(Base):
    """A generated code file awaiting explicit user approval."""
    __tablename__ = "code_artifacts"
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True, index=True)
    relative_path = Column(String(500), nullable=False)
    language = Column(String(40), nullable=False, default="text")
    content = Column(Text, nullable=False)
    sha256 = Column(String(64), nullable=False)
    status = Column(String(20), nullable=False, default="draft", index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    saved_at = Column(DateTime(timezone=True), nullable=True)


class BackupSnapshot(Base):
    """Metadata for an immutable workspace text-file snapshot."""
    __tablename__ = "backup_snapshots"
    id = Column(Integer, primary_key=True, index=True)
    relative_path = Column(String(500), nullable=False, index=True)
    backup_path = Column(String(300), nullable=False, unique=True)
    sha256 = Column(String(64), nullable=False)
    size = Column(Integer, nullable=False)
    reason = Column(String(200), nullable=False, default="manual")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class MemoryEntry(Base):
    __tablename__ = "memory_entries"
    id = Column(Integer, primary_key=True, index=True)
    scope = Column(String(20), nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True, index=True)
    agent_name = Column(String(100), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    tags = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AuditEvent(Base):
    """Append-only record of security-relevant application actions."""
    __tablename__ = "audit_events"
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(80), nullable=False, index=True)
    entity_type = Column(String(50), nullable=False, index=True)
    entity_id = Column(String(80), nullable=True, index=True)
    actor = Column(String(80), nullable=False, default="local_user_unverified")
    details_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class AgentWorkflow(Base):
    """A sequential, user-mediated multi-agent workflow for one task."""
    __tablename__ = "agent_workflows"
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, unique=True, index=True)
    status = Column(String(30), nullable=False, default="pending", index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class AgentWorkflowStep(Base):
    """One manual cloud handoff to a single agent in a workflow."""
    __tablename__ = "agent_workflow_steps"
    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("agent_workflows.id"), nullable=False, index=True)
    sequence = Column(Integer, nullable=False)
    agent_name = Column(String(100), nullable=False)
    status = Column(String(30), nullable=False, default="pending", index=True)
    prompt = Column(Text, nullable=True)
    response = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
