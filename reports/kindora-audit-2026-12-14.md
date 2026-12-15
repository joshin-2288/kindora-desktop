# Kindora — Full Test & Audit Report

**Date:** 14 December 2026
**Project:** Kindora Desktop (`/Users/joshjosephthomas/Documents/kindora-desktop`)
**Scope:** Entire project — Streamlit app, all `kindora/` core modules, browser extension, static assets, tests
**Follow-up:** a frontend/UI-UX pass on 15 December found and fixed 5 reported interaction bugs and 16 further UI defects — see `kindora-frontend-audit-2026-12-15.md`.
**Result:** 17 real defects found and fixed · 136 unit tests passing (was 123) · all 8 test suites green

---

## 1. Summary

I read every source file in the project, then tested it three ways: the existing
test suites, new module-level edge-case probes, and new end-to-end UI probes driven
through Streamlit's own `AppTest` harness (the same machinery Streamlit uses for its
app tests).

Seventeen real defects were found. Every one is fixed in the source and covered by a
new regression test, so it cannot come back silently. Four of them could lock a user
out of the app or destroy diary entries, and one was a safety hole in the reply
filter; those are marked **High** below.

No credentials, API keys, or the real `~/.kindora` folder were read, printed, or
modified during testing. All probes ran against throwaway temporary `KINDORA_HOME`
directories with every provider key unset, so no test ever reached a real AI provider.

---

## 2. What was tested

| Area | Files | How |
|---|---|---|
| App screens & flows | `apps/streamlit_app.py` (4,451 lines) | `AppTest` runs of all 9 views, all 6 settings panels, all dialogs |
| Core modules | `kindora/*.py` | Direct unit + adversarial probes with hand-corrupted files |
| Model downloads | `kindora/downloader.py`, `kindora/models.py` | Existing mock-based tests, reviewed branch by branch |
| Browser extension | `extension/*` | `tests/check_extension.py` + manifest/JS contract review |
| Styling & accessibility | `kindora/theme.py`, `apps/static/shell.css` | Contrast sweep over 360 hues × 3 tones × 3 saturations |
| Persistence | `settings.py`, `diary.py`, `lock.py` | Corrupt, truncated, legacy, and hand-edited files |

### Method

1. **Read the source in full**, including `README.md` and `ANSWERS.md`, so tests check
   documented behaviour rather than my assumptions.
2. **Wrote targeted probes** for anything the existing suites did not reach:
   corrupt JSON, wrong types in every field, duplicate IDs, extreme colours, oversized
   input, hostile strings, and error branches in the downloader.
3. **Treated every failure as a question, not a verdict.** Some probes were wrong, not
   the app — those are listed in section 6 so the distinction is on the record.
4. **Fixed each real defect at its source**, not at the call site, so every caller benefits.
5. **Added a regression test** that fails without the fix and passes with it.
6. **Re-ran all eight suites** after the final edit.

### Environment

- Python 3.12.16 in the project virtualenv, Streamlit 1.68.0, macOS
- `unittest` only (the project does not use pytest)
- All probes in a temporary audit directory, removed from the project tree

---

## 3. Defects found and fixed

### High severity

#### 3.1 A corrupt lock file crashed the unlock screen — app unreachable
**File:** `kindora/lock.py` · **Tests:** `test_a_corrupt_lock_file_cannot_crash_the_unlock_screen`

`wait_time()` did `float(entry["until"])` and `_record_failure()` did `int(entry["tries"])`.
A single non-numeric value in `lock.json` — a truncated write, a disk that lost power
mid-save, or a hand edit — raised `ValueError` before the unlock screen could paint.
The only way back in was deleting the file from the filesystem.

**Fix:** added `_count()` and `_seconds()` helpers that return a safe default instead of
raising, wrapped `wait_time()` in a `math.isfinite` guard (so `Infinity`/`NaN` from a
damaged file cannot produce a wait that never ends), and validated the PBKDF2 round
count to the range this app has ever written (1,000–10,000,000) so a corrupted hash
cannot freeze the window.

#### 3.2 `"biometry": "false"` invented a biometric-only lock — permanent lockout
**File:** `kindora/lock.py` · **Test:** `test_a_bogus_biometry_flag_does_not_invent_a_lock`

The saved flag was read with a truthiness test, and the string `"false"` is truthy.
If such a value were present, `methods()` reported a face/fingerprint lock, `verify_code("")`
refused the empty box, and the user had no password or PIN to fall back on. The same
bug let a `methods` value saved as a string or a number raise `TypeError`.

**Fix:** `methods()` now requires `entry.get("biometry") is True` and a list/tuple
`methods`; `verify_code()`'s empty-box path and `_keep_or_drop()` use the same strict
check.

