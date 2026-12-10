import json
import time
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.errors import LLMInvalidResponseError, LLMProviderError
from app.logging_config import get_logger
from app.logging_utils import log_api_payload
from app.llm.models import LLMMetadata, LLMResult, OutputT, TokenUsage
from app.llm.providers.base import LLMProvider

logger = get_logger(__name__)


class OllamaProvider(LLMProvider):
    def __init__(
        self,
        *,
        model: str,
        url: str,
        timeout_seconds: float,
        context_length: int,
        max_output_tokens: int,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._model = model
        self._url = url
        self._timeout_seconds = timeout_seconds
        self._context_length = context_length
        self._max_output_tokens = max_output_tokens
        self._client = client

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_input: BaseModel,
        output_schema: type[OutputT],
    ) -> LLMResult[OutputT]:
        if not system_prompt.strip():
            raise LLMProviderError("An agent system prompt must not be empty.")

        request = {
            "model": self._model,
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
            "format": output_schema.model_json_schema(),
            "stream": False,
            "options": {
                "num_ctx": self._context_length,
                "num_predict": self._max_output_tokens,
            },
        }

        started = time.perf_counter()
        logger.info("Calling Ollama fallback model=%s", self._model)
        log_api_payload(logger, "Ollama API request", request)
        try:
            if self._client is None:
                async with httpx.AsyncClient(
                    timeout=self._timeout_seconds
                ) as client:
                    response = await client.post(self._url, json=request)
            else:
                response = await self._client.post(
                    self._url,
                    json=request,
                    timeout=self._timeout_seconds,
                )
        except httpx.HTTPError as exc:
            logger.warning(
                "Ollama fallback request failed error_type=%s",
                type(exc).__name__,
            )
            raise LLMProviderError("The Ollama fallback request failed.") from exc

        if response.is_error:
            log_api_payload(
                logger,
                "Ollama API error response",
                {
                    "status_code": response.status_code,
                    "body": response.text,
                },
            )
        try:
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            logger.warning(
                "Ollama fallback request failed error_type=%s",
                type(exc).__name__,
            )
            raise LLMProviderError("The Ollama fallback request failed.") from exc
        except ValueError as exc:
            logger.warning(
                "Ollama fallback returned invalid JSON error_type=%s",
                type(exc).__name__,
            )
            log_api_payload(
                logger,
                "Ollama API invalid response",
                {"body": response.text},
            )
            raise LLMInvalidResponseError(
                "The Ollama fallback returned invalid JSON."
            ) from exc

        log_api_payload(
            logger,
            "Ollama API response",
            {"status_code": response.status_code, "body": payload},
        )

        if not isinstance(payload, dict):
            raise LLMInvalidResponseError(
                "The Ollama fallback returned an invalid response."
            )

        message = payload.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if payload.get("done_reason") == "length":
            raise LLMInvalidResponseError(
                "The Ollama fallback response was truncated."
            )
        if not isinstance(content, str) or not content.strip():
            raise LLMInvalidResponseError(
                "The Ollama fallback returned an empty response."
            )

        try:
            output = output_schema.model_validate_json(content)
        except ValidationError as exc:
            logger.warning(
                "Ollama output failed schema validation schema=%s",
                output_schema.__name__,
            )
            raise LLMInvalidResponseError(
                f"The Ollama fallback response did not match {output_schema.__name__}."
            ) from exc

        latency_ms = max(0.0, (time.perf_counter() - started) * 1000)
        usage = self._token_usage(payload)
        metadata = LLMMetadata(
            provider="ollama",
            model=payload.get("model") or self._model,
            latency_ms=round(latency_ms, 2),
            token_usage=usage,
        )
        logger.info(
            "Ollama generation completed model=%s latency_ms=%.2f",
            metadata.model,
            metadata.latency_ms,
        )
        return LLMResult(output=output, metadata=metadata)

    @staticmethod
    def _token_usage(payload: dict[str, Any]) -> TokenUsage | None:
        def count(name: str) -> int | None:
            value = payload.get(name)
            return (
                value
                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                    and value >= 0
                )
                else None
            )

        prompt_tokens = count("prompt_eval_count")
        output_tokens = count("eval_count")
        if prompt_tokens is None and output_tokens is None:
            return None

        return TokenUsage(
            input_tokens=prompt_tokens,
            output_tokens=output_tokens,
            total_tokens=(
                prompt_tokens + output_tokens
                if prompt_tokens is not None and output_tokens is not None
                else None
            ),
        )
