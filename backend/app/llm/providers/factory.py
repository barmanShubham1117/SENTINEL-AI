from app.llm.config import LLMSettings
from app.llm.errors import LLMConfigurationError
from app.logging_config import get_logger
from app.llm.providers.base import LLMProvider
from app.llm.providers.failover import FailoverProvider
from app.llm.providers.ollama import OllamaProvider
from app.llm.providers.openai import OpenAIProvider

logger = get_logger(__name__)


def create_llm_provider(settings: LLMSettings | None = None) -> LLMProvider:
    config = settings or LLMSettings.from_env()
    if config.provider not in {"openai", "openai_compatible", "groq"}:
        raise LLMConfigurationError(f"Unsupported LLM_PROVIDER: {config.provider}.")

    primary = (
        OpenAIProvider(config)
        if config.api_key is not None and config.api_key.get_secret_value()
        else None
    )
    fallback = OllamaProvider(
        model=config.ollama_model,
        url=str(config.ollama_url),
        timeout_seconds=config.ollama_timeout_seconds,
        context_length=config.ollama_context_length,
        max_output_tokens=config.max_output_tokens,
    )
    logger.info(
        "Configured LLM providers primary=%s fallback=ollama model=%s",
        config.provider if primary is not None else "disabled",
        config.ollama_model,
    )
    return FailoverProvider(primary=primary, fallback=fallback)
