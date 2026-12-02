
import json
import sqlite3

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from database.models import TaskStatus


class TaskDatabase:
    """Persistent SQLite storage for marketplace tasks."""

    def __init__(self, db_path="database/tasks.db"):
        self.db_path = str(db_path)

        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(
                parents=True, exist_ok=True
            )

        self.initialize()

    def connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def initialize(self):
        """Create tables and safely migrate existing databases."""

        with closing(self.connect()) as connection:
            with connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,

                        platform TEXT NOT NULL,
                        task_id TEXT NOT NULL,

                        title TEXT NOT NULL,
                        description TEXT NOT NULL,

                        reward TEXT,
                        currency TEXT,
                        deadline TEXT,

                        languages TEXT NOT NULL,
                        requirements TEXT NOT NULL,
                        task_url TEXT,

                        status TEXT NOT NULL DEFAULT 'discovered',

                        score INTEGER,
                        eligible INTEGER,

                        matched_skills TEXT,
                        specialized_requirements TEXT,
                        evaluation_reasons TEXT,

                        discovered_at TEXT NOT NULL,
                        evaluated_at TEXT,
                        updated_at TEXT NOT NULL,

                        UNIQUE(platform, task_id),

                        CHECK (
                            status IN (
                                'discovered',
                                'evaluated',
                                'approved',
                                'in_progress',
                                'submitted',
                                'completed',
                                'rejected',
                                'failed'
                            )
                        )
                    )
                """)

                # Safely add hybrid-ranking columns to existing databases.
                existing_columns = {
                    row["name"]
                    for row in connection.execute(
                        "PRAGMA table_info(tasks)"
                    )
                }

                new_columns = {
                    "python_score": "INTEGER",
                    "llm_score": "INTEGER",
                    "combined_score": "INTEGER",
                    "technical_fit": "INTEGER",
                    "recommended": "INTEGER",
                    "requires_review": "INTEGER",
                    "missing_skills": "TEXT",
                    "ranking_reasons": "TEXT",
                }

                for column, definition in new_columns.items():
                    if column not in existing_columns:
                        connection.execute(
                            f"ALTER TABLE tasks ADD COLUMN "
                            f"{column} {definition}"
                        )

    def save_task(self, task):
        """Insert a task or update its marketplace information."""

        now = self.now()

        deadline = (
            task.deadline.isoformat()
            if task.deadline else None
        )

        with closing(self.connect()) as connection:
            with connection:
                connection.execute("""
                    INSERT INTO tasks (
                        platform,
                        task_id,
                        title,
                        description,
                        reward,
                        currency,
                        deadline,
                        languages,
                        requirements,
                        task_url,
                        discovered_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                    ON CONFLICT(platform, task_id)
                    DO UPDATE SET
                        title = excluded.title,
                        description = excluded.description,
                        reward = excluded.reward,
                        currency = excluded.currency,
                        deadline = excluded.deadline,
                        languages = excluded.languages,
                        requirements = excluded.requirements,
                        task_url = excluded.task_url,
                        updated_at = excluded.updated_at
                """, (
                    task.platform,
                    task.task_id,
                    task.title,
                    task.description,
                    str(task.reward) if task.reward is not None else None,
                    task.currency,
                    deadline,
                    json.dumps(task.languages),
                    json.dumps(task.requirements),
                    task.task_url,
                    now,
                    now,
                ))

    def record_evaluation(self, platform, evaluation):
        """Persist the original Python evaluation."""

        now = self.now()

        with closing(self.connect()) as connection:
            with connection:
                cursor = connection.execute("""
                    UPDATE tasks
                    SET
                        score = ?,
                        python_score = ?,
                        eligible = ?,
                        matched_skills = ?,
                        specialized_requirements = ?,
                        evaluation_reasons = ?,
                        evaluated_at = ?,
                        updated_at = ?,
                        status = CASE
                            WHEN status = 'discovered'
                            THEN 'evaluated'
                            ELSE status
                        END
                    WHERE platform = ? AND task_id = ?
                """, (
                    evaluation.score,
                    evaluation.score,
                    int(evaluation.eligible),
                    json.dumps(evaluation.matched_skills),
                    json.dumps(evaluation.specialized_requirements),
                    json.dumps(evaluation.reasons),
                    now,
                    now,
                    platform,
                    evaluation.task_id,
                ))

                if cursor.rowcount == 0:
                    raise ValueError(
                        f"Task not found: {platform}/{evaluation.task_id}"
                    )

    def record_hybrid_ranking(self, platform, ranking):
        """Persist the combined Python and LLM ranking."""

        now = self.now()

        with closing(self.connect()) as connection:
            with connection:
                cursor = connection.execute("""
                    UPDATE tasks
                    SET
                        python_score = ?,
                        llm_score = ?,
                        combined_score = ?,
                        technical_fit = ?,
                        recommended = ?,
                        requires_review = ?,
                        missing_skills = ?,
                        ranking_reasons = ?,
                        updated_at = ?
                    WHERE platform = ? AND task_id = ?
                """, (
                    ranking.python_score,
                    ranking.llm_score,
                    ranking.combined_score,
                    int(ranking.technical_fit),
                    int(ranking.recommended),
                    int(ranking.requires_review),
                    json.dumps(ranking.missing_skills),
                    json.dumps(ranking.reasons),
                    now,
                    platform,
                    ranking.task_id,
                ))

                if cursor.rowcount == 0:
                    raise ValueError(
                        f"Task not found: {platform}/{ranking.task_id}"
                    )

    def update_status(self, platform, task_id, status):
        """Change the lifecycle status of a task."""

        status = TaskStatus(status).value

        with closing(self.connect()) as connection:
            with connection:
                cursor = connection.execute("""
                    UPDATE tasks
                    SET status = ?, updated_at = ?
                    WHERE platform = ? AND task_id = ?
                """, (
                    status,
                    self.now(),
                    platform,
                    task_id,
                ))

                return cursor.rowcount > 0

    def get_task(self, platform, task_id):
        """Retrieve one task."""

        with closing(self.connect()) as connection:
            row = connection.execute("""
                SELECT * FROM tasks
                WHERE platform = ? AND task_id = ?
            """, (platform, task_id)).fetchone()

        return self._decode(row) if row else None

    def list_tasks(
        self,
        status=None,
        eligible_only=False,
        recommended_only=False,
    ):
        """Retrieve tasks with optional filters."""

        query = "SELECT * FROM tasks WHERE 1=1"
        parameters = []

        if status is not None:
            status = TaskStatus(status).value
            query += " AND status = ?"
            parameters.append(status)

        if eligible_only:
            query += " AND eligible = 1"

        if recommended_only:
            query += " AND recommended = 1"

        query += """
            ORDER BY
                COALESCE(combined_score, score, 0) DESC,
                discovered_at DESC
        """

        with closing(self.connect()) as connection:
            rows = connection.execute(
                query, parameters
            ).fetchall()

        return [self._decode(row) for row in rows]

    @staticmethod
    def _decode(row):
        """Convert a SQLite row into a Python dictionary."""

        task = dict(row)

        json_fields = (
            "languages",
            "requirements",
            "matched_skills",
            "specialized_requirements",
            "evaluation_reasons",
            "missing_skills",
            "ranking_reasons",
        )

        for field in json_fields:
            if task[field] is not None:
                task[field] = json.loads(task[field])

        boolean_fields = (
            "eligible",
            "technical_fit",
            "recommended",
            "requires_review",
        )

        for field in boolean_fields:
            if task[field] is not None:
                task[field] = bool(task[field])

        return task

