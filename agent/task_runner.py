"""Run approved marketplace tasks with durable execution history."""

from agent.capability_gap_reporter import CapabilityGapReporter


class PersistentTaskRunner:
    """Connect a ToolAgent run to TaskDatabase records.

    The runner never accepts or submits marketplace work. A task must first be
    explicitly marked ``approved`` by the user; finishing only records a local
    result for review.
    """

    def __init__(self, agent, database):
        self.agent = agent
        self.database = database
        self.capability_gap_reporter = CapabilityGapReporter(
            llm=getattr(agent, "llm", None),
            available_tools=(
                agent.registry.list_tools()
                if getattr(agent, "registry", None) is not None
                else []
            ),
        )

    async def run(self, platform, task_id):
        task = self.database.get_task(platform, task_id)
        if task is None:
            raise ValueError(f"Task not found: {platform}/{task_id}")
        if task["status"] not in ("approved", "failed"):
            raise ValueError(
                "Approve the task before execution; "
                f"current status is {task['status']}"
            )

        execution_id = self.database.start_execution(platform, task_id)
        instructions = self._task_instructions(task)

        try:
            result = await self.agent.run(instructions)

            for call in result.tool_calls:
                tool_result = call.get("result") or {}
                self.database.record_tool_log(
                    execution_id=execution_id,
                    tool_name=call.get("name", "unknown"),
                    input_data=call.get("arguments"),
                    output=tool_result.get("output"),
                    succeeded=bool(tool_result.get("success")),
                    error=tool_result.get("error"),
                )

            if result.verification is not None:
                self.database.record_verification(
                    execution_id,
                    result.verification,
                )

            if result.answer:
                self.database.save_deliverable(
                    execution_id=execution_id,
                    name="answer.txt",
                    content=result.answer,
                    content_type="text/plain",
                )

            self.database.finish_execution(
                execution_id=execution_id,
                succeeded=result.success,
                result={"answer": result.answer},
                error=result.error,
            )
            if not result.success:
                try:
                    await self.capability_gap_reporter.record_failure(
                        task=task,
                        error=result.error,
                        tool_calls=result.tool_calls,
                        verification=result.verification,
                    )
                except Exception:
                    # A reporting issue must not hide or change the task result.
                    pass
            return result
        except Exception as exc:
            # Preserve the failure for recovery after a crash or tool error.
            try:
                self.database.finish_execution(
                    execution_id=execution_id,
                    succeeded=False,
                    error=f"{type(exc).__name__}: {exc}",
                )
            except ValueError:
                # The attempt may already have been finalized above.
                pass
            try:
                await self.capability_gap_reporter.record_failure(
                    task=task,
                    error=f"{type(exc).__name__}: {exc}",
                )
            except Exception:
                pass
            raise

    @staticmethod
    def _task_instructions(task):
        requirements = task.get("requirements") or []
        languages = task.get("languages") or []
        parts = [
            f"Marketplace task: {task['title']}",
            task["description"],
        ]
        if requirements:
            parts.append("Requirements:\n- " + "\n- ".join(requirements))
        if languages:
            parts.append("Relevant skills/languages: " + ", ".join(languages))
        parts.append(
            "Prepare the requested work and a clear deliverable. "
            "Do not claim external submission or payment has occurred."
        )
        return "\n\n".join(parts)
