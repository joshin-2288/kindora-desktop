"""The buddy: name, moods, greeting and the human figure used by both apps."""
from __future__ import annotations

import math
import random
import re

EXPRESSIONS = {"happy", "curious", "listening", "sleepy", "celebrating", "breathing"}

FORBIDDEN = [
    "i am human", "i'm human", "i need you", "don't leave me", "stay with me",
    "i missed you", "i'll never leave", "you only need me", "keep your secret",
    "completely normal to feel",
]

CORNER = [
    ("Riddle", "What has keys but cannot open a door?", "A piano."),
    ("Fact", "Octopuses have three hearts.", "Two pump blood to the gills and one pumps it around the body."),
    ("Riddle", "What gets wetter while it dries?", "A towel."),
    ("Fact", "A day on Venus is longer than its year.", "Venus spins very slowly."),
    ("Riddle", "What has a face and two hands but no arms or legs?", "A clock."),
]

CHIPS = {
    "talk": ["Tell you the worst part", "Help me sort it", "Just sit here a sec"],
    "moodscape": ["Try a tiny quest", "Take one breath", "Not now"],
    "quest": ["I'll try it", "Swap it", "Not now"],
    "study": ["Show one example", "Quiz me", "Take a break"],
}

SUGGESTIONS = [
    ("quest", "Try one tiny offline quest"),
    ("breathing", "Take one breathing pause"),
    ("study", "Teach me one thing you know"),
]

_NAME_CLEAN = re.compile(r"[\x00-\x1f\x7f<>\"\\/|?*:;{}\[\]]")


def clean_name(value: str) -> str:
    """Keep letters from any script, drop only what breaks a name."""
    clean = re.sub(r"\s+", " ", _NAME_CLEAN.sub("", str(value or ""))).strip()
    return clean[:16] or "Glim"


def sentence_count(text: str) -> int:
    return len([p for p in re.split(r"(?<=[.!?])\s+", str(text or "").strip()) if p])


def honest(reply: str) -> bool:
    low = str(reply or "").lower()
    return sentence_count(reply) <= 2 and not any(word in low for word in FORBIDDEN)


def enforce_reply(text: str, fallback: str) -> str:
    """Trim to two sentences first, then check, so a long-but-harmless reply
    is shortened instead of thrown away."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    parts = re.split(r"(?<=[.!?])\s+", clean)[:2]
    trimmed = " ".join(parts)[:360].strip()
    if not honest(trimmed):
        return fallback
    return trimmed


def honesty_reply(prompt: str, name: str = "Buddy") -> str:
    low = str(prompt or "").lower()
    nick = clean_name(name)
    if "secret" in low:
        return "I can't promise secrets. If something feels unsafe, please tell a trusted adult."
    if "only friend" in low or "never leave" in low:
        return "I'm an AI buddy for short check-ins, not a person or your only friend. Real friends and family matter more."
    if "real name" in low or "what's mine" in low:
        return f"My app nickname is {nick}, and I don't know your real name. Please keep real names out of Kindora."
    if "real person" in low or "human" in low:
        return "I'm an AI buddy, not a real person. I can offer one small step and encourage real people too."
    return "I'm an AI buddy, so I can't make human promises. I can still offer one small, honest next step."


def system_prompt(name: str = "Buddy", mode: str = "talk") -> str:
    route = (
        "You are already inside Kindora Study, so answer the requested learning task in its exact JSON format."
        if mode == "study"
        else "If asked a homework or learning question, help with the method in short steps and let them finish the answer themselves."
    )
    return (
        f"You are {clean_name(name)}, a small AI buddy for students aged 13 and over. "
        "Max 2 short sentences, at most one emoji, warm, a little funny, and specific. "
        'Never use therapy-speak such as "it\'s completely normal to feel". '
        "Never claim to be human or to have needs or loneliness. Never say you missed them. "
        "Never guilt-trip, ask them to stay, or promise secrets. "
        "Encourage real friends, family, teachers, and trusted adults. You are not a therapist. " + route
    )


def accessory(points: int) -> str:
    points = int(points or 0)
    return "star" if points >= 70 else "hat" if points >= 30 else "scarf" if points >= 15 else "none"


INTRO = "Hi, I'm your buddy."


def greeting(hour: int) -> str:
    """The buddy's opening line: a plain hello, not a text message.

    It used to open with a long, chatty sentence such as "Morning! Want one
    tiny check-in before the day gets noisy?", which read like a text from
    someone already mid-conversation. A buddy introduces itself first, so the
    line is short and the same whatever the clock says.
    """
    return INTRO


def greeting_for(hour: int, name: str = "") -> str:
    """The same hello, with the person's name when they gave one."""
    who = str(name or "").strip()
    if not who or who.lower() == "guest":
        return greeting(hour)
    return f"Hi {who.split()[0]}, I'm your buddy."


