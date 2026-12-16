# Kindora

Kindora is an AI companion for student digital safety and emotional wellbeing.
This is the Python build for SparkX Techfest 2026, J2 track (KindSpace), and it
is a single Streamlit app: one Python process, one local page, no other front
end.

## What is in it

Six views, reachable from the left rail:

| View | What it does |
| --- | --- |
| Moodscape | Pick a feeling, name it, and get one small next step, a session mood chart, a weather map and real counselling links |
| Talk it through | Chat with the buddy, with every reply checked before it is shown |
| Diary | A private, on-this-computer diary with moods, search and a text export |
| Kind rewrite | Turn a harsh message into a kinder one |
| Pause & share | Read a message for persuasion tactics before sharing it |
| Offline quests | Small, screen-free things to do, picked for the mood |

Settings has six sections: You, App lock, Your buddy (name and look together),
Theme, AI model and Privacy. The Privacy section carries the guardrail table, a
live message check and a refused-reply example.

A small buddy floats over every app screen. It is the Kindora lantern mascot,
drawn from the same paths as the logo rather than a second character: a paper
lamp with a wire handle, two feet and a face in its glow. Settings → Your buddy
offers three drawing styles, ten glass colours, four patterns inside the glass,
eyes, a mouth, five hats and six worn things such as glasses, headphones or a
scarf. The figure is assembled in the app from those fixed lists, so no picture
is ever uploaded, and a hat replaces the handle rather than sitting on it.

It can be dragged anywhere, remembers where you left it in this browser, and
reacts to what actually happened: a saved mood, a finished quest, a saved diary
page, a filtered reply, a heavy message. Clicking it says **“Hi, I'm your buddy
I'll keep you company”** and opens a centred question box over a blurred page, so a question asked from the
corner is answered in Talk with the same moderation and safety routing as one
typed there. **Hide buddy** sits in the rail just above Settings, with **Show
buddy** in its place. It is hidden on the crisis screen. It can read its replies
aloud with the voice already on this computer, and the app can play soft sound
effects; both are switches, both are local, and the voice starts off. Settings →
You also has a **text size** control (90–140%) that scales the whole app rather
than zooming the page, and a red crisis message rings a three-note doorbell once,
loud enough to bring someone in the next room without sounding like a siren.

Every screen is drawn by one palette builder in three depths — **Light,
Mid-tone and Dark** — with Mid-tone the default. Settings → Theme offers the depth
directly, previews all three, and can build a whole theme from a description such
as "rainy library at dusk". Sunset is the default theme and paints an actual sky:
a low sun, long bands of light and orange-to-pink gradients in all three depths,
with near-opaque card backings so the measured text contrast survives. The rail
can be hidden from a button on it and brought back from a slim tab, and the page
reclaims the space.

Setup ends with one question — how should the buddy think — offering Google
Gemini, OpenAI, Google Vertex AI or Hugging Face with a key pasted once, a model
downloaded onto this computer, or lite mode with no AI at all. Any of them still
gives a working app, and the choice can be changed later in Settings.

Kindora is written for **ages 13 and over**. The birthday picker stops at the
youngest supported age, the age is recalculated from the birthday on every run,
and a younger birthday is held at 13 with a plain explanation rather than a
silent guess. Step 3 of setup and Settings → You also take up to three
**emergency contacts** (mum, dad, a trusted adult) that are kept on this computer
and shown as `tel:` links, so help is one tap away when a conversation gets heavy.

