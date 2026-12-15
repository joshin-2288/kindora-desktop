# Kindora — Frontend & UI/UX Report

**Date:** 15 December 2026
**Project:** Kindora Desktop (`/Users/joshjosephthomas/Documents/kindora-desktop`)
**Scope:** The visible app only — layout, interaction, wording, phone layout, accessibility of controls
**Result:** 5 reported bugs fixed · 16 further UI/UX defects found and fixed · 136 unit tests passing · 137 browser assertions passing

Companion document: [core audit of 14 December](kindora-audit-2026-12-14.md), which covers the
backend modules, safety filter, persistence and theme contrast. Nothing in that report was undone
here; this pass touched only what a person sees and clicks.

---

## 1. Summary

The five bugs reported were real, and they shared a single cause. The app's own page scripts were
being thrown away before they ran, so every piece of behaviour that depends on them — hiding the
rail, dragging the buddy, the Hide buddy switch, the buddy's voice and the sound effects — was
dead. That is why four unrelated-sounding symptoms appeared at once.

Once that was fixed and verified in a real browser, I went looking for more. Sixteen further
UI/UX defects turned up. The two most serious were functional, not cosmetic: the floating buddy's
invisible box was **swallowing clicks** meant for buttons behind it, and on a phone the navigation
bar silently hid **four of its six destinations** behind a sideways scroll with no way to tell they
were there.

Everything below was reproduced in Chromium against the running app, fixed in the source, and
re-checked in the same browser. No API key was used or printed, and no test ran against a real
provider.

---

## 2. The five reported bugs

All five had the same root cause, which is worth stating plainly because it explains how unrelated
they looked.

Streamlit sanitises anything passed to `st.html()`. Two blocks of page JavaScript — the rail's and
the buddy's — contained the literal text `<html>` inside an ordinary comment. The sanitiser treated
that as a stray tag, dropped the surrounding `<script>` element, and the code never executed. The
`__kindoraRailWired` and `__kindoraPetWired` guards were therefore never set, and nothing was
listening for a click or a drag. Rewording those comments to "the root element" brought both
scripts back.

The voice and sound had a **second, independent** cause. `run_js()` handed bare JavaScript to
`st.html()`, which needs a `<script>` tag to execute anything; without it the call was escaped and
printed into the page as text (visible as `&amp;&amp;` in the markup). `run_js()` now wraps untagged
snippets itself, and passes already-tagged blocks through untouched.

| # | Reported | Cause | Fix |
|---|---|---|---|
| 1 | The sidebar's Hide button does nothing | Rail script discarded by the sanitiser | Comment reworded; rail script runs, slides the rail away and shows the Show tab |
| 2 | The buddy can't be dragged | Buddy script discarded for the same reason | Same comment fix; plus two genuine geometry bugs in the drag code (below) |
| 3 | The extension invitation is still in setup and Settings | Leftover feature UI | Removed from setup, Settings, CSS and call sites; the invisible handshake that stops two buddies appearing was kept |
| 4 | The Hide buddy button does nothing | Same discarded script | Works again, and the rail switch and the buddy's own × now agree |
| 5 | The buddy can't talk | `run_js()` without a `<script>` wrapper **and** the discarded buddy script | Wrapper added; "Hear my buddy" speaks through the voice already on the computer |

Two further defects sat underneath bug 2 and only showed up once dragging started working:

- **The buddy teleported when it was first dragged.** The drag code read the element's `style.left`,
  which is unset until the first drag, and treated the empty value as `0`. It now measures the
  element's real position.
- **The drag hit an invisible wall on the left.** The boundary calculation measured the rail after
  its CSS transform had slid it off-screen, so it believed there was a column of rail where the
  screen was actually empty. It measures the rail's untransformed box now.

---

## 3. Further defects found and fixed

### 3.1 The buddy was eating clicks (functional, High)

The buddy floats above the page in a box much wider than the character: the caption and the empty
space beside it are part of the same element, and that whole box took pointer input. On Moodscape,
the **"Use this word"** button sat under the caption, and clicking it did nothing at all — the click
landed on the buddy's transparent area.

