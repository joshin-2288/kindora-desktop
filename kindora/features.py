"""The small offline features: feelings, moods, quests, checks."""
from __future__ import annotations

import random
import re

CATEGORIES = ["creative", "sensory", "gentle_movement", "kindness", "reflection"]

FEELINGS = {
    "Overstimulated": ["restless", "noisy-brained", "jumpy"],
    "Drained": ["tired", "bored", "unmotivated", "overloaded"],
    "Frustrated": ["annoyed", "left out", "embarrassed", "treated unfairly"],
    "Foggy": ["confused", "distracted", "numb-ish"],
    "Calm": ["peaceful", "content", "grateful"],
    "Lonely": ["missing someone", "unseen", "on my own"],
    "Excited": ["buzzing", "energised", "can't sit still"],
}

WEATHER = {
    "Calm": "Clear skies",
    "Foggy": "Foggy",
    "Drained": "Partly cloudy",
    "Overstimulated": "Stormy",
    "Frustrated": "Stormy",
    "Lonely": "Quiet drizzle",
    "Excited": "Bright sun",
}
WEATHER_ICON = {
    "Clear skies": "☀", "Partly cloudy": "⛅", "Foggy": "🌫", "Stormy": "⛈",
    "Quiet drizzle": "🌦", "Bright sun": "🌞",
}

QUESTS = [
    ("Tiny comic", "Draw a three-panel comic about an object having a surprising day.", "creative"),
    ("Shape hunt", "Find five interesting shapes in this room and sketch them.", "creative"),
    ("One-minute remix", "Hum a tune, then change one part to make it your own.", "creative"),
    ("Texture detective", "Notice three textures nearby and describe each with one fun word.", "sensory"),
    ("Window colours", "Look through a window and count five different shades or colours.", "sensory"),
    ("Sound layers", "Close your eyes and notice the nearest, middle, and farthest sound.", "sensory"),
    ("Desk stretch", "Roll your shoulders, reach up gently, then shake out your hands.", "gentle_movement"),
    ("Slow-motion reset", "Walk slowly around the room once, noticing each step.", "gentle_movement"),
    ("Wall reach", "Stand by a wall and do three gentle side reaches. Stop if anything hurts.", "gentle_movement"),
    ("Paper thank-you", "Write a short thank-you note on paper for someone you know.", "kindness"),
    ("Helpful surprise", "Do one tiny helpful indoor task without needing praise.", "kindness"),
    ("Kind thought", "Write one kind sentence you would say to a friend who had your day.", "kindness"),
    ("Three small wins", "Write three tiny things you handled today, even imperfectly.", "reflection"),
    ("Weather report", "Describe your mood as weather, then add what might help it shift.", "reflection"),
    ("Tomorrow note", "Write one gentle reminder your tomorrow-self might need.", "reflection"),
]

_EMAIL = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
_PHONE = re.compile(r"(?:\+?\d[\s().-]*){7,15}")
_MYNAME = re.compile(r"\b(?:my name is|i am called|call me)\s+[A-Z][a-z]+\b", re.IGNORECASE)
# A date is not a phone number, even though both are digits and punctuation.
_DATE = re.compile(
    r"^\s*(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})(?:[ T]\d{1,2}(?::\d{2})?)?\s*$"
)


def _phone_or_date(match: re.Match) -> str:
    found = match.group(0)
    if _DATE.match(found):
        return found
    return "[phone removed]" if len(re.sub(r"\D", "", found)) >= 7 else found


def scrub(text: str) -> str:
    """Remove contact details before any text goes to a model."""
    out = _EMAIL.sub("[email removed]", str(text or ""))
    out = _PHONE.sub(_phone_or_date, out)
    out = _MYNAME.sub("[name removed]", out)
    return out


