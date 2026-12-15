# Kindora — judge questions, answered

Short, honest answers you can say out loud, plus the detail to back each one up.
Everything here describes what the app in this folder actually does. No invented
statistics, no fake users.

---

## 1. Why did you choose this topic?

**One line:** because the students who need support most are the least likely to
ask a human for it, and the tools they do reach for were not built with their
safety in mind.

The reasoning, in three parts:

- **The gap is real and close to home.** A student who is overwhelmed at 1 a.m.
  will not wake a parent to say "I feel foggy". They will open a chat box. That
  moment is where a well-built tool can help and a badly built one can do damage.
- **Most AI chat tools are built for adults, in English, in the cloud.** They are
  friendly, but they are not designed around a 13-year-old: no age-aware wording,
  no crisis routing, no protection from an AI that pretends to be a person, and no
  idea what to do when someone says they want to die.
- **Safety is the interesting engineering problem.** Anyone can wire an LLM to a
  text box. The hard, useful work is the layer around it: crisis phrases in
  English, Hinglish and Hindi, an output filter that runs before a word reaches
  the screen, an honesty check that stops the buddy claiming to be human, and a
  fallback reply when a model fails the check. That is what Kindora is really
  about.

If asked "isn't this just a mental-health chatbot?": no — it is a **student
safety and study companion** with six small tools (mood check-in, a guarded chat,
a private diary, a kind-rewrite checker, a misinformation pause, and offline
quests), all wrapped in one guardrail layer.

---

## 2. Why was this name selected?

**One line:** *Kind* + *dora* (gift in greek) — a kind gift to students online.

The reading we designed around:

- **Kind** is the promise. Not "smart", not "powerful". Kind.
- **dora** suggests a soft glow: aurora, aura. It matches the app's visual idea of
  a small buddy floating beside you and a page that breathes rather than shouts.
- It is **short, sayable and easy to spell** for a 13-year-old, works in English
  and Hindi transliteration, and does not sound clinical. Nothing in it says
  "therapy", "patient" or "disorder" — the words that make a teenager close a tab.
- It is **not a real person's name**, so the app never implies there is a human
  behind it. The buddy gets its own nickname; the product stays Kindora.

> If your team's own origin story is different (a competition theme, a mentor, a
> word in another language), swap the middle paragraph for it. Keep the last two
> points — they are the ones judges actually weigh.

---

## 3. How is it different from ChatGPT?

**One line:** ChatGPT is a general assistant you have to supervise. Kindora is a 
space built for one age group, where the safety layer runs in Python,
not in the model's good mood.

| | A general chat assistant | Kindora |
| --- | --- | --- |
| Crisis messages | answered by the model | **never reach the model**: 40+ crisis patterns in English, Hinglish and Hindi open a helpline screen with real numbers |
| Every reply | shown as written | passes an output filter, a blocked-topic list, an honesty check and a length limit first; failures are replaced with a hand-written safe reply |
| Identity | can claim feelings, needs, "our secret" | explicitly forbidden from claiming to be human, from "don't tell your parents" and from clingy lines; it names itself as an AI |
| Age | same voice for everyone | age bands (child / tween / teen / adult / senior) change wording, length and how firmly it nudges to a trusted adult |
| Privacy | cloud by default | runs on this computer by default: diary, settings and models are local files; you can use it with no key at all |
| Focus | anything | six small, finished tools — mood, chat, diary, kind rewrite, pause-before-share, offline quests — plus an app lock and a break reminder |
| Data | your history is the product | the Talk conversation is one local file on this computer, streaks and leaderboards are deliberately absent, nothing is sent to analytics |

The honest caveat to say out loud: **the model inside can still be wrong.** That
is exactly why the checking is outside the model and written in plain Python.

---

## 4. Different types of emotions that can be added

Seven feelings ship today, each with three closer words and its own colour,
weather and chart bar:

| Feeling | Closer words | Weather | Colour |
| --- | --- | --- | --- |
| Overstimulated | restless, noisy-brained, jumpy | Stormy | violet |
| Drained | tired, bored, unmotivated, overloaded | Partly cloudy | blue |
| Frustrated | annoyed, left out, embarrassed, treated unfairly | Stormy | coral |
| Foggy | confused, distracted, numb-ish | Foggy | slate |
| Calm | peaceful, content, grateful | Clear skies | mint |
| Lonely | missing someone, unseen, on my own | Quiet drizzle | lavender |
| Excited | buzzing, energised, can't sit still | Bright sun | amber |

