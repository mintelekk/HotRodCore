
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskVerificationReport:
    passed: bool
    confidence: float = 0.0
    reasoning: str = ""
    unmet_requirements: list[str] = field(default_factory=list)


class TaskVerifier:
    def __init__(self, llm, passing_score: float = 0.8):
        if not 0 <= passing_score <= 1:
            raise ValueError("passing_score must be between 0 and 1.")

        self.llm = llm
        self.passing_score = passing_score

    async def verify(
        self,
        task: str,
        answer: str,
        execution_history: list[dict[str, Any]] | None = None,
    ) -> TaskVerificationReport:

        if not isinstance(task, str) or not task.strip():
            raise ValueError("Task must be a non-empty string.")

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Answer must be a non-empty string.")

        prompt = self._build_prompt(
            task,
            answer,
            execution_history or [],
        )

        response = await self.llm.generate(prompt)

        if not isinstance(response.content, str):
            raise ValueError("LLM response must contain text.")

        return self._parse_response(response.content)

    def _build_prompt(self, task, answer, execution_history):
        return f"""
You are HotRodCore's task verification system.

Determine whether the agent actually completed the user's task.

Evaluate:
1. Does the answer address the original task?
2. Is the answer factually and logically correct?
3. Are the requested requirements satisfied?
4. Does the execution history provide supporting evidence?

Do not assume a task is complete simply because a tool executed successfully.

USER TASK:
{task}

AGENT ANSWER:
{answer}

EXECUTION HISTORY:
{json.dumps(execution_history, indent=2, default=str)}

Return exactly one JSON object:

{{
    "completed": true,
    "confidence": 0.95,
    "reasoning": "The answer satisfies the requested calculation.",
    "unmet_requirements": []
}}

Confidence must be between 0 and 1.
If requirements are missing or the answer is incorrect, set completed to false.
Do not include Markdown or additional commentary.
"""

    def _parse_response(self, content: str) -> TaskVerificationReport:
        content = content.strip()

        if content.startswith("```"):
            lines = content.splitlines()
            if lines[-1].strip() == "```":
                lines = lines[1:-1]
            content = "\n".join(lines)

            if content.startswith("json"):
                content = content[4:].strip()

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON from task verification LLM.") from exc

        if not isinstance(data, dict):
            raise ValueError("Verification response must be a JSON object.")

        completed = data.get("completed")
        confidence = data.get("confidence")
        reasoning = data.get("reasoning")
        unmet = data.get("unmet_requirements")

        if not isinstance(completed, bool):
            raise ValueError("'completed' must be a boolean.")

        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ValueError("'confidence' must be between 0 and 1.")

        if not isinstance(reasoning, str):
            raise ValueError("'reasoning' must be a string.")

        if not isinstance(unmet, list) or not all(
            isinstance(item, str) for item in unmet
        ):
            raise ValueError("'unmet_requirements' must be a list of strings.")

        passed = (
            completed
            and confidence >= self.passing_score
            and len(unmet) == 0
        )

        return TaskVerificationReport(
            passed=passed,
            confidence=float(confidence),
            reasoning=reasoning,
            unmet_requirements=unmet,
        )
