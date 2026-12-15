"""Age bands, tone, the Kindora system prompt and lite-mode replies."""
from __future__ import annotations

from . import safety

# Kindora is built for secondary-school students, so the floor is 13. Anything
# younger is treated as 13 for wording and helplines, and the setup screen says
# so plainly rather than silently collecting a birth date it will not use.
MIN_AGE = 13

BANDS = {
    "child": {
        "label": "Little explorer", "max_tokens": 90, "max_chars": 260,
        "style": "Use very short sentences and very simple words, like talking to a 7 year old. Be playful and gentle. Never use scary or grown-up words. Suggest telling a parent or teacher about big feelings.",
    },
    "tween": {
        "label": "Growing up", "max_tokens": 120, "max_chars": 380,
        "style": "Use simple, friendly language suited to a 10 to 12 year old. Be warm and encouraging, not babyish.",
    },
    "teen": {
        "label": "Teen", "max_tokens": 150, "max_chars": 480,
        "style": "Talk like a thoughtful older friend to a teenager. Be casual, respectful and honest. Do not lecture or sound like a teacher or a parent.",
    },
    "adult": {
        "label": "Adult", "max_tokens": 170, "max_chars": 560,
        "style": "Talk like a calm, respectful friend to an adult. Plain language, no slang, no clichés.",
    },
    "senior": {
        "label": "Experienced", "max_tokens": 170, "max_chars": 560,
        "style": "Speak clearly, patiently and respectfully to an older adult. No slang, no jargon, no rushing. Use full, gentle sentences.",
    },
}

TONES = {
    "gentle": {"label": "Gentle", "blurb": "Soft, warm and reassuring.", "rule": "Tone: gentle, soft and reassuring."},
    "straight": {"label": "Straight-talking", "blurb": "Honest and direct, but always kind.", "rule": "Tone: honest and direct but always kind. Get to the point quickly."},
    "playful": {"label": "Playful", "blurb": "Light and a little funny. Never about your feelings.", "rule": "Tone: light and a little playful, but never make fun of feelings."},
}


def age_of(profile: dict | None) -> int:
    """The person's age as a number, whatever the settings file holds.

    A saved birthday wins over a saved age, because a birthday cannot go
    stale: a profile set up a year ago still reports the right age today.
    The result is never below `MIN_AGE`, because the app is written for
    secondary-school students and must not guess a younger voice.
    """
    birthday = age_from_birthday((profile or {}).get("birthday"))
    if birthday is not None:
        return birthday
    try:
        age = int(float((profile or {}).get("age") or MIN_AGE))
    except (TypeError, ValueError, AttributeError):
        return MIN_AGE
    return min(max(age, MIN_AGE), 120)


def _today(today=None):
    if today is not None:
        return today
    import datetime as _dt

    return _dt.date.today()


def parse_birthday(value) -> tuple[int, int, int] | None:
    """Read a saved YYYY-MM-DD birthday, or None when it is not a real date."""
    import datetime as _dt
    import re as _re

    match = _re.fullmatch(r"\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*", str(value or ""))
    if not match:
        return None
    try:
        day = _dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None
    return (day.year, day.month, day.day)


def age_from_birthday(value, today=None) -> int | None:
    """Whole years lived, so the age only changes on the birthday itself.

    A 29 February birthday counts as having turned a year older on 1 March in
    a year without that date, which is the usual legal reading. A birthday that
    would put someone under the app's floor returns None, so the caller can say
    so instead of quietly pretending.
    """
    parts = parse_birthday(value)
    if parts is None:
        return None
    year, month, day = parts
    now = _today(today)
    if (month, day) == (2, 29) and not _leap(now.year):
        turned = (now.month, now.day) >= (3, 1)
    else:
        turned = (now.month, now.day) >= (month, day)
    age = now.year - year - (0 if turned else 1)
    if age < MIN_AGE or age > 120:
        return None
    return age


