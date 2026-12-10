from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from app.agents.errors import AgentInputValidationError, AgentOutputValidationError
from app.llm.errors import LLMError
from app.llm.models import LLMMetadata, LLMResult
from app.llm.providers.base import LLMProvider
from app.logging_config import get_logger

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)
logger = get_logger(__name__)


@dataclass(frozen=True)
class AgentResult(Generic[OutputT]):
    output: OutputT
    metadata: LLMMetadata


class BaseAgent(ABC, Generic[InputT, OutputT]):
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system instructions for this agent."""

    @property
    @abstractmethod
    def input_schema(self) -> type[InputT]:
        """Return this agent's validated input schema."""

    @property
    @abstractmethod
    def output_schema(self) -> type[OutputT]:
        """Return this agent's validated output schema."""

    async def run(
        self,
        agent_input: InputT | Mapping[str, object],
    ) -> AgentResult[OutputT]:
        agent_name = type(self).__name__
        try:
            validated_input = self.input_schema.model_validate(
                self._input_payload(agent_input)
            )
        except ValidationError as exc:
            logger.warning(
                "Agent input validation failed agent=%s error_type=%s",
                agent_name,
                type(exc).__name__,
            )
            raise AgentInputValidationError(
                f"Input did not match {self.input_schema.__name__}."
            ) from exc

        logger.info("Agent started agent=%s", agent_name)
        try:
            provider_result: LLMResult[OutputT] = (
                await self._provider.generate_structured(
                    system_prompt=self.system_prompt,
                    user_input=validated_input,
                    output_schema=self.output_schema,
                )
            )
        except LLMError as exc:
            logger.warning(
                "Agent provider request failed agent=%s error_type=%s",
                agent_name,
                type(exc).__name__,
            )
            raise
        try:
            validated_output = self.output_schema.model_validate(
                self._output_payload(provider_result.output)
            )
        except ValidationError as exc:
            logger.warning(
                "Agent output validation failed agent=%s error_type=%s",
                agent_name,
                type(exc).__name__,
            )
            raise AgentOutputValidationError(
                f"Provider output did not match {self.output_schema.__name__}."
            ) from exc

        logger.info(
            "Agent completed agent=%s provider=%s model=%s latency_ms=%.2f",
            agent_name,
            provider_result.metadata.provider,
            provider_result.metadata.model,
            provider_result.metadata.latency_ms,
        )
        return AgentResult(
            output=validated_output,
            metadata=provider_result.metadata,
        )

    @staticmethod
    def _input_payload(
        agent_input: InputT | Mapping[str, object],
    ) -> Mapping[str, object]:
        if isinstance(agent_input, BaseModel):
            return agent_input.model_dump(mode="python")
        return agent_input

    @staticmethod
    def _output_payload(output: object) -> object:
        if isinstance(output, BaseModel):
            return output.model_dump(mode="python")
        return output
