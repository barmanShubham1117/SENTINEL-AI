import asyncio
import copy
import json
import re
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    OpenAIError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

from app.llm.config import LLMSettings
from app.llm.errors import (
    LLMConfigurationError,
    LLMInvalidResponseError,
    LLMProviderError,
    LLMQuotaExceededError,
    LLMRefusalError,
)
from app.llm.models import LLMMetadata, LLMResult, OutputT, TokenUsage
from app.logging_config import get_logger
from app.logging_utils import log_api_payload
from app.llm.providers.base import LLMProvider

logger = get_logger(__name__)
_RETRYABLE_STATUS_CODES = {408, 409, 425, 429, 500, 502, 503, 504}
_QUOTA_ERROR_CODES = {"insufficient_quota", "billing_hard_limit_reached"}


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        settings: LLMSettings,
        *,
        client: Any | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if settings.api_key is None or not settings.api_key.get_secret_value():
            raise LLMConfigurationError("LLM_API_KEY is required for this provider.")
        if (
            settings.provider in {"openai_compatible", "groq"}
            and settings.base_url is None
        ):
            raise LLMConfigurationError(
                f"LLM_BASE_URL is required for the {settings.provider} provider."
            )

        self._settings = settings
        self._sleep = sleep
        if client is None:
            client_options: dict[str, Any] = {
                "api_key": settings.api_key.get_secret_value(),
                "timeout": settings.timeout_seconds,
                "max_retries": 0,
            }
            if settings.base_url is not None:
                client_options["base_url"] = str(settings.base_url)
            self._client = AsyncOpenAI(**client_options)
        else:
            self._client = client

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[OutputT],
    ) -> LLMResult[OutputT]:
        if not system_prompt.strip():
            raise LLMConfigurationError("An agent system prompt must not be empty.")

        request = {
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        user_input.model_dump(mode="json"),
                        ensure_ascii=False,
                    ),
                },
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": self._schema_name(output_schema),
                    "strict": True,
                    "schema": self._strict_json_schema(
                        output_schema.model_json_schema()
                    ),
                },
            },
            "max_completion_tokens": self._settings.max_output_tokens,
        }

        started = time.perf_counter()
        completions: list[Any] = []
        for structured_attempt in range(2):
            completion = await self._complete_with_retries(request)
            completions.append(completion)
            try:
                output = self._parse_completion(completion, output_schema)
                break
            except LLMRefusalError:
                raise
            except LLMInvalidResponseError:
                if structured_attempt == 1:
                    raise
                logger.warning(
                    "LLM response failed schema validation provider=%s; retrying.",
                    self._settings.provider,
                )
                request = self._request_after_invalid_response(request)

        latency_ms = max(0.0, (time.perf_counter() - started) * 1000)
        usage = self._combined_token_usage(completions)
        metadata = LLMMetadata(
            provider=self._settings.provider,
            model=getattr(completion, "model", None) or self._settings.model,
            latency_ms=round(latency_ms, 2),
            token_usage=usage,
        )
        logger.info(
            "LLM generation completed provider=%s model=%s latency_ms=%.2f",
            metadata.provider,
            metadata.model,
            metadata.latency_ms,
        )
        return LLMResult(output=output, metadata=metadata)

    @staticmethod
    def _parse_completion(
        completion: Any,
        output_schema: type[OutputT],
    ) -> OutputT:
        choice = completion.choices[0] if completion.choices else None
        if choice is None:
            raise LLMInvalidResponseError("The provider returned no response choices.")

        message = choice.message
        if getattr(message, "refusal", None):
            raise LLMRefusalError("The provider refused the structured request.")
        if getattr(choice, "finish_reason", None) == "length":
            raise LLMInvalidResponseError("The provider response was truncated.")
        content = message.content
        if not isinstance(content, str) or not content.strip():
            raise LLMInvalidResponseError("The provider returned an empty response.")

        try:
            output = output_schema.model_validate_json(content)
        except ValidationError as exc:
            raise LLMInvalidResponseError(
                f"The provider response did not match {output_schema.__name__}."
            ) from exc
        return output

    @staticmethod
    def _request_after_invalid_response(
        request: dict[str, Any],
    ) -> dict[str, Any]:
        retry_request = copy.deepcopy(request)
        system_message = retry_request["messages"][0]["content"]
        retry_request["messages"][0]["content"] = (
            system_message
            + "\nYour previous response did not satisfy the required schema. "
            "Return a new response that follows the schema exactly."
        )
        return retry_request

    async def _complete_with_retries(self, request: dict[str, Any]) -> Any:
        max_attempts = self._settings.max_retries + 1
        for attempt in range(max_attempts):
            try:
                log_api_payload(
                    logger,
                    f"LLM API request provider={self._settings.provider} "
                    f"attempt={attempt + 1}/{max_attempts}",
                    request,
                )
                completion = await self._client.chat.completions.create(**request)
                response_payload = (
                    completion.model_dump(mode="json")
                    if callable(getattr(completion, "model_dump", None))
                    else completion
                )
                log_api_payload(
                    logger,
                    f"LLM API response provider={self._settings.provider}",
                    response_payload,
                )
                return completion
            except OpenAIError as exc:
                if isinstance(exc, APIStatusError):
                    log_api_payload(
                        logger,
                        f"LLM API error response provider={self._settings.provider}",
                        {
                            "status_code": exc.status_code,
                            "body": exc.body,
                        },
                    )
                if self._is_quota_exhausted(exc):
                    logger.error(
                        "LLM quota exhausted provider=%s error_type=%s",
                        self._settings.provider,
                        type(exc).__name__,
                    )
                    raise LLMQuotaExceededError(
                        "The LLM provider quota is exhausted; check provider billing "
                        "and usage limits."
                    ) from exc
                if not self._is_retryable(exc):
                    logger.warning(
                        "LLM request rejected provider=%s error_type=%s",
                        self._settings.provider,
                        type(exc).__name__,
                    )
                    raise LLMProviderError(
                        "The LLM provider rejected the generation request."
                    ) from exc
                if attempt + 1 == max_attempts:
                    logger.error(
                        "LLM request retries exhausted provider=%s attempts=%d "
                        "error_type=%s",
                        self._settings.provider,
                        max_attempts,
                        type(exc).__name__,
                    )
                    raise LLMProviderError(
                        f"The LLM provider request failed after {max_attempts} attempts."
                    ) from exc
                delay = self._settings.retry_base_delay_seconds * (2**attempt)
                logger.warning(
                    "Retrying transient LLM failure provider=%s attempt=%d/%d",
                    self._settings.provider,
                    attempt + 1,
                    max_attempts,
                )
                await self._sleep(delay)

        raise LLMProviderError("The LLM provider request ended unexpectedly.")

    @staticmethod
    def _is_retryable(error: OpenAIError) -> bool:
        if isinstance(error, RateLimitError):
            return not OpenAIProvider._is_quota_exhausted(error)
        if isinstance(error, (APIConnectionError, APITimeoutError, InternalServerError)):
            return True
        return (
            isinstance(error, APIStatusError)
            and error.status_code in _RETRYABLE_STATUS_CODES
        )

    @staticmethod
    def _is_quota_exhausted(error: OpenAIError) -> bool:
        codes: list[str] = []
        code = getattr(error, "code", None)
        if isinstance(code, str):
            codes.append(code.lower())

        body = getattr(error, "body", None)
        if isinstance(body, Mapping):
            detail = body.get("error")
            if isinstance(detail, Mapping):
                for key in ("code", "type"):
                    value = detail.get(key)
                    if isinstance(value, str):
                        codes.append(value.lower())

        message = str(error).lower()
        return any(code in _QUOTA_ERROR_CODES for code in codes) or any(
            code in message for code in _QUOTA_ERROR_CODES
        )

    @staticmethod
    def _schema_name(schema: type[BaseModel]) -> str:
        name = re.sub(r"[^a-zA-Z0-9_-]", "_", schema.__name__).lower()
        return name[:64] or "structured_response"

    @staticmethod
    def _strict_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
        strict_schema = copy.deepcopy(schema)

        def make_strict(node: Any) -> None:
            if isinstance(node, dict):
                node.pop("default", None)
                if node.get("type") == "object":
                    properties = node.get("properties", {})
                    if isinstance(properties, dict):
                        node["required"] = list(properties)
                        node["additionalProperties"] = False
                for child in node.values():
                    make_strict(child)
            elif isinstance(node, list):
                for child in node:
                    make_strict(child)

        make_strict(strict_schema)
        return strict_schema

    @staticmethod
    def _token_usage(usage: Any | None) -> TokenUsage | None:
        if usage is None:
            return None

        def count(attribute: str) -> int | None:
            value = getattr(usage, attribute, None)
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                return value
            return None

        token_usage = TokenUsage(
            input_tokens=count("prompt_tokens"),
            output_tokens=count("completion_tokens"),
            total_tokens=count("total_tokens"),
        )
        return (
            token_usage
            if any(
                value is not None
                for value in (
                    token_usage.input_tokens,
                    token_usage.output_tokens,
                    token_usage.total_tokens,
                )
            )
            else None
        )

    @staticmethod
    def _combined_token_usage(completions: list[Any]) -> TokenUsage | None:
        usages = [
            usage
            for completion in completions
            if (usage := OpenAIProvider._token_usage(
                getattr(completion, "usage", None)
            ))
            is not None
        ]
        if not usages:
            return None

        def total(attribute: str) -> int | None:
            counts = [getattr(usage, attribute) for usage in usages]
            if any(count is None for count in counts):
                return None
            return sum(counts)

        combined = TokenUsage(
            input_tokens=total("input_tokens"),
            output_tokens=total("output_tokens"),
            total_tokens=total("total_tokens"),
        )
        return combined if any(
            count is not None
            for count in (
                combined.input_tokens,
                combined.output_tokens,
                combined.total_tokens,
            )
        ) else None
