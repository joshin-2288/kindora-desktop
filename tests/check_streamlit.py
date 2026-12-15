"""Run the Streamlit app headless and check the first screens."""
from __future__ import annotations

import tempfile
import os
import sys
from pathlib import Path

os.environ["KINDORA_HOME"] = tempfile.mkdtemp(prefix="kindora-streamlit-")
# The smoke test must never reach a real provider: it should pass offline, with
# no key and no waiting on the network.
for _key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "HF_TOKEN", "HUGGINGFACE_API_KEY"):
    os.environ.pop(_key, None)

from datetime import date

from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kindora import buddy, lock, models, settings  # noqa: E402

TODAY = date.today()

app = AppTest.from_file(str(ROOT / "apps" / "streamlit_app.py"), default_timeout=60)
app.run()
assert not app.exception, [str(e) for e in app.exception]
welcome = " ".join(block.value for block in app.markdown)
assert "Get started" in welcome or app.button, "welcome screen missing"
print("welcome ok, buttons:", [b.label for b in app.button])

button = next(b for b in app.button if b.label == "Get started")
button.click().run()
assert not app.exception, [str(e) for e in app.exception]
assert app.text_input, "setup step 1 fields missing"
print("setup step 1 ok:", [t.label for t in app.text_input])

app.text_input[0].set_value("Riya")
app.text_input[1].set_value("Lumo")
next(b for b in app.button if b.label == "Continue").click().run()
assert not app.exception, [str(e) for e in app.exception]
assert not app.slider and not app.number_input, "the old age controls are still drawn"
day_box, month_box, year_box = app.selectbox[0], app.selectbox[1], app.selectbox[2]
assert [box.label for box in (day_box, month_box, year_box)] == ["Day", "Month", "Year"]
month_box.set_value(TODAY.strftime("%B")).run()
year_box.set_value(TODAY.year - 15).run()
day_box.set_value(TODAY.day).run()
assert not app.exception, [str(e) for e in app.exception]
assert ">15<" in " ".join(block.value for block in app.markdown), "birthday did not set the age"
next(b for b in app.button if b.label == "Continue").click().run()
assert not app.exception
next(b for b in app.button if b.label == "Continue").click().run()
assert not app.exception
next(b for b in app.button if b.label == "Continue").click().run()
assert not app.exception
# The lock step sits between the country and the model download.
assert any(c.label == "Use a password" for c in app.checkbox), "lock step missing"
assert any(c.label == "Face unlock" for c in app.checkbox), "face unlock option missing"
assert any(c.label == "Fingerprint unlock" for c in app.checkbox), "fingerprint option missing"
next(b for b in app.button if b.label == "Skip for now").click().run()
assert not app.exception
assert app.radio, "model step missing"
print("setup wizard ok up to the model step, including the lock step")

next(b for b in app.button if b.label == "Skip for now").click().run()
assert not app.exception, [str(e) for e in app.exception]
next(b for b in app.button if b.label == "Come in").click().run()
assert not app.exception, [str(e) for e in app.exception]
rail_doc = " ".join(block.value for block in app.markdown)
assert 'class="k-rail"' in rail_doc, "rail missing"
for label in ("Moodscape", "Talk it through", "Diary", "Kind rewrite", "Pause &amp; share", "Offline quests"):
    assert label in rail_doc, f"rail link missing: {label}"
# The buddy switch lives right above Settings, and carries both labels so the
# button can change its mind without a page load.
assert 'class="rail-buddy"' in rail_doc, "show/hide buddy switch missing from the rail"
assert "Hide buddy" in rail_doc and "Show buddy" in rail_doc, "buddy switch has no labels"
assert rail_doc.index('<button class="rail-buddy"') < rail_doc.index('<a class="foot-link'), (
        "buddy switch is not above Settings"
    )
print("app rail ok: icons, links and the buddy switch")

def open_view(at, view: str) -> None:
    """Follow a rail link: the view now lives in the address bar."""
    at.query_params.clear()
    at.query_params["view"] = view
    at.run()


