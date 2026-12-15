"""Sentiment and emotion detection with Hugging Face Transformers.

The model is small (about 330 MB) and runs on this computer. It loads in the
background so the window never waits. If it is not ready, the app keeps working
with the rule-based safety checks.
"""
from __future__ import annotations

import threading

MODEL = "j-hartmann/emotion-english-distilroberta-base"

_pipeline = None
_state = "off"  # off, loading, ready, error
_error = ""
_lock = threading.Lock()
_started = False


def status() -> str:
    return _state


def start_loading() -> None:
    """Load the emotion model in the background, once."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_load, daemon=True).start()


def _load() -> None:
    global _pipeline, _state, _error
    _state = "loading"
    try:
        from . import hf

        _pipeline = hf.transformers().pipeline("text-classification", model=MODEL, top_k=None)
        _state = "ready"
    except Exception as exc:  # no internet, no torch, or a bad cache
        _error = str(exc)
        _state = "error"


def analyse(text: str) -> dict | None:
    """Return {"label": ..., "score": ..., "scores": {...}} or None."""
    text = str(text or "").strip()
    if not text:
        return None
    if not _started:
        start_loading()
    model = _pipeline
    if model is None:
        return None
    try:
        raw = model(text[:512])
    except Exception:
        return None
    if isinstance(raw, list) and raw and isinstance(raw[0], list):
        raw = raw[0]
    if not isinstance(raw, list):
        return None
    scores = {str(item.get("label", "")).lower(): float(item.get("score", 0)) for item in raw}
    if not scores:
        return None
    label, score = max(scores.items(), key=lambda item: item[1])
    return {"label": label, "score": score, "scores": scores}
