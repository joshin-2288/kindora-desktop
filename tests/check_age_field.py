"""The birthday picker is the only source of age, in setup and in settings."""
from __future__ import annotations

import os
import tempfile
from datetime import date
from pathlib import Path

os.environ["KINDORA_HOME"] = tempfile.mkdtemp(prefix="kindora-age-")

from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
app = AppTest.from_file(str(ROOT / "apps" / "streamlit_app.py"), default_timeout=60)
app.run()
next(b for b in app.button if b.label == "Get started").click().run()
app.text_input[0].set_value("Riya")
app.text_input[1].set_value("Lumo")
next(b for b in app.button if b.label == "Continue").click().run()
assert not app.exception, [str(e) for e in app.exception]

labels = [box.label for box in app.selectbox]
print("birthday boxes:", labels)
assert labels == ["Day", "Month", "Year"], labels
assert not app.slider and not app.number_input, "the old age controls are still drawn"

today = date.today()
# A birthday exactly 15 years ago today: the age should be 15, not 14 or 16.
day_box, month_box, year_box = app.selectbox[0], app.selectbox[1], app.selectbox[2]
month_box.set_value(today.strftime("%B")).run()
year_box.set_value(today.year - 15).run()
day_box.set_value(today.day).run()
assert not app.exception, [str(e) for e in app.exception]
body = " ".join(block.value for block in app.markdown)
print("age shown:", 15, "| in page:", ">15<" in body)
assert ">15<" in body, "the day the profile shows is wrong"

# The day list shrinks for a short month, and the saved birthday follows.
app.selectbox[1].set_value("February").run()
assert not app.exception, [str(e) for e in app.exception]
options = app.selectbox[0].options
print("february days:", len(options))
assert len(options) == 28 or len(options) == 29, len(options)

while any(button.label == "Continue" for button in app.button):
    next(button for button in app.button if button.label == "Continue").click().run()
next(button for button in app.button if button.label == "Skip for now").click().run()
next(button for button in app.button if button.label == "Skip for now").click().run()
assert not app.exception, [str(e) for e in app.exception]

profile = app.session_state["cfg"]["profile"]
print("saved:", profile["age"], profile["birthday"])
assert profile["birthday"].startswith(f"{today.year - 15}-02-"), profile["birthday"]
assert profile["age"] == 15, profile["age"]

# Settings shows the same birthday, not an age slider. (The text-size slider
# lives on the same panel and is a different control on purpose.)
next(button for button in app.button if button.label == "Come in").click().run()
app.query_params.clear()
app.query_params["screen"] = "settings"
app.run()
assert not app.exception, [str(e) for e in app.exception]
print("settings boxes:", [box.label for box in app.selectbox])
assert [box.label for box in app.selectbox][:3] == ["Day", "Month", "Year"]
assert all("age" not in sl.label.lower() for sl in app.slider), "settings still draws the age slider"
print("BIRTHDAY PASSED")