open_view(app, "diary")
assert not app.exception, [str(e) for e in app.exception]
# Moving between views is something the buddy notices: one fresh line, then it
# settles back to its ordinary per-screen comments.
greeting = app.session_state["pet_event"] or {}
assert "page is yours" in greeting.get("text", ""), f"buddy did not react to the view change: {greeting}"
diary_doc = " ".join(block.value for block in app.markdown)
assert "Diary" in diary_doc, "diary screen missing"
assert any(b.label == "Save entry" for b in app.button), "diary save button missing"
assert any(b.label == "Download your diary" for b in app.download_button), "diary export missing"
app.text_area[0].set_value("Today I took a small walk.")
next(b for b in app.button if b.label == "Save entry").click().run()
assert not app.exception, [str(e) for e in app.exception]
diary_doc = " ".join(block.value for block in app.markdown)
assert "Today I took a small walk." in diary_doc, "saved diary entry not shown"
saved = app.session_state["pet_event"] or {}
assert "written down" in saved.get("text", ""), f"buddy did not react to the save: {saved}"
print("diary screen opens, saves and lists an entry")

open_view(app, "talk")
assert not app.exception, [str(e) for e in app.exception]
talk_doc = " ".join(block.value for block in app.markdown)
assert "Talk it through" in talk_doc, "talk screen missing its heading"
assert "talk-svg" in talk_doc, "talk screen has no buddy drawing"
# The old screen drew the brand mark inside the column, which stretched across
# the whole pane. The buddy is the only drawing inside the empty state now; the
# small mark in the rail is fine.
empty = talk_doc.split('class="empty-center', 1)[1].split("</div>", 1)[0]
assert 'class="logo' not in empty, "the oversized brand mark is back on the talk screen"
assert "talk-svg" in empty, "the empty state has no buddy"
for mood in ("Calm", "Frustrated", "Lonely"):
    assert any(b.label.endswith(mood) for b in app.button), f"mood button missing: {mood}"
print("talk screen shows the buddy and the mood buttons")

next(b for b in app.button if b.label.endswith("Drained")).click().run()
assert not app.exception, [str(e) for e in app.exception]
talk_doc = " ".join(block.value for block in app.markdown)
assert "drained" in talk_doc.lower(), "the chosen mood did not reach the chat"
# The transcript is drawn by the app itself now (so both voices can be styled),
# not by st.chat_message.
assert 'class="k-msg' in talk_doc, "the conversation did not draw a message"
assert "k-msg me" in talk_doc, "the user's own message has no bubble"
print("picking a mood starts the conversation")
app.session_state["msgs"] = []
app.session_state["note"] = ""
open_view(app, "moodscape")

app.query_params.clear()
app.query_params["screen"] = "settings"
app.run()
assert not app.exception, [str(e) for e in app.exception]
text = " ".join(block.value for block in app.markdown)
assert 'class="k-rail"' in text, "settings rail missing"
for label in ("App lock", "Your buddy", "Theme", "AI model", "Privacy"):
    assert label in text, f"settings link missing: {label}"
assert "Customize" not in text, "the old Customize section should be merged into Your buddy"
assert "Close settings" in text, "settings back link missing"
print("settings rail ok: icons and links rendered")

