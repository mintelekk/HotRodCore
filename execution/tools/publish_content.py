"""Draft content locally or publish to configured social accounts."""

import base64
import html
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import httpx

from execution.tools.base import BaseTool, ToolResult
from execution.tools.web_research import _assert_public_https


class PublishContentTool(BaseTool):
    PLATFORMS = ("medium", "devto", "x", "bluesky")

    @property
    def name(self):
        return "publish_content"

    @property
    def description(self):
        return (
            "Prepare a local platform-formatted draft, or publish to DEV.to, X, "
            "or Bluesky when publish=true, credentials are configured, and "
            "HOTRODCORE_ALLOW_PUBLICATION=1. Medium is always saved as a local "
            "draft because its API rules prohibit automatically generated posts."
        )

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "platform": {"type": "string", "enum": list(self.PLATFORMS)},
                "title": {"type": "string", "maxLength": 300},
                "content_markdown": {"type": "string", "maxLength": 50000},
                "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
                "image_path": {"type": "string", "maxLength": 2048},
                "image_url": {"type": "string", "maxLength": 2048},
                "image_alt": {"type": "string", "maxLength": 500},
                "publish": {"type": "boolean"},
            },
            "required": ["platform", "title", "content_markdown"],
        }

    async def execute(self, arguments):
        platform = arguments["platform"]
        title = arguments["title"].strip()
        body = arguments["content_markdown"].strip()
        if not title or not body:
            return ToolResult(False, error="Title and content must be non-empty.")
        publish = arguments.get("publish", False) is True
        draft = self._save_draft(platform, title, body, arguments.get("image_path"))

        if platform == "medium":
            return ToolResult(
                True,
                output={
                    "status": "draft_saved",
                    "path": str(draft.resolve()),
                    "manual_publish_required": True,
                    "reason": "Medium no longer issues new API tokens and prohibits automatically generated posts via its API.",
                },
            )
        if not publish:
            return ToolResult(True, output={"status": "draft_saved", "path": str(draft.resolve())})
        if os.environ.get("HOTRODCORE_ALLOW_PUBLICATION") != "1":
            return ToolResult(
                True,
                output={
                    "status": "draft_saved",
                    "path": str(draft.resolve()),
                    "publish_blocked": "Set HOTRODCORE_ALLOW_PUBLICATION=1 after reviewing the content and configuring platform credentials.",
                },
            )

        if platform == "devto":
            result = await self._publish_devto(arguments, title, body)
        elif platform == "x":
            result = await self._publish_x(arguments, title, body)
        else:
            result = await self._publish_bluesky(arguments, title, body)
        result["draft_path"] = str(draft.resolve())
        return ToolResult(True, output=result)

    @staticmethod
    def _save_draft(platform, title, body, image_path):
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "draft"
        destination = Path("deliverables/social-drafts") / platform / f"{slug}-{uuid4().hex[:8]}.md"
        destination.parent.mkdir(parents=True, exist_ok=True)
        image_note = f"\n\nGenerated image: `{image_path}`" if image_path else ""
        destination.write_text(f"# {title}\n\n{body}{image_note}\n", encoding="utf-8")
        return destination

    @staticmethod
    def _generated_image_path(path):
        asset_root = Path("deliverables/assets").resolve()
        image = Path(path).resolve()
        if not image.is_relative_to(asset_root) or not image.is_file():
            raise ValueError("Only an existing image under deliverables/assets can be uploaded.")
        if image.stat().st_size > 5_000_000:
            raise ValueError("Image exceeds the 5 MB upload limit.")
        return image

    async def _publish_devto(self, arguments, title, body):
        key = os.environ.get("DEVTO_API_KEY")
        if not key:
            raise ValueError("DEVTO_API_KEY is not configured.")
        image_url = arguments.get("image_url")
        if image_url:
            await _assert_public_https(image_url)
        article = {
            "title": title,
            "body_markdown": body,
            "published": True,
            "tags": arguments.get("tags", [])[:4],
        }
        if image_url:
            article["main_image"] = image_url
        async with httpx.AsyncClient(timeout=45, trust_env=False) as client:
            response = await client.post(
                "https://dev.to/api/articles",
                headers={"api-key": key, "Accept": "application/vnd.forem.api-v1+json"},
                json={"article": article},
            )
        self._raise_api_error("DEV.to", response)
        payload = response.json()
        return {"status": "published", "url": payload.get("url"), "id": payload.get("id")}

    async def _publish_x(self, arguments, title, body):
        token = os.environ.get("X_USER_ACCESS_TOKEN")
        if not token:
            raise ValueError("X_USER_ACCESS_TOKEN is not configured.")
        text = self._plain_text(f"{title}\n\n{body}")
        if len(text) > 280:
            raise ValueError("X post exceeds the conservative 280-character limit; shorten it or save it as a draft.")
        media_ids = []
        if arguments.get("image_path"):
            image = self._generated_image_path(arguments["image_path"])
            encoded = base64.b64encode(image.read_bytes()).decode("ascii")
            async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
                upload = await client.post(
                    "https://upload.x.com/1.1/media/upload.json",
                    headers={"Authorization": f"Bearer {token}"},
                    data={"media_data": encoded},
                )
                self._raise_api_error("X media upload", upload)
                media_id = upload.json().get("media_id_string")
                if not media_id:
                    raise ValueError("X media upload response did not include a media ID.")
                response = await client.post(
                    "https://api.x.com/2/tweets",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"text": text, "media": {"media_ids": [media_id]}},
                )
        else:
            async with httpx.AsyncClient(timeout=45, trust_env=False) as client:
                response = await client.post(
                    "https://api.x.com/2/tweets",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"text": text},
                )
        self._raise_api_error("X", response)
        post = response.json().get("data", {})
        return {"status": "published", "id": post.get("id"), "text": post.get("text")}

    async def _publish_bluesky(self, arguments, title, body):
        handle = os.environ.get("BSKY_HANDLE")
        password = os.environ.get("BSKY_APP_PASSWORD")
        if not handle or not password:
            raise ValueError("BSKY_HANDLE and BSKY_APP_PASSWORD are required.")
        service = os.environ.get("BSKY_SERVICE", "https://bsky.social").rstrip("/")
        if urlparse(service).scheme != "https":
            raise ValueError("Bluesky service must use HTTPS.")
        text = self._plain_text(f"{title}\n\n{body}")
        if len(text) > 300:
            raise ValueError("Bluesky post exceeds the conservative 300-character limit; shorten it or save it as a draft.")
        async with httpx.AsyncClient(timeout=45, trust_env=False) as client:
            session_response = await client.post(
                f"{service}/xrpc/com.atproto.server.createSession",
                json={"identifier": handle, "password": password},
            )
            self._raise_api_error("Bluesky login", session_response)
            session = session_response.json()
            token = session["accessJwt"]
            record = {
                "$type": "app.bsky.feed.post",
                "text": text,
                "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }
            if arguments.get("image_path"):
                image = self._generated_image_path(arguments["image_path"])
                image_bytes = image.read_bytes()
                if len(image_bytes) > 2_000_000:
                    raise ValueError("Bluesky image exceeds its 2 MB per-image limit.")
                mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(image.suffix.lower())
                if not mime:
                    raise ValueError("Bluesky image must be PNG, JPEG, or WebP.")
                upload = await client.post(
                    f"{service}/xrpc/com.atproto.repo.uploadBlob",
                    headers={"Authorization": f"Bearer {token}", "Content-Type": mime},
                    content=image_bytes,
                )
                self._raise_api_error("Bluesky image upload", upload)
                blob = upload.json()["blob"]
                record["embed"] = {
                    "$type": "app.bsky.embed.images",
                    "images": [{"alt": arguments.get("image_alt", ""), "image": blob}],
                }
            response = await client.post(
                f"{service}/xrpc/com.atproto.repo.createRecord",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "repo": session["did"],
                    "collection": "app.bsky.feed.post",
                    "record": record,
                },
            )
        self._raise_api_error("Bluesky", response)
        payload = response.json()
        rkey = payload.get("uri", "").rsplit("/", 1)[-1]
        return {
            "status": "published",
            "uri": payload.get("uri"),
            "url": f"https://bsky.app/profile/{session.get('handle', handle)}/post/{rkey}",
        }

    @staticmethod
    def _plain_text(markdown):
        text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", markdown)
        text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)
        text = re.sub(r"[*_`~]", "", text)
        return html.unescape(text).strip()

    @staticmethod
    def _raise_api_error(platform, response):
        if response.is_error:
            detail = response.text[:800]
            raise RuntimeError(f"{platform} API returned HTTP {response.status_code}: {detail}")
