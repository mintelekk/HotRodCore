
from dataclasses import dataclass, field

from execution.tools.base import ToolResult


@dataclass
class VerificationReport:
    passed: bool
    checks: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)


class ExecutionVerifier:

    def verify(self, result: ToolResult) -> VerificationReport:
        checks = []
        failures = []

        if not isinstance(result, ToolResult):
            return VerificationReport(
                passed=False,
                failures=["Result is not a valid ToolResult."]
            )

        # Check 1: Tool execution status
        if result.success:
            checks.append("Tool execution reported success.")
        else:
            failures.append(
                f"Tool execution failed: {result.error}"
            )

        # Check 2: Error consistency
        if result.success and result.error is None:
            checks.append("No execution error reported.")

        # Check 3: Exit code, when available
        exit_code = result.metadata.get("exit_code")

        if exit_code is not None:
            if exit_code == 0:
                checks.append("Process exited with code 0.")
            else:
                failures.append(
                    f"Process exited with code {exit_code}."
                )

        return VerificationReport(
            passed=len(failures) == 0,
            checks=checks,
            failures=failures
        )
