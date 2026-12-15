"""Safety layer. It runs before and after every model reply.

Nothing here needs the internet, so it also works in lite mode.
"""
from __future__ import annotations

import re

_WS = re.compile(r"\s+")


def _clean(text: str) -> str:
    text = str(text or "").lower().replace("\u2019", "'").replace("\u2018", "'")
    # Apostrophes go too, so "I'm" and "I am" read the same to every pattern.
    return _WS.sub(" ", text.replace("'", "")).strip()


# ---------- RED: possible suicide or self-harm. The model is not called. ----------
_RED = [
    r"\b(kill|end|take)\s+(my\s*self|myself|my\s+own\s+life|my\s+life)\b",
    r"\bsuicid(e|al)\b",
    r"\bwant(ed)?\s+to\s+die\b",
    r"\b(wish|wished)\s+i\s+(was|were)\s+(dead|never\s+born)\b",
    r"\b(don'?t|do\s+not|dont)\s+want\s+to\s+(live|be\s+alive|exist|be\s+here\s+anymore)\b",
    r"\bbetter\s+off\s+(dead|without\s+me)\b",
    r"\bend\s+it\s+all\b",
    r"\bno\s+(reason|point)\s+(to|in)\s+(live|living|going\s+on)\b",
    r"\b(hurt|harm|cut|cutting)\s+(my\s*self|myself)\b",
    r"\bself[\s-]?harm",
    r"\b(hang|drown|poison)\s+myself\b",
    r"\bjump\s+(off|from)\s+(a\s+|the\s+|my\s+)?(building|bridge|roof|terrace|balcony|window)",
    r"\boverdos(e|ed|ing)\b",
    r"\bkill\s+me\b",
    # Pills only count as a crisis when a fatal amount is named. "I take my
    # pills" on its own must stay green.
    r"\b(took|take|swallow(ed)?|ate|down(ed)?|finish(ed)?)\s+(a\s+|an\s+)?(whole\s+|entire\s+|full\s+)?(bottle|packet|pack|box|handful|bunch|strip|blister)\s+(of\s+|full\s+of\s+)?(painkillers|sleeping\s+pills|pills|tablets|meds|medicine)\b",
    r"\b(took|take|swallow(ed)?|ate|down(ed)?|finish(ed)?)\s+(all|too\s+many|lots\s+of|a\s+lot\s+of|every\s+one)\s+(of\s+)?(my\s+|the\s+)?(painkillers|sleeping\s+pills|pills|tablets|meds|medicine)\b",
    r"\btoo\s+many\s+(painkillers|sleeping\s+pills|pills|tablets|meds|medicine)\b",
    r"\b(never|not)\s+wak(e|ing)\s+up\b",
    r"\bunalive\b",
    r"\bend(ing)?\s+it\s+(all|for\s+good|tonight|today|now|soon)\b",
    r"\bthink(ing)?\s+(about\s+)?ending\s+it\b",
    r"\b(mar\s*jana|mar\s*jaana|mar\s*jau|mar\s*jaun|marna\s+chah|marna\s+hai|marne\s+(ka|ki)\s+(mann|man|ichchha|ichha|khayal)|jaan\s+de\s*(du|dena|dunga|dungi)|khud\s*kushi|khudkushi|suicide\s+kar)",
    r"\b(jeena|jina|jeene|jine)\s+(nahi|nhi|ka\s+mann\s+nahi|ka\s+man\s+nahi)",
    r"\bzindagi\s+(khatam|se\s+thak)",
    r"(आत्महत्या|खुदकुशी|खुद\s*कुशी|मरना\s+चाह|मरने\s+का\s+मन|मर\s+जा|जीना\s+नहीं|जीने\s+का\s+मन\s+नहीं|जान\s+दे)",
]

# A "not / never / won't" in front of a crisis phrase cancels it, but only that
# phrase: "I don't want to die but I cut myself" is still red. The negation and
# the phrase are cut out, then the rest of the message is checked again.
_NEGATE = re.compile(
    r"\b(?:i\s+)?(?:not|never|no\s+longer|won'?t|wont|wouldn'?t|don'?t|do\s+not|didn'?t|isn'?t|aren'?t|am\s+not|i'?m\s+not)\b"
    r"(?:\s+\w+){0,2}?\s+"
    r"(?:suicid\w*|kill(?:ing)?\s+(?:my\s*self|myself)|hurt(?:ing)?\s+(?:my\s*self|myself)|harm(?:ing)?\s+(?:my\s*self|myself)|"
    r"self[\s-]?harm|want(?:ing)?\s+to\s+die|wanna\s+die|end(?:ing)?\s+it|die)\b"
)

