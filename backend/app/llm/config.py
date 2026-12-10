import os
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, Field, SecretStr, ValidationError

from app.llm.errors import LLMConfigurationError


class LLMSettings(BaseModel):
    provider: Literal["openai", "openai_compatible"] = "openai"
    model: str = Field(min_length=1)
    api_key: SecretStr | None = None
    base_url: AnyHttpUrl | None = None
    timeout_seconds: float = Field(default=30.0, gt=0, allow_inf_nan=False)
    max_retries: int = Field(default=2, ge=0, le=5)
    retry_base_delay_seconds: float = Field(
        default=0.5,
        ge=0,
        allow_inf_nan=False,
    )
    max_output_tokens: int = Field(default=2000, gt=0)

    @classmethod
    def from_env(cls) -> "LLMSettings":
        model = os.getenv("LLM_MODEL", "").strip()
        if not model:
            raise LLMConfigurationError(
                "LLM_MODEL must be set before using a hosted LLM provider."
            )

        api_key = os.getenv("LLM_API_KEY", "").strip()
        base_url = os.getenv("LLM_BASE_URL", "").strip()
        try:
            return cls(
                provider=os.getenv("LLM_PROVIDER", "openai").strip().lower()
                or "openai",
                model=model,
                api_key=SecretStr(api_key) if api_key else None,
                base_url=base_url or None,
                timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
                max_retries=int(os.getenv("LLM_MAX_RETRIES", "2")),
                retry_base_delay_seconds=float(
                    os.getenv("LLM_RETRY_BASE_DELAY_SECONDS", "0.5")
                ),
                max_output_tokens=int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "2000")),
            )
        except (ValidationError, ValueError) as exc:
            raise LLMConfigurationError(
                "LLM environment configuration is invalid."
            ) from exc