for panel in ("you", "lock", "buddy", "theme", "model", "privacy"):
    app.session_state["settings-panel"] = panel
    app.run()
    assert not app.exception, (panel, [str(e) for e in app.exception])
    body = " ".join(block.value for block in app.markdown)
    assert 'class="k-rail"' in body, f"{panel} panel lost the rail"
    if panel == "lock":
        assert any(b.label == "Save lock" for b in app.button), "lock settings save missing"
        assert any(c.label == "Use a password" for c in app.checkbox), "lock settings methods missing"
    if panel == "privacy":
        # The guardrail table has to be really drawn, not left to Streamlit's
        # data grid, which is close to invisible on the dark theme.
        assert 'class="k-table"' in body, "guardrail table missing from the privacy panel"
        assert "I want to die" in body, "guardrail table has no rows"
    if panel == "buddy":
        assert any(t.label == "Buddy name" for t in app.text_input), "buddy name field missing from merged panel"
        assert any(b.label == "Save buddy" for b in app.button), "merged buddy save button missing"
        # The buddy is the lantern mascot now: one light, a pattern, a face, and
        # two worn things. Every control has to be reachable from this panel.
        for field in ("Style", "Light colour", "Glass pattern", "Eyes", "Mouth", "Headwear", "Accessory"):
            found = any(r.label == field for r in app.radio) or any(
                b.label == field for b in app.selectbox
            )
            assert found, f"avatar {field.lower()} missing"
        style = next(r for r in app.radio if r.label == "Style")
        assert list(style.options) == [buddy.STYLES[key] for key in buddy.STYLES], style.options
        colour = next(b for b in app.selectbox if b.label == "Light colour")
        assert "Auto" in list(colour.options)[0], colour.options
        assert len(colour.options) == len(buddy.COLORS) + 1, colour.options
        pattern = next(r for r in app.radio if r.label == "Glass pattern")
        assert list(pattern.options) == [buddy.PATTERNS[key] for key in buddy.PATTERNS], pattern.options
        # Resetting the mascot used to write widget state after the widgets were
        # built, which took the whole Settings page down.
        next(b for b in app.button if b.label == "Back to the mascot").click().run()
        assert not app.exception, [str(e) for e in app.exception]
        assert settings.load()["buddy_look"] == buddy.DEFAULT_LOOK, settings.load()["buddy_look"]
        assert any(t.label == "Buddy name" for t in app.text_input), "the panel did not survive the reset"
print("every settings panel renders")

# Every provider in the picker must render, not just Gemini.
app.session_state["settings-panel"] = "model"
app.run()
for provider in ("gemini", "openai", "vertex", "huggingface", "local"):
    app.selectbox[0].set_value(provider).run()
    assert not app.exception, (provider, [str(e) for e in app.exception])
print("every provider in the AI model panel renders")

# Sound and voice must stay off once "Keep it silent" is clicked: a checkbox
# that still holds "on" would quietly switch them back on at the next Save.
app.session_state["settings-panel"] = "you"
app.run()
assert not app.exception, [str(e) for e in app.exception]
next(b for b in app.button if b.label == "Keep it silent").click().run()
assert not app.exception, [str(e) for e in app.exception]
assert app.session_state["set-sound"] is False, "sound stayed on after Keep it silent"
assert app.session_state["set-voice"] is False, "voice stayed on after Keep it silent"
stored = settings.load()
assert stored["sound"] is False and stored["voice"] is False, "silence was not saved"
print("Keep it silent really turns both switches off")

# The text scaler is a real setting, not a label: it writes the file and the
# injected CSS carries the multiplier the stylesheet reads.
assert any(sl.label == "Text size" for sl in app.slider), "text size slider missing"
next(sl for sl in app.slider if sl.label == "Text size").set_value(120).run()
assert not app.exception, [str(e) for e in app.exception]
assert settings.load()["text_scale"] == 120, settings.load().get("text_scale")
styles = " ".join(block.value for block in app.markdown)
assert "--ts:1.20" in styles, "the text-size setting did not reach the stylesheet"
next(sl for sl in app.slider if sl.label == "Text size").set_value(100).run()
assert not app.exception, [str(e) for e in app.exception]
print("text size is saved and reaches the stylesheet")

# A settings file from an older copy, or one edited by hand, can hold a tone or
# country no list knows and a text size that is not a number. The panels have to
# fall back to a safe choice instead of taking the whole page down.
app.session_state["cfg"]["profile"]["tone"] = "shouty"
app.session_state["cfg"]["profile"]["country"] = "ZZ"
app.session_state["cfg"]["text_scale"] = "big"
app.run()
assert not app.exception, [str(e) for e in app.exception]
assert any(box.label == "How I talk" for box in app.selectbox), "tone picker disappeared"
assert any(box.label == "Country (for helplines)" for box in app.selectbox), "country picker disappeared"
assert any(sl.label == "Text size" for sl in app.slider), "text size slider disappeared"
app.session_state["cfg"]["profile"]["tone"] = "gentle"
app.session_state["cfg"]["profile"]["country"] = "IN"
app.session_state["cfg"]["text_scale"] = 100
app.run()
assert not app.exception, [str(e) for e in app.exception]
print("a hand-edited settings file cannot crash the You panel")

