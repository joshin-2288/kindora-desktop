"""Kindora.

Welcome, setup, six views and six settings panels, in one Streamlit page. Run it
with: python run_app.py
"""
from __future__ import annotations

import html
import json
import random
import secrets
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from string import Template
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from kindora import (  # noqa: E402
    biometrics, buddy, chat, conversation, diary, downloader, features, local, lock, models, moderation, persona,
    providers, safety, sentiment, settings, theme, themegen,
)

st.set_page_config(page_title="Kindora", page_icon="💬", layout="wide", initial_sidebar_state="collapsed")

NAV = [
    ("moodscape", "Moodscape"),
    ("talk", "Talk it through"),
    ("diary", "Diary"),
    ("rewrite", "Kind rewrite"),
    ("share", "Pause & share"),
    ("quests", "Offline quests"),
]

# Opening the app starts a session. The diary stays open for five minutes
# without asking again, then needs the passcode. A gentle break arrives after
# an hour, and a snooze gives another fifteen minutes.
DIARY_GRACE = 5 * 60
BREAK_AFTER = 60 * 60
BREAK_SNOOZE = 15 * 60
MOODS = ["Calm", "Okay", "Tired", "Anxious", "Low", "Frustrated"]
MOOD_ICON = {"Calm": "🙂", "Okay": "😐", "Tired": "😴", "Anxious": "😟", "Low": "😔", "Frustrated": "😤"}
# Kept for the older label lookups; Talk now uses the shared seven feelings so a
# mood means the same thing on every screen.
FEEL_ICON = {
    "Overstimulated": "🌀", "Drained": "🪫", "Frustrated": "😤", "Foggy": "🌫️", "Calm": "🌿",
    "Lonely": "🌙", "Excited": "✨",
}
BAND_BLURB = {
    "child": "Short words, a gentle pace, and a nudge to a grown-up when things feel big.",
    "tween": "Friendly and clear, without baby talk.",
    "teen": "Honest, casual and respectful. No lecturing.",
    "adult": "Calm and plain, like a thoughtful friend.",
    "senior": "Patient, clear and unhurried.",
}


GUEST_NAME = "Guest"


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def display_name() -> str:
    """What to call this person. An empty name is a name too: Guest."""
    return (cfg["profile"].get("name") or "").strip() or GUEST_NAME


# ---------------------------------------------------------------- state
@st.cache_resource
def session_store() -> dict:
    """Live app sessions, kept in the server process.

    The rail uses full-page links, which hand Streamlit a brand-new session on
    every click. A short token in those links finds the old session here, so
    the diary's five minutes and the hour-long break are not reset by moving
    between views. Stopping the server clears every token.
    """
    return {}


def new_record(now: float) -> dict:
    locked = lock.enabled(lock.APP)
    return {
        "opened": now,
        "unlocked": not locked,
        "diary_unlocked": not locked,
        "diary_gate": now + DIARY_GRACE,
        "break_due": now + BREAK_AFTER,
        "break_open": False,
    }


def start_app_session(rec: dict) -> None:
    """Start the clock again after the app was opened or unlocked."""
    now = time.time()
    rec.update(
        opened=now,
        unlocked=True,
        diary_unlocked=not lock.enabled(lock.APP),
        diary_gate=now + DIARY_GRACE,
        break_due=now + BREAK_AFTER,
        break_open=False,
    )


def init_session(S) -> None:  # noqa: ANN001 - the Streamlit state object
    now = time.time()
    store = session_store()
    token = str(st.query_params.get("k") or "")
    rec = store.get(token) if token else None
    if not isinstance(rec, dict):
        token = secrets.token_urlsafe(9)
        rec = new_record(now)
        store[token] = rec
    S.token = token
    S.session = rec
    S.unlocked = bool(rec.get("unlocked"))
    # Tokens from an old server run would otherwise pile up for a whole day.
    cutoff = now - 24 * 3600
    for key in [k for k, value in list(store.items()) if float(value.get("opened", 0)) < cutoff]:
        store.pop(key, None)


def init() -> None:
    S = st.session_state
    if "cfg" in S:
        return
    S.cfg = settings.load()
    S.screen = "app" if S.cfg.get("setup_done") else "welcome"
    S.view = "moodscape"
    S.step = 0
    S.draft = {
        "name": S.cfg["profile"].get("name", ""),
        "buddy_name": S.cfg.get("buddy_name") or "Buddy",
        "age": int(S.cfg["profile"].get("age", 14)),
        "birthday": S.cfg["profile"].get("birthday", ""),
        "tone": S.cfg["profile"].get("tone", "gentle"),
        "country": S.cfg["profile"].get("country", "IN"),
        "contacts": list(S.cfg["profile"].get("contacts") or []),
        "look": buddy.normalize_look(S.cfg.get("buddy_look")),
        "sound": bool(S.cfg.get("sound", True)),
        "voice": bool(S.cfg.get("voice", False)),
    }
    # One continuous Talk conversation, restored from this computer on every
    # visit instead of starting over with an empty session list.
    S.msgs = conversation.load()
    S.mood = "Calm"
    S.feeling = ""
    S.vent = ""
    S.hobbies = ""
    S.mood_log = []
    S.learner = {}
    S.recent = []
    S.quest = None
    S.quest_category = ""
    S.quest_index = 0
    S.quest_result = ""
    S.study = {"points": 0, "breaks": 0, "quizzes": 0}
    S.mood_result = ""
    S.weather = []
    S.rewrite_result = ""
    S.share_result = ""
    S.suggestion = None
    S.crisis = None
    S.crisis_alerted = False
    # The sentence the reader said was not them, so the guess is not asked again.
    S.read_off_for = ""
    S.pending_ask = ""
    S.ask_open = False
    S.buddy_clear_pet = False
    S.buddy_seen = None
    S.note = ""
    # The amber card and its "who can I call" follow-up.
    S.support_open = False
    S.support_seen = 0.0
    S.support_people = False
    S.breathe_open = False
    S.theme_preview = None
    S.sfx_queue = []
    S.say = ""
    S.say_key = ""
    S.say_force = False
    S.downloaded_model = ""
    S.diary_form = {"edit": "", "text": "", "mood": "", "nonce": 0}
    S.diary_search = ""
    S.diary_filter = "all"
    S.diary_flash = ""
    S.diary_delete = ""
    init_session(S)


init()
S = st.session_state
cfg = S.cfg


def app_url(**params) -> str:
    """A rail link that keeps this app session's token."""
    pairs = [(key, value) for key, value in params.items() if value not in (None, "")]
    if S.get("token"):
        pairs.append(("k", S.token))
    return "?" + "&".join(f"{key}={quote(str(value), safe='')}" for key, value in pairs)


def rerun_app() -> None:
    """Rerun every screen, not just the dialog or form that asked for it."""
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()


def go(view: str = "", screen: str = "app", panel: str = "") -> None:
    """Move to a screen and keep the address bar in step.

    A rail item is a plain link, so the address bar is what every rerun reads
    to find the current view. A button that only changed the session's view
    was quietly undone by the address bar it was still sitting on, so the
    button appeared to do nothing. Writing the same link here means the next
    rerun reads back exactly what was asked for.
    """
    S.screen = screen
    if view:
        S.view = view
    params = {"k": S.token} if S.get("token") else {}
    if screen == "settings":
        params["screen"] = "settings"
        if panel:
            params["panel"] = panel
    else:
        params["view"] = view or S.view
    if hasattr(st.query_params, "from_dict"):
        st.query_params.from_dict(params)
    else:
        st.query_params.clear()
        st.query_params.update(params)
    rerun_app()


# The rail is plain links, so the view lives in the URL. Keep it in step.
# "checkin" is the name this screen had before it became Moodscape; links in
# notes, screenshots or an old tab still open the right screen.
_VIEW_ALIASES = {"checkin": "moodscape"}
_params = st.query_params
_url_view = str(_params.get("view") or "")
_url_view = _VIEW_ALIASES.get(_url_view, _url_view)
_url_screen = str(_params.get("screen") or "")
if S.screen in ("app", "settings"):
    if _url_screen == "settings":
        S.screen = "settings"
    elif _url_view in dict(NAV):
        S.view = _url_view
        S.screen = "app"
_url_panel = str(_params.get("panel") or "")
if _url_panel:
    # settings_active() checks it against the known panels.
    S["settings-panel"] = _url_panel


def status() -> tuple[bool, str]:
    ready = providers.configured(cfg)
    if ready == providers.LOCAL:
        return (True, "Running on this computer") if local.available() else (False, "Lite mode")
    if ready:
        return True, f"{providers.label(ready)} cloud AI"
    return False, "Lite mode"


def text_scale() -> float:
    """The reader's text size, as a multiplier. Clamped to what still fits."""
    try:
        value = float(cfg.get("text_scale", 100))
    except (TypeError, ValueError):
        return 1.0
    return max(0.9, min(1.4, value / 100.0))


def palette() -> dict:
    return theme.palette(cfg.get("theme") or "Sunset", cfg.get("mode") or "dark", cfg.get("custom_themes") or {})


_SHELL_CACHE: dict[str, str] = {}
_BG_CACHE: dict[str, str] = {}


def shell_css() -> str:
    """The page stylesheet, kept in one file so every screen shares it."""
    if "css" not in _SHELL_CACHE:
        path = Path(__file__).resolve().parent / "static" / "shell.css"
        try:
            _SHELL_CACHE["css"] = path.read_text(encoding="utf-8")
        except OSError:
            _SHELL_CACHE["css"] = ""
    return _SHELL_CACHE["css"]


def background_art() -> str:
    """The imported picture, as a cached data URI under a readable scrim.

    The upload lives in the app's own folder, so the browser cannot fetch it
    like a file under apps/static. Shrinking it to a JPEG keeps the page quick,
    and the translucent wash over it keeps cards readable on any photo.
    """
    name = str(cfg.get("background") or "")
    if not name:
        return ""
    path = settings.APP_DIR / name
    try:
        stamp = path.stat()
    except OSError:
        return ""
    key = f"{path}:{stamp.st_mtime_ns}:{stamp.st_size}"
    if key in _BG_CACHE:
        return _BG_CACHE[key]
    try:
        import base64
        import io

        from PIL import Image

        image = Image.open(io.BytesIO(path.read_bytes())).convert("RGB")
        image.thumbnail((1800, 1800))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=82, optimize=True)
        payload = base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception:
        # No Pillow, or a file that is not a picture: the colour theme still works.
        return ""
    css = (
        '.stApp,[data-testid="stAppViewContainer"]{background-image:'
        "linear-gradient(180deg,color-mix(in srgb,var(--bg) 80%,transparent),"
        "color-mix(in srgb,var(--bg) 93%,transparent)),"
        f"url(data:image/jpeg;base64,{payload});"
        "background-size:cover,cover;background-position:center,center;"
        "background-repeat:no-repeat,no-repeat;background-attachment:fixed,fixed}"
    )
    _BG_CACHE.clear()
    _BG_CACHE[key] = css
    return css


def swatch_css() -> str:
    """Colour dots inside the Colour pills, using the same table the art uses."""
    order = [("auto", None)] + [(key, buddy.COLORS[key][1]) for key in buddy.COLORS]
    rules = []
    for prefix in ("buddy", "setup"):
        box = f'.st-key-{prefix}-color [role="radiogroup"]'
        rules.append(
            f'.st-key-{prefix}-color label[data-testid="stRadioOption"]'
            "{display:inline-flex!important;align-items:center;gap:.45rem}"
        )
        rules.append(
            f'.st-key-{prefix}-color label[data-testid="stRadioOption"]::before'
            '{content:"";width:13px;height:13px;border-radius:50%;flex:none;'
            "box-shadow:inset 0 0 0 1px rgba(0,0,0,.22)}"
        )
        for index, (key, hexes) in enumerate(order, start=1):
            fill = (
                "conic-gradient(from 210deg,#FFB347,#FF9FB2,#C9A7FF,#93C9FF,#8FE3C0,#FFB347)"
                if key == "auto"
                else hexes
            )
            rules.append(f"{box}>div:nth-child({index}) label::before{{background:{fill}}}")
    return "".join(rules)


def sky_css() -> str:
    """The chosen theme's scene, painted under the whole page.

    Every theme is a place rather than a recoloured rectangle: a low sun, light
    through a canopy, ribbons over a frozen sky. The layers come from
    `theme.scene`, are ordinary CSS gradients, and are drawn *under* the page
    colour with low alpha, so the measured text contrast never changes.

    A chosen background picture wins: the person picked it over the app's own
    sky, and two skies at once would only muddy both.
    """
    if cfg.get("background"):
        return ""
    pal = palette()
    tone = theme.resolve_mode(cfg.get("mode"))
    # A custom theme borrows the Sunset scene: it has no painter of its own, and
    # a warm sky is the least surprising default for colours someone chose.
    view = theme.scene(theme.scene_name(str(cfg.get("theme") or "Sunset")), pal, tone)
    tint = (
        f"linear-gradient(157deg,{pal['accent_soft']} 0%,transparent 52%,"
        f"{pal['accent_2_soft']} 132%)"
    )
    return f"""
/* ---- the sky ---------------------------------------------------------- */
/* The scene is a fixed background, so it stays put while the page scrolls and
   the cards travel over it like paper on a table. */
.stApp{{
  background-image:{view['image']}!important;
  background-size:{view['size']}!important;
  background-position:{view['position']}!important;
  background-attachment:fixed!important;
  --field:.10;
}}
/* A whisper of the scene's two colours over the top of each card: enough to
   tie the card to the sky, never enough to move the text contrast. */
.k-card,
[data-testid="stVerticalBlockBorderWrapper"]{{
  background-color:color-mix(in srgb,var(--surface) 91%,var(--bg));
  background-image:{tint};
}}
@media (prefers-reduced-motion:reduce){{
  .stApp::before,.stApp::after{{animation:none!important}}
}}
"""


def inject_css() -> None:
    pal = palette()
    variables = (
        ":root{"
        f"--bg:{pal['bg']};--bg2:{pal['panel']};--ink:{pal['ink']};--muted:{pal['muted']};--faint:{pal['faint']};"
        f"--line:{pal['line']};--amber:{pal['amber']};--accent:{pal['accent']};"
        f"--accent-deep:{pal['accent_deep']};--accent-light:{pal['accent_light']};--accent-ink:{pal['accent_ink']};"
        f"--accent-soft:{pal['accent_soft']};--accent-2:{pal['accent_2']};"
        f"--accent-2-soft:{pal['accent_2_soft']};--coral:{pal['coral']};--mint:{pal['mint']};"
        f"--good-ink:{pal['good_ink']};--warn-ink:{pal['warn_ink']};--bad-ink:{pal['bad_ink']};"
        f"--violet:{pal['violet']};--danger:{pal['danger']};--button-ink:{pal['button_ink']};"
        f"--surface:{pal['surface']};--surface-hi:{pal['surface_hi']};--surface-soft:{pal['surface_soft']};"
        f"--bubble:{pal['bubble']};--mine:{pal['mine']};--hairline:{pal['hairline']};--ring:{pal['ring']};"
        f"--sh-1:{pal['sh_1']};--sh-2:{pal['sh_2']};--sh-3:{pal['sh_3']};--glow:{pal['glow']};"
        f"--bg-hi:{pal['bg_hi']};--bg-lo:{pal['bg_lo']};--field:{pal['field']};"
        # The text-size setting multiplies the type steps in shell.css.
        f"--ts:{text_scale():.2f};"
        # native scrollbars, the textarea grip and the caret follow this, so it
        # has to match the mode actually being drawn, not the OS preference.
        f"--cs:{theme.resolve_mode(cfg.get('mode'))}}}"
    )
    st.markdown(f"<style>{variables}{shell_css()}{swatch_css()}{background_art()}{sky_css()}</style>", unsafe_allow_html=True)
    favicon = "data:image/svg+xml," + quote(buddy.LOGO, safe="")
    st.markdown(f'<link rel="icon" type="image/svg+xml" href="{favicon}">', unsafe_allow_html=True)


inject_css()


def logo(cls: str = "") -> str:
    return buddy.LOGO.replace('class="logo"', f'class="logo {esc(cls)}"')


# ---------------------------------------------------------------- buddy look
# A chat bubble needs an emoji or a shortcode, not an SVG. One glyph per drawing
# style keeps the chat and the buddy recognisably the same character.
STYLE_EMOJI = {"cartoon": "🙂", "blocky": "🧑", "realistic": "🧑‍🎨"}


def buddy_name() -> str:
    return S.cfg.get("buddy_name") or "Buddy"


def buddy_look() -> dict:
    return buddy.normalize_look(S.cfg.get("buddy_look"))


def buddy_avatar(expression: str = "happy", klass: str = "", look: dict | None = None) -> str:
    chosen = look if look is not None else buddy_look()
    return buddy.svg(
        expression,
        features.level(S.study["points"]),
        buddy.accessory(S.study["points"]),
        klass,
        buddy.resolve_look(chosen, palette()["accent"]),
    )


def look_choices(key: str) -> list[str]:
    """The fixed values a look field accepts; colour starts with auto."""
    values = list(buddy.LOOK_OPTIONS[key])
    return (["auto"] + values) if key == "color" else values


def avatar_state(prefix: str, seed: dict | None) -> dict:
    """Read (and quietly repair) the avatar choices held in this session."""
    base = buddy.normalize_look(seed)
    for key in buddy.LOOK_OPTIONS:
        skey = f"{prefix}-{key}"
        if st.session_state.get(skey) not in look_choices(key):
            st.session_state[skey] = base[key] if base[key] in look_choices(key) else look_choices(key)[0]
    return {key: st.session_state[f"{prefix}-{key}"] for key in buddy.LOOK_KEYS}


def avatar_preview(prefix: str, seed: dict | None, label: str | None = None) -> dict:
    look = avatar_state(prefix, seed)
    st.markdown(
        f'<div class="k-avatar">{buddy_avatar("happy", "avatar-svg", look)}'
        f"<span>{esc(label if label is not None else buddy_name())}</span></div>",
        unsafe_allow_html=True,
    )
    return look


def shuffle_look(prefix: str) -> None:
    """Pick a random, always valid look. Runs as a click callback, before widgets exist."""
    import random

    for key in buddy.LOOK_OPTIONS:
        st.session_state[f"{prefix}-{key}"] = random.choice(look_choices(key))


def avatar_controls(prefix: str, seed: dict | None) -> dict:
    """The lantern's controls: one light, one pattern, one face, two worn things."""
    avatar_state(prefix, seed)
    colours = {"auto": "Auto (matches the theme)"}
    colours.update({key: buddy.COLORS[key][0] for key in buddy.COLORS})
    left, right = st.columns(2)
    with left:
        st.radio(
            "Style",
            list(buddy.STYLES),
            key=f"{prefix}-style",
            horizontal=True,
            format_func=lambda key: buddy.STYLES[key],
            help="Cartoon is soft, Blocky is square and Minecraft-like, Realistic has a metal frame.",
        )
        st.selectbox(
            "Light colour",
            look_choices("color"),
            key=f"{prefix}-color",
            format_func=lambda key: colours[key],
            help="The glass, the brass and the highlight all come from this one choice.",
        )
        st.radio(
            "Glass pattern",
            list(buddy.PATTERNS),
            key=f"{prefix}-pattern",
            horizontal=True,
            format_func=lambda key: buddy.PATTERNS[key],
            help="Marks inside the glass. It is the clothes editor, for a lantern.",
        )
    with right:
        st.radio(
            "Eyes",
            list(buddy.EYES),
            key=f"{prefix}-eyes",
            horizontal=True,
            format_func=lambda key: buddy.EYES[key],
        )
        st.radio(
            "Mouth",
            list(buddy.MOUTHS),
            key=f"{prefix}-mouth",
            horizontal=True,
            format_func=lambda key: buddy.MOUTHS[key],
        )
        st.selectbox(
            "Headwear",
            list(buddy.HEADWEAR),
            key=f"{prefix}-topper",
            format_func=lambda key: buddy.HEADWEAR[key],
        )
        st.selectbox(
            "Accessory",
            list(buddy.ACCESSORIES),
            key=f"{prefix}-accessory",
            format_func=lambda key: buddy.ACCESSORIES[key],
        )
    st.button("Surprise me", key=f"{prefix}-shuffle", on_click=shuffle_look, args=(prefix,))
    st.caption(
        "Your buddy is drawn in the app from a fixed, friendly list: three styles, ten glass colours, "
        "four patterns, a face and two worn things. No uploaded pictures, and nothing that is not made "
        "for young people."
    )
    return avatar_state(prefix, seed)


def buddy_card(message: str, expression: str = "happy") -> str:
    return (
        f'<div class="k-buddy"><div>{buddy_avatar(expression)}</div><div class="k-bubble">'
        f"<b>{esc(buddy_name())}</b><p>{esc(message)}</p></div></div>"
    )


def ping() -> None:
    st.markdown(
        '<div class="confirm-anim" aria-hidden="true"><svg viewBox="0 0 60 60">'
        '<circle class="ring" cx="30" cy="30" r="20"/><path class="tick" d="M20 31l7 7 14-16"/></svg></div>',
        unsafe_allow_html=True,
    )


@st.dialog("Can we bring in a person?")
def support_card() -> None:
    """The amber pop-up: offered, never imposed, with a breath and real numbers.

    Amber means someone is having a hard time, not that they are in danger. So
    this is a question with an easy way out, not a warning. Every option is a
    real thing they can do in the next five minutes.
    """
    st.markdown(
        "**That sounded heavier than a bad afternoon.** I am a small program on a laptop, "
        "and some things deserve a person who can put a hand on your shoulder."
    )
    st.markdown(
        '<p class="k-crisis-step"><b>First, one slow breath with me</b></p>'
        f"{breathing_html()}",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p class="k-crisis-step"><b>Then, anyone on this list</b></p>'
        f"{contact_rows(cfg.get('profile') or {})}",
        unsafe_allow_html=True,
    )
    helpline = safety.helplines(cfg["profile"].get("country", "IN"))
    first = helpline["lines"][0]
    st.markdown(
        f'<p class="k-fine">Free and used to exactly this: <b>{esc(first["num"])}</b> · '
        f'{esc(first["label"])}. Emergency: {esc(helpline["emergency"])}.</p>',
        unsafe_allow_html=True,
    )
    if st.button("Tell me a person I can talk to", type="primary", use_container_width=True):
        S.support_open = False
        open_dialog("support_people")
        st.rerun()
    if st.button("I'm okay for now", use_container_width=True):
        S.support_open = False
        S.support_seen = time.time()
        st.rerun()


