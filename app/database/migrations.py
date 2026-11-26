
from sqlalchemy import inspect, text

from app.database.db import engine


def run_migrations() -> None:

    inspector = inspect(engine)

    if "task_executions" not in inspector.get_table_names():
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("task_executions")
    }

    if "prompt" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE task_executions "
                    "ADD COLUMN prompt TEXT"
                )
            )