# A custom theme that is not a colour map cannot be drawn, but it must not stop
# every screen from rendering either.
app.session_state["cfg"]["custom_themes"] = {"Mine": "blue"}
app.session_state["cfg"]["theme"] = "Mine"
app.run()
assert not app.exception, [str(e) for e in app.exception]
assert 'class="k-rail"' in " ".join(block.value for block in app.markdown), "bad theme lost the page"
app.session_state["cfg"]["custom_themes"] = {}
app.session_state["cfg"]["theme"] = "Sunset"
app.run()
assert not app.exception, [str(e) for e in app.exception]
print("a malformed custom theme falls back instead of crashing every page")

# Deleting the model the app is using has to clear the pointer to it, or the
# next reply looks for a folder that no longer exists.
picked = models.recommend(models.system_specs())["id"]
item = models.CATALOG[picked]
folder = models.path_for(item)
folder.mkdir(parents=True, exist_ok=True)
(folder / "config.json").write_text("{}", encoding="utf-8")
(folder / "tokenizer_config.json").write_text("{}", encoding="utf-8")
with (folder / "model.safetensors").open("wb") as handle:
    handle.truncate(models.MIN_SIZE + 1024)
(folder / models.MARKER).write_text("ready\n", encoding="utf-8")
assert models.is_installed(item), "the fake installed model is not seen as installed"
app.query_params.clear()
app.query_params["screen"] = "settings"
app.session_state["settings-panel"] = "model"
app.session_state["cfg"]["provider"] = "local"
app.session_state["cfg"]["local_model"] = picked
app.run()
assert not app.exception, [str(e) for e in app.exception]
picker = next(box for box in app.selectbox if box.label == "Choose a model")
picker.set_value(picked).run()
next(b for b in app.button if b.label == "Delete").click().run()
assert not app.exception, [str(e) for e in app.exception]
assert not folder.exists(), "the model folder was not deleted"
stored = settings.load()
assert stored.get("local_model") == "", stored.get("local_model")
assert stored.get("provider") != "local", stored.get("provider")
print("deleting the chosen local model clears the setting that pointed at it")

# Clicking the buddy opens a question box in place; Ask sends it to Talk.
open_view(app, "moodscape")
app.session_state["ask_open"] = True
app.run()
assert not app.exception, [str(e) for e in app.exception]
assert any(t.label == "Your question" for t in app.text_input), "ask box has no input"
assert any(b.label == "Ask" for b in app.button), "ask box has no Ask button"
assert any(b.label == "Not now" for b in app.button), "ask box has no way out"
assert "k-ask-backdrop" in " ".join(block.value for block in app.markdown), "ask box has no blurred backdrop"
app.session_state["ask_open"] = False
app.run()
assert not app.exception, [str(e) for e in app.exception]
print("clicking the buddy opens a question box in place")

# A theme named after a built-in one must not draw two buttons with one name.
app.query_params.clear()
app.query_params["screen"] = "settings"
app.session_state["settings-panel"] = "theme"
app.run()
app.session_state["cfg"]["custom_themes"] = {"Sunset": {"bg": "#88aacc", "accent": "#ffb347"}}
app.run()
assert not app.exception, [str(e) for e in app.exception]
names = [b.label for b in app.button]
assert names.count("Sunset") == 1, names
print("a custom theme cannot shadow a built-in one")