Measured before the fix: the centre of a 316 × 46 button resolved to `DIV|k-pet say`. After the fix
it resolves to the button, and the button works; the buddy still drags, still opens its question
box on a click, and its × still dismisses it (all re-tested).

**Fix:** `pointer-events:none` on the container, with `pointer-events:auto` only on the character
and the close button. The caption is now purely decorative, as it should be.

### 3.2 The buddy could cover the last card (functional, Medium)

With the buddy floating at the bottom right, the last card on a screen could not be scrolled out
from under it: the page ended underneath the character. Cards now reserve a clear strip at the
bottom (176 px, or 104 px where the chat bar already provides one), and the strip disappears when
the buddy is hidden.

### 3.3 Every card in the model panel had a flat band across it (visual, Medium)

The card tint rule listed `[class*="st-key-kcard-"] > div`, which paints **every direct child div**
of a card — including the wrapper Streamlit puts around each row of fields. The result was a visible
horizontal seam behind each row, on every card. The rule now tints the card as a whole, and the
phone-sized padding it was standing in for is applied to the card itself.

### 3.4 On a phone, four of the six destinations were invisible (High)

The mobile rail put the six nav icons in a horizontally scrolling strip. At 390 px the strip was
91 px wide showing 220 px of content: four destinations existed only if you happened to swipe a bar
that gave no sign it scrolled. Below 420 px the logo was hidden too, so the app had no visible way
home.

The rail is now two rows — logo and switches on top, all six destinations below, each 52 px wide and
evenly spaced. Verified at 360 px and 390 px: no horizontal scroll on the page, no overflow in the
rail, brand visible, all six icons present.

### 3.5 Icon-only links had no name at all (accessibility, Medium)

Once the rail shows icons only, a link with no text is a mystery to anyone using a screen reader or
a mouse. The main nav links and the Settings section links now carry `title` attributes, so the name
appears on hover and is announced. (The Settings rail had none: every settings section was an
unlabelled icon on a phone.)

### 3.6 "How I talk" cut its own text off mid-word (visual, Medium)

The select's label was built as `"Straight-talking - Honest and direct, but always kind."` inside a
closed select box, so the visible text was truncated at something like "Straight-talking - Honest
and direct, but always…". The closed field now shows the tone's name, and the description sits
underneath it as readable text.

### 3.7 The primary action on Pause & share sat below its own result (flow, Medium)

The order was: field → "what the AI sees" preview → **button** → result. So the button that acts on
the field appeared after a card describing the field, and the result was the only thing below it.
The button now sits directly under the field it acts on, which reads as one block, and the preview
card follows as output. The heading also said "Pause Before You Share", the only Title Case heading
in the app.

### 3.8 Quest actions stretched across the whole page (visual, Low)

"Done", "Swap quest" and "Skip" were three equal columns spanning the full window, so the group read
as a toolbar for the page rather than three choices about one quest. They are now a horizontal group
of normal buttons, shoulder to shoulder.

### 3.9 The Spark Points bar had no label (clarity, Low)

A progress bar under "0 Spark Points" gave no clue what it measured. It now reads "0 of 30 to the
next level", and keeps a sliver of colour at zero so an empty trough does not look broken.

### 3.10 Privacy opened with a headingless card, written for a developer (copy, Medium)

The first card began mid-sentence with no heading, unlike every other card on the page, and the two
explanations used words from the codebase: "Passwords and PINs are stored as salted hashes in
lock.json on this computer", and a list of internal stages ("crisis phrases, an output filter, a
blocked-topic list, an honesty check and the emotion model"). Both now say the same thing in the
language the rest of the app uses — what is checked, and where the words go — with a proper
heading, "Where your words go".

### 3.11 The local-model install hint was unreadable and uncopyable (copy, Medium)

It appeared as one run-on sentence: "To run a downloaded model, install the runner: python -m pip
install -r requirements.txt (it installs transformers and torch)". That is the one line on the panel
a person has to type *exactly*. It is now a short instruction, a copyable code block, and a
one-line note. The panel also printed the machine's memory and core count twice in a row before the
same numbers again inside the recommendation; it prints the recommendation once.

### 3.12 Code blocks were a dark slab on a warm page (visual, Low)

