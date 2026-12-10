from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

OutputT = TypeVar("OutputT", bound=BaseModel)


class TokenUsage(BaseModel):
    model_config = ConfigDict(frozen=True)

    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)


class LLMMetadata(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)

    provider: str
    model: str
    latency_ms: float = Field(ge=0)
    token_usage: TokenUsage | None = None


@dataclass(frozen=True)
class LLMResult(Generic[OutputT]):
    output: OutputT
    metadata: LLMMetadata
