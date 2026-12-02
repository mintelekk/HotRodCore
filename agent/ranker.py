
from dataclasses import dataclass


@dataclass
class OpportunityRanking:
    task_id: str
    python_score: int
    llm_score: int
    combined_score: int
    technical_fit: bool
    recommended: bool
    requires_review: bool
    missing_skills: list[str]
    reasons: list[str]


class OpportunityRanker:

    def __init__(
        self,
        python_weight=0.20,
        llm_weight=0.80,
        recommendation_threshold=70,
    ):
        if not 0 <= python_weight <= 1:
            raise ValueError("Invalid Python weight")

        if not 0 <= llm_weight <= 1:
            raise ValueError("Invalid LLM weight")

        if abs(python_weight + llm_weight - 1.0) > 1e-9:
            raise ValueError("Weights must add up to 1.0")

        self.python_weight = python_weight
        self.llm_weight = llm_weight
        self.recommendation_threshold = recommendation_threshold

    def rank(self, python_evaluation, llm_assessment):

        python_score = python_evaluation.score
        llm_score = llm_assessment["fit_score"]

        combined_score = round(
            python_score * self.python_weight
            + llm_score * self.llm_weight
        )

        technical_fit = llm_assessment["technical_fit"]
        missing_skills = llm_assessment["missing_skills"]

        reasons = []

        if not python_evaluation.eligible:
            reasons.append(
                "Operational readiness check failed"
            )

        if not technical_fit:
            reasons.append(
                "Qwen identified insufficient technical feasibility"
            )

        if missing_skills:
            reasons.append(
                f"Missing capabilities: {', '.join(missing_skills)}"
            )

        if python_evaluation.eligible and technical_fit:
            reasons.append(
                "Operational and technical assessments passed"
            )

        expired = (
            "Deadline has passed" in python_evaluation.reasons
        )

        recommended = (
            python_evaluation.eligible
            and technical_fit
            and not missing_skills
            and not expired
            and combined_score >= self.recommendation_threshold
        )

        requires_review = (
            not recommended
            and not expired
            and python_evaluation.eligible
        )

        return OpportunityRanking(
            task_id=python_evaluation.task_id,
            python_score=python_score,
            llm_score=llm_score,
            combined_score=combined_score,
            technical_fit=technical_fit,
            recommended=recommended,
            requires_review=requires_review,
            missing_skills=missing_skills,
            reasons=reasons,
        )