Strong candidates for the next round, and why they earn their place:

- **Worried / Anxious** — the single most common student feeling; needs its own
  body clues ("fast heart", "tight chest") rather than being folded into Foggy.
- **Overwhelmed** — distinct from Overstimulated: too many *tasks*, not too much
  *noise*. It would drive a different quest ("pick the smallest next step").
- **Ashamed / Guilty** — the feeling behind a lot of not-telling. Needs the
  gentlest copy in the app and a trusted-adult nudge, never a "fix it" list.
- **Hopeful / Proud** — the app currently has no way to record a good day, which
  makes the chart look gloomy even in a good week.
- **Angry** — different from Frustrated (which is quieter); needs safe outlet
  quests, not calming ones.

Adding one is a five-step job, all in this repo:

1. `kindora/features.py` → add it to `FEELINGS` with three or four closer words.
2. Same file → add a `WEATHER` entry and a `WEATHER_ICON` entry.
3. Same file → add a regex to `emotion_scores` so the "why did my buddy say that"
   bars can see it.
4. `apps/streamlit_app.py` → add an emoji to `FEEL_ICON`.
5. `apps/static/shell.css` → add a `--tile` colour to the mood-button and
   `.k-bar[data-mood=...]` rules.

Say the design rule if pushed: **more feelings only help if each one changes what
the app does next.** A mood that leads to the same three quests as another mood is
decoration, not a feature.

---

## 5. Online counsellor

**One line:** we link to real, free counselling services by country, and we do not
pretend to be one.

What is built:

- `Moodscape → 💬 Talk to a real person` lists verified services for the student's
  country, each with a one-line description of who it is for:
  - India: Tele-MANAS, iCall, Childline India, Vandrevala Foundation
  - United States: 988 Lifeline, Crisis Text Line, The Trevor Project
  - United Kingdom: Samaritans, Childline, Shout
  - Australia: Lifeline, Kids Helpline, headspace
  - Canada: 9-8-8, Kids Help Phone
  - Everywhere else: findahelpline.com
- The same links appear on the crisis screen, under the phone numbers, because
  typing can feel safer than calling.
- The card says plainly that a buddy is not a counsellor, and that reaching out
  is not a crisis — it is a normal thing to do.

What we deliberately did **not** build, and would say to a judge:

- **No in-app chat with a human counsellor.** Running that means verifying
  identity, safeguarding checks, duty-of-care obligations, response-time promises
  and data protection for minors. Half-built, it is worse than a link. Linking to
  services that already have those obligations is the responsible version for a
  student project.
- **No live location or phone-number capture.** Kindora never asks for a phone
  number, and nothing is transmitted when a link is opened.

If asked "would you add it?": yes — as an integration with an existing service
(e.g. a verified partner handing off through a signed link), with the guardrails
and the adults-in-the-loop model that the app already uses. Not as our own
counselling service.

---

## 6. Showing a bar graph of the emotions

**One line:** a small, session-only chart that shows the *mix* of feelings, not a
score to beat.

Where: **Moodscape → Today's emotion mix**, right under the mood grid.

How it behaves:

- One row per feeling, in the feeling's own colour and emoji, sorted by how often
  it was saved.
- Bars grow in one after another when the page appears, so the chart feels alive
  without motion sickness.
- Before anything is saved it shows a **clearly labelled "Sample week"**, so a demo
  never looks broken and nobody mistakes sample data for their own.
- Under it: "Bars are how many times you saved each feeling in this session. No
  streak, no target, no score to beat."

Why it is built this way:

- **It is a picture, not a judgement.** No "good mood percentage", no red warning
  for a hard week. A student who had four Drained days should not be shown a
  failing grade.
- **Session only.** The log lives in memory and disappears when the app closes,
  matching the diary's "nothing leaves this computer" promise.
- **No chart library.** It is plain HTML and CSS bars, which means no extra
  dependency, no canvas, no 200 KB bundle, and it inherits the theme and the
  reduced-motion setting automatically.

