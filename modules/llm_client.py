"""
llm_client.py

A task-routed, provider-agnostic interface for calling an LLM. Instead of
one generic pool of interchangeable providers, each call site asks for a
client for a specific TASK ("repo_analysis", "content", or "diagram"),
and gets routed to the provider best suited for that task (see
config.TASK_DEFAULT_PROVIDER), falling back to the shared fallback pool
(config.FALLBACK_PROVIDERS) if the primary fails.

    from modules.llm_client import get_client
    client = get_client("content")
    text = client.generate(system="...", prompt="...")

Every provider - Groq, OpenRouter, Hugging Face, NVIDIA, Gemini - is
still reachable from every task if you reconfigure config.py's routing
via .env; the task defaults are just a sensible starting point, not a
hard restriction.

Why the retry/fallback machinery still matters here: free and low-cost
tiers rate-limit, time out, or occasionally return empty responses.
Rather than letting one provider's bad day stop generation entirely,
each provider gets a few retries for transient errors before the client
moves on to the next provider in that task's order.
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    RetryError,
)

import config

logger = logging.getLogger("autoresearch.llm_client")


# ----------------------------------------------------------------------
# Exceptions
# ----------------------------------------------------------------------

class ProviderError(Exception):
    """Raised when a single provider fails to produce a usable response."""

    def __init__(self, provider: str, message: str):
        self.provider = provider
        self.message = message
        super().__init__(f"[{provider}] {message}")


class TransientProviderError(ProviderError):
    """A provider error worth retrying (timeout, rate limit, connection drop)."""


class AllProvidersFailedError(Exception):
    """Raised when every provider available for a task has been tried and failed."""

    def __init__(self, task: str, attempts: list["ProviderAttempt"]):
        self.task = task
        self.attempts = attempts
        summary = "; ".join(f"{a.provider}: {a.error}" for a in attempts)
        super().__init__(f"All providers failed for task '{task}'. Details: {summary}")


class UnknownTaskError(Exception):
    """Raised when get_client() is called with a task not in config.SUPPORTED_TASKS."""


@dataclass
class ProviderAttempt:
    provider: str
    error: str


@dataclass
class LLMResponse:
    """Wraps a successful generation with metadata about how it was produced."""

    text: str
    provider: str
    model: str
    task: str


# ----------------------------------------------------------------------
# Provider implementations
# ----------------------------------------------------------------------

class BaseProvider(ABC):
    """Common interface every provider backend must implement."""

    name: str = "base"

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    @abstractmethod
    def _call(self, system: str, prompt: str, json_mode: bool, max_tokens: int) -> str:
        """Perform the actual API call and return raw text. Raise ProviderError on failure."""

    def generate(self, system: str, prompt: str, json_mode: bool, max_tokens: int) -> str:
        text = self._call(system, prompt, json_mode, max_tokens)
        if not text or not text.strip():
            raise ProviderError(self.name, "Provider returned an empty response.")
        return text.strip()


TRANSIENT_ERROR_MARKERS = ("rate limit", "429", "timeout", "timed out", "connection", "503", "502", "deadline")


def _classify_generic_error(provider_name: str, e: Exception) -> ProviderError:
    message = str(e)
    if any(marker in message.lower() for marker in TRANSIENT_ERROR_MARKERS):
        return TransientProviderError(provider_name, message)
    return ProviderError(provider_name, message)


class GroqProvider(BaseProvider):
    """Uses the official groq SDK. Groq's reasoning-capable models
    (gpt-oss, qwen3) spend part of the token budget "thinking" before
    writing visible output - reasoning_effort=low keeps more of the
    budget for the actual answer, since these are writing tasks, not
    hard reasoning problems.

    reasoning_effort is only supported by groq SDK >= 0.12; for older
    SDK versions the parameter raises a TypeError on the client call.
    We detect that case and retry without it so the SDK version in the
    user's environment never breaks generation.
    """

    name = "groq"
    # Models that use a think-before-answer pattern on Groq. gpt-oss models
    # and qwen3 are reasoning-capable; plain llama/instant models are not.
    REASONING_MODEL_MARKERS = ("gpt-oss", "qwen3")

    def _is_reasoning_model(self) -> bool:
        return any(marker in self.model.lower() for marker in self.REASONING_MODEL_MARKERS)

    def _call(self, system: str, prompt: str, json_mode: bool, max_tokens: int) -> str:
        try:
            from groq import Groq
        except ImportError as e:
            raise ProviderError(self.name, "The 'groq' package is not installed.") from e

        client = Groq(api_key=self.api_key)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        kwargs = {"model": self.model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.7}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self._is_reasoning_model():
            kwargs["reasoning_effort"] = "low"

        try:
            completion = client.chat.completions.create(**kwargs)
        except TypeError as e:
            # Older groq SDK versions (< 0.12) don't accept reasoning_effort.
            # Drop it and retry once so the SDK version never breaks generation.
            if "reasoning_effort" in str(e) and "reasoning_effort" in kwargs:
                logger.debug("Groq SDK does not support reasoning_effort; retrying without it.")
                kwargs.pop("reasoning_effort")
                try:
                    completion = client.chat.completions.create(**kwargs)
                except Exception as inner_e:
                    raise _classify_generic_error(self.name, inner_e)
            else:
                raise _classify_generic_error(self.name, e)
        except Exception as e:
            raise _classify_generic_error(self.name, e)

        content = completion.choices[0].message.content
        finish_reason = completion.choices[0].finish_reason

        if not content and finish_reason == "length" and self._is_reasoning_model():
            raise ProviderError(
                self.name,
                "The reasoning model used its entire token budget thinking and never "
                "produced visible output (finish_reason=length, empty content). "
                "Increase max_tokens for this call or use a non-reasoning model.",
            )
        return content


class GeminiProvider(BaseProvider):
    """Uses the official google-generativeai SDK (Google AI Studio)."""

    name = "gemini"

    def _call(self, system: str, prompt: str, json_mode: bool, max_tokens: int) -> str:
        try:
            import google.generativeai as genai
        except ImportError as e:
            raise ProviderError(self.name, "The 'google-generativeai' package is not installed.") from e

        try:
            genai.configure(api_key=self.api_key)
            generation_config = {"max_output_tokens": max_tokens, "temperature": 0.7}
            if json_mode:
                generation_config["response_mime_type"] = "application/json"

            model = genai.GenerativeModel(
                model_name=self.model,
                system_instruction=system if system else None,
                generation_config=generation_config,
            )
            response = model.generate_content(prompt)
        except Exception as e:
            raise _classify_generic_error(self.name, e)

        # response.text raises ValueError if the response was blocked by safety
        # filters or returned no valid Part. Use the safe accessor instead.
        try:
            text = response.text
        except (ValueError, AttributeError):
            # Try extracting from candidates directly before giving up
            try:
                text = response.candidates[0].content.parts[0].text
            except Exception:
                text = ""
        return text or ""


class OpenAICompatibleProvider(BaseProvider):
    """
    Shared implementation for any provider that speaks the OpenAI chat-
    completions wire format with just a different base_url - this
    currently covers OpenRouter, Hugging Face's Inference Providers
    router, and NVIDIA's NIM API. Using one class for all three (instead
    of three near-duplicate ones) means a bug fix or improvement here
    benefits all three providers at once.
    """

    def __init__(self, provider_name: str, api_key: str, model: str, base_url: str):
        super().__init__(api_key, model)
        self.name = provider_name
        self.base_url = base_url

    def _call(self, system: str, prompt: str, json_mode: bool, max_tokens: int) -> str:
        try:
            from openai import OpenAI
        except ImportError as e:
            raise ProviderError(self.name, "The 'openai' package is not installed.") from e

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        kwargs = {"model": self.model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.7}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            completion = client.chat.completions.create(**kwargs)
        except Exception as e:
            raise _classify_generic_error(self.name, e)

        return completion.choices[0].message.content


def _build_provider(name: str) -> Optional[BaseProvider]:
    """Construct a provider instance from config, or None if not configured."""
    cfg = config.PROVIDER_CONFIGS.get(name)
    if not cfg or not cfg.get("api_key"):
        return None

    if name == "groq":
        return GroqProvider(cfg["api_key"], cfg["model"])
    if name == "gemini":
        return GeminiProvider(cfg["api_key"], cfg["model"])
    if name in config.OPENAI_COMPATIBLE_PROVIDERS:
        return OpenAICompatibleProvider(name, cfg["api_key"], cfg["model"], cfg.get("base_url", ""))

    return None


# ----------------------------------------------------------------------
# Public client
# ----------------------------------------------------------------------

class LLMClient:
    """
    Task-routed entry point used by every generator module. Construct via
    get_client(task) rather than directly, so the task-to-provider
    mapping stays centralised in config.py.

    Behaviour:
      - If config.LLM_PROVIDER is a specific provider name, ALL tasks use
        only that provider (no task routing, no fallback). Useful when
        you only have one API key configured.
      - Otherwise (config.LLM_PROVIDER == "auto"), the client tries this
        task's default provider first (config.TASK_DEFAULT_PROVIDER),
        then falls back through config.FALLBACK_PROVIDERS in order,
        skipping any provider without an API key configured.
    """

    def __init__(self, task: str):
        if task not in config.SUPPORTED_TASKS:
            raise UnknownTaskError(f"Unknown task '{task}'. Supported tasks: {config.SUPPORTED_TASKS}")
        self.task = task
        self.provider_order = self._resolve_provider_order()
        if not self.provider_order:
            raise RuntimeError(
                f"No LLM provider is available for task '{task}'. Configure at least one of: "
                f"{', '.join(config.PROVIDER_CONFIGS.keys())} in your .env file."
            )
        self.last_provider_used: Optional[str] = None

    def _resolve_provider_order(self) -> list[str]:
        configured = set(config.configured_providers())

        if config.LLM_PROVIDER != "auto":
            return [config.LLM_PROVIDER] if config.LLM_PROVIDER in configured else []

        order = []
        primary = config.TASK_DEFAULT_PROVIDER.get(self.task)
        if primary and primary in configured:
            order.append(primary)
        for fallback in config.FALLBACK_PROVIDERS:
            if fallback in configured and fallback not in order:
                order.append(fallback)
        return order

    def generate(self, prompt: str, system: str = "", json_mode: bool = False, max_tokens: int = 2048) -> LLMResponse:
        """
        Generate text from the first working provider in this task's
        order. Raises AllProvidersFailedError if every provider fails,
        including all retries.
        """
        attempts: list[ProviderAttempt] = []

        for provider_name in self.provider_order:
            provider = _build_provider(provider_name)
            if provider is None:
                continue

            try:
                text = self._call_with_retry(provider, system, prompt, json_mode, max_tokens)
                self.last_provider_used = provider_name
                logger.info("Task '%s' succeeded using provider: %s", self.task, provider_name)
                return LLMResponse(text=text, provider=provider_name, model=provider.model, task=self.task)

            except RetryError as e:
                underlying = e.last_attempt.exception()
                error_message = str(underlying) if underlying else str(e)
                logger.warning("Provider '%s' failed after retries (task=%s): %s", provider_name, self.task, error_message)
                attempts.append(ProviderAttempt(provider=provider_name, error=error_message))
                continue

            except ProviderError as e:
                logger.warning("Provider '%s' failed (task=%s): %s", provider_name, self.task, e.message)
                attempts.append(ProviderAttempt(provider=provider_name, error=e.message))
                continue

        raise AllProvidersFailedError(self.task, attempts)

    def _call_with_retry(self, provider: BaseProvider, system: str, prompt: str, json_mode: bool, max_tokens: int) -> str:
        @retry(
            stop=stop_after_attempt(config.LLM_MAX_RETRIES),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type(TransientProviderError),
            reraise=False,
        )
        def _attempt() -> str:
            return provider.generate(system, prompt, json_mode, max_tokens)

        return _attempt()

    def generate_json(self, prompt: str, system: str = "", max_tokens: int = 2048) -> dict:
        """Convenience wrapper for structured output. Asks for JSON, parses it,
        stripping markdown code fences if the model wraps its answer in them."""
        response = self.generate(prompt=prompt, system=system, json_mode=True, max_tokens=max_tokens)
        return self._parse_json(response.text)

    @staticmethod
    def _parse_json(raw_text: str) -> dict:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:]
            cleaned = cleaned.strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise ProviderError(
                "json_parse",
                f"Could not parse JSON from model output: {e}. Raw output started with: {cleaned[:200]!r}",
            )


def get_client(task: str) -> LLMClient:
    """Preferred entry point: get_client("content").generate(...)"""
    return LLMClient(task)
