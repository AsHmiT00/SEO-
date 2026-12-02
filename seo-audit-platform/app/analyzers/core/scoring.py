from .issue import Issue


class ScoreCalculator:

    def __init__(self):

        self.score = 100

        self.issues = []

    def add(self, issue: Issue):

        self.issues.append(issue)

        self.score -= issue.penalty

    @property
    def final_score(self):

        return max(self.score, 0)