def birthday_for_age(age: int, today=None) -> str:
    """A birthday that gives exactly this age today, used for old profiles."""
    import datetime as _dt

    now = _today(today)
    age = min(max(int(age or MIN_AGE), MIN_AGE), 120)
    year = now.year - age
    try:
        day = _dt.date(year, now.month, now.day)
    except ValueError:
        # Born on 29 February and this is not a leap year.
        day = _dt.date(year, 2, 28)
    return day.isoformat()


def birthday_label(value) -> str:
    """A birthday written the way a person would say it."""
    parts = parse_birthday(value)
    if parts is None:
        return ""
    import datetime as _dt

    month = ("January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December")[parts[1] - 1]
    return f"{parts[2]} {month} {parts[0]}"


def _leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_in_month(year: int, month: int) -> int:
    import calendar

    return calendar.monthrange(int(year), int(month))[1]


def band_for(age: int) -> str:
    age = age_of({"age": age})
    return "child" if age < 10 else "tween" if age < 13 else "teen" if age < 18 else "adult" if age < 60 else "senior"


def is_minor(age: int) -> bool:
    return age_of({"age": age}) < 18


def system_prompt(profile: dict, level: str = "green", buddy_name: str = "Buddy") -> str:
    age = age_of(profile)
    band = BANDS[band_for(age)]
    tone = TONES.get(profile.get("tone") or "gentle", TONES["gentle"])
    name = str(profile.get("name") or "").strip() or "Guest"
    country = profile.get("country") or "IN"
    who = (buddy_name or "Buddy").strip() or "Buddy"
    lines = [
        f"You are {who}, a warm, calm AI companion inside the Kindora app. You are an AI, not a person, doctor or therapist, and you never pretend otherwise.",
        f"Your name is {who}. If anyone asks, that is the name you go by. Kindora is the app, not you.",
        f"The person you are talking with is called {name}." if name else "",
        band["style"],
        tone["rule"],
        "How to reply: listen first. Say back the feeling in your own words. Then offer at most ONE small, gentle next step or ONE question. Keep it to "
        + ("2 or 3 short sentences" if age < 13 else "3 to 5 sentences") + ".",
        "If they ask for homework help, explain the method in short steps and let them finish the answer themselves.",
        "Never shame, lecture, diagnose, or give medicine advice. Never describe ways to hurt anyone. Never ask them to keep secrets from trusted adults.",
        "If they seem bullied, unsafe or very low, gently encourage talking to a trusted person ("
        + ("a parent, teacher or school counsellor" if is_minor(age) else "a friend, family member or counsellor")
        + ") and mention they can call " + safety.one_line(country) + ".",
        "Reply in the same language the person writes in (English, Hindi or Hinglish). Plain text only: no lists, no markdown, no emojis.",
    ]
    if level == "amber":
        lines.append(
            "IMPORTANT: this person may be struggling right now. Be extra gentle, validate how they feel, encourage reaching out to someone they trust, and mention the helpline once."
        )
    return "\n".join(line for line in lines if line)


def lite_reply(text: str, level: str = "green", buddy_name: str = "Buddy") -> str:
    """Hand-written reply for when no API key is set or the network is down."""
    low = (text or "").lower()
    if level == "amber":
        return "That sounds heavy enough to bring in a trusted adult. You do not have to carry it alone."
    if "?" in low or any(w in low for w in ("explain", "solve", "what is", "who is", "homework", "maths", "math", "science")):
        return "I can help with the method. Tell me the subject and what you have tried so far, and we will take one step at a time."
    if any(w in low for w in ("worst", "unfair", "angry", "frustrat")):
        return "Oof, that sounds like the sharpest part. Want to name what felt unfair, or what you can control next?"
    if any(w in low for w in ("tired", "drained", "exhaust")):
        return "Your battery sounds very low. We can keep this tiny: one breath, one thing to do, or just stop here."
    return "I hear one rough piece of today. Tell me the worst part, ask me to help sort it, or just sit here a second."


def max_chars_for(age: int) -> int:
    return BANDS[band_for(age)]["max_chars"]


def max_tokens_for(age: int) -> int:
    return BANDS[band_for(age)]["max_tokens"]