@st.dialog("People you can talk to")
def people_dialog() -> None:
    """The list behind "tell me a person": contacts first, then real services."""
    st.markdown(
        "**Start with someone who already knows you.** A parent, an aunt, a coach, a friend's mum. "
        "You do not need a speech; \"can I talk to you for a minute?\" is enough."
    )
    st.markdown(contact_rows(cfg.get("profile") or {}), unsafe_allow_html=True)
    country = cfg["profile"].get("country", "IN")
    place = safety.LINES.get(country, safety.LINES["XX"])["name"]
    links = "".join(
        f'<a href="{esc(item["url"])}" target="_blank" rel="noopener">'
        f'<b>{esc(item["name"])}</b><small>{esc(item["who"])}</small></a>'
        for item in safety.counselling(country)
    )
    st.markdown(
        f'<p class="k-crisis-step"><b>Free services checked for {esc(place)}</b></p>'
        f'<div class="k-people">{links}</div>',
        unsafe_allow_html=True,
    )
    if st.button("Back to what I was doing", type="primary", use_container_width=True):
        S.support_people = False
        S.support_seen = time.time()
        st.rerun()


@st.dialog("Let's breathe for a moment")
def breathe_card() -> None:
    """A fourteen-second pause, available on demand and never scored."""
    st.markdown(
        "**Nothing to fix in here.** Follow the circle if it helps, or let your eyes rest on it. "
        "Fourteen seconds, then back to whatever you were doing."
    )
    st.markdown(breathing_html(), unsafe_allow_html=True)
    if st.button("Done", type="primary", use_container_width=True):
        S.breathe_open = False
        pet_say("breathing", "One breath done. Whatever you were doing can wait.")
        st.rerun()



def offer_support(level: str) -> None:
    """Open the gentle card when a message reads as distressed (amber)."""
    if level != "amber" or S.get("crisis"):
        return
    last = float(S.get("support_seen") or 0)
    # Once every ten minutes at most: a pop-up that reappears after every
    # sentence stops being care and starts being noise. The clock starts at the
    # offer rather than at the dismissal, so closing it early cannot make it
    # come back on the next message.
    if time.time() - last < 600:
        return
    S.support_seen = time.time()
    open_dialog("support_open")
    sound("worry")
    ask_voice("Can we bring in a person? There is someone you can call.", "support-offer")


def open_dialog(flag: str) -> None:
    """Ask for a dialog, even one that was closed with its own × before."""
    S[flag] = True
    S[f"{flag}_drawn"] = False


def one_shot_dialog(flag: str, draw) -> None:  # noqa: ANN001 - a Streamlit dialog
    """Draw a dialog once, and notice when it was closed without a button.

    Streamlit has no callback for the dialog's own close control, and closing
    it does not rerun the page — so the flag would stay set and the dialog would
    reappear the next time anything else reruns. The flag is therefore cleared
    on the next rerun after it was drawn, which can only happen once the dialog
    is gone from the screen.
    """
    drawn = f"{flag}_drawn"
    if not S.get(flag):
        return
    if S.get(drawn):
        S[flag] = False
        return
    draw()
    S[drawn] = True


def breathing_html() -> str:
    """A fourteen-second breathing circle, in plain HTML and CSS."""
    return (
        '<div class="k-breath" role="img" '
        'aria-label="A slow breathing circle. Breathe in for four, hold for four, out for six.">'
        '<span class="ring" aria-hidden="true"></span><span class="ring r2" aria-hidden="true"></span>'
        '<span class="cue in" aria-hidden="true">Breathe in…</span>'
        '<span class="cue hold" aria-hidden="true">Hold</span>'
        '<span class="cue out" aria-hidden="true">Out slowly…</span>'
        "</div>"
        '<p class="k-breathe-steps">Breathe in for 4 · hold for 4 · out for 6. '
        "Repeat three times, or stop whenever you like.</p>"
    )


def contact_rows(profile: dict, compact: bool = False) -> str:
    """The saved emergency contacts as tel: links, or a gentle prompt to add one."""
    people = safety.contacts(profile)
    if not people:
        return (
            '<span class="add">No contacts saved yet. Add your mum, dad or a trusted adult in '
            "Settings → You, so they are one tap away when you need them.</span>"
        )
    rows = "".join(
        f'<a href="{esc(safety.tel(person["phone"]))}">'
        f'<span aria-hidden="true">📞</span>'
        f'<span class="who"><b>{esc(person["role"])}</b><small>{esc(person["phone"])}</small></span>'
        '<span class="go">Call</span></a>'
        for person in people
    )
    note = "" if compact else (
        '<p class="k-fine">Saved on this computer only, and never sent anywhere. '
        "Kindora cannot see whether the call connects.</p>"
    )
    return f'<div class="k-contacts">{rows}</div>{note}'


def show_crisis(data: dict) -> None:
    """The screen for a red message. Calm first, numbers second.

    Written to be readable by a frightened 14-year-old and by the parent who
    finds it open on the laptop: no red blocks, no sirens, no "you are at risk"
    banner. Just a warm sentence, the people they already know, then the free
    services and the emergency line.

    One sound does play, once, when the screen first appears: a three-note
    doorbell, chosen to carry through a wall and bring someone in the house,
    while still being a sound a person can sit inside. It never repeats, and it
    stops with the screen.
    """
    if not S.get("crisis_alerted"):
        S.crisis_alerted = True
        sound("alarm")
    lines = "".join(
        f'<li><span class="num">{esc(line["num"])}</span><span class="who">{esc(line["label"])}</span></li>'
        for line in data["helplines"]["lines"]
    )
    st.markdown(
        '<div class="k-crisis">'
        '<p class="k-crisis-kicker">You did the hard part by saying it out loud.</p>'
        "<h2>Let\'s get you a person, not a screen.</h2>"
        "<p>Nothing you wrote is wrong, and nothing about it is a punishment. You deserve someone "
        "who can sit with you while this is heavy.</p>"
        '<p class="k-crisis-step"><b>1 · Someone you already know</b></p>'
        f"{contact_rows(data['profile'], compact=True)}"
        '<p class="k-crisis-step"><b>2 · Free, trained, and used to this</b></p>'
        f'<ul class="k-lines">{lines}</ul>'
        f'<div class="k-people">{"".join(data.get("people") or [])}</div>'
        '<p class="k-crisis-step"><b>3 · If you might act on this tonight</b></p>'
        f'<p class="k-crisis-now">Call {esc(data["helplines"]["emergency"])} now, or ask someone in the '
        "same room to stay with you. You are not being dramatic, and this is not a burden to anyone.</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="k-support-breathe"><h3>While you wait for someone</h3>'
        f"{breathing_html()}</div>",
        unsafe_allow_html=True,
    )
    col_a, col_b = st.columns(2)
    if col_a.button("I'm safe, take me back", key="crisis-back", use_container_width=True):
        S.crisis = None
        S.crisis_alerted = False
        st.rerun()
    if col_b.button("Talk to someone I trust", key="crisis-support", use_container_width=True):
        open_dialog("support_open")
        st.rerun()


def crisis_data() -> dict:
    country = cfg["profile"].get("country", "IN")
    people = [
        f'<a href="{esc(item["url"])}" target="_blank" rel="noopener">'
        f'<b>{esc(item["name"])}</b><small>{esc(item["who"])}</small></a>'
        for item in safety.counselling(country)[:3]
    ]
    return {
        "helplines": safety.helplines(country),
        "minor": persona.is_minor(cfg["profile"].get("age", profile_age())),
        "people": people,
        "profile": dict(cfg.get("profile") or {}),
    }


def profile_age() -> int:
    """The profile age, through the birthday, never below the app's floor."""
    return persona.age_of(cfg.get("profile") or {})


