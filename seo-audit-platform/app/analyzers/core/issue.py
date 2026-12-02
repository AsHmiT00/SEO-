from dataclasses import dataclass

from .severity import Severity


@dataclass
class Issue:

    code: str

    title: str

    severity: Severity

    penalty: int

    recommendation: str

    evidence: dict