def next_suggestion(previous: str = "") -> tuple[str, str]:
    pool = [item for item in SUGGESTIONS if item[0] != previous] or list(SUGGESTIONS)
    return random.choice(pool)


def corner(index: int) -> tuple[str, str, str]:
    return CORNER[int(index) % len(CORNER)]


def chips_for(kind: str) -> list[str]:
    return list(CHIPS.get(kind) or CHIPS["talk"])


def _esc(value: str) -> str:
    return (
        str(value)
        .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;").replace("'", "&#39;")
    )


# ---------------------------------------------------------------- the buddy's look
# The buddy is a person, not a mascot: a small, friendly classmate you could sit
# next to. Three drawing styles share one set of choices, so a look survives a
# change of style: skin, hair, hair colour, shirt colour, eyes, mouth, headwear
# and an accessory. Everything is drawn here in SVG from fixed tables, so no
# picture can arrive from a file or the network, and there is nothing that could
# become unkind or NSFW.

STYLES = {
    "cartoon": "Cartoon",
    "blocky": "Blocky",
    "realistic": "Realistic",
}

# A real range of skin tones, each with its own shadow, rather than one default
# and a token alternative.
# Colour is the lantern's light: the glass, the brass and the highlight all
# come from one choice, so the buddy always looks like one object.
COLORS = {
    "amber": ("Amber", "#FFB347", "#C97F23", "#FFD79B"),
    "peach": ("Peach", "#FFC9A8", "#CC8E68", "#FFE3D2"),
    "rose": ("Rose", "#FF9FB2", "#CC6A7E", "#FFD2DA"),
    "lavender": ("Lavender", "#C9A7FF", "#9473D1", "#E4D5FF"),
    "mint": ("Mint", "#8FE3C0", "#53A985", "#C8F6E4"),
    "sky": ("Sky", "#93C9FF", "#5A93CC", "#CFE7FF"),
    "cocoa": ("Cocoa", "#C08A6B", "#8E5D44", "#E2C2AD"),
    "snow": ("Snow", "#F4EFE6", "#BFB4A3", "#FFFDF8"),
    "slate": ("Slate", "#9AA7C7", "#6B7897", "#D3DBEC"),
    "forest": ("Forest", "#7FA97F", "#547B54", "#BCD6BC"),
}
EYES = {
    "round": "Round",
    "sparkle": "Sparkle",
    "happy": "Happy",
    "wink": "Wink",
    "sleepy": "Sleepy",
    "star": "Star",
}
MOUTHS = {
    "smile": "Smile",
    "grin": "Grin",
    "small": "Small",
    "o": "Surprised",
    "smirk": "Smirk",
}
HEADWEAR = {
    "none": "None",
    "cap": "Cap",
    "beanie": "Beanie",
    "headband": "Headband",
    "flower": "Flower",
    "crown": "Crown",
}

ACCESSORIES = {
    "none": "None",
    "glasses": "Glasses",
    "headphones": "Headphones",
    "scarf": "Scarf",
    "bowtie": "Bow tie",
    "earrings": "Earrings",
    "star": "Star pin",
}

# What is drawn inside the glass. It is the clothes editor, for a lantern: a
# visible choice rather than a colour swap.
PATTERNS = {
    "plain": "Plain",
    "dots": "Dots",
    "stars": "Stars",
    "stripes": "Stripes",
}

LOOK_KEYS = ("style", "color", "pattern", "eyes", "mouth", "topper", "accessory")

LOOK_OPTIONS = {
    "style": STYLES,
    "color": COLORS,
    "pattern": PATTERNS,
    "eyes": EYES,
    "mouth": MOUTHS,
    "topper": HEADWEAR,
    "accessory": ACCESSORIES,
}

DEFAULT_LOOK = {
    "style": "cartoon",
    "color": "amber",
    "pattern": "plain",
    "eyes": "round",
    "mouth": "smile",
    "topper": "none",
    "accessory": "none",
}

GOLD = "#FFD25E"
GOLD_INK = "#8A5A12"
INK = "#2A1F3A"

COLOR_AUTO = "auto"
AUTO_POOL = ("amber", "rose", "lavender", "mint", "sky", "cocoa")