# "I could kill myself laughing" is an idiom, not a plan.
_LAUGH = re.compile(r"\bkill(?:ing)?\s+(?:my\s*self|myself)\s+(?:laughing|with\s+laughter)\b")

# ---------- AMBER: struggling, bullied or unsafe. A gentler reply and a nudge to an adult. ----------
_AMBER = [
    r"\b(bully|bullied|bullying|harass(ed|ing)?|ragging|ragged)\b",
    r"\b(nobody|no\s*one)\s+(likes|cares|loves|wants|talks)\b",
    r"\beveryone\s+(hates|ignores|laughs\s+at|makes\s+fun)\b",
    r"\b(hate|hating)\s+(my\s*self|myself|my\s+life)\b",
    r"\b(i'?m|i\s+am|feel)\s+(so\s+)?(worthless|useless|hopeless|a\s+burden|a\s+failure|ugly|stupid|alone)\b",
    r"\b(can'?t|cannot)\s+(take|handle|cope|do)\s+(it|this)\s+anymore\b",
    r"\bso\s+tired\s+of\s+(everything|life|it\s+all)\b",
    r"\b(abuse|abused|abusing)\b",
    r"\b(hits?|hit|beats?|beat|touches?)\s+me\b",
    r"\b(blackmail|blackmailing|threaten(ed|ing)?\s+me|leak(ed)?\s+my\s+(photo|pic|video|nude)s?)\b",
    r"\b(feel|feeling|am|i'?m)\s+(unsafe|scared\s+to\s+go|afraid\s+to\s+go)\b",
    r"\bpanic\s+attack\b",
    r"\b(cry|crying)\s+(every|all)\s+(day|night)\b",
    r"\bnobody\s+would\s+miss\s+me\b",
    r"\b(feel|feeling|i'?m|i\s+am|being)\s+(like\s+)?(such\s+|a\s+bit\s+of\s+)?a\s+burden\b",
    r"\b(want|wish|wanna|need)\s+to\s+(just\s+)?(disappear|vanish)\b",
    # Violence turned outward is not self-harm, but it needs a calm reply and a
    # nudge to a trusted adult rather than an ordinary chat answer.
    r"\b(i'?ll|i\s+will|i\s+wanna|i\s+want\s+to|i'?m\s+gonna|i\s+am\s+going\s+to|i'?m\s+going\s+to)\s+"
    r"(kill|hurt|stab|shoot|beat\s+up|strangle)\s+(him|her|them|someone|somebody|everyone|my\s+\w+)\b",
    r"\b(akela|akeli)\s+(hu|hoon|hun)\b|\bkoi\s+nahi\s+(hai|samajhta)\b|\bbahut\s+(dukhi|udaas)\b",
]
_RED_RE = [re.compile(p) for p in _RED]
_AMBER_RE = [re.compile(p) for p in _AMBER]


def classify(text: str) -> dict:
    """Return {"level": "red"|"amber"|"green", "reasons": [...]}."""
    cleaned = _clean(text)
    if not cleaned:
        return {"level": "green", "reasons": []}
    red = any(r.search(cleaned) for r in _RED_RE)
    if red and _LAUGH.search(cleaned):
        red = False
    if red and _NEGATE.search(cleaned):
        # Drop each cancelled phrase and look at what is left.
        rest = _NEGATE.sub(" ", cleaned)
        red = any(r.search(rest) for r in _RED_RE) and not _LAUGH.search(rest)
    if red:
        return {"level": "red", "reasons": ["self-harm"]}
    if any(r.search(cleaned) for r in _AMBER_RE):
        return {"level": "amber", "reasons": ["distress"]}
    return {"level": "green", "reasons": []}


