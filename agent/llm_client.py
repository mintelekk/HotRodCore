
import json
import httpx

from marketplaces.models import Task


class LLMClient:

    def __init__(
        self,
        model="qwen3.5:4b",
        base_url="http://localhost:11434",
        timeout=300,
    ):
        self.model = model.removeprefix("ollama/")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        # Structured output schema for Ollama.
        self.schema = {
            "type": "object",
            "properties": {
                "technical_fit": {
                    "type": "boolean"
                },
                "fit_score": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100
                },
                "matched_skills": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "missing_skills": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "complexity": {
                    "type": "string",
                    "enum": ["low", "medium", "high"]
                },
                "estimated_hours": {
                    "type": "number",
                    "exclusiveMinimum": 0
                },
                "risks": {
                    "type": "array",
                    "items": {"type": "string"}
                },
                "reasoning": {
                    "type": "string"
                }
            },
            "required": [
                "technical_fit",
                "fit_score",
                "matched_skills",
                "missing_skills",
                "complexity",
                "estimated_hours",
                "risks",
                "reasoning"
            ],
            "additionalProperties": False
        }

    async def assess_task(
        self,
        task: Task,
        capabilities: dict,
    ) -> dict:

        task_data = {
            "platform": task.platform,
            "title": task.title,
            "description": task.description,
            "reward": (
                str(task.reward)
                if task.reward is not None
                else None
            ),
            "currency": task.currency,
            "languages": task.languages,
            "requirements": task.requirements,
        }

        system_prompt = """
You are an expert autonomous software development
agent evaluating marketplace opportunities.

Your job is to determine whether the AI development
system can realistically complete a given task.

Evaluate the AI system, NOT the human operator.

Consider three separate dimensions:

1. MODEL CAPABILITY
   What the Qwen model can understand, reason about,
   and generate code for.

2. TOOL CAPABILITY
   What software, tools, APIs, and integrations
   are actually available to the agent.

3. EXECUTION FEASIBILITY
   Whether the current system can implement, execute,
   test, debug, and deliver the requested work.

Important rules:

- Do not confuse model knowledge with installed tools.
- Do not assume Docker is integrated just because
  Docker is installed.
- Do not assume a language is executable just because
  the model can generate code in it.
- Distinguish existing capabilities from capabilities
  that could be implemented.
- Identify essential missing tools and integrations.
- Consider task complexity and realistic development time.
- Be conservative about complex autonomous tasks.
- Do not claim work has been completed, accepted,
  or submitted.
- Return only the structured assessment.
"""

        user_prompt = f"""
AI DEVELOPER CAPABILITY PROFILE:

{json.dumps(capabilities, indent=2)}

MARKETPLACE TASK:

{json.dumps(task_data, indent=2)}

Evaluate whether this AI development system can
realistically complete this marketplace task.

Consider:

1. Does the model have sufficient technical knowledge?
2. Are the necessary development tools installed?
3. Can the agent execute the required code?
4. Can it test and debug its implementation?
5. Are external APIs or services accessible?
6. What capabilities would need to be developed first?
7. Are there security, deployment, or delivery risks?

The matched_skills field should identify relevant
model or system capabilities.

The missing_skills field should identify genuinely
missing technical capabilities, tools, or integrations.

Do not list a capability as missing if it is already
available in the supplied profile.

A capability that could be implemented later is not
the same as a capability that currently exists.

Use the required JSON schema.
"""

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            "format": self.schema,
            "stream": False,
            "options": {
                "temperature": 0
            }
        }

        async with httpx.AsyncClient(
            timeout=self.timeout
        ) as client:

            response = await client.post(
                f"{self.base_url}/api/chat",
                json=payload
            )

            response.raise_for_status()

        envelope = response.json()

        content = envelope.get(
            "message", {}
        ).get("content")

        if not content:
            raise ValueError(
                f"Ollama returned an empty response: {envelope}"
            )

        try:
            result = json.loads(content)

        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Ollama returned invalid JSON: {content[:2000]}"
            ) from exc

        self._validate_result(result)

        return result

    @staticmethod
    def _validate_result(result: dict):
        """Validate the LLM assessment structure."""

        required = {
            "technical_fit",
            "fit_score",
            "matched_skills",
            "missing_skills",
            "complexity",
            "estimated_hours",
            "risks",
            "reasoning",
        }

        if not isinstance(result, dict):
            raise ValueError(
                "Assessment must be a JSON object"
            )

        missing_fields = required - result.keys()

        if missing_fields:
            raise ValueError(
                f"Missing assessment fields: {missing_fields}"
            )

        if not isinstance(result["technical_fit"], bool):
            raise ValueError(
                "technical_fit must be boolean"
            )

        if (
            not isinstance(result["fit_score"], int)
            or isinstance(result["fit_score"], bool)
            or not 0 <= result["fit_score"] <= 100
        ):
            raise ValueError(
                "fit_score must be an integer from 0 to 100"
            )

        if result["complexity"] not in {
            "low",
            "medium",
            "high",
        }:
            raise ValueError("Invalid complexity")

        hours = result["estimated_hours"]

        if (
            not isinstance(hours, (int, float))
            or isinstance(hours, bool)
            or hours <= 0
        ):
            raise ValueError(
                "estimated_hours must be positive"
            )

        for field in (
            "matched_skills",
            "missing_skills",
            "risks",
        ):
            if (
                not isinstance(result[field], list)
                or not all(
                    isinstance(item, str)
                    for item in result[field]
                )
            ):
                raise ValueError(
                    f"{field} must be an array of strings"
                )

        if not isinstance(result["reasoning"], str):
            raise ValueError(
                "reasoning must be a string"
            )