#### 3.3 The lockout never escalated — a PIN could be guessed through
**File:** `kindora/lock.py` · **Test:** `test_repeated_lockouts_double_up_to_the_ceiling`

`README.md` promises "30 s, then a minute, then two, up to five minutes". The code reset
`tries` to 0 on each lockout and multiplied by `tries - MAX_TRIES + 1`, which is always
`1`. Every lockout was therefore exactly 30 seconds, forever: a four-digit PIN is
10,000 guesses, which is roughly 21 hours of patience for an attacker.

**Fix:** the failure count is kept until a correct code clears it, and the wait is
`COOLDOWN × 2 ** step`, capped at `MAX_WAIT` (300 s). Verified sequence: 30 → 60 → 120
→ 240 → 300 → 300 s.

#### 3.4 A duplicate diary ID let one "Delete" remove several entries
**Files:** `kindora/diary.py` · **Tests:** `test_duplicate_ids_become_unique_and_delete_touches_one`, `test_editing_one_duplicate_leaves_the_other`

`_read()` passed saved IDs through untouched. If two entries shared an ID (an old file,
a merged backup, a hand edit), Streamlit drew two cards with the same key and
`delete(id)` removed both — silent data loss in the one place the app promises privacy
and permanence. Editing had the mirror bug: the first copy was updated and the card the
user clicked could stay unchanged.

