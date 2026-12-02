
import unittest

from agent.models.model_router import (
    ModelConfig,
    ModelRouter,
    ModelUnavailableError,
)


class TestModelRouter(unittest.TestCase):

    def setUp(self):
        self.local_model = ModelConfig(
            provider="ollama",
            model="qwen3.5:4b",
            base_url="http://localhost:11434",
        )

        self.cloud_model = ModelConfig(
            provider="openai",
            model="example-cloud-model",
        )

    def test_low_complexity_uses_local_model(self):
        router = ModelRouter(local_model=self.local_model)

        route = router.route("low")

        self.assertEqual(route.model.provider, "ollama")
        self.assertEqual(route.model.model, "qwen3.5:4b")
        self.assertFalse(route.requires_human_review)

    def test_medium_complexity_uses_cloud_when_available(self):
        router = ModelRouter(
            local_model=self.local_model,
            cloud_model=self.cloud_model,
        )

        route = router.route("medium")

        self.assertEqual(route.model.provider, "openai")

    def test_medium_complexity_falls_back_to_local(self):
        router = ModelRouter(local_model=self.local_model)

        route = router.route("medium")

        self.assertEqual(route.model.provider, "ollama")
        self.assertTrue(route.requires_human_review)

    def test_high_complexity_requires_cloud(self):
        router = ModelRouter(local_model=self.local_model)

        with self.assertRaises(ModelUnavailableError):
            router.route("high")

    def test_high_complexity_uses_cloud(self):
        router = ModelRouter(
            local_model=self.local_model,
            cloud_model=self.cloud_model,
        )

        route = router.route("high")

        self.assertEqual(route.model.provider, "openai")

    def test_invalid_complexity_rejected(self):
        router = ModelRouter(local_model=self.local_model)

        with self.assertRaises(ValueError):
            router.route("extreme")


if __name__ == "__main__":
    unittest.main()