Data behind it: `features.emotion_counts()` counts the saved moods;
`features.demo_mood_log()` makes the labelled sample. The first two rows of the
"Weather Map" use the same mood log, so the map and the bars always agree.

---

## 7. Emojis — where they help, and why we did not emoji-only it

**One line:** emojis are accents here, never the only way to understand something.

What we added: a sparkle on the celebration card, weather and feeling emojis on
mood tiles, the ⚡ on Spark Points, the 💬 on the "talk to a real person" card, and
category emojis on quests.

The rule we followed:

- **Never emoji without a word.** Every mood tile reads "🌿 Calm", never "🌿". A
  screen reader says "Calm"; a student who does not know that emoji is not stuck.
- **No emoji as a status.** Safety levels are coloured dots plus words ("red",
  "amber", "green"), not 🔴🟡🟢, because colour and emoji fail together for
  colour-blind users.
- **No emoji in crisis copy.** That screen is deliberately plain: numbers,
  names, one clear instruction.
- **Restraint is a feature.** A wall of emojis reads as childish to a 14-year-old
  and as unserious to a judge. Eight well-placed ones land better than eighty.

If someone asks for emoji-only buttons: that is the one thing we would refuse,
because it breaks the "never emoji without a word" rule and the app's own
accessibility promise.

---

## 8. Animations

**One line:** motion is used to show *where you are* and *what just happened*, never
to fill silence.

What is in the app now:

| Where | What moves | Why |
| --- | --- | --- |
| Whole page | two soft colour fields drifting, a faint starfield breathing | the space between cards never feels dead |
| Rail | the dot slides between items, the active icon does a small nudge, the mark floats | you can see the view change even before the content lands |
| New view | one soft rise on arrival | replaces a hard cut between screens |
| Buddy | floats, blinks, its glow breathes, its face tilts gently | it reads as alive, not as a static logo |
| Welcome mark | eyes then smile draw themselves in | a friendly "hello" that costs nothing |
| Buttons | lift on hover, a light sweep across primary buttons | confirms the control is a control |
| Mood tiles | colour-coded edge, fill on select | the chosen feeling is obvious at a glance |
| Chart | bars grow in sequence | shows the shape of the data before you read it |
| Meters | fill from the left, a slow shine on the big one | progress feels earned |
| Finished quest | a short paper burst and a cheer card | celebrates the effort, then stops |
| Save actions | a tick draws itself in | quiet confirmation without a popup |
| Setup | dots pulse on the current step; each step fades up in pieces, the buttons land last | the screen never appears all at once, so nothing feels thrown together |
| Setup sky | thirty stars, each with its own size, pace and delay | a blank page becomes a night sky instead of a loading state |
| Buddy drag | a slight lift and shadow while held, a glow while it speaks | makes the companion feel physical and worth touching |
| Breathing circle | one ring in for four, hold four, out for six | gives something to follow without a countdown or a score |

The important part for a judge:

- **`prefers-reduced-motion` turns all of it off** in one block at the bottom of
  `shell.css`. The app is fully usable with every animation disabled.
- **The staged setup is CSS only** — no JavaScript timers, no library, no
  artificial delay added to the app itself. If someone loads the page slowly,
  they simply see it once.
- **The breathing exercise still works with motion off**: the circle holds still
  and plain words replace the cues instead of the exercise being skipped.
- **Motion is 60 fps-friendly**: transform and opacity only, no layout thrash, no
  canvas, no animation library.
- **Nothing loops forever in the reader's eyeline** except the buddy float and the
  background drift, both slow enough to ignore.
- **Sound is opt-in and made in the page.** A quiet tick on anything pressable,
  distinct short phrases for sending, a reply, opening a theme and finishing a
  quest, all built from a few WebAudio oscillators through one compressor: no
  audio file, no download, no third-party player. Effects are queued across a
  Streamlit rerun, because a screen that reruns never paints the page it was on,
  and a sound emitted there was silently lost. The buddy's voice is a separate
  switch and starts **off**; the "Hear it" buttons work even while it is off, so
  the switch is tested by hearing it, not by trusting a label. Autoplay video and
  confetti over text are never used.
