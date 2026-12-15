"""The AI layer, built on LangChain.

Four ways to talk to a model:

* Google Gemini through the Gemini developer API
* OpenAI
* Google Vertex AI
* Hugging Face (cloud or a model downloaded onto this computer)

Every front end uses `stream()`, so the screens never care which model answers.
"""
from __future__ import annotations

import os
from collections.abc import Iterator

from . import local as local_runner
from . import models


class ProviderError(Exception):
    """A problem the person can understand, such as a bad key."""


# Google retires model names. Old saved names move to the current model.
DEFAULT_GEMINI = "gemini-flash-latest"
RETIRED_GEMINI = {
    "gemini-2.5-flash": DEFAULT_GEMINI,
    "gemini-2.0-flash": DEFAULT_GEMINI,
    "gemini-1.5-flash": DEFAULT_GEMINI,
    "gemini-2.5-pro": "gemini-pro-latest",
    "gemini-1.5-pro": "gemini-pro-latest",
    "gemini-pro": "gemini-pro-latest",
}

PROVIDERS: dict[str, dict] = {
    "gemini": {
        "label": "Google Gemini",
        "key_field": "gemini_key",
        "model_field": "gemini_model",
        "key_hint": "https://aistudio.google.com/apikey",
        "models": [
            (DEFAULT_GEMINI, "Gemini Flash latest · fast, free tier (recommended)"),
            ("gemini-pro-latest", "Gemini Pro latest · best answers, slower"),
            ("gemini-3.1-flash-lite", "Gemini 3.1 Flash Lite · small and quick"),
            ("gemini-3-flash-preview", "Gemini 3 Flash Preview · newest"),
        ],
    },
    "openai": {
        "label": "OpenAI",
        "key_field": "openai_key",
        "model_field": "openai_model",
        "key_hint": "https://platform.openai.com/api-keys",
        "models": [
            ("gpt-4o-mini", "GPT-4o mini · fast and cheap"),
            ("gpt-4o", "GPT-4o · stronger answers"),
            ("gpt-4.1-mini", "GPT-4.1 mini · newer, good value"),
        ],
    },
    "vertex": {
        "label": "Google Vertex AI",
        "key_field": "vertex_project",
        "model_field": "vertex_model",
        "key_hint": "https://console.cloud.google.com/vertex-ai",
        "models": [
            ("gemini-2.5-flash", "Gemini 2.5 Flash · on Vertex AI"),
            ("gemini-2.5-pro", "Gemini 2.5 Pro · stronger, slower"),
            ("gemini-2.0-flash", "Gemini 2.0 Flash · small and quick"),
        ],
    },
    "huggingface": {
        "label": "Hugging Face",
        "key_field": "hf_token",
        "model_field": "hf_model",
        "key_hint": "https://huggingface.co/settings/tokens",
        "models": [
            ("Qwen/Qwen2.5-7B-Instruct", "Qwen 2.5 7B · strong open model (Apache-2.0)"),
            ("Qwen/Qwen2.5-3B-Instruct", "Qwen 2.5 3B · smaller and faster"),
            ("meta-llama/Llama-3.2-3B-Instruct", "Llama 3.2 3B · needs a free licence on the site"),
        ],
    },
}

# The fifth choice runs a Transformers model on this computer.
LOCAL = "local"
PROVIDER_ORDER = ["gemini", "openai", "vertex", "huggingface", LOCAL]


def label(provider: str) -> str:
    if provider == LOCAL:
        return "Local model"
    return PROVIDERS.get(provider, {}).get("label", "No AI")


def key_for(settings: dict, provider: str) -> str:
    field = PROVIDERS.get(provider, {}).get("key_field")
    if not field:
        return ""
    if provider == "vertex":
        return str(settings.get(field) or os.environ.get("GOOGLE_CLOUD_PROJECT", "")).strip()
    return str(settings.get(field) or "").strip()


def model_for(settings: dict, provider: str) -> str:
    field = PROVIDERS.get(provider, {}).get("model_field")
    return str(settings.get(field) or "").strip() if field else ""


def configured(settings: dict) -> str | None:
    """Return the chosen provider when it is ready, else None (lite mode)."""
    provider = settings.get("provider") or "gemini"
    if provider == LOCAL:
        return LOCAL if models.chosen(settings) else None
    return provider if key_for(settings, provider) else None


# ---------------------------------------------------------------- LangChain models
def _messages(messages: list[dict]):
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

    built = []
    for message in messages:
        role = message.get("role")
        text = str(message.get("content", ""))
        if role == "system":
            built.append(SystemMessage(content=text))
        elif role == "assistant":
            built.append(AIMessage(content=text))
        else:
            built.append(HumanMessage(content=text))
    return built


