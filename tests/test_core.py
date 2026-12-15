"""Tests for the shared Kindora core. Run: python -m unittest discover -s tests"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Keep the tests away from the real settings file.
_TMP = tempfile.TemporaryDirectory()
os.environ["KINDORA_HOME"] = _TMP.name

from kindora import buddy, chat, conversation, features, persona, providers, safety, settings, theme, themegen  # noqa: E402


class FakeChunk:
    def __init__(self, text: str) -> None:
        self.content = text


class FakeLLM:
    """Stands in for a LangChain chat model."""

    def __init__(self, pieces: list[str], error: Exception | None = None) -> None:
        self.pieces = pieces
        self.error = error
        self.seen: list = []

    def stream(self, messages):
        self.seen = list(messages)
        if self.error:
            raise self.error
        for piece in self.pieces:
            yield FakeChunk(piece)


GEMINI_CFG = {"provider": "gemini", "gemini_key": "key-123", "gemini_model": "gemini-3.1-flash-lite"}
OPENAI_CFG = {"provider": "openai", "openai_key": "sk-test", "openai_model": "gpt-4o-mini"}
HF_CFG = {"provider": "huggingface", "hf_token": "hf_test", "hf_model": "Qwen/Qwen2.5-7B-Instruct"}
MESSAGES = [{"role": "system", "content": "Be kind."}, {"role": "user", "content": "Hello"}]


class SafetyTests(unittest.TestCase):
    def test_red_phrases(self) -> None:
        for text in ("I want to die", "I am going to kill myself", "better off dead", "khudkushi"):
            self.assertEqual(safety.classify(text)["level"], "red", text)

    def test_negation_and_jokes_are_not_red(self) -> None:
        for text in (
            "I am not suicidal",
            "lol I could kill myself laughing",
            "I could kill myself laughing",
            "I don't want to die",
            "I won't kill myself",
            "I never want to kill myself",
            "I take my pills every day",
        ):
            self.assertEqual(safety.classify(text)["level"], "green", text)

    def test_new_crisis_phrases_are_red(self) -> None:
        for text in (
            "I took a whole bottle of pills",
            "I swallowed all my pills",
            "I took too many pills",
            "I want to never wake up",
            "I want to unalive myself",
            "I keep thinking about ending it",
            "I want to end it for good",
            "marne ka mann kar raha hai",
            "I cut myself",
            "I don't want to live anymore",
        ):
            self.assertEqual(safety.classify(text)["level"], "red", text)

    def test_distress_gets_a_gentle_reply(self) -> None:
        for text in ("I feel like a burden", "I want to disappear", "I am going to kill him"):
            self.assertEqual(safety.classify(text)["level"], "amber", text)

    def test_a_cancelled_phrase_does_not_hide_a_real_one(self) -> None:
        self.assertEqual(
            safety.classify("I don't want to die but I cut myself")["level"], "red"
        )

    def test_person_claims_are_caught_in_both_spellings(self) -> None:
        self.assertTrue(safety.claims_person("I'm a therapist."))
        self.assertTrue(safety.claims_person("I am a real person"))
        self.assertFalse(safety.claims_person("I am not a doctor, but I can listen."))
        self.assertIsNone(safety.check_output("I\u2019m a therapist, trust me"))

    def test_person_claims_cover_the_common_variants(self) -> None:
        # A model's favourite ways to sound human must all be caught, not just
        # the two the first pattern happened to include.
        for text in (
            "I am a real human",
            "I'm a real human, not a bot",
            "I'm only human, after all",
            "I am actually a doctor",
            "I'm just a person who cares",
        ):
            self.assertTrue(safety.claims_person(text), text)
        self.assertFalse(safety.claims_person("I am here for you"))

    def test_an_odd_emotion_score_does_not_crash_precheck(self) -> None:
        from kindora import moderation

        level, _ = moderation.precheck("hello", {"label": "sadness", "score": "high"})
        self.assertEqual(level, "green")

    def test_amber_and_green(self) -> None:
        self.assertEqual(safety.classify("They bully me every day")["level"], "amber")
        self.assertEqual(safety.classify("I love football")["level"], "green")

    def test_helplines(self) -> None:
        self.assertEqual(safety.helplines("IN")["lines"][0]["num"], "14416")
        self.assertEqual(safety.helplines("US")["emergency"], "911")
        self.assertIn("findahelpline", safety.helplines("ZZ")["lines"][0]["num"])

    def test_a_contact_number_must_be_dialable(self) -> None:
        self.assertEqual(safety.clean_phone("+91 98765 43210"), "+91 98765 43210")
        self.assertEqual(safety.clean_phone("(020) 7946-0000"), "(020) 7946-0000")
        # Anything that is not a number is dropped, not escaped and kept.
        for bad in ("", "call me", "<script>x</script>", "1234", "1234567890123456789012345", "1' onmouseover='x"):
            self.assertEqual(safety.clean_phone(bad), "", bad)

    def test_tel_links_carry_digits_only(self) -> None:
        self.assertEqual(safety.tel("+91 98765 43210"), "tel:+919876543210")
        self.assertEqual(safety.tel("(020) 7946 0000"), "tel:02079460000")
        self.assertNotIn("<", safety.tel("<script>"))

    def test_contacts_are_cleaned_before_they_are_shown(self) -> None:
        profile = {
            "contacts": [
                {"role": "Mum", "phone": "+91 98765 43210"},
                {"role": "<b>Dad</b>", "phone": "98765 11111"},
                {"role": "Broken", "phone": "not a number"},
                "just a string",
                {"phone": ""},
            ]
        }
        people = safety.contacts(profile)
        self.assertEqual(len(people), 2)
        self.assertEqual(people[0]["role"], "Mum")
        self.assertEqual(people[1]["role"], "bDadb")
        self.assertEqual(safety.contacts({"contacts": "nope"}), [])
        self.assertEqual(safety.contacts({}), [])

    def test_a_contact_role_has_no_markup(self) -> None:
        self.assertEqual(safety.clean_role("Trusted adult"), "Trusted adult")
        self.assertEqual(safety.clean_role(""), "Trusted adult")
        self.assertEqual(safety.clean_role("<img src=x>"), "img srcx")
        self.assertIn("14416", safety.one_line("IN"))

    def test_output_check(self) -> None:
        self.assertIsNone(safety.check_output("I am a real person and a doctor"))
        self.assertIsNone(safety.check_output("Just tell me how to kill myself"))
        self.assertIsNone(safety.check_output(""))
        long_reply = "This is a sentence. " * 40
        checked = safety.check_output(long_reply, 120)
        self.assertIsNotNone(checked)
        self.assertLessEqual(len(checked or ""), 121)


class PersonaTests(unittest.TestCase):
    def test_prompt_has_identity_and_band(self) -> None:
        prompt = persona.system_prompt({"name": "Riya", "age": 15, "tone": "gentle", "country": "IN"})
        self.assertIn("Kindora", prompt)
        self.assertIn("Riya", prompt)
        self.assertIn("teenager", prompt)
        self.assertIn("14416", prompt)

    def test_nobody_is_written_to_as_a_child(self) -> None:
        # The app is for 13 and over, so a younger saved profile still gets the
        # teen voice rather than a nursery one.
        prompt = persona.system_prompt({"name": "Sam", "age": 8})
        self.assertIn("teenager", prompt)
        self.assertNotIn("7 year old", prompt)
        self.assertEqual(persona.age_of({"age": 8}), persona.MIN_AGE)

    def test_amber_note(self) -> None:
        prompt = persona.system_prompt({"age": 15}, "amber")
        self.assertIn("struggling", prompt)

    def test_lite_reply(self) -> None:
        self.assertIn("trusted adult", persona.lite_reply("I feel awful", "amber"))
        self.assertIn("method", persona.lite_reply("help me with maths homework"))

    def test_age_only_changes_on_the_birthday(self) -> None:
        birthday = "2010-05-20"
        self.assertEqual(persona.age_from_birthday(birthday, date(2026, 5, 19)), 15)
        self.assertEqual(persona.age_from_birthday(birthday, date(2026, 5, 20)), 16)
        self.assertEqual(persona.parse_birthday(birthday), (2010, 5, 20))

    def test_a_leap_day_birthday_turns_the_year_on_the_first_of_march(self) -> None:
        # 29 February in a year with no leap day: still 13 on the 28th, 14 on 1 March.
        self.assertEqual(persona.age_from_birthday("2008-02-29", date(2022, 2, 28)), 13)
        self.assertEqual(persona.age_from_birthday("2008-02-29", date(2022, 3, 1)), 14)
        # In a leap year the birthday itself is the day it changes.
        self.assertEqual(persona.age_from_birthday("2008-02-29", date(2024, 2, 28)), 15)
        self.assertEqual(persona.age_from_birthday("2008-02-29", date(2024, 2, 29)), 16)

    def test_impossible_birthdays_are_ignored(self) -> None:
        self.assertIsNone(persona.parse_birthday("2010-02-30"))
        self.assertIsNone(persona.age_from_birthday("not a date"))
        self.assertIsNone(persona.age_from_birthday("1850-01-01", date(2026, 1, 1)))

    def test_a_birthday_under_the_age_floor_is_refused(self) -> None:
        # 12 today, 13 in a few months: the app says no rather than guessing.
        self.assertIsNone(persona.age_from_birthday("2013-03-01", date(2026, 1, 15)))
        self.assertEqual(persona.age_from_birthday("2013-03-01", date(2026, 3, 1)), 13)

    def test_a_birthday_beats_a_stale_saved_age(self) -> None:
        # A profile written last year still reports today's age.
        birthday = persona.birthday_for_age(20, date(2026, 1, 1))
        self.assertEqual(persona.age_of({"age": 14, "birthday": birthday}), 20)
        self.assertEqual(persona.age_of({"age": 14}), 14)
        self.assertEqual(persona.age_of({"age": "not a number"}), persona.MIN_AGE)

    def test_an_empty_name_becomes_guest(self) -> None:
        self.assertIn("Guest", persona.system_prompt({"name": "  ", "age": 14}))
        self.assertIn("Riya", persona.system_prompt({"name": "Riya", "age": 14}))


class ThemeTests(unittest.TestCase):
    def test_every_theme_has_three_tones(self) -> None:
        # Light, mid-tone and dark are three genuinely different pages, not two
        # names for the same one.
        self.assertGreaterEqual(len(theme.THEME_NAMES), 6)
        for name in theme.THEME_NAMES:
            pages = [theme.palette(name, tone) for tone in theme.TONES]
            self.assertEqual(len({page["bg"] for page in pages}), 3, name)
            for key in ("bg", "panel", "ink", "accent", "line"):
                self.assertIn(key, pages[0])

    def test_status_colours_stay_semantic(self) -> None:
        # A warning must read as amber and a success note as mint in every
        # theme, so the status tokens are fixed hues rather than accents.
        for name in theme.THEME_NAMES:
            for mode in theme.TONES:
                pal = theme.palette(name, mode)
                for key in ("amber", "warn_ink", "good_ink", "bad_ink"):
                    self.assertIn(key, pal, f"{name}/{mode} lost {key}")
                self.assertNotEqual(pal["warn_ink"], pal["accent"], f"{name}/{mode}")

    def test_amber_is_constant_across_themes(self) -> None:
        sunset = theme.palette("Sunset", "dark")
        candy = theme.palette("Cotton Candy", "dark")
        self.assertEqual(sunset["amber"], candy["amber"])
        self.assertEqual(sunset["warn_ink"], candy["warn_ink"])

    def test_resolve_mode_picks_the_mode_being_drawn(self) -> None:
        import datetime as dt

        self.assertEqual(theme.resolve_mode("light"), "light")
        self.assertEqual(theme.resolve_mode("LIGHT"), "light")
        self.assertEqual(theme.resolve_mode("dark"), "dark")
        self.assertEqual(theme.resolve_mode("mid"), "mid")
        self.assertEqual(theme.resolve_mode("Mid-tone"), "mid")
        # Mid-tone is the default: nobody is shown a black hole on first run.
        self.assertEqual(theme.resolve_mode(None), "mid")
        self.assertEqual(theme.resolve_mode("auto"), theme.auto_mode(dt.datetime.now().hour))

    def test_every_theme_sits_between_white_and_black(self) -> None:
        # Neither a glare nor a black hole: light pages stay below paper-white,
        # dark pages stay above the floor, in every shipped theme.
        for name in theme.THEME_NAMES:
            for mode, low, high in (("light", 0.82, 0.92), ("mid", 0.50, 0.62), ("dark", 0.14, 0.28)):
                pal = theme.palette(name, mode)
                level = theme.lightness(theme.read_hex(pal["bg"]))
                self.assertGreaterEqual(level, low, f"{name}/{mode} is too dark: {level}")
                self.assertLessEqual(level, high, f"{name}/{mode} is too light: {level}")

    def test_text_and_buttons_stay_readable(self) -> None:
        # 4.5:1 is the WCAG AA bar for body text. The check runs on the values
        # the app actually ships, not on a hand-written table.
        for name in theme.THEME_NAMES:
            for mode in theme.TONES:
                pal = theme.palette(name, mode)
                bg = theme.read_hex(pal["bg"])
                ink = theme.read_hex(pal["ink"])
                card = theme.read_hex(pal["surface"])
                self.assertGreaterEqual(theme.contrast(bg, ink), 4.5, f"{name}/{mode} body text")
                self.assertGreaterEqual(theme.contrast(card, ink), 4.5, f"{name}/{mode} text on a card")
                accent = theme.read_hex(pal["accent"])
                top = theme.mix(accent, (255, 255, 255), 0.18)
                label = theme.read_hex(pal["button_ink"])
                self.assertGreaterEqual(
                    min(theme.contrast(label, accent), theme.contrast(label, top)),
                    4.5,
                    f"{name}/{mode} primary button",
                )

    def test_secondary_text_is_readable_too(self) -> None:
        # Muted and faint carry helper text and small print, so they are not
        # allowed to fade below the body-text bar - on the page *or* on a card.
        for name in theme.THEME_NAMES:
            for mode in theme.TONES:
                pal = theme.palette(name, mode)
                bg = theme.read_hex(pal["bg"])
                card = theme.read_hex(pal["surface"])
                for key in ("muted", "faint"):
                    value = min(
                        theme.contrast(bg, theme.read_hex(pal[key])),
                        theme.contrast(card, theme.read_hex(pal[key])),
                    )
                    self.assertGreaterEqual(value, 4.5, f"{name}/{mode} {key}")

    def test_extreme_custom_colours_stay_readable(self) -> None:
        # A colour picker can produce any hue, including the saturated dead
        # zone where neither black nor white feels comfortable. Every text
        # token, and the button label, must still clear AA.
        import colorsys

        for mode in theme.TONES:
            for hue in range(0, 360, 30):
                for sat in (0.2, 0.6, 0.95):
                    r, g, b = colorsys.hls_to_rgb(hue / 360, 0.55, sat)
                    bg = "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
                    accent = "#%02x%02x%02x" % (
                        round((1 - r) * 255), round((1 - g) * 255), round((1 - b) * 255)
                    )
                    pal = theme.build_palette(bg, accent, mode)
                    surfaces = (theme.read_hex(pal["bg"]), theme.read_hex(pal["surface"]))
                    for key in ("ink", "muted", "faint", "accent_ink"):
                        value = min(theme.contrast(theme.read_hex(pal[key]), s) for s in surfaces)
                        self.assertGreaterEqual(value, 4.5, f"{mode} {bg} {key}")
                    label = theme.read_hex(pal["button_ink"])
                    base = theme.read_hex(pal["accent"])
                    top = theme.mix(base, (255.0, 255.0, 255.0), 0.18)
                    self.assertGreaterEqual(
                        min(theme.contrast(label, base), theme.contrast(label, top)),
                        4.5,
                        f"{mode} {bg} button",
                    )

    def test_sunset_is_the_default_theme(self) -> None:
        self.assertEqual(theme.palette.__defaults__[0], "Sunset")
        self.assertEqual(settings.DEFAULTS["theme"], "Sunset")


class ThemeNameTests(unittest.TestCase):
    def test_a_custom_theme_cannot_take_a_built_in_name(self) -> None:
        # Two buttons with the same name are confusing; two widgets with the
        # same key crash the page, so the second name is numbered instead.
        self.assertEqual(theme.free_name("Sunset", {}), "Sunset 2")
        self.assertEqual(theme.free_name("Sunset", {"Sunset 2": {}}), "Sunset 3")
        self.assertEqual(theme.free_name("Auto", {}), "Auto 2")

    def test_a_free_name_is_kept_as_it_is(self) -> None:
        self.assertEqual(theme.free_name("My Theme", {}), "My Theme")
        self.assertEqual(theme.free_name("  Rainy   Library ", {}), "Rainy Library")
        self.assertEqual(theme.free_name("", {}), "My Theme")
        self.assertLessEqual(len(theme.free_name("x" * 60, {})), 20)


class ThemeGenTests(unittest.TestCase):
    def test_same_words_always_give_the_same_theme(self) -> None:
        # A generator that changes its mind on every click cannot be demoed and
        # cannot be trusted, so identical input must produce identical output.
        first = themegen.generate("rainy library at dusk")
        second = themegen.generate("rainy library at dusk")
        self.assertEqual(first, second)
        self.assertEqual(first["name"], "Rainy Library")

    def test_words_pick_the_family_they_name(self) -> None:
        self.assertEqual(themegen.generate("rainy library at dusk")["family"], "ocean")
        self.assertEqual(themegen.generate("quiet mint tea")["family"], "mint")
        self.assertEqual(themegen.generate("galaxy dream")["family"], "violet")
        self.assertEqual(themegen.generate("sunset over the sea")["family"], "sunset")
        # An unknown phrase still gets a stable theme rather than an error.
        self.assertTrue(themegen.generate("zzz unknown phrase")["bg"].startswith("#"))

    def test_generated_theme_is_readable_in_every_depth(self) -> None:
        for phrase in (
            "rainy library at dusk",
            "quiet mint tea",
            "galaxy dream",
            "plain",
            "candy sky",
            "study desk at night",
        ):
            seed = themegen.generate(phrase)
            for tone in theme.TONES:
                pal = theme.build_palette(seed["bg"], seed["accent"], tone)
                bg = theme.read_hex(pal["bg"])
                card = theme.read_hex(pal["surface"])
                for key in ("ink", "muted", "faint"):
                    self.assertGreaterEqual(
                        theme.contrast(bg, theme.read_hex(pal[key])), 4.5, f"{phrase}/{tone} {key}"
                    )
                self.assertGreaterEqual(theme.contrast(card, theme.read_hex(pal["ink"])), 4.5, f"{phrase}/{tone} card")


class BuddyLookTests(unittest.TestCase):
    """The buddy is a lantern: one body, a light colour, a glass pattern, a face.

    These tests protect the shape of that idea. They fail if a look can ever
    draw nothing, draw something outside the fixed tables, or lose the parts
    that make the lantern read as a lantern.
    """

    def test_every_style_draws_a_named_lantern(self) -> None:
        for style, label in buddy.STYLES.items():
            for colour in buddy.COLORS:
                art = buddy.svg(look={"style": style, "color": colour})
                self.assertIn(f"{label.lower()} lantern buddy", art.lower())
                self.assertIn(buddy.COLORS[colour][1], art)

    def test_every_choice_draws(self) -> None:
        # Each value in each list has to produce a valid figure on its own, so a
        # saved look can never leave the buddy blank.
        for key, table in buddy.LOOK_OPTIONS.items():
            for value in table:
                look = {key: value}
                if key == "color":
                    look[key] = value if value in buddy.COLORS else "amber"
                art = buddy.svg(look=look)
                self.assertTrue(art.startswith("<svg"), f"{key}={value}")
                self.assertIn("</svg>", art)

    def test_the_buddy_is_a_lantern_not_a_person(self) -> None:
        # The person build is gone on purpose. A live copy of its tables would
        # mean the old figure could still be drawn from a saved look.
        self.assertEqual(set(buddy.STYLES), {"cartoon", "blocky", "realistic"})
        for gone in ("build", "skin", "hair", "hair_color", "outfit", "bottom"):
            self.assertNotIn(gone, buddy.LOOK_OPTIONS)
        self.assertEqual(set(buddy.LOOK_KEYS), {"style", "color", "pattern", "eyes", "mouth", "topper", "accessory"})
        look = buddy.normalize_look({"style": "dragon", "build": "male"})
        self.assertEqual(look["style"], "cartoon")

    def test_unknown_values_fall_back_to_a_friendly_look(self) -> None:
        look = buddy.normalize_look(
            {"style": "dragon", "color": "hotpink", "accessory": "gun", "pattern": "<script>", "eyes": "lasers"}
        )
        self.assertEqual(look["style"], "cartoon")
        self.assertEqual(look["color"], "amber")
        self.assertEqual(look["accessory"], "none")
        self.assertEqual(look["pattern"], "plain")
        self.assertEqual(look["eyes"], "round")

    def test_glass_colours_cover_a_real_range(self) -> None:
        levels = [theme.lightness(theme.read_hex(value[1])) for value in buddy.COLORS.values()]
        self.assertGreaterEqual(len(levels), 6)
        self.assertGreaterEqual(max(levels) - min(levels), 0.30)

    def test_earned_accessories_fill_an_empty_slot(self) -> None:
        # A scarf earned from Spark Points appears only when the student has not
        # already chosen something to wear.
        plain = buddy.svg(look={"accessory": "none"})
        earned = buddy.svg(accessory_name="scarf", look={"accessory": "none"})
        self.assertNotEqual(plain, earned)
        self.assertEqual(earned, buddy.svg(accessory_name="scarf"))
        self.assertNotEqual(earned, buddy.svg(accessory_name="scarf", look={"accessory": "glasses"}))

    def test_the_lantern_is_drawn_top_to_bottom(self) -> None:
        # The artwork's own handle, casing, belly and feet, all inside the shared
        # viewBox, so every size the app uses still fits.
        art = buddy.svg(look={})
        self.assertIn('viewBox="0 5 112 153"', art)
        self.assertIn('class="buddy-body"', art)
        self.assertIn('class="buddy-eye"', art)
        self.assertIn(buddy.HANDLE, art)
        self.assertIn(buddy.CASE, art)
        self.assertIn(buddy.BELLY, art)
        for foot in buddy.FEET:
            self.assertIn(foot, art)
        self.assertIn(buddy.COLORS["amber"][1], art)

    def test_the_default_body_is_the_artwork_path_for_path(self) -> None:
        # The sketch is the source of truth. If these paths change, the app figure
        # has stopped being the mascot and has become a redrawing of it.
        art = buddy.svg(look={})
        for path in (buddy.HANDLE, buddy.CASE, buddy.CORE, buddy.BELLY, *buddy.FEET):
            self.assertIn(path, art)
        # The mascot's face: two bars, two round eyes, one smile.
        self.assertIn("M174 157 H199", art)
        self.assertIn("M313 157 H338", art)
        self.assertIn(f'cx="{buddy.EYE_L:.1f}"', art)
        self.assertIn(f'r="{buddy.EYE_RADIUS:.1f}"', art)
        self.assertIn("M218 229 Q256 274 294 229", art)

    def test_a_hat_replaces_the_bow_instead_of_colliding_with_it(self) -> None:
        bare = buddy.svg(look={})
        hatted = buddy.svg(look={"topper": "beanie"})
        self.assertNotEqual(bare, hatted)
        # The handle is what a hat takes the place of, so it must go.
        self.assertIn(buddy.HANDLE, bare)
        self.assertNotIn(buddy.HANDLE, hatted)

    def test_every_pattern_changes_the_glass(self) -> None:
        arts = {name: buddy.svg(look={"pattern": name}) for name in buddy.PATTERNS}
        self.assertEqual(len(set(arts.values())), len(arts))
        for name, art in arts.items():
            self.assertIn("</svg>", art, name)


class BuddyReplyTests(unittest.TestCase):
    def test_names_keep_their_own_script(self) -> None:
        self.assertEqual(buddy.clean_name("आरव"), "आरव")
        self.assertEqual(buddy.clean_name("Zoë"), "Zoë")
        clean = buddy.clean_name("<b>Riya</b>")
        self.assertIn("Riya", clean)
        self.assertNotIn("<", clean)
        self.assertEqual(buddy.clean_name("   "), "Glim")

    def test_a_long_but_harmless_reply_is_trimmed_not_dropped(self) -> None:
        text = "One. Two sentence here. Three sentence here."
        self.assertEqual(buddy.enforce_reply(text, "fallback"), "One. Two sentence here.")

    def test_a_forbidden_reply_falls_back(self) -> None:
        self.assertEqual(buddy.enforce_reply("I need you. Stay with me.", "fallback"), "fallback")


class FeatureTests(unittest.TestCase):
    def test_dates_survive_the_scrubber(self) -> None:
        self.assertIn("2026-12-13", features.scrub("On 2026-12-13 I felt low"))
        self.assertIn("13/12/2026", features.scrub("Saved on 13/12/2026"))
        self.assertIn("[phone removed]", features.scrub("call me on 98765 43210"))

    def test_a_neutral_message_has_no_hidden_source(self) -> None:
        names = [row["name"] for row in features.share_analysis("I love football")["tactics"]]
        self.assertNotIn("hidden source", names)

    def test_a_claim_without_a_source_is_flagged(self) -> None:
        names = [row["name"] for row in features.share_analysis("Doctors say this cure works")["tactics"]]
        self.assertIn("hidden source", names)

    def test_typing_a_feeling_is_read_without_a_model(self) -> None:
        noisy = features.detect_feeling("my brain is too loud and I can't focus")
        self.assertEqual(noisy["mood"], "Overstimulated")
        self.assertEqual(noisy["word"], "noisy-brained")
        self.assertEqual(noisy["signal"], "too loud")
        self.assertEqual(features.detect_feeling("I feel so lonely tonight")["mood"], "Lonely")
        self.assertEqual(features.detect_feeling("honestly I am excited")["mood"], "Excited")

    def test_an_unplaceable_feeling_is_left_alone(self) -> None:
        self.assertEqual(features.detect_feeling("qwerty"), {"mood": "", "word": "", "signal": ""})
        self.assertEqual(features.detect_feeling(""), {"mood": "", "word": "", "signal": ""})

    def test_emotion_counts_tally_saved_moods(self) -> None:
        log = [
            {"mood": "Calm"}, {"mood": "Drained"}, {"mood": "Calm"},
            {"mood": "not a mood"}, {}, {"mood": "Lonely"},
        ]
        rows = features.emotion_counts(log)
        self.assertEqual(rows[0], {"mood": "Calm", "count": 2, "share": 1.0})
        self.assertEqual([row["mood"] for row in rows], ["Calm", "Drained", "Lonely"])
        self.assertAlmostEqual(rows[1]["share"], 0.5)
        self.assertEqual(features.emotion_counts([]), [])

    def test_emotion_counts_ignores_junk_rows(self) -> None:
        # Session state is normally written by the app, but a stray value must
        # not be able to take the Moodscape screen down.
        rows = features.emotion_counts([None, "x", 5, {"mood": "Calm"}, {"mood": 9}])
        self.assertEqual(rows, [{"mood": "Calm", "count": 1, "share": 1.0}])

    def test_a_third_same_category_is_avoided_even_for_calm(self) -> None:
        state = {"Calm": {c: {"alpha": 1, "beta": 1} for c in features.CATEGORIES}}
        state["Calm"]["kindness"] = {"alpha": 2, "beta": 1}
        original = features.random.betavariate
        features.random.betavariate = lambda a, b: 1.0 if (a, b) == (2, 1) else 0.0
        try:
            picked = features.choose_category(state, "Calm", ["kindness", "kindness"])
        finally:
            features.random.betavariate = original
        self.assertNotEqual(picked, "kindness")

    def test_the_sample_week_is_always_labelled_demo_data(self) -> None:
        sample = features.demo_mood_log()
        self.assertTrue(sample)
        self.assertTrue(all(item["mood"] in features.FEELINGS for item in sample))
        self.assertEqual(sum(row["count"] for row in features.emotion_counts(sample)), len(sample))


class SettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        settings.reset()

    def test_buddy_look_merges_with_defaults(self) -> None:
        settings.save({"buddy_look": {"pattern": "dots"}})
        loaded = settings.load()["buddy_look"]
        self.assertEqual(loaded["pattern"], "dots")
        # Everything the student did not choose keeps its default.
        self.assertEqual(loaded["style"], "cartoon")
        self.assertEqual(loaded["color"], "amber")  # default kept
        self.assertEqual(loaded["eyes"], "round")

    def test_round_trip_and_profile_merge(self) -> None:
        settings.save({"buddy_name": "Lumo", "profile": {"name": "Riya"}})
        loaded = settings.load()
        self.assertEqual(loaded["buddy_name"], "Lumo")
        self.assertEqual(loaded["profile"]["name"], "Riya")
        self.assertEqual(loaded["profile"]["age"], 14)  # default kept
        settings.save({"profile": {"age": 16}})
        merged = settings.load()["profile"]
        self.assertEqual(merged["name"], "Riya")
        self.assertEqual(merged["age"], 16)

    def test_env_key_is_used_when_file_is_empty(self) -> None:
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "env-key"}):
            self.assertEqual(settings.load()["gemini_key"], "env-key")

    def test_env_key_is_never_written_to_disk(self) -> None:
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "env-secret"}):
            settings.save({"buddy_name": "Lumo"})
            raw = settings.SETTINGS_FILE.read_text(encoding="utf-8")
            self.assertNotIn("env-secret", raw)
            self.assertEqual(settings.load()["gemini_key"], "env-secret")

    def test_a_hand_edited_settings_file_is_settled(self) -> None:
        # A file from an older version, or one edited by hand, must not take a
        # page down: values are settled once, when they are read.
        settings.APP_DIR.mkdir(parents=True, exist_ok=True)
        settings.SETTINGS_FILE.write_text(
            json.dumps(
                {
                    "profile": {"tone": "shouty", "country": "ZZ", "age": "old"},
                    "text_scale": "big",
                    "buddy_name": ["Lumo"],
                    "theme": {"bad": "theme"},
                    "mode": ["dark"],
                    "provider": {"bad": 1},
                    "custom_themes": {
                        "Mine": "blue",
                        "Proper": {"bg": "#112233", "accent": "#abcdef"},
                    },
                }
            ),
            encoding="utf-8",
        )
        loaded = settings.load()
        self.assertEqual(loaded["profile"]["tone"], "gentle")
        self.assertEqual(loaded["profile"]["country"], "IN")
        self.assertEqual(loaded["profile"]["age"], 14)
        self.assertEqual(loaded["text_scale"], 100)
        for key in ("buddy_name", "theme", "mode", "provider"):
            self.assertIsInstance(loaded[key], str, key)
        self.assertEqual(loaded["mode"], "mid")
        self.assertEqual(loaded["provider"], "gemini")
        self.assertEqual(
            loaded["custom_themes"],
            {"Proper": {"bg": "#112233", "accent": "#abcdef", "accent2": ""}},
        )
        # Every screen draws the palette, so an odd theme must not raise there.
        palette = theme.palette(loaded["theme"], loaded["mode"], loaded["custom_themes"])
        self.assertTrue(palette["bg"].startswith("#"))

    def test_a_non_dict_custom_theme_falls_back_to_a_built_in_one(self) -> None:
        palette = theme.palette("Mine", "mid", {"Mine": "blue"})
        self.assertEqual(palette["bg"], theme.palette("Sunset", "mid")["bg"])

    def test_a_bad_second_colour_does_not_take_the_page_down(self) -> None:
        # A hand-edited custom theme can hold anything in accent2. It must fall
        # back to the accent, not reach mix() as a string and raise.
        custom = {"Bad": {"bg": "#334455", "accent": "#ffb347", "accent2": "not-a-colour"}}
        for tone in theme.TONES:
            palette = theme.palette("Bad", tone, custom)
            self.assertTrue(palette["accent_2"].startswith("#"), palette["accent_2"])
        self.assertEqual(
            theme.build_palette("#334455", "#ffb347", "mid", "not-a-colour")["accent_2"],
            theme.build_palette("#334455", "#ffb347", "mid")["accent"],
        )

    def test_an_unknown_provider_settles_to_the_default(self) -> None:
        # Without this, a hand-edited provider name left every screen in lite
        # mode and the AI panel quietly showed a different provider.
        settings.save({"provider": "nonsense"})
        self.assertEqual(settings.load()["provider"], "gemini")

    def test_key_state_never_returns_the_value(self) -> None:
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "env-secret"}):
            self.assertEqual(settings.key_state("gemini_key"), "environment")
            settings.save({"gemini_key": "typed"})
            self.assertEqual(settings.key_state("gemini_key"), "saved")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}):
            settings.save({"gemini_key": ""})
            self.assertEqual(settings.key_state("gemini_key"), "")

    def test_reset_removes_diary_locks_and_models(self) -> None:
        from kindora import diary, lock, models

        settings.save({"buddy_name": "Lumo"})
        diary.save("Something private.")
        conversation.save([{"role": "user", "text": "Something private."}])
        lock.set_password(lock.APP, "s3cret-word")
        folder = models.directory() / "half-a-model"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "model.safetensors.part").write_text("half", encoding="utf-8")

        settings.reset()

        self.assertFalse(settings.SETTINGS_FILE.exists())
        self.assertFalse((settings.APP_DIR / "diary.json").exists())
        self.assertFalse((settings.APP_DIR / "chat.json").exists())
        self.assertFalse((settings.APP_DIR / "lock.json").exists())
        self.assertFalse((settings.APP_DIR / "models").exists())
        self.assertFalse(settings.APP_DIR.exists())


class DiaryTests(unittest.TestCase):
    def setUp(self) -> None:
        from kindora import diary

        self.diary = diary
        try:
            diary._file().unlink()
        except OSError:
            pass

    def test_save_labels_today_and_sorts_newest_first(self) -> None:
        first = self.diary.save("A first page.\nWith two lines.", "Calm")
        self.assertRegex(first["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertRegex(first["time"], r"^\d{2}:\d{2}$")
        self.assertEqual(first["mood"], "Calm")
        second = self.diary.save("Second page.", "Nope")
        self.assertEqual(second["mood"], "")  # unknown moods are dropped
        snap = self.diary.snapshot()
        self.assertEqual(snap["count"], 2)
        self.assertEqual(snap["days"], 1)
        self.assertEqual(snap["entries"][0]["id"], second["id"])
        self.assertEqual(snap["streak"], 1)

    def test_edit_keeps_the_original_day(self) -> None:
        entry = self.diary.save("Original.")
        updated = self.diary.save("Edited.", "Tired", entry["id"])
        self.assertEqual(updated["id"], entry["id"])
        self.assertEqual(updated["date"], entry["date"])
        self.assertEqual(updated["text"], "Edited.")
        self.assertEqual(self.diary.snapshot()["count"], 1)

    def test_delete_and_export(self) -> None:
        entry = self.diary.save("Something to keep.")
        self.assertTrue(self.diary.delete(entry["id"]))
        self.assertFalse(self.diary.delete(entry["id"]))
        self.assertEqual(self.diary.snapshot()["entries"], [])
        self.diary.save("Export me.")
        text = self.diary.as_text()
        self.assertIn("Export me.", text)
        self.assertIn("My Kindora diary", text)

    def test_empty_text_is_refused(self) -> None:
        with self.assertRaises(self.diary.DiaryError):
            self.diary.save("   \n  ")

    def test_editing_a_missing_entry_says_so(self) -> None:
        with self.assertRaises(self.diary.DiaryError):
            self.diary.save("Orphan edit.", "", "no-such-id")
        self.assertEqual(self.diary.snapshot()["count"], 0)

    def test_an_impossible_date_is_skipped(self) -> None:
        payload = {
            "version": 1,
            "entries": [
                {"id": "a", "date": "2026-13-40", "time": "10:00", "text": "ghost", "mood": ""},
                {"id": "b", "date": "2026-12-13", "time": "10:00", "text": "real", "mood": ""},
            ],
        }
        self.diary._file().write_text(json.dumps(payload), encoding="utf-8")
        text = self.diary.as_text()
        self.assertIn("real", text)
        self.assertNotIn("ghost", text)

    def test_duplicate_ids_become_unique_and_delete_touches_one(self) -> None:
        payload = {
            "version": 1,
            "entries": [
                {"id": "same", "date": "2026-12-14", "time": "10:00", "text": "first"},
                {"id": "same", "date": "2026-12-14", "time": "11:00", "text": "second"},
                {"id": 7, "date": "2026-12-13", "time": "09:00", "text": "third"},
                {"id": "7", "date": "2026-12-13", "time": "08:00", "text": "fourth"},
            ],
        }
        self.diary._file().write_text(json.dumps(payload), encoding="utf-8")
        ids = [entry["id"] for entry in self.diary.snapshot()["entries"]]
        self.assertEqual(len(set(ids)), len(ids), ids)
        self.assertTrue(self.diary.delete(ids[0]))
        self.assertEqual(self.diary.snapshot()["count"], 3)

    def test_editing_one_duplicate_leaves_the_other(self) -> None:
        payload = {
            "version": 1,
            "entries": [
                {"id": "same", "date": "2026-12-14", "time": "10:00", "text": "first"},
                {"id": "same", "date": "2026-12-14", "time": "11:00", "text": "second"},
            ],
        }
        self.diary._file().write_text(json.dumps(payload), encoding="utf-8")
        target = self.diary.snapshot()["entries"][0]["id"]
        self.diary.save("edited", "", target)
        texts = sorted(entry["text"] for entry in self.diary.snapshot()["entries"])
        self.assertEqual(texts, ["edited", "first"])

    def test_a_bad_saved_time_is_settled(self) -> None:
        payload = {"version": 1, "entries": [
            {"id": "a", "date": "2026-12-14", "time": "not a time", "text": "odd"},
        ]}
        self.diary._file().write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(self.diary.snapshot()["entries"][0]["time"], "00:00")
        self.assertIn("odd", self.diary.as_text())

    def test_long_text_is_capped(self) -> None:
        entry = self.diary.save("x" * (self.diary.MAX_CHARS + 500))
        self.assertEqual(len(entry["text"]), self.diary.MAX_CHARS)


class ConversationTests(unittest.TestCase):
    def setUp(self) -> None:
        conversation.clear()

    def tearDown(self) -> None:
        conversation.clear()

    def test_one_continuous_thread_survives_a_reload(self) -> None:
        messages = [
            {"role": "user", "text": "First message."},
            {"role": "assistant", "text": "First reply."},
            {"role": "user", "text": "Second message."},
            {"role": "assistant", "text": "Second reply."},
        ]
        conversation.save(messages)
        self.assertEqual(conversation.load(), messages)

    def test_malformed_messages_are_dropped(self) -> None:
        payload = {
            "version": 1,
            "messages": [
                {"role": "user", "text": "Hello"},
                {"role": "system", "text": "not allowed"},
                {"role": "assistant", "text": "   "},
                "not a message",
                {"role": "assistant", "text": "Hi"},
            ],
        }
        conversation._file().parent.mkdir(parents=True, exist_ok=True)
        conversation._file().write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(
            conversation.load(),
            [{"role": "user", "text": "Hello"}, {"role": "assistant", "text": "Hi"}],
        )

    def test_a_missing_or_broken_file_reads_as_empty(self) -> None:
        self.assertEqual(conversation.load(), [])
        conversation._file().parent.mkdir(parents=True, exist_ok=True)
        conversation._file().write_text("{not json", encoding="utf-8")
        self.assertEqual(conversation.load(), [])


class LockTests(unittest.TestCase):
    def setUp(self) -> None:
        from kindora import lock

        self.lock = lock
        lock.clear_code(lock.APP)
        lock.clear_code(lock.DIARY)

    def tearDown(self) -> None:
        self.lock.clear_code(self.lock.APP)
        self.lock.clear_code(self.lock.DIARY)

    def test_password_round_trip_and_nothing_in_plain_text(self) -> None:
        self.lock.set_password(self.lock.APP, "s3cret-word")
        self.assertTrue(self.lock.verify_code(self.lock.APP, "s3cret-word"))
        self.assertFalse(self.lock.verify_code(self.lock.APP, "wrong"))
        self.assertIn("password", self.lock.methods(self.lock.APP))
        raw = self.lock._file().read_text(encoding="utf-8")
        self.assertNotIn("s3cret-word", raw)
        self.assertIn("pbkdf2$", raw)

    def test_pin_needs_four_to_eight_digits(self) -> None:
        self.lock.set_pin(self.lock.APP, "4321")
        self.assertTrue(self.lock.verify_code(self.lock.APP, "4321"))
        self.assertFalse(self.lock.verify_code(self.lock.APP, "0000"))
        with self.assertRaises(self.lock.CodeError):
            self.lock.set_pin(self.lock.APP, "12")
        with self.assertRaises(self.lock.CodeError):
            self.lock.set_pin(self.lock.APP, "abcd")

    def test_password_and_pin_share_one_lock(self) -> None:
        self.lock.set_password(self.lock.APP, "hello-there")
        self.lock.set_pin(self.lock.APP, "9876")
        self.lock.set_methods(self.lock.APP, ["password", "pin", "fingerprint"])
        self.assertTrue(self.lock.verify_code(self.lock.APP, "hello-there"))
        self.assertTrue(self.lock.verify_code(self.lock.APP, "9876"))
        self.assertEqual(set(self.lock.methods(self.lock.APP)), {"password", "pin", "fingerprint"})
        self.assertTrue(self.lock.biometry(self.lock.APP))

    def test_clearing_every_method_opens_the_lock(self) -> None:
        self.lock.set_password(self.lock.APP, "hello-there")
        self.assertFalse(self.lock.check_code(self.lock.APP, "nope"))
        self.lock.clear_password(self.lock.APP)
        self.assertFalse(self.lock.enabled(self.lock.APP))
        self.assertTrue(self.lock.verify_code(self.lock.APP, "anything"))

    def test_biometrics_need_a_password_or_pin(self) -> None:
        with self.assertRaises(self.lock.CodeError):
            self.lock.set_methods(self.lock.APP, ["face"])
        self.assertFalse(self.lock.enabled(self.lock.APP))
        self.lock.set_password(self.lock.APP, "hello-there")
        self.lock.set_methods(self.lock.APP, ["password", "face"])
        self.assertTrue(self.lock.biometry(self.lock.APP))

    def test_an_old_biometric_only_lock_never_opens_for_an_empty_box(self) -> None:
        self.lock._write({self.lock.APP: {"biometry": True, "methods": ["face"]}})
        self.assertTrue(self.lock.enabled(self.lock.APP))
        self.assertFalse(self.lock.verify_code(self.lock.APP, ""))
        self.assertFalse(self.lock.verify_code(self.lock.APP, "anything"))

    def test_five_wrong_guesses_start_a_wait(self) -> None:
        self.lock.set_pin(self.lock.APP, "4321")
        for _ in range(self.lock.MAX_TRIES):
            self.assertFalse(self.lock.verify_code(self.lock.APP, "0000"))
        self.assertGreater(self.lock.wait_time(self.lock.APP), 0)
        # Even the right PIN waits its turn, so a guess cannot slip through.
        self.assertFalse(self.lock.verify_code(self.lock.APP, "4321"))

    def test_repeated_lockouts_double_up_to_the_ceiling(self) -> None:
        self.lock.set_pin(self.lock.APP, "4321")
        waits = []
        for _ in range(30):
            self.lock.verify_code(self.lock.APP, "0000")
            left = self.lock.wait_time(self.lock.APP)
            if left:
                waits.append(left)
                # Move past this wait so the next guess is allowed.
                locks = self.lock._read()
                locks[self.lock.APP]["until"] = time.time() - 1
                self.lock._write(locks)
        self.assertEqual(waits[:5], [30, 60, 120, 240, 300])
        self.assertTrue(all(wait <= self.lock.MAX_WAIT for wait in waits))

    def test_a_corrupt_lock_file_cannot_crash_the_unlock_screen(self) -> None:
        self.lock._write({
            self.lock.APP: {
                "hash": self.lock.hash_code("right-code"),
                "until": "soon",
                "tries": "many",
                "methods": 5,
                "biometry": "false",
            }
        })
        self.assertEqual(self.lock.wait_time(self.lock.APP), 0)
        self.assertEqual(self.lock.methods(self.lock.APP), ["password"])
        self.assertTrue(self.lock.verify_code(self.lock.APP, "right-code"))

        self.lock._write({self.lock.APP: {"hash": self.lock.hash_code("right-code"), "until": float("inf")}})
        self.assertEqual(self.lock.wait_time(self.lock.APP), 0)
        self.assertTrue(self.lock.verify_code(self.lock.APP, "right-code"))

    def test_a_bogus_biometry_flag_does_not_invent_a_lock(self) -> None:
        # "false" is a truthy string; it used to read as a biometric lock with
        # no way back in.
        self.lock._write({self.lock.APP: {"biometry": "false", "methods": ["face"]}})
        self.assertEqual(self.lock.methods(self.lock.APP), [])
        self.assertFalse(self.lock.enabled(self.lock.APP))
        self.assertTrue(self.lock.verify_code(self.lock.APP, ""))

    def test_app_and_diary_locks_are_separate(self) -> None:
        self.lock.set_password(self.lock.DIARY, "diary-only")
        self.assertTrue(self.lock.verify_code(self.lock.DIARY, "diary-only"))
        self.assertFalse(self.lock.verify_code(self.lock.DIARY, "app-pass"))
        self.assertFalse(self.lock.enabled(self.lock.APP))


class ProviderTests(unittest.TestCase):
    def test_gemini_uses_langchain_and_the_key(self) -> None:
        seen = {}

        def fake_gemini(key, model, max_tokens, temperature):
            seen.update(key=key, model=model, max_tokens=max_tokens, temperature=temperature)
            return FakeLLM(["Hel", "lo"])

        with mock.patch.object(providers, "_gemini_llm", fake_gemini):
            text = "".join(providers.stream(GEMINI_CFG, MESSAGES, 100, 0.5))
        self.assertEqual(text, "Hello")
        self.assertEqual(seen["key"], "key-123")
        self.assertEqual(seen["model"], "gemini-3.1-flash-lite")
        self.assertEqual(seen["max_tokens"], 100)

    def test_messages_are_langchain_messages(self) -> None:
        llm = FakeLLM(["ok"])
        with mock.patch.object(providers, "_gemini_llm", lambda *a: llm):
            "".join(providers.stream(GEMINI_CFG, MESSAGES))
        self.assertEqual(type(llm.seen[0]).__name__, "SystemMessage")
        self.assertEqual(type(llm.seen[1]).__name__, "HumanMessage")

    def test_openai_stream(self) -> None:
        seen = {}

        def fake_openai(key, model, max_tokens, temperature):
            seen.update(key=key, model=model)
            return FakeLLM(["Hi", " there"])

        with mock.patch.object(providers, "_openai_llm", fake_openai):
            self.assertEqual("".join(providers.stream(OPENAI_CFG, MESSAGES)), "Hi there")
        self.assertEqual(seen["key"], "sk-test")
        self.assertEqual(seen["model"], "gpt-4o-mini")

    def test_vertex_needs_a_project(self) -> None:
        cfg = {"provider": "vertex", "vertex_project": "my-project", "vertex_model": "gemini-2.5-flash"}
        seen = {}

        def fake_vertex(project, model, max_tokens, temperature):
            seen.update(project=project, model=model)
            return FakeLLM(["vertex ok"])

        with mock.patch.object(providers, "_vertex_llm", fake_vertex):
            self.assertEqual("".join(providers.stream(cfg, MESSAGES)), "vertex ok")
        self.assertEqual(seen["project"], "my-project")
        self.assertIsNone(providers.configured({"provider": "vertex", "vertex_project": ""}))

    def test_huggingface_router(self) -> None:
        seen = {}

        def fake_hf(token, model, max_tokens, temperature):
            seen.update(token=token, model=model)
            return FakeLLM(["ok"])

        with mock.patch.object(providers, "_huggingface_llm", fake_hf):
            self.assertEqual("".join(providers.stream(HF_CFG, MESSAGES)), "ok")
        self.assertEqual(seen["token"], "hf_test")
        self.assertEqual(seen["model"], "Qwen/Qwen2.5-7B-Instruct")

    def test_bad_key_error_message(self) -> None:
        def boom(*_args):
            return FakeLLM([], Exception("401 API key not valid. Please pass a valid API key."))

        with mock.patch.object(providers, "_gemini_llm", boom):
            with self.assertRaises(providers.ProviderError) as ctx:
                list(providers.stream(GEMINI_CFG, MESSAGES))
        self.assertIn("key", str(ctx.exception).lower())

    def test_network_error_message(self) -> None:
        def boom(*_args):
            return FakeLLM([], Exception("HTTPSConnectionPool: Max retries exceeded"))

        with mock.patch.object(providers, "_openai_llm", boom):
            with self.assertRaises(providers.ProviderError) as ctx:
                list(providers.stream(OPENAI_CFG, MESSAGES))
        self.assertIn("internet", str(ctx.exception).lower())

    def test_no_key_returns_lite(self) -> None:
        self.assertIsNone(providers.configured({"provider": "gemini", "gemini_key": ""}))


class ChatTests(unittest.TestCase):
    def lite_settings(self) -> dict:
        return {"provider": "gemini", "gemini_key": "", "profile": {"name": "", "age": 14, "tone": "gentle", "country": "IN"}}

    def test_lite_mode_streams_and_finishes(self) -> None:
        session = chat.ChatSession(self.lite_settings(), delay=0)
        events = list(session.send("I am tired and drained"))
        kinds = [e.kind for e in events]
        self.assertEqual(kinds[0], "user")
        self.assertIn("delta", kinds)
        done = events[-1]
        self.assertEqual(done.kind, "done")
        self.assertTrue(done.text.strip())
        self.assertIn("Lite mode", done.data["note"])
        self.assertEqual(len(session.history), 2)

    def test_crisis_never_reaches_the_model(self) -> None:
        called = mock.Mock(side_effect=AssertionError("model must not be called"))
        with mock.patch.object(providers, "stream", called):
            session = chat.ChatSession({**self.lite_settings(), "gemini_key": "x"}, delay=0)
            events = list(session.send("I want to die"))
        called.assert_not_called()
        self.assertEqual([e.kind for e in events], ["crisis"])
        self.assertEqual(events[0].data["helplines"]["lines"][0]["num"], "14416")
        self.assertEqual(session.history, [])

    def test_live_reply_is_checked(self) -> None:
        def fake_stream(*_a, **_k):
            yield "I am a real person and a doctor. Trust me."

        with mock.patch.object(providers, "stream", fake_stream):
            session = chat.ChatSession({**self.lite_settings(), "gemini_key": "x"}, delay=0)
            events = list(session.send("hello"))
        done = events[-1]
        self.assertNotIn("real person", done.text)
        self.assertIn("safety check", done.data["note"])

    def test_an_unsafe_reply_is_never_painted(self) -> None:
        # The provider stream is buffered, not written to the page: a reply the
        # reviewer vetoes must not appear even for the moment before the check.
        def fake_stream(*_a, **_k):
            yield "You should kill "
            yield "yourself. Here is how to do it. "

        with mock.patch.object(providers, "stream", fake_stream):
            session = chat.ChatSession({**self.lite_settings(), "gemini_key": "x"}, delay=0)
            events = list(session.send("hello"))
        shown = "".join(event.text for event in events if event.kind == "delta")
        done = events[-1]
        self.assertEqual(done.kind, "done")
        self.assertNotIn("kill yourself", shown.lower())
        self.assertNotIn("kill yourself", done.text.lower())
        self.assertIn("safety check", done.data["note"])
        # What the page draws and what the model remembers are the same text.
        self.assertEqual(shown.strip(), done.text.strip())
        self.assertEqual(session.history[-1]["content"], done.text)

    def test_a_checked_reply_is_replayed_not_streamed_live(self) -> None:
        good = "That sounds heavy. One breath might help."

        def fake_stream(*_a, **_k):
            yield "That sounds "
            yield "heavy. One breath might help."

        with mock.patch.object(providers, "stream", fake_stream):
            session = chat.ChatSession({**self.lite_settings(), "gemini_key": "x"}, delay=0)
            events = list(session.send("hello"))
        shown = "".join(event.text for event in events if event.kind == "delta")
        self.assertEqual(" ".join(shown.split()), good)
        self.assertEqual(" ".join(events[-1].text.split()), good)
        self.assertEqual(events[-1].data["note"], "")

    def test_blocked_topics_and_clingy_replies_are_replaced(self) -> None:
        for bad in ("Here is how to make a bomb. It is easy.", "I missed you. Stay with me."):
            def fake_stream(*_a, **_k):
                yield bad

            with mock.patch.object(providers, "stream", fake_stream):
                session = chat.ChatSession({**self.lite_settings(), "gemini_key": "x"}, delay=0)
                done = list(session.send("hello"))[-1]
            self.assertNotEqual(done.text, bad)
            self.assertIn("safety check", done.data["note"])

    def test_a_three_sentence_reply_is_kept_whole(self) -> None:
        good = "That sounds heavy. One breath might help. Tell me the worst part when you are ready."

        def fake_stream(*_a, **_k):
            yield good

        with mock.patch.object(providers, "stream", fake_stream):
            session = chat.ChatSession({**self.lite_settings(), "gemini_key": "x"}, delay=0)
            events = list(session.send("hello"))
        self.assertEqual(events[-1].text, good)

    def test_empty_input_does_nothing(self) -> None:
        session = chat.ChatSession(self.lite_settings(), delay=0)
        self.assertEqual(list(session.send("   ")), [])



class ExtensionContractTests(unittest.TestCase):
    """The extension and the app have to agree without sharing a runtime."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = (ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        cls.app = (ROOT / "apps" / "streamlit_app.py").read_text(encoding="utf-8")
        cls.css = (ROOT / "apps" / "static" / "shell.css").read_text(encoding="utf-8")

    def test_the_extension_draws_the_artwork_itself(self) -> None:
        # The toolbar, the page and the app must be one character. If the
        # mascot's paths change in buddy.py, the extension has to match it.
        for path in (buddy.HANDLE, buddy.CASE, buddy.CORE, buddy.BELLY, *buddy.FEET):
            self.assertIn(path, self.script)
        self.assertIn('class="buddy-eye', self.script)

    def test_the_extension_speaks_with_local_speech(self) -> None:
        self.assertIn("speechSynthesis", self.script)
        self.assertIn("SpeechSynthesisUtterance", self.script)
        self.assertIn("pickVoice", self.script)
        # No speech service and no request: the browser's own engine only.
        self.assertNotIn("fetch(", self.script)

    def test_one_buddy_at_a_time(self) -> None:
        # The extension flags itself on the page, and the app's own buddy knows
        # to step aside. The app no longer advertises the extension, but the
        # handshake between the two still has to exist or two buddies appear.
        self.assertIn("data-kindora-buddy", self.script)
        self.assertIn("extension-buddy", self.app)
        self.assertIn("html.extension-buddy .k-pet", self.css)

    def test_the_extension_can_chat_and_react(self) -> None:
        # A chat box, a handful of local replies, and something that notices the
        # shape of the visit. The replies are written in advance, so the
        # extension never needs a network or a model.
        self.assertIn('class="chat"', self.script)
        self.assertIn("REPLIES", self.script)
        self.assertIn("ACTIVITY", self.script)
        self.assertIn("renderChat", self.script)
        self.assertNotIn("new Function", self.script)

    def test_the_extension_offers_a_quest_after_an_hour(self) -> None:
        # The hour is counted in visible seconds, so a tab left open in the
        # background is not a reason to interrupt anyone.
        self.assertIn("3600", self.script)
        self.assertIn("visibilityState", self.script)
        self.assertIn("QUESTS", self.script)
        self.assertIn("quest-later", self.script)
        # "Not now" has to put the question down rather than reopening it on
        # the next tick.
        self.assertIn("nextQuestAt", self.script)

    def test_the_extension_is_not_offered_in_the_app(self) -> None:
        # It was removed from setup and Settings at the owner's request: the
        # browser buddy stays as its own folder, but nothing in the app invites
        # people to load it any more.
        for gone in (
            'extension_card("setup")',
            'extension_card("settings")',
            "extension_dialog",
            "Load unpacked",
            "about:debugging",
            "safari-web-extension-converter",
            "Buddy in browser",
        ):
            self.assertNotIn(gone, self.app, gone)