- **One sound is not quiet, on purpose.** A red crisis message rings a short
  three-note doorbell once, gated so a redraw cannot repeat it and reset when the
  person marks themselves safe. It is warm and carrying rather than a siren: it
  exists to bring someone in the next room, not to punish the person hearing it.
- **Reading size is a setting, not a zoom.** Settings → You scales every type
  token from one clamped value (90–140%), so the words grow and the layout keeps
  the gaps it was designed with. To the same end the rail now scrolls when the
  window is short, and its active marker is measured from the row it belongs to
  rather than assuming a fixed height.

---

## 9. The buddy: draggable, and it watches the screen

**One line:** it is a small companion that can be moved anywhere, remembers where
you put it, and says one useful thing about the screen you are actually on.

What a judge can try in ten seconds:

1. **Drag it.** Press and hold anywhere on the buddy and move it. It follows the
   pointer, lifts slightly while held, and stays where you let go — even after a
   reload, because the position is stored in this browser.
2. **Click it, then ask it something.** It says **“Hi, I'm your buddy
   I'll keep you company”** and opens a centred question box over a blurred page. Type a question,
   press **Ask**, and the answer arrives in Talk through the same moderation and
   safety routing as a typed message. **Not now** closes the box without moving
   you.
3. **Hide it, then get it back.** **Hide buddy** sits in the rail directly above
   Settings and switches it off for good on this browser; the same switch becomes
   **Show buddy** and brings it back. The small × on the bubble only dismisses
   that message for this tab; the buddy itself stays until **Hide buddy** is clicked.
   Nothing is permanent and there is no penalty.
4. **Watch it react.** Save a mood and it says something about that; finish a
   quest and it celebrates; send a heavy message and it goes quiet and offers a
   breath and a person to call.

Why it is built this way:

- **It is the brand mascot, drawn from the artwork itself.** The lantern's
  handle, casing, lit face, belly and feet are the supplied SVG's own path data,
  placed with one transform, so the figure in the app is the figure in the file
  rather than a redrawing of it. Settings → Your buddy adds the customisation on
  top: a cartoon, blocky (Minecraft-like) or realistic style, ten glass colours,
  four patterns inside the glass, eyes, mouth, five hats and six worn things.
  Every combination is assembled from fixed tables in `kindora/buddy.py`, so a
  saved look can never draw anything unkind, and no image file is ever uploaded.
- **The customisation is a real editor.** A pattern is clipped to the glass and
  drawn faint enough that the face still reads; a realistic frame adds a pressed
  metal edge and rivets; a beanie draws ribs, a cap a brim, glasses a bridge and
  arms. Headwear replaces the wire handle, because a hat balanced on a handle
  reads as a hook.
- **The comments are tied to real state**, not a random quote list: the screen you
  are on, whether you have saved a check-in, whether a reply was filtered, whether
  the crisis screen is open. That is the difference between a mascot and a
  companion that helps.
- **The lines are short and never nag.** One observation, one small offer. A line
  holds for 14 seconds after an event and otherwise rotates about every 40
  seconds, so it never changes while you are reading it.
- **It is not in the way.** It sits in a corner, can be moved off your work, and
  is hidden entirely during the crisis screen so nothing playful competes with a
  serious moment.
- **The drag is pointer events, not a mouse-only hack**, so it works with a
  trackpad, a touchscreen and a pen. A drag does not count as a click, which is the
  usual bug in a draggable element.

---

## 10. Three depths, and a theme you can describe in words

**One line:** Light, Mid-tone and Dark are all real, all measured, and Mid-tone
is the default, because neither a white glare nor a black hole is kind at 2am.

- **The depth control is visible, not buried.** Settings → Theme opens with a
  Light / Mid-tone / Dark / Auto choice, and a preview of the selected theme drawn
  in all three depths. It used to be implied by the theme name, which meant nobody
  found it; now it is the first thing on the panel, and the question "can I make it
  darker?" is answered before it is asked.
- **Three lightness bands, enforced in code:** light lands at 0.86–0.88, mid-tone
  at 0.545–0.555, dark at 0.17–0.20. A theme that starts outside its band is
  settled into it when the palette is built, so no theme can quietly become a
  white page or a black one.
