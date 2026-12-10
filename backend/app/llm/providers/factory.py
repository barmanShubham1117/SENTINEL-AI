from app.llm.config import LLMSettings
from app.llm.errors import LLMConfigurationError
from app.llm.providers.base import LLMProvider
from app.llm.providers.openai import OpenAIProvider


def create_llm_provider(settings: LLMSettings | None = None) -> LLMProvider:
    config = settings or LLMSettings.from_env()
    if config.provider in {"openai", "openai_compatible"}:
        return OpenAIProvider(config)
    raise LLMConfigurationError(f"Unsupported LLM_PROVIDER: {config.provider}.")
