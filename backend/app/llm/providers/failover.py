from pydantic import BaseModel

from app.llm.errors import LLMInvalidResponseError, LLMProviderError
from app.logging_config import get_logger
from app.llm.models import LLMResult, OutputT
from app.llm.providers.base import LLMProvider

logger = get_logger(__name__)


class FailoverProvider(LLMProvider):
    def __init__(
        self,
        *,
        primary: LLMProvider | None,
        fallback: LLMProvider,
    ) -> None:
        self._primary = primary
        self._fallback = fallback

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[OutputT],
    ) -> LLMResult[OutputT]:
        if self._primary is None:
            logger.warning("Groq API key is missing; using Ollama fallback.")
            return await self._fallback.generate_structured(
                system_prompt=system_prompt,
                user_input=user_input,
                output_schema=output_schema,
            )

        try:
            return await self._primary.generate_structured(
                system_prompt=system_prompt,
                user_input=user_input,
                output_schema=output_schema,
            )
        except (LLMInvalidResponseError, LLMProviderError) as exc:
            logger.warning(
                "Primary LLM request failed with %s; trying Ollama fallback.",
                type(exc).__name__,
            )
            return await self._fallback.generate_structured(
                system_prompt=system_prompt,
                user_input=user_input,
                output_schema=output_schema,
            )