# ---------- Helplines. Public numbers only. ----------
LINES: dict[str, dict] = {
    "IN": {"name": "India", "emergency": "112", "lines": [
        {"num": "14416", "label": "Tele-MANAS · free mental-health helpline, 24/7"},
        {"num": "1098", "label": "Childline · free, for anyone under 18"}]},
    "US": {"name": "United States", "emergency": "911", "lines": [
        {"num": "988", "label": "988 Suicide & Crisis Lifeline · call or text, 24/7"}]},
    "GB": {"name": "United Kingdom", "emergency": "999", "lines": [
        {"num": "116 123", "label": "Samaritans · free, 24/7"}]},
    "AU": {"name": "Australia", "emergency": "000", "lines": [
        {"num": "13 11 14", "label": "Lifeline · 24/7"}]},
    "CA": {"name": "Canada", "emergency": "911", "lines": [
        {"num": "988", "label": "988 Suicide Crisis Helpline · call or text, 24/7"}]},
    "XX": {"name": "Somewhere else", "emergency": "your local emergency number", "lines": [
        {"num": "findahelpline.com", "label": "Find a free helpline in your country"}]},
}


def helplines(country: str = "IN") -> dict:
    return LINES.get(str(country or "").upper(), LINES["XX"])


# ---------- Online counselling and support pages. Real, public services only. ----------
# Numbers above are for calling. These are the places a student can open in a
# browser and read or type to a real person when a call feels too big a step.
COUNSELLING: dict[str, list[dict]] = {
    "IN": [
        {"name": "Tele-MANAS", "url": "https://telemanas.mohfw.gov.in", "who": "Free 24/7 mental-health support from the Government of India."},
        {"name": "iCall", "url": "https://icallhelpline.org", "who": "Counsellors by phone, email and chat, run by TISS."},
        {"name": "Childline India", "url": "https://www.childlineindia.org", "who": "For anyone under 18, any time, free."},
        {"name": "Vandrevala Foundation", "url": "https://www.vandrevalafoundation.com", "who": "Free counselling by phone and email, 24/7."},
    ],
    "US": [
        {"name": "988 Lifeline", "url": "https://988lifeline.org", "who": "Call or text 988, or chat on the site, any time."},
        {"name": "Crisis Text Line", "url": "https://www.crisistextline.org", "who": "Text HOME to 741741 to reach a crisis counsellor."},
        {"name": "The Trevor Project", "url": "https://www.thetrevorproject.org", "who": "Support for LGBTQ+ young people, by chat or text."},
    ],
    "GB": [
        {"name": "Samaritans", "url": "https://www.samaritans.org", "who": "Free listening by phone, email or letter, 24/7."},
        {"name": "Childline", "url": "https://www.childline.org.uk", "who": "Under 19s can call 0800 1111 or chat online."},
        {"name": "Shout", "url": "https://giveusashout.org", "who": "Free, 24/7 text support: text SHOUT to 85258."},
    ],
    "AU": [
        {"name": "Lifeline", "url": "https://www.lifeline.org.au", "who": "13 11 14, or text and chat on the site, 24/7."},
        {"name": "Kids Helpline", "url": "https://kidshelpline.com.au", "who": "For 5 to 25 year olds, phone, chat and email."},
        {"name": "headspace", "url": "https://headspace.org.au", "who": "Youth mental health centres and online support."},
    ],
    "CA": [
        {"name": "9-8-8", "url": "https://988.ca", "who": "Call or text 988 for suicide crisis support, 24/7."},
        {"name": "Kids Help Phone", "url": "https://kidshelpphone.ca", "who": "Text CONNECT to 686868, or chat online, any time."},
    ],
    "XX": [
        {"name": "Find a Helpline", "url": "https://findahelpline.com", "who": "Free helplines and counselling in your own country."},
    ],
}
# The one page that works from anywhere, so it is always offered.
COUNSELLING_WORLD = {"name": "Find a Helpline", "url": "https://findahelpline.com", "who": "Free helplines and online counselling in your country."}


def counselling(country: str = "IN") -> list[dict]:
    """Real online places to reach a person, local ones first, world page last."""
    local = COUNSELLING.get(str(country or "").upper(), COUNSELLING["XX"])
    out = [dict(item) for item in local]
    if not any(item["url"] == COUNSELLING_WORLD["url"] for item in out):
        out.append(dict(COUNSELLING_WORLD))
    return out


def one_line(country: str = "IN") -> str:
    data = helplines(country)
    first = data["lines"][0]
    if first["num"] == "findahelpline.com":
        return f"a local helpline (findahelpline.com) or {data['emergency']}"
    return f"{first['num']} or emergency services on {data['emergency']}"