Streamlit's default code styling is a dark, high-contrast block. In a warm cream theme it read as a
hole punched in the page, and the syntax colours were harder to read than the surrounding text. Code
blocks now use the same warm surface, hairline border and body colour as the rest of the app, and
the one command is rendered as plain text rather than colour-coded.

### 3.13 A pipe-separated status line in the Privacy panel (copy, Low)

`Emotion model: off | output filter: on | local model: none yet` is a debug dump, not a sentence.
It now reads: "Right now: the output filter is on, reading feelings is off, and the local model is
none yet."

### 3.14 At 120–140% text, two-column settings rows clipped their labels (accessibility, High)

The text-size setting grows words but not boxes. At the top of the range, the You panel's two
columns each became too narrow for their own labels, and contact fields pushed their placeholders
out of view. Past 120% the panel stacks its two columns, the contact rows give the number more
room, and the placeholder is shortened to "Digits, + or -". Verified at 140% with screenshots: the
fields stack, nothing clips, and the slider, switches and Save button all remain reachable.

### 3.15 The "Hide buddy" switch in the rail and the buddy's × disagreed (behaviour, Low)

Hiding from the × is per-tab and hides the drawn buddy; the rail switch is the lasting setting and
also clears that per-tab flag. They now say the same thing, so "Show buddy" always brings the buddy
back rather than leaving an invisible buddy switched on.

### 3.16 The buddy's own speech bubble could block the page (Low)

Same class of bug as 3.1, on smaller screens: the caption is the widest part of the buddy. Covered
by the pointer-events fix, and verified on a 390 px viewport.

---

## 4. How it was verified

Everything ran against the real app in Chromium (Playwright). Browser tests use a **separate
throwaway profile** (`KINDORA_HOME` pointed at a temporary folder) on port 8502, so the real
`~/.kindora` is never read or written. The real profile was checked afterwards against its backup
and is unchanged, file permissions included.

| Suite | What it does | Result |
|---|---|---|
| `unittest` (136) | Core modules, safety, persistence, themes, plus regression tests for the five bugs and the removed extension | 136 passing |
| `tests/check_streamlit.py` | 12 scripted app scenarios through Streamlit's own harness | passed |
| `tests/check_extension.py` | Extension manifest, icons, privacy text, JS parse | passed |
| `tests/check_age_field.py` | Birthday field and age maths in both places it appears | passed |
| `fe_suite.py` | 89 browser assertions: every view, every settings panel, the five reported bugs, chat send, phone viewport, welcome screen, JavaScript errors | 0 failures |
| `flows.py` | 48 browser assertions: clicks the controls a person clicks — nav, panels, tone blurb, text-size slider, "Hear my buddy", buddy style/eyes/mouth radios, buddy switch, mood pick, own words, quest swap/skip, share analysis, diary save, rewrite | 0 failures |
| `sweep.py` | Systematic scan of 13 screens for unreachable controls, clipped text, elements past the right edge, buddy overlap, JS errors | 0 real issues (17 false positives, below) |
| `deep_probe.py` | Corrupt and hostile data at module level | no failures |
| `views_probe.py`, `crawl.py` | Every view and panel through `AppTest`, including corrupt background and long input | no failures |

**Verification of the reported bugs specifically**

- **Sidebar Hide / Show:** rail slides away, a Show tab appears, and Show restores it — asserted by
  measuring the rail's position, not by trusting a class name.
- **Buddy drag:** drag moves the buddy 220 px, the new spot is written to `localStorage`, a drag
  does not open the question box, and a plain click still does.
- **Hide buddy:** the switch hides it in both the rail and Settings, and brings it back.
- **Voice:** a stub on `speechSynthesis` records what is spoken; "Hear my buddy" pushes a real
  utterance.
- **Extension:** a test asserts the invitation is gone from setup and Settings, and another asserts
  that only one buddy is ever drawn if an old extension is installed.

### The 17 sweep hits that are not bugs

Recorded so the numbers are not misleading: the scan's hit-testing flags controls that are covered
by Streamlit's own drawn widgets. Each was verified by clicking it the way a person clicks:

