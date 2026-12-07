"""One structured LLM call through Instructor, with every attempt recorded.

Works with any OpenAI-compatible endpoint (llama-server, Ollama, LM Studio or a
hosted API). A bad response never raises: the caller gets a CallResult that says
what happened, so one failed slot cannot stop a run.
"""

from __future__ import annotations

import os
import time
from typing import Any, Literal, TypeVar

import httpx
import instructor
import openai
from instructor.core.exceptions import InstructorRetryException
from instructor.core.hooks import Hooks
from pydantic import BaseModel, Field

from .schemas import Attempt

T = TypeVar("T", bound=BaseModel)

_MODES = {
    "json": instructor.Mode.JSON,
    "json_schema": instructor.Mode.JSON_SCHEMA,
    "md_json": instructor.Mode.MD_JSON,
    "tools": instructor.Mode.TOOLS,
}


class LLMSettings(BaseModel):
    """Endpoint and sampling settings for one role (generator or judge)."""

    base_url: str
    model: str
    api_key_env: str = "MP1_API_KEY"
    temperature: float = Field(ge=0, le=2)
    max_tokens: int = Field(default=1500, gt=0)
    timeout_seconds: float = Field(default=180, gt=0)
    mode: Literal["json", "json_schema", "md_json", "tools"] = "json"
    # Responses allowed per slot: the first one plus Instructor's validation retries.
    max_attempts: int = Field(default=2, ge=1)
    # Retries after a connection error, timeout, rate limit or server error.
    transport_retries: int = Field(default=2, ge=0)
    backoff_seconds: float = Field(default=2.0, ge=0)
    # Pause after every request, for endpoints with a rate limit.
    request_delay_seconds: float = Field(default=0.0, ge=0)
    # Extra JSON body fields, e.g. {"chat_template_kwargs": {"enable_thinking": false}}.
    extra_body: dict[str, Any] = Field(default_factory=dict)


class CallResult(BaseModel):
    """Outcome of one slot: the parsed object if any, and every attempt made."""

    parsed: Any = None
    attempts: list[Attempt] = Field(default_factory=list)
    reported_model: str | None = None
    latency_seconds: float = 0.0
    error: str | None = None

    @property
    def valid(self) -> bool:
        return self.parsed is not None

    @property
    def first_attempt_valid(self) -> bool:
        return bool(self.attempts) and self.attempts[0].valid


def _raw_text(completion: Any) -> str | None:
    try:
        message = completion.choices[0].message
    except (AttributeError, IndexError, TypeError):
        return None
    if getattr(message, "content", None):
        return message.content
    tool_calls = getattr(message, "tool_calls", None)
    if tool_calls:
        return tool_calls[0].function.arguments
    return None


class StructuredLLM:
    """Instructor client bound to one endpoint and one set of settings."""

    def __init__(self, settings: LLMSettings, http_client: httpx.Client | None = None) -> None:
        self.settings = settings
        api_key = os.environ.get(settings.api_key_env) or "not-needed"
        raw = openai.OpenAI(
            base_url=settings.base_url,
            api_key=api_key,
            timeout=settings.timeout_seconds,
            max_retries=0,  # retries are handled, and logged, here
            http_client=http_client,
        )
        self._client = instructor.from_openai(raw, mode=_MODES[settings.mode])

    def call(self, response_model: type[T], messages: list[dict[str, str]]) -> CallResult:
        """Ask for one object of response_model. Never raises on a bad response."""
        settings = self.settings
        started = time.monotonic()
        result = CallResult()
        transport_errors: list[str] = []

        def on_response(completion: Any) -> None:
            usage = getattr(completion, "usage", None)
            try:
                finish = completion.choices[0].finish_reason
            except (AttributeError, IndexError, TypeError):
                finish = None
            result.reported_model = getattr(completion, "model", None) or result.reported_model
            result.attempts.append(
                Attempt(
                    attempt=len(result.attempts) + 1,
                    raw_response=_raw_text(completion),
                    finish_reason=finish,
                    valid=True,  # set to False by on_parse_error if validation fails
                    prompt_tokens=getattr(usage, "prompt_tokens", None),
                    completion_tokens=getattr(usage, "completion_tokens", None),
                )
            )

        def on_parse_error(error: Exception) -> None:
            if result.attempts:
                result.attempts[-1].valid = False
                result.attempts[-1].errors.append(str(error))

        def on_completion_error(error: Exception) -> None:
            transport_errors.append(f"{type(error).__name__}: {error}")

        hooks = Hooks()
        hooks.on("completion:response", on_response)
        hooks.on("parse:error", on_parse_error)
        hooks.on("completion:error", on_completion_error)

        kwargs: dict[str, Any] = {
            "model": settings.model,
            "response_model": response_model,
            "messages": messages,
            "temperature": settings.temperature,
            "max_tokens": settings.max_tokens,
            "hooks": hooks,
        }
        if settings.extra_body:
            kwargs["extra_body"] = settings.extra_body

        for transport_try in range(settings.transport_retries + 1):
            remaining = settings.max_attempts - len(result.attempts)
            if remaining <= 0:
                break
            errors_before = len(transport_errors)
            try:
                parsed, _completion = self._client.create_with_completion(
                    max_retries=remaining - 1, **kwargs
                )
                result.parsed = parsed
                result.error = None
                break
            except InstructorRetryException as error:
                if len(transport_errors) == errors_before:
                    # The model answered every time but no answer validated.
                    result.error = None
                    break
                # The endpoint failed (connection, timeout, rate limit, server error).
                result.error = transport_errors[-1] if transport_errors else str(error)
            except Exception as error:  # noqa: BLE001 - one bad slot must not stop a run
                result.error = f"{type(error).__name__}: {error}"
                break
            finally:
                if settings.request_delay_seconds:
                    time.sleep(settings.request_delay_seconds)
            if transport_try < settings.transport_retries:
                time.sleep(settings.backoff_seconds * (2**transport_try))

        if result.parsed is None:
            for attempt in result.attempts:
                # A response that came back but was never accepted is not valid.
                if attempt.valid and not attempt.errors:
                    attempt.valid = False
                    attempt.errors.append("response was not accepted")
        result.latency_seconds = round(time.monotonic() - started, 3)
        return result
