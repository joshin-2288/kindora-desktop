"""One chat session for the app.

`ChatSession.send()` gives a small stream of events: user, delta, done, crisis
or error. The Streamlit page turns them into a typewriter reply.
"""
from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass, field

from . import buddy, moderation, persona, providers, safety

MAX_INPUT = 1200
MAX_HISTORY = 10


@dataclass
class Event:
    kind: str  # user, delta, done, crisis, error
    text: str = ""
    data: dict = field(default_factory=dict)


class ChatSession:
    def __init__(self, settings: dict, delay: float = 0.015) -> None:
        self.settings = settings
        self.history: list[dict] = []
        self.delay = delay  # typewriter delay for lite-mode replies (seconds)

    # ---------- helpers ----------
    def _profile(self) -> dict:
        return self.settings.get("profile") or {}

    def _reveal(self, text: str) -> Iterator[Event]:
        """Show a reply one word at a time.

        A provider's own stream is never painted directly: it is collected and
        reviewed first, then replayed through here. A reply that fails the
        safety check therefore never reaches the screen, not even for a moment.
        """
        for piece in text.split(" "):
            yield Event("delta", piece + " ")
            if self.delay:
                time.sleep(self.delay)

    def reset(self) -> None:
        self.history = []

    # ---------- the one public call ----------
    def send(self, text: str) -> Iterator[Event]:
        text = str(text or "").strip()[:MAX_INPUT]
        if not text:
            return

        read = moderation.screen(text, self.settings)
        level = read["level"]
        engine = read["engine"]
        if level == "red":
            data = safety.helplines(self._profile().get("country") or "IN")
            yield Event("crisis", "", {"helplines": data, "minor": persona.is_minor(self._profile().get("age", 14))})
            return

        yield Event("user", text)
        self.history.append({"role": "user", "content": text})
        age = persona.age_of(self._profile())
        max_tokens = persona.max_tokens_for(age)
        max_chars = persona.max_chars_for(age)
        system = persona.system_prompt(
            self._profile(), level, self.settings.get("buddy_name") or "Buddy"
        )
        system += "\n\n" + buddy.system_prompt(self.settings.get("buddy_name") or "Buddy")
        messages = [{"role": "system", "content": system}] + self.history[-MAX_HISTORY:]

        provider = providers.configured(self.settings)
        accumulated = ""
        note = ""

        if not provider:
            fallback = persona.lite_reply(text, level, self.settings.get("buddy_name") or "Buddy")
            note = (
                "Lite mode: no local model is downloaded yet. Open Settings and download one."
                if (self.settings.get("provider") or "") == "local"
                else "Lite mode: add an API key in Settings for real AI answers."
            )
            yield from self._reveal(fallback)
            self.history.append({"role": "assistant", "content": fallback})
            yield Event("done", fallback, {"level": level, "note": note, "provider": None, "engine": engine})
            return

        # Collect the provider's stream instead of painting it. Nothing from the
        # model is shown until `review()` has read all of it.
        try:
            for piece in providers.stream(self.settings, messages, max_tokens, 0.7):
                accumulated += piece
        except providers.ProviderError as exc:
            fallback = persona.lite_reply(text, level, self.settings.get("buddy_name") or "Buddy")
            note = str(exc)
            yield from self._reveal(fallback)
            self.history.append({"role": "assistant", "content": fallback})
            yield Event(
                "done", fallback, {"level": level, "note": note, "provider": provider, "error": True, "engine": engine}
            )
            return

        # Every provider reply goes through the full review: output filter,
        # blocked topics, honesty and length. Only a reply it allows is shown;
        # anything else is replaced by a safe, hand-written fallback.
        allowed = moderation.review(
            accumulated, self._profile(), self.settings.get("buddy_name") or "Buddy", text, level
        )[0]
        final = safety.check_output(accumulated, max_chars) if allowed else None
        if not final:
            final = persona.lite_reply(text, level, self.settings.get("buddy_name") or "Buddy")
            note = "The AI reply did not pass the safety check, so a built-in reply was used."
        yield from self._reveal(final)
        self.history.append({"role": "assistant", "content": final})
        yield Event("done", final, {"level": level, "note": note, "provider": provider, "engine": engine})
