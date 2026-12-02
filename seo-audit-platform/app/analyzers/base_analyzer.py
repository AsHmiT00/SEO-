"""
Base class for all SEO analyzers.
"""

from abc import ABC, abstractmethod

from app.utils.models import ParsedPage
from app.utils.models import AnalyzerResult

from app.analyzers.core.scoring import ScoreCalculator
from app.analyzers.core.issue import Issue
from app.analyzers.core.severity import severity_from_penalty


class BaseAnalyzer(ABC):

    analyzer_name = ""

    def __init__(self):

        self.reset()

    def reset(self):

        self.score = 100

        self.issues = []

        self.recommendations = []

        self.details = {}

        self.scoring = ScoreCalculator()

    # -------------------------------------------------------
    # Legacy Support
    # -------------------------------------------------------

    def add_issue(
        self,
        issue: str,
        recommendation: str,
        penalty: int
    ):

        self.issues.append(issue)

        self.recommendations.append(recommendation)

        self.score = max(self.score - penalty, 0)

        self.scoring.add(

            Issue(

                code="LEGACY",

                title=issue,

                severity=severity_from_penalty(
                    penalty
                ),

                penalty=penalty,

                recommendation=recommendation,

                evidence={}

            )

        )

    # -------------------------------------------------------
    # Production API
    # -------------------------------------------------------

    def penalize(

        self,

        code: str,

        issue: str,

        recommendation: str,

        penalty: int,

        evidence: dict | None = None

    ):

        self.issues.append(issue)

        self.recommendations.append(recommendation)

        self.score = max(self.score - penalty, 0)

        self.scoring.add(

            Issue(

                code=code,

                title=issue,

                severity=severity_from_penalty(
                    penalty
                ),

                penalty=penalty,

                recommendation=recommendation,

                evidence=evidence or {}

            )

        )

    def add_detail(

        self,

        key,

        value

    ):

        self.details[key] = value

    def build_result(self):

        return AnalyzerResult(

            analyzer=self.analyzer_name,

            score=self.score,

            status=self.get_status(),

            issues=self.issues,

            recommendations=self.recommendations,

            details=self.details

        )

    def get_status(self):

        if self.score >= 90:
            return "Excellent"

        if self.score >= 75:
            return "Good"

        if self.score >= 50:
            return "Average"

        return "Poor"

    @abstractmethod
    def analyze(

        self,

        page: ParsedPage

    ) -> AnalyzerResult:

        pass