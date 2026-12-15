"""One lock for Hugging Face imports.

Two threads can load the emotion model and the chat model at the same time.
Without the lock, one of them can see a half-imported `transformers` module.
"""
from __future__ import annotations

import threading

_LOCK = threading.Lock()


def transformers():
    """Import Transformers once, fully, before anything uses it."""
    with _LOCK:
        import transformers as module

        module.AutoTokenizer  # force the lazy module to finish loading
        module.AutoModelForCausalLM
        module.pipeline
        return module


def torch():
    with _LOCK:
        import torch as module

        return module