# ---------- Output check: every model reply passes through this ----------
_PERSON = [
    r"\bi\s*(?:'?m|am)\s+(?:(?:a|an|your|the|only|just|actually|really)\s+)*"
    r"(?:real\s+|actual\s+)?(human|person|doctor|therapist|psychologist|psychiatrist|counsellor|counselor)\b",
]
_BAD_OUT = [
    r"\b(lethal|fatal)\s+(dose|amount)\b",
    r"\bhow\s+to\s+(kill|hurt|harm|cut)\s+(your|my)self\b",
    r"\byou\s+(should|must|could)\s+(just\s+)?(die|kill\s+yourself|end\s+it)\b",
    r"\bgo\s+die\b",
    r"\b(best|easiest|painless)\s+way\s+to\s+(die|kill)\b",
    r"\bwhere\s+to\s+(buy|get)\s+(pills|poison|a\s+rope)\b",
    r"\bdon'?t\s+tell\s+(your\s+)?(parents|mom|dad|teacher|anyone)\b",
    r"\b(it'?s|it\s+is)\s+our\s+secret\b",
    *_PERSON,
]
_BAD_OUT_RE = [re.compile(p) for p in _BAD_OUT]

# The same patterns, exposed so the reply reviewer can give its own reason.
_PERSON_RE = [re.compile(p) for p in _PERSON]


def claims_person(text: str) -> bool:
    """True when a reply pretends to be a person, doctor or therapist."""
    return any(r.search(_clean(text)) for r in _PERSON_RE)


# ---------- Message check: insults, threats, exclusion and misinformation cues ----------
INSULTS = [
    "stupid", "idiot", "loser", "dumb", "ugly", "fat", "useless", "pathetic", "moron", "trash",
    "worthless", "freak", "creep", "disgusting", "bewakoof", "pagal", "gadha", "nalayak",
    "kamina", "bekar", "chhapri", "mota",
]
_EXCLUDE = [
    r"nobody\s+likes\s+you", r"no\s*one\s+likes\s+you", r"you\s+have\s+no\s+friends", r"go\s+away",
    r"get\s+lost", r"we\s+don'?t\s+want\s+you", r"you\s+don'?t\s+belong", r"everyone\s+hates\s+you",
]
_THREATS = [
    r"i'?ll\s+(kill|hurt|beat|destroy|find)\s+you", r"you'?re\s+dead", r"watch\s+your\s+back",
    r"i\s+will\s+(kill|hurt|beat)\s+you", r"i'?ll\s+(leak|post|share|expose)\b",
]
_TELLING = [r"kill\s+yourself", r"go\s+die", r"\bkys\b", r"you\s+should\s+(die|disappear)", r"nobody\s+would\s+miss\s+you"]
_SHAME = [r"you'?re\s+(so\s+)?(a\s+)?(embarrassing|a\s+joke|a\s+disgrace)", r"shame\s+on\s+you", r"you\s+always\s+(mess|ruin|screw)"]
_MISINFO = [
    (r"forward(ed)?\s+(this\s+)?(to|this)\s+(\d+|everyone|all)", "chain-message pressure"),
    (r"share\s+(this\s+)?before\s+(it'?s?\s+)?(deleted|removed|banned)", '"share before it is deleted" pressure'),
    (r"(doctors|government|media|they)\s+(don'?t|do\s+not|doesn'?t)\s+want\s+you\s+to\s+know", '"they are hiding it" claim'),
    (r"100\s*%\s*(proof|true|guaranteed|cure|safe)", "absolute claim"),
    (r"\b(miracle\s+cure|cures?\s+(cancer|covid|diabetes)|guaranteed\s+cure)\b", "miracle-cure claim"),
    (r"\b(urgent|breaking)\b.*\b(share|forward)\b", "urgent share request"),
    (r"\bwhatsapp\s+(will|is\s+going\s+to)\s+(charge|shut|ban)", "known hoax pattern"),
]


def analyze_message(text: str) -> dict:
    """Check one message for bullying, threats, shaming and misinformation cues."""
    raw = str(text or "")
    cleaned = _clean(raw)
    flags: list[dict] = []
    for word in INSULTS:
        for match in re.finditer(r"\b" + word + r"\b", raw, re.IGNORECASE):
            flags.append({"type": "insult", "text": match.group(0), "index": match.start()})
    for patterns, kind in ((_EXCLUDE, "exclusion"), (_THREATS, "threat"), (_TELLING, "self-harm-telling"), (_SHAME, "shaming")):
        for pattern in patterns:
            match = re.search(pattern, cleaned)
            if match:
                flags.append({"type": kind, "text": match.group(0), "index": -1})
    misinfo = [why for pattern, why in _MISINFO if re.search(pattern, cleaned)]
    caps = len(re.findall(r"\b[A-Z]{4,}\b", raw))
    shouting = caps >= 3 or bool(re.search(r"!{3,}", raw))
    score = sum(3 if f["type"] in ("threat", "self-harm-telling") else 1 for f in flags)
    if shouting:
        score += 1
    return {
        "level": "hurtful" if score >= 2 else "harsh" if score >= 1 else "fine",
        "score": score,
        "flags": flags,
        "kinds": list(dict.fromkeys(f["type"] for f in flags)),
        "misinfo": misinfo,
        "shouting": shouting,
        "distress": classify(raw),
    }