def share_analysis(text: str) -> dict:
    t = str(text or "")
    tactics: list[dict] = []

    def add(name: str, phrase: str) -> None:
        if not any(x["name"] == name for x in tactics):
            tactics.append({"name": name, "short_phrase": phrase})

    if re.search(r"\b(urgent|immediately|right now|before it is deleted|last chance|act now)\b", t, re.I):
        add("fake urgency", "It pushes you to act before thinking.")
    if re.search(r"\b(scared|terrifying|danger|warning|you will regret|bad luck)\b", t, re.I):
        add("fear", "It may use fear to make sharing feel necessary.")
    if re.search(r"\b(doctors?|scientists?|government|police)\b.*\b(say|confirm|hide|don.t want you to know)\b", t, re.I):
        add("fake authority", "It borrows authority without a clear source.")
    if re.search(r"\b(everyone|viral|all your friends)\b.*\b(shar|send|forward)", t, re.I):
        add("everyone is sharing", "Popularity is used as proof.")
    if re.search(r"\b(free|guaranteed|100%|win|miracle|secret trick)\b", t, re.I):
        add("too-good-to-be-true", "The promise may be designed to stop careful checking.")
    if re.search(r"\b(shocking|heartbreaking|unbelievable|you won.t believe)\b", t, re.I):
        add("emotional bait", "Strong feelings may be used to earn a quick reaction.")
    # Only a message that actually makes a claim can be hiding its source.
    # "I love football" has nothing to source, so it is not flagged.
    makes_claim = re.search(
        r"\b(study|research|report|news|article|doctors?|scientists?|experts?|government|official|"
        r"cure|danger|banned|warning|proven|secret)\b",
        t,
        re.I,
    )
    named_source = re.search(
        r"https?://|source:|\baccording to\b|\b(WHO|CDC|NASA|Reuters|BBC|AP|PTI|ANI|UNICEF)\b", t
    )
    if makes_claim and not named_source:
        add("hidden source", "It is hard to see who made the claim.")
    if re.search(r"[A-Z]{8,}", t) or re.search(r"forward (?:this )?to \d+ (?:people|friends)", t, re.I):
        add("fake urgency", "Capital letters or forwarding demands create pressure.")
    return {
        "tactics": tactics[:4],
        "questions": ["Who made this?", "Can I find it somewhere trustworthy?", "Why do they want me to share it?"],
        "summary": (
            "This message has persuasion signals worth pausing on. That does not prove it is true or false."
            if tactics
            else "No strong pressure signal stood out, but it is still smart to check the source before sharing."
        ),
    }


def detect_feeling(text: str) -> dict:
    """Read a feeling from words someone typed, without asking them to pick.

    Returns the closest mood, the closer word when one fits, and the phrase
    that gave it away, so the app can say why it guessed. Nothing here needs a
    model, which means typing how you feel works in lite mode too.
    """
    low = " " + re.sub(r"\s+", " ", str(text or "").lower()) + " "
    rules = [
        # (mood, closer word, pattern)
        ("Overstimulated", "noisy-brained", r"\b(too much|overwhelm\w*|noisy|can'?t focus|too loud|everything at once|spinning)\b"),
        ("Overstimulated", "restless", r"\b(restless|jumpy|can'?t sit|wired|buzzing out)\b"),
        ("Drained", "tired", r"\b(tired|exhaust\w*|no energy|knackered|drained|sleepy)\b"),
        ("Drained", "unmotivated", r"\b(can'?t be bothered|unmotivated|lazy|cba|no motivation|bored)\b"),
        ("Drained", "overloaded", r"\b(overloaded|burnt out|burned out|burnout|too many things)\b"),
        ("Frustrated", "annoyed", r"\b(annoy\w*|angry|mad|irritat\w*|frustrat\w*|fed up)\b"),
        ("Frustrated", "left out", r"\b(left out|ignored|excluded|no one asked|not picked)\b"),
        ("Frustrated", "treated unfairly", r"\b(unfair|not fair|blamed|wrongly)\b"),
        ("Foggy", "confused", r"\b(confus\w*|don'?t understand|no idea|lost|unclear)\b"),
        ("Foggy", "numb-ish", r"\b(numb|blank|nothing|empty|flat)\b"),
        ("Lonely", "on my own", r"\b(lonely|alone|by myself|no one|nobody|miss(?:ing)? (?:my |a )?(?:friend|friends|family|mum|mom|dad))\b"),
        ("Lonely", "unseen", r"\b(unseen|invisible|not noticed|forgotten)\b"),
        ("Calm", "peaceful", r"\b(calm|peaceful|relaxed|chill|quiet|settled)\b"),
        ("Calm", "content", r"\b(fine|okay|ok|good|grateful|content|happy with)\b"),
        ("Excited", "buzzing", r"\b(excited|excit\w*|can'?t wait|buzzing|hyped|pumped)\b"),
        ("Excited", "energised", r"\b(energis\w*|energiz\w*|full of energy|awake)\b"),
    ]
    for mood, word, pattern in rules:
        match = re.search(pattern, low)
        if match:
            return {"mood": mood, "word": word, "signal": match.group(0).strip()}
    return {"mood": "", "word": "", "signal": ""}


def emotion_scores(text: str, selected: str = "") -> list[dict]:
    low = str(text or "").lower()
    scores = {name: 0.12 for name in FEELINGS}
    rules = {
        "Calm": r"calm|fine|peace|good|content|grateful|relaxed|okay",
        "Foggy": r"confus|fog|distract|blank|numb|unsure",
        "Drained": r"tired|exhaust|drain|bored|no energy|overload",
        "Overstimulated": r"noisy|too much|jumpy|restless|overstim|crowd",
        "Frustrated": r"angry|annoy|frustrat|unfair|embarrass|left out",
        "Lonely": r"lonely|alone|ignored|unseen|miss|no friends|left out",
        "Excited": r"excit|happy|buzz|energis|energiz|can't wait|cant wait",
    }
    for name, pattern in rules.items():
        if re.search(pattern, low):
            scores[name] += 0.65
    if selected in scores:
        scores[selected] += 0.35
    total = sum(scores.values())
    rows = [{"label": k, "score": v / total} for k, v in scores.items()]
    return sorted(rows, key=lambda x: -x["score"])