- **Break check** — visually hidden control that exists to rerun the app; never meant to be clicked.
- **"Use a password" / "Use a PIN" / theme radios / the buddy's show switch** — the real input is a
  13 px element under a drawn switch, or inside a `<label>`. Clicking the words or the switch works;
  the scan compares against the input element, not its label.

---

## 5. What changed

| File | Change |
|---|---|
| `apps/streamlit_app.py` | Rail and buddy script comments fixed; `run_js()` wraps bare JavaScript; drag geometry; extension UI removed; nav and settings links named; share order; quest action group; Spark Points label; privacy headings and plain language; local-model instructions; code block; status line; 140%-text stacking |
| `apps/static/shell.css` | Two-row phone rail; buddy pointer-events and bottom clearance; warm code styling; card padding; tint seam removed; large-text rules |
| `kindora/local.py` | Install command and note separated so the command can be copied on its own |
| `tests/test_core.py` | Regression tests: the extension is not offered; one buddy at a time |

---

## 6. Screens

![The phone rail, all six destinations visible at 360 px](assets/phone-rail.jpg "width=380")

*The phone rail after the fix: logo, switches and all six destinations, no sideways scroll.*

![Quest actions and the labelled Spark Points meter](assets/quests.jpg "width=960")

*Offline quests: the three actions sit together, and the meter says what it measures.*

![Pause and share in reading order](assets/share.jpg "width=960")

*Pause & share: field, then the button that acts on it, then the result.*

![The model panel after removing the seam and the duplicate spec line](assets/panel-model.jpg "width=960")

*AI model: no band behind each row, one hardware line, a copyable command.*

![The privacy panel with headings and plain language](assets/panel-privacy.jpg "width=960")

*Privacy: every card has a heading, and the checks are described without internal jargon.*

---

## 7. Known limits

1. **Chromium only.** All browser checks ran in one browser engine. Safari and Firefox were not
   automated (the machine's Safari driver needs a one-time GUI permission), so anything specific to
   those engines is unverified. The buddy's drag uses standard pointer events and the app has no
   engine-specific CSS I am aware of.
2. **Voice depends on the machine.** "Hear my buddy" uses `speechSynthesis` with the voices the
   operating system provides. That the call fires is verified; how a particular voice sounds is not
   something a test can hear. Please try it once on your own machine.
3. **Visual feel is a judgement call.** Spacing, warmth and animation timing were checked from
   screenshots at 360, 390, 1440 px and 140% text, but "does it feel right" needs your eyes.
4. **Large-text handling is targeted, not universal.** The stacking rules apply to the two-column
   settings panel and its contact rows. Other screens were checked at 140% and do not clip, but a
   future two-column layout would need the same treatment.
5. **No screen reader was used.** Controls now have names, order and focus rings, but the experience
   with VoiceOver or NVDA is untested.
6. **The mobile rail fits six destinations.** A seventh would need a different arrangement: at
   360 px, six 52 px targets is the limit of comfortable spacing.

---

## 8. How to re-run

From the project root:

```bash
# Core tests (136)
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'

# Scripted app scenarios
.venv/bin/python tests/check_streamlit.py
.venv/bin/python tests/check_extension.py
.venv/bin/python tests/check_age_field.py
```

The browser suites live outside the project (in a temporary audit folder) so they cannot touch real
user data. To repeat them, start a second copy of the app against a throwaway profile:

```bash
KINDORA_HOME=/tmp/kindora-fe-home .venv/bin/python run_app.py --server.headless=true --server.port=8502
```

…seed that folder with a `settings.json` where `setup_done` is true, then point the suites at
`http://127.0.0.1:8502`.

---

## 9. Verdict

The five reported bugs are fixed and were re-tested in a browser, not just in code. Of the sixteen
further defects, two were genuinely damaging — a floating buddy that silently ate clicks, and a
phone navigation bar that hid four of its six destinations — and the rest were the kind of thing
that makes an app feel unfinished: a seam on every card, a cut-off sentence in a select, an action
button below its own result, developer jargon in a privacy panel.

The frontend is now consistent in layout, order and tone, and every interaction I could automate
works on a desktop viewport and on a phone. What remains is your judgement on looks and voice: open
the app and try the buddy, the rail's Hide button, and Settings → You at 140% text.
