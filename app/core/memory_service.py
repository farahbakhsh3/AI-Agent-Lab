
import re

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.database.models import MemoryEntry, Task


def tokenize(text: str) -> set[str]:
    return set(
        re.findall(
            r"[A-Za-z0-9_]{3,}|[\u0600-\u06FF]{3,}",
            text.lower()
        )
    )


def retrieve_memory_context(
    db: Session,
    task: Task,
    agent_name: str,
    limit: int = 8
) -> str:

    filters = [
        MemoryEntry.scope == "global",
        and_(
            MemoryEntry.scope == "agent",
            MemoryEntry.agent_name == agent_name
        )
    ]

    if task.project_id is not None:
        filters.append(
            and_(
                MemoryEntry.scope == "project",
                MemoryEntry.project_id == task.project_id
            )
        )

    memories = db.query(MemoryEntry).filter(
        or_(*filters)
    ).order_by(
        MemoryEntry.updated_at.desc()
    ).limit(300).all()

    task_text = f"{task.title} {task.description}"
    task_tokens = tokenize(task_text)

    if not task_tokens:
        return ""

    scored_memories = []

    for memory in memories:

        memory_text = " ".join([
            memory.title or "",
            memory.content or "",
            memory.tags or ""
        ])

        memory_tokens = tokenize(memory_text)

        overlap = task_tokens.intersection(memory_tokens)

        if not overlap:
            continue

        score = len(overlap) / len(task_tokens)

        scored_memories.append(
            (score, memory)
        )

    scored_memories.sort(
        key=lambda item: (
            item[0],
            item[1].updated_at
        ),
        reverse=True
    )

    selected = scored_memories[:limit]

    if not selected:
        return ""

    sections = []

    for score, memory in selected:
        sections.append(
            f"""
Title: {memory.title}
Scope: {memory.scope}
Content:
{memory.content}
""".strip()
        )

    return "\n\n".join(sections)
