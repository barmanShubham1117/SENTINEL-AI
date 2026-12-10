class LLMError(Exception):
    """Base error for LLM configuration, provider, and response failures."""


class LLMConfigurationError(LLMError):
    """The selected provider is missing required configuration."""


class LLMProviderError(LLMError):
    """The configured provider could not complete a request."""


class LLMQuotaExceededError(LLMProviderError):
    """The provider account has exhausted its available quota."""


class LLMInvalidResponseError(LLMError):
    """The provider returned content that did not match the output schema."""


class LLMRefusalError(LLMInvalidResponseError):
    """The provider refused the request and should not be retried."""