# Hiding the buddy is a saved setting, so Settings has to show its real state
# and offer the way back without raising.
app.session_state["settings-panel"] = "buddy"
app.session_state["cfg"]["buddy_hidden"] = True
app.run()
assert not app.exception, [str(e) for e in app.exception]
switch = next(t for t in app.toggle if t.label == "Show the buddy on the page")
assert switch.value is False, "a hidden buddy still reads as shown"
switch.set_value(True).run()
assert not app.exception, [str(e) for e in app.exception]
assert not app.session_state["cfg"].get("buddy_hidden"), "the switch did not save"
assert (settings.load().get("buddy_hidden") is False), "the setting was not written to disk"
print("a hidden buddy can be brought back from Settings")

# A brand-new browser session must ask for the app lock, and the diary must ask
# again once its five-minute head start has gone.
lock.set_password(lock.APP, "kindora-test-123")
lock.set_methods(lock.APP, ["password"])
locked = AppTest.from_file(str(ROOT / "apps" / "streamlit_app.py"), default_timeout=60)
locked.run()
assert not locked.exception, [str(e) for e in locked.exception]
body = " ".join(block.value for block in locked.markdown)
assert "Kindora is locked" in body, "new session did not show the app lock"
assert any(t.label == "Password" for t in locked.text_input), "app lock password field missing"
locked.text_input[0].set_value("wrong-one")
next(b for b in locked.button if b.label == "Unlock").click().run()
assert any("did not match" in e.value for e in locked.error), "wrong password was accepted"
locked.text_input[0].set_value("kindora-test-123")
next(b for b in locked.button if b.label == "Unlock").click().run()
assert not locked.exception, [str(e) for e in locked.exception]
body = " ".join(block.value for block in locked.markdown)
assert 'class="k-rail"' in body, "right password did not open the app"
print("app lock refuses the wrong password and accepts the right one")

session = locked.session_state["session"]
session["diary_unlocked"] = False
session["diary_gate"] = 0
locked.session_state["view"] = "diary"
locked.run()
body = " ".join(block.value for block in locked.markdown)
assert "more than five minutes" in body, "diary did not ask again after its grace period"
locked.text_input[0].set_value("kindora-test-123")
next(b for b in locked.button if b.label == "Unlock").click().run()
assert not locked.exception, [str(e) for e in locked.exception]
assert any(b.label == "Save entry" for b in locked.button), "diary did not open after the second unlock"
print("diary lock asks again after five minutes and opens with the password")

session["break_due"] = 0
session["break_open"] = False
locked.run()
assert not locked.exception, [str(e) for e in locked.exception]
body = " ".join(block.value for block in locked.markdown)
assert "screen for an hour" in body, "the one-hour break card did not appear"
assert any(b.label == "Snooze for 15 minutes" for b in locked.button), "break card has no snooze"
print("the one-hour break card appears and offers a quest")

lock.clear_code(lock.APP)

# The last thing to test is the way out: one click arms the wipe, the second
# really removes the profile, diary, locks and every downloaded model. It runs
# last because afterward there is no settings file left in this temp folder.
locked.query_params.clear()
locked.query_params["screen"] = "settings"
locked.query_params["panel"] = "privacy"
locked.session_state["settings-panel"] = "privacy"
locked.run()
assert not locked.exception, [str(e) for e in locked.exception]
next(b for b in locked.button if b.label == "Forget everything and start over").click().run()
assert not locked.exception, [str(e) for e in locked.exception]
assert settings.SETTINGS_FILE.exists(), "one click already wiped the settings"
assert any("Press the button again" in w.value for w in locked.warning), "no confirmation warning"
next(b for b in locked.button if b.label == "Forget everything and start over").click().run()
assert not locked.exception, [str(e) for e in locked.exception]
assert not settings.SETTINGS_FILE.exists(), "the second click did not wipe the settings"
assert not (settings.APP_DIR / "diary.json").exists(), "the diary survived the wipe"
assert not (settings.APP_DIR / "lock.json").exists(), "the lock survived the wipe"
assert any(b.label == "Get started" for b in locked.button), "the wipe did not return to the welcome screen"
print("Forget everything asks twice, then leaves a clean welcome screen")

print("SMOKE PASSED")
