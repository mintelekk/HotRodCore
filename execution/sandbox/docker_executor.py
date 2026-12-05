
import asyncio
import uuid
from dataclasses import dataclass

from execution.tools.base import ToolResult


class OutputLimitExceeded(Exception):
    pass


@dataclass
class DockerExecutor:
    image: str = "python:3.12-slim"
    timeout: int = 10
    memory_limit: str = "128m"
    cpu_limit: float = 0.5
    max_code_length: int = 50_000
    max_output_bytes: int = 1_000_000

    async def _read_limited(self, stream) -> bytes:
        """Read output without allowing unlimited memory consumption."""
        output = bytearray()

        while True:
            chunk = await stream.read(65536)

            if not chunk:
                break

            if len(output) + len(chunk) > self.max_output_bytes:
                raise OutputLimitExceeded(
                    f"Output exceeded {self.max_output_bytes} bytes."
                )

            output.extend(chunk)

        return bytes(output)

    async def _remove_container(self, container_name: str) -> None:
        """Force-remove a container, if it still exists."""
        try:
            cleanup = await asyncio.create_subprocess_exec(
                "docker",
                "rm",
                "-f",
                container_name,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )

            await asyncio.wait_for(cleanup.wait(), timeout=5)

        except (FileNotFoundError, asyncio.TimeoutError):
            pass

    async def execute(self, code: str) -> ToolResult:
        if not isinstance(code, str):
            return ToolResult(
                success=False,
                error="Code must be a string.",
            )

        if not code.strip():
            return ToolResult(
                success=False,
                error="Code cannot be empty.",
            )

        if len(code) > self.max_code_length:
            return ToolResult(
                success=False,
                error="Code exceeds the maximum allowed length.",
            )

        if self.timeout <= 0:
            return ToolResult(
                success=False,
                error="Timeout must be greater than zero.",
            )

        container_name = f"hotrodcore-{uuid.uuid4().hex[:12]}"

        command = [
            "docker", "run",
            "--rm",
            "--name", container_name,
            "--network", "none",
            "--read-only",
            "--memory", self.memory_limit,
            "--memory-swap", self.memory_limit,
            "--cpus", str(self.cpu_limit),
            "--pids-limit", "64",
            "--ulimit", "nofile=64:64",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m",
            "--user", "65534:65534",
            "--workdir", "/tmp",
            self.image,
            "python", "-c", code,
        ]

        process = None
        stdout_task = None
        stderr_task = None

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout_task = asyncio.create_task(
                self._read_limited(process.stdout)
            )
            stderr_task = asyncio.create_task(
                self._read_limited(process.stderr)
            )

            await asyncio.wait_for(
                asyncio.gather(
                    process.wait(),
                    stdout_task,
                    stderr_task,
                ),
                timeout=self.timeout,
            )

            output = stdout_task.result().decode(
                "utf-8", errors="replace"
            )

            error_output = stderr_task.result().decode(
                "utf-8", errors="replace"
            )

            if process.returncode == 0:
                return ToolResult(
                    success=True,
                    output=output,
                    metadata={
                        "container": container_name,
                        "exit_code": 0,
                    },
                )

            return ToolResult(
                success=False,
                output=output,
                error=error_output or (
                    f"Container exited with code {process.returncode}."
                ),
                metadata={
                    "container": container_name,
                    "exit_code": process.returncode,
                },
            )

        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                error=f"Execution timed out after {self.timeout} seconds.",
                metadata={"container": container_name},
            )

        except OutputLimitExceeded as exc:
            return ToolResult(
                success=False,
                error=str(exc),
                metadata={"container": container_name},
            )

        except FileNotFoundError:
            return ToolResult(
                success=False,
                error="Docker executable was not found.",
            )

        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"{type(exc).__name__}: {exc}",
            )

        finally:
            # Stop the Docker CLI if it is still running.
            if process and process.returncode is None:
                process.terminate()

                try:
                    await asyncio.wait_for(
                        process.wait(), timeout=2
                    )
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()

            # Ensure the container is removed even after failures.
            await self._remove_container(container_name)

            # Retrieve any remaining reader task exceptions.
            pending = [
                task for task in (stdout_task, stderr_task)
                if task is not None
            ]

            if pending:
                await asyncio.gather(
                    *pending, return_exceptions=True
                )

