
import asyncio
import uuid
from dataclasses import dataclass

from execution.tools.base import ToolResult


@dataclass
class DockerExecutor:
    image: str = "python:3.12-slim"
    timeout: int = 10
    memory_limit: str = "128m"
    cpu_limit: float = 0.5
    max_code_length: int = 50_000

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

        container_name = f"taskcore-{uuid.uuid4().hex[:12]}"

        command = [
            "docker", "run",
            "--rm",
            "--name", container_name,
            "--network", "none",
            "--read-only",
            "--memory", self.memory_limit,
            "--cpus", str(self.cpu_limit),
            "--pids-limit", "64",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
            "--user", "65534:65534",
            self.image,
            "python", "-c", code,
        ]

        process = None

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.timeout,
            )

            output = stdout.decode("utf-8", errors="replace")
            error_output = stderr.decode("utf-8", errors="replace")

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
                error=error_output or f"Container exited with code {process.returncode}.",
                metadata={
                    "container": container_name,
                    "exit_code": process.returncode,
                },
            )

        except asyncio.TimeoutError:
            if process and process.returncode is None:
                process.kill()
                await process.wait()

            return ToolResult(
                success=False,
                error=f"Execution timed out after {self.timeout} seconds.",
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

