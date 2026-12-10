from app.agents.research import ResearchAgent, build_research_system_prompt
from app.schemas.research import BullResearchOutput


class BullResearcherAgent(ResearchAgent[BullResearchOutput]):
    @property
    def system_prompt(self) -> str:
        return build_research_system_prompt(
            """You are SENTINEL AI's Bull Researcher. Build the strongest reasonable
positive thesis from the supplied evidence and prior research. Present
evidence-backed supporting arguments, plausible catalysts, explicit assumptions,
and conditions that would invalidate or weaken the thesis. Address supplied
counterpoints rather than ignoring them. Do not treat momentum as proof of
fundamental quality or turn a scenario into a price target."""
        )

    @property
    def output_schema(self) -> type[BullResearchOutput]:
        return BullResearchOutput
