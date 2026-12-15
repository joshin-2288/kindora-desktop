/*
 * The Kindora buddy, on any page you open.
 *
 * What it does: draws one small floating companion and lets you drag it
 * anywhere. It can chat a little, breathe with you, react when a visit turns
 * into scrolling or typing, and after an hour on one site it offers a short
 * quest before you carry on.
 *
 * What it reads: nothing on the page. It counts scrolls and keypresses as two
 * numbers, never what was typed. The only text it ever sees is what you type
 * into its own chat box, on purpose. There is no network request in this file:
 * the only state is a position and a few booleans in chrome.storage, which stays
 * on this computer, plus a timer for this tab in sessionStorage.
 *
 * Everything lives inside a shadow root, so a page's own CSS cannot restyle the
 * buddy and the buddy cannot restyle the page.
 */
(function () {
  "use strict";

  if (window.__kindoraBuddyLoaded) { return; }
  window.__kindoraBuddyLoaded = true;

  const HOST_ID = "kindora-buddy-host";
  const SITE = location.hostname || "this page";

  // A handshake made of one DOM attribute. While the extension buddy is on a
  // page, the page can see data-kindora-buddy on <html> and stand its own buddy
  // down, so a person never has two of them talking at once. It is removed when
  // the extension buddy is hidden or switched off, and the page's buddy returns.
  // No storage, no messaging, no network: just a flag on the document.
  function mark(on) {
    try {
      if (on) { document.documentElement.setAttribute("data-kindora-buddy", "extension"); }
      else { document.documentElement.removeAttribute("data-kindora-buddy"); }
    } catch (error) {}
  }

  // Lines for the quiet rotation. They are opinions, not measurements: the
  // buddy has no idea what is on the page, only that a tab has been open.
  const LINES = [
    "You have been on this page a while. Want one slow breath?",
    "If something here upset you, that is allowed. Nothing is wrong with you.",
    "A tab is not a deadline. You can close this one.",
    "If this is about someone being cruel: tell a person, not a screen.",
    "Water, shoulders down, one long breath out. Then carry on.",
    "Nothing you read on the internet is a verdict on you.",
    "If it feels too heavy, the helplines in Kindora are real people.",
  ];

  // Things the buddy can notice without reading the page: how much you have
  // scrolled, how much you have typed anywhere in this tab, and whether you
  // came back. It counts keys; it never records what they were.
  const ACTIVITY = {
    scroll: "That is a lot of scrolling. One slow breath, then decide what you actually came for.",
    type: "That is a lot of writing. Shoulders down, jaw loose, feet on the floor.",
    back: "Welcome back. You do not owe this page anything.",
    read: "Long read. Look at something far away for twenty seconds, then carry on.",
  };

  // A short, local answer. No model, no request: a handful of patterns in the
  // order that matters, because "I want to die" must never be answered with
  // homework advice. Anything unmatched gets a kind, honest fallback.
  const REPLIES = [
    [/(kill myself|suicid|end my life|want to die|don'?t want to be here|hurt myself|self.?harm|cut myself)/,
      "I am only a small lantern in a browser, so listen to this instead: if you are thinking about ending your life, call a crisis line now. Open Kindora and the numbers are there, free, any hour.", "help"],
    [/(hopeless|no point|nothing matters|give up)/,
      "That sounds heavy. It does not have to be solved tonight. Open Kindora and we can do one small thing, or find a person to call.", "help"],
    [/(anxious|anxiety|panic|scared|nervous|worried)/,
      "Then breathe out longer than you breathe in. Four in, six out, three times. I will wait.", "breathe"],
    [/(overwhelm|too much|can'?t cope|stressed|stress)/,
      "One thing. Not the list, one thing. Type it and I will hold it while you start.", "chat"],
    [/(lonely|alone|no friends|nobody)/,
      "That is a real feeling, and it is not proof of anything about you. Is there one person you could send a two-word message to?", "chat"],
    [/(tired|exhaust|sleep|can'?t focus|distracted)/,
      "Then this page can wait. A short walk, water, or an actual lie-down beats another tab.", "chat"],
    [/(angry|annoyed|furious|unfair|hate)/,
      "Fair. Anger usually means something matters. What is the smallest true sentence about it?", "chat"],
    [/(homework|essay|exam|study|revision|assignment)/,
      "Ten minutes, one paragraph, then decide whether to stop. That is genuinely how it gets done.", "chat"],
    [/(thank|thanks|ty)\b/,
      "Any time. I am not keeping score.", "chat"],
    [/(hi|hello|hey|yo)\b/,
      "Hello. I am the little lantern from Kindora. Short answers here, and the real chat is in the app.", "chat"],
    [/(who are you|what are you|your name)/,
      "The Kindora buddy, on loan to this tab. I cannot see the page, only that you are here.", "chat"],
    [/(breathe|breath|calm)/,
      "Four in, hold four, out six. I will count with the ring.", "breathe"],
    [/(bye|goodnight|see you|close)/,
      "Go well. Close the tab, not your evening.", "chat"],
  ];

  // One of these before you carry on. Each is twenty seconds of doing nothing
  // on a screen, which is the point: a quest that keeps you online is not a
  // break. They are deliberately small enough to finish.
  const QUESTS = [
    ["Look far away", "Find the furthest thing you can see and keep your eyes on it for twenty seconds."],
    ["Stand and stretch", "Stand up, roll your shoulders back three times, then sit down again."],
    ["Three sounds", "Name three things you can hear right now. Your ears are allowed to win for a moment."],
    ["Cold water", "Drink a glass of water, or run your wrists under the cold tap."],
    ["Blink slowly", "Close your eyes, let them rest, and open them slowly five times."],
  ];

  const BUDDY_SVG = `<svg class="buddy-svg kb-svg" viewBox="0 5 112 153" role="img" aria-label="Cartoon lantern buddy looking happy"><defs><radialGradient id="buddy-glow-ffb347"><stop offset="0" stop-color="#FFB347" stop-opacity=".28"/><stop offset=".55" stop-color="#FFB347" stop-opacity=".14"/><stop offset="1" stop-color="#FFB347" stop-opacity="0"/></radialGradient><clipPath id="buddy-glass-cartoon"><path d="M157 137 Q256 95 355 137 V318 Q355 334 339 341 Q256 378 173 341 Q157 334 157 318 Z"/></clipPath></defs><ellipse class="buddy-glow" cx="56" cy="98" rx="49" ry="58" fill="url(#buddy-glow-ffb347)"/><g transform="translate(-33.27 3.82) scale(0.3487)"><path d="M190 365 C180 383 163 396 145 396 C133 396 124 391 116 384" fill="none" stroke="#C97F23" stroke-width="19"/><path d="M322 365 C332 383 349 396 367 396 C379 396 388 391 396 384" fill="none" stroke="#C97F23" stroke-width="19"/><path d="M190 112 V76 C190 38 218 18 256 18 C294 18 322 38 322 76 V112" fill="none" stroke="#C97F23" stroke-width="17"/><path d="M190 112 V76 C190 38 218 18 256 18 C294 18 322 38 322 76 V112" fill="none" stroke="#E79C37" stroke-width="7"/><path class="buddy-body" d="M151 119 Q256 72 361 119 Q373 124 373 139 V321 Q373 345 352 354 Q256 397 160 354 Q139 345 139 321 V139 Q139 124 151 119 Z" style="fill:#C97F23;stroke:none"/><path d="M157 137 Q256 95 355 137 V318 Q355 334 339 341 Q256 378 173 341 Q157 334 157 318 Z" style="fill:#FFB347;stroke:none"/><path d="M256 345 C231 330 204 309 204 280 C204 256 218 237 239 218 C237 241 248 252 259 256 C259 232 277 208 294 190 C290 220 310 239 310 268 C310 303 284 330 256 345 Z" style="fill:#FFD79B;stroke:none"/><g class="buddy-face"><path d="M174 157 H199" fill="none" stroke="#2A1F3A" stroke-width="9" stroke-linecap="round" opacity="1"/><path d="M313 157 H338" fill="none" stroke="#2A1F3A" stroke-width="9" stroke-linecap="round" opacity="1"/><circle class="buddy-eye" cx="198.0" cy="188.0" r="14.0" style="fill:#2A1F3A;stroke:none"/><circle class="buddy-eye" cx="314.0" cy="188.0" r="14.0" style="fill:#2A1F3A;stroke:none"/><path d="M218 229 Q256 274 294 229" fill="none" stroke="#2A1F3A" stroke-width="10"/></g></g></svg>`;

  // One stylesheet for the whole shadow root. Nothing here can leak out to the
  // page, and nothing on the page can reach in. The colours are the app's own
  // lantern palette so the two buddies are recognisably the same character.
  const STYLE = `
    :host { all: initial; }
    * { box-sizing: border-box; }
    .wrap {
      position: fixed; right: 22px; bottom: 20px; z-index: 2147483647;
      display: flex; flex-direction: row-reverse; align-items: flex-end; gap: 8px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, system-ui, sans-serif;
      font-size: 13px; line-height: 1.5; color: #fdf6ee;
      -webkit-font-smoothing: antialiased; text-align: left;
    }
    .wrap.leftish { flex-direction: row; }
    .body {
      width: 82px; height: 112px; flex: none; cursor: grab; touch-action: none;
      filter: drop-shadow(0 12px 16px rgba(0, 0, 0, .34));
      animation: bob 7s ease-in-out infinite;
    }
    .wrap.dragging .body { cursor: grabbing; animation-play-state: paused; }
    .body svg { width: 100%; height: 100%; display: block; pointer-events: none; }
    @keyframes bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-5px); } }

    .bubble {
      position: relative; width: 252px; max-width: min(252px, calc(100vw - 132px));
      padding: 12px 14px 11px; border-radius: 16px;
      background: linear-gradient(168deg, #3b2b50, #251633 62%, #1b1028);
      border: 1px solid rgba(255, 255, 255, .17);
      box-shadow: 0 18px 40px rgba(0, 0, 0, .44), inset 0 1px 0 rgba(255, 255, 255, .08);
      animation: bubbleIn .26s cubic-bezier(.2, .9, .3, 1.18);
      transform-origin: bottom right;
    }
    .wrap.leftish .bubble { transform-origin: bottom left; }
    .bubble.alert { border-color: rgba(255, 138, 133, .8); box-shadow: 0 0 0 1px rgba(255, 138, 133, .35), 0 18px 40px rgba(0, 0, 0, .44); }
    @keyframes bubbleIn { from { opacity: 0; transform: translateY(6px) scale(.96); } to { opacity: 1; transform: none; } }
    .bubble > b {
      display: block; margin: 0 22px 3px 0; font-size: 10px; font-weight: 800;
      letter-spacing: .1em; text-transform: uppercase; color: #ffcf8a;
    }
    .bubble p { margin: 2px 0 0; font-size: 12.5px; color: #fdf6ee; }
    .bubble p.fine { margin-top: 6px; font-size: 10.5px; line-height: 1.45; color: rgba(253, 246, 238, .62); }
    .bubble .quest-title { font-weight: 700; }

    .actions { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 9px; }
    .bubble button {
      font: inherit; font-size: 11.5px; font-weight: 600; padding: 5px 9px;
      border-radius: 9px; border: 1px solid rgba(255, 255, 255, .2);
      background: rgba(255, 255, 255, .08); color: #fdf6ee; cursor: pointer;
      transition: background .15s ease, border-color .15s ease;
    }
    .bubble button:hover { background: rgba(255, 255, 255, .18); }
    .bubble button:focus-visible { outline: 2px solid #ffcf8a; outline-offset: 1px; }
    .bubble button.primary { background: #ffb347; color: #241531; border-color: transparent; }
    .bubble button.primary:hover { background: #ffc66f; }
    .bubble .x {
      position: absolute; top: 5px; right: 5px; width: 21px; height: 21px; padding: 0;
      display: grid; place-items: center; font-size: 14px; line-height: 1;
      border: none; border-radius: 50%; background: transparent; color: rgba(253, 246, 238, .6);
    }
    .bubble .x:hover { background: rgba(255, 255, 255, .14); color: #fdf6ee; }

    .bubble .thread { display: grid; gap: 4px; margin: 3px 0 0; max-height: 136px; overflow: auto; }
    .bubble .turn { font-size: 12px; line-height: 1.45; padding: 5px 8px; border-radius: 10px; }
    .bubble .turn.me { background: rgba(255, 179, 71, .18); margin-left: 14px; }
    .bubble .turn.buddy { background: rgba(255, 255, 255, .07); margin-right: 14px; }
    .bubble .chat { display: flex; gap: 6px; margin-top: 7px; }
    .bubble .chat input {
      flex: 1; min-width: 0; font: inherit; font-size: 12px; padding: 6px 9px;
      border-radius: 999px; border: 1px solid rgba(255, 255, 255, .22);
      background: rgba(0, 0, 0, .26); color: #fdf6ee; outline: none;
    }
    .bubble .chat input:focus { border-color: #ffb347; }
    .bubble .chat input::placeholder { color: rgba(253, 246, 238, .55); }
    .bubble .chat button { padding: 6px 10px; }

    .bubble .breathe { display: grid; place-items: center; gap: 7px; padding: 6px 0 2px; }
    .bubble .ring {
      width: 58px; height: 58px; border-radius: 50%; transform: scale(.7);
      border: 2px solid rgba(255, 179, 71, .75);
      background: radial-gradient(circle, rgba(255, 179, 71, .38), rgba(255, 179, 71, .04) 70%, transparent);
      box-shadow: 0 0 26px rgba(255, 179, 71, .22);
    }
    .bubble .breathe-label { margin: 0; font-size: 12px; color: #ffcf8a; font-weight: 700; }

    .bubble .quest { display: grid; gap: 7px; margin-top: 2px; }
    .bubble .quest .meter { height: 5px; border-radius: 3px; background: rgba(255, 255, 255, .16); overflow: hidden; }
    .bubble .quest .meter i { display: block; height: 100%; width: 0; background: #ffb347; border-radius: 3px; }
    .bubble .quest .meter.run i { animation: questFill 20s linear forwards; }
    @keyframes questFill { to { width: 100%; } }

    @media (prefers-reduced-motion: reduce) {
      .body, .bubble { animation: none; }
    }
  `;

  // ---- what the buddy is doing right now --------------------------------
  let host = null;
  let root = null;
  let wrap = null;
  let bubble = null;
  let closeButton = null;
  let enabled = true;
  let hiddenSites = [];
  const state = { x: null, y: null, voice: true };

  let dragging = null;
  let moved = false;
  let saveTimer = null;

  // Which face the bubble is showing: the rotating line, the chat, a breathing
  // ring, or a quest. Only one can own the bubble at a time, and the quiet
  // rotation must never overwrite something a person is in the middle of.
  let mode = "menu";
  let chat = [];
  let lastAct = "";
  let lineIndex = Math.floor(Math.random() * LINES.length);

  // Activity counters, in this tab only. Keys are counted, never read.
  let seconds = 0;
  let scrolls = 0;
  let keys = 0;
  let lastNudge = 0;
  let nextQuestAt = 0;
  let hiddenAt = 0;
  let quest = null;
  let questIndex = 0;
  let questTimer = null;
  let breatheTimer = null;
  const TIME_KEY = "kindora-seconds:" + SITE;

  let voices = [];
  try {
    voices = speechSynthesis.getVoices() || [];
    speechSynthesis.onvoiceschanged = function () {
      try { voices = speechSynthesis.getVoices() || []; } catch (error) {}
    };
  } catch (error) { voices = []; }

  function clamp(value, low, high) { return Math.max(low, Math.min(high, value)); }

  function place(x, y) {
    if (!wrap) { return; }
    const width = wrap.offsetWidth || 340;
    const height = wrap.offsetHeight || 120;
    state.x = Math.round(clamp(x, 6, Math.max(6, innerWidth - width - 6)));
    state.y = Math.round(clamp(y, 6, Math.max(6, innerHeight - height - 6)));
    wrap.style.left = state.x + "px";
    wrap.style.top = state.y + "px";
    wrap.style.right = "auto";
    wrap.style.bottom = "auto";
    wrap.classList.toggle("leftish", state.x + width / 2 < innerWidth / 2);
  }

  function remember() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      chrome.storage.local.set({ pos: { x: state.x, y: state.y } });
    }, 350);
  }

  function pickVoice() {
    if (!voices.length) {
      try { voices = speechSynthesis.getVoices() || []; } catch (error) {}
    }
    if (!voices.length) { return null; }
    const english = voices.filter(function (voice) { return /^en/i.test(voice.lang); });
    if (!english.length) { return null; }
    const named = english.find(function (voice) {
      return /samantha|serena|female|karen|moira|tessa|susan/i.test(voice.name);
    });
    return named || english.find(function (voice) { return /^en-GB/i.test(voice.lang); }) || english[0];
  }

  function speakNow(text, rate, pitch) {
    if (!state.voice || !text) { return; }
    try {
      speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(String(text));
      utterance.rate = rate || 0.98;
      utterance.pitch = pitch || 1;
      utterance.volume = 0.92;
      const voice = pickVoice();
      if (voice) { utterance.voice = voice; }
      speechSynthesis.speak(utterance);
    } catch (error) {}
  }

  function voiceLabel() { return state.voice ? "Mute voice" : "Unmute voice"; }

  // Two soft notes when a message is heavy: an alarm would be unkind, but
  // silence would pretend the line was ordinary.
  let audio = null;
  function chime() {
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      if (audio.state === "suspended") { audio.resume(); }
      const now = audio.currentTime;
      [528, 396].forEach(function (hz, index) {
        const osc = audio.createOscillator();
        const gain = audio.createGain();
        osc.type = "sine";
        osc.frequency.value = hz;
        gain.gain.setValueAtTime(0.0001, now + index * 0.22);
        gain.gain.exponentialRampToValueAtTime(0.07, now + index * 0.22 + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + index * 0.22 + 1.1);
        osc.connect(gain).connect(audio.destination);
        osc.start(now + index * 0.22);
        osc.stop(now + index * 0.22 + 1.2);
      });
    } catch (error) {}
  }

  // Every message is text, inserted as a text node, so a page cannot inject
  // markup through the chat box and the buddy cannot be made to render a link.
  function esc(text) {
    return String(text).replace(/[&<>"']/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
    });
  }

  function paint(html) {
    if (!bubble) { return; }
    clearTimeout(breatheTimer);
    breatheTimer = null;
    bubble.innerHTML = html;
    if (closeButton) { bubble.appendChild(closeButton); }
    bubble.style.animation = "none";
    void bubble.offsetWidth;
    bubble.style.animation = "";
  }

  function minutesHere() {
    const minutes = Math.floor(seconds / 60);
    if (minutes < 1) { return "Just arrived."; }
    if (minutes === 1) { return "One minute on this site."; }
    return minutes + " minutes on this site.";
  }

  function menu() {
    if (!bubble) { return; }
    mode = "menu";
    bubble.classList.remove("alert");
    const next = LINES[(lineIndex = (lineIndex + 1) % LINES.length)];
    paint(`
      <b>Kindora</b>
      <p>${next}</p>
      <div class="actions">
        <button type="button" data-act="chat" class="primary">Say something</button>
        <button type="button" data-act="breathe">Breathe</button>
        <button type="button" data-act="open">Kindora</button>
        <button type="button" data-act="voice">${voiceLabel()}</button>
        <button type="button" data-act="quiet">Another</button>
      </div>
      <p class="fine">${minutesHere()}</p>`);
    speakNow(next);
  }

  function renderChat() {
    if (!bubble) { return; }
    mode = "chat";
    const turns = chat.slice(-4).map(function (turn) {
      return '<div class="turn ' + (turn.who === "me" ? "me" : "buddy") + '">' + esc(turn.text) + "</div>";
    }).join("");
    paint(`
      <b>Kindora</b>
      <div class="thread">${turns || '<div class="turn buddy">Short answers only, I am afraid. What is on your mind?</div>'}</div>
      <form class="chat">
        <input type="text" maxlength="140" placeholder="Say something…" aria-label="Message the buddy">
        <button type="submit" class="primary">Send</button>
      </form>
      <div class="actions">
        ${lastAct === "help" ? '<button type="button" data-act="open" class="primary">Open Kindora</button>' : ""}
        ${lastAct === "breathe" ? '<button type="button" data-act="breathe">Breathe</button>' : ""}
        <button type="button" data-act="ok">I'm okay</button>
        <button type="button" data-act="quiet">Another line</button>
      </div>
      <p class="fine">These answers are short and written in advance. The buddy inside Kindora is the one that can talk properly.</p>`);
    bubble.classList.toggle("alert", lastAct === "help");
    const thread = bubble.querySelector(".thread");
    if (thread) { thread.scrollTop = thread.scrollHeight; }
    const input = bubble.querySelector(".chat input");
    if (input) { try { input.focus(); } catch (error) {} }
  }

  function renderQuest() {
    if (!bubble || !quest) { return; }
    mode = "quest";
    bubble.classList.remove("alert");
    const item = QUESTS[quest.index];
    paint(`
      <b>Kindora</b>
      <p class="quest-title">One hour on this site: ${esc(item[0])}</p>
      <p class="fine">${esc(item[1])}</p>
      <div class="quest">
        <div class="meter ${quest.started && !quest.done ? "run" : ""}">
          <i style="${quest.done ? "width:100%" : ""}"></i>
        </div>
        <div class="actions">
          ${quest.done
            ? '<button type="button" data-act="quest-done" class="primary">Carry on</button>'
            : '<button type="button" data-act="quest-start" class="primary">' +
              (quest.started ? "Keep going" : "Start 20 seconds") + "</button>"}
          <button type="button" data-act="quest-later">Not now</button>
        </div>
      </div>`);
    if (!quest.started) { speakNow(item[0] + ". " + item[1], 0.98, 1.02); }
  }

  function openQuest() {
    if (!bubble || mode === "quest") { return; }
    if (!quest || quest.done || quest.started) {
      quest = { index: (questIndex = (questIndex + 1) % QUESTS.length), started: false, done: false };
    }
    renderQuest();
  }

  function startQuest() {
    if (!quest || (quest.started && !quest.done)) { return; }
    quest.started = true;
    renderQuest();
    clearTimeout(questTimer);
    // The bar is animation, the finish is a timer: if animation is off for
    // reduced motion, the quest still completes on time.
    questTimer = setTimeout(function () {
      if (!quest) { return; }
      quest.done = true;
      renderQuest();
      countQuest();
      speakNow("Twenty seconds. That is the whole quest.", 0.98, 1.02);
    }, 20000);
  }

  function finishQuest() {
    clearTimeout(questTimer);
    seconds = 0;
    nextQuestAt = Date.now() + 20 * 60 * 1000;
    rememberTime();
    menu();
    say("Good. Back to it, properly.");
  }

  function laterQuest() {
    clearTimeout(questTimer);
    // Asking again immediately would be a nag; never asking again would make
    // the quest a decoration. Ten minutes is the middle.
    nextQuestAt = Date.now() + 10 * 60 * 1000;
    menu();
    say("Ten minutes. Then I will ask again, because that is the deal.");
  }

  const BREATHE = [["Breathe in…", 4, 1.5], ["Hold", 4, 1.5], ["Breathe out…", 6, .62]];

  function breathe() {
    if (!bubble) { return; }
    mode = "breathe";
    paint(`
      <b>Kindora</b>
      <div class="breathe">
        <div class="ring"></div>
        <p class="breathe-label">Breathe in…</p>
      </div>
      <div class="actions"><button type="button" data-act="stop-breathe">Stop</button></div>
      <p class="fine">Four in, four to hold, six out. I will keep the ring going.</p>`);
    speakNow("Breathe in for four, hold for four, out for six. I will keep the ring going.", 0.94, 1);

    const ring = bubble.querySelector(".ring");
    const label = bubble.querySelector(".breathe-label");
    let step = 0;
    function next() {
      if (!bubble) { return; }
      if (step >= BREATHE.length * 3) {
        label.textContent = "That is enough. Notice your shoulders.";
        speakNow("That is enough. Notice your shoulders.");
        breatheTimer = setTimeout(function () {
          if (mode === "breathe") { menu(); }
        }, 4200);
        return;
      }
      const phase = BREATHE[step % BREATHE.length];
      ring.style.transition = "transform " + phase[1] + "s ease-in-out";
      ring.style.transform = "scale(" + phase[2] + ")";
      label.textContent = phase[0];
      step += 1;
      breatheTimer = setTimeout(next, phase[1] * 1000);
    }
    next();
  }

  function stopBreathe() {
    clearTimeout(breatheTimer);
    breatheTimer = null;
    menu();
  }

  function say(text) {
    if (!bubble) { return; }
    const line = bubble.querySelector("p");
    if (line) { line.textContent = text; }
    speakNow(text);
  }

  function countCheckIn() {
    chrome.storage.local.get({ checkins: 0 }, function (stored) {
      chrome.storage.local.set({ checkins: (stored.checkins || 0) + 1 });
    });
    say("Noted. No streak, no score, and nobody is told.");
  }

  function rememberTime() {
    // Per tab, per site. Not storage.local: how long a tab was open is nobody's
    // business after the tab closes, and the hour quest is about this sitting.
    try { sessionStorage.setItem(TIME_KEY, String(seconds)); } catch (error) {}
  }

  function countQuest() {
    chrome.storage.local.get({ quests: 0 }, function (stored) {
      chrome.storage.local.set({ quests: (stored.quests || 0) + 1 });
    });
  }

  function reply(text) {
    const low = " " + String(text).toLowerCase().replace(/\s+/g, " ") + " ";
    for (let i = 0; i < REPLIES.length; i += 1) {
      if (REPLIES[i][0].test(low)) { return { text: REPLIES[i][1], act: REPLIES[i][2] }; }
    }
    return {
      text: "I hear you. I am a small lantern, not a counsellor, so if this is heavy, open Kindora and we will find a person together. If it is ordinary, tell me the loudest part.",
      act: "help",
    };
  }

  function activityNudge() {
    if (!bubble || (scrolls < 12 && keys < 220)) { return; }
    let line = ACTIVITY.read;
    if (scrolls >= 12) { line = ACTIVITY.scroll; }
    else if (keys >= 220) { line = ACTIVITY.type; }
    scrolls = 0;
    keys = 0;
    lastNudge = Date.now();
    const lineBox = bubble.querySelector("p");
    if (lineBox) { lineBox.textContent = line; }
    speakNow(line);
  }

  function tick() {
    if (!bubble || document.visibilityState !== "visible") { return; }
    seconds += 1;
    if (seconds % 10 === 0) { rememberTime(); }
    if (seconds >= 3600 && Date.now() >= nextQuestAt) {
      openQuest();
      return;
    }
    if (mode === "menu" && !dragging && Date.now() - lastNudge > 240000) { activityNudge(); }
  }

  // ---- drawing it, and keeping it alive ---------------------------------
  function makeClose() {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "x";
    button.textContent = "×";
    button.title = "Hide on this site";
    button.setAttribute("aria-label", "Hide the buddy on this site");
    button.addEventListener("click", function (event) {
      event.stopPropagation();
      hideHere();
    });
    return button;
  }

  function hideHere() {
    if (hiddenSites.indexOf(SITE) < 0) { hiddenSites.push(SITE); }
    chrome.storage.local.set({ hiddenSites: hiddenSites });
    speakNow("Gone from this site. The toolbar brings me back.");
    if (host) { host.remove(); }
    host = null;
    root = null;
    wrap = null;
    bubble = null;
    closeButton = null;
    mark(false);
  }

  function wireWrap() {
    wrap.addEventListener("pointerdown", function (event) {
      if (event.button !== undefined && event.button !== 0) { return; }
      if (event.target.closest("button, input, textarea, select, form, a")) { return; }
      const rect = wrap.getBoundingClientRect();
      state.x = Math.round(rect.left);
      state.y = Math.round(rect.top);
      dragging = { dx: event.clientX - rect.left, dy: event.clientY - rect.top };
      moved = false;
      try { wrap.setPointerCapture(event.pointerId); } catch (error) {}
      wrap.classList.add("dragging");
      event.preventDefault();
    });

    wrap.addEventListener("pointermove", function (event) {
      if (!dragging) { return; }
      moved = true;
      place(event.clientX - dragging.dx, event.clientY - dragging.dy);
    });

    function release(event) {
      if (!dragging) { return; }
      dragging = null;
      wrap.classList.remove("dragging");
      remember();
      try { wrap.releasePointerCapture(event.pointerId); } catch (error) {}
    }
    wrap.addEventListener("pointerup", release);
    wrap.addEventListener("pointercancel", release);

    wrap.addEventListener("click", function (event) {
      const action = event.target.closest("[data-act]");
      if (action) {
        const kind = action.dataset.act;
        if (kind === "breathe") { breathe(); }
        else if (kind === "stop-breathe") { stopBreathe(); }
        else if (kind === "ok") { countCheckIn(); }
        else if (kind === "chat") { renderChat(); }
        else if (kind === "quest-start") { startQuest(); }
        else if (kind === "quest-done") { finishQuest(); }
        else if (kind === "quest-later") { laterQuest(); }
        else if (kind === "open") { window.open("http://localhost:8501/", "_blank", "noopener"); }
        else if (kind === "voice") {
          state.voice = !state.voice;
          chrome.storage.local.set({ voice: state.voice });
          action.textContent = voiceLabel();
          if (state.voice) { speakNow("There. I can read my lines aloud now."); }
          else { try { speechSynthesis.cancel(); } catch (error) {} }
        }
        else if (kind === "quiet") { menu(); }
        return;
      }
      // A click in the message box is someone about to type, not a request for
      // a new line: answering it would replace the box under their cursor.
      if (event.target.closest(".chat")) { return; }
      // Something they are reading is not a button either.
      if (event.target.closest(".thread") || event.target.closest(".bubble")) { return; }
      if (moved) { moved = false; return; }
      menu();
    });

    wrap.addEventListener("submit", function (event) {
      const form = event.target.closest(".chat");
      if (!form) { return; }
      event.preventDefault();
      const input = form.querySelector("input");
      const text = String((input && input.value) || "").trim();
      if (!text) { return; }
      chat.push({ who: "me", text: text });
      const answer = reply(text);
      lastAct = answer.act || "";
      chat.push({ who: "buddy", text: answer.text });
      renderChat();
      speakNow(answer.text);
      if (lastAct === "help") { chime(); }
    });
  }

  function wirePage() {
    if (window.__kindoraBuddyPageWired) { return; }
    window.__kindoraBuddyPageWired = true;
    lastNudge = Date.now();

    // Two numberless counters. Scrolling is a sign of a page going nowhere;
    // typing is a sign of work with no pause in it. Neither says what was read.
    addEventListener("scroll", function () { scrolls += 1; }, { passive: true, capture: true });
    addEventListener("keydown", function () { keys += 1; }, { passive: true });

    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden") {
        hiddenAt = Date.now();
        rememberTime();
        return;
      }
      if (hiddenAt && Date.now() - hiddenAt > 300000 && mode === "menu" && bubble) {
        const lineBox = bubble.querySelector("p");
        if (lineBox) { lineBox.textContent = ACTIVITY.back; }
        speakNow(ACTIVITY.back);
        lastNudge = Date.now();
        scrolls = 0;
        keys = 0;
      }
      hiddenAt = 0;
    });

    // The clock that makes the hour meaningful. It only counts seconds the tab
    // is actually in front of the person, and a reload in the same tab resumes
    // from where it was rather than starting the hour again.
    try {
      const saved = parseInt(sessionStorage.getItem(TIME_KEY) || "0", 10);
      if (saved > 0) { seconds = saved; }
    } catch (error) {}
    setInterval(tick, 1000);

    // A resized window should not leave the buddy half off the screen.
    addEventListener("resize", function () {
      if (state.x !== null) { place(state.x, state.y); }
    });

    // A slow, non-repeating nudge: at most one new line every few minutes, and
    // only while the tab is visible. A companion that talks constantly is a
    // notification, not a companion.
    setInterval(function () {
      if (document.visibilityState !== "visible" || dragging || mode !== "menu" || !bubble) { return; }
      lineIndex = (lineIndex + 1) % LINES.length;
      const lineBox = bubble.querySelector("p");
      if (lineBox) { lineBox.textContent = LINES[lineIndex]; }
    }, 240000);
  }

  function build() {
    if (host) { return; }
    host = document.createElement("kindora-buddy");
    host.id = HOST_ID;
    // A zero-size fixed host keeps the page's layout untouched; the visible
    // piece is fixed too, so nothing on the site can push it around.
    host.style.cssText =
      "all:initial;position:fixed;left:0;top:0;width:0;height:0;overflow:visible;z-index:2147483647";
    root = host.attachShadow({ mode: "closed" });
    const style = document.createElement("style");
    style.textContent = STYLE;
    root.appendChild(style);

    wrap = document.createElement("div");
    wrap.className = "wrap";
    wrap.innerHTML =
      '<div class="body" title="Kindora">' + BUDDY_SVG + "</div>" +
      '<div class="bubble" role="status" aria-live="polite"></div>';
    root.appendChild(wrap);
    bubble = wrap.querySelector(".bubble");
    closeButton = makeClose();
    (document.body || document.documentElement).appendChild(host);

    // Put it back where it was, or leave it in the corner on a first visit.
    if (state.x !== null && state.y !== null) {
      wrap.style.left = state.x + "px";
      wrap.style.top = state.y + "px";
      wrap.style.right = "auto";
      wrap.style.bottom = "auto";
      place(state.x, state.y);
    }
    wireWrap();
    wirePage();
    menu();
  }

  function sync() {
    if (enabled && hiddenSites.indexOf(SITE) < 0) {
      build();
      mark(true);
    } else {
      if (host) { host.remove(); }
      host = null;
      root = null;
      wrap = null;
      bubble = null;
      closeButton = null;
      mark(false);
    }
  }

  chrome.storage.local.get(
    { enabled: true, voice: true, hiddenSites: [], pos: null },
    function (stored) {
      enabled = stored.enabled !== false;
      state.voice = stored.voice !== false;
      hiddenSites = Array.isArray(stored.hiddenSites) ? stored.hiddenSites : [];
      if (stored.pos && typeof stored.pos.x === "number" && typeof stored.pos.y === "number") {
        state.x = stored.pos.x;
        state.y = stored.pos.y;
      }
      sync();
    }
  );

  // The popup writes these, and every open tab reacts without a reload.
  chrome.storage.onChanged.addListener(function (changes, area) {
    if (area !== "local") { return; }
    if (changes.enabled) {
      enabled = changes.enabled.newValue !== false;
      sync();
    }
    if (changes.hiddenSites) {
      hiddenSites = Array.isArray(changes.hiddenSites.newValue) ? changes.hiddenSites.newValue : [];
      sync();
    }
    if (changes.voice) {
      state.voice = changes.voice.newValue !== false;
      if (!state.voice) { try { speechSynthesis.cancel(); } catch (error) {} }
      const button = bubble && bubble.querySelector('[data-act="voice"]');
      if (button) { button.textContent = voiceLabel(); }
    }
  });

  addEventListener("pagehide", function () { rememberTime(); });
})();