- **Contrast is measured, not eyeballed.** Text has to clear 4.6:1 on the page
  *and* on a card behind it; secondary text ("muted", "faint") is walked toward
  the ink until it clears 4.5:1 as well. The worst pair across the eight built-in
  themes and three depths is **4.57:1**, and across generated themes **4.55:1**.
- **Why mid-tone needed its own maths:** on a light or dark page one text colour
  obviously wins. A saturated purple at 55% lightness gives about 4.2:1 to *both*
  white and black text, so neither passes — and the lighter card behind it makes it
  worse. The honest fix is not to ship unreadable text or abandon the hue: the
  background is pulled slightly toward its own grey (same lightness, less
  saturation) until one direction clears the bar. The page still reads as purple;
  the words are readable.
- **The theme generator takes words, not code.** "rainy library at dusk" becomes
  Rainy Library: a word map picks a hue family and warmth, a hash gives stable
  variation, and the same colour seed is rebuilt at all three depths. It runs on
  this computer with no key and no network, so a theme appears the moment the
  button is pressed and a demo cannot fail on Wi-Fi. It is deliberately not a
  language model: a model could choose the hue later, but it should not sit between
  a student and a page they can read.
- **Sunset stays the default**, at mid-tone, and it is now a place rather than a
  palette: a low sun, long bands of lit cloud and warm orange-to-pink fields over
  a peach-to-rose sky, in all three depths. It is still organised: cards keep a
  near-opaque backing so the words sit on the contrast that was measured, and a
  background picture you import replaces the sky rather than fighting it.

---

## 11. Age, the people you can call, and the two kinds of hard moment

**One line:** Kindora is for 13 and over, it keeps the people you would actually
ring one tap away, and it treats "this is heavy" differently from "this is
dangerous".

**The age floor.**

- Setup asks for a **birthday** with three dropdowns, and the year list stops at
  the youngest age the app is written for, so a 12-year-old cannot be entered by
  accident. If a birthday would still land under 13, the app says so plainly and
  holds the age at 13 instead of pretending.
- The age is **recalculated from the birthday every time**, so a profile saved a
  year ago still reports the right age today. Nothing goes stale.
- The birthday never leaves the computer. It only picks the wording and the
  country's helplines.

**People you can call.**

- Setup step 3 and Settings → You both take up to **three contacts**: mum, dad, a
  trusted adult. The label is editable and the number is cleaned to something
  dialable before it is saved.
- They are shown as **`tel:` links**, so on a phone a tap starts a normal call.
  Kindora never dials, never messages, and cannot see whether a call connected.
- A helpline is for the worst night. A parent is for Tuesday. That is why both
  exist, and why the contacts come **first** on the crisis screen, above the
  numbers.
- If someone has not added any, the app says so gently and points to Settings
  rather than showing an empty box.

**Amber and red.**

- **Amber** means someone is having a hard time, not that they are in danger. The
  response is a question: *can we bring in a person?* — with a slow breath, the
  saved contacts and the free services, and an easy "I'm okay for now". It appears
  at most once every ten minutes, because a pop-up after every sentence stops
  being care and becomes noise.
- **Red** means real risk. The screen is deliberately **not** a red alarm: no
  sirens, no "you are at risk" banner. An amber-coloured card would read as panic;
  a mint edge and plain sentences read as a person talking to you. It is written
  to be readable by a frightened 14-year-old **and** by the parent who finds it
  open on the laptop.
- The red screen is ordered by what is fastest: **1** someone you already know,
  **2** free trained services, **3** emergency. The breathing circle is offered
  while waiting, not instead of a person.
- There is always a way back: "I'm safe, take me back" and "Talk to someone I
  trust" are both one click, and the buddy is hidden on this screen so nothing
  playful competes with it.

---

## 12. The rail steps aside

**One line:** a Hide button on the menu, a small tab to bring it back, and the
page keeps the space instead of leaving a gap.

- The rail's footer has **Hide**; the rail slides out and a slim **restore tab**
  appears at the left edge (at the top on a phone). The choice is remembered in
  this browser, so it stays hidden across reloads until it is asked back.
- The page **reclaims the gutter** — the main column re-centres rather than
  leaving an empty strip where the menu was — and the buddy is told to re-clamp,
  so it cannot end up half under the new layout.
