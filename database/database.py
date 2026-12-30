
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

                # Keep execution history separate from marketplace task data
                # so retries never overwrite earlier attempts.
                connection.executescript("""
                    CREATE TABLE IF NOT EXISTS task_executions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        task_row_id INTEGER NOT NULL REFERENCES tasks(id),
                        attempt_number INTEGER NOT NULL,
                        status TEXT NOT NULL CHECK (
                            status IN ('running', 'succeeded', 'failed')
                        ),
                        started_at TEXT NOT NULL,
                        finished_at TEXT,
                        result TEXT,
                        error TEXT,
                        UNIQUE(task_row_id, attempt_number)
                    );
                    CREATE TABLE IF NOT EXISTS tool_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        execution_id INTEGER NOT NULL REFERENCES task_executions(id),
                        tool_name TEXT NOT NULL,
                        input TEXT,
                        output TEXT,
                        succeeded INTEGER NOT NULL,
                        error TEXT,
                        duration_ms INTEGER,
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS verification_reports (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        execution_id INTEGER NOT NULL UNIQUE
                            REFERENCES task_executions(id),
                        passed INTEGER NOT NULL,
                        confidence REAL NOT NULL,
                        reasoning TEXT NOT NULL,
                        unmet_requirements TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS deliverables (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        execution_id INTEGER NOT NULL REFERENCES task_executions(id),
                        name TEXT NOT NULL,
                        path TEXT,
                        content TEXT,
                        content_type TEXT,
                        created_at TEXT NOT NULL,
                        CHECK (path IS NOT NULL OR content IS NOT NULL)
                    );
                """)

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

    def start_execution(self, platform, task_id):
        """Start a durable execution attempt and return its database ID."""
        now = self.now()
        with closing(self.connect()) as connection:
            with connection:
                task = connection.execute("""
                    SELECT id, status FROM tasks
                    WHERE platform = ? AND task_id = ?
                """, (platform, task_id)).fetchone()
                if task is None:
                    raise ValueError(f"Task not found: {platform}/{task_id}")
                if task["status"] not in ("approved", "failed"):
                    raise ValueError(
                        "A task must be approved before execution; "
                        f"current status is {task['status']}"
                    )
                active = connection.execute("""
                    SELECT 1 FROM task_executions
                    WHERE task_row_id = ? AND status = 'running'
                """, (task["id"],)).fetchone()
                if active is not None:
                    raise ValueError(
                        "Task already has a running attempt: "
                        f"{platform}/{task_id}"
                    )
                attempt = connection.execute("""
                    SELECT COALESCE(MAX(attempt_number), 0) + 1
                    FROM task_executions WHERE task_row_id = ?
                """, (task["id"],)).fetchone()[0]
                cursor = connection.execute("""
                    INSERT INTO task_executions (
                        task_row_id, attempt_number, status, started_at
                    ) VALUES (?, ?, 'running', ?)
                """, (task["id"], attempt, now))
                connection.execute("""
                    UPDATE tasks SET status = 'in_progress', updated_at = ?
                    WHERE id = ?
                """, (now, task["id"]))
                return cursor.lastrowid

    def finish_execution(self, execution_id, succeeded, result=None, error=None):
        """Close an attempt once; failed attempts can be retried separately."""
        if not isinstance(succeeded, bool):
            raise ValueError("succeeded must be a boolean")
        now = self.now()
        with closing(self.connect()) as connection:
            with connection:
                cursor = connection.execute("""
                    UPDATE task_executions
                    SET status = ?, finished_at = ?, result = ?, error = ?
                    WHERE id = ? AND status = 'running'
                """, (
                    "succeeded" if succeeded else "failed", now,
                    self._serialize(result), error, execution_id,
                ))
                if cursor.rowcount == 0:
                    raise ValueError(f"Running execution not found: {execution_id}")
                if not succeeded:
                    connection.execute("""
                        UPDATE tasks SET status = 'failed', updated_at = ?
                        WHERE id = (
                            SELECT task_row_id FROM task_executions WHERE id = ?
                        )
                    """, (now, execution_id))

    def recover_interrupted_execution(self, platform, task_id):
        """Close a locally running attempt when an operator explicitly retries it."""
        now = self.now()
        with closing(self.connect()) as connection:
            with connection:
                task = connection.execute("""
                    SELECT id, status FROM tasks
                    WHERE platform = ? AND task_id = ?
                """, (platform, task_id)).fetchone()
                if task is None:
                    raise ValueError(f"Task not found: {platform}/{task_id}")
                if task["status"] in ("submitted", "completed"):
                    raise ValueError(
                        f"Cannot retry a {task['status']} task: {platform}/{task_id}"
                    )

                active = connection.execute("""
                    SELECT id FROM task_executions
                    WHERE task_row_id = ? AND status = 'running'
                    ORDER BY attempt_number DESC LIMIT 1
                """, (task["id"],)).fetchone()
                if active is not None:
                    connection.execute("""
                        UPDATE task_executions
                        SET status = 'failed', finished_at = ?,
                            error = 'Attempt explicitly closed for operator retry.'
                        WHERE id = ? AND status = 'running'
                    """, (now, active["id"]))

                if task["status"] == "in_progress":
                    connection.execute("""
                        UPDATE tasks SET status = 'failed', updated_at = ?
                        WHERE id = ?
                    """, (now, task["id"]))
                return active is not None or task["status"] == "in_progress"

    def record_tool_log(
        self, execution_id, tool_name, input_data=None, output=None,
        succeeded=True, error=None, duration_ms=None,
    ):
        """Record a tool call, including failures, under an execution attempt."""
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("tool_name must be a non-empty string")
        with closing(self.connect()) as connection:
            with connection:
                exists = connection.execute(
                    "SELECT 1 FROM task_executions WHERE id = ?", (execution_id,)
                ).fetchone()
                if exists is None:
                    raise ValueError(f"Execution not found: {execution_id}")
                cursor = connection.execute("""
                    INSERT INTO tool_logs (
                        execution_id, tool_name, input, output, succeeded,
                        error, duration_ms, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    execution_id, tool_name.strip(), self._serialize(input_data),
                    self._serialize(output), int(bool(succeeded)), error,
                    duration_ms, self.now(),
                ))
                return cursor.lastrowid

    def record_verification(self, execution_id, report):
        """Persist a task quality report for an execution attempt."""
        def value(name, default=None):
            if hasattr(report, name):
                return getattr(report, name)
            return report.get(name, default)

        passed = value("passed")
        confidence = value("confidence")
        reasoning = value("reasoning", "")
        unmet = value("unmet_requirements", [])
        if not isinstance(passed, bool):
            raise ValueError("Verification passed must be a boolean")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ValueError(
                "Verification confidence must be between 0 and 1"
            )
        if not isinstance(reasoning, str) or not isinstance(unmet, list):
            raise ValueError("Verification reasoning and unmet requirements are invalid")
        with closing(self.connect()) as connection:
            with connection:
                exists = connection.execute(
                    "SELECT 1 FROM task_executions WHERE id = ?", (execution_id,)
                ).fetchone()
                if exists is None:
                    raise ValueError(f"Execution not found: {execution_id}")
                cursor = connection.execute("""
                    INSERT INTO verification_reports (
                        execution_id, passed, confidence, reasoning,
                        unmet_requirements, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    execution_id, int(passed), float(confidence), reasoning,
                    json.dumps(unmet), self.now(),
                ))
                return cursor.lastrowid

    def save_deliverable(
        self, execution_id, name, path=None, content=None, content_type=None,
    ):
        """Attach a generated file or text artifact to an execution."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must be a non-empty string")
        if path is None and content is None:
            raise ValueError("A deliverable needs a path or content")
        with closing(self.connect()) as connection:
            with connection:
                exists = connection.execute(
                    "SELECT 1 FROM task_executions WHERE id = ?", (execution_id,)
                ).fetchone()
                if exists is None:
                    raise ValueError(f"Execution not found: {execution_id}")
                cursor = connection.execute("""
                    INSERT INTO deliverables (
                        execution_id, name, path, content, content_type, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    execution_id, name.strip(), path, content, content_type,
                    self.now(),
                ))
                return cursor.lastrowid

    def list_executions(self, platform, task_id):
        """Return attempts chronologically with tool logs and artifacts."""
        with closing(self.connect()) as connection:
            rows = connection.execute("""
                SELECT e.* FROM task_executions e
                JOIN tasks t ON t.id = e.task_row_id
                WHERE t.platform = ? AND t.task_id = ?
                ORDER BY e.attempt_number
            """, (platform, task_id)).fetchall()
            executions = []
            for row in rows:
                execution = dict(row)
                execution["result"] = self._deserialize(execution["result"])
                logs = connection.execute("""
                    SELECT * FROM tool_logs WHERE execution_id = ? ORDER BY id
                """, (row["id"],)).fetchall()
                execution["tool_logs"] = [
                    self._decode_json_columns(dict(log), ("input", "output"))
                    for log in logs
                ]
                report = connection.execute("""
                    SELECT * FROM verification_reports WHERE execution_id = ?
                """, (row["id"],)).fetchone()
                if report is not None:
                    verification = dict(report)
                    verification["passed"] = bool(verification["passed"])
                    verification["unmet_requirements"] = json.loads(
                        verification["unmet_requirements"]
                    )
                    execution["verification"] = verification
                else:
                    execution["verification"] = None
                items = connection.execute("""
                    SELECT * FROM deliverables WHERE execution_id = ? ORDER BY id
                """, (row["id"],)).fetchall()
                execution["deliverables"] = [dict(item) for item in items]
                executions.append(execution)
        return executions

    def list_task_ids_with_executions(self, platform=None):
        """Return task IDs that already have at least one execution attempt."""
        query = """
            SELECT DISTINCT t.task_id
            FROM task_executions e
            JOIN tasks t ON t.id = e.task_row_id
        """
        parameters = ()
        if platform is not None:
            query += " WHERE t.platform = ?"
            parameters = (platform,)
        with closing(self.connect()) as connection:
            rows = connection.execute(query, parameters).fetchall()
        return {row["task_id"] for row in rows}

    @staticmethod
    def _serialize(value):
        if value is None or isinstance(value, str):
            return value
        return json.dumps(value, default=str)

    @staticmethod
    def _deserialize(value):
        if value is None:
            return None
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return value

    @classmethod
    def _decode_json_columns(cls, row, fields):
        for field in fields:
            row[field] = cls._deserialize(row[field])
        return row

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

