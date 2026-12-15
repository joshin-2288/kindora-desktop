/* The toolbar popup: three switches, two counters, one way back to the app. */
(function () {
  "use strict";

  var enabled = document.getElementById("enabled");
  var voice = document.getElementById("voice");
  var checkins = document.getElementById("checkins");
  var quests = document.getElementById("quests");
  var stats = document.getElementById("stats");
  var open = document.getElementById("open");
  var again = document.getElementById("again");

  var KINDORA_URL = "http://localhost:8501/";
  var site = "";

  chrome.storage.local.get(
    { enabled: true, voice: true, checkins: 0, quests: 0, hiddenSites: [] },
    function (stored) {
      enabled.checked = stored.enabled !== false;
      voice.checked = stored.voice !== false;
      var done = typeof stored.quests === "number" ? stored.quests : 0;
      var noted = typeof stored.checkins === "number" ? stored.checkins : 0;
      checkins.textContent = String(noted);
      quests.textContent = String(done);
      if (noted > 0 || done > 0) { stats.hidden = false; }
      var hidden = Array.isArray(stored.hiddenSites) ? stored.hiddenSites : [];
      offerAgain(hidden);
    }
  );

  function offerAgain(hidden) {
    if (!site) { return; }
    again.hidden = hidden.indexOf(site) < 0;
  }

  function save(key, value) {
    var patch = {};
    patch[key] = value;
    chrome.storage.local.set(patch);
  }

  enabled.addEventListener("change", function () {
    save("enabled", enabled.checked);
  });

  voice.addEventListener("change", function () {
    save("voice", voice.checked);
  });

  // activeTab is granted when this popup opens, so the hostname is available
  // only for the page the person was already looking at. No tabs are listed
  // and no other URL is read.
  chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
    var tab = tabs && tabs[0];
    if (!tab || !tab.url || !/^https?:/i.test(tab.url)) { return; }
    try { site = new URL(tab.url).hostname; } catch (error) { return; }
    chrome.storage.local.get({ hiddenSites: [] }, function (stored) {
      offerAgain(Array.isArray(stored.hiddenSites) ? stored.hiddenSites : []);
    });
  });

  again.addEventListener("click", function () {
    if (!site) { return; }
    chrome.storage.local.get({ hiddenSites: [] }, function (stored) {
      var hidden = Array.isArray(stored.hiddenSites) ? stored.hiddenSites : [];
      var next = hidden.filter(function (host) { return host !== site; });
      chrome.storage.local.set({ hiddenSites: next }, function () {
        again.hidden = true;
      });
    });
  });

  open.addEventListener("click", function (event) {
    event.preventDefault();
    chrome.tabs.create({ url: KINDORA_URL });
  });

  if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.onChanged) {
    chrome.storage.onChanged.addListener(function (changes, area) {
      if (area !== "local") { return; }
      if (changes.enabled) { enabled.checked = changes.enabled.newValue !== false; }
      if (changes.voice) { voice.checked = changes.voice.newValue !== false; }
    });
  }
})();
