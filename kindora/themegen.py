"""Turn a description into a colour theme, in all three depths.

This is a small, local generator: no key, no network, no download. Words are
mapped to a hue family and a warmth, then a seed background and a matching
accent are built. `theme.build_palette` does the rest, so the same description
produces a light, a mid-tone and a dark version that agree with each other.

Why not a language model: a theme has to appear the moment a button is pressed,
offline, on a school laptop, and it has to be readable every time. A measured
palette can promise both. A model could choose the hue later; it should not be
in the path between a student and a page they can read.
"""
from __future__ import annotations

import hashlib
import re

# Each family: the hue a page settles toward, how warm it feels, and the accent
# that belongs with it. Hues are in degrees on the colour wheel.
FAMILIES: dict[str, dict] = {
    "sunset": {"hue": 22, "sat": 0.42, "accent": 36, "words": (
        "sunset", "sunrise", "dusk", "dawn", "warm", "golden", "amber", "peach",
        "coral", "tangerine", "honey", "candle", "cosy", "cozy",
    )},
    "ocean": {"hue": 200, "sat": 0.34, "accent": 188, "words": (
        "ocean", "sea", "wave", "water", "rain", "storm", "blue", "sky", "marine",
        "tide", "river", "calm", "cool", "breeze", "swim",
    )},
    "forest": {"hue": 128, "sat": 0.30, "accent": 150, "words": (
        "forest", "tree", "leaf", "moss", "green", "garden", "nature", "pine",
        "earth", "grass", "fern", "wood", "grow",
    )},
    "mint": {"hue": 162, "sat": 0.26, "accent": 170, "words": (
        "mint", "fresh", "clean", "quiet", "breath", "heal", "soft", "spa",
        "tea", "gentle", "rest",
    )},
    "berry": {"hue": 320, "sat": 0.34, "accent": 336, "words": (
        "berry", "pink", "blossom", "flower", "candy", "sweet", "rose", "love",
        "cheer", "happy", "joy",
    )},
    "violet": {"hue": 268, "sat": 0.32, "accent": 282, "words": (
        "violet", "purple", "night", "star", "dream", "magic", "space", "moon",
        "aurora", "galaxy", "cosmic", "wish",
    )},
    "paper": {"hue": 34, "sat": 0.18, "accent": 30, "words": (
        "paper", "book", "study", "focus", "exam", "desk", "library", "ink",
        "notebook", "school", "quiet", "plain", "minimal",
    )},
    "mono": {"hue": 220, "sat": 0.08, "accent": 220, "words": (
        "grey", "gray", "mono", "simple", "steel", "stone", "concrete", "neutral",
    )},
}

STOP = {"a", "an", "the", "and", "of", "at", "in", "on", "my", "me", "like", "with", "for", "to", "is", "it"}


def _hsl(hue: float, sat: float, light: float) -> tuple[int, int, int]:
    """HSL to RGB, the same maths the browser uses for hsl()."""
    import colorsys

    r, g, b = colorsys.hls_to_rgb((hue % 360) / 360.0, max(0.0, min(1.0, light)), max(0.0, min(1.0, sat)))
    return (round(r * 255), round(g * 255), round(b * 255))


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, int(c))):02x}" for c in rgb)


def family_for(text: str) -> tuple[str, dict]:
    """The colour family a description leans on, or a stable one from its hash.

    Real words win. If none match, the text is hashed so the same phrase always
    gives the same theme — a generator that changes its mind on every click is
    impossible to demo and annoying to use.
    """
    lowered = str(text or "").lower()
    # The earliest word wins a tie: "sunset over the sea" is about the sunset,
    # because that is what the sentence leads with.
    hits: dict[str, tuple[int, int]] = {}
    for key, family in FAMILIES.items():
        for word in family["words"]:
            found = re.search(rf"\b{re.escape(word)}", lowered)
            if found:
                count, first = hits.get(key, (0, len(lowered)))
                hits[key] = (count + 1, min(first, found.start()))
    if hits:
        best = max(hits, key=lambda key: (hits[key][0], -hits[key][1]))
        return best, FAMILIES[best]
    digest = hashlib.sha256(lowered.strip().encode("utf-8")).digest()
    keys = list(FAMILIES)
    return keys[digest[0] % len(keys)], FAMILIES[keys[digest[0] % len(keys)]]


def suggest_name(text: str) -> str:
    """A short, title-cased name from the words that were typed."""
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", str(text or "")) if w.lower() not in STOP]
    if not words:
        return "My Theme"
    pick = words[:2]
    return " ".join(w[:1].upper() + w[1:].lower() for w in pick)[:20]


def generate(text: str) -> dict:
    """A seed colour and accent for a description, plus a suggested name.

    The background is deliberately mid-light: the three tones are made by the
    theme bands afterwards, so a seed that starts near the middle keeps its hue
    when it is lifted for light or deepened for dark.
    """
    key, family = family_for(text)
    digest = hashlib.sha256(str(text or "").lower().strip().encode("utf-8")).digest()
    # Small, stable variation inside the family, so two "rain" descriptions are
    # not identical but both still read as rain.
    hue = (family["hue"] + (digest[1] % 18) - 9) % 360
    sat = max(0.08, min(0.55, family["sat"] + (digest[2] % 9 - 4) / 100))
    accent_hue = (family["accent"] + (digest[3] % 12) - 6) % 360
    bg = _hex(_hsl(hue, sat, 0.55))
    accent = _hex(_hsl(accent_hue, min(0.85, sat + 0.34), 0.55))
    # A second colour for the scene: the pink behind the sun, the violet under
    # the ribbon. It sits a little round the wheel from the accent, so the
    # theme is a place with two lights in it rather than one colour washed out.
    # Warm families lean toward rose; cool families lean toward violet. Turning
    # every accent the same way gave a sunset a lime-green sky.
    shift = -34 if key in ("sunset", "berry", "paper") else 40
    second_hue = (accent_hue + shift + (digest[4] % 14) - 7) % 360
    accent2 = _hex(_hsl(second_hue, min(0.8, sat + 0.30), 0.62))
    return {
        "bg": bg,
        "accent": accent,
        "accent2": accent2,
        "name": suggest_name(text),
        "family": key,
    }
