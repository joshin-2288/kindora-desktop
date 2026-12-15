"""Colour themes in three depths: light, mid-tone and dark.

None of the three is a glare of white or a near-black hole. Light sits around a
soft paper grey, mid-tone around a warm twilight, and dark around a deep dusk.
A long reading session is easier at 2am without washing the text out at noon,
which is the usual complaint about themes that only offer "light" and "dark".

The depth is a *tone*, not a boolean: `build_palette` takes "light", "mid" or
"dark", settles the background into the matching lightness band, and then picks
whichever text colour actually clears the WCAG contrast bar against both the
page and a card. That last part matters for mid-tone: a saturated blue at 55%
lightness is much darker in luminance than a yellow at 55%, so one fixed text
colour would be unreadable on half the hues.
"""
from __future__ import annotations

import colorsys
import re

# Each theme: an accent colour and the base colour used for each tone.
# Each theme is one background per depth plus one accent. The mid-tone seeds are
# deliberately more saturated than they look here: the palette settles every
# background into the same lightness band, and a greyed seed comes out of that
# band looking like dust. A clean seed keeps its colour when it is darkened.
THEMES: dict[str, dict] = {
    # `accent2` is the second colour in a scene: the pink behind a sunset, the
    # violet under an aurora. It is never used for text; it is light, haze and
    # the far end of a gradient, which is what stops a theme looking like one
    # colour mixed with white.
    "Sunset": {"accent": "#ffb347", "accent2": "#ff5f8f", "light": "#fff6ec", "mid": "#f2b98a", "dark": "#241531"},
    "Daybreak": {"accent": "#3f74e0", "accent2": "#8f6bff", "light": "#f4f8ff", "mid": "#86b0f2", "dark": "#101a2b"},
    "Mint Calm": {"accent": "#12855e", "accent2": "#39c9d6", "light": "#eefaf4", "mid": "#79cfae", "dark": "#0f2420"},
    "Forest": {"accent": "#37702f", "accent2": "#d8a13c", "light": "#f1f8ec", "mid": "#8cc479", "dark": "#14210f"},
    "Ocean": {"accent": "#0f6f92", "accent2": "#38d6c9", "light": "#eaf7fc", "mid": "#6bbcd8", "dark": "#0c2230"},
    "Midnight Aurora": {"accent": "#5df2c4", "accent2": "#9b7bff", "light": "#eef3ff", "mid": "#8ea6d8", "dark": "#0d1424"},
    "Cotton Candy": {"accent": "#e8438f", "accent2": "#9b6bff", "light": "#fff2f8", "mid": "#f0a2c6", "dark": "#2a1220"},
    "Paper Focus": {"accent": "#7d613d", "accent2": "#a8452f", "light": "#faf6ee", "mid": "#d0b992", "dark": "#211c14"},
}
THEME_NAMES = list(THEMES)
TONES = ("light", "mid", "dark")
TONE_LABELS = {"light": "Light", "mid": "Mid-tone", "dark": "Dark"}

_HEX = re.compile(r"^#?([0-9a-f]{3}|[0-9a-f]{6})$", re.IGNORECASE)


