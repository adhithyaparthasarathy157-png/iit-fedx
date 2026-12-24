"""Bounded Chat Completions transport for OpenAI-compatible providers.

The provider receives only an explicit prompt and a Pydantic output schema. It
has no tool execution, storage, or gateway capability.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from pydantic import SecretStr

from app.providers.base import (
    OutputModel,
    ProviderError,
    ProviderResponse,
    ProviderUsage,
    StructuredOutputRequest,
)


class _RetryableProviderError(Exception):
    pass


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        model_id: str,
        base_url: str,
        api_key: SecretStr,
        max_output_tokens: int = 1200,
        retries: int = 1,
    ) -> None:
        parsed = urlsplit(base_url)
        local = parsed.hostname in {"127.0.0.1", "::1", "localhost"}
        if (
            parsed.scheme not in ({"https", "http"} if local else {"https"})
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("provider URL must be HTTPS or loopback HTTP")
        if not model_id or len(model_id) > 256 or not 1 <= max_output_tokens <= 8192:
            raise ValueError("invalid provider configuration")
        if not 0 <= retries <= 3:
            raise ValueError("retry count out of range")
        self._model_id = model_id
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._max_output_tokens = max_output_tokens
        self._retries = retries

    @property
    def model_id(self) -> str:
        return self._model_id

    async def generate_structured(
        self,
        request: StructuredOutputRequest,
        output_model: type[OutputModel],
    ) -> ProviderResponse[OutputModel]:
        if len(request.system_instruction) + len(request.user_prompt) > 50_000:
            raise ProviderError("provider input limit exceeded")
        body: dict[str, Any] = {
            "model": self._model_id,
            "messages": [
                {"role": "system", "content": request.system_instruction},
                {"role": "user", "content": request.user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "max_completion_tokens": self._max_output_tokens,
        }
        if request.seed is not None:
            body["seed"] = request.seed
        encoded = json.dumps(body, separators=(",", ":")).encode()
        for attempt in range(self._retries + 1):
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(self._post, encoded, request.timeout_seconds),
                    request.timeout_seconds,
                )
                data = json.loads(response)
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str) or len(content) > 65_536:
                    raise ValueError("invalid content")
                output = output_model.model_validate_json(content, strict=True)
                usage_data = data.get("usage") or {}
                usage = ProviderUsage(
                    input_tokens=usage_data.get("prompt_tokens"),
                    output_tokens=usage_data.get("completion_tokens"),
                )
                returned_model = data.get("model")
                model_id = returned_model if isinstance(returned_model, str) else self._model_id
                return ProviderResponse(output=output, model_id=model_id, usage=usage)
            except TimeoutError:
                raise ProviderError("provider request timed out") from None
            except _RetryableProviderError:
                if attempt < self._retries:
                    await asyncio.sleep(0.1 * (attempt + 1))
                    continue
                raise ProviderError("provider request failed") from None
            except ProviderError:
                raise
            except (ValueError, KeyError, TypeError, IndexError, json.JSONDecodeError):
                raise ProviderError("provider returned an invalid structured response") from None
            except urllib.error.URLError:
                if attempt < self._retries:
                    await asyncio.sleep(0.1 * (attempt + 1))
                    continue
                raise ProviderError("provider request failed") from None
            except OSError:
                raise ProviderError("provider request failed") from None
        raise ProviderError("provider request failed")

    def _post(self, body: bytes, timeout: int) -> bytes:
        request = urllib.request.Request(
            self._url,
            data=body,
            headers={
                "Authorization": "Bearer " + self._api_key.get_secret_value(),
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read(65_537)
        except urllib.error.HTTPError as exc:
            # Do not retain provider response bodies: they can contain user data.
            if exc.code == 429 or exc.code >= 500:
                raise _RetryableProviderError from None
            raise ProviderError("provider rejected the request") from None
        if len(data) > 65_536:
            raise ProviderError("provider response exceeded limit")
        return data


def configured_provider(settings) -> OpenAICompatibleProvider | None:
    if settings.model_provider != "openai_compatible":
        return None
    if not settings.model_api_key or not settings.model_api_key.get_secret_value():
        raise ProviderError("provider credentials are not configured")
    if not settings.model_identifier:
        raise ProviderError("provider model identifier is not configured")
    return OpenAICompatibleProvider(
        model_id=settings.model_identifier,
        base_url=settings.model_base_url,
        api_key=settings.model_api_key,
        max_output_tokens=settings.model_max_output_tokens,
        retries=settings.retry_limit,
    )
