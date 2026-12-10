from abc import ABC, abstractmethod

from pydantic import BaseModel

from app.llm.models import LLMResult, OutputT


class LLMProvider(ABC):
    @abstractmethod
    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[OutputT],
    ) -> LLMResult[OutputT]:
        """Generate content and validate it against a Pydantic schema."""
