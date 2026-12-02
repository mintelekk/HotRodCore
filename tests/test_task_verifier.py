
import json
import pytest
from types import SimpleNamespace

from agent.task_verifier import TaskVerifier


class MockLLM:
    def __init__(self, response):
        self.response = response

    async def generate(self, prompt):
        return SimpleNamespace(content=self.response)


@pytest.mark.asyncio
async def test_successful_verification():
    llm = MockLLM(json.dumps({
        "completed": True,
        "confidence": 0.95,
        "reasoning": "The answer is correct.",
        "unmet_requirements": [],
    }))

    verifier = TaskVerifier(llm)

    report = await verifier.verify(
        "Calculate 10 + 5",
        "15",
    )

    assert report.passed is True
    assert report.confidence == 0.95


@pytest.mark.asyncio
async def test_incorrect_answer():
    llm = MockLLM(json.dumps({
        "completed": False,
        "confidence": 0.95,
        "reasoning": "The answer is incorrect.",
        "unmet_requirements": ["Correct calculation"],
    }))

    verifier = TaskVerifier(llm)

    report = await verifier.verify(
        "Calculate 10 + 5",
        "20",
    )

    assert report.passed is False
    assert len(report.unmet_requirements) == 1


@pytest.mark.asyncio
async def test_low_confidence():
    llm = MockLLM(json.dumps({
        "completed": True,
        "confidence": 0.5,
        "reasoning": "The answer might be correct.",
        "unmet_requirements": [],
    }))

    verifier = TaskVerifier(llm)

    report = await verifier.verify("Calculate 2 + 2", "4")

    assert report.passed is False


@pytest.mark.asyncio
async def test_invalid_json():
    llm = MockLLM("This is not JSON")

    verifier = TaskVerifier(llm)

    with pytest.raises(ValueError):
        await verifier.verify("Calculate 2 + 2", "4")


@pytest.mark.asyncio
async def test_missing_requirements():
    llm = MockLLM(json.dumps({
        "completed": True,
        "confidence": 0.99,
        "reasoning": "Partially completed.",
        "unmet_requirements": ["Missing requested explanation"],
    }))

    verifier = TaskVerifier(llm)

    report = await verifier.verify("Explain and calculate", "The answer is 4")

    assert report.passed is False
