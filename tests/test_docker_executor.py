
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
    async def test_output_limit(self):
        executor = DockerExecutor(max_output_bytes=1024)

        result = await executor.execute(
            "print('A' * 10000)"
        )

        self.assertFalse(result.success)
        self.assertIn("Output exceeded", result.error)


    async def test_code_length_limit(self):
        executor = DockerExecutor(max_code_length=10)

        result = await executor.execute(
            "print('This is too long')"
        )

        self.assertFalse(result.success)
        self.assertIn("maximum allowed length", result.error)


    async def test_invalid_timeout(self):
        executor = DockerExecutor(timeout=0)

        result = await executor.execute("print('hello')")

        self.assertFalse(result.success)
        self.assertIn("Timeout", result.error)

if __name__ == "__main__":
    unittest.main()

