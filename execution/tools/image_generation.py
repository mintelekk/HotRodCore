"""OpenAI Images API tool for generating or editing original images."""

import base64
import os
from pathlib import Path
from uuid import uuid4

import httpx

from execution.tools.base import BaseTool, ToolResult
from execution.tools.web_research import _assert_public_https


class ImageGenerationTool(BaseTool):
    @property
    def name(self):
        return "generate_image"

    @property
    def description(self):
        return (
            "Generate an original image or create a new image guided by a public "
            "reference image URL. Saves it under deliverables/assets. Requires "
            "OPENAI_API_KEY and HOTRODCORE_ALLOW_PAID_APIS=1; image API usage may incur charges."
        )

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "maxLength": 32000},
                "reference_url": {"type": "string", "maxLength": 2048},
                "size": {"type": "string", "enum": ["1024x1024", "1536x1024", "1024x1536"]},
                "quality": {"type": "string", "enum": ["low", "medium", "high"]},
                "output_format": {"type": "string", "enum": ["png", "jpeg", "webp"]},
            },
            "required": ["prompt"],
        }

    async def execute(self, arguments):
        if os.environ.get("HOTRODCORE_ALLOW_PAID_APIS") != "1":
            return ToolResult(False, error="Set HOTRODCORE_ALLOW_PAID_APIS=1 to enable metered image generation.")
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            return ToolResult(False, error="OPENAI_API_KEY is not configured.")
        prompt = arguments["prompt"].strip()
        if not prompt:
            return ToolResult(False, error="Image prompt cannot be empty.")

        model = os.environ.get("HOTRODCORE_IMAGE_MODEL", "gpt-image-2.5-flare")
        payload = {
            "model": model,
            "prompt": prompt,
            "size": arguments.get("size", "1024x1024"),
            "quality": arguments.get("quality", "medium"),
            "output_format": arguments.get("output_format", "png"),
            "n": 1,
        }
        reference_url = arguments.get("reference_url")
        if reference_url:
            await _assert_public_https(reference_url)
            endpoint = "https://api.openai.com/v1/images/edits"
            payload["images"] = [{"image_url": reference_url}]
        else:
            endpoint = "https://api.openai.com/v1/images/generations"

        async with httpx.AsyncClient(timeout=240, trust_env=False) as client:
            response = await client.post(
                endpoint,
                headers={"Authorization": f"Bearer {key}"},
                json=payload,
            )
        response.raise_for_status()
        data = response.json().get("data") or []
        if not data or not data[0].get("b64_json"):
            raise ValueError("Image API response did not contain image bytes.")

        image_bytes = base64.b64decode(data[0]["b64_json"], validate=True)
        ext = payload["output_format"]
        destination = Path("deliverables/assets") / f"hotrodcore-{uuid4().hex}.{ext}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(image_bytes)
        return ToolResult(
            True,
            output={
                "path": str(destination.resolve()),
                "format": ext,
                "bytes": len(image_bytes),
                "revised_prompt": data[0].get("revised_prompt"),
            },
            metadata={"model": model, "reference_used": bool(reference_url)},
        )
