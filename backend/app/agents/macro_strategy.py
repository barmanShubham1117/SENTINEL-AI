from app.agents.research import ResearchAgent, build_research_system_prompt
from app.schemas.research import MacroStrategyOutput


class MacroStrategyAgent(ResearchAgent[MacroStrategyOutput]):
    @property
    def system_prompt(self) -> str:
        return build_research_system_prompt(
            """You are SENTINEL AI's Macro Strategy Agent. Analyze supplied evidence
about RBI monetary policy, inflation, interest rates, economic developments, and
relevant sector implications. Explain possible transmission channels as
interpretations or hypotheses, not established causation. Use the corresponding
output fields, and state when there is insufficient evidence to infer a
company-level or sector-level effect."""
        )

    @property
    def output_schema(self) -> type[MacroStrategyOutput]:
        return MacroStrategyOutput
