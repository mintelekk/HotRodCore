
import unittest

from execution.sandbox.docker_executor import DockerExecutor


class TestDockerExecutor(unittest.IsolatedAsyncioTestCase):

    async def test_successful_execution(self):
        executor = DockerExecutor()

        result = await executor.execute(
            "print(2 + 3)"
        )

        self.assertTrue(result.success)
        self.assertEqual(result.output.strip(), "5")

    async def test_syntax_error(self):
        executor = DockerExecutor()

        result = await executor.execute(
            "print("
        )

        self.assertFalse(result.success)
        self.assertIn("SyntaxError", result.error)

    async def test_empty_code(self):
        executor = DockerExecutor()

        result = await executor.execute("")

        self.assertFalse(result.success)
        self.assertIn("empty", result.error)

    async def test_timeout(self):
        executor = DockerExecutor(timeout=2)

        result = await executor.execute(
            "while True: pass"
        )

        self.assertFalse(result.success)
        self.assertIn("timed out", result.error)

    async def test_network_disabled(self):
        executor = DockerExecutor()

        result = await executor.execute(
            "import socket; socket.create_connection(('1.1.1.1', 80), timeout=2)"
        )

        self.assertFalse(result.success)


if __name__ == "__main__":
    unittest.main()

