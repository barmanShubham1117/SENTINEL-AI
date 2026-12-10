"""Reusable agent contracts and implementations."""
from app.agents.bear_researcher import BearResearcherAgent
from app.agents.bull_researcher import BullResearcherAgent
from app.agents.cro import CROAgent
from app.agents.equity_research import EquityResearchAgent
from app.agents.macro_strategy import MacroStrategyAgent
from app.agents.verification import VerificationAgent

__all__ = [
    "BearResearcherAgent",
    "BullResearcherAgent",
    "CROAgent",
    "EquityResearchAgent",
    "MacroStrategyAgent",
    "VerificationAgent",
]