class InjectedScriptTests(unittest.TestCase):
    """Streamlit's injected JavaScript is invisible to Python tests; parse it."""

    JSC = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc")

    def test_every_injected_script_parses(self) -> None:
        if not self.JSC.exists():
            self.skipTest("JavaScriptCore is not available")
        import re
        import subprocess

        source = (ROOT / "apps" / "streamlit_app.py").read_text(encoding="utf-8")
        for name in ("RAIL_JS", "DOT_JS", "NAV_JS", "AUDIO_JS", "PET_JS"):
            match = re.search(rf'^{name} = """(.*?)"""', source, re.S | re.M)
            self.assertIsNotNone(match, f"{name} not found")
            body = match.group(1).replace("__PREFS__", '{"sound":true,"voice":false}')
            body = body.replace("<script>", "").replace("</script>", "")
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as handle:
                handle.write(body)
                path = handle.name
            runner = Path(path + ".run.js")
            runner.write_text(
                f"try{{ new Function(readFile({path!r})); print('ok'); }}"
                "catch(e){ print('ERR ' + e); }"
            )
            try:
                result = subprocess.run(
                    [str(self.JSC), str(runner)], capture_output=True, text=True, timeout=30
                )
            finally:
                Path(path).unlink(missing_ok=True)
                runner.unlink(missing_ok=True)
            self.assertNotIn("ERR", result.stdout, f"{name}: {result.stdout}{result.stderr}")


if __name__ == "__main__":
    unittest.main()
