
import pytest

from agent.verifier import ExecutionVerifier
from execution.tools.base import ToolResult


@pytest.fixture
def verifier():
    return ExecutionVerifier()


def test_successful_execution(verifier):
    result = ToolResult(
        success=True,
        output="Hello World",
        metadata={"exit_code": 0}
    )

    report = verifier.verify(result)

    assert report.passed is True
    assert len(report.failures) == 0


def test_failed_execution(verifier):
    result = ToolResult(
        success=False,
        error="Execution timed out"
    )

    report = verifier.verify(result)

    assert report.passed is False
    assert len(report.failures) > 0


def test_nonzero_exit_code(verifier):
    result = ToolResult(
        success=True,
        output="Something went wrong",
        metadata={"exit_code": 1}
    )

    report = verifier.verify(result)

    assert report.passed is False


def test_success_without_exit_code(verifier):
    result = ToolResult(
        success=True,
        output=42
    )

    report = verifier.verify(result)

    assert report.passed is True


def test_invalid_result(verifier):
    report = verifier.verify("not a ToolResult")

    assert report.passed is False