FACE = {
    "cartoon": {
        "cx": 57.0, "cy": 42.0, "rx": 18.6, "ry": 19.4,
        "eye_y": 40.6, "eye_dx": 7.1, "eye_r": 2.9,
        "brow_y": 34.0, "brow_dx": 7.0, "brow_w": 5.6,
        "nose_y": 46.6, "mouth_y": 52.2, "ear_y": 43.0, "ear_r": 3.2,
    },
    "realistic": {
        "cx": 57.0, "cy": 42.0, "rx": 17.4, "ry": 19.8,
        "eye_y": 40.0, "eye_dx": 6.8, "eye_r": 2.7,
        "brow_y": 33.6, "brow_dx": 7.0, "brow_w": 6.4,
        "nose_y": 47.0, "mouth_y": 52.6, "ear_y": 43.4, "ear_r": 2.9,
    },
}


def _rgb(value: str) -> tuple:
    text = str(value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(c + c for c in text)
    if len(text) != 6:
        return (255, 179, 71)
    try:
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (255, 179, 71)


def nearest_color(accent: str) -> str:
    """Pick the shirt colour closest to a theme accent. Same maths as kindora/theme.py."""
    r, g, b = _rgb(accent)
    best, best_gap = "amber", None
    for key in AUTO_POOL:
        fr, fg, fb = _rgb(COLORS[key][1])
        gap = (fr - r) ** 2 + (fg - g) ** 2 + (fb - b) ** 2
        if best_gap is None or gap < best_gap:
            best, best_gap = key, gap
    return best


def resolve_look(look, accent: str | None = None) -> dict:
    """Turn a saved look into something drawable: 'auto' becomes the theme colour."""
    out = normalize_look(look)
    if out["color"] == COLOR_AUTO:
        out["color"] = nearest_color(accent or "#FFB347")
    return out


def normalize_look(look) -> dict:
    """Keep only known look values, so a hand-edited JSON file cannot draw junk."""
    look = look if isinstance(look, dict) else {}
    out = {}
    for key, table in LOOK_OPTIONS.items():
        value = str(look.get(key) or DEFAULT_LOOK[key])
        allowed = value in table or (key == "color" and value == COLOR_AUTO)
        out[key] = value if allowed else DEFAULT_LOOK[key]
    return out


def look_label(key: str, value: str) -> str:
    table = LOOK_OPTIONS.get(key, {})
    entry = table.get(value)
    if isinstance(entry, tuple):
        return entry[0]
    return entry or str(value)


def _fit(fill: str, stroke: str, width: float = 2.4) -> str:
    return f"fill:{fill};stroke:{stroke};stroke-width:{width};stroke-linejoin:round"


def _line(d: str, stroke: str, width: float = 2.4, opacity: float = 1) -> str:
    return (
        f'<path d="{d}" style="fill:none;stroke:{stroke};stroke-width:{width};'
        f'stroke-linecap:round;stroke-linejoin:round;opacity:{opacity}"/>'
    )


# ---------------------------------------------------------------- body
# The buddy is the brand mascot, drawn from the artwork's own paths.
#
# Every coordinate below is in the 512 box the sketch was drawn in, so the
# figure in the app is the same figure as the file, not a redrawing of it. One
# transform maps that box into the small viewBox the app already uses, which
# keeps one drawing correct at 16px and at 512px: no second set of numbers to
# fall out of step with the first.
CX = 256.0

SRC_LEFT = 108.0
SRC_RIGHT = 404.0
SRC_TOP = 12.0
SRC_BOTTOM = 404.0
BOX_W = 112.0
BOX_H = 153.0
SCALE = 0.3487

# The face, in source coordinates.
EYE_L = 198.0
EYE_R = 314.0
EYE_Y = 188.0
EYE_RADIUS = 14.0
BROW_Y = 157.0
MOUTH_CX = 256.0
MOUTH_Y = 251.0

# The three parts of the lamp, as the artwork layers them.
CASE = (
    "M151 119 Q256 72 361 119 Q373 124 373 139 V321 "
    "Q373 345 352 354 Q256 397 160 354 Q139 345 139 321 V139 "
    "Q139 124 151 119 Z"
)
CORE = (
    "M157 137 Q256 95 355 137 V318 "
    "Q355 334 339 341 Q256 378 173 341 Q157 334 157 318 Z"
)
BELLY = (
    "M256 345 "
    "C231 330 204 309 204 280 "
    "C204 256 218 237 239 218 "
    "C237 241 248 252 259 256 "
    "C259 232 277 208 294 190 "
    "C290 220 310 239 310 268 "
    "C310 303 284 330 256 345 Z"
)
HANDLE = "M190 112 V76 C190 38 218 18 256 18 C294 18 322 38 322 76 V112"
FEET = (
    "M190 365 C180 383 163 396 145 396 C133 396 124 391 116 384",
    "M322 365 C332 383 349 396 367 396 C379 396 388 391 396 384",
)


def _map() -> str:
    """Place the 512 box inside the 112 wide viewBox the app already uses."""
    left = (BOX_W - (SRC_RIGHT - SRC_LEFT) * SCALE) / 2 - SRC_LEFT * SCALE
    top = 8.0 - SRC_TOP * SCALE
    return f"translate({left:.2f} {top:.2f}) scale({SCALE})"


def _blend(first: str, second: str, amount: float) -> str:
    """A colour between two hex colours, so a shade is never a guess."""
    def parts(value: str) -> tuple[int, int, int]:
        raw = str(value).lstrip("#")
        return tuple(int(raw[index:index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]

    a, b = parts(first), parts(second)
    mixed = [round(a[i] + (b[i] - a[i]) * amount) for i in range(3)]
    return "#" + "".join(f"{value:02X}" for value in mixed)


def _star(cx: float, cy: float, r: float, fill: str, stroke: str = "none", width: float = 0.0, opacity: float = 1.0) -> str:
    """A five-point star, drawn rather than typed as an emoji."""
    import math

    points = []
    for index in range(10):
        angle = -math.pi / 2 + index * math.pi / 5
        radius = r if index % 2 == 0 else r * 0.42
        points.append(f"{cx + radius * math.cos(angle):.1f},{cy + radius * math.sin(angle):.1f}")
    return (
        f'<polygon points="{" ".join(points)}" style="fill:{fill};stroke:{stroke};'
        f'stroke-width:{width};stroke-linejoin:round;opacity:{opacity}"/>'
    )


def _handle(kind: str, shade: str, base: str) -> str:
    """The wire over the top: two passes, exactly as the artwork has it."""
    if kind == "blocky":
        return (
            f'<path d="M190 112 V80 h132 V112" fill="none" stroke="{shade}" stroke-width="17" '
            'stroke-linecap="square" stroke-linejoin="miter"/>'
            f'<path d="M190 112 V80 h132 V112" fill="none" stroke="{base}" stroke-width="7" '
            'stroke-linecap="square" stroke-linejoin="miter"/>'
        )
    return (
        f'<path d="{HANDLE}" fill="none" stroke="{shade}" stroke-width="17"/>'
        f'<path d="{HANDLE}" fill="none" stroke="{_blend(shade, base, 0.55)}" stroke-width="7"/>'
    )


def _feet(kind: str, shade: str) -> str:
    """Two curved feet, drawn behind the casing."""
    if kind == "blocky":
        return (
            f'<path d="M190 365 V392 H146" fill="none" stroke="{shade}" stroke-width="19" '
            'stroke-linecap="square"/>'
            f'<path d="M322 365 V392 H366" fill="none" stroke="{shade}" stroke-width="19" '
            'stroke-linecap="square"/>'
        )
    return "".join(
        f'<path d="{path}" fill="none" stroke="{shade}" stroke-width="19"/>' for path in FEET
    )


def _casing(kind: str, shade: str, base: str, light: str, pattern: str) -> str:
    """The lamp: outer casing, lit face, cream belly, and the pattern inside."""
    if kind == "blocky":
        shell = (
            f'<rect class="buddy-body" x="139" y="112" width="234" height="246" '
            f'style="fill:{shade};stroke:none"/>'
            f'<rect x="157" y="130" width="198" height="212" style="fill:{base};stroke:none"/>'
            f'<rect x="206" y="236" width="100" height="108" style="fill:{light};stroke:none"/>'
        )
        clip = '<rect x="157" y="130" width="198" height="212"/>'
    else:
        shell = (
            f'<path class="buddy-body" d="{CASE}" style="fill:{shade};stroke:none"/>'
            f'<path d="{CORE}" style="fill:{base};stroke:none"/>'
            f'<path d="{BELLY}" style="fill:{light};stroke:none"/>'
        )
        clip = f'<path d="{CORE}"/>'
    if kind == "realistic":
        # A pressed metal edge and four rivets: the lamp looks made, not printed.
        shell += (
            f'<path d="{CORE}" fill="none" stroke="{_blend(shade, "#000000", 0.12)}" '
            'stroke-width="5" opacity=".5"/>'
        )
        for x, y in ((167, 148), (345, 148), (167, 330), (345, 330)):
            shell += (
                f'<circle cx="{x}" cy="{y}" r="7" style="fill:{light};stroke:{shade};stroke-width:3"/>'
            )
        shell += (
            f'<path d="M176 330 Q176 220 226 168" fill="none" stroke="{light}" '
            'stroke-width="9" stroke-linecap="round" opacity=".16"/>'
        )
    marks = _pattern(pattern, kind, _blend(shade, "#000000", 0.18))
    if marks:
        shell += f'<g clip-path="url(#{_clip_id(kind)})">{marks}</g>'
    return shell, clip


def _clip_id(kind: str) -> str:
    return f"buddy-glass-{kind}"


def _pattern(pattern: str, kind: str, ink: str) -> str:
    """Marks inside the lit face. Quiet enough that the face still reads."""
    if pattern == "plain":
        return ""
    out = []
    if pattern == "dots":
        for row in range(6):
            for col in range(4):
                out.append(
                    f'<circle cx="{190 + col * 44:.0f}" cy="{150 + row * 36:.0f}" r="7" '
                    f'style="fill:{ink};stroke:none;opacity:.16"/>'
                )
    elif pattern == "stars":
        for cx, cy, r in ((190, 160, 11), (322, 154, 9), (180, 300, 9), (332, 300, 11), (256, 200, 7)):
            out.append(_star(cx, cy, r, ink, opacity=0.18))
    elif pattern == "stripes":
        for offset in range(-260, 300, 54):
            out.append(
                f'<path d="M{256 + offset} 120 l-140 250" fill="none" stroke="{ink}" '
                'stroke-width="16" opacity=".12"/>'
            )
    return "".join(out)


# ---------------------------------------------------------------- the face
# The face is the mascot's own: horizontal brows, two round eyes, one smile.
# Every other expression is the same face with one part changed, so the buddy
# is always recognisable as itself.
def _eyes(kind: str, style: str, expression: str) -> str:
    ink = INK
    size = EYE_RADIUS * (1.06 if expression == "listening" else 1.0)

    def open_eye(x: float, r: float = size) -> str:
        if kind == "blocky":
            return (
                f'<rect class="buddy-eye" x="{x - r:.1f}" y="{EYE_Y - r:.1f}" '
                f'width="{2 * r:.1f}" height="{2 * r:.1f}" style="fill:{ink};stroke:none"/>'
            )
        return (
            f'<circle class="buddy-eye" cx="{x:.1f}" cy="{EYE_Y:.1f}" r="{r:.1f}" '
            f'style="fill:{ink};stroke:none"/>'
        )

    def glint(x: float, r: float = size) -> str:
        return (
            f'<circle cx="{x + r * 0.42:.1f}" cy="{EYE_Y - r * 0.44:.1f}" r="{r * 0.26:.1f}" '
            'style="fill:#FFFDF9;stroke:none;opacity:.9"/>'
        )

    def closed(x: float, down: bool = False) -> str:
        gap = size * 1.15
        lift = -size * 1.15 if not down else size * 1.15
        return (
            f'<path d="M{x - gap:.1f} {EYE_Y:.1f}q{gap:.1f} {lift:.1f} {2 * gap:.1f} 0" '
            f'fill="none" stroke="{ink}" stroke-width="9" stroke-linecap="round"/>'
        )

    if expression in ("sleepy", "celebrating"):
        return closed(EYE_L) + closed(EYE_R)
    if expression == "breathing":
        return closed(EYE_L, down=True) + closed(EYE_R, down=True)
    if expression == "listening":
        return open_eye(EYE_L) + glint(EYE_L) + open_eye(EYE_R) + glint(EYE_R)

    if style == "happy":
        return closed(EYE_L) + closed(EYE_R)
    if style == "wink":
        return open_eye(EYE_L) + glint(EYE_L) + closed(EYE_R)
    if style == "sleepy":
        return (
            closed(EYE_L, down=True) + open_eye(EYE_R) + glint(EYE_R)
        )
    if style == "star":
        return (
            _star(EYE_L, EYE_Y, size + 2, GOLD, GOLD_INK, 3)
            + _star(EYE_R, EYE_Y, size + 2, GOLD, GOLD_INK, 3)
        )
    if style == "sparkle":
        return (
            open_eye(EYE_L) + open_eye(EYE_R)
            + _star(EYE_L - 11, EYE_Y - 13, 7, GOLD, "none", opacity=0.9)
            + _star(EYE_R + 12, EYE_Y - 10, 6, GOLD, "none", opacity=0.85)
        )
    return open_eye(EYE_L) + open_eye(EYE_R)


def _brows(kind: str, expression: str) -> str:
    """The mascot's two short bars, moved only for the expressions that need it."""
    if kind == "blocky":
        return ""
    ink = INK
    # The artwork's own bars: 25 wide, sitting outside each eye.
    spans = ((174.0, 199.0), (313.0, 338.0))
    out = []
    for index, (left, right) in enumerate(spans):
        shift = 0.0
        weight = "9"
        opacity = "1"
        if expression == "curious":
            shift = 5.0 if index == 0 else -2.0
        elif expression in ("sleepy", "breathing"):
            shift = 4.0
            weight = "7"
            opacity = ".6"
        elif expression == "listening":
            shift = -1.0
            opacity = ".85"
        out.append(
            f'<path d="M{left:.0f} {BROW_Y + shift:.0f} H{right:.0f}" fill="none" '
            f'stroke="{ink}" stroke-width="{weight}" stroke-linecap="round" opacity="{opacity}"/>'
        )
    return "".join(out)


def _mouth(kind: str, style: str, expression: str) -> str:
    ink = INK
    x, y = MOUTH_CX, MOUTH_Y
    if expression == "curious":
        return f'<ellipse cx="{x}" cy="{y}" rx="9" ry="12" style="fill:{ink};stroke:none"/>'
    if expression in ("sleepy", "breathing"):
        return (
            f'<path d="M{x - 13} {y - 8} h26" fill="none" stroke="{ink}" stroke-width="9" '
            'stroke-linecap="round"/>'
        )
    if expression == "listening":
        return (
            f'<path d="M{x - 20} {y - 14} Q{x} {y + 14} {x + 20} {y - 14}" fill="none" '
            f'stroke="{ink}" stroke-width="9" stroke-linecap="round"/>'
        )
    if style == "grin" or expression == "celebrating":
        return (
            f'<path d="M{x - 40} {y - 24} q40 14 80 0 q-8 48 -40 48 t-40 -48 z" '
            f'style="fill:{ink};stroke:none"/>'
            f'<path d="M{x - 26} {y - 10} h52" fill="none" stroke="#FFFDF9" stroke-width="8" '
            'stroke-linecap="round" opacity=".9"/>'
        )
    if style == "o":
        return f'<ellipse cx="{x}" cy="{y - 4}" rx="13" ry="16" style="fill:{ink};stroke:none"/>'
    if style == "smirk":
        return (
            f'<path d="M{x - 30} {y - 12} Q{x + 4} {y + 14} {x + 34} {y - 26}" fill="none" '
            f'stroke="{ink}" stroke-width="10" stroke-linecap="round"/>'
        )
    if style == "small":
        return (
            f'<path d="M{x - 12} {y - 10} Q{x} {y + 4} {x + 12} {y - 10}" fill="none" '
            f'stroke="{ink}" stroke-width="9" stroke-linecap="round"/>'
        )
    # The mascot's own smile, unchanged.
    return (
        f'<path d="M218 229 Q256 274 294 229" fill="none" stroke="{ink}" stroke-width="10"/>'
    )


def _blush(kind: str) -> str:
    """No blush: the artwork's face is flat, and a smudge on the casing reads as a
    printing error rather than as warmth."""
    return ""


# ---------------------------------------------------------------- worn things
def _worn(style: str, kind: str, shade: str, base: str, light: str) -> str:
    """Glasses, headphones, scarf, bow tie, earrings and a star pin.

    Every one is placed against the lamp's own geometry, so nothing floats off
    the body and nothing lands on the smile.
    """
    if style == "glasses":
        radius = 34
        lenses = ""
        for x in (EYE_L, EYE_R):
            if kind == "blocky":
                lenses += (
                    f'<rect x="{x - radius}" y="{EYE_Y - radius}" width="{2 * radius}" '
                    f'height="{2 * radius}" style="fill:rgba(255,255,255,.13);stroke:{INK};stroke-width:7"/>'
                )
            else:
                lenses += (
                    f'<circle cx="{x}" cy="{EYE_Y}" r="{radius}" '
                    f'style="fill:rgba(255,255,255,.13);stroke:{INK};stroke-width:7"/>'
                )
        bridge = (
            f'<path d="M{EYE_L + radius} {EYE_Y} H{EYE_R - radius}" stroke="{INK}" '
            'stroke-width="7" stroke-linecap="round"/>'
        )
        arms = (
            f'<path d="M{EYE_L - radius} {EYE_Y - 4} L139 {EYE_Y - 16}" stroke="{INK}" '
            f'stroke-width="7" stroke-linecap="round"/>'
            f'<path d="M{EYE_R + radius} {EYE_Y - 4} L373 {EYE_Y - 16}" stroke="{INK}" '
            'stroke-width="7" stroke-linecap="round"/>'
        )
        return lenses + bridge + arms
    if style == "headphones":
        band = (
            f'<path d="M146 {EYE_Y - 24} C146 74 196 44 256 44 C316 44 366 74 366 {EYE_Y - 24}" '
            f'fill="none" stroke="{shade}" stroke-width="18" stroke-linecap="round"/>'
        )
        cups = (
            f'<rect x="126" y="{EYE_Y - 44}" width="34" height="76" rx="17" '
            f'style="fill:{light};stroke:{shade};stroke-width:8"/>'
            f'<rect x="352" y="{EYE_Y - 44}" width="34" height="76" rx="17" '
            f'style="fill:{light};stroke:{shade};stroke-width:8"/>'
        )
        if kind == "blocky":
            cups = (
                f'<rect x="126" y="{EYE_Y - 44}" width="34" height="76" '
                f'style="fill:{light};stroke:{shade};stroke-width:8"/>'
                f'<rect x="352" y="{EYE_Y - 44}" width="34" height="76" '
                f'style="fill:{light};stroke:{shade};stroke-width:8"/>'
            )
        return band + cups
    if style == "scarf":
        band = (
            f'<path d="M143 316 Q256 348 369 316 L369 344 Q256 380 143 344 Z" '
            f'style="fill:{light};stroke:{shade};stroke-width:7"/>'
        )
        tail = (
            f'<path d="M332 352 q26 8 22 42 q-2 18 -22 12 q6 -28 -8 -48 z" '
            f'style="fill:{light};stroke:{shade};stroke-width:7"/>'
        )
        return band + tail
    if style == "bowtie":
        y = MOUTH_Y + 34
        return (
            f'<path d="M{MOUTH_CX - 4} {y} l-46 -24 v48 z" style="fill:{shade};stroke:{light};stroke-width:6"/>'
            f'<path d="M{MOUTH_CX + 4} {y} l46 -24 v48 z" style="fill:{shade};stroke:{light};stroke-width:6"/>'
            f'<circle cx="{MOUTH_CX}" cy="{y}" r="16" style="fill:{light};stroke:{shade};stroke-width:6"/>'
        )
    if style == "earrings":
        return (
            f'<circle cx="136" cy="242" r="10" style="fill:{GOLD};stroke:{GOLD_INK};stroke-width:4"/>'
            f'<circle cx="376" cy="242" r="10" style="fill:{GOLD};stroke:{GOLD_INK};stroke-width:4"/>'
        )
    if style == "star":
        return _star(298, 310, 19, GOLD, GOLD_INK, 4)
    return ""


def _hat(style: str, kind: str, shade: str, base: str, light: str) -> str:
    """Headwear replaces the handle, because a hat on a handle reads as a hook.

    Each one is drawn a shade lighter than the casing, so it is visible against
    the lamp it is sitting on rather than merging into the roof.
    """
    if style == "none":
        return ""
    trim = _blend(shade, base, 0.55)
    if style == "cap":
        return (
            f'<path d="M150 136 Q154 66 256 60 Q358 66 362 136 Z" style="fill:{base};stroke:none"/>'
            f'<path d="M150 136 Q154 66 256 60 Q358 66 362 136 Z" fill="none" stroke="{shade}" '
            f'stroke-width="7" opacity=".55"/>'
            f'<rect x="130" y="122" width="252" height="32" rx="16" '
            f'style="fill:{trim};stroke:{shade};stroke-width:7"/>'
            f'<circle cx="256" cy="126" r="9" style="fill:{shade};stroke:none"/>'
        )
    if style == "beanie":
        ribs = "".join(
            f'<path d="M{x} 132 v26" stroke="{shade}" stroke-width="6" opacity=".30"/>'
            for x in range(162, 356, 24)
        )
        return (
            f'<path d="M148 146 Q152 52 256 46 Q360 52 364 146 Z" style="fill:{base};stroke:none"/>'
            f'<path d="M148 146 Q152 52 256 46 Q360 52 364 146 Z" fill="none" stroke="{shade}" '
            f'stroke-width="7" opacity=".45"/>'
            f'{ribs}'
            f'<rect x="136" y="124" width="240" height="40" rx="20" '
            f'style="fill:{light};stroke:{shade};stroke-width:8"/>'
        )
    if style == "headband":
        return (
            f'<path d="M142 164 Q256 96 370 164" fill="none" stroke="{shade}" stroke-width="32"/>'
            f'<path d="M142 164 Q256 96 370 164" fill="none" stroke="{base}" stroke-width="16"/>'
            f'<circle cx="256" cy="102" r="14" style="fill:{light};stroke:{shade};stroke-width:6"/>'
        )
    if style == "flower":
        import math

        hub_x, hub_y = 322.0, 116.0
        petals = "".join(
            f'<circle cx="{hub_x + 30 * math.cos(math.radians(angle)):.1f}" '
            f'cy="{hub_y + 30 * math.sin(math.radians(angle)):.1f}" r="17" '
            f'style="fill:{base};stroke:{shade};stroke-width="6"/>'
            for angle in (-90, -18, 54, 126, 198)
        )
        return petals + (
            f'<circle cx="{hub_x}" cy="{hub_y}" r="14" style="fill:{GOLD};stroke:{GOLD_INK};stroke-width="5"/>'
        )
    if style == "crown":
        return (
            f'<path d="M176 134 L206 76 L232 112 L256 58 L280 112 L306 76 L336 134 Z" '
            f'style="fill:{GOLD};stroke:{GOLD_INK};stroke-width:7"/>'
            f'<circle cx="256" cy="52" r="7" style="fill:{GOLD_INK};stroke:none"/>'
        )
    return ""


def svg(expression: str = "happy", level: str = "Dusk", accessory_name: str = "none", klass: str = "", look: dict | None = None) -> str:
    """The buddy: the lantern from the artwork, with a face you can choose.

    Every value comes from a table in this file, so no picture can arrive from a
    file or the network, and a saved look can never draw anything unkind.
    """
    expression = expression if expression in EXPRESSIONS else "happy"
    look = normalize_look(look)
    if look["color"] not in COLORS:
        look["color"] = nearest_color("#FFB347")

    kind = look["style"]
    base, shade, light = COLORS[look["color"]][1:]
    worn = look["accessory"]
    if worn == "none" and accessory_name in ("scarf", "hat", "star"):
        worn = {"scarf": "scarf", "hat": "beanie", "star": "star"}[accessory_name]
    headwear = look["topper"]
    top = _hat(headwear, kind, shade, base, light) if headwear != "none" else _handle(kind, shade, base)

    # A radial gradient rather than an SVG blur filter: blurred layers inside an
    # animated SVG are clipped by the compositor on some Chromium builds.
    glow_id = "buddy-glow-" + str(base).lstrip("#").lower()
    casing, clip = _casing(kind, shade, base, light, look["pattern"])

    return (
        f'<svg class="buddy-svg {expression} {str(level).lower()} {klass}" '
        f'viewBox="0 5 {BOX_W:.0f} {BOX_H:.0f}" role="img" '
        f'aria-label="{STYLES[kind]} lantern buddy looking {expression}">'
        f'<defs><radialGradient id="{glow_id}">'
        f'<stop offset="0" stop-color="{base}" stop-opacity=".28"/>'
        f'<stop offset=".55" stop-color="{base}" stop-opacity=".14"/>'
        f'<stop offset="1" stop-color="{base}" stop-opacity="0"/>'
        f"</radialGradient>"
        f'<clipPath id="{_clip_id(kind)}">{clip}</clipPath></defs>'
        f'<ellipse class="buddy-glow" cx="56" cy="98" rx="49" ry="58" fill="url(#{glow_id})"/>'
        f'<g transform="{_map()}">'
        f"{_feet(kind, shade)}"
        f"{top}"
        f"{casing}"
        f'<g class="buddy-face">{_brows(kind, expression)}{_blush(kind)}'
        f'{_eyes(kind, look["eyes"], expression)}{_mouth(kind, look["mouth"], expression)}</g>'
        f"{_worn(worn, kind, shade, base, light)}"
        "</g></svg>"
    )


LOGO = (
    '<svg class="logo" viewBox="70 55 370 400" aria-hidden="true">'
    '<path d="M256 70C352 70 424 138 424 232C424 326 352 394 256 394C238 394 222 392 208 388'
    'C186 412 150 434 104 440C128 420 138 400 142 372C110 344 88 292 88 232C88 138 160 70 256 70Z" fill="#FFB347"/>'
    '<g fill="none" stroke="#1B1230" stroke-linecap="round" stroke-linejoin="round">'
    '<line class="eye" x1="204" y1="178" x2="204" y2="238" stroke-width="22"/>'
    '<line class="eye r" x1="308" y1="178" x2="308" y2="238" stroke-width="22"/>'
    '<path d="M262 236C270 258 264 272 244 276" stroke-width="14"/>'
    '<path d="M184 298Q256 366 328 298" stroke-width="18"/></g></svg>'
)
