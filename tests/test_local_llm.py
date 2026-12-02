from unittest.mock import patch, AsyncMock, MagicMock
import unittest

import httpx

from agent.models.local_llm import LocalLLM


class TestLocalLLM(unittest.IsolatedAsyncioTestCase):

    async def test_empty_prompt_rejected(self):
        llm = LocalLLM()

        with self.assertRaises(ValueError):
            await llm.generate("")


    @patch("agent.models.local_llm.httpx.AsyncClient")
    async def test_successful_generation(self, mock_client):
        mock_response = MagicMock()

        mock_response.json.return_value = {
            "model": "qwen3.5:4b",
            "response": "Hello from Qwen!",
            "total_duration": 1000000,
            "prompt_eval_count": 10,
            "eval_count": 5,
        }

        client_instance = (
            mock_client.return_value.__aenter__.return_value
        )

        client_instance.post = AsyncMock(
            return_value=mock_response
        )

        llm = LocalLLM()
        result = await llm.generate("Say hello")

        self.assertEqual(result.content, "Hello from Qwen!")
        self.assertEqual(result.provider, "ollama")
        self.assertEqual(result.model, "qwen3.5:4b")

    @patch("agent.models.local_llm.httpx.AsyncClient")
    async def test_connection_error(self, mock_client):
        client_instance = mock_client.return_value.__aenter__.return_value
        client_instance.post = AsyncMock(
            side_effect=httpx.ConnectError("Connection refused")
        )

        llm = LocalLLM()

        with self.assertRaises(RuntimeError):
            await llm.generate("Say hello")


if __name__ == "__main__":
    unittest.main()

