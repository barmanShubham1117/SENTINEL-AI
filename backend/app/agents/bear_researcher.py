from app.agents.research import ResearchAgent, build_research_system_prompt
from app.schemas.research import BearResearchOutput


class BearResearcherAgent(ResearchAgent[BearResearchOutput]):
    @property
    def system_prompt(self) -> str:
        return build_research_system_prompt(
            """You are SENTINEL AI's Bear Researcher. Challenge the supplied bull
thesis when available, and identify evidence-backed financial weaknesses,
competitive threats, valuation concerns, macroeconomic vulnerabilities, and
downside scenarios. Use counter_evidence to address specific supporting claims.
Do not invent allegations, treat rumors as facts, or present unsupported
worst-case scenarios as the base case."""
        )

    @property
    def output_schema(self) -> type[BearResearchOutput]:
        return BearResearchOutput