def _gemini_llm(key: str, model: str, max_tokens: int, temperature: float):
    from langchain_google_genai import ChatGoogleGenerativeAI

    chosen = RETIRED_GEMINI.get(model or "", model or DEFAULT_GEMINI)
    return ChatGoogleGenerativeAI(
        model=chosen,
        google_api_key=key,
        max_output_tokens=max_tokens,
        temperature=temperature,
    )


def _openai_llm(key: str, model: str, max_tokens: int, temperature: float):
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model or "gpt-4o-mini",
        api_key=key,
        max_tokens=max_tokens,
        temperature=temperature,
    )


def _vertex_llm(project: str, model: str, max_tokens: int, temperature: float):
    from langchain_google_vertexai import ChatVertexAI

    return ChatVertexAI(
        model=model or "gemini-2.5-flash",
        project=project,
        location=os.environ.get("GOOGLE_CLOUD_REGION", "us-central1"),
        max_output_tokens=max_tokens,
        temperature=temperature,
    )


def _huggingface_llm(token: str, model: str, max_tokens: int, temperature: float):
    """Hugging Face's OpenAI-compatible router, used through LangChain."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model or "Qwen/Qwen2.5-7B-Instruct",
        api_key=token,
        base_url=f"https://router.huggingface.co/hf-inference/models/{model or 'Qwen/Qwen2.5-7B-Instruct'}/v1",
        max_tokens=max_tokens,
        temperature=temperature,
    )


def _text_of(chunk) -> str:
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces = []
        for part in content:
            if isinstance(part, dict):
                pieces.append(str(part.get("text") or ""))
            else:
                pieces.append(str(part))
        return "".join(pieces)
    return str(content or "")


def _friendly(exc: Exception, provider: str) -> str:
    name = label(provider)
    low = str(exc).lower()
    if any(word in low for word in ("401", "403", "api key", "api_key", "unauthenticated", "permission_denied", "authentication")):
        if provider == "huggingface":
            return "Hugging Face refused this token. Check the token and the model name in Settings."
        return f"{name}: the API key was refused. Check the key in Settings."
    if any(word in low for word in ("429", "quota", "resource_exhausted", "rate limit")):
        return f"{name} is busy or the limit is used. Try again in a minute."
    if any(word in low for word in ("404", "not found", "does not exist")):
        return f"{name}: that model was not found. Pick another model in Settings."
    if any(word in low for word in ("connection", "network", "timeout", "getaddrinfo", "ssl", "max retries")):
        return "Could not reach the internet. Check the connection and try again."
    return f"{name} could not answer. {str(exc)[:160]}".strip()


def _build(settings: dict, provider: str, max_tokens: int, temperature: float):
    if provider == "gemini":
        return _gemini_llm(key_for(settings, "gemini"), model_for(settings, "gemini"), max_tokens, temperature)
    if provider == "openai":
        return _openai_llm(key_for(settings, "openai"), model_for(settings, "openai"), max_tokens, temperature)
    if provider == "vertex":
        return _vertex_llm(key_for(settings, "vertex"), model_for(settings, "vertex"), max_tokens, temperature)
    return _huggingface_llm(key_for(settings, "huggingface"), model_for(settings, "huggingface"), max_tokens, temperature)


def stream(settings: dict, messages: list[dict], max_tokens: int = 180, temperature: float = 0.7) -> Iterator[str]:
    """Stream text pieces from the chosen provider. Raise ProviderError on failure."""
    provider = configured(settings)
    if not provider:
        if (settings.get("provider") or "") == LOCAL:
            raise ProviderError("No local model is downloaded yet. Open Settings and download one.")
        if (settings.get("provider") or "") == "vertex":
            raise ProviderError("Add your Google Cloud project id in Settings to use Vertex AI.")
        raise ProviderError("No API key saved. Add one in Settings, or keep using lite mode.")
    if provider == LOCAL:
        item = models.chosen(settings)
        if not item:
            raise ProviderError("No local model is downloaded yet. Open Settings and download one.")
        try:
            yield from local_runner.stream(item["path"], messages, max_tokens, temperature)
        except local_runner.LocalModelError as exc:
            raise ProviderError(str(exc)) from exc
        return

    try:
        llm = _build(settings, provider, max_tokens, temperature)
        for chunk in llm.stream(_messages(messages)):
            text = _text_of(chunk)
            if text:
                yield text
    except ProviderError:
        raise
    except Exception as exc:  # LangChain raises many different classes
        raise ProviderError(_friendly(exc, provider)) from exc
