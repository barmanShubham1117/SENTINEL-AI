from app.agents.research import ResearchAgent, build_research_system_prompt
from app.schemas.research import EquityResearchOutput


class EquityResearchAgent(ResearchAgent[EquityResearchOutput]):
    @property
    def system_prompt(self) -> str:
        return build_research_system_prompt(
            """You are SENTINEL AI's Equity Research Agent. Analyze the supplied
company fundamentals, revenue and profit trends, financial ratios when sourced,
public filings, and relevant company news. Use the corresponding output fields
for each topic. Include periods and units only when they are present in the
evidence. Explain what is unavailable or stale in unknowns and source limitations
in warnings. Do not create a target price."""
        )

    @property
    def output_schema(self) -> type[EquityResearchOutput]:
        return EquityResearchOutput