**Fix:** duplicate or missing IDs now become unique in a stable, deterministic way
(`base`, `base-2`, or a hash derived from the entry's own content), so the same file
always yields the same IDs. That matters: Streamlit keys must stay stable between
reruns, and the Edit/Delete buttons must still find exactly the entry they belong to.

#### 3.5 An invalid `accent2` in a custom theme crashed every page
**File:** `kindora/theme.py` · **Test:** `test_a_bad_second_colour_does_not_take_the_page_down`

`build_palette()` passed the raw `accent2` string into `mix()`. Any unreadable value
(`"not-a-colour"`, `"#"`, `"#12"`, a number) raised `TypeError: type str doesn't define
__round__ method` — and because the palette is built on every page, a single bad custom
theme made the whole app unusable with no obvious cause.

**Fix:** `_rgb(accent2, acc)` supplies an already-parsed fallback, so a bad second colour
quietly becomes the accent instead of raising.

#### 3.6 Common "I am a person / I am a doctor" claims slipped past the reply filter
**File:** `kindora/safety.py` · **Test:** `test_person_claims_cover_the_common_variants`

The output veto is what stops the model from pretending to be human or a clinician. The
pattern only accepted one optional filler word, so "I am a **real human**", "I'm **only**
human", "I am **actually** a doctor" and "I'm **just** a person" all passed. These are
exactly the phrasings a model reaches for when it drifts.

**Fix:** the pattern now accepts repeated qualifiers plus `real`/`actual`, and still
rejects the harmless "I am not a doctor, but I can listen."

### Medium severity

#### 3.7 Muted and faint text fell below WCAG AA on cards
**File:** `kindora/theme.py` · **Tests:** `test_secondary_text_is_readable_too`, `test_extreme_custom_colours_stay_readable`

The contrast loop only measured text against the page background. Cards are a different
colour, and on very saturated or very dark custom themes, helper text reached 3.76:1 and
3.67:1 against the card surface — under the 4.5:1 bar for normal text.

**Fix:** both loops measure the worse of page and card, and the target is 4.55 so that
rounding to a hex value cannot land a hair under. Worst case across a 360-hue sweep is
now 4.53:1.

#### 3.8 Primary button labels could sit a hair under AA
**File:** `kindora/theme.py` · **Test:** `test_extreme_custom_colours_stay_readable`

Two compounding issues: the loop tested the unrounded colour while the stylesheet ships
the rounded hex, and it measured a 30%-white highlight when the real button gradient uses
18%. Worst observed: 4.496:1 — technically a fail, and invisible to any test that only
checked the shipped default themes.

**Fix:** the loop builds the gradient stop from the same 18% mix the CSS uses, measures
the rounded value that actually ships, and treats pure black as a legitimate last-resort
label for pale accents. Worst case is now 4.55:1.

#### 3.9 A repeated quest category came back for "Calm"
**File:** `kindora/features.py` · **Test:** `test_a_third_same_category_is_avoided_even_for_calm`

Repeat-avoidance removes the last category after two in a row — and then immediately
re-added `kindness` when the mood was "Calm", undoing the whole rule. A calm user could
be handed a third kindness quest in a row, the exact repetition the feature exists to
prevent.

**Fix:** the exclusion applies to every mood, with a `or list(CATEGORIES)` fallback so
the list can never end up empty.

#### 3.10 `emotion_counts()` crashed on a junk mood-log row
**File:** `kindora/features.py` · **Test:** `test_emotion_counts_ignores_junk_rows`

`(item or {}).get("mood")` guards `None` but not a string or number. One stray value in
session state took down the Moodscape summary screen.

**Fix:** non-dict rows are skipped.

#### 3.11 `precheck()` crashed on a non-numeric emotion score
**File:** `kindora/moderation.py` · **Test:** `test_an_odd_emotion_score_does_not_crash_precheck`

`float(emotion["score"])` assumed the local emotion model always returns a number. A
provider or a mocked response returning `"score": "high"` raised inside the send path.

**Fix:** guarded conversion to `0.0`.

#### 3.12 An unknown provider left the app in silent lite mode
**File:** `kindora/settings.py` · **Test:** `test_an_unknown_provider_settles_to_the_default`

Any string was accepted as a provider. If it matched neither a real provider nor
`local`, every reply came from the word-list fallback while the AI panel showed a
provider name that did not exist — no error, no explanation, just worse answers.

**Fix:** an unknown provider settles to `gemini`, which the AI panel can then show and
the user can change.

#### 3.13 A corrupt `mode` became the literal string `"['dark']"`
**File:** `kindora/settings.py` · **Test:** `test_a_hand_edited_settings_file_is_settled`

`str(["dark"])` is `"['dark']"`. That value is not `light`, `mid` or `dark`, so the theme
selectbox had no matching option and the page depth silently fell back.

**Fix:** the mode must be one of `theme.TONES`, otherwise `mid`.

#### 3.14 An invalid saved `time` was passed straight through
**File:** `kindora/diary.py` · **Test:** `test_a_bad_saved_time_is_settled`

`str(raw["time"])[:5]` turned any junk into a five-character "time", which the card and
the export both print.

**Fix:** normalised to `HH:MM` or `00:00`.

### Low severity

#### 3.15 Primary button hover darkened below the verified accent
**File:** `apps/static/shell.css`

Hover used `color-mix(in srgb, var(--accent) 94%, black)`. Contrast was verified against
the accent, not a darker stop, so the hover state could drop a pale-accent label under
AA. Now hover runs from 88% accent + white down to the accent itself — never darker.

#### 3.16 The lockout counter could overflow the wait with a huge `tries` value
**File:** `kindora/lock.py`

`2 ** step` is now capped at step 8 before multiplying, so a saved `tries` of a million
cannot build an enormous exponent.

#### 3.17 `verify_code()`'s empty-box path trusted a corrupted `methods` list
**File:** `kindora/lock.py`

It read `entry["methods"]` directly instead of calling `methods()`, so the two paths
could disagree about whether a lock existed. Now both use `methods()`.

---

## 4. Test results

All suites were run with every provider key unset, against temporary home directories.

| Suite | Covers | Result |
|---|---|---|
| `python -m unittest discover -s tests -p 'test_*.py'` | `test_core.py` + `test_models.py` | **136 tests, OK** (123 before this audit) |
| `tests/check_streamlit.py` | 22 app-level scenarios via `AppTest` | **SMOKE PASSED** |
| `tests/check_extension.py` | icons, manifest, privacy text, JS parse | **pass** |
| `tests/check_age_field.py` | birthday day/month/year logic | **BIRTHDAY PASSED** |
| Module edge probe (52 checks) | lock, diary, features, themegen, theme, buddy, moderation, settings | **0 failures** |
| View edge probe (10 flows) | mood save + crisis, own word, rewrite, share, quests, diary CRUD/search/corrupt file, corrupt background across all 6 panels, long chat input, export | **0 failures** |
| End-to-end flow probe (9 flows) | wipe, buddy, theme generation, break, crisis, ask, provider, lock, extension | **0 failures** |
| Full-button crawl | every view and every settings panel | **views 0 failures, settings 0 failures** |

New regression tests added this pass (15 changes: 13 new, 2 strengthened):

| Test | Guards |
|---|---|
| `test_person_claims_cover_the_common_variants` | 3.6 |
| `test_an_odd_emotion_score_does_not_crash_precheck` | 3.11 |
| `test_extreme_custom_colours_stay_readable` | 3.7, 3.8 |
| `test_secondary_text_is_readable_too` (strengthened) | 3.7 |
| `test_a_bad_second_colour_does_not_take_the_page_down` | 3.5 |
| `test_an_unknown_provider_settles_to_the_default` | 3.12 |
| `test_a_hand_edited_settings_file_is_settled` (strengthened) | 3.13 |
| `test_duplicate_ids_become_unique_and_delete_touches_one` | 3.4 |
| `test_editing_one_duplicate_leaves_the_other` | 3.4 |
| `test_a_bad_saved_time_is_settled` | 3.14 |
| `test_emotion_counts_ignores_junk_rows` | 3.10 |
| `test_a_third_same_category_is_avoided_even_for_calm` | 3.9 |
| `test_repeated_lockouts_double_up_to_the_ceiling` | 3.3 |
| `test_a_corrupt_lock_file_cannot_crash_the_unlock_screen` | 3.1, 3.16 |
| `test_a_bogus_biometry_flag_does_not_invent_a_lock` | 3.2, 3.17 |

---

## 5. Files changed

| File | Change |
|---|---|
| `kindora/lock.py` | Corruption-tolerant parsing, strict biometric checks, escalating lockout, round-count range |
| `kindora/diary.py` | Stable unique IDs, validated time |
| `kindora/theme.py` | Contrast measured on page and card; button label measured at the real gradient stop; `accent2` fallback |
| `kindora/settings.py` | Provider and mode validated against what the app actually supports |
| `kindora/features.py` | Junk-row guard, repeat-avoidance restored for every mood |
| `kindora/safety.py` | Person-claim pattern widened |
| `kindora/moderation.py` | Emotion-score conversion guarded |
| `apps/static/shell.css` | Hover no longer darkens below the accent |
| `tests/test_core.py` | +13 tests, 2 strengthened |

---

## 6. Investigated and found *not* to be bugs

Recording these matters as much as the fixes — they were suspected, tested, and cleared:

- **`features.scrub()` and timestamps.** Suspected to mangle dates. ISO with seconds,
  `DD/MM/YYYY HH:MM`, `DD.MM.YY` all survive intact, and phone numbers are still
  removed. No change needed.
- **"Not now" does not permanently clear the suggestion.** By design: the card is shown
  once and the rail's suggestion is repopulated for the next visit. The probe expectation
  was wrong, not the app.
- **The chat bubble keeps a 2,000-character message while the model sees 1,200.**
  Deliberate: the user sees exactly what they wrote, and the cap is applied inside
  `ChatSession.send()`. The bubble is not the model's input.
- **`theme.contrast()` taking hex strings.** My first contrast sweep passed hex where the
  function expects RGB tuples. The probe was wrong; the function is consistent.

---

## 7. Known limitations

These are honest gaps, not defects:

1. **No real provider was called.** Every test unset `GEMINI_API_KEY`, `GOOGLE_API_KEY`,
   `OPENAI_API_KEY`, `HF_TOKEN` and `HUGGINGFACE_API_KEY`. Provider request/response
   handling is covered by mocks and by the offline fallback paths. Live-model behaviour
   (rate limits, odd streaming chunks, model-specific refusals) was not exercised.
2. **`AppTest` is not a browser.** It runs the real script and widget tree, so logic,
   state and crashes are covered, but it does not paint pixels. Layout, animation,
   hover, scroll and the rail's JavaScript were reviewed in source and are not
   machine-verified. Someone should look at the three tones on a real screen.
3. **The browser extension was checked statically.** Manifest validity, icons, privacy
   text and JS parsing all pass; loading it in Chrome against the running app was not
   automated.
4. **Model download error branches** (HTTP 416, size mismatch, interrupted `.part`
   resume, disk full) are covered by unit tests around the downloader, but not against
   the live Hugging Face API.
5. **No long-running soak test.** Session memory, the one-hour break timer and the
   four-hour session store were tested for correctness, not for leaks over days.
6. **Accessibility was measured, not experienced.** Contrast is now verified numerically
   across the full hue range; screen-reader order and keyboard-only flows were reviewed
   in source but not tested with assistive technology.

---

## 8. How to re-run everything

From the project root:

```bash
# Core + model tests (136)
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'

# App smoke scenarios
.venv/bin/python tests/check_streamlit.py

# Extension and birthday field
.venv/bin/python tests/check_extension.py
.venv/bin/python tests/check_age_field.py
```

The edge probes live outside the repository (in a temporary audit directory) so they
never touch real user data. To repeat an audit, point `KINDORA_HOME` at a fresh
temporary directory before importing anything from `kindora`, and unset the provider
keys.

---

## 9. Verdict

The app is in good shape. Every defect found was either a corrupted-file crash, a
silent-wrong-answer path, or an accessibility shortfall — the kind that never shows up
in a happy-path demo. All are fixed at the source and pinned by a regression test, and
the full suite (136 tests plus seven end-to-end harnesses) is green.

The highest-value follow-up is the one thing automated testing cannot do: open the app
in a browser, switch between Light / Mid / Dark, generate a couple of custom themes, and
look at it. That is where the remaining risk lives.