[Judges' questions answered](ANSWERS.md) covers the topic, the name, the
difference from a general chatbot, the emotion set, the counselling links, the
mood chart, emojis, every animation, the buddy, the three theme depths and the
theme generator, sound and voice, the hide button, the age floor, the contacts and the amber/red support flows.

## Run it

Kindora needs Python 3.10 or newer. The `python3` that ships with macOS is 3.9,
so install a newer one once if needed (`brew install python@3.12`).

```
python3.12 -m venv .venv
source .venv/bin/activate            (Windows: .venv\Scripts\activate)
python -m pip install -r requirements.txt
python run_app.py
```

The app opens at `http://localhost:8501`. On macOS you can also double-click
**Start Kindora.command** in Finder; it uses the project's `.venv`, so it works
even when the built-in `python3` has no Streamlit, and it turns off Streamlit's
first-run email question.

On Windows, double-click **Start Kindora.bat** instead. It starts the app, opens
`http://localhost:8501` in your browser, and if Kindora is already running it just
opens the page rather than failing on a busy port. Closing the black window stops
the app.

`run_app.py` looks for the project's own environment on its own, so the command
works even when the environment is not active.

If Finder says macOS cannot verify **Start Kindora.command**, and offers to move
it to the Bin (the dialog can mention malware or a virus), that is Gatekeeper
reacting to the download flag, not a detection: the file only starts Python.
Allow it once with right-click → **Open**, or clear the flag for the folder:

```
xattr -dr com.apple.quarantine .
```

The launcher also clears the flag for every project file, so the warning does not
come back for the fonts, stylesheet or data after that first launch.

Windows has its own version of that warning (SmartScreen: "Windows protected your
PC"). If **Start Kindora.bat** is stopped, right-click it → **Properties** → tick
**Unblock** → **OK**. Or in PowerShell:

```
Get-ChildItem -Recurse -File | Unblock-File
```

It is the same situation as on the Mac: the file was downloaded, not detected.

## Host the demo on Streamlit Community Cloud

The app can be deployed from GitHub to Streamlit Community Cloud for a clickable
demo link such as `https://kindora.streamlit.app`:

1. Push this repository to GitHub (`main` branch).
2. Go to <https://share.streamlit.io>, sign in with GitHub and choose **Create app**.
3. Pick the repository and branch, and set **Main file path** to `apps/streamlit_app.py`.
4. The repository's `requirements.txt` is used automatically; it leaves out the
   large `torch`/`transformers` packages, so the deploy installs quickly. Local
   downloaded models are not available on the hosted demo; the app falls back to
   lite mode, or uses a Gemini/OpenAI key entered in Settings or set as a secret
   environment variable.
5. Pick the subdomain (for example `kindora`) and deploy. Streamlit Cloud shows
   the public URL when the app is running, and that URL can be linked from a
   slide or document.

On a hosted demo every visitor shares the container's `~/.kindora` folder, so
treat it as a demo space: do not type real diary entries or personal details into
a public deployment. The local app keeps that folder on your own computer.

## The buddy in your browser (optional extension)

`extension/` holds a Manifest V3 extension that loads in Chrome, Edge, Brave,
Firefox and Safari. It is optional: the app never needs it, and the app works
exactly the same without it. All five browsers load the same folder, so the
buddy is the same character everywhere.

**Chrome, Edge, Brave**

1. Open `chrome://extensions` (or `edge://extensions`, `brave://extensions`).
2. Turn on **Developer mode**.
3. Choose **Load unpacked** and pick the `extension/` folder.

**Firefox**

1. Open `about:debugging#/runtime/this-firefox`.
2. Choose **Load Temporary Add-on…** and pick `extension/manifest.json`.

Firefox keeps an unsigned add-on only until it closes, so those steps take a few
seconds to repeat. That is Firefox's signature rule, not a fault in the buddy.

**Safari (macOS)**

1. In Terminal: `xcrun safari-web-extension-converter extension`
2. Open the generated project in Xcode and press **Run**, choosing Safari.
3. In Safari, enable **Show features for web developers** in Settings → Advanced.
4. In the **Develop** menu choose **Allow Unsigned Extensions**, then tick
   **Kindora buddy** in Settings → Extensions.

Safari forgets **Allow Unsigned Extensions** when it restarts, because the copy
was built locally rather than downloaded from a store.

The same three sets of steps are in the app: Settings → Your buddy has a
**Set it up** card, and so does the buddy step of setup. The card shows only the
browser you pick, with the folder path ready to copy.

Drag the buddy anywhere; the position is remembered per browser. Click it for
its menu:

- **Say something** opens a small chat box. The replies are short lines written
  in advance — no model, no request, and the bubble says so. A message about
  self-harm is answered first, with a crisis line and a button into Kindora.
- **Breathe** draws the same 4-4-6 ring as the app.
- **I'm okay** counts a check-in, with no streak and no score.
- **Kindora** opens the app.

It also notices the shape of a visit without reading anything: a lot of
scrolling, a lot of typing (counted, never recorded), or coming back after a
while earns one short comment, at most once every four minutes. After an hour of
*visible* time on one site it offers a twenty-second quest — look far away, stand
and stretch, name three sounds — with **Start**, a progress bar and **Carry on**.
**Not now** puts the question down for ten minutes and then asks again. The clock
is kept in the tab (`sessionStorage`), so a background tab does not count and
closing the tab forgets it.

It speaks its lines with the voice already on the computer; **Mute voice** in the
bubble or the toolbar switch turns that off. The popup switches the buddy on or
off everywhere, shows check-ins and quests done, and puts it back on a site where
the small × hid it. On a page where the Kindora app is open, the extension sets
`data-kindora-buddy` on the document, the app sees it, and the app's own buddy
steps aside: the rail reads **Buddy in browser** instead of offering a switch
that would appear dead. One companion at a time.

It asks for `storage` and `activeTab`. The second is what lets the popup offer
**Show it again on this page** for the tab you are looking at; no tabs are
listed and no other URL is read. The content script makes no network request at
all, reads no page text, and draws inside a closed shadow root, so a site cannot
restyle the buddy and the buddy cannot restyle the site. If the mascot's face
changes, regenerate the four PNGs with:

```
.venv/bin/python extension/make_icons.py
```

## The app lock

During setup, the lock step offers a password, a 4-to-8 digit PIN, face unlock
and fingerprint unlock, or no lock at all. Face and fingerprint are run by macOS
through Touch ID / Face ID; Kindora only hears yes or no, and they are only
stored as a shortcut next to a password or PIN, so there is always a way back in.

- Opening the app asks for the code.
- The diary opens straight away for the first five minutes, then asks again.
- Five wrong guesses in a row start a short wait (30 seconds, doubling up to five
  minutes), so a short PIN cannot be guessed through.
- Only salted PBKDF2 hashes are written, to `~/.kindora/lock.json`. Removing that
  file clears the locks, which is the only reset: nothing leaves this computer.

## Models and keys

| Choice | What it needs | Cost |
| --- | --- | --- |
| Google Gemini | `GEMINI_API_KEY` or a key saved in Settings | Free tier, then pay per use |
| OpenAI | `OPENAI_API_KEY` or a key saved in Settings | Pay per use |
| Google Vertex AI | a project id and `gcloud auth application-default login` | Pay per use |
| Hugging Face cloud | `HF_TOKEN` | Free tier, rate limited |
| Local model | one download, 260 MB to 14 GB | Free, runs on this CPU |

Keys typed into Settings are saved in `~/.kindora/settings.json` on this computer
only. An environment variable is used when the file has no key, and is never
copied into the file. The settings page only ever learns whether a key is set,
never its value, so no key reaches the page.

With no key and no downloaded model the app runs in **lite mode**: hand-written
replies from `kindora/persona.py`, and it says so instead of inventing an answer.

## Local models

Downloaded local models need the extra packages in `requirements-local.txt`:

```
python -m pip install -r requirements-local.txt
```

Open Settings → AI model. The app reads this computer's memory and CPU, marks the
model that fits best and explains why in one sentence; a slow CPU never gets the
largest model.

| Memory | Models that fit |
| --- | --- |
| 2 GB | SmolLM2 135M, SmolLM2 360M |
| 4 GB | + Kindora Light, TinyLlama 1.1B |
| 8 GB | + Kindora Standard, SmolLM2 1.7B |
| 12 GB | + Kindora Plus, Phi-3.5 Mini, Qwen3 4B |
| 16 GB | + Kindora Max, Mistral 7B Instruct |

Downloads come straight from Hugging Face, resume where they stopped, can be
cancelled, and are deleted from the same panel. A folder only counts as installed
once every file has landed (the downloader writes `.installed` last), so a
half-finished download is never offered as ready. Deleting the model that is in
use drops the app back to lite mode instead of leaving a broken provider.

## Safety and responsible AI

- Crisis phrases open a calm helpline screen and the model is never called. The
  word lists cover English, Hinglish and Hindi, and a "not / never / won't" in
  front of a phrase cancels only that phrase, so "I don't want to die but I cut
  myself" is still red. "I could kill myself laughing" is not.
- Distress that is not a crisis (bullying, feeling like a burden, wanting to
  disappear, violence turned outward) gets a gentler reply, plus one offered card
  with a slow breathing exercise, the saved emergency contacts and the free
  services. It is a question with an easy way out, appears at most once every ten
  minutes, and never blocks the chat.
- The red screen is ordered by what helps fastest: someone you already know, then
  free trained services, then emergency. It is designed to be readable by a
  frightened student and by the parent who finds it open, so it carries a mint
  edge rather than a red alarm bar.
- Every reply passes the output filter, the blocked-topic list, the honesty check
  and a length limit before one word is shown, and a reply that fails is replaced
  by a safe hand-written fallback.
- Contact numbers are cleaned to something dialable before they are stored and
  shown as `tel:` links. Names, contact labels and the buddy name are escaped
  before they reach the page, and the settings file is written with `0600`
  permissions.
- Helplines are real public numbers per country. No fake data, no trackers, no
  analytics.

## Where your data lives

Everything is under `~/.kindora` (or `KINDORA_HOME` when set):

| File | What is in it |
| --- | --- |
| `settings.json` | profile and birthday, emergency contacts, buddy name and look, theme, provider choice, saved keys |
| `diary.json` | diary entries, moods and days |
| `chat.json` | one continuous Talk conversation, saved locally |
| `lock.json` | salted hashes for the app and diary locks |
| `models/` | downloaded local models |
| `background.png` | an imported background picture, when one is set |

Settings → Privacy → **Forget everything and start over** asks twice, then
deletes all of it: settings, diary, saved conversation, both locks, downloaded
models and the background picture. The folder itself is removed when nothing is left.

## Tests

```
python -m unittest discover -s tests -p "test_*.py"
python tests/check_streamlit.py    # runs the app headless: setup, rail, six views, six panels, both locks
python tests/check_age_field.py    # the birthday picker and the show age agree, in setup and settings
python tests/check_extension.py    # manifest, permissions, icons and JavaScript for the browser buddy
```

`check_streamlit.py` clears provider keys before it starts, so it never calls a
real API and passes offline. The unit tests cover the 13+ age floor, the three
theme depths and their measured text contrast, the theme generator producing
readable palettes, contact cleaning and `tel:` links, and the settings file
surviving odd or hostile data. They also parse every script the app injects,
using JavaScriptCore on macOS.

## Layout

```
kindora/             the brain: safety, moderation, persona, providers, models, diary, lock, theme,
                     themegen (the word-based theme generator)
apps/streamlit_app.py the app: welcome, setup, six views, six settings panels, stars, sound, voice,
                     ask-on-click, text scale
apps/static/shell.css the stylesheet Streamlit injects
extension/           optional browser buddy: manifest, content script, popup, generated icons
ANSWERS.md           judge questions answered: topic, name, ChatGPT, emotions, counselling, motion,
                     the buddy, themes, sound and voice, the age floor, support flows
tests/               unit tests and the three headless checks
run_app.py           one command to start the app
Start Kindora.command / .bat   double-click launchers for macOS / Windows
```

## Notes

- By default this is a local app: Streamlit serves the page to this computer only.
  It can optionally be hosted on Streamlit Community Cloud from the GitHub
  repository (see above); there are no tunnels or telemetry in the app itself.
- The look comes from `apps/static/shell.css` plus the palette in
  `kindora/theme.py`, so every screen keeps the same colours, shapes and font.
  Every theme is held inside its lightness band (light 0.86–0.88, mid-tone
  0.545–0.555, dark 0.17–0.20), and body text, card text and secondary text are
  measured against the 4.5:1 contrast bar, which is why the palette is built by
  measuring rather than by hand. A mid-tone colour that cannot clear the bar in
  either text direction is calmed slightly toward grey, so the page stays the same
  hue and the words stay readable.
