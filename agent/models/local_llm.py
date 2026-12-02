
from dataclasses import dataclass
import httpx


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: str
    total_duration: int | None = None
    prompt_tokens: int | None = None
    response_tokens: int | None = None


class LocalLLM:
    """
    Sends prompts to a local Ollama model.
    """

    def __init__(
        self,
        model: str = "qwen3.5:4b",
        base_url: str = "http://localhost:11434",
        timeout: float = 300.0,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def generate(self, prompt: str) -> LLMResponse:
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                )

                response.raise_for_status()
                data = response.json()

        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Ollama request failed: {exc}"
            ) from exc

        content = data.get("response")

        if not isinstance(content, str):
            raise RuntimeError(
                "Ollama returned an invalid response."
            )

        return LLMResponse(
            content=content,
            model=data.get("model", self.model),
            provider="ollama",
            total_duration=data.get("total_duration"),
            prompt_tokens=data.get("prompt_eval_count"),
            response_tokens=data.get("eval_count"),
        )
	
