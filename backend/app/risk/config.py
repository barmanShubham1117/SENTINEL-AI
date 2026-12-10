import os

from app.risk.models import RiskLimits


def load_risk_limits() -> RiskLimits:
    return RiskLimits.model_validate(
        {
            "max_single_stock_allocation_pct": os.getenv(
                "RISK_MAX_SINGLE_STOCK_ALLOCATION_PCT",
                "10",
            ),
            "max_sector_allocation_pct": os.getenv(
                "RISK_MAX_SECTOR_ALLOCATION_PCT",
                "25",
            ),
            "max_portfolio_drawdown_pct": os.getenv(
                "RISK_MAX_PORTFOLIO_DRAWDOWN_PCT",
                "10",
            ),
            "max_positions": os.getenv("RISK_MAX_POSITIONS", "10"),
        }
    )