- It is **plain links plus a little JavaScript**: if scripts are blocked, the rail
  simply stays visible and every link still works. Nothing about the app depends
  on the toggle.

---

## 13. Sound, and a voice that stays on this computer

**One line:** both are made by the browser on this machine, both are optional, and
the voice is off until a person asks to hear it.

- **Sound effects are a tiny synth, not files.** Six short recipes (tap, open,
  save, quest, breathe, worry) are built from WebAudio oscillators, so there is no
  audio download, no asset to lose, and no third-party player. Volume is low on
  purpose; the tick is on primary buttons only, because a tick on every button is
  a metronome.
- **The buddy's voice is the operating system's own speech engine**
  (`speechSynthesis`). It prefers a local `en-GB` voice, never speaks a sentence it
  just spoke, and is cancelled when another line arrives, so it does not queue up
  stale replies. No message text is sent to a speech server, which matters for a
  wellbeing app: "reads your messages aloud" must not quietly mean "uploads them".
- **Both switches are explicit.** Setup step 1 has "Let my buddy read its replies
  aloud" and "Soft sound effects"; Settings → You carries the same two, a **Hear my
  buddy** test button and a **Keep it silent** button that turns both off at once.
  The test buttons speak even while the main switch is off, so the choice can be
  judged before it is made.
- **Browsers only allow audio after a real interaction**, so the audio context is
  created on the first click or key press rather than at page load. Nothing plays
  unprompted on arrival, and closing the tab silences everything.

---

## 14. Quick demo path (90 seconds)

1. **Welcome** — thirty stars twinkle behind the mark as it draws itself, then
   the words, then the button. "Everything runs on this computer."
2. **Setup** — the blank screen fills in piece by piece. Name (leave it empty and
   you are Guest), buddy, and on that first step the sound switches: leave the
   voice off, press **Hear it**, and the buddy introduces itself. Then birthday
   (notice the year list stops at 13+), tone, country **and three contact rows**,
   lock, then the **"How should your buddy think?"** step: Gemini / OpenAI /
   Vertex / Hugging Face key, a local download, or lite mode. Skip it and the app
   still works.
3. **Moodscape** — type "my brain is too loud" instead of tapping a tile: the app
   reads the feeling, offers to use it, then saves it. The bars regrow, the
   weather map appears, and the buddy reacts (with a soft chime if sound is on).
4. **Drag the buddy** to the other side of the screen, reload the page, and show
   that it stayed there.
5. **Talk** — say something hard. Amber gives the gentle card with a breath and
   your contacts; the red path goes straight to the calm crisis screen. The crisis
   router fires *before* the model.
6. **Kind rewrite** — paste "you're such an idiot, nobody likes you". Show the
   highlighted flags and the kinder rewrite.
7. **Offline quests** — finish one: confetti, +5 Spark Points, zero streak.
8. **Settings → Theme** — the **Depth** control is the first thing on the panel:
   switch Light → Mid-tone → Dark and watch the same theme change depth, with the
   three swatches previewing it. Mid-tone is the default. Then type "rainy library
   at dusk", press **Preview all three**, and save it.
9. **Hide the rail** with the Hide button at the bottom: the page re-centres, a
   slim tab appears at the left edge, and the tab brings it back.
10. **Settings → Privacy** — the guardrail table is live: type a message and watch
    the checks decide.
11. **Settings → Your buddy → Set it up** — pick a browser, load `extension/`,
    then open any other website. The lantern is there, it chats, and back on the
    Kindora page the app's own buddy has stepped aside: **Buddy in browser**.

---

## 15. The buddy in your browser (optional extension)

**One line:** the same lantern can live in Chrome, Edge, Brave, Firefox or
Safari, where it chats briefly, breathes with you, notices a long scroll, and
offers one small offline quest after an hour on a site.

What a judge can try:

1. **Load it once** from `extension/` (Chrome: `chrome://extensions` → Developer
   mode → Load unpacked; Firefox: `about:debugging#/runtime/this-firefox` → Load
   Temporary Add-on; Safari: `xcrun safari-web-extension-converter extension`,
   Run in Xcode, Allow Unsigned Extensions). The app shows the same steps, for
   the browser you choose, in Settings → Your buddy → **Set it up** and in the
   buddy step of setup.