def _rgb(value: str, fallback: tuple[int, int, int] = (36, 21, 49)) -> tuple[int, int, int]:
    match = _HEX.match(str(value or "").strip())
    if not match:
        return fallback
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(c + c for c in digits)
    return tuple(int(digits[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _clamp(value: float) -> int:
    return max(0, min(255, round(value)))


def to_hex(rgb) -> str:
    return "#" + "".join(f"{_clamp(c):02x}" for c in rgb)


def mix(a, b, t: float) -> tuple[float, float, float]:
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))  # type: ignore[return-value]


def with_alpha(rgb, alpha: float) -> str:
    return f"rgba({_clamp(rgb[0])},{_clamp(rgb[1])},{_clamp(rgb[2])},{alpha})"


# ---------------------------------------------------------------- the three depths
# The page background is kept inside one of these bands, whatever hex a theme or
# a custom colour started from. Nothing is ever pure white or pure black, and
# the three tones stay far enough apart to feel like different times of day.
LIGHT_BAND = (0.86, 0.88)
MID_BAND = (0.545, 0.555)
DARK_BAND = (0.17, 0.20)
INK_LIGHT_BAND = (0.12, 0.21)
INK_MID_BAND = (0.10, 0.18)
INK_DARK_BAND = (0.87, 0.95)

BANDS = {
    "light": (LIGHT_BAND, INK_LIGHT_BAND),
    "mid": (MID_BAND, INK_MID_BAND),
    "dark": (DARK_BAND, INK_DARK_BAND),
}

# 4.6 rather than 4.5: a little headroom means a rounded hex never lands just
# under the bar after the browser mixes a translucent card behind it.
AA = 4.6


def lightness(rgb) -> float:
    """Perceived-ish lightness of a colour, 0 (black) to 1 (white)."""
    r, g, b = (max(0.0, min(255.0, float(c))) / 255 for c in tuple(rgb)[:3])
    return colorsys.rgb_to_hls(r, g, b)[1]


def settle(rgb, low: float, high: float) -> tuple[float, float, float]:
    """Push a colour into a lightness band by mixing toward white or black.

    Binary search rather than a fixed step, so every theme lands at the same
    depth even though each starts from a different hue.
    """
    rgb = tuple(float(c) for c in tuple(rgb)[:3])
    now = lightness(rgb)
    if low <= now <= high:
        return rgb  # type: ignore[return-value]
    toward = (255.0, 255.0, 255.0) if now < low else (0.0, 0.0, 0.0)
    lo, hi = 0.0, 1.0
    for _ in range(18):
        mid = (lo + hi) / 2
        candidate = mix(rgb, toward, mid)
        value = lightness(candidate)
        if (now < low and value < low) or (now > high and value > high):
            lo = mid
        else:
            hi = mid
    return mix(rgb, toward, hi)


def _rel_lum(rgb) -> float:
    channels = []
    for value in tuple(rgb)[:3]:
        c = max(0.0, min(255.0, float(value))) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    """WCAG contrast ratio between two colours, from 1 to 21."""
    la, lb = _rel_lum(a), _rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def read_hex(value: str, fallback=(255, 179, 71)) -> tuple[int, int, int]:
    """A hex colour as three integers, for callers outside this module."""
    return _rgb(value, fallback)  # type: ignore[return-value]


def _grey_like(rgb):
    """The same lightness with no hue, used to calm an over-saturated page."""
    level = lightness(rgb) * 255
    return (level, level, level)


def fit_background(rgb, low: float, high: float, ink_dark: bool = True) -> tuple[float, float, float]:
    """Keep a page readable by calming it if no text colour could pass.

    A saturated purple at 55% lightness sits in a dead zone: white text gives
    about 4.2:1 and black about 4.2:1, and the card behind the text is lighter
    still, so neither direction works on both. The honest fix is not to ship
    unreadable text, and not to abandon the hue either. Pulling the colour a
    little toward its own grey widens the luminance range without leaving the
    lightness band, so the page still reads as purple but the text has room.

    `ink_dark` says which way the text will run, so the check measures the pair
    that will actually be drawn rather than a theoretical best.
    """
    card = mix(rgb, (255.0, 255.0, 255.0), 0.12 if not ink_dark else 0.52)
    extreme = (0.0, 0.0, 0.0) if ink_dark else (255.0, 255.0, 255.0)
    for _ in range(26):
        if min(contrast(rgb, extreme), contrast(card, extreme)) >= AA:
            return rgb
        rgb = settle(mix(rgb, _grey_like(rgb), 0.14), low, high)
    return rgb


def text_on(backgrounds, accent, low: float, high: float) -> tuple[float, float, float]:
    """A text colour that clears AA on every surface it will sit on.

    Text lands on the page *and* on cards, and a card is much lighter than a
    mid-tone page. Choosing a colour that only passes on the card is how a
    theme ends up with unreadable body text, so the worst surface decides.

    Both directions are tried: the band itself and its mirror. Light pages want
    dark text and dark pages want light text, but a mid-tone page depends on its
    hue, so the measurement decides rather than the name of the tone.
    """
    pages = backgrounds if isinstance(backgrounds, (list, tuple)) and backgrounds and not isinstance(
        backgrounds[0], (int, float)
    ) else [backgrounds]
    ink_base = (26, 22, 38)
    white = (255.0, 255.0, 255.0)
    best = None
    for lo, hi in ((low, high), (1 - high, 1 - low)):
        seeded = mix(ink_base, accent, 0.06) if lo < 0.5 else mix(white, accent, 0.09)
        ink = settle(seeded, lo, hi)
        toward = (0.0, 0.0, 0.0) if lightness(ink) < 0.5 else (255.0, 255.0, 255.0)
        for _ in range(40):
            if min(contrast(page, ink) for page in pages) >= AA:
                break
            ink = mix(ink, toward, 0.08)
        score = min(contrast(page, ink) for page in pages)
        if best is None or score > best[0]:
            best = (score, ink)
    return best[1]  # type: ignore[return-value]


def _tone(value) -> str:
    """Accept a tone name, or the older boolean flag (True = dark)."""
    if isinstance(value, bool):
        return "dark" if value else "light"
    wanted = str(value or "dark").strip().lower()
    return wanted if wanted in TONES else "dark"


def build_palette(background: str, accent: str, tone="dark", accent2: str = "") -> dict[str, str]:
    """Make a full, readable palette from one background colour and one accent.

    The background is settled into the band for the requested tone first, so a
    near-white or near-black hex still produces a page that is comfortable to
    read for a long time. Text is settled too, then measured: if the pair does
    not clear AA, the text keeps walking toward black or white until it does.
    """
    tone = _tone(tone)
    dark = tone == "dark"
    bg_band, ink_band = BANDS[tone]
    bg = fit_background(settle(_rgb(background), *bg_band), *bg_band, ink_dark=ink_band[0] < 0.5)
    acc = _rgb(accent, (255, 179, 71))
    # The second colour of the scene: the pink behind a sunset, the violet under
    # an aurora. It is decoration only, never text, so it is not contrast-checked
    # the way the accent is. Without a seed it is a turn of the accent's own hue,
    # which keeps a custom theme a scene rather than one flat wash.
    if accent2:
        # `accent` is already parsed, so an unreadable second colour falls back
        # to a real tuple. Passing the hex string here used to reach `mix()` and
        # raise, taking every page down with the custom theme.
        acc2 = _rgb(accent2, acc)
    else:
        hue, light, sat = colorsys.rgb_to_hls(*(c / 255 for c in acc))
        acc2 = tuple(int(c * 255) for c in colorsys.hls_to_rgb((hue + 0.11) % 1.0, light, sat))
    white = (255.0, 255.0, 255.0)

    bg2 = mix(bg, white, 0.05) if dark else mix(bg, (26, 22, 38), 0.045)
    # Surfaces climb in three steps: the page, a card, and something lifted.
    # The steps are shallow on purpose: cards should read as paper on a desk,
    # not as light boxes switched on in a dark room.
    surface = mix(bg, white, 0.075) if dark else mix(bg, white, 0.52)
    surface_hi = mix(bg, white, 0.12) if dark else mix(bg, white, 0.74)
    # Text has to be legible on the page *and* on a card, so both are measured
    # and the worst one decides.
    ink = text_on([bg, surface], acc, *ink_band)

    # Primary buttons use the accent face, drawn as a gradient from 18% white
    # mixed into the accent down to the accent itself (see shell.css). Choose
    # the label colour that stays legible across that whole gradient, then
    # deepen the accent a little if neither clears AA. A pale amber button gets
    # dark text; a deep mint one gets white.
    top = mix(acc, white, 0.18)  # the lightest point of the primary button
    dark_label = mix(bg, (0, 0, 0), 0.66)
    button_ink = to_hex(dark_label)
    candidates = (white, dark_label, (0.0, 0.0, 0.0))
    for _ in range(12):
        pick = max(candidates, key=lambda label: min(contrast(label, top), contrast(label, acc)))
        button_ink = to_hex(pick)
        # Measure the rounded colour that actually ships. A pure black label is
        # the last resort: a light accent can clear AA with black when no tinted
        # label can, and readable beats tinted.
        rounded = _rgb(button_ink)
        if min(contrast(rounded, top), contrast(rounded, acc)) >= 4.55:
            break
        acc = mix(acc, (0, 0, 0), 0.12)
        top = mix(acc, white, 0.18)

    # Secondary text is a blend of ink and the page rather than a translucent
    # ink. A blend keeps its measured contrast; an alpha would quietly lose it
    # over a card or a photo background.
    muted = mix(bg, ink, 0.86 if not dark else 0.78)
    faint = mix(bg, ink, 0.72 if not dark else 0.60)
    # Rounding to hex loses a little contrast, so the loop measures the colour
    # that will actually ship, and aims just above the bar. Secondary text sits
    # on cards as well as the page, and a card is lighter on a dark theme, so
    # the worse of the two surfaces decides - the same rule as body text.
    for _ in range(12):
        candidate = _rgb(to_hex(muted))
        if min(contrast(candidate, bg), contrast(candidate, surface)) >= 4.55:
            break
        muted = mix(muted, ink, 0.3)
    # "Faint" is only slightly quieter than muted, never unreadable: it carries
    # helper text, and helper text is still text.
    for _ in range(12):
        candidate = _rgb(to_hex(faint))
        if min(contrast(candidate, bg), contrast(candidate, surface)) >= 4.55:
            break
        faint = mix(faint, ink, 0.3)
    # `accent_ink` is a text colour, not a decoration: it names the buddy under
    # its lantern, the age band in setup, and the small caps labels. It starts as
    # a darkened accent, which on a mid-tone page can sit *too close* to the page
    # it is written on, so it is measured like every other text colour and walked
    # toward the body ink until it clears the bar on both page and card.
    # Walking these toward the body ink would turn them black, which is legible
    # but loses the theme. Deepening the accent instead keeps the hue and gains
    # the contrast, so a label still looks like the theme's colour.
    toward = (0, 0, 0) if not dark else white
    accent_ink = mix(acc, toward, 0.55 if not dark else 0.42)
    for _ in range(20):
        candidate = _rgb(to_hex(accent_ink))
        if min(contrast(candidate, bg), contrast(candidate, surface)) >= 4.55:
            break
        accent_ink = mix(accent_ink, toward, 0.14)
    shadow = "0,0,0"
    return {
        "bg": to_hex(bg),
        "panel": to_hex(bg2),
        "ink": to_hex(ink),
        "muted": to_hex(muted),
        "faint": to_hex(faint),
        "line": with_alpha(acc, 0.28 if dark else 0.3),
        "accent": to_hex(acc),
        "accent_2": to_hex(acc2),
        "accent_2_light": to_hex(mix(acc2, white, 0.40)),
        "accent_2_deep": to_hex(mix(acc2, (0, 0, 0), 0.28)),
        "accent_soft": with_alpha(acc, 0.16),
        "coral": to_hex(mix(acc, (224, 80, 61), 0.5)),
        "mint": to_hex(mix(acc, (70, 200, 160), 0.6)),
        "violet": to_hex(mix(acc, white if dark else (155, 107, 255), 0.55)),
        "button_ink": button_ink,
        "bubble": to_hex(mix(bg, white, 0.10) if dark else mix(bg, white, 0.42)),
        "mine": with_alpha(acc, 0.20),
        "danger": "#e0503d",
        # ---- design-system tokens ----
        "surface": to_hex(surface),
        "surface_hi": to_hex(surface_hi),
        "surface_soft": with_alpha(surface, 0.78),
        "hairline": with_alpha(ink, 0.13 if dark else 0.16),
        "accent_deep": to_hex(mix(acc, (0, 0, 0), 0.22)),
        "accent_light": to_hex(mix(acc, white, 0.42)),
        "accent_2_soft": with_alpha(acc2, 0.18),
        "accent_ink": to_hex(accent_ink),
        # Text-safe versions of the status colours: dark enough on a light page,
        # light enough on a dark one, so a label never fades into the card.
        # Status colours are semantic, not theme accents: a warning must read as
        # amber and a "kind" label as mint even in a mint or pink theme.
        "good_ink": to_hex(mix((70, 200, 160), (0, 0, 0), 0.45) if not dark else mix((70, 200, 160), white, 0.34)),
        "amber": to_hex(mix((240, 172, 62), (0, 0, 0), 0.34) if not dark else mix((240, 172, 62), white, 0.14)),
        "warn_ink": to_hex(mix((240, 172, 62), (0, 0, 0), 0.44) if not dark else mix((240, 172, 62), white, 0.22)),
        "bad_ink": to_hex(mix((224, 80, 61), (0, 0, 0), 0.18) if not dark else mix((224, 80, 61), white, 0.34)),
        "ring": with_alpha(acc, 0.30),
        "sh_1": f"0 1px 2px rgba({shadow},{0.20 if dark else 0.06})",
        "sh_2": f"0 10px 24px -18px rgba({shadow},{0.9 if dark else 0.30})",
        "sh_3": f"0 26px 60px -32px rgba({shadow},{0.95 if dark else 0.36})",
        # The page is lit from above: a lighter top, the true page colour in the
        # middle, and a deeper foot. Two colours and one gradient stop the whole
        # screen reading as a single flat rectangle, and neither end moves far
        # enough from --bg to change the measured contrast.
        "bg_hi": to_hex(mix(bg, white, 0.30 if not dark else 0.16)),
        "bg_lo": to_hex(mix(bg, (0, 0, 0), 0.05 if not dark else (0.16 if tone == "mid" else 0.30))),
        # How strongly the two soft colour fields show through. Dark pages need
        # more of them; a light page only needs the idea of one.
        "field": "0.30" if dark else ("0.22" if tone == "mid" else "0.18"),
        "glow": f"0 12px 34px -14px {with_alpha(acc, 0.55 if dark else 0.42)}",
        "grain": "0.035" if dark else "0.05",
        # Solid versions for Tkinter, CustomTkinter and Flet, which have no alpha channel.
        "muted_solid": to_hex(mix(bg, ink, 0.72 if dark else 0.68)),
        "line_solid": to_hex(mix(bg, acc, 0.28 if dark else 0.3)),
        "mine_solid": to_hex(mix(bg, acc, 0.20)),
        "accent_soft_solid": to_hex(mix(bg, acc, 0.16)),
    }


def free_name(name: str, custom: dict) -> str:
    """A theme name that no other theme already uses.

    Custom themes sit beside the built-in ones, so a name like "Sunset" would
    otherwise shadow it, or draw two buttons that claim the same key. Both are
    bugs that only appear after a save, so the name is settled here.
    """
    base = " ".join(str(name or "").split())[:20] or "My Theme"
    taken = {"Auto", *THEME_NAMES, *custom}
    if base not in taken:
        return base
    stem, n = base[:18], 2
    while f"{stem} {n}" in taken:
        n += 1
    return f"{stem} {n}"


def slug(name: str) -> str:
    return re.sub(r"^-|-$|", "", re.sub(r"[^a-z0-9]+", "-", str(name or "").lower().strip())) or "custom"


def auto_base(hour: int) -> str:
    """Daybreak in the morning, Sunset in the evening, Midnight Aurora at night."""
    if 6 <= hour < 18:
        return "Daybreak"
    if 18 <= hour < 20:
        return "Sunset"
    return "Midnight Aurora"


def auto_mode(hour: int) -> str:
    """Auto follows the clock: soft light by day, dark after the evening."""
    return "light" if 7 <= hour < 19 else "dark"


def background_palettes(colour: str, accent: str = "") -> dict[str, dict[str, str]]:
    """Build all three tones from one imported background colour.

    One seed colour is enough because the bands decide the depth: the same hue
    is lifted for light, kept for mid-tone and deepened for dark, so the three
    versions feel like the same place at different hours.
    """
    base = _rgb(colour, (58, 33, 69))
    accent_rgb = _rgb(accent, (255, 179, 71)) if accent else mix(base, (255, 255, 255), 0.35)
    return {
        "dark": build_palette(to_hex(mix(base, (0, 0, 0), 0.55)), to_hex(accent_rgb), "dark"),
        "mid": build_palette(base, to_hex(accent_rgb), "mid"),
        "light": build_palette(to_hex(mix(base, (255, 255, 255), 0.72)), to_hex(mix(accent_rgb, (0, 0, 0), 0.18)), "light"),
    }


def resolve_mode(mode: str | None) -> str:
    """Turn a saved preference into the tone actually being drawn."""
    import datetime as _dt

    wanted = str(mode or "mid").strip().lower()
    if wanted == "auto":
        return auto_mode(_dt.datetime.now().hour)
    return wanted if wanted in TONES else "mid"


def palette(theme: str = "Sunset", mode: str = "mid", custom: dict | None = None) -> dict[str, str]:
    """Palette for a theme name, a custom theme, or Auto by time of day."""
    import datetime as _dt

    hour = _dt.datetime.now().hour
    tone = resolve_mode(mode)
    entry = (custom or {}).get(theme) if isinstance(custom, dict) else None
    if isinstance(entry, dict):
        return build_palette(
            entry.get("bg", "#b98a6a"), entry.get("accent", "#ffb347"), tone, entry.get("accent2", "")
        )
    name = auto_base(hour) if theme == "Auto" else theme
    data = THEMES.get(name) or THEMES["Sunset"]
    return build_palette(data.get(tone) or data["mid"], data["accent"], tone, data.get("accent2", ""))


# ---------------------------------------------------------------- scenes
# A theme is not a background colour. Each one is a place: a sun going down,
# aurora ribbons over a frozen sky, light through a canopy, ripples on water.
# The layers below are ordinary CSS gradients rather than images, so a scene
# costs nothing to load, scales to any window, and is painted from the same
# measured palette as the text.
#
# Nothing here is allowed to make text harder to read: the layers sit under the
# page colour with low alpha, and every surface above them keeps its own
# near-opaque backing.

def _rgba(hex_value: str, alpha: float) -> str:
    r, g, b = _rgb(hex_value)
    return f"rgba({r},{g},{b},{max(0.0, min(1.0, alpha)):.3f})"


def _tone_gain(tone: str) -> float:
    """How loud the scene is at each depth.

    A light page is mostly paper, and the scene only shows in the margins and
    behind translucent cards, so it has to be stronger there to exist at all.
    """
    return {"light": 1.9, "mid": 1.05, "dark": 1.22}.get(tone, 1.0)


def _on_paper(pal: dict[str, str]) -> dict[str, str]:
    """The scene's colours, darkened for a light page.

    A pale amber at a low alpha over near-white paper is not a sunset, it is a
    smudge. On the light tone every scene colour is the deep end of its own hue
    instead, so the shapes actually appear in the margin and behind the cards.
    """
    return {
        **pal,
        "accent": pal["accent_ink"],
        "accent_light": pal["accent"],
        "accent_2": pal["accent_2_deep"],
        "accent_2_light": pal["accent_2"],
    }


def _soft(colour: str, peak: float) -> str:
    """A colour that fades in and out, for bands that must not look ruled.

    A repeating gradient with hard stops reads as corduroy: every band has a
    crisp edge. Ramping to zero at both ends gives the same rhythm without the
    seam, which is the difference between a forest and a barcode.
    """
    return (
        f"transparent 0,{_rgba(colour, peak * 0.35)} 18%,{_rgba(colour, peak)} 50%,"
        f"{_rgba(colour, peak * 0.35)} 82%,transparent 100%"
    )


def _sky(pal: dict[str, str]) -> str:
    return (
        f"linear-gradient(168deg,{pal['bg_hi']} 0%,{pal['bg']} 46%,{pal['bg_lo']} 100%)"
    )


def _sunset(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    return [
        # The sun itself, low and off to the right.
        f"radial-gradient(30% 24% at 84% 3%,{_rgba(pal['accent_light'], 0.55 * k)},"
        f"{_rgba(acc, 0.22 * k)} 44%,transparent 68%)",
        # Rays cut into the haze: organised chaos, one conic gradient. Faint
        # enough that they read as light in the air rather than as a grid.
        f"repeating-conic-gradient(from 196deg at 84% 2%,{_rgba(acc, 0.03 * k)} 0deg 0.7deg,"
        f"transparent 0.7deg 9deg)",
        # Pink weather arriving from the left.
        f"radial-gradient(66% 44% at 2% -6%,{_rgba(acc2, 0.42 * k)},transparent 64%)",
        f"radial-gradient(58% 38% at 102% 62%,{_rgba(acc2, 0.20 * k)},transparent 66%)",
        # Long streaks across the lower sky.
        f"repeating-linear-gradient(174deg,{_rgba(acc, 0.035 * k)} 0 1.5px,transparent 1.5px 52px)",
    ]


def _daybreak(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    # On paper the beams have to be the deep end of the blue; white on near-white
    # is invisible, which is why the light tone used to look like a blank page.
    beam = _rgba("#ffffff", 0.26 * k) if tone == "dark" else _rgba(acc, 0.17 * k)
    sun = _rgba("#ffffff", 0.62 * k) if tone == "dark" else _rgba(acc2, 0.42 * k)
    return [
        # A small, clean sun low on the left.
        f"radial-gradient(22% 18% at 14% 4%,{sun},"
        f"{_rgba(acc, 0.30 * k)} 42%,transparent 70%)",
        # Two long shafts of morning light.
        f"linear-gradient(103deg,transparent 26%,{beam} 33%,transparent 41%,"
        f"transparent 52%,{beam} 58%,transparent 66%)",
        # High thin cloud.
        f"radial-gradient(52% 16% at 62% 10%,{_rgba('#ffffff', 0.30 * k)},transparent 72%)",
        f"radial-gradient(52% 34% at 100% 88%,{_rgba(acc2, 0.30 * k)},transparent 68%)",
        f"radial-gradient(60% 40% at 0% 100%,{_rgba(acc, 0.18 * k)},transparent 66%)",
    ]


def _mint(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    return [
        # Concentric ripples, as if the page were the surface of a pool.
        f"repeating-radial-gradient(circle at 50% 128%,{_rgba(acc, 0.10 * k)} 0 1.5px,"
        f"transparent 1.5px 44px)",
        f"radial-gradient(70% 50% at 88% -8%,{_rgba(acc2, 0.34 * k)},transparent 66%)",
        f"radial-gradient(60% 44% at 4% 96%,{_rgba(acc, 0.22 * k)},transparent 66%)",
        f"linear-gradient(118deg,transparent 30%,{_rgba('#ffffff', 0.10 * k)} 46%,transparent 62%)",
    ]


def _forest(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    return [
        # The canopy, darker overhead.
        f"linear-gradient(180deg,{_rgba(pal['accent_ink'], 0.34 * k)},transparent 48%)",
        # Five trunks at uneven spacings and widths. Repeating bands read as
        # vertical blinds; a handful of separate soft-edged columns reads as
        # trees, and the eye stops counting them.
        _trunk(pal["accent_ink"], 4, 2.4, 0.17 * k),
        _trunk(pal["accent_ink"], 16, 3.4, 0.11 * k),
        _trunk(pal["accent_ink"], 31, 1.8, 0.08 * k),
        _trunk(pal["accent_ink"], 47, 2.8, 0.13 * k),
        _trunk(pal["accent_ink"], 62, 1.6, 0.07 * k),
        _trunk(pal["accent_ink"], 73, 3.8, 0.12 * k),
        _trunk(pal["accent_ink"], 88, 2.2, 0.09 * k),
        # Leaf shadow, hanging into the top of the page.
        f"radial-gradient(34% 16% at 22% -6%,{_rgba(pal['accent_ink'], 0.42 * k)},transparent 68%)",
        f"radial-gradient(28% 14% at 68% -4%,{_rgba(pal['accent_ink'], 0.34 * k)},transparent 70%)",
        # Sunlight coming through in patches.
        f"radial-gradient(24% 18% at 74% 18%,{_rgba(acc2, 0.40 * k)},transparent 70%)",
        f"radial-gradient(16% 12% at 86% 34%,{_rgba(acc2, 0.22 * k)},transparent 72%)",
        f"radial-gradient(70% 40% at 0% 100%,{_rgba(acc, 0.20 * k)},transparent 68%)",
    ]


def _ocean(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    return [
        # Swell lines, widening as they come toward the reader.
        f"repeating-radial-gradient(ellipse 120% 60% at 50% 132%,{_rgba(acc2, 0.16 * k)} 0 2px,"
        f"transparent 2px 44px)",
        # Light on the water: broad, soft, and at one angle only. A second
        # crossing set turned the sea into graph paper.
        f"linear-gradient(112deg,transparent 12%,{_rgba('#ffffff', 0.10 * k)} 30%,"
        f"transparent 46%,{_rgba('#ffffff', 0.06 * k)} 68%,transparent 86%)",
        f"radial-gradient(60% 40% at 12% -8%,{_rgba(acc2, 0.30 * k)},transparent 66%)",
        f"radial-gradient(66% 44% at 96% 104%,{_rgba(acc, 0.30 * k)},transparent 68%)",
    ]


def _aurora(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    stars = ",".join(
        f"radial-gradient(circle at {x}% {y}%,{_rgba('#ffffff', (0.85 if tone == 'dark' else 0.45))} 0 1.5px,"
        f"transparent 2.2px)"
        for x, y in ((12, 16), (26, 8), (44, 22), (63, 11), (78, 27), (91, 9), (36, 36), (69, 41),
                     (7, 44), (54, 5), (83, 47), (20, 30))
    )
    # On paper the ribbons have to be drawn with the deep end of each hue, or a
    # near-white page turns a light show into a smudge.
    if tone == "light":
        acc, acc2 = pal["accent_ink"], pal["accent_2_deep"]
    return [
        stars,
        # Two ribbons, leaning across the sky, with soft edges so they read as
        # light in the air rather than as painted stripes.
        f"linear-gradient(116deg,transparent 30%,{_rgba(acc2, 0.10 * k)} 37%,{_rgba(acc, 0.26 * k)} 45%,"
        f"{_rgba(acc2, 0.22 * k)} 53%,{_rgba(acc, 0.08 * k)} 60%,transparent 67%)",
        f"linear-gradient(96deg,transparent 14%,{_rgba(acc2, 0.08 * k)} 24%,{_rgba(acc, 0.20 * k)} 32%,"
        f"{_rgba(acc2, 0.14 * k)} 41%,transparent 54%)",
        f"radial-gradient(70% 46% at 80% 0%,{_rgba(acc, 0.30 * k)},transparent 64%)",
        f"radial-gradient(60% 40% at 6% 100%,{_rgba(acc2, 0.30 * k)},transparent 66%)",
    ]


def _candy(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    return [
        # A slow swirl, like the inside of a boiled sweet: two turns of the
        # cone rather than one wedge.
        f"conic-gradient(from 212deg at 86% 6%,{_rgba(acc2, 0.34 * k)} 0deg,"
        f"{_rgba(acc, 0.20 * k)} 70deg,{_rgba(acc2, 0.26 * k)} 140deg,"
        f"{_rgba(acc, 0.16 * k)} 210deg,transparent 300deg)",
        # Bubbles of colour at the edges.
        f"radial-gradient(24% 20% at 10% 14%,{_rgba(acc, 0.28 * k)},transparent 70%)",
        f"radial-gradient(30% 24% at 96% 84%,{_rgba(acc2, 0.30 * k)},transparent 70%)",
        f"radial-gradient(18% 14% at 34% 92%,{_rgba(acc, 0.18 * k)},transparent 72%)",
        # Sugar dust.
        f"repeating-radial-gradient(circle at 50% 50%,{_rgba('#ffffff', 0.05 * k)} 0 1px,"
        f"transparent 1px 13px)",
    ]


def _paper(pal, tone, k):
    acc, acc2 = pal["accent"], pal["accent_2"]
    return [
        # Ruled lines, barely there, like a notebook page.
        f"repeating-linear-gradient(0deg,{_rgba(acc, 0.032 * k)} 0 1px,transparent 1px 32px)",
        # A warm desk light in the top corner, spilling onto the page.
        f"radial-gradient(58% 42% at 88% -4%,{_rgba(pal['accent_light'] if tone == 'dark' else acc2, 0.34 * k)},transparent 66%)",
        f"radial-gradient(64% 42% at 0% 102%,{_rgba(acc, 0.22 * k)},transparent 68%)",
        # A faint deckle at the edges, like the cut of a notebook page.
        f"linear-gradient(90deg,{_rgba(acc, 0.10 * k)} 0%,transparent 8%,"
        f"transparent 92%,{_rgba(acc, 0.10 * k)} 100%)",
    ]


def _trunk(colour: str, at: float, width: float, peak: float) -> str:
    """One soft vertical column, `width` percent wide, starting at `at` percent.

    Edges ramp rather than stop, so a trunk is shade in the air instead of a
    painted bar. Percentages keep the trees in proportion at any window size.
    """
    a = max(0.0, min(1.0, peak))
    half = width / 2
    return (
        f"linear-gradient(89deg,transparent {at:.1f}%,"
        f"{_rgba(colour, a * 0.45)} {at + half * 0.35:.1f}%,"
        f"{_rgba(colour, a)} {at + half:.1f}%,"
        f"{_rgba(colour, a * 0.45)} {at + width - half * 0.35:.1f}%,"
        f"transparent {at + width:.1f}%)"
    )


SCENES = {
    "Sunset": _sunset,
    "Daybreak": _daybreak,
    "Mint Calm": _mint,
    "Forest": _forest,
    "Ocean": _ocean,
    "Midnight Aurora": _aurora,
    "Cotton Candy": _candy,
    "Paper Focus": _paper,
}


def scene_name(name: str) -> str:
    """Which painter to use for a theme name, including Auto and custom themes.

    Custom themes have no scene of their own, and Auto is a name for whichever
    built-in theme the hour picks, so both resolve to a painter that exists.
    """
    import datetime as _dt

    wanted = auto_base(_dt.datetime.now().hour) if name == "Auto" else str(name or "")
    return wanted if wanted in SCENES else "Sunset"


def scene(name: str, pal: dict[str, str], tone: str = "mid") -> dict[str, str]:
    """The full CSS `background` for a theme's sky.

    The layers are drawn in order, with the measured page gradient last, so the
    scene is decoration over a readable base rather than a replacement for it.
    Returns strings ready to drop into custom properties.
    """
    painter = SCENES.get(name, _sunset)
    k = _tone_gain(tone)
    if tone == "light":
        pal = _on_paper(pal)
    # Every scene ends the same way: a little light in the upper left, and a
    # vignette at the corners so the page has depth instead of being a wall.
    shine = _rgba("#ffffff", 0.10 if tone == "dark" else 0.16)
    edge = _rgba("#000000", 0.30 if tone == "dark" else (0.10 if tone == "mid" else 0.06))
    finish = [
        f"radial-gradient(120% 90% at 50% 42%,transparent 52%,{edge} 100%)",
        f"radial-gradient(70% 54% at 18% -10%,{shine},transparent 62%)",
    ]
    layers = painter(pal, tone, k) + finish + [_sky(pal)]
    count = len(layers)
    return {
        "image": ",\n    ".join(layers),
        "size": ",".join(["cover"] * count),
        "position": ",".join(["center"] * count),
    }
