from enum import Enum


class Severity(str, Enum):

    CRITICAL = "Critical"

    HIGH = "High"

    MEDIUM = "Medium"

    LOW = "Low"

    INFO = "Info"


def severity_from_penalty(penalty: int) -> Severity:

    if penalty >= 30:
        return Severity.CRITICAL

    if penalty >= 20:
        return Severity.HIGH

    if penalty >= 10:
        return Severity.MEDIUM

    if penalty >= 5:
        return Severity.LOW

    return Severity.INFO