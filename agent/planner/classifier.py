
from dataclasses import dataclass, field
import re


@dataclass
class Classification:
    category: str
    confidence: float
    matched_keywords: list[str] = field(default_factory=list)
    requires_review: bool = False


class TaskClassifier:
    """
    Classifies incoming work into a supported task category.
    """

    CATEGORIES = {
        "research": [
            "research", "investigate", "find information",
            "compare sources", "gather information",
        ],
        "data_analysis": [
            "analyze data", "csv", "spreadsheet", "dataset",
            "statistics", "visualization", "data analysis",
        ],
        "document_processing": [
            "pdf", "document", "extract text", "summarize document",
            "convert document", "word file",
        ],
        "writing": [
            "write", "draft", "article", "blog",
            "description", "copywriting", "proofread",
        ],
        "programming": [
            "python", "javascript", "typescript", "code",
            "program", "debug", "software", "script",
        ],
        "web_automation": [
            "website", "browser", "web automation",
            "web scraping", "form submission", "navigate website",
        ],
        "api_integration": [
            "api", "integration", "endpoint", "webhook",
            "rest api", "connect services",
        ],
    }

    def classify(self, work_item) -> Classification:
        """
        Determine the most likely category for a WorkItem.
        """

        text = " ".join([
            work_item.title,
            work_item.description,
            *work_item.requirements,
        ]).lower()

        scores = {}

        for category, keywords in self.CATEGORIES.items():
            matched = []

            for keyword in keywords:
                pattern = r"\b" + re.escape(keyword) + r"\b"

                if re.search(pattern, text):
                    matched.append(keyword)

            scores[category] = matched

        ranked = sorted(
            scores.items(),
            key=lambda item: len(item[1]),
            reverse=True,
        )

        best_category, best_matches = ranked[0]
        best_score = len(best_matches)
        second_score = len(ranked[1][1])

        if best_score == 0:
            return Classification(
                category="unclassified",
                confidence=0.0,
                requires_review=True,
            )

        confidence = min(0.95, 0.45 + (best_score - 1) * 0.15)

        requires_review = (
            best_score < 2 or best_score == second_score
        )

        return Classification(
            category=best_category,
            confidence=confidence,
            matched_keywords=best_matches,
            requires_review=requires_review,
        )

