// Robot chat: shows everything the robot says as chat bubbles, in the language it was spoken
// (Twi, Ewe, Ga, ...) with the English it came from underneath. Typing in the box makes the robot say it.
// Self-contained: needs only the #chat* elements in the page and the /api/say + /api/speech/said routes.
(() => {
  const $ = (s) => document.querySelector(s);
  const log = $("#chatLog");
  if (!log) return;
  let seq = 0;

  function bubble(who, main, gloss, meta) {
    $(".chat-empty")?.remove();
    const row = document.createElement("div");
    row.className = "chat-row " + who;
    if (who === "robot") {
      const av = document.createElement("span");
      av.className = "chat-avatar";
      av.textContent = "🤖";
      av.setAttribute("aria-hidden", "true");
      row.appendChild(av);
    }
    const b = document.createElement("div");
    b.className = "chat-bubble";
    const m = document.createElement("div");
    m.className = "chat-main";
    m.textContent = main;
    b.appendChild(m);
    if (gloss) {
      const g = document.createElement("div");
      g.className = "chat-gloss";
      g.textContent = gloss;
      b.appendChild(g);
    }
    if (meta) {
      const t = document.createElement("div");
      t.className = "chat-meta";
      t.textContent = meta;
      b.appendChild(t);
    }
    row.appendChild(b);
    const atBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
    log.appendChild(row);
    while (log.children.length > 200) log.firstElementChild.remove();
    if (atBottom || who === "user") log.scrollTop = log.scrollHeight;
  }

  function robotLine(e) {
    const translated = e.lang !== "en" && e.spoken && e.spoken.trim().toLowerCase() !== e.text.trim().toLowerCase();
    const meta = `${e.lang_name} · ${e.t}` + (e.voice === false ? " · not spoken aloud (see Console)" : "");
    bubble("robot", e.spoken || e.text, translated ? "English: " + e.text : "", meta);
  }

  async function poll() {
    try {
      const r = await fetch("/api/speech/said?since=" + seq);
      if (r.ok) for (const e of await r.json()) { robotLine(e); seq = e.n; }
    } catch (err) { /* server restarting: try again next tick */ }
    setTimeout(poll, 800);
  }

  function showLanguage() {
    const sel = $("#spLang");
    const name = sel && sel.selectedIndex >= 0 ? sel.options[sel.selectedIndex].text.replace(/\s*\(.*\)$/, "") : "";
    $("#chatLang").textContent = name ? "speaking " + name : "";
  }
  $("#spLang")?.addEventListener("change", showLanguage);
  setInterval(showLanguage, 2000);   // the language list is filled in after the page loads

  $("#chatForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const box = $("#chatText");
    const text = box.value.trim();
    if (!text) return;
    box.value = "";
    bubble("user", text, "", "you");
    const before = seq;
    try {
      const r = await fetch("/api/say", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
      const j = await r.json();
      if (!j.spoken) {
        // Not spoken. If the words were still logged (voice missing), the robot bubble says so; otherwise explain.
        const shown = await fetch("/api/speech/said?since=" + before).then((x) => x.json()).catch(() => []);
        if (!shown.length) bubble("system", "Nothing was said. Check that speech is enabled in the Speech panel.", "", "");
      }
    } catch (err) {
      bubble("system", "Could not reach the Studio server.", "", "");
    }
  });

  $("#chatClear").addEventListener("click", (ev) => {
    ev.preventDefault();            // the button sits in the <summary>: don't fold the panel
    ev.stopPropagation();
    log.replaceChildren();
  });

  poll();
})();
