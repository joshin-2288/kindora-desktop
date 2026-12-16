"""Run a downloaded Hugging Face Transformers model on this computer."""
from __future__ import annotations

import threading
from collections.abc import Iterator

INSTALL_COMMAND = "python -m pip install -r requirements-local.txt"
INSTALL_NOTE = "It installs transformers and torch"
INSTALL_HINT = f"{INSTALL_COMMAND}  (installs transformers and torch)"

_cache: dict[str, tuple] = {}


class LocalModelError(Exception):
    """The local model cannot run, with a reason the person can act on."""


def available() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except Exception:
        return False
    return True


def _load(folder: str):
    model_key = str(folder)
    if model_key in _cache:
        return _cache[model_key]
    try:
        from . import hf

        torch = hf.torch()
        transformers = hf.transformers()
    except Exception as exc:
        raise LocalModelError(f"The Transformers runner is not installed ({type(exc).__name__}: {exc}). Run: " + INSTALL_HINT) from exc
    try:
        tokenizer = transformers.AutoTokenizer.from_pretrained(folder)
        model = transformers.AutoModelForCausalLM.from_pretrained(
            folder,
            dtype="auto",
            low_cpu_mem_usage=True,
            device_map="cpu",
        )
        model.eval()
    except Exception as exc:
        raise LocalModelError(f"Could not open that model folder: {exc}") from exc
    _cache[model_key] = (tokenizer, model, torch)
    return _cache[model_key]


def stream(folder: str, messages: list[dict], max_tokens: int = 180, temperature: float = 0.7) -> Iterator[str]:
    """Stream text pieces from the local Transformers model."""
    tokenizer, model, torch = _load(folder)
    try:
        from . import hf

        streamer_class = hf.transformers().TextIteratorStreamer

        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt, return_tensors="pt")
        streamer = streamer_class(tokenizer, skip_prompt=True, skip_special_tokens=True)
        sampled = float(temperature) > 0.01
        arguments = {
            **inputs,
            "streamer": streamer,
            "max_new_tokens": int(max_tokens),
            "do_sample": sampled,
            "pad_token_id": tokenizer.pad_token_id or tokenizer.eos_token_id,
        }
        if sampled:
            arguments["temperature"] = max(0.05, float(temperature))
        thread = threading.Thread(target=model.generate, kwargs=arguments, daemon=True)
        thread.start()
        with torch.no_grad():
            for piece in streamer:
                if piece:
                    yield piece
    except Exception as exc:  # pragma: no cover - runtime edge case
        raise LocalModelError(f"The local model stopped: {exc}") from exc