def emotion_counts(log: list[dict]) -> list[dict]:
    """How often each feeling was saved, biggest first, one row per feeling.

    The mood log only lives for one session, so the chart is a picture of
    today, not a history the app keeps.
    """
    tally: dict[str, int] = {}
    for item in log or []:
        if not isinstance(item, dict):
            continue
        mood = str(item.get("mood") or "")
        if mood in FEELINGS:
            tally[mood] = tally.get(mood, 0) + 1
    top = max(tally.values(), default=0)
    return [
        {"mood": mood, "count": count, "share": count / top if top else 0}
        for mood, count in sorted(tally.items(), key=lambda pair: (-pair[1], pair[0]))
    ]


def demo_mood_log() -> list[dict]:
    """A labelled sample week, so the chart can be shown before anything is saved."""
    return [{"mood": item["mood"], "feeling": ""} for item in demo_week()]


def _learner_state(state: dict, mood: str) -> dict:
    row = state.setdefault(mood, {})
    for category in CATEGORIES:
        row.setdefault(category, {"alpha": 1, "beta": 1})
    return row


def choose_category(state: dict, mood: str, recent: list[str]) -> str:
    row = _learner_state(state, mood)
    allowed = list(CATEGORIES)
    # Two of the same in a row is the one thing that makes the next quest feel
    # repetitive. Keep the exclusion for every mood: re-adding kindness for
    # "Calm" here used to undo it and hand back a third kindness quest.
    if len(recent) >= 2 and recent[-1] == recent[-2]:
        allowed = [c for c in allowed if c != recent[-1]] or list(CATEGORIES)
    return max(allowed, key=lambda c: random.betavariate(row[c]["alpha"], row[c]["beta"]))


def learner_update(state: dict, mood: str, category: str, action: str) -> None:
    row = _learner_state(state, mood)
    if action == "done":
        row[category]["alpha"] += 1
    elif action == "swap":
        row[category]["beta"] += 1


def why_quest(state: dict, mood: str, category: str) -> str:
    row = _learner_state(state, mood)[category]
    done = row["alpha"] - 1
    if done:
        word = category.replace("_", " ")
        return f"You finished {done} {word} quest{'s' if done != 1 else ''} when {mood.lower()}, so I picked another one."
    return "Trying something new to learn what fits you."


def quest_for(category: str, index: int) -> tuple[str, str, str]:
    pool = [q for q in QUESTS if q[2] == category] or list(QUESTS)
    return pool[int(index) % len(pool)]


def demo_week() -> list[dict]:
    moods = ["Calm", "Drained", "Foggy", "Calm", "Frustrated", "Overstimulated", "Calm"]
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return [
        {"day": day, "mood": moods[i], "weather": WEATHER[moods[i]], "icon": WEATHER_ICON[WEATHER[moods[i]]]}
        for i, day in enumerate(days)
    ]


STUDY = {
    "photosynthesis": {
        "explanation": "Plants use light energy to turn water and carbon dioxide into sugar for energy. Oxygen is released along the way.",
        "key_points": ["Light supplies energy", "Leaves take in carbon dioxide", "The plant makes sugar and releases oxygen"],
        "analogy": "It is like a tiny solar-powered kitchen inside a leaf.",
    },
    "fractions": {
        "explanation": "A fraction shows equal parts of one whole. The bottom number says how many equal parts exist; the top says how many you have.",
        "key_points": ["Parts must be equal", "Denominator means total equal parts", "Numerator means chosen parts"],
        "analogy": "Think of sharing a pizza into equal slices.",
    },
    "water cycle": {
        "explanation": "Water moves in a repeating loop: it evaporates, cools into clouds, falls as precipitation, and collects again.",
        "key_points": ["Heat causes evaporation", "Cooling causes condensation", "Rain or snow returns water"],
        "analogy": "It is Earth reusing the same water in a giant loop.",
    },
}


def fallback_study(topic: str) -> dict:
    low = str(topic or "").lower()
    for key, value in STUDY.items():
        if key in low:
            return dict(value)
    name = topic or "This topic"
    return {
        "explanation": f"{name} can be understood by splitting it into a definition, one example, and a reason it matters.",
        "key_points": ["Start with the main idea", "Connect it to an example", "Check the idea in a textbook"],
        "analogy": "It is like building with three blocks: idea, example, and check.",
    }


def level(points: int) -> str:
    points = int(points or 0)
    return "Dusk" if points < 30 else "Twilight" if points < 80 else "Aurora"


def valid_progress(data) -> bool:
    if not isinstance(data, dict):
        return False
    if set(data) - {"points", "breaks", "quizzes"}:
        return False
    return (
        isinstance(data.get("points"), int) and 0 <= data["points"] <= 10000
        and isinstance(data.get("breaks"), int) and 0 <= data["breaks"] <= 1000
        and isinstance(data.get("quizzes"), int) and 0 <= data["quizzes"] <= 1000
    )