2. **Open any ordinary website.** The lantern floats in the corner and speaks
   its first line with the voice on the computer. Drag it; the position is
   remembered.
3. **Click it → Say something.** Type "I have so much homework and I can't
   start" and it answers with one ten-minute step. Type something about
   self-harm and the reply changes first, before anything else: a crisis line and
   a button into Kindora. The answers are short, local and labelled as written
   in advance, because a browser extension pretending to be an AI would be a
   lie.
4. **Breathe** draws the same 4-4-6 ring as the app. **I'm okay** counts a
   check-in, with no streak and no score.
5. **Leave the tab in front for an hour.** After 3600 *visible* seconds it offers
   a twenty-second quest — look far away, stand and stretch, name three sounds,
   cold water, blink slowly — with **Start**, a progress bar and **Carry on**.
   **Not now** puts it down for ten minutes, then asks again. The clock is in
   `sessionStorage` for that site, so a background tab does not count and closing
   the tab forgets it.
6. **Open Kindora with the extension on.** The extension sets
   `data-kindora-buddy` on the document; the app watches for it with a
   `MutationObserver`, hides its own floating buddy, and changes the rail switch
   to **Buddy in browser**. One companion, not two, and no switch that looks
   dead.

Why it is built this way:

- **It reads nothing on the page.** It counts scroll events and key presses as
  two integers, never what was typed, and the only text it ever sees is what is
  typed into its own chat box. The content script contains no `fetch`,
  `XMLHttpRequest`, `WebSocket` or `eval`, and the test checks for all five. The
  popup's `activeTab` permission exists only so it can offer **Show it again on
  this page** for the tab you opened it from.
- **It cannot be restyled and cannot restyle the page.** Everything is inside a
  closed shadow root, so a site's CSS cannot reach the buddy and the buddy's CSS
  cannot leak into the site.
- **The motion is paced.** A nudge needs real activity (12 scrolls or 220 keys)
  and can happen at most every four minutes; the idle rotation is quieter still.
  A companion that talks constantly is a notification.
- **The quest is offline on purpose.** A break that keeps you on the screen is
  not a break, so every quest is twenty seconds of looking away, standing,
  listening, drinking water or blinking.
- **The mascot is the app's mascot.** The extension embeds the same path data as
  `kindora/buddy.py`, and the test fails if the two drift apart. The toolbar PNGs
  are generated from `extension/make_icons.py` with the same palette.

Honest limits: the chat is pattern-matched, not generated; Firefox drops an
unsigned add-on when it closes and Safari drops **Allow Unsigned Extensions**
when it restarts, both by browser policy; and the extension is optional, so
nothing in Kindora depends on it.

---

## 16. If they ask "what is not finished?"

Say it first, it builds trust:

- **The emotion model is optional.** Sentiment runs through a local model when one
  is available; the word lists always run, so the checks never depend on a
  download.
- **Local model speed** depends on the computer. The setup step says how much
  memory it wants and recommends accordingly.
- **The mood log and Spark Points are session-only.** That is a privacy choice, not
  a bug: nothing about a hard day is written to disk unless the student writes it
  in the diary.
- **Cloud mode sends the chat text to the provider you chose.** That is stated on
  the setup step and in Settings → Privacy, in plain words.
- **Helplines are checked public numbers**, but a number can change; the
  findahelpline.com fallback exists for exactly that.
- **The buddy's best comments are written by hand, per screen.** A model-written
  line would be more varied and less predictable; for a companion that speaks
  unprompted, predictable is the safer trade, and it is the next thing we would
  extend with a small on-device model.
- **The theme generator knows a few dozen words.** A description outside its word
  families still produces a stable theme, but from a hash rather than from meaning.
  A model could choose the hue later; the palette maths would stay exactly as it
  is, because that is what guarantees readability.
- **The contacts are stored on this computer** in a local settings file, readable
  by anyone with the laptop password. Encrypting that file is the next step.

---

*Kindora · SparkX Techfest 2026, J2 track (KindSpace). One Streamlit app, one page,
six views, tests in `tests/`.*