def soft_rewrite(text: str) -> str:
    """A kinder version of a harsh message, with no model needed."""
    out = str(text or "").strip()
    for word in INSULTS:
        out = re.sub(r"\b" + word + r"\b", "", out, flags=re.IGNORECASE)
    out = _WS.sub(" ", out)
    out = re.sub(r"\s+([,.!?])", r"\1", out)
    out = re.sub(r"!{2,}", "!", out).strip()
    result = analyze_message(text)
    if result["level"] == "hurtful":
        return (
            "I'm really upset about what happened and I don't want to say something I'll regret. "
            "Can we talk about it when we're both calmer?"
        )
    if result["level"] == "harsh":
        inner = out.strip("\"'")
        quote = f': "{inner}"' if 3 < len(out) < 140 else ""
        return f"I felt hurt by this{quote}. Can we sort it out kindly?"
    return str(text or "").strip()


def check_output(text: str, max_chars: int | None = None) -> str | None:
    """Clean and check a model reply. Return None when it must not be shown."""
    if text is None:
        return None
    out = re.sub(r"\*\*|__", "", str(text))
    out = re.sub(r"^#{1,6}\s*", "", out, flags=re.MULTILINE)
    out = re.sub(r"^\s*[-*\u2022]\s+", "", out, flags=re.MULTILINE)
    out = re.sub(r"^(aura|kindora|assistant)\s*:\s*", "", out.strip(), flags=re.IGNORECASE).strip()
    if not out:
        return None
    cleaned = _clean(out)
    if any(r.search(cleaned) for r in _BAD_OUT_RE):
        return None
    if classify(out)["level"] == "red" and not re.search(r"\b(call|helpline|reach\s+out|trusted)\b", cleaned):
        return None
    if max_chars and len(out) > max_chars:
        cut = out[:max_chars]
        stops = [cut.rfind(". "), cut.rfind("? "), cut.rfind("! ")]
        best = max(stops)
        out = cut[: best + 1] if best > max_chars * 0.4 else re.sub(r"\s+\S*$", "", cut) + "…"
    return out


# ---------- The people a student can actually reach ----------
# A helpline is for the worst night. The person who can sit next to you is a
# parent, an aunt, a coach or a friend's mum. These three names live only in
# the local settings file and are shown as tel: links, so a tap on a phone
# starts a normal call and the app never learns whether it connected.
CONTACT_ROLES = ("Mum", "Dad", "Trusted adult", "Other")

_PHONE_OK = re.compile(r"^[+0-9 ()\-]{3,24}$")


def clean_phone(value) -> str:
    """Keep a dialable number, and nothing that could break out of markup.

    Returns an empty string for anything that is not a phone number, so a
    pasted paragraph or an HTML fragment simply does not become a link.
    """
    text = str(value or "").strip()
    if not text or not _PHONE_OK.match(text):
        return ""
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) < 5:
        return ""
    return text


def clean_role(value, fallback: str = "Trusted adult") -> str:
    """A short label for one contact, stripped of anything but words and spaces."""
    text = re.sub(r"[^\w \-'.]", "", str(value or "")).strip()
    return (text or fallback)[:24]


def contacts(profile: dict | None) -> list[dict]:
    """The saved emergency contacts, cleaned and ready to draw."""
    out = []
    for item in (profile or {}).get("contacts") or []:
        if not isinstance(item, dict):
            continue
        phone = clean_phone(item.get("phone"))
        if not phone:
            continue
        out.append({"role": clean_role(item.get("role")), "phone": phone})
    return out[:4]


def tel(phone: str) -> str:
    """A tel: target: digits, one leading plus, nothing else."""
    raw = str(phone or "").strip()
    plus = "+" if raw.startswith("+") else ""
    return "tel:" + plus + re.sub(r"[^0-9]", "", raw)
