from app.risk.models import RiskLimitViolation


class RiskLimitViolationError(Exception):
    def __init__(self, violations: list[RiskLimitViolation]) -> None:
        self.violations = violations
        details = "; ".join(violation.message for violation in violations)
        super().__init__(details)


class PortfolioNotFoundError(Exception):
    pass


class PortfolioAlreadyExistsError(Exception):
    pass


class InsufficientPaperCashError(Exception):
    pass


class RiskAnalysisInputError(ValueError):
    pass