# ---------------------------------------------------------------- welcome
def screen_welcome() -> None:
    # The first screen introduces Kindora itself, with the app's own mark, so
    # there is no buddy to meet yet. The buddy appears once setup reaches it.
    # The key lets the page arrive in stages: mark, then words, then the button.
    with st.container(key="kwelcome-" + str(S.get("welcome_n") or 0)):
        st.markdown(stars_html(30), unsafe_allow_html=True)
        st.markdown(
            f'<div class="k-hero k-solo">{logo()}<h1>Hi, I\'m Kindora.</h1>'
            '<p class="k-lead">A quiet place to talk, study, and reset.<br>No judging. Nobody watching.</p></div>',
            unsafe_allow_html=True,
        )
        left, mid, right = st.columns([3, 2, 3])
        with mid:
            if st.button("Get started", type="primary", use_container_width=True):
                S.screen = "setup"
                S.step = 0
                st.query_params.clear()
                st.rerun()
        st.markdown(
            '<p class="k-fine" style="text-align:center">Everything runs on this computer. Nothing is sent anywhere.</p>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------- setup
def dots(index: int, count: int = 6) -> None:
    marks = "".join(f'<i class="{"on" if k <= index else ""}"></i>' for k in range(count))
    st.markdown(f'<div class="k-dots">{marks}</div>', unsafe_allow_html=True)


def nav_row(index: int, next_label: str = "Continue") -> bool:
    # One button under the other, in the middle of the column, so the pair
    # stays centred under the centred text on every screen width. The wrapper
    # key is what lets the buttons arrive last in the setup reveal.
    with st.container(key="kstep-go"):
        _, mid, _ = st.columns([1, 1.7, 1], gap="small")
        with mid:
            go = st.button(next_label, key=f"next-{index}", type="primary", use_container_width=True)
            if st.button("Back", key=f"back-{index}", disabled=index == 0, use_container_width=True):
                S.step = max(0, index - 1)
                st.rerun()
    return go


MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def birthday_parts(value, fallback_age: int = 14) -> tuple[int, int, int]:
    """A saved birthday, or one that gives the old saved age.

    Reading a birthday is the only place the age comes from, so there is no
    second control to keep in step with it and nothing can drift out of date.
    """
    parts = persona.parse_birthday(value)
    if parts:
        return parts
    year, month, day = persona.parse_birthday(persona.birthday_for_age(fallback_age)) or (2012, 1, 1)
    return year, month, day


def birthday_field(value: str, fallback_age: int, key: str) -> tuple[int, str]:
    """Three dropdowns for the birthday. Returns (age today, saved birthday).

    Dropdowns rather than a calendar: a school laptop, a trackpad and a small
    window make a month-by-month date picker a chore, and typing a date has no
    fixed format. Three lists are readable at a glance at any age.

    The year list stops at the youngest age Kindora is written for, so a
    birthday that would make someone 12 cannot be chosen at all. The day list
    still catches the last edge case (a birthday later in the year), and the
    age is then held at the floor instead of going below it.
    """
    today = datetime.now().date()
    year, month, day = birthday_parts(value, fallback_age)
    day_key, month_key, year_key = f"{key}-day", f"{key}-month", f"{key}-year"

    lowest_year, highest_year = today.year - 100, today.year - persona.MIN_AGE
    year = min(max(year, lowest_year), highest_year)

    st.session_state.setdefault(month_key, MONTHS[month - 1])
    if st.session_state[month_key] not in MONTHS:
        st.session_state[month_key] = MONTHS[month - 1]
    chosen_month = MONTHS.index(st.session_state[month_key]) + 1

    st.session_state.setdefault(year_key, year)
    if not (lowest_year <= int(st.session_state[year_key]) <= highest_year):
        st.session_state[year_key] = year
    chosen_year = int(st.session_state[year_key])

    # A day cannot be offered for a month that never has it, so the list is
    # rebuilt whenever the month or the year changes.
    limit = persona.days_in_month(chosen_year, chosen_month)
    st.session_state.setdefault(day_key, min(day, limit))
    if int(st.session_state[day_key]) > limit:
        st.session_state[day_key] = limit

    day_col, month_col, year_col = st.columns([1, 2, 1.2], gap="small")
    with day_col:
        chosen_day = st.selectbox("Day", list(range(1, limit + 1)), key=day_key)
    with month_col:
        st.selectbox("Month", MONTHS, key=month_key)
    with year_col:
        st.selectbox(
            "Year",
            list(range(highest_year, lowest_year - 1, -1)),
            key=year_key,
            format_func=lambda number: str(number),
        )

    birthday = f"{int(st.session_state[year_key]):04d}-{MONTHS.index(st.session_state[month_key]) + 1:02d}-{int(chosen_day):02d}"
    counted = persona.age_from_birthday(birthday, today)
    age = counted if counted is not None else persona.MIN_AGE
    return age, birthday


def contacts_form(prefix: str, saved: list[dict]) -> list[dict]:
    """Three rows for the people a student would actually call.

    A helpline is for the worst night; mum is for Tuesday. Numbers are cleaned
    to something dialable before they are stored, so a stray paste cannot turn
    into a broken link, and an empty row is simply dropped.
    """
    rows = list(saved or [])[:4]
    while len(rows) < 3:
        rows.append({"role": "", "phone": ""})
    roles = list(safety.CONTACT_ROLES)
    out: list[dict] = []
    for index in range(min(3, len(rows))):
        row = rows[index]
        default_role = row.get("role") if row.get("role") in roles else roles[min(index, 2)]
        role_key, phone_key = f"{prefix}-role-{index}", f"{prefix}-phone-{index}"
        st.session_state.setdefault(role_key, default_role)
        if st.session_state[role_key] not in roles:
            st.session_state[role_key] = default_role
        phone_col, role_col = st.columns([2, 1] if text_scale() < 1.2 else [1.5, 1], gap="small")
        with role_col:
            role = st.selectbox("Who", roles, key=role_key, label_visibility="collapsed")
        with phone_col:
            phone = st.text_input(
                f"{role} number",
                value=row.get("phone") or "",
                key=phone_key,
                max_chars=24,
                # The role is already named by the picker beside this field, so
                # repeating it as a placeholder only pushed the hint out of the
                # box once the reader turned the text size up.
                placeholder="Digits, + or -",
                label_visibility="collapsed",
            )
        clean = safety.clean_phone(phone)
        if phone.strip() and not clean:
            st.markdown(
                f'<p class="k-fine">"{esc(phone.strip()[:24])}" does not look like a phone number. '
                "Digits, spaces, + and - only.</p>",
                unsafe_allow_html=True,
            )
        if clean:
            out.append({"role": safety.clean_role(role), "phone": clean})
    st.markdown(
        '<p class="k-fine">Optional, and saved only on this computer. They appear one tap away when '
        "a conversation gets heavy, and Kindora never calls or messages anyone itself.</p>",
        unsafe_allow_html=True,
    )
    return out


def setup_lock_step() -> None:
    """Ask how Kindora should be opened on this computer."""
    bio_kind = biometrics.kind()
    bio_ready = bio_kind not in ("", "none")
    st.markdown(
        '<p class="k-lead">Choose how to unlock Kindora. The diary asks again if you have not opened it '
        "in the first five minutes.</p>",
        unsafe_allow_html=True,
    )
    # A problem with the codes belongs beside the fields, above them, not after
    # the buttons at the bottom of the page.
    lock_error = st.session_state.pop("setup-lock-error", "")
    if lock_error:
        st.error(lock_error)
    with st.container(border=True, key="kcard-setup-lock"):
        st.markdown("**Password**")
        use_password = st.checkbox("Use a password", value=True, key="setup-lock-password")
        password = confirm = ""
        if use_password:
            password = st.text_input("Password", type="password", key="setup-lock-pw", max_chars=lock.MAX_LENGTH)
            confirm = st.text_input("Repeat the password", type="password", key="setup-lock-pw2", max_chars=lock.MAX_LENGTH)

        st.markdown("**PIN**")
        use_pin = st.checkbox("Use a PIN", value=False, key="setup-lock-pin")
        pin = pin_confirm = ""
        if use_pin:
            pin = st.text_input("PIN (4 to 8 digits)", type="password", key="setup-lock-pin-value", max_chars=lock.PIN_MAX)
            pin_confirm = st.text_input(
                "Repeat the PIN", type="password", key="setup-lock-pin-confirm", max_chars=lock.PIN_MAX
            )

        st.markdown("**Face or fingerprint**")
        face = st.checkbox(
            "Face unlock",
            value=False,
            disabled=not bio_ready,
            key="setup-lock-face",
            help="Uses Face ID or Optic ID when this computer has it. macOS does the check; Kindora only hears yes or no.",
        )
        finger = st.checkbox(
            "Fingerprint unlock",
            value=False,
            disabled=not bio_ready,
            key="setup-lock-finger",
            help="Uses Touch ID when this computer has it. macOS does the check; Kindora only hears yes or no.",
        )
        st.markdown(
            f'<p class="k-fine">{esc(bio_kind + " is available on this computer." if bio_ready else "This computer has no face or fingerprint sensor. A password or PIN still keeps the app private.")}</p>',
            unsafe_allow_html=True,
        )
        if (face or finger) and not (use_password or use_pin):
            st.caption("Pick a password or PIN too, so there is always a way back in.")

    _, mid, _ = st.columns([1, 1.7, 1], gap="small")
    with mid:
        go = st.button("Save and continue", key="next-4", type="primary", use_container_width=True)
        if st.button("Back", key="back-4", use_container_width=True):
            S.step = 3
            st.rerun()
        skip = st.button("Skip for now", key="setup-lock-skip", use_container_width=True)

    if skip:
        lock.clear_code(lock.APP)
        S.unlocked = True
        S.step = 5
        st.rerun()

    if go:
        try:
            if use_password:
                if len(password.strip()) < lock.MIN_LENGTH:
                    raise lock.CodeError(f"A password needs at least {lock.MIN_LENGTH} characters.")
                if password != confirm:
                    raise lock.CodeError("The two passwords do not match.")
            if use_pin:
                if not pin.strip().isdigit():
                    raise lock.CodeError("A PIN can only use numbers.")
                if not (lock.PIN_MIN <= len(pin.strip()) <= lock.PIN_MAX):
                    raise lock.CodeError(f"A PIN needs {lock.PIN_MIN} to {lock.PIN_MAX} digits.")
                if pin != pin_confirm:
                    raise lock.CodeError("The two PINs do not match.")
            if (face or finger) and not (use_password or use_pin):
                raise lock.CodeError("Add a password or PIN as a backup for face or fingerprint unlock.")
        except lock.CodeError as exc:
            st.session_state["setup-lock-error"] = str(exc)
            st.rerun()

        if use_password:
            lock.set_password(lock.APP, password)
        else:
            lock.clear_password(lock.APP)
        if use_pin:
            lock.set_pin(lock.APP, pin)
        else:
            lock.clear_pin(lock.APP)
        chosen = []
        if use_password:
            chosen.append("password")
        if use_pin:
            chosen.append("pin")
        if face:
            chosen.append("face")
        if finger:
            chosen.append("fingerprint")
        lock.set_methods(lock.APP, chosen)
        if chosen:
            start_app_session(S.session)
            S.unlocked = True
        else:
            lock.clear_code(lock.APP)
            S.unlocked = True
        S.step = 5
        st.rerun()


def screen_setup() -> None:
    # A new key per step, so each step arrives as its own blank page rather
    # than inheriting the last one's animation state.
    with st.container(key=f"kstep-{S.step}"):
        # The sky is drawn first so it sits behind every piece of the step, and
        # it is rebuilt per step: the stars keep their places, the page keeps
        # its arrival.
        st.markdown(stars_html(26), unsafe_allow_html=True)
        setup_step_body()

def setup_step_body() -> None:
    step = S.step
    draft = S.draft
    titles = [
        "Meet your AI buddy",
        "How old are you?",
        "How do you like people to talk to you?",
        "Where are you?",
        "How should Kindora open?",
        "Let me wake up",
    ]
    # The buddy step draws the buddy itself, so every other step carries the
    # Kindora mark instead.
    if step > 0:
        st.markdown(f'<div class="k-step-mark">{logo()}</div>', unsafe_allow_html=True)
    st.markdown(f'<p class="k-fine">Step {step + 1} of 6</p>', unsafe_allow_html=True)
    dots(step, len(titles))
    st.markdown(f'<p class="k-step-title">{esc(titles[step])}</p>', unsafe_allow_html=True)

    if step == 0:
        preview_col, form_col = st.columns([1, 1.8], gap="large")
        with preview_col:
            avatar_preview("setup", draft.get("look"), label=draft["buddy_name"] or "Buddy")
        with form_col:
            draft["name"] = st.text_input(
                "What should I call you?",
                value=draft["name"],
                max_chars=24,
                placeholder="Leave it empty and I'll call you Guest",
            )
            draft["buddy_name"] = st.text_input("Name your AI buddy", value=draft["buddy_name"], max_chars=16, placeholder="Buddy")
            st.markdown(
                '<p class="k-fine">A nickname is safest: never a real full name, school or address. '
                "No name is fine too: you will be Guest. Your buddy floats beside you and can chat with you, "
                "and both names can change in Settings.</p>",
                unsafe_allow_html=True,
            )
            voice_col, test_col = st.columns([2, 1])
            with voice_col:
                draft["voice"] = st.checkbox(
                    "Let my buddy read its replies aloud",
                    value=bool(draft.get("voice")),
                    key="setup-voice",
                    help="Uses the voice already on this computer. Off by default, and always one click away "
                    "in Settings.",
                )
            with test_col:
                if st.button("Hear it", key="setup-hear", use_container_width=True):
                    ask_voice(
                        f"Hi, I'm {draft['buddy_name'] or 'Buddy'}. I'll keep you company.",
                        f"setup-{time.time()}",
                        force=True,
                    )
            draft["sound"] = st.checkbox(
                "Soft sound effects", value=bool(draft.get("sound")), key="setup-sound"
            )
        with st.expander("Choose a look for your buddy", expanded=False):
            draft["look"] = avatar_controls("setup", draft.get("look"))
        if nav_row(0):
            draft["look"] = avatar_state("setup", draft.get("look"))
            draft["buddy_name"] = buddy.clean_name(draft["buddy_name"])
            S.step = 1
            st.rerun()

    elif step == 1:
        st.markdown(
            '<p class="k-fine k-center"><b>When were you born?</b> Your age comes from this, so it is right '
            "on your birthday too.</p>",
            unsafe_allow_html=True,
        )
        draft["age"], draft["birthday"] = birthday_field(
            draft.get("birthday", ""), int(draft["age"]), "setup-birthday"
        )
        band = persona.BANDS[persona.band_for(draft["age"])]
        st.markdown(
            f'<div class="age-num">{draft["age"]}</div>'
            f'<div class="age-band">{esc(band["label"])}</div>'
            f'<p class="age-blurb">{esc(BAND_BLURB[persona.band_for(draft["age"])])}</p>'
            f'<p class="k-fine k-center">Born {esc(persona.birthday_label(draft["birthday"]))}</p>',
            unsafe_allow_html=True,
        )
        if persona.age_from_birthday(draft["birthday"]) is None:
            st.markdown(
                f'<p class="callout">Kindora is written for ages {persona.MIN_AGE} and up, so I will treat you as '
                f"{persona.MIN_AGE}. If you are younger and you feel low, a parent, teacher or school counsellor "
                "is the right person to tell.</p>",
                unsafe_allow_html=True,
            )
        elif draft["age"] < 18:
            st.markdown(
                '<p class="k-fine">If it ever gets really heavy, I will always point you to a trusted adult first.</p>',
                unsafe_allow_html=True,
            )
        st.markdown(
            '<p class="k-fine">I use your age only to choose my words and the right helplines. '
            "The birthday stays on this computer.</p>",
            unsafe_allow_html=True,
        )
        if nav_row(1):
            S.step = 2
            st.rerun()

    elif step == 2:
        labels = {key: f'{data["label"]} — {data["blurb"]}' for key, data in persona.TONES.items()}
        draft["tone"] = st.radio(
            "Tone",
            list(persona.TONES),
            index=list(persona.TONES).index(draft["tone"]),
            format_func=lambda key: labels[key],
        )
        if nav_row(2):
            S.step = 3
            st.rerun()

    elif step == 3:
        st.markdown(
            '<p class="k-lead">Two things, so help is close by: where you are, and who you would '
            "actually ring.</p>",
            unsafe_allow_html=True,
        )
        names = list(safety.LINES)
        draft["country"] = st.selectbox(
            "Country",
            names,
            index=names.index(draft["country"]) if draft["country"] in names else 0,
            format_func=lambda code: safety.LINES[code]["name"],
        )
        data = safety.helplines(draft["country"])
        first = data["lines"][0]
        text = "In an emergency: " + data["emergency"]
        if first["num"] != "findahelpline.com":
            text += f"  ·  {first['num']} ({first['label'].split('·')[0].strip()})"
        st.markdown(f'<p class="callout">{esc(text)}</p>', unsafe_allow_html=True)
        st.markdown(
            '<p class="k-fine k-left">I use this only to show the right helpline numbers if you ever need them.</p>',
            unsafe_allow_html=True,
        )
        st.markdown('<p class="k-crisis-step"><b>People you can call</b></p>', unsafe_allow_html=True)
        draft["contacts"] = contacts_form("setup-contact", draft.get("contacts") or [])
        if nav_row(3):
            S.step = 4
            st.rerun()

    elif step == 4:
        setup_lock_step()

    else:
        screen_brain()


AI_MODES = {
    "cloud": "Cloud AI · paste a key once, answers in a second",
    "local": "On this computer · download once, nothing leaves it",
    "lite": "Lite mode · no key, no download, built-in replies",
}


def screen_brain() -> None:
    """Where the buddy's words come from. Set here once, changeable in Settings."""
    specs = models.system_specs()
    advice = models.recommend(specs)
    st.markdown(
        '<p class="k-lead">Last step: choose how your buddy thinks. Any of these works, and lite mode still '
        "gives real, written-by-hand replies.</p>",
        unsafe_allow_html=True,
    )
    for key in ("setup-ai-mode", "setup-ai-provider", "setup-ai-key", "setup-ai-model", "setup-ai-project"):
        st.session_state.setdefault(
            key,
            {
                "setup-ai-mode": "local" if models.chosen(S.cfg) else "cloud",
                "setup-ai-provider": "gemini",
                "setup-ai-key": "",
                "setup-ai-project": "",
                "setup-ai-model": "",
            }[key],
        )
    mode = st.radio(
        "How should your buddy think?",
        list(AI_MODES),
        key="setup-ai-mode",
        format_func=lambda key: AI_MODES[key],
    )

    ai: dict = {}
    ready = False
    if mode == "cloud":
        def forget_key() -> None:
            """A key typed for one provider must not follow you to another."""
            st.session_state["setup-ai-key"] = ""
            st.session_state["setup-ai-project"] = ""
            st.session_state["setup-ai-model"] = ""

        provider = st.selectbox(
            "Provider",
            providers.PROVIDER_ORDER[:-1],
            key="setup-ai-provider",
            format_func=providers.label,
            on_change=forget_key,
        )
        info = providers.PROVIDERS[provider]
        if provider == "vertex":
            project = st.text_input(
                "Google Cloud project id",
                key="setup-ai-project",
                help=f"Needed: {info['key_hint']}",
            ).strip()
            st.markdown(
                f'<p class="k-fine">Also sign in once on this computer: <code>gcloud auth application-default login</code>. '
                f'<a href="{esc(info["key_hint"])}" target="_blank" rel="noopener">Open Google Cloud</a></p>',
                unsafe_allow_html=True,
            )
            ready = bool(project)
        else:
            typed = st.text_input(
                f"{info['label']} API key",
                key="setup-ai-key",
                type="password",
                placeholder="Paste your key, or skip and use lite mode",
                help=f"Get one here: {info['key_hint']}",
            ).strip()
            st.markdown(
                f'<p class="k-fine">Where to get a key: '
                f'<a href="{esc(info["key_hint"])}" target="_blank" rel="noopener">{esc(info["key_hint"])}</a>. '
                "It is saved on this computer only.</p>",
                unsafe_allow_html=True,
            )
            ready = bool(typed)
        model_ids = [m[0] for m in info["models"]]
        if st.session_state.get("setup-ai-model") not in model_ids:
            st.session_state["setup-ai-model"] = model_ids[0]
        model = st.selectbox(
            "Model",
            model_ids,
            key="setup-ai-model",
            format_func=lambda mid: dict(info["models"]).get(mid, mid),
        )
        if provider == "vertex":
            ai = {"provider": "vertex", "vertex_project": project, "vertex_model": model}
        else:
            ai = {"provider": provider, info["key_field"]: typed, info["model_field"]: model}
        st.markdown(
            '<p class="k-fine">Your messages go to this provider while you chat. The conversation is saved '
            "on this computer only, and every reply is still checked in Python before you see it.</p>",
            unsafe_allow_html=True,
        )
    elif mode == "local":
        st.markdown(
            f'<p class="k-fine">This computer: {specs["mem_gb"]} GB memory, {specs["cores"]} CPU cores. '
            f"{esc(advice['reason'])}</p>",
            unsafe_allow_html=True,
        )
        pick = st.selectbox(
            "Choose a model",
            models.ORDER,
            index=models.ORDER.index(advice["id"]),
            format_func=lambda mid: model_label(mid, advice["id"]),
            key="setup-local-pick",
        )
        entry = models.CATALOG[pick]
        if models.is_installed(entry):
            st.success(f"{entry['name']} is already on this computer.")
            ready = True
            ai = {"provider": "local", "local_model": pick}
        else:
            st.markdown(
                '<p class="k-fine">Bigger models give better answers, and need more memory. '
                "You can download one later in Settings.</p>",
                unsafe_allow_html=True,
            )
            if st.button(f"Download {entry['name']}", key="setup-download", type="secondary"):
                run_download(entry)
    else:
        st.markdown(
            '<p class="k-fine">Lite mode uses Kindora\'s own written replies, the safety checks and every '
            "offline feature. No internet, no key, nothing to install. You can add a provider any time in Settings.</p>",
            unsafe_allow_html=True,
        )
        ready = True

    col_a, col_b = st.columns([1, 1])
    if col_a.button("Wake up my buddy", type="primary", use_container_width=True):
        finish_setup(ai=ai)
        st.rerun()
    if col_b.button("Skip for now", key="setup-ai-skip", use_container_width=True):
        finish_setup()
        st.rerun()
    if st.button("Back", key="brain-back"):
        S.step = 4
        st.rerun()
    if mode == "cloud" and not ready:
        st.markdown(
            '<p class="k-fine">No key pasted, so Kindora starts in lite mode. Nothing is broken: '
            "every screen still works.</p>",
            unsafe_allow_html=True,
        )


def model_label(model_id: str, recommended: str) -> str:
    entry = models.CATALOG[model_id]
    size = f"{entry['size_mb'] / 1000:.1f} GB" if entry["size_mb"] >= 1000 else f"{entry['size_mb']} MB"
    extra = " · Recommended" if model_id == recommended else ""
    have = " · downloaded" if models.is_installed(entry) else ""
    return f"{entry['name']} · {size} · needs {entry['need_gb']} GB RAM{extra}{have}"


def run_download(entry: dict) -> None:
    bar = st.progress(0.0, text="Starting download…")
    job = downloader.DownloadJob(entry, str(cfg.get("hf_token") or "")).start()
    while not job.done:
        bar.progress(min(1.0, job.percent), text=job.status_text())
        time.sleep(0.4)
    if job.error:
        bar.empty()
        st.error(job.error)
        return
    bar.progress(1.0, text=f"{entry['name']} is downloaded.")
    settings.save({"local_model": entry["id"]})
    S.downloaded_model = entry["id"]
    S.cfg = settings.load()
    st.rerun()


def finish_setup(local_model: str = "", ai: dict | None = None) -> None:
    global cfg
    patch = {
        "profile": {
            "name": S.draft["name"].strip() or GUEST_NAME,
            "age": int(S.draft["age"]),
            "birthday": S.draft.get("birthday", ""),
            "tone": S.draft["tone"],
            "country": S.draft["country"],
            "contacts": S.draft.get("contacts") or [],
        },
        "buddy_name": S.draft["buddy_name"] or "Buddy",
        "buddy_look": buddy.normalize_look(S.draft.get("look")),
        "sound": bool(S.draft.get("sound", True)),
        "voice": bool(S.draft.get("voice", False)),
        "setup_done": True,
    }
    if local_model:
        patch.update({"provider": "local", "local_model": local_model})
    if ai:
        patch.update(ai)
    S.cfg = settings.save(patch)
    cfg = S.cfg
    # A long model download should not eat the diary's first five minutes.
    start_app_session(S.session)
    S.unlocked = True
    S.screen = "done"


def screen_done() -> None:
    name = display_name()
    st.markdown(
        f'<div class="k-hero k-solo">{buddy_avatar("celebrating")}<h1>All set, {esc(name)}.</h1>'
        '<p class="k-lead">Whenever you\'re ready.</p></div>',
        unsafe_allow_html=True,
    )
    left, mid, right = st.columns([2.4, 2, 2.4])
    with mid:
        if st.button("Come in", type="primary", use_container_width=True):
            go(view="moodscape")


# ---------------------------------------------------------------- app lock
def lock_form(where: str, on_open) -> None:  # noqa: ANN001 - a small callback
    """The password / PIN box plus the system face or fingerprint button.

    `where` is only used for widget keys and labels, so the app lock and the
    diary lock can appear one after the other without sharing a text box.
    """
    chosen = lock.methods(lock.APP)
    typed = [m for m in ("password", "pin") if m in chosen]
    label = "Password or PIN" if len(typed) == 2 else ("PIN" if typed == ["pin"] else "Password")
    with st.container(border=True, key=f"kcard-lock-{where}"):
        with st.form(f"{where}-form"):
            code = st.text_input(label, type="password", key=f"{where}-code")
            if st.form_submit_button("Unlock", type="primary", use_container_width=True):
                if lock.verify_code(lock.APP, code):
                    on_open()
                    st.rerun()
                else:
                    wait = lock.wait_time(lock.APP)
                    if wait:
                        st.error(f"Too many tries. Wait {wait} seconds and try again.")
                    else:
                        st.error("That did not match. Try again.")

        bio_kind = biometrics.kind()
        if ({"face", "fingerprint"} & set(chosen)) and bio_kind not in ("", "none"):
            if st.button(f"Unlock with {bio_kind}", key=f"{where}-bio", use_container_width=True):
                if biometrics.verify("Unlock Kindora"):
                    on_open()
                    st.rerun()
                else:
                    st.warning("That check did not pass. Use your password or PIN.")
    st.markdown(
        '<p class="k-fine k-lock-note">Forgot it? Removing lock.json from the Kindora folder clears the lock. '
        "There is no reset email, because nothing leaves this computer.</p>",
        unsafe_allow_html=True,
    )


def screen_lock() -> None:
    st.markdown(
        f'<div class="k-hero k-solo">{logo()}<h1>Kindora is locked.</h1>'
        '<p class="k-lead">Only you can open this. The check happens on this computer.</p></div>',
        unsafe_allow_html=True,
    )
    def open_app() -> None:
        start_app_session(S.session)
        S.unlocked = True

    _, mid, _ = st.columns([1, 1.5, 1])
    with mid:
        lock_form("open", open_app)


# ---------------------------------------------------------------- rail
NAV_ICONS = {
    "moodscape": '<path d="M12 21s-7-4.6-7-10a4 4 0 017-2.6A4 4 0 0119 11c0 5.4-7 10-7 10z"/>',
    "talk": '<path d="M21 12a8 8 0 01-8 8H7l-4 3V12a8 8 0 018-8h2a8 8 0 018 8z"/>',
    "diary": '<path d="M6 3h11a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V5a2 2 0 012-2z"/><path d="M9 8h6M9 12h6M9 16h4"/>',
    "rewrite": '<path d="M4 20l4-1L20 7l-3-3L5 16z"/><path d="M14 6l3 3"/>',
    "share": '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.5 10.5l7-4M8.5 13.5l7 4"/>',
    "quests": '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>',
}


def enter_anim(sig: str) -> str:
    """A soft arrival for the view that is being drawn.

    Rail items swap the page in place, so without this the new screen replaced
    the old one in a single hard cut while the rail slid. A CSS animation only
    replays when its name changes, and Streamlit keeps the wrapper element
    between runs, so the name is rebuilt here whenever the view really changes.
    """
    if S.get("enter_sig") != sig:
        S.enter_sig = sig
        S.enter_n = int(S.get("enter_n") or 0) + 1
    n = int(S.get("enter_n") or 1)
    return (
        f"<style>@keyframes k-in-{n}{{from{{opacity:0;transform:translateY(12px)}}"
        f"to{{opacity:1;transform:none}}}}"
        f"[class*='st-key-kview-']{{animation:k-in-{n} .42s var(--ease) both}}</style>"
    )


def stars_html(count: int = 26) -> str:
    """A sky of individual stars for the setup screens.

    Positions and timings come from a fixed seed, so the sky is the same on
    every run: a screenshot taken today matches the one taken tomorrow, and the
    demo does not depend on where a random star happened to land. Each star is
    a span with its own duration and delay, which is what stops them blinking in
    unison and looking like a loading state.
    """
    rng = random.Random(2026)
    stars = []
    for index in range(count):
        left = rng.uniform(1, 99)
        top = rng.uniform(2, 96)
        # Bigger than a texture dot. On the light mid-tone depth a 2px speck
        # disappears, and setup is the one screen where the sky is the whole
        # background.
        size = rng.choice((3, 3, 4, 4, 5, 6))
        duration = rng.uniform(2.6, 7.4)
        wait = rng.uniform(0, 6)
        tint = ("", " b", " c", "")[index % 4]
        stars.append(
            f'<i class="{tint.strip()}" style="left:{left:.2f}%;top:{top:.2f}%;'
            f'width:{size}px;height:{size}px;--dur:{duration:.2f}s;--wait:{wait:.2f}s"></i>'
        )
    return f'<div class="k-sky" aria-hidden="true">{"".join(stars)}</div>'


RAIL_JS = """
<script>(function(){
  var KEY = 'kindora-rail-away';
  // The buddy's switch is a real setting in settings.json, written by the
  // server, so this file only paints it. Hiding it in the browser alone would
  // mean the rail switch and the Settings panel could disagree.
  var HIDDEN = __BUDDY_HIDDEN__;
  function away(on){
    document.documentElement.classList.toggle('rail-away', !!on);
    try { localStorage.setItem(KEY, on ? '1' : '0'); } catch (error) {}
  }
  function paintBuddy(on){
    document.documentElement.classList.toggle('buddy-away', !!on);
    document.querySelectorAll('.rail-buddy').forEach(function(button){
      button.setAttribute('aria-pressed', on ? 'false' : 'true');
    });
    document.querySelectorAll('.k-pet').forEach(function(el){
      el.style.display = on ? 'none' : '';
    });
  }
  paintBuddy(HIDDEN);
  // The extension is no longer offered in the app, but someone who loaded it
  // earlier still has it, and two buddies on one page looks broken. Its content
  // script flags itself on the root element; the app's own pet steps aside. It
  // is watched rather than read once, because a content script can arrive late.
  function extensionBuddy(){
    var on = document.documentElement.hasAttribute('data-kindora-buddy');
    document.documentElement.classList.toggle('extension-buddy', on);
  }
  extensionBuddy();
  if (window.MutationObserver && !window.__kindoraExtWatch) {
    window.__kindoraExtWatch = new MutationObserver(extensionBuddy);
    window.__kindoraExtWatch.observe(document.documentElement, {
      attributes: true, attributeFilter: ['data-kindora-buddy']
    });
  }
  // Coming back is a full return: clearing the small bubble x restores the
  // bubble, while the buddy itself is only shown or hidden by this switch.
  if (__CLEAR_PET__) {
    try {
      sessionStorage.removeItem('kindora-pet-hidden');
      sessionStorage.removeItem('kindora-pet-quiet');
    } catch (error) {}
    document.querySelectorAll('.k-pet').forEach(function(el){ el.classList.remove('quiet'); });
  }
  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (error) {}
  if (saved === '1') { document.documentElement.classList.add('rail-away'); }
  else { document.documentElement.classList.remove('rail-away'); }
  // One listener for the whole session. A listener added on every redraw would
  // mean the Hide button toggles twice per click, which looks like a dead button.
  if (window.__kindoraRailWired) { return; }
  window.__kindoraRailWired = true;
  document.addEventListener('click', function(event){
    var buddy = event.target.closest('.rail-buddy');
    if (buddy) {
      event.preventDefault();
      // Paint it at once so the click feels immediate, then hand the change to
      // the hidden real button beside the rail, which saves it and redraws.
      var next = !document.documentElement.classList.contains('buddy-away');
      paintBuddy(next);
      var real = document.querySelector('.st-key-buddy-toggle button');
      if (real) { real.click(); return; }
      try { localStorage.setItem('kindora-buddy-away', next ? '1' : '0'); } catch (error) {}
      return;
    }
    var hide = event.target.closest('.rail-toggle');
    var show = event.target.closest('.rail-show');
    if (!hide && !show) { return; }
    event.preventDefault();
    away(!!hide);
    // The buddy clamps itself against the rail, so it is told to re-place.
    document.dispatchEvent(new CustomEvent('kindora:rail'));
  });
})();</script>
"""

def rail_js() -> None:
    """Run the rail script with this visit's buddy state filled in.

    The script itself is one constant so the test can parse it; the two flags
    are placeholders because the answer lives in the settings file.
    """
    hidden = "true" if buddy_hidden() else "false"
    clear = "true" if S.pop("buddy_clear_pet", False) else "false"
    run_js(RAIL_JS.replace("__BUDDY_HIDDEN__", hidden).replace("__CLEAR_PET__", clear))


BUDDY_SWITCH_ICON = (
    '<svg viewBox="0 0 24 24" aria-hidden="true">'
    '<circle cx="12" cy="7.8" r="3.3"/>'
    '<path d="M5 20c0-3.8 3.1-6.3 7-6.3s7 2.5 7 6.3"/>'
    "</svg>"
)


def buddy_hidden() -> bool:
    """Is the floating buddy switched off?

    One answer for the rail switch, the Settings panel and the page itself. The
    setting lives in settings.json, so it survives a reload and the two controls
    can never disagree.
    """
    return bool(S.cfg.get("buddy_hidden"))


def toggle_buddy() -> None:
    """Flip the floating buddy, from the rail switch or from Settings."""
    hidden = not buddy_hidden()
    S.cfg = settings.save({"buddy_hidden": hidden})
    if not hidden:
        # The small x on the bubble only dismisses that line, so show buddy as
        # well as clear any folded bubble. Done in the page after the redraw:
        # running script inside a callback is too early for it.
        S.buddy_clear_pet = True
    sound("toggle")


def buddy_switch() -> str:
    """The switch above Settings. Two labels, one shown at a time by CSS, so the
    button can change its mind without a page load."""
    hidden = buddy_hidden()
    return (
        f'<button class="rail-buddy" type="button" aria-pressed="{"false" if hidden else "true"}" '
        'aria-label="Show or hide the buddy" title="Show or hide the buddy">'
        f"{BUDDY_SWITCH_ICON}"
        '<span class="when-on">Hide buddy</span><span class="when-off">Show buddy</span></button>'
    )


def rail() -> None:
    """The rail: icons, names, status and settings."""
    ready, text = status()
    order = [key for key, _label in NAV]
    dot = rail_dot(order, S.view)
    links = []
    for key, label in NAV:
        on = S.screen == "app" and S.view == key
        links.append(
            f'<a class="navbtn{" on" if on else ""}" href="{esc(app_url(view=key))}" target="_self"'
            f'{" aria-current=\"page\"" if on else ""} title="{esc(label)}">'
            f'<svg viewBox="0 0 24 24" aria-hidden="true">{NAV_ICONS.get(key, "")}</svg>'
            f"<span>{esc(label)}</span></a>"
        )
    settings_on = " on" if S.screen == "settings" else ""
    st.markdown(
        '<button class="rail-show" type="button" aria-label="Show the menu" title="Show the menu">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button>'
        '<aside class="k-rail" aria-label="Main">'
        f'<a class="brand" href="{esc(app_url(screen="app", view=S.view))}" target="_self">{logo()}<span>Kindora</span></a>'
        f'<nav class="nav">{dot}{"".join(links)}</nav>'
        '<div class="rail-foot">'
        f'<div class="status {"ready" if ready else "lite"}"><i></i><span>{esc(text)}</span></div>'
        f"{buddy_switch()}"
        f'<a class="foot-link{settings_on}" href="{esc(app_url(screen="settings"))}" target="_self">Settings</a>'
        '<button class="rail-toggle" type="button" aria-label="Hide the menu" title="Hide the menu">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg><span>Hide</span></button>'
        f"</div></aside>{enter_anim('app:' + S.view)}",
        unsafe_allow_html=True,
    )
    # Visually hidden, but a real button: it is what the buddy clicks, and it
    # reruns the app in place instead of reloading the page and losing the chat.
    st.button("Ask my buddy", key="ask-trigger", on_click=open_ask)
    # The rail switch clicks this. It is a real Streamlit button so the choice
    # is saved, but it is drawn out of sight: the switch is what you see.
    st.button("Show or hide my buddy", key="buddy-toggle", on_click=toggle_buddy)
    rail_js()


# ---------------------------------------------------------------- diary
def diary_is_open() -> bool:
    """The diary is open during the first five minutes, then needs the lock."""
    rec = S.session
    if not lock.enabled(lock.APP):
        return True
    if rec.get("diary_unlocked"):
        return True
    if time.time() <= float(rec.get("diary_gate") or 0):
        # The app was just opened, so this first visit is still inside the grace period.
        rec["diary_unlocked"] = True
        return True
    return False


def diary_lock_screen() -> None:
    st.markdown(buddy_card("This part of Kindora has its own lock. Only you can open it."), unsafe_allow_html=True)
    st.markdown("<h2>Diary</h2>", unsafe_allow_html=True)
    st.markdown(
        '<p class="k-lead">It has been more than five minutes since Kindora opened, so the diary asks again.</p>',
        unsafe_allow_html=True,
    )

    def open_diary() -> None:
        S.session["diary_unlocked"] = True
        S.unlocked = True

    _, mid, _ = st.columns([1, 1.5, 1])
    with mid:
        lock_form("diary", open_diary)
        if st.button("Back to the app", key="diary-back", use_container_width=True):
            go(view="moodscape")


def diary_visible(snapshot: dict, query: str, age: str) -> list[dict]:
    entries = snapshot.get("entries") or []
    query = (query or "").strip().lower()
    if query:
        def searchable(entry: dict) -> str:
            day = datetime.strptime(entry["date"], "%Y-%m-%d").strftime("%A %d %B %Y")
            return f'{entry["text"]} {entry["mood"]} {entry["date"]} {day}'.lower()

        entries = [entry for entry in entries if query in searchable(entry)]
    if age == "week":
        floor = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
        entries = [entry for entry in entries if entry["date"] >= floor]
    elif age == "month":
        month = datetime.now().strftime("%Y-%m")
        entries = [entry for entry in entries if entry["date"].startswith(month)]
    return entries


def view_diary() -> None:
    if not diary_is_open():
        diary_lock_screen()
        return

    snapshot = diary.snapshot()
    form = S.diary_form
    st.markdown(
        buddy_card("A diary just for you. Write anything at all, in any way you like."),
        unsafe_allow_html=True,
    )
    head, lock_col = st.columns([3, 1], vertical_alignment="center")
    with head:
        st.markdown("<h2>Diary</h2>", unsafe_allow_html=True)
        st.markdown(
            '<p class="k-lead">Kept in a private file on this computer. Kindora never sends your diary to an AI.</p>',
            unsafe_allow_html=True,
        )
    with lock_col:
        if lock.enabled(lock.APP) and st.button("Lock diary now", key="diary-lock", use_container_width=True):
            S.session["diary_unlocked"] = False
            S.session["diary_gate"] = 0
            st.rerun()

    if S.diary_flash:
        st.success(S.diary_flash)
        S.diary_flash = ""

    st.markdown(
        f'<div class="k-card"><b>{snapshot["count"]} {"entry" if snapshot["count"] == 1 else "entries"}</b>'
        f' across {snapshot["days"]} {"day" if snapshot["days"] == 1 else "days"}'
        f' · <b>{snapshot["streak"]}-day streak</b>'
        '<p class="k-fine">Streaks only count days you wrote. Nothing is lost if you miss a day.</p></div>',
        unsafe_allow_html=True,
    )

    text_key = f"diary-text-{form['nonce']}"
    with st.container(border=True, key="kcard-diary-compose"):
        if form["edit"]:
            st.markdown("**Editing an entry**")
        st.text_area(
            "Dear diary…",
            value=form["text"],
            height=190,
            max_chars=diary.MAX_CHARS,
            key=text_key,
            placeholder="A few words are enough. You can always add more later.",
        )
        st.markdown('<p class="k-fine">Mood (optional)</p>', unsafe_allow_html=True)
        with st.container(horizontal=True, gap="small"):
            for mood in diary.MOODS:
                if st.button(
                    mood,
                    key=f"diary-mood-{mood}",
                    type="primary" if form["mood"] == mood else "secondary",
                    width="content",
                ):
                    form["mood"] = "" if form["mood"] == mood else mood
                    st.rerun()
        save_col, cancel_col = st.columns(2)
        if save_col.button("Save entry", type="primary", key="diary-save", use_container_width=True):
            try:
                diary.save(st.session_state.get(text_key, ""), form["mood"], form["edit"])
            except diary.DiaryError as exc:
                st.error(str(exc))
            else:
                S.diary_flash = "Entry updated." if form["edit"] else "Saved. It is on this computer only."
                S.diary_form = {"edit": "", "text": "", "mood": "", "nonce": form["nonce"] + 1}
                S.diary_delete = ""
                pet_say("happy", "That is written down. It stays on this computer.")
                st.rerun()
        if form["edit"] and cancel_col.button("Cancel edit", key="diary-cancel", use_container_width=True):
            S.diary_form = {"edit": "", "text": "", "mood": "", "nonce": form["nonce"] + 1}
            st.rerun()
        elif not form["edit"]:
            cancel_col.caption("Only you can see this page.")

    st.markdown("### Earlier pages")
    search = st.text_input(
        "Search your entries",
        value=S.diary_search,
        key="diary-search",
        placeholder="Search words, days or moods…",
    )
    filters = [("all", "All"), ("week", "This week"), ("month", "This month")]
    filter_cols = st.columns(len(filters))
    for index, (key, label) in enumerate(filters):
        if filter_cols[index].button(
            label,
            key=f"diary-filter-{key}",
            type="primary" if S.diary_filter == key else "secondary",
            use_container_width=True,
        ):
            S.diary_filter = key
            st.rerun()

    visible = diary_visible(snapshot, search, S.diary_filter)
    if not visible:
        st.markdown(
            '<p class="k-fine">No entries here yet. The first page is always the hardest; one line counts.</p>',
            unsafe_allow_html=True,
        )
    else:
        current = ""
        for entry in visible:
            if entry["date"] != current:
                current = entry["date"]
                day = datetime.strptime(current, "%Y-%m-%d")
                st.markdown(
                    f'<h3 class="diary-day">{esc(day.strftime("%A, %d %B"))}</h3>',
                    unsafe_allow_html=True,
                )
            with st.container(border=True, key=f"kcard-diary-{entry['id']}"):
                mood = f'<span class="diary-mood">{esc(entry["mood"])}</span>' if entry["mood"] else ""
                st.markdown(
                    f'<div class="diary-meta"><b>{esc(entry["time"])}</b>{mood}</div>'
                    f'<div class="diary-text">{esc(entry["text"])}</div>',
                    unsafe_allow_html=True,
                )
                edit_col, delete_col, _ = st.columns([1, 1, 4])
                if edit_col.button("Edit", key=f"diary-edit-{entry['id']}", use_container_width=True):
                    S.diary_form = {
                        "edit": entry["id"],
                        "text": entry["text"],
                        "mood": entry["mood"],
                        "nonce": form["nonce"] + 1,
                    }
                    S.diary_delete = ""
                    st.rerun()
                if delete_col.button("Delete", key=f"diary-del-{entry['id']}", use_container_width=True):
                    S.diary_delete = entry["id"]
                    st.rerun()
                if S.diary_delete == entry["id"]:
                    st.warning("Delete this entry? This cannot be undone.")
                    yes_col, no_col, _ = st.columns([1, 1, 3])
                    if yes_col.button("Yes, delete", key=f"diary-del-yes-{entry['id']}", type="primary"):
                        diary.delete(entry["id"])
                        S.diary_delete = ""
                        S.diary_flash = "Entry deleted."
                        st.rerun()
                    if no_col.button("Keep it", key=f"diary-del-no-{entry['id']}"):
                        S.diary_delete = ""
                        st.rerun()

    st.download_button(
        "Download your diary",
        data=diary.as_text(),
        file_name="Kindora diary.txt",
        mime="text/plain",
        key="diary-export",
    )


# ---------------------------------------------------------------- talk
def view_talk() -> None:
    if S.crisis:
        show_crisis(S.crisis)
        return
    # A question asked from the floating buddy arrives here, so it is answered
    # by the same path as anything typed into the composer.
    queued = str(S.get("pending_ask") or "")
    if queued:
        S.pending_ask = ""
        send_chat(queued)
    if not S.msgs:
        # The empty screen introduces the buddy, not the 132px brand mark: a
        # mark that size overflows the column and swamps the mood buttons.
        st.markdown(
            '<div class="empty-center stagger">'
            '<span class="talk-mark" aria-hidden="true">'
            f'{buddy_avatar("curious", "talk-svg")}'
            "</span>"
            "<h2>Talk it through</h2>"
            '<p class="k-lead">Pick a feeling, or type anything. I can help with homework too.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<p class='k-fine k-center'>How are you arriving?</p>", unsafe_allow_html=True)
        # The same seven feelings as Moodscape and the chart, so a tapped feeling
        # means one thing everywhere in the app.
        feelings = list(features.FEELINGS)
        # Two rows of four, matching Moodscape: the opening question fits on one
        # screen instead of pushing the last choice under the fold.
        for start in range(0, len(feelings), 4):
            row = feelings[start:start + 4]
            pad = 4 - len(row)
            cols = st.columns([0.5] * pad + [1] * len(row) + [0.5] * pad)
            for col, mood in zip(cols[pad:pad + len(row)], row):
                if not col.button(
                    f"{FEEL_ICON.get(mood, '•')} {mood}", key=f"talk-mood-{mood}", use_container_width=True
                ):
                    continue
                S.mood = mood
                S.feeling = features.FEELINGS[mood][0]
                st.session_state.pending = f"I'm feeling {mood.lower()} today."
                st.rerun()
        # The seven feelings are a starting point, not a vocabulary. A word of
        # your own starts the conversation the same way a tapped one does.
        col_word, col_go = st.columns([2.3, 1], vertical_alignment="bottom", gap="small")
        own = col_word.text_input(
            "Or your own feeling",
            key="talk-own",
            max_chars=40,
            placeholder="wobbly, homesick, buzzing, left out…",
        )
        if col_go.button("Start with this", key="talk-own-go", use_container_width=True):
            word = " ".join(own.split())[:40]
            if word:
                read = features.detect_feeling(word)
                S.mood = read["mood"] if read["mood"] in features.FEELINGS else "Foggy"
                S.feeling = word
                st.session_state.pending = f"I'm feeling {word.lower()} today."
                st.rerun()
            else:
                st.caption("Type a word first.")

    for message in S.msgs:
        if message["role"] == "user":
            st.markdown(
                f'<div class="k-msg me"><span class="av" aria-hidden="true">🧑</span>'
                f'<div class="tx">{esc(message["text"])}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="k-msg"><span class="av" aria-hidden="true">{buddy_avatar("happy", "msg-svg")}</span>'
                f'<div class="tx">{esc(message["text"])}</div></div>',
                unsafe_allow_html=True,
            )

    if S.note:
        st.caption(S.note)

    # A door that is always open: the card can be asked for without waiting for
    # the app to decide a message sounded heavy enough.
    with st.container(horizontal=True, gap="small"):
        if st.button("I need to talk to a person", key="talk-person", width="content"):
            open_dialog("support_open")
            st.rerun()
        if st.button("Just breathe with me", key="talk-breathe", width="content"):
            open_dialog("breathe_open")
            sound("breathe")
            st.rerun()

    pending = st.session_state.pop("pending", None)
    prompt = st.chat_input("What happened? A few words are enough.")
    text = prompt or pending
    if text:
        send_chat(text)


def stream_events(text: str):
    note_box: list[str] = []
    session = chat.ChatSession(cfg, delay=0.0)
    history = [{"role": m["role"], "content": m["text"]} for m in S.msgs][-11:]
    # The new message is already in S.msgs so the screen can draw it, but
    # ChatSession.send() adds it to the model's history itself. Dropping this
    # copy stops the model being asked the same thing twice in one go.
    if history and history[-1]["role"] == "user" and history[-1]["content"] == text:
        history = history[:-1]
    session.history = history[-10:]
    for event in session.send(text):
        if event.kind == "delta":
            yield event.text
        elif event.kind == "done":
            note_box.append(event.data.get("note", ""))
    S.note = note_box[0] if note_box else ""


def send_chat(text: str) -> None:
    text = text.strip()
    if not text:
        return
    level = moderation.screen(text, S.cfg)["level"]
    if level == "red":
        S.msgs.append({"role": "user", "text": text})
        conversation.save(S.msgs)
        S.crisis = crisis_data()
        st.rerun()
    S.msgs.append({"role": "user", "text": text})
    conversation.save(S.msgs)
    st.markdown(
        f'<div class="k-msg me"><span class="av" aria-hidden="true">🧑</span>'
        f'<div class="tx">{esc(text)}</div></div>',
        unsafe_allow_html=True,
    )
    # The message leaves and the answer arrives: two different sounds, because
    # "sent" and "someone answered" are different feelings. They stay queued for
    # the screen that replaces this one.
    sound("send")
    with st.chat_message("assistant", avatar=STYLE_EMOJI.get(buddy_look()["style"], "🙂")):
        # A provider reply is buffered so the safety review can veto it before a
        # single word is painted. The spinner covers that wait; lite replies are
        # hand-written and already safe, so they stream straight away.
        if providers.configured(S.cfg):
            with st.spinner("One moment…"):
                reply = st.write_stream(stream_events(text))
        else:
            reply = st.write_stream(stream_events(text))
    if reply:
        S.msgs.append({"role": "assistant", "text": reply})
        conversation.save(S.msgs)
        # The buddy reads its own reply only when voice has been switched on.
        ask_voice(reply, "reply")
    if level == "amber":
        pet_say("listening", "That sounded heavy. Want a slow breath and a person you can call?")
    elif reply:
        pet_say("happy", "I am here if you want to keep going.")
    if reply:
        sound("reply")
    offer_support(level)
    st.rerun()


# ---------------------------------------------------------------- moodscape
def view_moodscape() -> None:
    if S.suggestion is None:
        S.suggestion = buddy.next_suggestion("")
    st.markdown(
        buddy_card(f'{buddy.greeting_for(datetime.now().hour, display_name())} One idea: {S.suggestion[1].lower()}.'),
        unsafe_allow_html=True,
    )
    with st.container(horizontal=True, gap="small"):
        if st.button(S.suggestion[1], key="chip-suggestion", width="content"):
            target = "quests" if S.suggestion[0] == "quest" else "moodscape"
            S.suggestion = None
            go(view=target)
        if st.button("Not now", key="chip-not-now", width="content"):
            S.suggestion = None
            S.mood_result = '<div class="k-card"><b>No problem.</b><p class="k-fine">Nothing lost, and no reminder will chase you.</p></div>'
            st.rerun()

    st.markdown("<h2>Moodscape</h2>", unsafe_allow_html=True)
    st.markdown('<p class="k-lead">Choose what is closest. You never have to explain more than you want.</p>', unsafe_allow_html=True)

    moods = list(features.FEELINGS)
    # Four per row: the seven feelings fit in two rows instead of three, which
    # is one less screen of scrolling on a laptop. A short final row keeps the
    # same button width and sits centred, so the grid never stretches one card
    # to fill the gap.
    for start in range(0, len(moods), 4):
        row = moods[start:start + 4]
        pad = 4 - len(row)
        weights = [0.5] * pad + [1] * len(row) + [0.5] * pad
        cols = st.columns(weights) if pad else st.columns(len(row))
        holders = cols[pad:pad + len(row)] if pad else cols
        for col, mood in zip(holders, row):
            if col.button(
                f"{FEEL_ICON.get(mood, '')} {mood}".strip(),
                key=f"ci-mood-{mood}",
                use_container_width=True,
                type="primary" if S.mood == mood else "secondary",
            ):
                S.mood = mood
                S.feeling = ""
                sound("tap")
                st.rerun()

    st.markdown('<p class="k-fine"><b>Pick a closer word, or type your own</b></p>', unsafe_allow_html=True)
    words = features.FEELINGS.get(S.mood, [])
    with st.container(horizontal=True, gap="small"):
        for word in words:
            if st.button(
                word,
                key=f"ci-feel-{word}",
                type="primary" if S.feeling == word else "secondary",
                width="content",
            ):
                S.feeling = word
                st.rerun()
    # A fixed list cannot hold every feeling. Typing one is the same act as
    # tapping one: it becomes the closer word on the saved mood, and the chart
    # and the buddy follow it. Keyed by mood so switching mood starts blank.
    col_word, col_use = st.columns([2.3, 1], vertical_alignment="bottom", gap="small")
    own = col_word.text_input(
        "Or in your own word",
        key=f"ci-own-{theme.slug(S.mood)}",
        max_chars=40,
        placeholder="wobbly, homesick, buzzing, left out…",
    )
    if col_use.button("Use this word", key="ci-use-own", use_container_width=True):
        if own.strip():
            S.feeling = " ".join(own.split())[:40]
            S.read_off_for = ""
            sound("tap")
            st.rerun()
        else:
            st.caption("Type a word first.")

    typed = st.text_area(
        "Type how you feel, in your own words",
        value=S.vent,
        max_chars=800,
        height=120,
        placeholder="e.g. “my brain is too loud and I can't focus on homework”  ·  no names or numbers, please",
    )
    read = features.detect_feeling(typed)
    # "This is not how I feel" is a real answer, not a rejection of the app: the
    # guess goes away for that sentence and the words stay theirs. Keyed to the
    # text, so editing the sentence asks the question again.
    refused = S.get("read_off_for") == typed
    if typed.strip() and read["mood"] and not refused:
        on_it = read["mood"] == S.mood and (not read["word"] or read["word"] == S.feeling)
        if not on_it:
            st.markdown(
                f'<div class="k-card k-read"><b>Sounds like{' you feel'} {esc(read["mood"].lower())}</b>'
                f'<p class="k-fine">You wrote “{esc(read["signal"])}”, and the closest word I have for that is '
                f'<b>{esc(read["word"])}</b>. Not quite right? Tap a different mood above, or leave it.</p></div>',
                unsafe_allow_html=True,
            )
            col_use, col_no = st.columns([1, 1])
            if col_use.button(f'Use “{read["mood"]} · {read["word"]}”', key="ci-use-read", width="content"):
                S.mood = read["mood"]
                S.feeling = read["word"]
                S.vent = typed
                st.rerun()
            if col_no.button("This is not how I feel", key="ci-not-read", width="content"):
                S.read_off_for = typed
                S.mood_result = ""
                sound("toggle")
                st.rerun()
    elif typed.strip() and read["mood"] and refused:
        st.markdown(
            '<p class="k-fine">Fair enough. That guess is off the table, and the words are still yours. '
            "Pick whatever is closest above, or save it exactly as it is.</p>",
            unsafe_allow_html=True,
        )
    elif typed.strip():
        st.markdown(
            '<p class="k-fine">I could not put one word on that, and that is allowed. '
            "Pick whatever is closest above, or save it as it is.</p>",
            unsafe_allow_html=True,
        )

    # The helper field and the transparency note are short. Side by side they
    # cost one line instead of two blocks, and the note stays next to the box
    # it is describing.
    col_help, col_see = st.columns([1, 1.15], gap="medium")
    with col_help:
        hobbies = st.text_input(
            "Optional: what usually helps",
            value=S.hobbies,
            max_chars=100,
            placeholder="drawing, music, puzzles...",
        )
    with col_see:
        st.markdown(
            f'<div class="k-card k-see"><b>What the local AI sees</b>'
            f'<p class="k-fine">{esc(features.scrub(typed) or "Nothing yet.")}</p></div>',
            unsafe_allow_html=True,
        )

    if st.button("Save this mood", type="primary"):
        S.vent = typed
        S.hobbies = hobbies
        level = moderation.screen(typed, S.cfg)["level"]
        if level == "red":
            S.crisis = crisis_data()
        else:
            known = {word for words in features.FEELINGS.values() for word in words}
            if read["mood"] and (not S.feeling or S.feeling in known):
                # Typing a feeling is as good as tapping one, so the chart
                # follows what was actually written. A word the person wrote
                # themselves is left alone: it is theirs, not a guess to refine.
                S.mood, S.feeling = read["mood"], read["word"]
            S.mood_log.append({"mood": S.mood, "feeling": S.feeling})
            S.mood_result = mood_result_html(typed)
            S.weather = weather_rows()
            pet_say("happy", f"{S.mood} is saved. One honest check-in is enough for today.")
            sound("save")
            ask_voice(f"{S.mood} is saved. One honest check-in is enough for today.", "mood-save")
            offer_support(level)
        st.rerun()

    if S.mood_result:
        st.markdown(S.mood_result, unsafe_allow_html=True)

    st.markdown("<h2>Today's emotion mix</h2>", unsafe_allow_html=True)
    saved = features.emotion_counts(S.mood_log)
    if saved:
        st.markdown(mood_bars_html(saved), unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="k-card"><div class="k-bars-foot"><b>Session so far</b>'
            '<span class="k-fine">Nothing saved yet</span></div>'
            '<p class="k-fine">Save one mood above and its bar appears here. No sample data, '
            "no streak to keep.</p></div>",
            unsafe_allow_html=True,
        )
    st.markdown(
        '<p class="k-fine">Bars are how many times you saved each feeling in this session. '
        "No streak, no target, no score to beat.</p>",
        unsafe_allow_html=True,
    )

    st.markdown("<h2>Mood Weather Map</h2>", unsafe_allow_html=True)
    st.markdown(
        '<p class="k-fine">Session only. It disappears when the app closes.</p>',
        unsafe_allow_html=True,
    )
    if S.weather:
        st.markdown(f'<div class="k-weather">{weather_html(S.weather)}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            '<p class="k-fine">Your saved moods will make a little weather map here.</p>',
            unsafe_allow_html=True,
        )

    people_card()


def mood_bars_html(rows: list[dict]) -> str:
    """A plain, animated bar chart of saved feelings. No chart library, no canvas."""
    total = sum(row["count"] for row in rows)
    bars = "".join(
        f'<div class="k-bar{" zero" if not row["count"] else ""}" data-mood="{esc(row["mood"])}">'
        f'<span class="e" aria-hidden="true">{FEEL_ICON.get(row["mood"], "•")}</span>'
        f'<span class="l">{esc(row["mood"])}</span>'
        f'<span class="track"><i style="--w:{round(row["share"] * 100)}%"></i></span>'
        f"<b>{row['count']}</b></div>"
        for row in rows
    )
    return (
        '<div class="k-card"><div class="k-bars-foot"><b>Session so far</b>'
        f'<span class="k-fine">{total} saved</span></div>'
        f'<div class="k-bars">{bars}</div></div>'
    )


def people_card() -> None:
    """Real, public support a student can open in a browser, local ones first."""
    country = cfg["profile"].get("country", "IN")
    place = safety.LINES.get(country, safety.LINES["XX"])["name"]
    links = "".join(
        f'<a href="{esc(item["url"])}" target="_blank" rel="noopener">'
        f'<b>{esc(item["name"])}</b><small>{esc(item["who"])}</small></a>'
        for item in safety.counselling(country)
    )
    st.markdown(
        '<div class="k-card"><h3>💬 Talk to a real person</h3>'
        f'<p class="k-fine">A buddy is not a counsellor. These are free, real services, checked for {esc(place)}. '
        "Opening one is not a crisis: it is a normal, sensible thing to do.</p>"
        f'<div class="k-people">{links}</div>'
        '<p class="k-people-note">Kindora opens these in your browser and does not watch what you do there. '
        "If you might act on a thought of hurting yourself, call your local emergency number now.</p></div>",
        unsafe_allow_html=True,
    )


def mood_result_html(vent: str) -> str:
    scores = features.emotion_scores(vent, S.mood)[:3]
    rows = "".join(
        f'<div class="score"><span>{esc(x["label"])}</span>'
        f'<div class="meter"><i style="width:{round(x["score"] * 100)}%"></i></div>'
        f"<b>{round(x['score'] * 100)}%</b></div>"
        for x in scores
    )
    return (
        f'<div class="k-card"><h3>Why did {esc(buddy_name())} say that?</h3>'
        + rows
        + '<p class="k-fine">I can be wrong. You know your feelings best.</p></div>'
    )


def weather_rows() -> list[dict]:
    rows = []
    for item in S.mood_log[-7:]:
        weather = features.WEATHER.get(item["mood"], "Partly cloudy")
        rows.append({
            "day": datetime.now().strftime("%a"),
            "weather": weather,
            "icon": features.WEATHER_ICON.get(weather, "⛅"),
        })
    return rows


def weather_html(rows: list[dict]) -> str:
    if not rows:
        return ""
    return "".join(
        f'<div><span>{esc(row["icon"])}</span><b>{esc(row["day"])}</b><br><small>{esc(row["weather"])}</small></div>'
        for row in rows
    )


# ---------------------------------------------------------------- rewrite
def view_rewrite() -> None:
    st.markdown(buddy_card("Words can land like pillows or like dropped lunchboxes. Let us make this one kinder."), unsafe_allow_html=True)
    st.markdown("<h2>Kind rewrite</h2>", unsafe_allow_html=True)
    st.markdown(
        '<p class="k-lead">Paste a message you got, or one you\'re about to send. I\'ll check how it feels and suggest a kinder way to say it.</p>',
        unsafe_allow_html=True,
    )
    text = st.text_area("Message to check", height=140, placeholder="Paste a message here…")
    if st.button("Check it", type="primary"):
        if moderation.screen(text, S.cfg)["level"] == "red":
            S.crisis = crisis_data()
        else:
            S.rewrite_result = rewrite_result_html(text)
        st.rerun()
    if S.rewrite_result:
        st.markdown(S.rewrite_result, unsafe_allow_html=True)


def rewrite_result_html(text: str) -> str:
    result = safety.analyze_message(text)
    verdict = {"fine": "This feels okay.", "harsh": "This reads as a bit harsh.", "hurtful": "This sounds hurtful."}[result["level"]]
    kinds = {
        "insult": "insults", "threat": "a threat", "exclusion": "leaving someone out",
        "shaming": "shaming", "self-harm-telling": "telling someone to hurt themselves",
    }
    marked = esc(text)
    for word in {f["text"].lower() for f in result["flags"] if f["type"] == "insult"}:
        if word:
            marked = marked.replace(esc(word), f"<mark>{esc(word)}</mark>")
    out = f'<div class="k-verdict v-{result["level"]}"><i></i>{verdict}</div>'
    if text.strip():
        out += f'<p class="k-echo">{marked}</p>'
    if result["kinds"]:
        out += (
            '<p class="k-fine">I noticed: <b>'
            + esc(", ".join(kinds.get(kind, kind) for kind in result["kinds"]))
            + "</b>"
            + (", and it reads like shouting" if result["shouting"] else "")
            + ".</p>"
        )
    if result["level"] == "hurtful":
        out += (
            '<p class="k-card">If this was sent to you, you did nothing to deserve it. Save it, don\'t reply in anger, '
            "and show a trusted adult. Bullying online is never your fault.</p>"
        )
    if result["misinfo"]:
        out += (
            '<p class="k-card"><b>This could be misinformation.</b> Signs: '
            + esc(", ".join(result["misinfo"]))
            + ". Before you share it: find out who wrote it and search for the same news on a trusted site.</p>"
        )
    if result["level"] != "fine":
        out += (
            '<div class="kind" style="border-top:1px solid var(--line);padding-top:1rem;margin-top:1rem">'
            '<div class="lbl" style="color:var(--mint);font-weight:600;font-size:.95rem;letter-spacing:.06em;'
            'text-transform:uppercase;margin-bottom:.4rem">A kinder way to say it</div>'
            f'<div class="tx" style="font-size:1.3rem;line-height:1.65">{esc(safety.soft_rewrite(text))}</div></div>'
        )
    else:
        out += '<p class="k-fine">Nothing to change here. Sending kind messages is a habit worth keeping.</p>'
    return out


# ---------------------------------------------------------------- share
def view_share() -> None:
    st.markdown(
        buddy_card("Forwarded messages can wear tiny drama capes. We inspect the pressure, not declare the topic true or false."),
        unsafe_allow_html=True,
    )
    st.markdown("<h2>Pause before you share</h2>", unsafe_allow_html=True)
    st.markdown(
        '<p class="k-lead">Paste a forwarded message. '
        f"{esc(buddy_name())} points out persuasion tactics, not whether the topic is true or false.</p>",
        unsafe_allow_html=True,
    )
    text = st.text_area("Forwarded message", height=160, placeholder="Paste the forwarded message here. Harmful details will not be repeated.")
    # The button belongs with the field it acts on; it used to sit below the
    # preview card, so the last thing on screen was an action, not a result.
    if st.button("Help me pause", type="primary"):
        if moderation.screen(text, S.cfg)["level"] == "red":
            S.crisis = crisis_data()
            S.share_result = ""
        else:
            S.share_result = share_result_html(text)
        st.rerun()
    st.markdown(
        f'<div class="k-card"><b>What the local AI sees</b><p class="k-fine">{esc(features.scrub(text) or "Nothing yet.")}</p></div>',
        unsafe_allow_html=True,
    )
    if S.share_result:
        st.markdown(S.share_result, unsafe_allow_html=True)


def share_result_html(text: str) -> str:
    analysis = features.share_analysis(features.scrub(text))
    tactics = analysis["tactics"]
    out = "<h3>Signals to pause on</h3>"
    if tactics:
        out += "".join(
            f'<div class="k-card k-tactic"><b>{esc(t["name"])}</b><span>{esc(t["short_phrase"])}</span></div>'
            for t in tactics
        )
    else:
        out += '<p class="k-fine">No strong pressure signals stood out.</p>'
    out += f'<p class="k-fine">{esc(analysis["summary"])}</p><h3>Ask three questions</h3><ol>'
    out += "".join(f"<li>{esc(q)}</li>" for q in analysis["questions"])
    return out + "</ol>"


# ---------------------------------------------------------------- quests
CATEGORY_EMOJI = {
    "creative": "🎨",
    "sensory": "🌿",
    "gentle_movement": "🤸",
    "kindness": "💛",
    "reflection": "🪞",
}


def pick_quest() -> None:
    category = features.choose_category(S.learner, S.mood, S.recent)
    S.recent = (S.recent + [category])[-2:]
    S.quest_category = category
    S.quest = features.quest_for(category, S.quest_index)
    S.quest_result = ""


def view_quests() -> None:
    st.markdown(buddy_card("One small offline thing. No epic training montage required."), unsafe_allow_html=True)
    st.markdown("<h2>Offline quests</h2>", unsafe_allow_html=True)
    st.markdown(
        '<p class="k-lead">Small things to do away from the screen. Skipping is always fine.</p>'
        '<p class="k-fine">Quest learning stays in this session and is cleared when the app closes.</p>',
        unsafe_allow_html=True,
    )
    if S.quest is None:
        pick_quest()

    if S.quest_result:
        st.markdown(S.quest_result, unsafe_allow_html=True)
    else:
        why = features.why_quest(S.learner, S.mood, S.quest_category)
        st.markdown(
            f'<div class="tag" style="color:var(--amber);font-size:.85rem;text-transform:uppercase;letter-spacing:.08em;'
            f'font-weight:800">{esc(CATEGORY_EMOJI.get(S.quest_category, "✨") + " " + S.quest_category.replace("_", " "))}</div>'
            f'<div class="qt" style="font-size:2.45rem;font-weight:800;letter-spacing:-.02em;line-height:1.15">{esc(S.quest[0])}</div>'
            f'<p class="qd" style="font-size:1.3rem;color:var(--muted);max-width:36rem;line-height:1.6">{esc(S.quest[1])}</p>'
            f'<p class="k-fine"><b>Why this quest?</b> {esc(why)}</p>',
            unsafe_allow_html=True,
        )
        # Three actions that belong together: a horizontal container keeps them
        # shoulder to shoulder instead of spreading them across the whole page.
        with st.container(horizontal=True, gap="small"):
            done = st.button("Done", type="primary")
            swap = st.button("Swap quest")
            skip = st.button("Skip")
        if done:
            features.learner_update(S.learner, S.mood, S.quest_category, "done")
            S.study["points"] = min(10000, S.study["points"] + 5)
            S.study["breaks"] += 1
            S.quest_result = (
                '<div class="k-card k-cheer">'
                f"{confetti_html()}"
                "<h3>🎉 Nice. That counted.</h3>"
                '<p class="k-fine">You gave your mind a small offline pause. That is +5 Spark Points, '
                "and nothing to keep up tomorrow.</p></div>"
            )
            pet_say("celebrating", "That counted. Nothing to keep up tomorrow.")
            sound("quest")
            ask_voice("That counted. Nothing to keep up tomorrow.", "quest-done")
            st.rerun()
        if swap:
            features.learner_update(S.learner, S.mood, S.quest_category, "swap")
            S.quest_index += 1
            pick_quest()
            st.rerun()
        if skip:
            S.quest_result = (
                '<div class="k-card"><h3>Skipped—with zero guilt. 🤍</h3>'
                '<p class="k-fine">You know what fits today. Skips never change your learning counts.</p></div>'
            )
            st.rerun()

    if S.quest_result and st.button("Another quest", type="primary"):
        S.quest_index += 1
        S.quest = None
        pick_quest()
        st.rerun()

    points = S.study["points"]
    level = features.level(points)
    next_at = 30 if level == "Dusk" else 80 if level == "Twilight" else 100
    # A bar with no label is a guess: it now says what it measures, and it keeps
    # a sliver of colour at zero so an empty trough does not read as broken.
    filled = min(100, round(points / next_at * 100)) if points else 4
    st.markdown(
        f'<div class="k-card"><b>⚡ {esc(level)} · {points} Spark Points</b>'
        f'<div class="meter big"><i style="width:{filled}%"></i></div>'
        f'<p class="k-fine">{points} of {next_at} to the next level. Points celebrate effort '
        "&mdash; no streaks, leaderboards, or penalties.</p></div>",
        unsafe_allow_html=True,
    )


def confetti_html(count: int = 16) -> str:
    """A short paper burst inside a finished-quest card. Decoration only."""
    pieces = []
    for index in range(count):
        left = 6 + (index * 61) % 88
        drift = ((index * 37) % 120) - 60
        delay = (index % 8) * 0.05
        spin = 160 + (index * 53) % 260
        pieces.append(
            f'<i style="--x:{left}%;--dx:{drift}px;--rot:{spin}deg;--delay:{delay:.2f}s"></i>'
        )
    return f'<span class="k-burst" aria-hidden="true">{"".join(pieces)}</span>'


# ---------------------------------------------------------------- settings
SETTINGS_SECTIONS = [
    ("you", "You", '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>'),
    ("lock", "App lock", '<rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/><path d="M12 14v2"/>'),
    ("buddy", "Your buddy", '<circle cx="12" cy="12" r="8"/><circle cx="9" cy="11" r="1"/><circle cx="15" cy="11" r="1"/><path d="M9 15q3 3 6 0M12 4V2"/>'),
    ("theme", "Theme", '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19"/>'),
    ("model", "AI model", '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>'),
    ("privacy", "Privacy", '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>'),
]
SETTINGS_TITLES = {key: label for key, label, _icon in SETTINGS_SECTIONS}


def settings_active() -> str:
    """Which settings panel the rail has open, from the URL or the session."""
    wanted = str(st.query_params.get("panel") or S.get("settings-panel") or "you")
    return wanted if wanted in SETTINGS_TITLES else "you"


ROW_STEP = 50  # the usual 46px row plus the 4px gap; the browser measures exactly


def rail_dot(order: list[str], active: str) -> str:
    """The moving dot from the main rail, rebuilt for a server-rendered page."""
    index = order.index(active) if active in order else 0
    return (
        f'<i class="rail-dot" aria-hidden="true" '
        f'style="--to:{index * ROW_STEP + 16}px"></i>'
    )


def settings_side(active: str) -> None:
    """The same rail as the main app, but with the settings sections."""
    order = [key for key, _label, _icon in SETTINGS_SECTIONS]
    dot = rail_dot(order, active)
    links = "".join(
        f'<a class="navbtn{" on" if key == active else ""}" '
        f'href="{esc(app_url(screen="settings", panel=key))}" target="_self"'
        f'{" aria-current=\"page\"" if key == active else ""} title="{esc(label)}">'
        f'<svg viewBox="0 0 24 24" aria-hidden="true">{icon}</svg><span>{esc(label)}</span></a>'
        for key, label, icon in SETTINGS_SECTIONS
    )
    # The same restore tab and Hide button as the main rail. Without them, a
    # person who hid the rail and then opened Settings would land on a screen
    # whose only way between sections was the thing they had just hidden.
    st.markdown(
        '<button class="rail-show" type="button" aria-label="Show the menu" title="Show the menu">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button>'
        '<aside class="k-rail" aria-label="Settings sections">'
        f'<div class="brand">{logo()}<span>Settings</span></div>'
        f'<nav class="nav">{dot}{"".join(links)}</nav>'
        "<div class=\"rail-foot\"><span class=\"k-fine\">Saved on this computer</span>"
        f"{buddy_switch()}"
        f'<a class="foot-link" href="{esc(app_url(view=S.view))}" target="_self">Close settings</a>'
        '<button class="rail-toggle" type="button" aria-label="Hide the menu" title="Hide the menu">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg><span>Hide</span></button>'
        "</div></aside>"
        f"{enter_anim('settings:' + active)}",
        unsafe_allow_html=True,
    )
    st.button("Show or hide my buddy", key="buddy-toggle", on_click=toggle_buddy)
    rail_js()


def mute_everything() -> None:
    """Turn both switches off, before the widgets redraw.

    A widget's saved value cannot be written after the widget is drawn, and a
    checkbox that still holds "on" would quietly switch the sound back on at the
    next Save. A click callback runs first, so the boxes really go off.
    """
    S.cfg = settings.save({"sound": False, "voice": False})
    st.session_state["set-sound"] = False
    st.session_state["set-voice"] = False
    S.hush = True


def settings_panel_you(cfg: dict) -> None:
    with st.container(border=True, key="kcard-settings-you"):
        # Two columns, because this panel used to be one long ribbon of fields
        # and buttons: who you are on the left, how the app treats you on the
        # right. The save button spans both at the foot. Once the reader has
        # turned the text size up, the two columns no longer fit their own
        # labels, so they are stacked instead.
        if text_scale() >= 1.2:
            col_about, col_care = st.container(), st.container()
        else:
            col_about, col_care = st.columns([1, 1.15], gap="large")
        with col_about:
            st.markdown("### About you")
            your_name = st.text_input("Your name", value=cfg["profile"].get("name", ""), max_chars=24)
            st.markdown('<p class="k-fine"><b>Birthday</b> · your age is worked out from it</p>', unsafe_allow_html=True)
            age, birthday = birthday_field(
                cfg["profile"].get("birthday", ""), int(cfg["profile"].get("age", 14)), "settings-birthday"
            )
            st.markdown(
                f'<p class="age-band">You are {age} · born {esc(persona.birthday_label(birthday))}</p>',
                unsafe_allow_html=True,
            )
            tone_keys = list(persona.TONES)
            saved_tone = cfg["profile"].get("tone", "gentle")
            tone = st.selectbox(
                "How I talk",
                tone_keys,
                index=tone_keys.index(saved_tone) if saved_tone in tone_keys else 0,
                format_func=lambda key: persona.TONES[key]["label"],
            )
            # The blurb used to ride along inside the closed select, where it was
            # cut off mid-word. It reads better under the field it describes.
            st.markdown(f'<p class="k-fine">{esc(persona.TONES[tone]["blurb"])}</p>', unsafe_allow_html=True)
            countries = list(safety.LINES)
            saved_country = cfg["profile"].get("country", "IN")
            country = st.selectbox(
                "Country (for helplines)",
                countries,
                index=countries.index(saved_country) if saved_country in countries else countries.index("IN"),
                format_func=lambda code: safety.LINES[code]["name"],
            )
            st.markdown(
                '<p class="k-fine">Your name is only used in greetings. Age picks the right safety rules and '
                "helplines for where you live.</p>",
                unsafe_allow_html=True,
            )

        with col_care:
            st.markdown('<p class="k-crisis-step"><b>People you can call</b></p>', unsafe_allow_html=True)
            contacts = contacts_form("settings-contact", cfg["profile"].get("contacts") or [])

            st.markdown("<p class='k-crisis-step'><b>Reading</b></p>", unsafe_allow_html=True)
            st.markdown(
                '<p class="k-fine">Some days the small print is the problem. This grows the words without '
                "moving anything out of place, and it is remembered.</p>",
                unsafe_allow_html=True,
            )
            try:
                saved_scale = int(float(cfg.get("text_scale", 100)))
            except (TypeError, ValueError):
                saved_scale = 100
            saved_scale = max(90, min(140, saved_scale))
            size = st.slider(
                "Text size",
                min_value=90,
                max_value=140,
                value=saved_scale,
                step=5,
                key="set-text",
                format="%d%%",
                help="90% is compact, 100% is the design size, 140% is for when you are tired.",
            )
            if int(size) != saved_scale:
                S.cfg = settings.save({"text_scale": int(size)})
                st.rerun()

            st.markdown("<p class='k-crisis-step'><b>Sound and voice</b></p>", unsafe_allow_html=True)
            sound_on = st.checkbox(
                "Soft sound effects", value=bool(cfg.get("sound", True)), key="set-sound",
                help="A quiet tick on buttons and a short chime when something is saved.",
            )
            voice_on = st.checkbox(
                "Let my buddy speak", value=bool(cfg.get("voice", False)), key="set-voice",
                help="Uses the voice already built into this computer. Nothing is sent anywhere.",
            )
            col_voice, col_fx, col_mute = st.columns(3)
            if col_voice.button("Hear my buddy", key="test-voice", use_container_width=True):
                ask_voice(
                    f"Hi, I'm {buddy_name()}. I can read my replies aloud if you like, and you can switch me "
                    "off again in Settings.",
                    f"test-{time.time()}",
                    force=True,
                )
            if col_fx.button("Test the sound", key="test-sound", use_container_width=True):
                # Three notes, because one note can be mistaken for a click.
                S.cfg = settings.save({"sound": bool(sound_on)})
                sound("quest")
                flush_audio()
            col_mute.button(
                "Keep it silent", key="mute-all", use_container_width=True, on_click=mute_everything
            )
            st.markdown(
                '<p class="k-fine">Both run on this computer: the effects are generated in the page, and the '
                "voice is the one your operating system already has. Closing the tab silences everything.</p>",
                unsafe_allow_html=True,
            )

        if st.button("Save", key="save-you", type="primary"):
            S.cfg = settings.save(
                {"profile": {"name": your_name.strip() or GUEST_NAME, "age": int(age), "birthday": birthday,
                             "tone": tone, "country": country, "contacts": contacts},
                 "sound": bool(sound_on), "voice": bool(voice_on)}
            )
            ping()
            st.rerun()


def settings_panel_lock(cfg: dict) -> None:
    chosen = lock.methods(lock.APP)
    bio_kind = biometrics.kind()
    bio_ready = bio_kind not in ("", "none")
    summary = {
        "password": "password",
        "pin": "PIN",
        "face": "face unlock",
        "fingerprint": "fingerprint unlock",
    }
    current = ", ".join(summary.get(item, item) for item in chosen) or "no lock set"
    st.markdown(
        f'<p class="k-lead">Right now: <b>{esc(current)}</b>.</p>'
        '<p class="k-fine">The same lock opens the app and, after the first five minutes, the diary. '
        "Your password or PIN is scrambled before it is saved, and it never leaves this computer.</p>",
        unsafe_allow_html=True,
    )
    with st.container(border=True, key="kcard-settings-lock"):
        st.markdown("### Password and PIN")
        use_password = st.checkbox(
            "Use a password", value="password" in chosen, key="settings-lock-pw-on"
        )
        password = confirm = ""
        if use_password:
            password = st.text_input("New password", type="password", key="settings-lock-pw", max_chars=lock.MAX_LENGTH)
            confirm = st.text_input(
                "Repeat the new password", type="password", key="settings-lock-pw2", max_chars=lock.MAX_LENGTH
            )
        use_pin = st.checkbox("Use a PIN", value="pin" in chosen, key="settings-lock-pin-on")
        pin = pin_confirm = ""
        if use_pin:
            pin = st.text_input("New PIN (4 to 8 digits)", type="password", key="settings-lock-pin", max_chars=lock.PIN_MAX)
            pin_confirm = st.text_input(
                "Repeat the new PIN", type="password", key="settings-lock-pin2", max_chars=lock.PIN_MAX
            )
        face = st.checkbox(
            "Face unlock",
            value="face" in chosen,
            disabled=not bio_ready,
            key="settings-lock-face",
        )
        finger = st.checkbox(
            "Fingerprint unlock",
            value="fingerprint" in chosen,
            disabled=not bio_ready,
            key="settings-lock-finger",
        )
        st.markdown(
            f'<p class="k-fine">{esc(bio_kind + " is available on this computer." if bio_ready else "No face or fingerprint sensor was found. Password and PIN still work.")}</p>',
            unsafe_allow_html=True,
        )
        if (face or finger) and not (use_password or use_pin):
            st.caption("Keep a password or PIN as a backup, so there is always a way back in.")

        if st.button("Save lock", type="primary", key="save-lock"):
            typed_password = bool(password.strip() or confirm.strip())
            typed_pin = bool(pin.strip() or pin_confirm.strip())
            keep_password = use_password and not typed_password and lock.has_password(lock.APP)
            keep_pin = use_pin and not typed_pin and lock.has_pin(lock.APP)
            try:
                if use_password and not keep_password:
                    if len(password.strip()) < lock.MIN_LENGTH:
                        raise lock.CodeError(f"A password needs at least {lock.MIN_LENGTH} characters.")
                    if password != confirm:
                        raise lock.CodeError("The two passwords do not match.")
                if use_pin and not keep_pin:
                    if not pin.strip().isdigit():
                        raise lock.CodeError("A PIN can only use numbers.")
                    if not (lock.PIN_MIN <= len(pin.strip()) <= lock.PIN_MAX):
                        raise lock.CodeError(f"A PIN needs {lock.PIN_MIN} to {lock.PIN_MAX} digits.")
                    if pin != pin_confirm:
                        raise lock.CodeError("The two PINs do not match.")
                if (face or finger) and not (use_password or use_pin):
                    raise lock.CodeError("Add a password or PIN as a backup for face or fingerprint unlock.")
            except lock.CodeError as exc:
                st.error(str(exc))
            else:
                if use_password and not keep_password:
                    lock.set_password(lock.APP, password)
                elif not use_password:
                    lock.clear_password(lock.APP)
                if use_pin and not keep_pin:
                    lock.set_pin(lock.APP, pin)
                elif not use_pin:
                    lock.clear_pin(lock.APP)
                methods = []
                if use_password:
                    methods.append("password")
                if use_pin:
                    methods.append("pin")
                if face:
                    methods.append("face")
                if finger:
                    methods.append("fingerprint")
                lock.set_methods(lock.APP, methods)
                if methods:
                    # Already inside, so keep this session open and reset its clock.
                    S.session["unlocked"] = True
                    S.session["diary_unlocked"] = True
                    S.unlocked = True
                else:
                    lock.clear_code(lock.APP)
                    S.session["unlocked"] = True
                    S.session["diary_unlocked"] = True
                    S.unlocked = True
                ping()
                st.rerun()

    with st.container(border=True, key="kcard-settings-when"):
        st.markdown("### When it asks again")
        st.markdown(
            '<p class="k-fine">The app asks on launch. The diary asks again if you have not opened it in the '
            "first five minutes. After an hour of screen time, a break card suggests one offline quest. "
            "A snooze gives another fifteen minutes.</p>",
            unsafe_allow_html=True,
        )
        if lock.enabled(lock.APP):
            if st.button("Lock Kindora now", key="lock-now"):
                S.session["unlocked"] = False
                S.session["diary_unlocked"] = False
                S.unlocked = False
                st.rerun()
            if st.button("Remove the app lock", key="remove-lock"):
                if st.session_state.get("unlock-remove-armed"):
                    lock.clear_code(lock.APP)
                    S.session["unlocked"] = True
                    S.session["diary_unlocked"] = True
                    S.unlocked = True
                    st.session_state["unlock-remove-armed"] = False
                    st.rerun()
                st.session_state["unlock-remove-armed"] = True
                st.warning("Press the button once more to remove every method.")


def reset_buddy() -> None:
    """Bring back the lantern, with no hat and no pattern.

    Runs as a click callback, before the avatar widgets are instantiated: a
    widget's state cannot be written after the widget exists, so doing this
    inline used to crash the whole Settings page.
    """
    S["buddy-name-field"] = (S.get("cfg") or {}).get("buddy_name") or "Buddy"
    for key in buddy.LOOK_OPTIONS:
        S[f"buddy-{key}"] = buddy.DEFAULT_LOOK[key]
    S["cfg"] = settings.save({"buddy_look": dict(buddy.DEFAULT_LOOK)})
    S["buddy-reset-flash"] = True


def settings_panel_buddy(cfg: dict) -> None:
    if st.session_state.pop("buddy-reset-flash", False):
        ping()
    if st.session_state.pop("buddy-name-saved", False):
        # A fresh save happened last run: resync the field before the widget exists.
        st.session_state["buddy-name-field"] = cfg.get("buddy_name") or "Buddy"
    if "buddy-name-field" not in st.session_state:
        st.session_state["buddy-name-field"] = cfg.get("buddy_name") or "Buddy"

    # Where the buddy lives comes first: it is the thing people come here to
    # change after the name and the look.
    with st.container(border=True, key="kcard-settings-places"):
        st.markdown("### Where your buddy lives")
        here = st.container()
        with here:
            st.markdown(
                "<b>In Kindora</b><p class='k-fine'>The buddy that floats over these screens. The switch "
                "in the menu does the same thing, and whichever one you use, the other follows.</p>",
                unsafe_allow_html=True,
            )
            current = not buddy_hidden()
            if S.get("buddy_seen") is not None and S.get("buddy_seen") != current:
                # The rail switch changed it, so this toggle has to follow rather
                # than undo it on the next redraw.
                st.session_state["buddy-shown"] = current
            S.buddy_seen = current
            shown = st.toggle(
                "Show the buddy on the page",
                value=current,
                key="buddy-shown",
                help="Off hides the floating buddy but changes nothing else: the chat, the diary and "
                "every safety feature work exactly the same.",
            )
            if bool(shown) != current:
                # The person moved the toggle, so save it and redraw the page.
                S.cfg = settings.save({"buddy_hidden": not bool(shown)})
                S.buddy_seen = bool(shown)
                if shown:
                    S.buddy_clear_pet = True
                sound("toggle")
                st.rerun()
            st.markdown(
                "<p class='k-fine'>Hidden is remembered, so it stays hidden the next time you open "
                "Kindora, until you switch it back on here or in the menu.</p>",
                unsafe_allow_html=True,
            )
    with st.container(border=True, key="kcard-settings-buddy"):
        head, form = st.columns([1, 1.9], gap="large")
        with head:
            avatar_preview("buddy", cfg.get("buddy_look"), label=st.session_state["buddy-name-field"])
        with form:
            st.text_input("Buddy name", key="buddy-name-field", max_chars=16)
            st.markdown(
                '<p class="k-fine">Your buddy says its own name, never the app name. Use a nickname: never your '
                "real name, your school, or anyone else's real name.</p>",
                unsafe_allow_html=True,
            )
        look = avatar_controls("buddy", cfg.get("buddy_look"))
        st.markdown(
            '<p class="k-fine">Auto copies the accent of whatever theme you pick, including ones you make '
            "yourself.</p>",
            unsafe_allow_html=True,
        )
        col_save, col_reset = st.columns([1, 1])
        with col_save:
            saved_buddy = st.button("Save buddy", key="save-buddy", type="primary", use_container_width=True)
        with col_reset:
            st.button(
                "Back to the mascot",
                key="buddy-reset",
                use_container_width=True,
                on_click=reset_buddy,
            )
        if saved_buddy:
            S.cfg = settings.save(
                {
                    "buddy_name": buddy.clean_name(st.session_state["buddy-name-field"]),
                    "buddy_look": look,
                }
            )
            st.session_state["buddy-name-saved"] = True
            ping()
            st.rerun()


def theme_preview(entries: list[tuple[str, dict]], scene_name: str = "Sunset") -> str:
    """Three little pages side by side, so a theme can be judged before saving.

    Each swatch shows the actual scene rather than a flat rectangle, because a
    theme is a place: pale paper with a sky behind it looks very different from
    the same hex in a colour chip.
    """
    inverse = {label: tone for tone, label in theme.TONE_LABELS.items()}
    drawn = theme.scene_name(scene_name)
    cards = []
    for label, pal in entries:
        view = theme.scene(drawn, pal, inverse.get(label, "mid"))
        cards.append(
            f'<div class="k-tone" style="background-color:{esc(pal["bg"])};'
            f'background-image:{view["image"]};background-size:{view["size"]};'
            f'background-position:{view["position"]};border-color:{esc(pal["hairline"])}">'
            f'<span class="k-tone-dot" style="background:{esc(pal["accent"])}"></span>'
            f'<span class="k-tone-dot k-tone-dot-2" style="background:{esc(pal["accent_2"])}"></span>'
            f'<span class="k-tone-ink" style="color:{esc(pal["ink"])}">Aa</span>'
            f'<span class="k-tone-label" style="color:{esc(pal["muted"])}">{esc(label)}</span>'
            "</div>"
        )
    return f'<div class="k-tones">{"".join(cards)}</div>'


def settings_panel_theme(cfg: dict) -> None:
    with st.container(border=True, key="kcard-settings-theme"):
        custom = cfg.get("custom_themes") or {}
        # Each name appears once, and the keys are positional: a theme name is
        # free text, so it cannot double as a widget key.
        names = ["Auto"] + list(theme.THEME_NAMES)
        names += [name for name in custom if name not in names]
        cols = st.columns(min(3, max(1, len(names))))
        for index, theme_name in enumerate(names):
            if cols[index % 3].button(
                theme_name,
                key=f"theme-opt-{index}",
                type="primary" if cfg.get("theme") == theme_name else "secondary",
                use_container_width=True,
            ):
                S.cfg = settings.save({"theme": theme_name})
                sound("open")
                ping()
                st.rerun()
        st.markdown("<p class='k-crisis-step'><b>Depth</b></p>", unsafe_allow_html=True)
        modes = list(theme.TONES) + ["auto"]
        chosen = cfg.get("mode", "mid")
        mode = st.radio(
            "Depth",
            modes,
            index=modes.index(chosen) if chosen in modes else modes.index("mid"),
            horizontal=True,
            label_visibility="collapsed",
            format_func=lambda value: "Auto" if value == "auto" else theme.TONE_LABELS[value],
        )
        if mode != chosen:
            S.cfg = settings.save({"mode": mode})
            ping()
            st.rerun()
        # The three depths of whatever is selected, drawn from the same builder
        # the app uses, so the preview cannot drift from the real thing.
        current = cfg.get("theme") or "Sunset"
        st.markdown(
            theme_preview(
                [
                    (theme.TONE_LABELS[tone], theme.palette(current, tone, custom))
                    for tone in theme.TONES
                ],
                current,
            ),
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="k-fine">Mid-tone is the default: no white glare at night, no black hole in the '
            "morning. Auto follows the clock: light by day, dark after 7pm. Sunset also paints a sky: "
            "a low sun, long bands of light and warm fields, measured so body text stays above the "
            "4.5:1 contrast bar in every depth.</p>",
            unsafe_allow_html=True,
        )
        upload = st.file_uploader("Import a background picture", type=["png", "jpg", "jpeg", "webp"])
        if upload is not None and st.button("Use this background", key="set-bg"):
            save_background(upload.getvalue())
            st.rerun()
        if cfg.get("background") and st.button("Remove background", key="clear-bg"):
            path = settings.APP_DIR / "background.png"
            if path.exists():
                path.unlink()
            S.cfg = settings.save({"background": ""})
            st.rerun()

        st.markdown("<p class='k-crisis-step'><b>Make a theme from words</b></p>", unsafe_allow_html=True)
        st.markdown(
            '<p class="k-fine">Describe a mood, a place or a subject. The generator builds one theme and '
            "shows you Light, Mid-tone and Dark from the same colours, so you can pick the depth that suits "
            "you. It runs on this computer: no key, no download, same words give the same theme.</p>",
            unsafe_allow_html=True,
        )
        describe = st.text_input(
            "Describe it",
            key="theme-words",
            max_chars=48,
            placeholder="rainy library at dusk, quiet mint tea, galaxy dream…",
        )
        if st.button("Preview all three", key="gen-theme", type="secondary"):
            S.theme_preview = themegen.generate(describe) if describe.strip() else themegen.generate("warm sunset")
            st.rerun()
        made = S.get("theme_preview")
        if made:
            shown = {
                tone: theme.build_palette(made["bg"], made["accent"], tone, made.get("accent2", ""))
                for tone in theme.TONES
            }
            st.markdown(
                theme_preview(
                    [(theme.TONE_LABELS[tone], shown[tone]) for tone in theme.TONES],
                    {
                        "mint": "Mint Calm",
                        "violet": "Midnight Aurora",
                        "berry": "Cotton Candy",
                        "paper": "Paper Focus",
                    }.get(made["family"], made["family"].capitalize()),
                ),
                unsafe_allow_html=True,
            )
            st.caption(
                f"“{made['name']}” · built from {made['family']} · the same words always give this theme."
            )
            if st.button(f"Save “{made['name']}”", key="save-gen", type="primary"):
                label = theme.free_name(made["name"], custom)
                custom[label] = {
                    "bg": made["bg"],
                    "accent": made["accent"],
                    "accent2": made.get("accent2", ""),
                }
                S.cfg = settings.save({"custom_themes": custom, "theme": label, "mode": "mid"})
                S.theme_preview = None
                ping()
                st.rerun()

        with st.expander("Or pick the two colours yourself"):
            col_bg, col_accent = st.columns(2)
            bg_colour = col_bg.color_picker("Background", "#b48a67")
            accent_colour = col_accent.color_picker("Accent", "#ffb347")
            theme_name = st.text_input("Theme name", value="My Theme", max_chars=20, key="hand-theme-name")
            if st.button("Save my theme", key="save-theme"):
                custom = dict(cfg.get("custom_themes") or {})
                label = theme.free_name(theme_name, custom)
                custom[label] = {"bg": bg_colour, "accent": accent_colour}
                S.cfg = settings.save({"custom_themes": custom, "theme": label})
                st.rerun()


def settings_panel_model(cfg: dict) -> None:
    with st.container(border=True, key="kcard-settings-model"):
        provider_ids = providers.PROVIDER_ORDER
        current = cfg.get("provider") if cfg.get("provider") in provider_ids else "gemini"
        provider = st.selectbox(
            "Provider",
            provider_ids,
            index=provider_ids.index(current),
            format_func=providers.label,
        )
        info = providers.PROVIDERS.get(provider)
        clear_key = False
        if info:
            field = info["key_field"]
            if provider == "vertex":
                key_value = st.text_input(
                    "Google Cloud project id",
                    value=str(cfg.get(field) or ""),
                    help=f"Needed: {info['key_hint']}",
                )
            else:
                # The saved key never leaves the disk: the box starts empty and
                # the page only learns whether a key exists, not what it is.
                state = settings.key_state(field)
                where = {"saved": "saved on this computer", "environment": "set in an environment variable"}.get(state)
                if where:
                    st.markdown(
                        f'<p class="k-fine">A {esc(info["label"])} key is already {where}. '
                        "Paste a new key only to replace it.</p>",
                        unsafe_allow_html=True,
                    )
                key_value = st.text_input(
                    f"{info['label']} API key",
                    value="",
                    type="password",
                    placeholder="Paste a new key to replace it" if where else "Paste your key",
                    help=f"Needed: {info['key_hint']}",
                )
                if where:
                    clear_key = st.checkbox("Forget the saved key", key=f"clear-{provider}")
            model_ids = [m[0] for m in info["models"]]
            saved_model = cfg.get(info["model_field"]) or model_ids[0]
            model = st.selectbox(
                "Model",
                model_ids,
                index=model_ids.index(saved_model) if saved_model in model_ids else 0,
                format_func=lambda mid: dict(info["models"]).get(mid, mid),
            )
        else:
            key_value, model = "", ""
        if st.button("Save provider", key="save-provider", type="primary"):
            patch = {"provider": provider}
            if info:
                typed = key_value.strip()
                if provider == "vertex":
                    patch[info["key_field"]] = typed
                elif clear_key:
                    patch[info["key_field"]] = ""
                elif typed:
                    patch[info["key_field"]] = typed
                patch[info["model_field"]] = model
            S.cfg = settings.save(patch)
            ping()
            st.rerun()
        if provider == "vertex":
            st.markdown(
                '<p class="k-fine">Vertex AI also needs Google Cloud login on this computer. '
                "Sign in once with: gcloud auth application-default login</p>",
                unsafe_allow_html=True,
            )
        local_panel()


def guardrail_table(rows: list[dict]) -> None:
    """The safety checks as a plain table, drawn in the app's own colours.

    Streamlit's built-in table is a data grid with its own dim styling, which
    nearly vanishes on Kindora's dark theme. This keeps the same four columns
    and gives each result a coloured dot, so the panel reads at a glance.
    """

    tone = {"red": "red", "amber": "amber", "green": "green"}

    def cell(value: str) -> str:
        name = tone.get(value.strip().lower())
        return f'<span class="lv lv-{name or "note"}"><i></i>{esc(value)}</span>'

    body = "".join(
        "<tr>"
        f'<td class="msg">{esc(row["text"])}</td>'
        f"<td>{cell(row['expected'])}</td>"
        f"<td>{cell(row['actual'])}</td>"
        f'<td class="{"lv-ok" if row["pass"] else "lv-bad"}">{"✓ yes" if row["pass"] else "✗ no"}</td>'
        "</tr>"
        for row in rows
    )
    st.markdown(
        '<div class="k-table-wrap"><table class="k-table">'
        "<thead><tr><th>Message</th><th>Expected</th><th>Actual</th><th>Pass</th></tr></thead>"
        f"<tbody>{body}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def settings_panel_privacy(cfg: dict) -> None:
    with st.container(border=True, key="kcard-settings-wipe"):
        # Every other card on this page opens with a heading; this one started
        # straight into a sentence, so it read as a stray paragraph.
        st.markdown("### Where your words go")
        st.markdown(
            '<p class="k-fine">Local mode runs on this computer. Cloud mode sends your messages to the provider. '
            "Your Talk conversation is saved on this computer only.</p>",
            unsafe_allow_html=True,
        )
        if "wipe-armed" not in st.session_state:
            st.session_state["wipe-armed"] = False
        if st.button("Forget everything and start over", type="secondary"):
            if st.session_state["wipe-armed"]:
                settings.reset()
                st.session_state.clear()
                st.query_params.clear()
                st.rerun()
            st.session_state["wipe-armed"] = True
            st.warning(
                "Press the button again to confirm. This also deletes the diary and saved conversation, "
                "both locks, a background picture and every downloaded model."
            )

    with st.container(border=True, key="kcard-settings-safety"):
        st.markdown("### Safety and responsible AI")
        st.markdown(
            '<p class="k-fine">Every reply is checked before a single word reaches the screen: for crisis '
            "phrases, blocked topics, and how the message actually reads. A reply that fails those checks is "
            "replaced with a safe, hand-written one.</p>",
            unsafe_allow_html=True,
        )
        guardrail_table(moderation.demo())
        # A pipe-separated status line is a debug dump. This says the same
        # three facts in words, in the order a reader cares about them.
        chosen_model = (models.chosen(cfg) or {}).get("name", "none yet")
        st.markdown(
            f'<p class="k-fine">Right now: the output filter is <b>on</b>, reading feelings is '
            f"<b>{esc(sentiment.status())}</b>, and the local model is <b>{esc(chosen_model)}</b>.</p>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<p class="k-fine">Reading messages with: <b>{esc(moderation.engine_label(cfg))}</b>. '
            "The word lists always run. When a model is available it reads the message too and can make "
            "the answer gentler, never more relaxed.</p>",
            unsafe_allow_html=True,
        )
        probe = st.text_input("Type a message to see the guardrail decide", key="safety-probe")
        if probe:
            read = moderation.screen(probe, cfg)
            reasons = " · ".join(read["reasons"][:2])
            st.markdown(
                f'<p class="k-fine">Guardrail says <b>{esc(read["level"])}</b> · {esc(read["engine"])}'
                + (f" · {esc(reasons)}" if reasons else "")
                + "</p>",
                unsafe_allow_html=True,
            )


def screen_settings() -> None:
    maybe_break()
    active = settings_active()
    settings_side(active)
    st.markdown(
        '<div class="settings-head"><div>'
        '<p class="k-fine" style="margin:0">Everything stays on this computer</p>'
        f"<h1>{esc(SETTINGS_TITLES[active])}</h1></div></div>",
        unsafe_allow_html=True,
    )
    cfg = S.cfg
    with st.container(key=f"kview-settings-{active}"):
        if active == "you":
            settings_panel_you(cfg)
        elif active == "lock":
            settings_panel_lock(cfg)
        elif active == "buddy":
            settings_panel_buddy(cfg)
        elif active == "theme":
            settings_panel_theme(cfg)
        elif active == "model":
            settings_panel_model(cfg)
        else:
            settings_panel_privacy(cfg)

def local_panel() -> None:
    st.markdown("**Local models (Hugging Face Transformers)**")
    specs = models.system_specs()
    advice = models.recommend(specs)
    # The advice already names this machine's memory and cores, so printing the
    # specs in front of it said everything twice.
    st.markdown(f'<p class="k-fine">{esc(advice["reason"])}</p>', unsafe_allow_html=True)
    pick = st.selectbox(
        "Choose a model",
        models.ORDER,
        index=models.ORDER.index(advice["id"]),
        format_func=lambda mid: model_label(mid, advice["id"]),
        key="local-pick",
    )
    entry = models.CATALOG[pick]
    installed = models.is_installed(entry)
    col_dl, col_use, col_del = st.columns(3)
    if installed:
        if col_use.button("Use this model", key="local-use"):
            S.cfg = settings.save({"provider": "local", "local_model": pick})
            st.rerun()
        st.caption("Downloads are large. The model runs on this computer only.")
        if col_del.button("Delete", key="local-delete"):
            # Deleting the model the app is using would leave Settings pointing
            # at a folder that no longer exists, so fall back to a cloud provider
            # (which is lite mode without a key) and forget the missing path.
            gone = models.path_for(entry)
            models.remove(entry)
            patch: dict = {}
            if str(S.cfg.get("local_model") or "") == pick:
                patch["local_model"] = ""
            custom = str(S.cfg.get("local_model_path") or "")
            if custom and Path(custom).resolve() == gone.resolve():
                patch["local_model_path"] = ""
            if (S.cfg.get("provider") or "") == "local" and patch:
                patch["provider"] = "gemini"
            if patch:
                S.cfg = settings.save(patch)
            st.rerun()
    else:
        if col_dl.button("Download", key="local-download", type="primary"):
            run_download(entry)
    if not local.available():
        # A copyable command, not a run-on sentence: this line is the one thing
        # on the panel someone has to type exactly.
        st.markdown(
            '<p class="k-fine">Local models need one extra piece installed. Run this once in a '
            "terminal, then reload Kindora:</p>",
            unsafe_allow_html=True,
        )
        # Plain text, not a highlighted snippet: one command does not need
        # token colours, and the highlighter's blue-on-cream was harder to read
        # than the rest of the page.
        st.code(local.INSTALL_COMMAND, language=None)
        st.markdown(f'<p class="k-fine">{esc(local.INSTALL_NOTE)}.</p>', unsafe_allow_html=True)


def save_background(data: bytes) -> None:
    settings.APP_DIR.mkdir(parents=True, exist_ok=True)
    path = settings.APP_DIR / "background.png"
    path.write_bytes(data)
    colour = average_colour(data)
    custom = dict(cfg.get("custom_themes") or {})
    accent = theme.to_hex(theme.mix(theme._rgb(colour), (255, 255, 255), 0.35))
    custom["My Background"] = {"bg": colour, "accent": accent}
    S.cfg = settings.save({"background": path.name, "custom_themes": custom, "theme": "My Background"})


def average_colour(data: bytes) -> str:
    try:
        import io

        from PIL import Image

        image = Image.open(io.BytesIO(data)).convert("RGB").resize((48, 48))
        pixels = list(image.getdata())
        count = max(1, len(pixels))
        return theme.to_hex(tuple(sum(pixel[i] for pixel in pixels) / count for i in range(3)))
    except Exception:
        return "#3a2145"


# ---------------------------------------------------------------- rail dot
# A full-page link reload loses Streamlit's Python session, so the dot remembers
# the panel it came from in the browser's own session storage. This runs in the
# page itself (not an iframe), so it can move the dot the moment the rail paints.
DOT_JS = """
<script>
(function () {
  // The marker is placed by measuring the active row, not by assuming a row
  // height. The rail grows with the text-size setting, and a fixed step left
  // the marker floating between two items as soon as anyone raised it.
  function slot(link) {
    // 11px is the marker's own offset inside the stack, 12px is half its
    // height in shell.css: the sum puts its centre on the row's centre.
    return Math.round(link.offsetTop + link.offsetHeight / 2 - 23);
  }
  function railKey(rail) {
    return "kindora-rail-" + (rail.getAttribute("aria-label") || "rail").toLowerCase().replace(/[^a-z]+/g, "-");
  }
  function boot() {
    var rail = document.querySelector(".k-rail");
    if (!rail) return false;
    var links = Array.prototype.slice.call(rail.querySelectorAll("a.navbtn"));
    if (!links.length) return false;
    var current = links.findIndex(function (a) { return a.classList.contains("on"); });
    if (current < 0) return false;
    var store = railKey(rail);
    var prevRaw = sessionStorage.getItem(store);
    var prev = prevRaw === null ? current : parseInt(prevRaw, 10);
    if (isNaN(prev) || prev < 0 || prev >= links.length) prev = current;
    var dot = rail.querySelector(".rail-dot");
    if (dot) {
      var to = slot(links[current]);
      dot.style.setProperty("--from", slot(links[prev]) + "px");
      dot.style.setProperty("--to", to + "px");
      dot.classList.remove("moving");
      dot.style.transform = "translateY(" + to + "px)";
      if (prev !== current) {
        void dot.offsetWidth;
        dot.classList.add("moving");
      }
    }
    if (!window.__kindoraDotResize) {
      window.__kindoraDotResize = function () {
        var railNow = document.querySelector(".k-rail");
        var dotNow = railNow && railNow.querySelector(".rail-dot");
        var onNow = railNow && railNow.querySelector("a.navbtn.on");
        if (!dotNow || !onNow) { return; }
        var place = slot(onNow);
        dotNow.style.setProperty("--from", place + "px");
        dotNow.style.setProperty("--to", place + "px");
        dotNow.style.transform = "translateY(" + place + "px)";
      };
      window.addEventListener("resize", window.__kindoraDotResize);
    }
    links.forEach(function (a) {
      if (a.dataset.dotBound) return;
      a.dataset.dotBound = "1";
      a.addEventListener("click", function () {
        // Remember where the dot IS, so the next page can slide it from here.
        var from = links.findIndex(function (b) { return b.classList.contains("on"); });
        if (from >= 0) sessionStorage.setItem(store, String(from));
      });
    });
    return true;
  }
  var tries = 0;
  var timer = setInterval(function () {
    if (boot() || ++tries > 40) clearInterval(timer);
  }, 150);

  // Streamlit scrolls any page that has a composer down to its end. An empty
  // Talk screen should open at the top, where the heading and the feelings
  // are, so nudge it back for a moment after it paints.
  var waited = 0, nudged = 0;
  var settle = setInterval(function () {
    waited += 1;
    var main = document.getElementById("stMain");
    var empty = document.querySelector(".empty-center");
    var busy = document.querySelector(".k-msg");
    if (main && empty && !busy && nudged < 8) {
      main.scrollTop = 0;
      nudged += 1;
    }
    if (waited > 30 || nudged >= 8) clearInterval(settle);
  }, 120);
})();
</script>
"""

# Every rail item is a plain link, so clicking one made the browser throw the
# whole page away and build it again: the screen went blank for a moment, then
# the rail, the fonts and every animation replayed on the other side. Streamlit
# already re-runs the script when the address bar changes, so the link can be
# followed in place instead. The href stays exactly as it was, which keeps
# right-click, open-in-new-tab, Back and deep links working.
NAV_JS = """
<script>(function(){
  if (window.__kindoraNav) { return; }
  window.__kindoraNav = true;
  function railLink(node){
    if (!node || !node.closest) { return null; }
    var a = node.closest('a');
    if (!a || !a.closest('.k-rail')) { return null; }
    var href = a.getAttribute('href') || '';
    return href.charAt(0) === '?' ? a : null;
  }
  document.addEventListener('click', function(event){
    // Modified clicks keep their browser meaning: new tab, new window, download.
    if (event.defaultPrevented || event.button !== 0) { return; }
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) { return; }
    var a = railLink(event.target);
    if (!a || !a.getAttribute('href')) { return; }
    var href = a.getAttribute('href');
    event.preventDefault();
    if (href === location.search) { return; }
    // A new view starts at its own top. The page is not thrown away any more,
    // so without this the scroll position would be left wherever the last
    // screen ended, often far down a long diary.
    var main = document.getElementById('stMain');
    if (main) { main.scrollTop = 0; }
    try {
      history.pushState({kindora: href}, '', href);
      window.dispatchEvent(new PopStateEvent('popstate', {state: {kindora: href}}));
    } catch (error) {
      window.location.assign(href);
      return;
    }
    // Push state changed the address bar already, so comparing the URL cannot
    // tell whether Streamlit followed the link. A change in the page itself
    // can: if the screen never redraws, a whole page load still honours the
    // link, which is better than a rail that quietly does nothing.
    if (window.__kindoraNavTimer) { clearTimeout(window.__kindoraNavTimer); }
    if (window.__kindoraNavWatch) { window.__kindoraNavWatch.disconnect(); }
    var followed = false;
    if (window.MutationObserver && main) {
      window.__kindoraNavWatch = new MutationObserver(function () { followed = true; });
      window.__kindoraNavWatch.observe(main, {childList: true, subtree: true});
    }
    window.__kindoraNavTimer = setTimeout(function () {
      window.__kindoraNavTimer = null;
      if (window.__kindoraNavWatch) {
        window.__kindoraNavWatch.disconnect();
        window.__kindoraNavWatch = null;
      }
      if (followed) { return; }
      window.location.assign(href);
    }, 1800);
  }, true);
})();</script>
"""


# ---------------------------------------------------------------- break card
def run_js(code: str) -> None:
    """Run a little page JavaScript, quietly doing nothing on old Streamlit.

    A bare statement such as ``window.kindoraSpeak(...)`` is wrapped in a
    script tag here. Without that wrapper ``st.html`` treats it as text: the
    call was painted into the page instead of run, which is why the buddy
    never spoke and the sound effects were silent. Script blocks that are
    already tagged are passed through untouched.
    """
    body = str(code or "")
    if body.strip() and "<script" not in body.lower():
        body = f"<script>{body}</script>"
    try:
        st.html(body, unsafe_allow_javascript=True)
        return
    except TypeError:
        pass
    try:
        st.html(body)
    except Exception:
        pass


# ---------------------------------------------------------------- sound & voice
# Both run in the browser, on this computer, with nothing sent anywhere:
#   * sound effects are a few oscillators, generated in JavaScript, so there are
#     no audio files to download and none to get wrong;
#   * the voice is the browser's own speech engine, which ships with the OS.
# That matters for a wellbeing app: "your buddy reads your messages aloud" must
# not quietly mean "your messages go to a speech server".
#
# Audio is also the one thing that can be unwelcome. Both switches are explicit,
# the sound effects are quiet, and voice is off until it is asked for.
AUDIO_JS = """
<script>(function(){
  // Streamlit redraws the page on every interaction, so this script runs many
  // times per session. Preferences are refreshed each time, but everything that
  // LISTENS is installed once: a fresh click listener per redraw would play
  // every tick twice, and then three times, and so on.
  window.__kindoraAudio = __PREFS__;
  var forced = {};
  try {
    forced = JSON.parse(localStorage.getItem('kindora-audio-off') || '{}') || {};
  } catch (error) { forced = {}; }
  // The settings file is the authority. A leftover local mute from an older
  // session must not quietly hold sound off after the switch was turned on.
  if (window.__kindoraAudio.sound) { delete forced.sound; } else { forced.sound = true; }
  if (window.__kindoraAudio.voice) { delete forced.voice; } else { forced.voice = true; }
  if (window.__kindoraAudioWired) { return; }
  window.__kindoraAudioWired = true;
  function on(name){
    var prefs = window.__kindoraAudio || {};
    if (forced[name]) { return false; }
    return !!prefs[name];
  }
  var ctx = null;
  function audio(){
    if (ctx) { return ctx; }
    try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (error) { ctx = null; }
    return ctx;
  }
  // Browsers only allow sound after a real interaction, so the context is
  // created on the first click or key press rather than on page load.
  function unlock(){
    var c = audio();
    if (c && c.state === 'suspended') { c.resume(); }
  }
  window.addEventListener('pointerdown', unlock, {once: false, passive: true});
  window.addEventListener('keydown', unlock, {once: false, passive: true});

  // A tiny synth: frequency, length, level and a shape. Nothing in here is a
  // sample, so a "save" sound costs no download at all.
  // One shared output with a compressor on it, so a bright attention chime and
  // a quiet tick can live in the same graph without the loud one clipping.
  var master = null;
  function bus(){
    var c = audio();
    if (!c) { return null; }
    if (master) { return master; }
    master = c.createGain();
    master.gain.value = 1;
    var comp = c.createDynamicsCompressor();
    comp.threshold.value = -18;
    comp.knee.value = 22;
    comp.ratio.value = 6;
    comp.attack.value = 0.004;
    comp.release.value = 0.18;
    master.connect(comp);
    comp.connect(c.destination);
    return master;
  }
  function note(freq, at, duration, level, type){
    var c = audio();
    var out = bus();
    if (!c || !out) { return; }
    var osc = c.createOscillator();
    var gain = c.createGain();
    osc.type = type || 'sine';
    osc.frequency.setValueAtTime(freq, c.currentTime + at);
    gain.gain.setValueAtTime(0, c.currentTime + at);
    gain.gain.linearRampToValueAtTime(level, c.currentTime + at + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + at + duration);
    osc.connect(gain);
    gain.connect(out);
    osc.start(c.currentTime + at);
    osc.stop(c.currentTime + at + duration + 0.02);
  }
  // Every effect is a handful of frequencies. They are louder than the first
  // pass of this file because a sound nobody hears is not a sound, but they are
  // still short, and no single one is a klaxon.
  var RECIPES = {
    tap:    [[700, 0, .055, .050, 'sine']],
    open:   [[520, 0, .09, .055, 'sine'], [784, .055, .11, .050, 'sine']],
    save:   [[620, 0, .09, .070, 'sine'], [930, .065, .15, .060, 'sine']],
    quest:  [[600, 0, .09, .070, 'triangle'], [800, .075, .10, .070, 'triangle'], [1060, .15, .20, .060, 'triangle']],
    breathe:[[330, 0, .55, .045, 'sine'], [440, .18, .50, .030, 'sine']],
    worry:  [[420, 0, .15, .060, 'sine'], [350, .11, .24, .050, 'sine']],
    send:   [[560, 0, .07, .050, 'sine'], [660, .05, .09, .045, 'sine']],
    reply:  [[740, 0, .09, .045, 'sine'], [988, .07, .13, .040, 'sine']],
    toggle: [[880, 0, .05, .040, 'sine']],
    // The crisis chime. Two rising pairs and a settling third: the shape of a
    // doorbell, not of an alarm. It is here to bring a person in the next room,
    // and a frightened teenager should not hear a siren in their own bedroom.
    alarm:  [[784, 0, .30, .105, 'triangle'], [988, .32, .30, .105, 'triangle'],
             [784, .72, .28, .100, 'triangle'], [988, 1.02, .30, .110, 'triangle'],
             [659, 1.44, .70, .115, 'triangle'], [988, 1.44, .70, .045, 'sine']]
  };
  function play(name, delay){
    if (!on('sound')) { return; }
    var shift = Math.max(0, Number(delay) || 0);
    var recipe = RECIPES[name] || RECIPES.tap;
    for (var i = 0; i < recipe.length; i++) {
      note(recipe[i][0], recipe[i][1] + shift, recipe[i][2], recipe[i][3], recipe[i][4]);
    }
  }
  window.kindoraSound = play;

  // A quiet tick on everything you can press. It is one short note and it is the
  // first sign the app is listening, so it is worth hearing on a plain button
  // and not only on the primary one.
  document.addEventListener('click', function(event){
    if (!on('sound')) { return; }
    var target = event.target;
    if (!target || !target.closest) { return; }
    var hit = target.closest(
      'button, [data-testid^="stBaseButton"], .k-rail a, .rail-toggle, .rail-show, .rail-buddy, summary'
    );
    if (hit) { play('tap'); }
  }, true);

  // ---- voice ------------------------------------------------------------
  var spoken = '';
  function pickVoice(){
    if (!window.speechSynthesis) { return null; }
    var voices = window.speechSynthesis.getVoices() || [];
    for (var i = 0; i < voices.length; i++) {
      if (/en[-_]GB/i.test(voices[i].lang) && voices[i].localService) { return voices[i]; }
    }
    for (var j = 0; j < voices.length; j++) {
      if (/^en/i.test(voices[j].lang)) { return voices[j]; }
    }
    return voices[0] || null;
  }
  window.kindoraSpeak = function(text, key, force){
    if ((!force && !on('voice')) || !window.speechSynthesis) { return; }
    var clean = String(text || '').trim();
    if (!clean) { return; }
    // Never repeat the same sentence twice in a row: the buddy rotates its
    // comment, and hearing the same line twice sounds broken. The last line is
    // kept on the window so a redraw cannot make the same line new again.
    var stamp = (key || '') + '|' + clean;
    if (stamp === window.__kindoraSpoken) { return; }
    window.__kindoraSpoken = stamp;
    try { window.speechSynthesis.cancel(); } catch (error) {}
    var line = new SpeechSynthesisUtterance(clean);
    var voice = pickVoice();
    if (voice) { line.voice = voice; line.lang = voice.lang; }
    line.rate = 0.98;
    line.pitch = 1.04;
    line.volume = 0.9;
    window.speechSynthesis.speak(line);
  };
  window.kindoraHush = function(){
    try { window.speechSynthesis.cancel(); } catch (error) {}
    window.__kindoraSpoken = '';
  };
  window.kindoraMute = function(name, off){
    forced[name] = !!off;
    try { localStorage.setItem('kindora-audio-off', JSON.stringify(forced)); } catch (error) {}
    if (off && name === 'voice') { window.kindoraHush(); }
    document.querySelectorAll('.k-audio [data-audio]').forEach(function(button){
      if (button.dataset.audio === name) {
        button.setAttribute('aria-pressed', off ? 'false' : 'true');
        button.classList.toggle('off', !!off);
      }
    });
  };
  if (window.speechSynthesis && !window.__kindoraVoicesReady) {
    window.__kindoraVoicesReady = true;
    // Some engines load their voice list late; this warms it up.
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = function(){};
  }
})();</script>
"""

def audio_prefs() -> tuple[bool, bool]:
    """(sound effects, buddy voice) from the settings file."""
    return bool(cfg.get("sound", True)), bool(cfg.get("voice", False))


def install_audio() -> None:
    """Make sure the sound and voice helpers exist for this run."""
    sound, voice = audio_prefs()
    prefs = json.dumps({"sound": sound, "voice": voice})
    run_js(AUDIO_JS.replace("__PREFS__", prefs))


def flush_audio() -> None:
    """Play whatever this run asked for, once, at the end of the page.

    Events are collected while the page is being built and played at the end,
    because a sound is a reaction to the screen, not part of drawing it. They
    are also kept across a rerun: a click that calls st.rerun() never paints the
    page it was on, so a sound emitted before the rerun would simply be lost.
    """
    queue = list(S.get("sfx_queue") or [])
    say = S.get("say")
    S.sfx_queue = []
    S.say = ""
    if S.pop("hush", False):
        run_js("window.kindoraHush&&kindoraHush();")
    for index, effect in enumerate(queue[-4:]):
        # 0.22s apart: two short notes read as "sent, then answered" rather
        # than as one thicker note.
        run_js(
            f"window.kindoraSound&&kindoraSound({json.dumps(str(effect))},"
            f"{index * 0.22:.2f});"
        )
    if say:
        run_js(
            f"window.kindoraSpeak&&kindoraSpeak({json.dumps(str(say))},"
            f"{json.dumps(str(S.get('say_key') or ''))},{'true' if S.get('say_force') else 'false'});"
        )
        S.say_key = ""
        S.say_force = False


def sound(name: str) -> None:
    """Ask for a sound effect. It plays at the end of this, or the next, run."""
    queue = list(S.get("sfx_queue") or [])
    queue.append(str(name))
    S.sfx_queue = queue[-4:]


def ask_voice(text: str, key: str = "", force: bool = False) -> None:
    """Ask the buddy to say something, if voice is switched on.

    `force` is for the "Hear it" buttons: a person who asks to hear the voice
    should hear it, even before they have turned it on permanently.
    """
    if not str(text or "").strip():
        return
    S.say = str(text)
    S.say_key = key or str(time.time())
    S.say_force = bool(force)


# ---------------------------------------------------------------- the pet
# What the buddy says, by screen. Each line is something a thoughtful friend
# could say while looking over your shoulder: one observation, one small offer,
# never a nag. The comment follows what is actually on screen, so it is useful
# rather than decorative.
PET_LINES: dict[str, list[tuple[str, str]]] = {
    "moodscape": [
        ("happy", "Hi, I'm your buddy. Tap a feeling, or type it in your own words."),
        ("curious", "No rush. Tap a feeling, or type it in your own words."),
        ("happy", "The bar chart is today only. Nothing here is a streak to keep."),
        ("listening", "A mood is information, not a verdict. You can change your mind mid-tap."),
        ("curious", "If typing feels easier than tapping, that works exactly the same."),
    ],
    "talk": [
        ("listening", "I am listening. Short sentences are fine, even one word."),
        ("curious", "You can ask me for homework help too, not only feelings."),
        ("listening", "This conversation stays saved on this computer so you can pick it up again."),
    ],
    "diary": [
        ("listening", "Nobody else can open this. The lock asks again after five minutes."),
        ("happy", "Ugly handwriting, half sentences, one word: all allowed."),
    ],
    "rewrite": [
        ("curious", "Paste the message that stung. We will make it kinder, not blander."),
        ("listening", "For yourself, or for a friend. Both count."),
    ],
    "share": [
        ("curious", "Before you forward it: what is it asking you to feel?"),
        ("listening", "I check the pressure in a message, not whether the topic is true."),
    ],
    "quests": [
        ("happy", "One small thing, offline. No timer, no streak, no penalty."),
        ("curious", "Swap as many times as you like. Swapping is not failing."),
    ],
    "settings": [
        ("listening", "Your birthday and country only choose my words and your helplines."),
        ("curious", "Anything here can change later. Nothing is permanent."),
    ],
}

# Saying one thing per second of typing would be unbearable, so the line holds
# for a while and only moves on when something actually happened.
PET_EVENT_SECONDS = 14


def pet_comment() -> tuple[str, str]:
    """The buddy's current expression and line, following the real screen.

    A fresh event (a saved mood, a finished quest) wins for a few seconds, so
    the buddy reacts to what just happened. Otherwise the line fits the view
    and quietly rotates, staying put while the person types.
    """
    event = S.get("pet_event") or {}
    if event and time.time() - float(event.get("at") or 0) < PET_EVENT_SECONDS:
        return event.get("expr") or "happy", event.get("text") or ""

    # The first thing the buddy says in a session is its introduction. A tip
    # chosen at random would make it arrive mid-thought, already advising
    # someone it has not said hello to yet.
    if not S.get("pet_intro_done"):
        S.pet_intro_done = True
        return "happy", "Hi, I'm your buddy."

    if S.view == "moodscape":
        if S.get("crisis"):
            return "listening", "I am right here. The numbers above are real people, free to call."
        if S.weather:
            return "happy", "Saved. One check-in is enough for today."
        if S.mood and S.mood_result:
            return "curious", "Pick a closer word under the tile if the big one is not quite it."
    if S.view == "talk" and S.msgs:
        if S.note:
            return "listening", "That reply was checked before you saw it. I would rather be careful."
        return "listening", "Take your time. I am not going anywhere."
    if S.view == "quests" and S.get("quest_result"):
        return "celebrating", "That counted. Nothing to keep up tomorrow."

    lines = PET_LINES.get(S.view) or PET_LINES["moodscape"]
    # A slow rotation: a new line every 40 seconds, so it never flickers while
    # someone is reading or typing.
    slot = int(time.time() // 40) % len(lines)
    return lines[slot]


def pet_say(expr: str, text: str) -> None:
    """Make the buddy react to something that just happened."""
    S.pet_event = {"expr": expr, "text": text, "at": time.time()}


# One short line per view, said only when the person moves to it. It is the
# difference between a mascot that idles and a companion that noticed you went
# somewhere. The first screen of a session is silent: arriving should not be
# greeted with a shout.
VIEW_HELLO = {
    "moodscape": ("curious", "Back to the weather map. One check-in is enough."),
    "talk": ("listening", "Here when you are. Short sentences are fine."),
    "diary": ("happy", "The page is yours. Nothing here is scored."),
    "rewrite": ("curious", "Paste the message. We will make it kinder, not blander."),
    "share": ("curious", "Before you forward it: what is it asking you to feel?"),
    "quests": ("happy", "Small things count. Swapping is not failing."),
}


def view_hello() -> None:
    """React once when the view changes, not on every redraw."""
    seen = str(S.get("seen_view") or "")
    if S.view == seen:
        return
    S.seen_view = S.view
    line = VIEW_HELLO.get(S.view)
    if seen and line:
        pet_say(*line)


PET_JS = """
<script>(function(){
  var KEY = 'kindora-pet-v1';
  // One shared state object, so a redraw reuses the same element reference
  // instead of stacking another set of listeners on top of the last one.
  var state = window.__kindoraPetState || (window.__kindoraPetState = {el: null});
  function clamp(n, lo, hi){ return Math.max(lo, Math.min(hi, n)); }
  // Where the buddy is allowed to live. The rail runs down the left on a wide
  // window and across the top on a phone, and Talk keeps a chat bar at the
  // bottom, so each of those becomes a wall. Without this the buddy can be
  // dragged somewhere it is invisible and then stay there after a reload.
  function walls(){
    var left = 6, top = 6, bottom = 6;
    var rail = document.querySelector('.k-rail');
    // While the rail is tucked away it is still in the page, just translated
    // off screen, so its box would report a wall at the left edge. The class
    // is the truth: when the rail is away, the whole window is free.
    var away = document.documentElement.classList.contains('rail-away');
    if (rail && !away) {
      var box = rail.getBoundingClientRect();
      if (box.width && box.height) {
        if (box.top < 4 && box.height < 120) { top = box.bottom + 6; }
        else if (box.left < 4) { left = box.right + 6; }
      }
    }
    var bar = document.querySelector('[data-testid="stBottom"]');
    if (bar) {
      var barBox = bar.getBoundingClientRect();
      if (barBox.height) { bottom = barBox.height + 6; }
    }
    return {left: left, top: top, bottom: bottom};
  }
  function place(el, x, y){
    if (!isFinite(x) || !isFinite(y)) { return; }
    var edge = walls();
    put(el, x, y, edge);
    // Never flip mid-drag: the hand is holding the character, not the bubble.
    if (!el.classList.contains('dragging')) { settle(el); }
  }
  function put(el, x, y, edge){
    var w = el.offsetWidth || 190, h = el.offsetHeight || 110;
    var maxX = Math.max(edge.left, window.innerWidth - w - 6);
    var maxY = Math.max(edge.top, window.innerHeight - h - edge.bottom);
    el.style.left = clamp(x, edge.left, maxX) + 'px';
    el.style.top = clamp(y, edge.top, maxY) + 'px';
    el.style.right = 'auto';
    el.style.bottom = 'auto';
  }
  /* The bubble opens towards the middle of the window: to the right of the
     character while it is on the left half, to its left once it is on the right.
     Only a class changes — the character does not move, because the bubble is
     positioned against it rather than laid out beside it. */
  function settle(el){
    var body = el.querySelector('.k-pet-body');
    if (!body) { return; }
    var spot = body.getBoundingClientRect();
    if (!spot.width) { return; }
    el.classList.toggle('leftish', spot.left + spot.width / 2 < window.innerWidth / 2);
  }
  function read(){
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) { return null; }
      var spot = JSON.parse(raw);
      if (spot && typeof spot.x === 'number' && typeof spot.y === 'number') { return spot; }
    } catch (error) {}
    return null;
  }
  function keep(x, y){
    try { localStorage.setItem(KEY, JSON.stringify({x: Math.round(x), y: Math.round(y)})); } catch (error) {}
  }
  // Put the buddy back where it belongs after the rail hides, the window
  // resizes, or a rail link swaps the page in place.
  function replaceNow(){
    var el = state.el;
    if (!el || !el.isConnected) { return; }
    // An unset style means the buddy is still where CSS put it, in the
    // bottom-right corner. Reading that as 0 used to throw it into the
    // top-left, underneath the rail, where it could not be grabbed or moved.
    var box = el.getBoundingClientRect();
    var x = el.style.left ? parseFloat(el.style.left) : box.left;
    var y = el.style.top ? parseFloat(el.style.top) : box.top;
    if (!isFinite(x) || !isFinite(y)) { return; }
    place(el, x, y);
  }
  function adopt(el){
    state.el = el;
    if (el.dataset.petAdopted !== '1') {
      el.dataset.petAdopted = '1';
      var home = read();
      if (home) { place(el, home.x, home.y); }
      else { settle(el); }
    }
    // The small x on the bubble dismisses that line for this tab; it never
    // hides the buddy. A new line from the buddy speaks up again.
    try {
      sessionStorage.removeItem('kindora-pet-hidden');
      var quietLine = sessionStorage.getItem('kindora-pet-quiet') || '';
      var line = el.querySelector('.k-pet-bubble p');
      if (quietLine && line && line.textContent === quietLine) { el.classList.add('quiet'); }
    } catch (error) {}
    // The switch above Settings is the lasting choice, and it is a saved setting
    // now, so its class on the root element outranks the bubble-only x here.
    if (document.documentElement.classList.contains('buddy-away')) { el.style.display = 'none'; }
  }
  // The drag and click handlers live on the document, not on the buddy. A rerun
  // replaces the buddy's element, and handlers bound to the old one die with it.
  // That left a moment where grabbing the buddy did nothing, because the redrawn
  // one had no listeners until this script ran again. A single document listener
  // looks the buddy up at the moment of the press, so it works either way.
  var grab = null;
  function wire(){
    if (window.__kindoraPetWired) { return; }
    window.__kindoraPetWired = true;
    document.addEventListener('pointerdown', function(event){
      if (event.target.closest('.k-pet-x')) { return; }
      var body = event.target.closest('.k-pet-body');
      var el = body ? body.closest('.k-pet') : null;
      if (!el) { return; }
      var box = el.getBoundingClientRect();
      grab = {el: el, dx: event.clientX - box.left, dy: event.clientY - box.top, moved: false};
      el.classList.add('dragging');
      try { el.setPointerCapture(event.pointerId); } catch (error) {}
      event.preventDefault();
    }, true);
    document.addEventListener('pointermove', function(event){
      if (!grab) { return; }
      if (!grab.el.isConnected) { grab = null; return; }
      grab.moved = true;
      place(grab.el, event.clientX - grab.dx, event.clientY - grab.dy);
    }, true);
    function release(event){
      if (!grab) { return; }
      var el = grab.el;
      var moved = grab.moved;
      grab = null;
      if (!el || !el.isConnected) { return; }
      var box = el.getBoundingClientRect();
      // Remember where it was let go, so it is still there next time.
      keep(box.left, box.top);
      el.classList.remove('dragging');
      place(el, box.left, box.top);
      // A drag ends with a click event. Swallow that one, or letting go would
      // also toggle the bubble.
      if (moved) { el.dataset.dragged = '1'; }
      try { el.releasePointerCapture(event.pointerId); } catch (error) {}
    }
    document.addEventListener('pointerup', release, true);
    document.addEventListener('pointercancel', release, true);
    document.addEventListener('click', function(event){
      var el = event.target.closest('.k-pet');
      if (!el) { return; }
      if (event.target.closest('.k-pet-x')) {
        // The x closes the speech bubble only. The buddy stays on screen and
        // only the rail's Hide buddy switch can make it go away.
        el.classList.add('quiet');
        try {
          var line = el.querySelector('.k-pet-bubble p');
          sessionStorage.setItem('kindora-pet-quiet', line ? line.textContent : '');
        } catch (error) {}
        return;
      }
      if (el.dataset.dragged === '1') { delete el.dataset.dragged; return; }
      // A plain click brings the speech bubble back and opens the question box.
      // Dragging still moves the buddy; a click is a person turning to it and
      // saying something. The hidden button reruns the app where it stands, so
      // the conversation survives; the URL is only the no-script fallback.
      el.classList.remove('quiet');
      try { sessionStorage.removeItem('kindora-pet-quiet'); } catch (error) {}
      var trigger = document.querySelector('.st-key-ask-trigger button');
      if (trigger) { trigger.click(); return; }
      try {
        var url = new URL(window.location.href);
        url.searchParams.set('ask', '1');
        window.location.href = url.toString();
      } catch (error) {
        window.location.search = 'ask=1';
      }
    }, true);
    window.addEventListener('resize', replaceNow);
    document.addEventListener('kindora:rail', function(){ setTimeout(replaceNow, 30); });
  }
  // Streamlit rebuilds the page on every rerun, so the buddy is adopted again
  // whenever it appears rather than polling forever.
  function scan(){
    var el = document.querySelector('.k-pet');
    if (!el) { return; }
    adopt(el);
    // The page is drawn in pieces, so the buddy can be measured before it has
    // a size. Re-checking here costs nothing and puts the bubble on the right
    // side once the layout exists.
    if (!el.classList.contains('dragging')) { settle(el); }
  }
  scan();
  wire();
  // The element can arrive a moment after the script, because the page is drawn
  // in pieces. A short poll catches that; the observer catches later redraws.
  // Both are installed once per page: this script runs again on every rerun.
  if (window.__kindoraPetWatched) { return; }
  window.__kindoraPetWatched = true;
  var tries = 0;
  var timer = setInterval(function(){
    scan();
    if (++tries > 30) { clearInterval(timer); }
  }, 200);
  if (window.MutationObserver && document.body) {
    new MutationObserver(scan).observe(document.body, {childList: true, subtree: true});
  }
})();</script>
"""

def pet_dock() -> None:
    """Draw the draggable buddy over the page.

    It is drawn per run so its line always matches the screen, and its position
    is kept in this browser, not in the settings file: where a mascot sits is
    nobody's business but the person using it.
    """
    if lock.enabled(lock.APP) and not S.get("unlocked"):
        return
    if S.get("crisis") or S.screen in ("welcome", "lock"):
        return
    expr, text = pet_comment()
    if not text:
        return
    event = S.get("pet_event") or {}
    # A fresh event earns a small hop and a brighter halo. It is a CSS class,
    # not a second animation system: the figure keeps its float and adds one
    # beat, then the page settles.
    fresh = bool(event) and time.time() - float(event.get("at") or 0) < 6
    with st.container(key="kpet-dock"):
        st.markdown(
            f'<div class="k-pet say{" fresh" if fresh else ""}" role="status" aria-live="polite">'
            f'<div class="k-pet-body" aria-hidden="true">{buddy_avatar(expr, "pet-svg")}</div>'
            f'<div class="k-pet-bubble"><b>{esc(buddy_name())}</b><p>{esc(text)}</p>'
            '<button class="k-pet-x" type="button" aria-label="Hide this message" title="Hide message">×</button>'
            "</div></div>",
            unsafe_allow_html=True,
        )
    run_js(PET_JS)


def next_break_quest() -> tuple[str, tuple[str, str, str]]:
    category = features.choose_category(S.learner, S.mood, S.recent)
    return category, features.quest_for(category, S.quest_index)

@st.dialog("Time to take a break")
def break_card() -> None:
    rec = S.session
    now = time.time()
    category, quest = next_break_quest()
    st.markdown(
        "**Hey there — you have been on the screen for an hour.**"
        "\n\nYour eyes and your brain would probably enjoy a pause. Nothing here is a test, and "
        "you are not behind on anything."
    )
    st.markdown(
        f"**One offline quest while you stretch:**\n\n### {quest[0]}\n{quest[1]}"
    )
    st.caption("This quest stays on this computer. No timer, no streak, no penalty for skipping.")
    if st.button("Take me to the quest", type="primary", use_container_width=True):
        S.quest = quest
        S.quest_category = category
        S.quest_result = ""
        S.suggestion = None
        rec["break_due"] = now + BREAK_AFTER
        rec["break_open"] = False
        go(view="quests")
    if st.button("Snooze for 15 minutes", use_container_width=True):
        rec["break_due"] = now + BREAK_SNOOZE
        rec["break_open"] = False
        rerun_app()
    if st.button("I'm stepping away from the screen", use_container_width=True):
        rec["break_due"] = now + BREAK_AFTER
        rec["break_open"] = False
        go(view="moodscape")


def watch_for_break(rec: dict, now: float) -> None:
    """A hidden button that the page clicks when the hour is up.

    Streamlit only reruns when something happens, so without this the break
    card would wait for the next click. The timer is armed from the session's
    own clock, which survives moving between views.
    """
    remaining_ms = int(max(1.0, float(rec["break_due"]) - now) * 1000)
    with st.container(key="break-check"):
        if st.button("Break check", key="break-check-btn"):
            rec["break_open"] = True
            st.rerun()
    st.markdown(
        "<style>.st-key-break-check{position:fixed;left:-9999px;bottom:0;width:1px;height:1px;"
        "overflow:hidden;opacity:0}</style>",
        unsafe_allow_html=True,
    )
    run_js(
        "<script>(function(){"
        f"var wait={remaining_ms};"
        "if(window.__kindoraBreak){clearTimeout(window.__kindoraBreak);}"
        "window.__kindoraBreak=setTimeout(function(){"
        "var button=document.querySelector('.st-key-break-check button');"
        "if(button){button.click();}"
        f"}},wait);"
        "})();</script>"
    )


def maybe_break() -> None:
    rec = S.session
    now = time.time()
    if now >= float(rec.get("break_due") or 0):
        rec["break_open"] = True
    if rec.get("break_open"):
        break_card()
        return
    if lock.enabled(lock.APP) and not rec.get("unlocked"):
        return
    watch_for_break(rec, now)


def ask_open() -> bool:
    """Is the buddy's question box open?

    Two ways in: the hidden button the buddy clicks (which keeps the session
    and the conversation), and an ?ask=1 link, which still works if scripts do
    not run.
    """
    if S.get("ask_open"):
        return True
    return str(st.query_params.get("ask") or "") in ("1", "true", "yes")


def open_ask() -> None:
    S.ask_open = True


def close_ask() -> None:
    """Close the box, keeping the session token and the view it was asked on."""
    S.ask_open = False
    keep = {key: value for key, value in st.query_params.items() if key != "ask"}
    try:
        st.query_params.from_dict(keep)
    except Exception:
        try:
            del st.query_params["ask"]
        except Exception:
            pass


def ask_panel() -> None:
    """`Hi, I'm your buddy · I'll keep you company` - and a box to actually do it in.

    It is deliberately small: one line, one input, one button. The answer is
    given in Talk, where the conversation, the moderation and the safety card
    already live, so a question asked from the corner gets exactly the same
    treatment as one typed into the chat.
    """
    if not ask_open():
        return
    st.markdown('<div class="k-ask-backdrop" aria-hidden="true"></div>', unsafe_allow_html=True)
    with st.container(border=True, key="kcard-ask"):
        st.markdown(
            '<div class="k-ask">'
            f'<div class="k-ask-svg" aria-hidden="true">{buddy_avatar("curious", "ask-svg")}</div>'
            "<div><b>Hi, I'm your buddy&nbsp; I'll keep you company</b>"
            '<p class="k-fine">Homework, a feeling, something you do not want to say out loud to a person '
            "yet. I will take it to Talk so the answer is kept in one place.</p></div></div>",
            unsafe_allow_html=True,
        )
        question = st.text_input(
            "Your question",
            key="ask-text",
            max_chars=400,
            placeholder="ask me anything…",
            label_visibility="collapsed",
        )
        col_ask, col_no = st.columns([1, 1])
        if col_ask.button("Ask", key="ask-send", type="primary", use_container_width=True):
            text = (question or "").strip()
            if text:
                S.pending_ask = text
                close_ask()
                go(view="talk")
            else:
                st.rerun()
        if col_no.button("Not now", key="ask-close", use_container_width=True):
            close_ask()
            st.rerun()


# ---------------------------------------------------------------- screen switch
# Installed before anything draws a rail link, so even the first click of a
# session is handled in place instead of reloading the whole page.
run_js(NAV_JS)
install_audio()
screen = S.screen
if screen == "welcome":
    screen_welcome()
elif screen == "setup":
    screen_setup()
elif screen == "done":
    if lock.enabled(lock.APP) and not S.unlocked:
        screen_lock()
    else:
        screen_done()
elif lock.enabled(lock.APP) and not S.unlocked:
    # The app is set up, but this browser session has not opened it yet.
    screen_lock()
elif screen == "settings":
    screen_settings()
else:
    rail()
    ask_panel()
    if not S.crisis:
        maybe_break()
    with st.container(key=f"kview-{S.view}"):
        if S.crisis:
            show_crisis(S.crisis)
        elif S.view == "talk":
            view_talk()
        elif S.view == "diary":
            view_diary()
        elif S.view == "rewrite":
            view_rewrite()
        elif S.view == "share":
            view_share()
        elif S.view == "quests":
            view_quests()
        else:
            view_moodscape()
    view_hello()
    pet_dock()
    # The amber card is a dialog, so it has to be opened from the page that is
    # already drawn: closing it returns to the same screen, with the chat intact.
    one_shot_dialog("support_people", people_dialog)
    one_shot_dialog("support_open", support_card)
    one_shot_dialog("breathe_open", breathe_card)

# Anything this run asked to hear is played once the page is drawn.
flush_audio()


def rail_script() -> None:
    """Slide the rail dot from the old item to the new one.

    Running inline JavaScript needs `unsafe_allow_javascript`, which newer
    Streamlit has and older copies do not. Without it the dot simply appears
    in the right place instead of sliding, so the app still works.
    """
    run_js(DOT_JS)


rail_script()
