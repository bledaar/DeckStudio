/* Deck Studio: de interface.
 * Praat met Python via window.pywebview.api.<functie>(). */

const DISPLAY_TYPES = ["now_playing", "clock", "weather", "pc_stats", "temps", "todo", "custom", "calendar"];   // tegels die iets tonen

const S = {
  calBy: {}, calAt: {},
  widgets: {}, lastWeather: 0, customList: [], custom: {}, customAt: {}, weatherBy: {}, weatherAt: {},
  galleryOpen: false, lastTab: null, focusTodo: false,
  cfg: null, assets: {}, actionTypes: {}, knobTypes: {}, toggles: {}, features: {},
  pageId: null, selected: null, mode: "edit", np: {}, devices: { outputs: [], apps: [] },
  clipboard: null, knobAngle: [0, 0], frozen: false,
};

const QUICK_EMOJI = ["🎙️","🔇","🎧","🙉","🎵","⏯️","⏭️","⏮️","🔊","🔉","🎮","📺","🎬","💬","📷","⭐","🔥","😂","👏","💀","🚀","❤️","✅","❌"];
const MEDIA_KEYS = { play_pause: "Afspelen / pauze", next: "Volgend nummer", prev: "Vorig nummer", stop: "Stoppen",
  volume_up: "Volume omhoog", volume_down: "Volume omlaag", volume_mute: "Geluid aan/uit" };
const KNOB_PRESS = {
  "none": "Niets", "media:play_pause": "Afspelen / pauze", "media:next": "Volgend nummer",
  "media:volume_mute": "Windows-geluid aan/uit", "app_mute": "Dit programma muten",
  "discord_mute": "Discord: mute", "discord_deafen": "Discord: deafen", "stop_sounds": "Alle geluiden stoppen",
};

/* ------------------------------------------------------------------ helpers */
const $ = (sel) => document.querySelector(sel);

function el(tag, attrs = {}, ...children) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(n.style, v);
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k === "html") n.innerHTML = v;
    else if (v === true) n.setAttribute(k, "");
    else n.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    n.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return n;
}

/* Zoals parent.append(), maar slaat null/undefined/false over (anders verschijnt er letterlijk "null") */
function add(parent, ...kids) {
  parent.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false));
}

function toast(msg, kind = "") {
  const t = el("div", { class: `toast ${kind}` }, msg);
  $("#toasts").append(t);
  setTimeout(() => t.remove(), kind === "error" ? 5000 : 2600);
}

async function api(name, ...args) {
  const r = await window.pywebview.api[name](...args);
  if (!r || !r.ok) {
    const msg = (r && r.error) || "Er ging iets mis";
    toast(msg, "error");
    throw new Error(msg);
  }
  return r.data;
}

let saveTimer = null;
function saveSoon() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => api("save_config", S.cfg).then(handleStale).catch(() => {}), 350);
}

/* De instellingen zijn elders aangepast (ander venster/script): laad die versie,
   in plaats van ze te overschrijven met wat dit venster nog in zijn geheugen had. */
function handleStale(r) {
  if (r && r.stale) reloadState("Je instellingen waren ergens anders aangepast, ik heb de nieuwste versie geladen");
}

async function reloadState(message) {
  const st = await api("get_state");
  const keepPage = S.pageId;
  S.cfg = st.config; S.assets = st.assets; S.toggles = st.toggles;
  S.pageId = S.cfg.pages.some((p) => p.id === keepPage) ? keepPage : S.cfg.pages[0].id;
  if (S.selected !== null && S.selected >= gridSize()) S.selected = null;
  applyTheme(); renderAll();
  if (message) toast(message);
}

setInterval(async () => {
  if (!S.cfg || !window.pywebview) return;
  try {
    const r = await window.pywebview.api.config_changed();
    if (r.ok && r.data) reloadState("Nieuwste instellingen geladen");
  } catch {}
}, 3000);

const settings = () => S.cfg.settings;
const page = () => S.cfg.pages.find((p) => p.id === S.pageId) || S.cfg.pages[0];
const gridSize = () => settings().cols * settings().rows;
const clone = (o) => JSON.parse(JSON.stringify(o));

function emptyButton() {
  return { label: "", show_label: true, span: 1, rows: 1, icon: null, bg: "#1f2335", fg: "#ffffff",
    action: { type: "none" }, toggle: { enabled: false, label: "", icon: null, bg: "#c0392b" } };
}

/* Elke nieuwe pagina krijgt de vaste tegels: banner (3 breed) + vorige/pauze/volgende
   bovenaan, en de klok (2 breed) rechtsonder. Bij een kleiner raster past het zich aan. */
function pageTemplate() {
  const { cols, rows } = settings();
  const btns = Array.from({ length: gridSize() }, emptyButton);
  const media = (label, emoji, key) => Object.assign(emptyButton(), {
    label, icon: { kind: "emoji", value: emoji }, bg: "#2b2f45", action: { type: "media", key } });
  if (cols >= 6) {
    btns[0] = Object.assign(emptyButton(), { span: 3, show_label: false, bg: "#121212",
      action: { type: "now_playing", press: { type: "none" } } });
    btns[cols - 3] = media("Vorige", "⏮️", "prev");
    btns[cols - 2] = media("Pauze", "⏯️", "play_pause");
    btns[cols - 1] = media("Volgende", "⏭️", "next");
  }
  if (cols >= 2 && rows >= 2) {
    btns[gridSize() - 2] = Object.assign(emptyButton(), { span: 2, show_label: false, bg: "#1a1d2b",
      action: { type: "clock", press: { type: "none" } } });
  }
  return btns;
}

/* Twee kleuren mengen: mixHex('#ff0000', '#000000', 0.3) = 30% richting zwart */
function mixHex(a, b, t) {
  const p = (h) => { h = (h || "#000000").replace("#", ""); if (h.length === 3) h = h.split("").map((c) => c + c).join(""); const n = parseInt(h, 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
  const [x, y] = [p(a), p(b)];
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("");
}

function gradientCss(colors, angle = 135) {
  return colors.length > 1 ? `linear-gradient(${angle}deg, ${colors.join(", ")})` : colors[0];
}

function hexToRgba(hex, a) {
  const h = (hex || "#000000").replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}

/* Eigen invoervenster (werkt altijd, ook waar prompt() geblokkeerd is) */
function ask(title, value = "", { confirmOnly = false, okText = "OK", danger = false } = {}) {
  return new Promise((resolve) => {
    const input = confirmOnly ? null : el("input", { type: "text", value });
    const close = (v) => { wrap.remove(); resolve(v); };
    const wrap = el("div", { class: "modal" },
      el("div", { class: "modal-box", style: { width: "420px" } },
        el("div", { class: "modal-head" }, el("h2", {}, title)),
        el("div", { class: "modal-body" },
          input,
          el("div", { class: "panel-actions", style: { justifyContent: "flex-end" } },
            el("button", { class: "ghost", onclick: () => close(null) }, "Annuleren"),
            el("button", { class: danger ? "danger ghost" : "", onclick: () => close(confirmOnly ? true : input.value.trim()) }, okText)))));
    document.body.append(wrap);
    if (input) {
      input.focus(); input.select();
      input.addEventListener("keydown", (e) => { if (e.key === "Enter") close(input.value.trim()); if (e.key === "Escape") close(null); });
    }
  });
}

/* Sneltoets opnemen in een tekstveld */
function keyName(e) {
  const c = e.code;
  if (/^Key[A-Z]$/.test(c)) return c.slice(3).toLowerCase();
  if (/^Digit\d$/.test(c)) return c.slice(5);
  if (/^F\d{1,2}$/.test(c)) return c.toLowerCase();
  if (/^Numpad\d$/.test(c)) return "num" + c.slice(6);
  const map = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", Space: "space",
    Enter: "enter", Escape: "esc", Tab: "tab", Backspace: "backspace", Delete: "delete", Insert: "insert",
    Home: "home", End: "end", PageUp: "pageup", PageDown: "pagedown", Minus: "minus", Equal: "plus",
    Comma: "comma", Period: "period", PrintScreen: "printscreen", Pause: "pause" };
  return map[c] || null;
}

function hotkeyInput(value, onChange) {
  const input = el("input", { type: "text", value: value || "", placeholder: "bv. ctrl+shift+f13" });
  input.addEventListener("change", () => onChange(input.value.trim().toLowerCase()));
  let recording = false;
  const rec = el("button", { class: "ghost small shrink", title: "Druk de toetsen in die je wilt gebruiken" }, "⏺ Opnemen");
  rec.addEventListener("click", () => {
    recording = !recording;
    rec.textContent = recording ? "… druk toetsen" : "⏺ Opnemen";
    if (recording) input.focus();
  });
  input.addEventListener("keydown", (e) => {
    if (!recording) return;
    e.preventDefault();
    const k = keyName(e);
    if (!k) return; // alleen een modifier ingedrukt: wachten
    const combo = [e.ctrlKey && "ctrl", e.shiftKey && "shift", e.altKey && "alt", e.metaKey && "win", k].filter(Boolean).join("+");
    input.value = combo; recording = false; rec.textContent = "⏺ Opnemen";
    onChange(combo);
  });
  return el("div", { class: "row" }, input, rec);
}

/* ------------------------------------------------------------------ opstarten */
window.addEventListener("pywebviewready", init);

async function init() {
  const st = await api("get_state");
  S.cfg = st.config; S.assets = st.assets; S.actionTypes = st.action_types; S.knobTypes = st.knob_types;
  S.toggles = st.toggles; S.features = st.features; S.frozen = st.frozen;
  S.pageId = S.cfg.pages[0].id;
  try {
    const saved = localStorage.getItem("deckstudio.page");
    if (saved && S.cfg.pages.some((p) => p.id === saved)) S.pageId = saved;
  } catch {}
  bindStatic();
  renderAll();
  refreshDevices();
  refreshApps();
  refreshLibrary();
  refreshCustomWidgets();
  setInterval(pollNowPlaying, 2000);
  pollNowPlaying();
  setInterval(pollWidgets, 2000);
  pollWidgets();
  applyTheme();
}

async function refreshDevices() {
  try { S.devices = await api("list_devices"); } catch { /* melding is al getoond */ }
}

function bindStatic() {
  $("#modeEdit").onclick = () => setMode("edit");
  $("#modeTest").onclick = () => setMode("test");
  $("#addPage").onclick = () => openPageDialog();
  $("#savePagePreset").onclick = async () => {
    const name = await ask("Naam voor deze pagina-preset", page().name);
    if (!name) return;
    S.library = await api("library_add", "pages", { name, page: { name: page().name, buttons: clone(page().buttons) } });
    toast(`💾 '${name}' opgeslagen. Je vindt hem bij '+ Pagina'.`, "ok");
  };
  $("#addSounds").onclick = () => addSounds();
  // Geluidsbestanden uit de Verkenner op het deck slepen
  const stage = document.querySelector(".stage");
  stage.addEventListener("dragover", (e) => {
    if ([...e.dataTransfer.items].some((it) => it.kind === "file")) { e.preventDefault(); stage.classList.add("file-over"); }
  });
  stage.addEventListener("dragleave", (e) => { if (!stage.contains(e.relatedTarget)) stage.classList.remove("file-over"); });
  stage.addEventListener("drop", async (e) => {
    const files = [...e.dataTransfer.files].filter((f) => /\.(wav|mp3|ogg|flac)$/i.test(f.name));
    stage.classList.remove("file-over");
    if (!e.dataTransfer.files.length) return;   // gewoon een knop die versleept wordt
    e.preventDefault();
    if (!files.length) return toast("Alleen .wav, .mp3, .ogg of .flac", "error");
    toast(`${files.length} geluid(en) toevoegen…`);
    const list = [];
    for (const f of files) {
      const b64 = await new Promise((res) => { const r = new FileReader(); r.onload = () => res(r.result.split(",")[1]); r.readAsDataURL(f); });
      list.push(await api("import_sound_data", f.name, b64));
    }
    addSounds(list);
  });
  $("#renamePage").onclick = async () => {
    const name = await ask("Pagina hernoemen", page().name);
    if (name) { page().name = name; saveSoon(); renderPages(); }
  };
  $("#deletePage").onclick = async () => {
    if (S.cfg.pages.length < 2) return toast("Je hebt minstens één pagina nodig", "error");
    if (!(await ask(`Pagina "${page().name}" verwijderen?`, "", { confirmOnly: true, okText: "Verwijderen", danger: true }))) return;
    S.cfg.pages = S.cfg.pages.filter((p) => p.id !== S.pageId);
    S.pageId = S.cfg.pages[0].id; S.selected = null; saveSoon(); renderAll();
  };
  $("#openSettings").onclick = () => openSettings(lastSettingsTab());
  $("#openGallery").onclick = () => toggleGallery();
  // klik naast het deck = niets geselecteerd = widget-galerij tonen
  document.querySelector(".stage").addEventListener("click", (e) => {
    if (S.mode === "edit" && S.selected !== null && !e.target.closest(".key, .knob, button, .device")) {
      S.selected = null; renderScreen(); renderEditor();
    }
  });
  $("#settingsModal").addEventListener("click", (e) => {
    if (e.target.id === "settingsModal" || e.target.closest("[data-close]")) closeSettings();
  });
  document.querySelectorAll("#settingsTabs button").forEach((b) => (b.onclick = () => openSettings(b.dataset.tab)));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("#settingsModal").hidden) closeSettings();
  });
}

function setMode(m) {
  S.mode = m;
  $("#modeEdit").classList.toggle("active", m === "edit");
  $("#modeTest").classList.toggle("active", m === "test");
  $("#stageHint").textContent = m === "edit"
    ? "Klik op een knop om hem aan te passen. Sleep knoppen om ze te verplaatsen."
    : "Testmodus: knoppen doen nu echt iets. Scroll op een draaiknop om te draaien, klik om in te drukken.";
  if (m === "test") S.selected = null;
  renderScreen(); renderEditor();
}

/* ------------------------------------------------------------------ tekenen */
function renderAll() { renderPages(); renderScreen(); renderKnobs(); renderEditor(); }

function renderPages() {
  try { localStorage.setItem("deckstudio.page", S.pageId); } catch {}   // na een live update op dezelfde pagina blijven
  const nav = $("#pages"); nav.innerHTML = "";
  for (const p of S.cfg.pages) {
    nav.append(el("button", { class: p.id === S.pageId ? "active" : "",
      onclick: () => { S.pageId = p.id; S.selected = null; renderAll(); } }, p.name));
  }
}

function iconNode(icon) {
  if (!icon) return null;
  if (icon.kind === "emoji") return el("span", { class: "emoji" }, icon.value);
  if (icon.kind === "image" && S.assets[icon.asset]) return el("img", { src: S.assets[icon.asset], alt: "" });
  return null;
}

function renderScreen() {
  const s = settings();
  const [w, h] = s.screen.split("x").map(Number);
  const screen = $("#screen");
  screen.style.setProperty("--ratio", `${w} / ${h}`);
  screen.style.setProperty("--cols", s.cols);
  screen.style.setProperty("--rows", s.rows);
  // hoekradius schalen met de grootte van het scherm in de app
  const scale = (screen.clientWidth || 800) / w;
  screen.style.setProperty("--key-radius", `${Math.round(s.corner_radius * scale)}px`);

  const bg = $("#screenBg");
  const url = s.background && S.assets[s.background];
  const dg = s.deck_gradient;
  bg.style.backgroundImage = url
    ? `linear-gradient(rgba(0,0,0,${s.background_dim}), rgba(0,0,0,${s.background_dim})), url("${url}")`
    : dg && dg.colors?.length ? gradientCss(dg.colors, dg.angle)
    : "linear-gradient(135deg, #141726, #0b0c14)";

  const grid = $("#grid"); grid.innerHTML = "";
  const btns = page().buttons;
  for (const p of layout().places) {
    const node = keyNode(btns[p.i], p.i, p.cs, p.rs);
    node.style.gridColumn = `${p.c + 1} / span ${p.cs}`;
    node.style.gridRow = `${p.r + 1} / span ${p.rs}`;
    node.style.setProperty("--rs", p.rs);
    grid.append(node);
  }
  tick();
  fitLabels();
  updateLiveInPlace();
}

/* Waar komt elke knop op het raster, en hoe groot (breed x hoog)?
   Een tegel van 2x2 bedekt de vakjes rechts en eronder; die worden niet getekend. */
function layout() {
  const { cols, rows } = settings();
  const btns = page().buttons;
  const occ = new Array(cols * rows).fill(-1);
  const places = [];
  for (let i = 0; i < cols * rows; i++) {
    if (occ[i] !== -1) continue;
    const r = Math.floor(i / cols), c = i % cols, b = btns[i];
    // een lege knop is altijd 1 vakje (anders houdt hij onzichtbaar plek bezet)
    const empty = b.action.type === "none" && !b.label && !b.icon;
    let cs = empty ? 1 : Math.max(1, Math.min(b.span || 1, cols - c));
    let rs = empty ? 1 : Math.max(1, Math.min(b.rows || 1, rows - r));
    const free = (w, h) => {
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (occ[(r + y) * cols + c + x] !== -1) return false;
      return true;
    };
    while (rs > 1 && !free(cs, rs)) rs--;   // past niet? dan kleiner maken
    while (cs > 1 && !free(cs, rs)) cs--;
    for (let y = 0; y < rs; y++) for (let x = 0; x < cs; x++) occ[(r + y) * cols + c + x] = i;
    places.push({ i, r, c, cs, rs });
  }
  return { places, occ };
}

/* Maakt de tekst op een knop kleiner tot hij er helemaal op past (max. 2 regels, min. 55%). */
function fitLabels() {
  document.querySelectorAll("#grid .key .label").forEach((lbl) => {
    lbl.style.fontSize = "";
    const key = lbl.closest(".key");
    key.classList.remove("long-label");
    const fits = () => lbl.scrollWidth <= lbl.clientWidth + 1 && lbl.scrollHeight <= lbl.clientHeight + 1;
    if (fits()) return;
    key.classList.add("long-label");          // icoon iets kleiner, dan heeft de tekst meer plek
    let size = parseFloat(getComputedStyle(lbl).fontSize);
    const min = size * 0.55;
    while (!fits() && size > min) {
      size -= 0.5;
      lbl.style.fontSize = `${size}px`;
    }
  });
}

/* Hoe breed een knop echt getekend wordt */
function spanOf(b, i) {
  const p = layout().places.find((x) => x.i === i);
  return p ? p.cs : 1;
}

/* ------------------------------------------------------------------ klok + voortgangsbalk (elke seconde) */
const DAYS = ["zondag", "maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag"];
const MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"];
const pad = (n) => String(n).padStart(2, "0");
const fmtTime = (sec) => `${Math.floor(sec / 60)}:${pad(Math.floor(sec % 60))}`;

function tick() {
  const now = new Date();
  document.querySelectorAll(".clock-time").forEach((e) => (e.textContent = `${pad(now.getHours())}:${pad(now.getMinutes())}`));
  document.querySelectorAll(".clock-sec").forEach((e) => (e.textContent = pad(now.getSeconds())));
  document.querySelectorAll(".clock-date").forEach((e) => (e.textContent = `${DAYS[now.getDay()]} ${now.getDate()} ${MONTHS[now.getMonth()]}`));
  const np = S.np || {};
  if (np.duration) {
    let pos = np.position || 0;
    if (np.playing && np.measured_at) pos += Date.now() / 1000 - np.measured_at;
    pos = Math.min(pos, np.duration);
    document.querySelectorAll(".np-bar-fill").forEach((e) => (e.style.width = `${(pos / np.duration) * 100}%`));
    document.querySelectorAll(".np-time").forEach((e) => (e.textContent = `${fmtTime(pos)} / ${fmtTime(np.duration)}`));
  }
}
setInterval(tick, 1000);

function keyNode(b, i, span = 1, rowsSpan = 1) {
  const s = settings();
  const on = b.toggle?.enabled && S.toggles[`${S.pageId}:${i}`];
  const label = on && b.toggle.label ? b.toggle.label : b.label;
  const icon = on && b.toggle.icon ? b.toggle.icon : b.icon;
  const color = on ? b.toggle.bg : b.bg;
  const isEmpty = b.action.type === "none" && !b.label && !b.icon;

  const node = el("div", { class: "key", "data-i": i, draggable: S.mode === "edit" ? "true" : null,
    title: label || null, style: { color: b.fg } });
  if (S.selected === i) node.classList.add("selected");
  if (isEmpty) node.classList.add("empty");
  // effen kleur, of een kleurverloop als de knop een tweede kleur heeft (bg2)
  const fill = isEmpty ? "transparent" : (!on && b.bg2)
    ? `linear-gradient(135deg, ${hexToRgba(color, s.button_opacity)}, ${hexToRgba(b.bg2, s.button_opacity)})`
    : hexToRgba(color, s.button_opacity);
  node.append(el("div", { class: "key-fill", style: { background: fill } }));

  if (b.action.type === "now_playing" && rowsSpan >= 2) {
    // Grote albumhoes: de hoes vult de tegel, titel en artiest onderaan
    const np = S.np || {};
    node.classList.add("cover");
    node.append(np.art ? el("div", { class: "art", style: { backgroundImage: `url("${np.art}")` } }) : el("div", { class: "cover-empty" }, "🎵"),
      el("div", { class: "cover-text" },
        el("b", {}, np.title || "Niets aan het spelen"),
        el("span", {}, [np.artist, np.app_name].filter(Boolean).join(" · ")),
        np.duration ? el("div", { class: "np-bar" }, el("div", { class: "np-bar-fill" })) : null));
  } else if (b.action.type === "now_playing" && span >= 2) {
    // Brede banner: hoes links, titel/artiest/app rechts, voortgangsbalk onderaan
    const np = S.np || {};
    node.classList.add("banner");
    if (np.art) node.append(el("div", { class: "banner-blur", style: { backgroundImage: `url("${np.art}")` } }));
    node.append(el("div", { class: "banner-art", style: np.art ? { backgroundImage: `url("${np.art}")` } : {} }, np.art ? null : "🎵"));
    node.append(el("div", { class: "banner-text" },
      el("div", { class: "banner-app" }, np.title ? `${np.playing ? "▶" : "⏸"}  ${np.app_name || ""}` : ""),
      el("div", { class: "banner-title" }, np.title || (S.features.now_playing ? "Niets aan het spelen" : "Niet beschikbaar")),
      el("div", { class: "banner-artist" }, np.artist || ""),
      np.duration ? el("div", { class: "np-progress" },
        el("div", { class: "np-bar" }, el("div", { class: "np-bar-fill" })),
        el("span", { class: "np-time" })) : null));
  } else if (b.action.type === "now_playing") {
    const np = S.np || {};
    if (np.art) node.append(el("div", { class: "art", style: { backgroundImage: `url("${np.art}")` } }));
    else node.append(el("div", { class: "icon" }, el("span", { class: "emoji" }, "🎵")));
    node.append(el("div", { class: "np-text" },
      el("b", {}, np.title || (S.features.now_playing ? "Niets aan het spelen" : "Niet beschikbaar")),
      el("span", {}, np.artist || "")));
  } else if (b.action.type === "clock") {
    node.classList.add("clock");
    node.append(el("div", { class: "clock-main" }, el("span", { class: "clock-time" }), el("span", { class: "clock-sec" })),
      el("div", { class: "clock-date" }));
  } else if (b.action.type === "weather") {
    node.classList.add("widget", span >= 2 ? "wide" : "small");
    const key = weatherKey(b);
    const w = key ? S.weatherBy[key] : { error: "📍 Klik hier om een plaats te kiezen" };
    if (!w || w.error) {
      node.append(el("div", { class: "w-icon" }, "🌡️"), el("div", { class: "w-sub" }, w ? w.error : "Weer laden…"));
    } else if (span >= 2) {
      node.append(
        el("div", { class: "w-icon" }, w.icon),
        el("div", { class: "w-col" },
          el("div", { class: "w-temp" }, `${w.temp}°`),
          el("div", { class: "w-sub" }, w.desc),
          el("div", { class: "w-sub dim" }, `${w.place} · ↓${w.min}° ↑${w.max}°${w.rain != null ? ` · 💧${w.rain}%` : ""}`)));
    } else {
      node.append(el("div", { class: "w-row" }, el("span", { class: "w-icon" }, w.icon), el("span", { class: "w-temp" }, `${w.temp}°`)),
        el("div", { class: "w-sub dim" }, w.place));
    }
  } else if (b.action.type === "pc_stats") {
    node.classList.add("widget", "pc");
    const p = S.widgets.pc || {};
    const rows = [statBar("CPU", "cpu"), p.has_nvidia === false ? null : statBar("GPU", "gpu"), statBar("RAM", "ram")];
    add(node, rows);
  } else if (b.action.type === "temps") {
    node.classList.add("widget", "temps");
    add(node, el("div", { class: "temp-row" }, tempGauge("CPU", "cpu_temp"), tempGauge("GPU", "gpu_temp")),
      span >= 2 || rowsSpan >= 2 ? el("div", { class: "w-sub dim temp-hint", "data-k": "temp_hint" }) : null);
  } else if (b.action.type === "todo") {
    node.classList.add("widget", "todo");
    const items = b.action.items || [];
    const open = items.filter((x) => !x.done).length;
    node.append(el("div", { class: "todo-head" }, el("b", {}, b.action.title || "To-do"), el("span", {}, `${open}/${items.length}`)));
    const list = el("div", { class: "todo-list" });
    items.forEach((it, k) => {
      const row = el("div", { class: `todo-item${it.done ? " done" : ""}` }, el("span", { class: "todo-box" }, it.done ? "✓" : ""), el("span", {}, it.text));
      row.addEventListener("click", (e) => {
        if (S.mode !== "test") return;          // in bewerkmodus: tegel selecteren
        e.stopPropagation();
        it.done = !it.done; saveSoon(); renderScreen();
      });
      list.append(row);
    });
    if (!items.length) list.append(el("div", { class: "w-sub dim" }, "Nog leeg: voeg taken toe bij ✏️ Bewerken"));
    node.append(list);
  } else if (b.action.type === "calendar") {
    node.classList.add("widget", "calendar");
    node.append(calendarView(b));
  } else if (b.action.type === "custom") {
    node.classList.add("widget", "custom");
    const body = el("div", { class: "cw-body" });
    body.innerHTML = customHtml(b, i);
    node.append(body);
  } else {
    // Afspelen/pauze-knop toont automatisch ⏸ of ▶ (tenzij je zelf een afbeelding koos)
    let shown = icon;
    if (b.action.type === "media" && b.action.key === "play_pause" && (!icon || icon.kind === "emoji")) {
      shown = { kind: "emoji", value: S.np && S.np.playing ? "⏸️" : "▶️" };
    }
    const ic = iconNode(shown);
    if (ic) node.append(el("div", { class: "icon" }, ic)); else node.classList.add("no-icon");
    if (b.show_label && label) node.append(el("div", { class: "label" }, label));
  }

  node.addEventListener("click", () => onKey(i, node));
  // slepen om te wisselen
  node.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", String(i)); });
  node.addEventListener("dragover", (e) => { if (S.mode === "edit") { e.preventDefault(); node.classList.add("drag-over"); } });
  node.addEventListener("dragleave", () => node.classList.remove("drag-over"));
  node.addEventListener("drop", (e) => {
    e.preventDefault(); node.classList.remove("drag-over");
    const widget = e.dataTransfer.getData("application/x-deck-widget");
    if (widget) { e.stopPropagation(); placeWidget(JSON.parse(widget), i); return; }   // uit de widget-galerij
    const from = Number(e.dataTransfer.getData("text/plain"));
    if (Number.isNaN(from) || from === i) return;
    const btns = page().buttons;
    [btns[from], btns[i]] = [btns[i], btns[from]];
    S.selected = i; saveSoon(); renderScreen(); renderEditor();
  });
  return node;
}

async function onKey(i, node) {
  if (S.mode === "edit") {
    S.selected = i; S.galleryOpen = false;
    S.focusTodo = page().buttons[i].action.type === "todo";
    renderScreen(); renderEditor(); return;
  }
  node.classList.add("pressed");
  setTimeout(() => node.classList.remove("pressed"), 120);
  const b = page().buttons[i];
  if (b.action.type === "page") {
    const target = S.cfg.pages.find((p) => p.id === b.action.page);
    if (target) { S.pageId = target.id; renderAll(); }
    return;
  }
  try {
    const r = await api("press", S.pageId, i);
    if (r.toggled !== null && r.toggled !== undefined) { S.toggles[`${S.pageId}:${i}`] = r.toggled; renderScreen(); }
    if (r.message) toast(r.message);
  } catch { /* al gemeld */ }
}

function renderKnobs() {
  const wrap = $("#knobs"); wrap.innerHTML = "";
  settings().knobs.forEach((k, i) => {
    const knob = el("div", { class: "knob", title: "Scroll = draaien, klik = indrukken", style: { transform: `rotate(${S.knobAngle[i]}deg)` } });
    knob.addEventListener("wheel", async (e) => {
      e.preventDefault();
      if (S.mode !== "test") return toast("Zet de app op ▶ Testen om de draaiknop te proberen");
      const dir = e.deltaY < 0 ? 1 : -1;
      S.knobAngle[i] += dir * 15; knob.style.transform = `rotate(${S.knobAngle[i]}deg)`;
      try { const msg = await api("turn_knob", i, dir); if (msg) toast(msg); } catch {}
    }, { passive: false });
    knob.addEventListener("click", async () => {
      if (S.mode !== "test") return openSettings("knobs");
      knob.classList.add("pressed"); setTimeout(() => knob.classList.remove("pressed"), 150);
      try { const msg = await api("press_knob", i); if (msg) toast(msg); } catch {}
    });
    const desc = k.type === "app_volume" ? `Volume ${k.app || "?"}` : S.knobTypes[k.type] || "";
    wrap.append(el("div", { class: "knob-wrap" }, knob, el("div", { class: "knob-name" }, el("b", {}, k.name), desc)));
  });
}

/* Welke plaats hoort bij deze weer-widget? (eigen plaats, anders de algemene) */
function weatherKey(b) {
  const p = b.action.place || settings().weather_place;
  return p && p.lat != null ? `${Number(p.lat).toFixed(3)},${Number(p.lon).toFixed(3)}` : "";
}

/* Zoekveld voor een plaats; onPick krijgt {name, label, lat, lon} */
function placePicker(current, onPick) {
  const input = el("input", { type: "text", placeholder: "Typ je gemeente of stad", value: current ? current.name : "" });
  const results = el("div", { class: "app-list", style: { maxHeight: "180px" } });
  const search = async () => {
    results.innerHTML = "";
    const list = await api("search_places", input.value);
    if (!list.length) results.append(el("div", { class: "hint" }, "Niets gevonden. Probeer een andere schrijfwijze."));
    for (const p of list) results.append(el("button", { onclick: () => onPick({ name: p.name, label: p.label, lat: p.lat, lon: p.lon }) }, p.label));
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") search(); });
  return el("div", {},
    el("div", { class: "row" }, input, el("button", { class: "small shrink", onclick: search }, "Zoeken")),
    el("div", { class: "hint", style: { margin: "4px 0 0" } }, current ? `📍 Nu: ${current.label || current.name}` : "Nog geen plaats gekozen."),
    results);
}

/* ------------------------------------------------------------------ widget-onderdelen */
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const loadColor = (v) => (v || 0) > 85 ? "#ff5c6c" : (v || 0) > 60 ? "#f0a030" : "#3ddc97";
const tempColor = (v) => v == null ? "#8b91ad" : v >= 80 ? "#ff5c6c" : v >= 60 ? "#f0a030" : "#3ddc97";

/* Een balkje (CPU/GPU/RAM) met data-k, zodat het ter plekke bijgewerkt kan worden */
function statBar(name, key) {
  return el("div", { class: "pc-row", "data-k": key },
    el("div", { class: "pc-head" }, el("span", {}, name), el("b", {}, "…")),
    el("div", { class: "pc-bar" }, el("div", { class: "pc-fill" })),
    el("div", { class: "pc-extra" }));
}

/* Een rond meter-tje voor een temperatuur */
function tempGauge(name, key) {
  return el("div", { class: "gauge", "data-k": key },
    el("div", { class: "gauge-ring" }, el("b", {}, "…")),
    el("span", {}, name));
}

/* Alle live waarden (pc + temperaturen) ter plekke bijwerken, zonder het deck te hertekenen */
function updateLiveInPlace() {
  const p = S.widgets.pc || {}, t = S.widgets.temps || {};
  document.querySelectorAll("#grid .pc-row").forEach((row) => {
    const k = row.dataset.k, v = p[k];
    row.querySelector("b").textContent = v == null ? "…" : `${v}%`;
    const fill = row.querySelector(".pc-fill");
    fill.style.width = `${v || 0}%`; fill.style.background = loadColor(v);
    const extra = { ram: p.ram_total ? `${p.ram_used} / ${p.ram_total} GB` : "",
                    gpu: p.vram_total ? `VRAM ${p.vram_used} / ${p.vram_total} GB` : "" }[k] || "";
    row.querySelector(".pc-extra").textContent = extra;
  });
  document.querySelectorAll("#grid .gauge").forEach((g) => {
    const v = t[g.dataset.k];
    g.querySelector("b").textContent = v == null ? "—" : `${v}°`;
    g.querySelector(".gauge-ring").style.background =
      `conic-gradient(${tempColor(v)} ${Math.min(100, (v || 0))}%, #ffffff1f 0)`;
  });
  document.querySelectorAll("#grid [data-k=temp_hint]").forEach((h) => {
    h.textContent = t.cpu_temp == null ? "CPU: start LibreHardwareMonitor" : `CPU via ${t.cpu_temp_source}`;
  });
}

/* ---------- Agenda-widget */
const calKey = (b) => (b.action.urls || []).filter(Boolean).join("|");
const SHORT_DAYS = ["zo", "ma", "di", "wo", "do", "vr", "za"];
const SHORT_MONTHS = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"];
const hhmm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;

function calendarView(b) {
  const box = el("div", { class: "cal" });
  const now = new Date();
  box.append(el("div", { class: "cal-head" },
    el("b", {}, "📅 Vandaag"),
    el("span", {}, `${SHORT_DAYS[now.getDay()]} ${now.getDate()} ${SHORT_MONTHS[now.getMonth()]}`)));
  if (!calKey(b)) {
    box.append(el("div", { class: "cal-empty" }, "Klik hier (✏️ Bewerken) en plak de iCal-link van je agenda"));
    return box;
  }
  const data = S.calBy[calKey(b)];
  if (!data) { box.append(el("div", { class: "cal-empty" }, "Agenda laden…")); return box; }
  const today = now.toDateString();
  const list = el("div", { class: "cal-list" });
  const day = (label, evs) => {
    if (label) list.append(el("div", { class: "cal-day" }, label));
    if (!evs.length) list.append(el("div", { class: "cal-none" }, label ? "Niks gepland" : "Niks meer gepland vandaag 🎉"));
    for (const e of evs) {
      const s = new Date(e.start), en = new Date(e.end);
      const state = e.allday ? "" : now >= en ? "past" : now >= s ? "now" : "";
      list.append(el("div", { class: `cal-ev ${state}` },
        el("div", { class: "cal-time" }, e.allday ? "Hele dag" : `${hhmm(s)}–${hhmm(en)}`),
        el("div", { class: "cal-body" },
          el("div", { class: "cal-title" }, state === "now" ? el("span", { class: "cal-pill" }, "NU") : null, e.title),
          e.location ? el("div", { class: "cal-loc" }, `📍 ${e.location}`) : null)));
    }
  };
  const evs = data.events || [];
  const todays = evs.filter((e) => new Date(e.start).toDateString() === today || (e.allday && new Date(e.start) <= now && new Date(e.end) > now));
  day(null, todays);          // voorbije afspraken blijven staan, maar vager
  if (b.action.tomorrow !== false) {
    const tmr = new Date(now); tmr.setDate(now.getDate() + 1);
    day("Morgen", evs.filter((e) => new Date(e.start).toDateString() === tmr.toDateString()));
  }
  box.append(list);
  if (data.errors?.length) box.append(el("div", { class: "cal-err" }, `⚠️ ${data.errors[0]}`));
  return box;
}

/* Eigen widget: de template invullen met de gegevens uit data() */
function renderTemplate(tpl, data) {
  return tpl.replace(/\{(bar|img):(\w+)\}|\{(\w+)\}/g, (m, kind, k1, k2) => {
    if (kind === "bar") {
      const v = Math.max(0, Math.min(100, Number(data[k1]) || 0));
      return `<div class="cw-bar"><div style="width:${v}%;background:${loadColor(v)}"></div></div>`;
    }
    if (kind === "img") {
      const u = String(data[k1] || "");
      return /^(data:image\/|https?:\/\/)/.test(u) ? `<img class="cw-img" src="${esc(u)}">` : "";
    }
    return k2 in data ? esc(data[k2]) : m;
  });
}

function customHtml(b, i) {
  const info = (S.customList || []).find((w) => w.id === b.action.widget);
  if (!b.action.widget) return `<div class="sub">Kies een widget bij ✏️ Bewerken</div>`;
  if (!info) return `<div class="sub">Widget '${esc(b.action.widget)}' niet gevonden</div>`;
  if (info.error) return `<div class="sub err">⚠️ ${esc(info.name)}: fout in het bestand</div>`;
  const d = S.custom[`${S.pageId}:${i}`];
  if (!d) return `<div class="sub dim">${esc(info.icon)} laden…</div>`;
  if (d.__error) return `<div class="sub err">⚠️ ${esc(d.__error)}</div>`;
  return renderTemplate(info.template, d);
}

/* Widgets vragen alleen gegevens op als ze op de huidige pagina staan.
   pc/temperaturen: elke 2 seconden, weer: elke minuut, eigen widgets: volgens hun 'refresh'. */
async function pollWidgets(force = false) {
  if (!S.cfg || !window.pywebview) return;
  const btns = page().buttons;
  const placed = layout().places.map((p) => p.i);
  const types = new Set(placed.map((i) => btns[i].action.type));
  const wants = [];
  if (types.has("pc_stats")) wants.push("pc");
  if (types.has("temps")) wants.push("temps");
  let rerender = false;
  try {
    if (wants.length) {
      const r = await window.pywebview.api.widget_data(wants);
      if (r.ok) {
        if (r.data.pc) S.widgets.pc = r.data.pc;
        if (r.data.temps) S.widgets.temps = r.data.temps;
      }
    }
    // agenda: elke minuut opnieuw tekenen (Python haalt de agenda hoogstens elke 5 min op)
    for (const i of placed) {
      const b = btns[i];
      if (b.action.type !== "calendar" || !calKey(b)) continue;
      const key = calKey(b);
      if (!force && S.calBy[key] && Date.now() - (S.calAt[key] || 0) < 60000) continue;
      S.calAt[key] = Date.now();
      const r = await window.pywebview.api.calendar_events(b.action.urls.filter(Boolean), 2);
      S.calBy[key] = r.ok ? r.data : { events: [], errors: [r.error] };
      rerender = true;
    }
    // weer: per plaats, elke minuut (Python bewaart het 10 minuten)
    const done = new Set();
    for (const i of placed) {
      const b = btns[i];
      if (b.action.type !== "weather") continue;
      const key = weatherKey(b);
      if (!key || done.has(key)) continue;
      done.add(key);
      if (!force && S.weatherBy[key] && Date.now() - (S.weatherAt[key] || 0) < 60000) continue;
      const r = await window.pywebview.api.weather_for(b.action.place || settings().weather_place);
      if (r.ok) { S.weatherBy[key] = r.data; S.weatherAt[key] = Date.now(); rerender = true; }
    }
    for (const i of placed) {
      const b = btns[i];
      if (b.action.type !== "custom" || !b.action.widget) continue;
      const info = (S.customList || []).find((w) => w.id === b.action.widget);
      const key = `${S.pageId}:${i}`;
      if (!force && Date.now() - (S.customAt[key] || 0) < (info?.refresh || 30) * 1000) continue;
      S.customAt[key] = Date.now();
      const r = await window.pywebview.api.custom_data(b.action.widget, b.action.settings || {});
      if (!r.ok) continue;
      S.custom[key] = r.data;
      const body = document.querySelector(`#grid .key[data-i="${i}"] .cw-body`);
      if (body) body.innerHTML = customHtml(b, i); else rerender = true;
    }
  } catch {}
  if (rerender) renderScreen(); else updateLiveInPlace();
}

async function refreshCustomWidgets(showToast = false) {
  try {
    S.customList = await api("custom_widgets");
    S.customAt = {};
    if (showToast) toast(`🔄 ${S.customList.length} eigen widget(s) geladen`, "ok");
    renderScreen(); renderEditor(); pollWidgets(true);
  } catch {}
}

async function pollNowPlaying() {
  if (!S.cfg) return;
  const used = S.cfg.pages.some((p) => p.buttons.slice(0, gridSize()).some((b) =>
    b.action.type === "now_playing" || (b.action.type === "media" && b.action.key === "play_pause")));
  if (!used) return;
  try {
    const np = await window.pywebview.api.now_playing();
    if (!np.ok) return;
    const d = np.data;
    const changed = d.title !== S.np.title || d.art !== S.np.art || d.artist !== S.np.artist
      || d.playing !== S.np.playing || !!d.duration !== !!S.np.duration;
    S.np = d;
    if (changed) renderScreen(); else tick();
  } catch {}
}

/* ------------------------------------------------------------------ knop-editor */
function field(label, ...content) { return el("div", { class: "field" }, el("div", { class: "lbl" }, label), ...content); }

function iconEditor(getIcon, setIcon) {
  const icon = getIcon();
  const preview = el("div", { class: "icon-preview" }, iconNode(icon) || "—");
  const emojiInput = el("input", { type: "text", placeholder: "of typ een emoji", value: icon?.kind === "emoji" ? icon.value : "", style: { width: "100%" } });
  emojiInput.addEventListener("input", () => setIcon(emojiInput.value.trim() ? { kind: "emoji", value: emojiInput.value.trim() } : null, false));
  emojiInput.addEventListener("change", () => renderEditor());
  return el("div", {},
    el("div", { class: "row" }, preview,
      el("div", { style: { display: "flex", flexDirection: "column", gap: "6px" } },
        el("div", { class: "row" },
          el("button", { class: "ghost small", onclick: async () => {
            const r = await api("pick_icon"); if (!r) return;
            S.assets[r.asset] = r.url; setIcon({ kind: "image", asset: r.asset });
          } }, "🖼️ Afbeelding kiezen"),
          el("button", { class: "ghost small danger shrink", onclick: () => setIcon(null) }, "✕")),
        icon?.kind === "image" ? el("button", { class: "ghost small", title: "Haalt een witte/effen achtergrond of een nep-ruitjespatroon uit het plaatje", onclick: async () => {
          const r = await api("remove_icon_bg", icon.asset);
          if (!r) return toast("Geen effen achtergrond gevonden in dit plaatje");
          S.assets[r.asset] = r.url; setIcon({ kind: "image", asset: r.asset });
          toast("🪄 Achtergrond weggehaald", "ok");
        } }, "🪄 Achtergrond weghalen") : null,
        emojiInput)),
    el("div", { class: "emoji-row" }, QUICK_EMOJI.map((em) => el("button", { onclick: () => setIcon({ kind: "emoji", value: em }) }, em))));
}

function renderEditor() {
  const ed = $("#editor");
  const has = S.selected !== null && S.mode === "edit";
  $("#panelEmpty").hidden = has; ed.hidden = !has;
  $("#openGallery").classList.toggle("active", !has && S.galleryOpen);
  if (!has) { if (S.galleryOpen) renderGallery(); else renderPanelHint(); return; }
  const i = S.selected;
  const b = page().buttons[i];
  const update = (fn, rerender = true) => { fn(b); saveSoon(); renderScreen(); if (rerender) renderEditor(); };

  ed.innerHTML = "";
  const isWidget = DISPLAY_TYPES.includes(b.action.type);
  if (isWidget) {
    // Bij een widget komen de widget-instellingen (locatie, taken, ...) bovenaan
    ed.append(el("h3", {}, S.actionTypes[b.action.type] || "Widget"));
    ed.append(actionFields(b, update));
    ed.append(el("h3", {}, "Uiterlijk"));
  } else {
    ed.append(el("h3", {}, `Knop ${i + 1}`));
  }

  // --- uiterlijk
  const labelInput = el("input", { type: "text", value: b.label, placeholder: "Tekst op de knop" });
  labelInput.addEventListener("input", () => update((x) => (x.label = labelInput.value), false));
  ed.append(field("Tekst", labelInput,
    el("label", { class: "check" }, el("input", { type: "checkbox", checked: b.show_label,
      onchange: (e) => update((x) => (x.show_label = e.target.checked)) }), "Tekst tonen")));

  const maxSpan = settings().cols - (i % settings().cols);
  const maxRows = settings().rows - Math.floor(i / settings().cols);
  if (maxSpan > 1 || maxRows > 1) {
    const sizeSel = (key, max, word) => el("select", { onchange: (e) => update((x) => (x[key] = Number(e.target.value))) },
      Array.from({ length: max }, (_, k) => el("option", { value: k + 1, selected: (b[key] || 1) === k + 1 }, `${k + 1} ${word}`)));
    ed.append(field("Grootte (breed × hoog)", el("div", { class: "row" },
      sizeSel("span", maxSpan, "breed"), el("span", { class: "shrink" }, "×"), sizeSel("rows", maxRows, "hoog"))));
  }

  if (!DISPLAY_TYPES.includes(b.action.type)) {
    ed.append(field("Icoon", iconEditor(() => b.icon, (icon, re = true) => update((x) => (x.icon = icon), re))));
  }

  ed.append(field("Kleuren", el("div", { class: "row" },
    el("input", { type: "color", value: b.bg, oninput: (e) => update((x) => (x.bg = e.target.value), false) }),
    b.bg2 ? el("input", { type: "color", value: b.bg2, title: "Tweede kleur van het verloop", oninput: (e) => update((x) => (x.bg2 = e.target.value), false) }) : null,
    el("span", { class: "hint", style: { margin: 0 } }, "achtergrond"),
    el("input", { type: "color", value: b.fg, oninput: (e) => update((x) => (x.fg = e.target.value), false) }),
    el("span", { class: "hint", style: { margin: 0 } }, "tekst")),
    el("label", { class: "check", style: { marginTop: "6px" } },
      el("input", { type: "checkbox", checked: !!b.bg2, onchange: (e) => update((x) => {
        if (e.target.checked) x.bg2 = mixHex(x.bg, "#ffffff", 0.25); else delete x.bg2;
      }) }), "Kleurverloop (twee kleuren)"),
    colorSwatches(b, (c) => update((x) => { x.bg = c; delete x.bg2; }))));

  // --- actie
  ed.append(el("h3", {}, isWidget ? "Soort tegel" : "Wat doet deze knop?"));
  const typeSel = el("select", {}, Object.entries(S.actionTypes).map(([k, v]) => el("option", { value: k, selected: k === b.action.type }, v)));
  typeSel.onchange = () => update((x) => setActionType(x, typeSel.value));
  ed.append(field("Actie", typeSel));
  if (!isWidget) ed.append(actionFields(b, update));

  // --- aan/uit-stand (niet voor widgets)
  if (isWidget) S.focusTodo = false;
  if (!isWidget) ed.append(el("h3", {}, "Aan/uit-knop"));
  if (!isWidget) ed.append(el("label", { class: "check" }, el("input", { type: "checkbox", checked: b.toggle.enabled,
    onchange: (e) => update((x) => (x.toggle.enabled = e.target.checked)) }), "Knop verandert van uiterlijk als hij 'aan' staat"));
  if (!isWidget && b.toggle.enabled) {
    const tl = el("input", { type: "text", value: b.toggle.label, placeholder: "Tekst als hij aan staat" });
    tl.addEventListener("input", () => update((x) => (x.toggle.label = tl.value), false));
    ed.append(el("div", { class: "box", style: { marginTop: "10px" } },
      field("Tekst (aan)", tl),
      field("Icoon (aan)", iconEditor(() => b.toggle.icon, (icon, re = true) => update((x) => (x.toggle.icon = icon), re))),
      field("Kleur (aan)", el("div", { class: "row" }, el("input", { type: "color", value: b.toggle.bg,
        oninput: (e) => update((x) => (x.toggle.bg = e.target.value), false) }), el("span")))));
    ed.append(el("div", { class: "hint" }, "Klopt de stand niet meer (bv. je muteerde met je muis in Discord)? ",
      el("a", { href: "#", style: { color: "var(--accent2)" }, onclick: async (e) => {
        e.preventDefault(); await api("reset_toggles"); S.toggles = {}; renderScreen(); toast("Alle knoppen terug op 'uit'");
      } }, "Zet alles terug op uit")));
  }

  // --- knoppen onderaan
  ed.append(el("div", { class: "panel-actions" },
    el("button", { class: "ghost small", onclick: () => saveButtonPreset(b) }, "⭐ Opslaan als knop-preset"),
    el("button", { class: "ghost small", onclick: () => { S.clipboard = clone(b); toast("Knop gekopieerd"); } }, "📋 Kopiëren"),
    el("button", { class: "ghost small", disabled: !S.clipboard, onclick: () => {
      page().buttons[i] = clone(S.clipboard); saveSoon(); renderScreen(); renderEditor();
    } }, "📥 Plakken"),
    el("button", { class: "ghost small danger", onclick: () => {
      page().buttons[i] = emptyButton(); saveSoon(); renderScreen(); renderEditor();
    } }, "🗑️ Leegmaken")));
}

/* Kleurstaaltjes: dezelfde achtergrond als je andere knoppen, met één klik */
function colorSwatches(b, apply) {
  const DEFAULT = emptyButton().bg;
  const used = new Map();
  for (const p of S.cfg.pages) for (const x of p.buttons) {
    if (x === b || (x.action.type === "none" && !x.label && !x.icon)) continue;
    const c = (x.bg || "").toLowerCase();
    if (c) used.set(c, (used.get(c) || 0) + 1);
  }
  const top = [...used.entries()].sort((a, z) => z[1] - a[1]).map(([c]) => c).filter((c) => c !== DEFAULT).slice(0, 10);
  const sw = (c, title) => el("button", { class: "swatch", title, style: { background: c },
    onclick: () => apply(c), "aria-label": title });
  return el("div", { style: { marginTop: "6px" } },
    el("div", { class: "hint", style: { margin: "0 0 4px" } }, "Zelfde achtergrond als je andere knoppen:"),
    el("div", { class: "swatches" },
      el("button", { class: "ghost small", onclick: () => apply(DEFAULT), title: "Standaardkleur van een knop" }, "Standaard"),
      top.map((c) => sw(c, `${c} (${used.get(c)}× gebruikt)`))));
}

/* Optionele actie voor weergave-tegels (banner, klok) */
function subActionEditor(b, update) {
  const press = b.action.press || { type: "none" };
  const fake = { action: press };
  const upd = (fn, re = true) => update((x) => { fn(fake); x.action.press = fake.action; }, re);
  const types = Object.entries(S.actionTypes).filter(([k]) => !DISPLAY_TYPES.includes(k));
  const sel = el("select", { onchange: (e) => upd((f) => setActionType(f, e.target.value)) },
    types.map(([k, v]) => el("option", { value: k, selected: k === press.type }, v)));
  return el("div", { style: { marginTop: "12px" } },
    field("Bij indrukken (optioneel)", sel),
    press.type !== "none" ? actionFields(fake, upd) : null);
}

/* Venster om een app uit het Startmenu te kiezen */
async function pickApp(b, update) {
  if (!S.startApps) await refreshApps();
  const search = el("input", { type: "text", placeholder: "Zoek een app…" });
  const list = el("div", { class: "app-list" });
  const close = () => wrap.remove();
  const fill = () => {
    const q = search.value.toLowerCase();
    list.innerHTML = "";
    for (const a of (S.startApps || []).filter((a) => a.name.toLowerCase().includes(q)).slice(0, 200)) {
      list.append(el("button", { onclick: async () => {
        close();
        // het echte app-icoon er meteen bij halen (lukt dat niet, dan blijft het oude icoon staan)
        let icon = null;
        try { const r = await api("app_icon", "app:" + a.id); S.assets[r.asset] = r.url; icon = { kind: "image", asset: r.asset }; } catch {}
        update((x) => {
          x.action.target = "app:" + a.id; x.action.with = null;
          if (!x.label) x.label = a.name.replace(/-browser$/i, "");
          if (icon && x.icon !== undefined) x.icon = icon;
        });
      } }, a.name));
    }
  };
  search.oninput = fill;
  const wrap = el("div", { class: "modal", onclick: (e) => { if (e.target === wrap) close(); } },
    el("div", { class: "modal-box", style: { width: "460px" } },
      el("div", { class: "modal-head" }, el("h2", {}, "Kies een app"), el("button", { class: "ghost", onclick: close }, "✕")),
      el("div", { class: "modal-body" }, search, list)));
  document.body.append(wrap);
  fill(); search.focus();
}

async function refreshApps() {
  try { const r = await api("list_apps"); S.startApps = r.apps; S.browsers = r.browsers; } catch {}
}

/* Meerdere geluiden tegelijk toevoegen: ze vullen de lege vakjes van deze pagina */
async function addSounds(preloaded) {
  const list = preloaded || await api("pick_sounds");
  if (!list || !list.length) return;
  const btns = page().buttons;
  const colors = ["#e67e22", "#9b59b6", "#16a085", "#c0392b", "#2980b9", "#d35400", "#8e44ad", "#27ae60"];
  let added = 0;
  for (const snd of list) {
    let slot = -1;
    for (let i = 0; i < gridSize(); i++) {
      const b = btns[i];
      if (b.action.type === "none" && !b.label && !b.icon && !isCovered(i)) { slot = i; break; }
    }
    if (slot < 0) break;
    btns[slot] = Object.assign(emptyButton(), {
      label: snd.name, icon: { kind: "emoji", value: "🔊" }, bg: colors[slot % colors.length],
      action: { type: "sound", asset: snd.asset, name: snd.name, volume: 1.0 },
    });
    added++;
  }
  saveSoon(); renderScreen(); renderEditor();
  const left = list.length - added;
  toast(left > 0 ? `${added} geluiden toegevoegd, ${left} pasten er niet meer bij (maak een extra pagina)` : `${added} geluiden toegevoegd 🔊`, left > 0 ? "error" : "ok");
}

/* Is vakje i bedekt door een grotere tegel (links of erboven)? */
function isCovered(i) {
  return layout().occ[i] !== i;
}

/* To-do-lijstje bewerken: titel, taken toevoegen, afvinken, verwijderen, verplaatsen */
function todoEditor(b, update) {
  const a = b.action;
  a.items = a.items || [];
  const box = el("div", { class: "box" });
  const title = el("input", { type: "text", value: a.title || "To-do", placeholder: "Titel" });
  title.oninput = () => update((x) => (x.action.title = title.value), false);
  const list = el("div", { class: "todo-edit" });
  a.items.forEach((it, k) => {
    const txt = el("input", { type: "text", value: it.text });
    txt.oninput = () => update((x) => (x.action.items[k].text = txt.value), false);
    list.append(el("div", { class: "row" },
      el("input", { type: "checkbox", class: "shrink", checked: it.done, onchange: (e) => update((x) => (x.action.items[k].done = e.target.checked)) }),
      txt,
      el("button", { class: "ghost small shrink", title: "Omhoog", disabled: k === 0, onclick: () => update((x) => {
        const l = x.action.items; [l[k - 1], l[k]] = [l[k], l[k - 1]]; }) }, "↑"),
      el("button", { class: "ghost small danger shrink", title: "Verwijderen", onclick: () => update((x) => x.action.items.splice(k, 1)) }, "✕")));
  });
  const nieuw = el("input", { type: "text", placeholder: "Typ wat je nog moet doen… (Enter)" });
  const addItem = () => {
    if (!nieuw.value.trim()) return;
    S.focusTodo = true;                       // na het toevoegen meteen de volgende kunnen typen
    update((x) => x.action.items.push({ text: nieuw.value.trim(), done: false }));
  };
  nieuw.addEventListener("keydown", (e) => { if (e.key === "Enter") addItem(); });
  if (S.focusTodo) setTimeout(() => nieuw.focus(), 30);
  add(box,
    field("➕ Nieuwe taak", el("div", { class: "row" }, nieuw, el("button", { class: "small shrink", onclick: addItem }, "Toevoegen"))),
    field("Taken", list.childElementCount ? list : el("div", { class: "hint", style: { margin: 0 } }, "Nog geen taken.")),
    field("Titel", title),
    a.items.some((x) => x.done) ? el("button", { class: "ghost small", onclick: () => update((x) => (x.action.items = x.action.items.filter((t) => !t.done))) }, "🧹 Afgevinkte taken wissen") : null,
    el("div", { class: "hint" }, "Tip: in ▶ Testen-modus (en straks op je deck) vink je een taak af door erop te tikken."));
  return box;
}

/* Agenda-widget: iCal-links (privé) en of morgen ook getoond wordt */
function calendarEditor(b, update) {
  const a = b.action;
  a.urls = a.urls || [];
  const box = el("div", { class: "box" });
  const refresh = () => { S.calAt = {}; setTimeout(() => pollWidgets(true), 300); };
  const rows = el("div", { style: { display: "flex", flexDirection: "column", gap: "6px" } });
  const kind = (u) => /google\.com/i.test(u) ? "Google" : /outlook|office365|live\.com/i.test(u) ? "Outlook"
    : /icloud/i.test(u) ? "iCloud" : "Agenda";
  a.urls.forEach((u, k) => {
    const inp = el("input", { type: "password", value: u, placeholder: "https://calendar.google.com/calendar/ical/…/basic.ics" });
    inp.onchange = () => { update((x) => (x.action.urls[k] = inp.value.trim()), false); refresh(); };
    rows.append(el("div", { class: "row" }, el("span", { class: "shrink", style: { minWidth: "62px", fontSize: "12px", opacity: ".8" } }, kind(u)), inp,
      el("button", { class: "ghost small shrink", title: "Tonen/verbergen", onclick: () => (inp.type = inp.type === "password" ? "text" : "password") }, "👁"),
      el("button", { class: "ghost small danger shrink", title: "Verwijderen", onclick: () => { update((x) => x.action.urls.splice(k, 1)); refresh(); } }, "✕")));
  });
  const nieuw = el("input", { type: "password", placeholder: "Plak hier de iCal-link van je agenda" });
  const addUrl = () => {
    const v = nieuw.value.trim(); if (!v) return;
    if (!/^(https|webcal):\/\//i.test(v)) return toast("Een agendalink begint met https:// of webcal://", "error");
    const norm = (s) => s.trim().replace(/^webcal:/i, "https:").toLowerCase();
    if (a.urls.some((u) => norm(u) === norm(v))) return toast("Deze agenda staat er al in", "error");
    if (/\.html?(\?|$)/i.test(v)) return toast("Dit is de HTML-link: kopieer de ICS-link (eindigt op .ics)", "error");
    update((x) => x.action.urls.push(v)); refresh(); nieuw.value = "";
    toast(`📅 ${kind(v)}-agenda toegevoegd`, "ok");
  };
  nieuw.addEventListener("keydown", (e) => { if (e.key === "Enter") addUrl(); });
  add(box,
    field("📅 Agenda's (iCal-links)", rows,
      el("div", { class: "row" }, nieuw, el("button", { class: "small shrink", onclick: addUrl }, "Toevoegen"))),
    el("label", { class: "check" }, el("input", { type: "checkbox", checked: a.tomorrow !== false,
      onchange: (e) => update((x) => (x.action.tomorrow = e.target.checked)) }), "Ook de afspraken van morgen tonen"),
    el("div", { class: "help", style: { marginTop: "10px", html: "" }, html: `
      <b>Waar vind ik de iCal-link?</b>
      <ol>
        <li><b>Google Agenda</b> (op de computer): ⚙️ Instellingen → klik links op je agenda → <b>Agenda integreren</b> → kopieer <b>Geheim adres in iCal-indeling</b>.</li>
        <li><b>Outlook</b> (op outlook.com of outlook.office.com): ⚙️ Instellingen → Agenda → Gedeelde agenda's → <b>Een agenda publiceren</b> → kies je agenda en <b>Kan alle details weergeven</b> → Publiceren → kopieer de <b>ICS</b>-link (niet de HTML-link). Nieuwe afspraken kunnen er even over doen voor ze in de link staan.</li>
        <li><b>Apple iCloud</b>: deel de agenda als <b>openbare agenda</b> en kopieer de link.</li>
      </ol>
      Je kunt meerdere agenda's toevoegen (bv. privé en school). De link is privé: hij blijft op deze pc, gaat nooit mee in een export of gedeelde setup, en de widget kan alleen lezen.` }),
    subActionEditor(b, update));
  return box;
}

/* Eigen widget: kiezen welke, en zijn instellingen invullen */
function customEditor(b, update) {
  const a = b.action;
  const box = el("div", { class: "box" });
  const info = S.customList.find((w) => w.id === a.widget);
  const sel = el("select", { onchange: (e) => update((x) => {
    const w = S.customList.find((v) => v.id === e.target.value);
    x.action.widget = e.target.value;
    x.action.settings = Object.fromEntries((w?.settings || []).map((s) => [s.key, s.default ?? ""]));
    S.customAt = {};
  }) },
    el("option", { value: "" }, "— kies een widget —"),
    S.customList.map((w) => el("option", { value: w.id, selected: w.id === a.widget }, `${w.icon} ${w.name}`)));
  add(box, field("Welke widget", sel));
  if (info) {
    if (info.error) box.append(el("div", { class: "help", style: { borderColor: "var(--danger)" } }, `⚠️ Fout in ${info.id}: ${info.error}`));
    a.settings = a.settings || {};
    for (const s of info.settings) {
      const val = a.settings[s.key] ?? s.default ?? "";
      const set = (v) => { update((x) => (x.action.settings[s.key] = v), false); S.customAt = {}; clearTimeout(customEditor.t); customEditor.t = setTimeout(() => pollWidgets(true), 500); };
      let input;
      if (s.type === "checkbox") input = el("label", { class: "check" }, el("input", { type: "checkbox", checked: !!val, onchange: (e) => set(e.target.checked) }), s.label);
      else if (s.type === "select") input = el("select", { onchange: (e) => set(e.target.value) }, (s.options || []).map((o) => el("option", { value: o, selected: o === val }, o)));
      else {
        input = el("input", { type: { number: "number", date: "date", color: "color" }[s.type] || "text", value: val });
        input.oninput = () => set(s.type === "number" ? Number(input.value) : input.value);
      }
      box.append(s.type === "checkbox" ? input : field(s.label || s.key, input));
    }
    box.append(el("div", { class: "row", style: { marginTop: "6px" } },
      el("button", { class: "ghost small", onclick: async () => { const ed = await api("open_custom_widget", info.id); toast(`Geopend in ${ed}`); } }, "✏️ Code openen"),
      el("button", { class: "ghost small", onclick: () => refreshCustomWidgets(true) }, "🔄 Herladen")));
    box.append(el("div", { class: "hint" }, `Bestand: ${info.id} · wordt elke ${info.refresh} s bijgewerkt. Uitleg: WIDGETS-MAKEN.md in je projectmap.`));
  }
  box.append(subActionEditor(b, update));
  return box;
}

function setActionType(b, type) {
  b.action = { type };
  const presets = {
    discord_mute: { label: "Mute", icon: "🎙️", bg: "#5865F2", toggle: { enabled: true, label: "Gemute", icon: { kind: "emoji", value: "🔇" }, bg: "#c0392b" } },
    discord_deafen: { label: "Deafen", icon: "🎧", bg: "#5865F2", toggle: { enabled: true, label: "Deafened", icon: { kind: "emoji", value: "🙉" }, bg: "#c0392b" } },
    stop_sounds: { label: "Stop sounds", icon: "⏹️", bg: "#e67e22" },
    now_playing: { bg: "#121212" },
  };
  if (DISPLAY_TYPES.includes(type)) {
    b.action.press = { type: "none" };
    b.show_label = false;
    if (b.bg === "#1f2335" || !b.bg) b.bg = "#1a1d2b";
    setTimeout(() => pollWidgets(true), 50);   // meteen gegevens ophalen
  }
  if (type === "todo") { b.action.title = "To-do"; b.action.items = [{ text: "Eerste taak", done: false }]; }
  if (type === "calendar") { b.action.urls = []; b.action.tomorrow = true; }
  if (type === "custom") { b.action.widget = ""; b.action.settings = {}; }
  if (type === "media") b.action.key = "play_pause";
  if (type === "sound") b.action.volume = 1.0;
  if (type === "page") b.action.page = S.cfg.pages.find((p) => p.id !== S.pageId)?.id || S.pageId;
  const p = presets[type];
  if (p) {
    if (!b.label && p.label) b.label = p.label;
    if (!b.icon && p.icon) b.icon = { kind: "emoji", value: p.icon };
    if (p.bg && (b.bg === "#1f2335" || !b.bg)) b.bg = p.bg;
    if (p.toggle) b.toggle = clone(p.toggle);
  }
}

function actionFields(b, update) {
  const a = b.action;
  const box = el("div", { class: "box" });
  const set = (k, v, re = false) => update((x) => (x.action[k] = v), re);

  switch (a.type) {
    case "none":
      return el("div", { class: "hint" }, "Deze knop doet nog niets.");
    case "discord_mute":
    case "discord_deafen": {
      const keys = settings()[a.type === "discord_mute" ? "discord_mute_keys" : "discord_deafen_keys"];
      box.append(el("div", { class: "hint", style: { margin: 0 } },
        "Stuurt ", el("code", {}, keys), " naar Discord. Stel dit één keer in via ",
        el("a", { href: "#", style: { color: "var(--accent2)" }, onclick: (e) => { e.preventDefault(); openSettings("discord"); } }, "Instellingen → Discord"), "."));
      return box;
    }
    case "media": {
      const sel = el("select", { onchange: (e) => set("key", e.target.value) },
        Object.entries(MEDIA_KEYS).map(([k, v]) => el("option", { value: k, selected: k === a.key }, v)));
      box.append(field("Welke toets", sel), el("div", { class: "hint", style: { margin: 0 } }, "Werkt met Spotify, YouTube en de meeste spelers."));
      return box;
    }
    case "now_playing":
      box.append(el("div", { class: "hint", style: { margin: 0 } },
        "Toont wat er nu speelt: een nummer op Spotify of een video op YouTube, met de hoes of thumbnail. ",
        "Maak hem 2 of 3 vakjes breed voor een banner met voortgangsbalk."));
      if (!S.features.now_playing) box.append(el("div", { class: "hint", style: { color: "var(--danger)" } }, "De library 'winrt' ontbreekt, dus dit werkt nog niet."));
      box.append(subActionEditor(b, update));
      return box;
    case "clock":
      box.append(el("div", { class: "hint", style: { margin: 0 } }, "Toont de tijd en datum, altijd up-to-date. Mooist op 2 vakjes breed."));
      box.append(subActionEditor(b, update));
      return box;
    case "weather": {
      const place = a.place || settings().weather_place;
      add(box,
        field("📍 Locatie", placePicker(place, (p) => {
          update((x) => (x.action.place = p));
          // de eerste gekozen plaats wordt ook de standaard voor nieuwe weer-widgets
          if (!settings().weather_place) settings().weather_place = p;
          S.weatherAt = {}; pollWidgets(true);
          toast(`📍 ${p.label}`, "ok");
        })),
        el("div", { class: "hint" },
          "Toont het weer van nu: icoon, temperatuur en min/max. Op 2 vakjes breed zie je ook de omschrijving en de kans op regen. ",
          "Elke weer-widget kan een eigen plaats hebben. Wordt elke 10 minuten bijgewerkt."),
        subActionEditor(b, update));
      return box;
    }
    case "pc_stats":
      add(box,
        el("div", { class: "hint", style: { margin: 0 } },
          "Toont hoe druk je pc het heeft: processor (CPU), videokaart (GPU, alleen NVIDIA) en geheugen (RAM), elke 2 seconden. ",
          "Groen = rustig, oranje = druk, rood = heel druk. Mooist op 2×2."),
        subActionEditor(b, update));
      return box;
    case "temps":
      add(box,
        el("div", { class: "hint", style: { margin: 0 } },
          "Heb je een NVIDIA-videokaart, dan werkt de GPU-temperatuur meteen. De CPU-temperatuur (en die van andere videokaarten) geeft Windows niet vrij: ",
          "daarvoor moet het gratis programma ", el("b", {}, "LibreHardwareMonitor"),
          " op de achtergrond draaien (als administrator). Daarna verschijnt hij hier vanzelf."),
        el("button", { class: "ghost small", style: { margin: "8px 0" }, onclick: () => api("open_url", "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases") },
          "🌐 LibreHardwareMonitor downloaden"),
        subActionEditor(b, update));
      return box;
    case "todo":
      return todoEditor(b, update);
    case "calendar":
      return calendarEditor(b, update);
    case "custom":
      return customEditor(b, update);
    case "sound": {
      const vol = el("input", { type: "range", min: 0, max: 1.5, step: 0.05, value: a.volume ?? 1 });
      const volLbl = el("span", { class: "shrink" }, `${Math.round((a.volume ?? 1) * 100)}%`);
      vol.oninput = () => { volLbl.textContent = `${Math.round(vol.value * 100)}%`; set("volume", Number(vol.value)); };
      box.append(
        field("Geluid", el("div", { class: "row" },
          el("div", { style: { overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" } }, a.name ? `🔊 ${a.name}` : "Nog geen geluid gekozen"),
          el("button", { class: "ghost small shrink", onclick: async () => {
            const r = await api("pick_sound"); if (!r) return;
            update((x) => { x.action.asset = r.asset; x.action.name = r.name; if (!x.label) x.label = r.name; if (!x.icon) x.icon = { kind: "emoji", value: "🔊" }; });
          } }, "Kiezen…"))),
        field("Volume van dit geluid", el("div", { class: "row" }, vol, volLbl)),
        el("button", { class: "ghost small", disabled: !a.asset, onclick: () => api("test_sound", a.asset, a.volume ?? 1) }, "▶ Probeer"),
        el("div", { class: "hint" }, "Kiezen waar het geluid naartoe gaat (ook naar Discord) doe je bij Instellingen → Soundboard."));
      return box;
    }
    case "stop_sounds":
      return el("div", { class: "hint" }, "Stopt alle soundboard-geluiden die nu spelen.");
    case "hotkey":
      box.append(field("Toetsen", hotkeyInput(a.keys, (v) => set("keys", v))),
        el("div", { class: "hint", style: { margin: 0 } }, "Klik op ⏺ Opnemen en druk de combinatie in, of typ hem zelf, bv. ",
          el("code", {}, "ctrl+shift+s"), ". Ook ", el("code", {}, "f13"), " t/m ", el("code", {}, "f24"), " werken: die toetsen heeft je toetsenbord niet, dus ze botsen nooit met iets anders."));
      return box;
    case "text": {
      const ta = el("textarea", { rows: 3, placeholder: "Tekst die getypt wordt" }); ta.value = a.text || "";
      ta.oninput = () => set("text", ta.value);
      box.append(field("Tekst", ta));
      return box;
    }
    case "open": {
      const inp = el("input", { type: "text", value: a.target || "", placeholder: "https://... of C:\\...\\programma.exe" });
      inp.oninput = () => set("target", inp.value);
      const isWeb = /^https?:\/\//i.test(a.target || "");
      const browsers = S.browsers || {};
      const withSel = el("select", { onchange: (e) => set("with", e.target.value || null) },
        el("option", { value: "" }, "Standaardbrowser van Windows"),
        Object.entries(browsers).map(([name, path]) => el("option", { value: path, selected: a.with === path }, name)));
      add(box,
        field("Wat openen", el("div", { class: "row" }, inp,
          el("button", { class: "ghost small shrink", onclick: () => pickApp(b, update) }, "📋 Kies app"))),
        isWeb ? field("Openen met", withSel) : null,
        !isWeb && a.target && b.icon !== undefined ? el("button", { class: "ghost small", style: { marginBottom: "8px" }, onclick: async () => {
          const r = await api("app_icon", a.target);
          S.assets[r.asset] = r.url;
          update((x) => (x.icon = { kind: "image", asset: r.asset }));
          toast("App-icoon toegevoegd", "ok");
        } }, "🎨 App-icoon gebruiken") : null,
        el("div", { class: "hint", style: { margin: 0 } },
          "Kies een app uit je Startmenu, plak een website (begint met https://) of het pad van een programma."));
      return box;
    }
    case "app_mute": {
      const listId = "apps-list";
      const inp = el("input", { type: "text", value: a.app || "", placeholder: "bv. Spotify.exe", list: listId });
      inp.oninput = () => set("app", inp.value);
      box.append(field("Programma", inp, el("datalist", { id: listId }, S.devices.apps.map((n) => el("option", { value: n })))),
        el("div", { class: "hint", style: { margin: 0 } }, "Het programma moet aan staan en geluid maken om in de lijst te komen."));
      return box;
    }
    case "page": {
      const sel = el("select", { onchange: (e) => set("page", e.target.value) },
        S.cfg.pages.map((p) => el("option", { value: p.id, selected: p.id === a.page }, p.name)));
      box.append(field("Naar pagina", sel));
      return box;
    }
  }
  return box;
}

/* ------------------------------------------------------------------ instellingen */
/* Laatst gebruikte tabblad van de instellingen (blijft ook na een herstart bewaard) */
function lastSettingsTab() {
  if (S.lastTab) return S.lastTab;
  try { return localStorage.getItem("deckstudio.settingsTab") || "theme"; } catch { return "theme"; }
}

const SETTINGS_TABS = { theme: settingsTheme, app: settingsTheme, look: settingsLook, widgets: settingsWidgets, presets: settingsPresets,
  discord: settingsDiscord, sound: settingsSound, knobs: settingsKnobs, shortcut: settingsShortcut };

function openSettings(tab) {
  if (tab === "app") tab = "theme";          // oud tabblad 'App' heet nu 'Thema'
  if (!SETTINGS_TABS[tab]) tab = "look";
  if ($("#settingsModal").hidden) themeBackupDone = false;   // nieuw vangnet per keer dat je instellingen opent
  S.lastTab = tab;
  try { localStorage.setItem("deckstudio.settingsTab", tab); } catch {}
  $("#settingsModal").hidden = false;
  document.querySelectorAll("#settingsTabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  const body = $("#settingsBody"); body.innerHTML = "";
  SETTINGS_TABS[tab](body);
}
function closeSettings() { $("#settingsModal").hidden = true; renderAll(); }

function slider(label, min, max, step, value, fmt, onInput) {
  const out = el("span", { class: "shrink", style: { minWidth: "44px", textAlign: "right" } }, fmt(value));
  const r = el("input", { type: "range", min, max, step, value });
  r.oninput = () => { out.textContent = fmt(Number(r.value)); onInput(Number(r.value)); };
  return field(label, el("div", { class: "row" }, r, out));
}

function settingsLook(body) {
  const s = settings();
  const change = () => { saveSoon(); renderScreen(); };
  const bgPrev = el("div", { class: "bg-preview" });
  const showBg = () => {
    const url = s.background && S.assets[s.background];
    const dg = s.deck_gradient;
    bgPrev.style.backgroundImage = url ? `url("${url}")` : dg?.colors?.length ? gradientCss(dg.colors, dg.angle) : "";
    bgPrev.textContent = url || dg?.colors?.length ? "" : "Geen achtergrond";
  };
  showBg();

  const screenSel = el("select", { onchange: (e) => { s.screen = e.target.value; change(); } },
    [["800x480", "800 × 480 (5\" en 7\" schermen)"], ["1024x600", "1024 × 600 (7\" en 10\" schermen)"]]
      .map(([v, t]) => el("option", { value: v, selected: s.screen === v }, t)));

  const num = (key, min, max) => {
    const n = el("input", { type: "number", min, max, value: s[key] });
    n.onchange = () => {
      s[key] = Math.max(min, Math.min(max, parseInt(n.value) || s[key])); n.value = s[key];
      for (const p of S.cfg.pages) while (p.buttons.length < gridSize()) p.buttons.push(emptyButton());
      if (S.selected !== null && S.selected >= gridSize()) S.selected = null;
      change();
    };
    return n;
  };

  body.append(el("div", { class: "two" },
    el("div", {},
      field("Schermresolutie", screenSel),
      field("Raster (kolommen × rijen)", el("div", { class: "row" }, num("cols", 2, 8), el("span", { class: "shrink" }, "×"), num("rows", 2, 6))),
      el("div", { class: "hint" }, "Maak je het raster kleiner, dan blijven de verborgen knoppen bewaard."),
      slider("Knoppen doorzichtig", 0.2, 1, 0.05, s.button_opacity, (v) => `${Math.round(v * 100)}%`, (v) => { s.button_opacity = v; change(); }),
      slider("Ronde hoeken", 0, 40, 1, s.corner_radius, (v) => `${v}px`, (v) => { s.corner_radius = v; change(); })),
    el("div", {},
      field("Achtergrond", bgPrev),
      el("div", { class: "row", style: { marginBottom: "12px" } },
        el("button", { class: "ghost", onclick: async () => {
          const r = await api("pick_background"); if (!r) return;
          S.assets[r.asset] = r.url; s.background = r.asset; showBg(); change();
        } }, "🖼️ Afbeelding kiezen"),
        el("button", { class: "ghost", onclick: () => openBgMaker("deck") }, "🎨 Zelf maken"),
        el("button", { class: "ghost danger shrink", onclick: () => { s.background = null; s.deck_gradient = null; showBg(); change(); } }, "Verwijderen")),
      slider("Achtergrond donkerder maken", 0, 0.9, 0.05, s.background_dim, (v) => `${Math.round(v * 100)}%`, (v) => { s.background_dim = v; change(); }),
      el("div", { class: "hint" }, "De afbeelding wordt automatisch bijgesneden tot de schermgrootte."))));
}

/* ---------- Achtergrondmaker: zelf een kleurverloop maken, opslaan en gebruiken */
const BG_EXAMPLES = [
  { name: "Nachtpaars", type: "linear", angle: 135, vignette: true, stops: ["#1a1040", "#3b1d6e", "#0b0b1a"] },
  { name: "Neon", type: "linear", angle: 120, vignette: true, stops: ["#ff006e", "#8338ec", "#3a86ff"] },
  { name: "Zonsondergang", type: "linear", angle: 160, vignette: false, stops: ["#ff7b00", "#ff006e", "#2b0f3a"] },
  { name: "Oceaan", type: "radial", angle: 0, vignette: true, stops: ["#0096c7", "#023e8a", "#03045e"] },
  { name: "Bos", type: "linear", angle: 180, vignette: true, stops: ["#2d6a4f", "#081c15"] },
  { name: "Aurora", type: "conic", angle: 200, vignette: true, stops: ["#00f5d4", "#9b5de5", "#f15bb5", "#00f5d4"] },
];

/* Tekent een achtergrond-definitie op een canvas */
function drawBackground(canvas, def) {
  const ctx = canvas.getContext("2d"), w = canvas.width, h = canvas.height, cx = w / 2, cy = h / 2;
  let stops = def.stops.length > 1 ? def.stops : [def.stops[0], def.stops[0]];
  // draaiend verloop: laatste kleur terug naar de eerste, anders zie je een harde naad
  if (def.type === "conic" && stops[stops.length - 1] !== stops[0]) stops = [...stops, stops[0]];
  let g;
  if (def.type === "radial") {
    g = ctx.createRadialGradient(cx, cy, 0, cx, cy, Math.hypot(w, h) / 2);
  } else if (def.type === "conic") {
    g = ctx.createConicGradient(((def.angle || 0) - 90) * Math.PI / 180, cx, cy);
  } else {
    const a = ((def.angle || 0) - 90) * Math.PI / 180;
    const len = Math.abs(w * Math.cos(a)) + Math.abs(h * Math.sin(a));
    g = ctx.createLinearGradient(cx - Math.cos(a) * len / 2, cy - Math.sin(a) * len / 2, cx + Math.cos(a) * len / 2, cy + Math.sin(a) * len / 2);
  }
  stops.forEach((c, k) => g.addColorStop(k / (stops.length - 1), c));
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  if (def.vignette) {
    const v = ctx.createRadialGradient(cx, cy, Math.min(w, h) * 0.35, cx, cy, Math.hypot(w, h) / 2);
    v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,0.55)");
    ctx.fillStyle = v; ctx.fillRect(0, 0, w, h);
  }
}

/* target = "deck" (scherm van je deck) of "app" (Deck Studio-venster) */
function openBgMaker(target) {
  const s = settings();
  s.saved_backgrounds = s.saved_backgrounds || [];
  const [W, H] = target === "deck" ? s.screen.split("x").map(Number) : [1920, 1080];
  let def = clone(BG_EXAMPLES[0]);
  const canvas = el("canvas", { width: 480, height: Math.round(480 * H / W), style: { width: "100%", borderRadius: "10px", border: "1px solid var(--line)" } });
  const controls = el("div");
  const savedList = el("div", { class: "emoji-row" });
  const name = el("input", { type: "text", placeholder: "Naam, bv. 'Mijn paars'" });
  const close = () => wrap.remove();

  const redraw = () => drawBackground(canvas, def);
  const renderControls = () => {
    controls.innerHTML = "";
    const typeSel = el("select", { onchange: (e) => { def.type = e.target.value; renderControls(); redraw(); } },
      [["linear", "Recht verloop"], ["radial", "Rond (vanuit het midden)"], ["conic", "Draaiend"]]
        .map(([v, t]) => el("option", { value: v, selected: def.type === v }, t)));
    const stopsRow = el("div", { class: "row", style: { flexWrap: "wrap" } },
      def.stops.map((c, k) => el("div", { class: "row shrink", style: { gap: "2px" } },
        el("input", { type: "color", value: c, oninput: (e) => { def.stops[k] = e.target.value; redraw(); } }),
        def.stops.length > 2 ? el("button", { class: "ghost small", title: "Kleur weghalen", onclick: () => { def.stops.splice(k, 1); renderControls(); redraw(); } }, "✕") : null)),
      def.stops.length < 4 ? el("button", { class: "ghost small shrink", onclick: () => { def.stops.push(def.stops[def.stops.length - 1]); renderControls(); redraw(); } }, "+ kleur") : null);
    add(controls,
      field("Vorm", typeSel),
      field("Kleuren (2 tot 4)", stopsRow),
      def.type !== "radial" ? slider("Richting", 0, 360, 5, def.angle || 0, (v) => `${v}°`, (v) => { def.angle = v; redraw(); }) : null,
      el("label", { class: "check" }, el("input", { type: "checkbox", checked: !!def.vignette,
        onchange: (e) => { def.vignette = e.target.checked; redraw(); } }), "Donkere randen (vignet)"));
  };
  const renderSaved = () => {
    savedList.innerHTML = "";
    const all = [...BG_EXAMPLES.map((d) => ({ ...d, example: true })), ...s.saved_backgrounds];
    for (const d of all) {
      const thumb = el("canvas", { width: 64, height: 40, style: { borderRadius: "6px", display: "block" } });
      drawBackground(thumb, d);
      savedList.append(el("div", { style: { display: "flex", flexDirection: "column", alignItems: "center", gap: "2px" } },
        el("button", { title: d.name, style: { padding: "2px", background: "transparent" },
          onclick: () => { def = clone(d); delete def.example; name.value = d.example ? "" : d.name; renderControls(); redraw(); } }, thumb),
        el("span", { class: "hint", style: { margin: 0, fontSize: "11px" } }, d.name),
        d.example ? null : el("a", { href: "#", class: "hint", style: { margin: 0, fontSize: "11px", color: "var(--danger)" },
          onclick: (e) => { e.preventDefault(); s.saved_backgrounds = s.saved_backgrounds.filter((x) => x.id !== d.id); saveSoon(); renderSaved(); } }, "verwijderen")));
    }
  };
  const saveDef = () => {
    const n = name.value.trim();
    if (!n) return false;
    const existing = s.saved_backgrounds.find((x) => x.name === n);
    const entry = { ...clone(def), name: n, id: existing ? existing.id : Math.random().toString(16).slice(2, 10) };
    s.saved_backgrounds = existing ? s.saved_backgrounds.map((x) => (x.id === entry.id ? entry : x)) : [...s.saved_backgrounds, entry];
    saveSoon(); renderSaved();
    return true;
  };
  const use = async () => {
    saveDef();
    const big = el("canvas", { width: W, height: H });
    drawBackground(big, def);
    const b64 = big.toDataURL("image/jpeg", 0.92).split(",")[1];
    const r = await api("save_generated_background", b64, target);
    S.assets[r.asset] = r.url;
    if (target === "deck") { s.background = r.asset; renderScreen(); } else { s.app_bg = r.asset; applyTheme(); }
    saveSoon(); close();
    toast(target === "deck" ? "Achtergrond van je deck aangepast ✅" : "Achtergrond van de app aangepast ✅", "ok");
    if (!$("#settingsModal").hidden) openSettings(target === "deck" ? "look" : "app");
  };

  const wrap = el("div", { class: "modal", style: { zIndex: 60 }, onclick: (e) => { if (e.target === wrap) close(); } },
    el("div", { class: "modal-box", style: { width: "min(860px, 94vw)" } },
      el("div", { class: "modal-head" },
        el("h2", {}, target === "deck" ? "🎨 Achtergrond maken voor je deck" : "🎨 Achtergrond maken voor de app"),
        el("button", { class: "ghost", onclick: close }, "✕")),
      el("div", { class: "modal-body" },
        el("div", { class: "two" }, el("div", {}, canvas), controls),
        el("h3", {}, "Voorbeelden en jouw opgeslagen achtergronden"), savedList,
        el("div", { class: "row", style: { marginTop: "14px" } }, name,
          el("button", { class: "ghost shrink", onclick: () => { if (saveDef()) toast("💾 Opgeslagen", "ok"); else toast("Geef je achtergrond eerst een naam", "error"); } }, "💾 Opslaan"),
          el("button", { class: "shrink", onclick: use }, "✅ Gebruiken")))));
  document.body.append(wrap);
  renderControls(); renderSaved(); redraw();
}

/* ---------- App: achtergrond en kleuren van het Deck Studio-venster */
/* ---------- Thema's: kleuren van de app (effen of kleurverloop), knoppen en deck */
const solid = (id, name, bg, accent, buttons) => ({ id, name, type: "solid", colors: [bg], angle: 135, accent, buttons });
const grad = (id, name, colors, angle, accent, buttons) => ({ id, name, type: "gradient", colors, angle, accent, buttons });
const THEMES = [
  solid("paars", "Paars", "#0f111a", "#7c6cff", ["#2a2550", "#3b2f7a", "#232838", "#4b3fa8"]),
  solid("blurple", "Blurple", "#14151c", "#5865F2", ["#2b2d6e", "#3c3f99", "#23253a", "#5865f2"]),
  solid("groen", "Groen", "#0c120e", "#1DB954", ["#14301f", "#1c4a2e", "#1f2a22", "#16803c"]),
  solid("rood", "Rood", "#140c0e", "#ff4757", ["#3a1418", "#5a1d24", "#2a1c1f", "#b3303d"]),
  solid("blauw", "Blauw", "#0a1218", "#22a6f2", ["#0f2a3d", "#143d5a", "#1a2630", "#1f6fa3"]),
  solid("oranje", "Oranje", "#170f0a", "#ff8c42", ["#3d2412", "#5c3317", "#2e1f17", "#c4622a"]),
  solid("grafiet", "Grafiet", "#0b0c10", "#9aa4b2", ["#1c1f26", "#262a33", "#30353f", "#3d4350"]),
  grad("aurora", "Aurora", ["#0b2e33", "#1b1f4a", "#3b1748"], 135, "#4fd1c5", ["#13424a", "#2a2f6e", "#4a1f5e", "#1a6a6a"]),
  grad("sunset", "Zonsondergang", ["#3b1530", "#6e2433", "#a8462b"], 160, "#ff8c42", ["#5a1f3a", "#7a2e33", "#9a4a2a", "#3d1a2a"]),
  grad("neon", "Neon", ["#14063a", "#3a0a5a", "#0a2a5a"], 135, "#ff3ea5", ["#2e0e66", "#5a1478", "#123d78", "#7a1a5e"]),
  grad("diepzee", "Diepzee", ["#031c30", "#06395a", "#0a5a6e"], 180, "#38bdf8", ["#083450", "#0c4d6e", "#0e6a7a", "#062a44"]),
  grad("bos", "Bos", ["#0a1f14", "#14342a", "#1f4a2c"], 160, "#4ade80", ["#123326", "#1c4a33", "#245c3a", "#0e2a1e"]),
  grad("lavendel", "Lavendel", ["#1e1a33", "#3a2c5c", "#5a3a6e"], 135, "#c4a7ff", ["#2e2652", "#463a78", "#5e4688", "#241e40"]),
  grad("kers", "Kersenbloesem", ["#2a0f1f", "#5a1a38", "#8a2a4a"], 150, "#ff7aa8", ["#45182e", "#6a2140", "#8a2e52", "#30121f"]),
  grad("ijs", "IJs", ["#0d1b2a", "#1b2f45", "#2a4a63"], 180, "#9bd3ff", ["#172a40", "#22405a", "#2e5470", "#10203a"]),
];

/* Hoe het bolletje eruitziet: een verloop toont zichzelf; een effen (donker) thema toont
   ook zijn knopkleur, anders zijn ze allemaal bijna zwart en niet uit elkaar te houden */
const themeFill = (t) => t.type === "gradient" ? gradientCss(t.colors, t.angle)
  : `linear-gradient(135deg, ${t.buttons?.[3] || t.accent} 0%, ${t.colors[0]} 72%)`;

/* De kleuren van het thema op de app zelf toepassen */
function applyTheme() {
  const s = settings(), r = document.documentElement.style;
  const accent = s.app_accent || "#7c6cff";
  const g = s.app_gradient;
  const base = g?.colors?.[0] || s.app_bg_color || "#0f111a";
  r.setProperty("--app-bg", g?.colors?.length > 1 ? gradientCss(g.colors, g.angle) : base);
  r.setProperty("--bg", mixHex(base, "#000000", 0.25));                // invoervelden
  r.setProperty("--bg2", mixHex(base, "#ffffff", 0.05));
  r.setProperty("--panel", mixHex(base, "#ffffff", 0.07));             // vensters (instellingen)
  r.setProperty("--line", mixHex(base, "#ffffff", 0.14));
  r.setProperty("--accent", accent);
  r.setProperty("--accent2", mixHex(accent, "#ffffff", 0.3));
  const url = s.app_bg && S.assets[s.app_bg];
  const dim = s.app_bg_dim ?? 0.55;
  document.querySelector(".stage").style.background = url
    ? `linear-gradient(rgba(0,0,0,${dim}), rgba(0,0,0,${dim})), url("${url}") center / cover` : "";
}

/* Een thema toepassen: app altijd; knoppen en deck volgens de opties */
let themeBackupDone = false;
async function applyColorTheme(t) {
  const s = settings();
  const o = Object.assign({ buttons: true, mode: "vary", gradButtons: false, deck: false }, s.theme_opts || {});
  if ((o.buttons || o.deck) && !themeBackupDone) {
    themeBackupDone = true;          // één vangnet per keer dat je de instellingen opent
    await saveNow();
    try { await api("save_preset", "Kleuren voor thema-wissel"); } catch {}
  }
  if (o.buttons) {
    const isEmpty = (b) => b.action.type === "none" && !b.label && !b.icon;
    const usage = new Map();
    for (const p of S.cfg.pages) for (const b of p.buttons) {
      if (isEmpty(b)) continue;
      const k = (b.theme_src || b.bg).toLowerCase();             // oorspronkelijke kleur onthouden
      usage.set(k, (usage.get(k) || 0) + 1);
    }
    const order = [...usage.entries()].sort((a, z) => z[1] - a[1]).map(([c]) => c);
    for (const p of S.cfg.pages) for (const b of p.buttons) {
      if (isEmpty(b)) continue;
      b.theme_src = b.theme_src || b.bg;
      const k = order.indexOf(b.theme_src.toLowerCase());
      const n = t.buttons.length;
      b.bg = o.mode === "one" ? t.buttons[0] : t.buttons[k % n];
      if (o.gradButtons) b.bg2 = o.mode === "one" ? t.buttons[1] : t.buttons[(k + 1) % n]; else delete b.bg2;
      b.fg = "#ffffff";
    }
  }
  if (o.deck) {
    s.background = null;
    s.deck_gradient = { colors: t.colors.length > 1 ? t.colors : [mixHex(t.colors[0], "#ffffff", 0.06), t.colors[0]], angle: t.angle };
  }
  s.app_bg_color = t.colors[0];
  s.app_gradient = t.type === "gradient" ? { colors: t.colors, angle: t.angle } : null;
  s.app_accent = t.accent;
  s.app_bg = null;                    // een thema vervangt een achtergrondafbeelding
  s.theme_id = t.id;
  saveSoon(); applyTheme(); renderScreen();
  if (!$("#settingsModal").hidden && S.lastTab === "theme") openSettings("theme");
}

function settingsTheme(body) {
  const s = settings();
  s.theme_opts = Object.assign({ buttons: true, mode: "vary", gradButtons: false, deck: false }, s.theme_opts || {});
  const o = s.theme_opts;
  const opt = (key, label) => el("label", { class: "check" },
    el("input", { type: "checkbox", checked: !!o[key], onchange: (e) => { o[key] = e.target.checked; saveSoon(); openSettings("theme"); } }), label);
  const dot = (t, onRemove = null) => el("div", { class: `theme-item${s.theme_id === t.id ? " selected" : ""}` },
    el("button", { class: `theme-dot${s.theme_id === t.id ? " selected" : ""}`, title: t.name,
      style: { background: themeFill(t) }, onclick: () => applyColorTheme(t) }),
    el("span", {}, t.name),
    onRemove ? el("span", { class: "remove", onclick: onRemove }, "verwijderen") : null);
  const own = (S.library?.themes || []).filter((t) => t.colors);

  body.append(
    el("div", { class: "theme-section" },
      el("h3", {}, "Effen kleuren"),
      el("div", { class: "theme-dots" }, THEMES.filter((t) => t.type === "solid").map((t) => dot(t)))),
    el("div", { class: "theme-section" },
      el("h3", {}, "Kleurverlopen"),
      el("div", { class: "theme-dots" }, THEMES.filter((t) => t.type === "gradient").map((t) => dot(t)))),
    own.length ? el("div", { class: "theme-section" },
      el("h3", {}, "Mijn thema's"),
      el("div", { class: "theme-dots" }, own.map((t) => dot(t, async () => {
        S.library = await api("library_remove", "themes", t.id); openSettings("theme");
      })))) : el("span"),
    el("div", { class: "box theme-options" },
      el("b", {}, "Wat verandert er mee?"),
      el("div", { class: "hint", style: { margin: 0 } }, "De app zelf verandert altijd. Daarnaast kun je kiezen:"),
      opt("buttons", "De achtergrond van al mijn knoppen"),
      o.buttons ? el("div", { style: { marginLeft: "24px", display: "flex", flexDirection: "column", gap: "6px" } },
        el("select", { onchange: (e) => { o.mode = e.target.value; saveSoon(); } },
          el("option", { value: "vary", selected: o.mode === "vary" }, "Variatie behouden: elke kleur wordt een themakleur"),
          el("option", { value: "one", selected: o.mode === "one" }, "Alle knoppen dezelfde kleur")),
        opt("gradButtons", "Knoppen met een kleurverloop")) : null,
      opt("deck", "Het scherm van mijn deck (achtergrond)"),
      el("div", { class: "hint", style: { margin: 0 } },
        "Verander je ook knoppen of het deck, dan wordt je setup de eerste keer bewaard als preset 'Kleuren voor thema-wissel', zodat je altijd terug kunt.")),
    el("h3", {}, "➕ Eigen thema maken"),
    themeMaker(() => openSettings("theme")));
  settingsAppImage(body);
}

/* Eigen thema: effen of kleurverloop (2-3 kleuren), richting en accentkleur, met live voorbeeld */
function themeMaker(onSaved) {
  const s = settings();
  const t = { type: "gradient", colors: ["#1b1f4a", "#3b1748"], angle: 135, accent: s.app_accent || "#7c6cff" };
  const preview = el("div", { class: "theme-maker-preview" });
  const controls = el("div", { style: { flex: 1, display: "flex", flexDirection: "column", gap: "8px" } });
  const name = el("input", { type: "text", placeholder: "Naam van je thema" });
  const autoButtons = () => {
    const c = t.colors;
    return [mixHex(c[0], "#ffffff", 0.12), mixHex(c[c.length - 1], "#ffffff", 0.12), mixHex(c[0], "#000000", 0.15), mixHex(c[Math.min(1, c.length - 1)], "#ffffff", 0.22)];
  };
  const draw = () => {
    preview.style.background = gradientCss(t.type === "solid" ? [t.colors[0]] : t.colors, t.angle);
    preview.style.boxShadow = `inset 0 0 0 1px #ffffff26, 0 0 0 4px ${t.accent}55`;
  };
  const render = () => {
    controls.innerHTML = "";
    add(controls,
      el("div", { class: "row" },
        el("select", { onchange: (e) => { t.type = e.target.value; if (t.type === "solid") t.colors = [t.colors[0]]; else if (t.colors.length < 2) t.colors.push(mixHex(t.colors[0], "#ffffff", 0.3)); render(); } },
          el("option", { value: "gradient", selected: t.type === "gradient" }, "Kleurverloop"),
          el("option", { value: "solid", selected: t.type === "solid" }, "Effen kleur")),
        el("div", { class: "row shrink", style: { gap: "4px" } },
          t.colors.map((c, k) => el("input", { type: "color", value: c, oninput: (e) => { t.colors[k] = e.target.value; draw(); } })),
          t.type === "gradient" && t.colors.length < 3 ? el("button", { class: "ghost small", onclick: () => { t.colors.push(t.colors[t.colors.length - 1]); render(); } }, "+") : null,
          t.type === "gradient" && t.colors.length > 2 ? el("button", { class: "ghost small", onclick: () => { t.colors.pop(); render(); } }, "−") : null)),
      t.type === "gradient" ? slider("Richting", 0, 360, 5, t.angle, (v) => `${v}°`, (v) => { t.angle = v; draw(); }) : null,
      el("div", { class: "row" },
        el("input", { type: "color", value: t.accent, oninput: (e) => { t.accent = e.target.value; draw(); } }),
        el("span", { class: "hint", style: { margin: 0 } }, "accentkleur (knoppen, selectie)")),
      el("div", { class: "row" }, name,
        el("button", { class: "ghost small shrink", onclick: () => applyColorTheme({ ...t, id: "probeer", name: "Probeersel", buttons: autoButtons() }) }, "👀 Probeer"),
        el("button", { class: "small shrink", onclick: async () => {
          if (!name.value.trim()) return toast("Geef je thema een naam", "error");
          S.library = await api("library_add", "themes", { ...t, name: name.value.trim(), buttons: autoButtons() });
          toast(`💾 Thema '${name.value.trim()}' opgeslagen`, "ok"); onSaved();
        } }, "💾 Opslaan")));
    draw();
  };
  render();
  return el("div", { class: "box row", style: { alignItems: "flex-start", gap: "16px" } }, preview, controls);
}

/* Achtergrondafbeelding van de app (onderaan het tabblad Thema) */
function settingsAppImage(body) {
  const s = settings();
  const change = () => { saveSoon(); applyTheme(); };
  const prev = el("div", { class: "bg-preview" });
  const showPrev = () => {
    const url = s.app_bg && S.assets[s.app_bg];
    prev.style.backgroundImage = url ? `url("${url}")` : "";
    prev.style.backgroundColor = "var(--bg)";
    prev.textContent = url ? "" : "Geen afbeelding (het thema wordt gebruikt)";
  };
  showPrev();
  body.append(
    el("h3", {}, "🖼️ Afbeelding als achtergrond van de app"),
    el("div", { class: "two" },
      el("div", {},
        field("Achtergrondafbeelding", prev),
        el("div", { class: "row" },
          el("button", { class: "ghost", onclick: async () => {
            const r = await api("pick_app_background"); if (!r) return;
            S.assets[r.asset] = r.url; s.app_bg = r.asset; change(); showPrev();
          } }, "🖼️ Afbeelding kiezen"),
          el("button", { class: "ghost", onclick: () => openBgMaker("app") }, "🎨 Zelf maken"),
          el("button", { class: "ghost danger shrink", onclick: () => { s.app_bg = null; change(); showPrev(); } }, "Verwijderen"))),
      el("div", {},
        slider("Afbeelding donkerder maken", 0, 0.9, 0.05, s.app_bg_dim ?? 0.55, (v) => `${Math.round(v * 100)}%`,
          (v) => { s.app_bg_dim = v; change(); }),
        el("div", { class: "hint" }, "Een afbeelding komt bovenop de kleuren van je thema. Kies je daarna een thema, dan verdwijnt de afbeelding weer."))));
}

/* ---------- Widgets: instellingen (plaats voor het weer) + snel toevoegen */
function settingsWidgets(body) {
  const s = settings();
  const place = s.weather_place;
  const input = el("input", { type: "text", placeholder: "Typ je gemeente of stad", value: place ? place.name : "" });
  const results = el("div", { class: "app-list" });
  const search = async () => {
    results.innerHTML = "";
    const list = await api("search_places", input.value);
    if (!list.length) results.append(el("div", { class: "hint" }, "Niets gevonden. Probeer een andere schrijfwijze."));
    for (const p of list) {
      results.append(el("button", { onclick: () => {
        s.weather_place = { name: p.name, label: p.label, lat: p.lat, lon: p.lon };
        saveSoon(); S.widgets.weather = null; S.lastWeather = 0;
        setTimeout(() => pollWidgets(true), 400);
        toast(`📍 ${p.label}`, "ok"); openSettings("widgets");
      } }, p.label));
    }
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") search(); });

  const addBtn = (type, span, label) => el("button", { class: "ghost small", onclick: () => addWidget(type, span) }, label);
  body.append(
    el("div", { class: "help" }, "Widgets staan alleen aan als je ze zelf op een knop zet. Staat er geen widget op je deck, dan haalt de app ook niets op. ",
      "Je zet er een neer met de knoppen hieronder, of via een knop → Actie → Widget."),
    el("div", { class: "two" },
      el("div", { class: "box" },
        el("h3", {}, "☀️ Weer"),
        field("Plaats", el("div", { class: "row" }, input, el("button", { class: "small shrink", onclick: search }, "Zoeken"))),
        el("div", { class: "hint" }, place ? `Nu: 📍 ${place.label || place.name}` : "Nog geen plaats gekozen."),
        results,
        el("div", { class: "row", style: { marginTop: "8px" } }, addBtn("weather", 2, "➕ Zet op deze pagina (2 breed)"), addBtn("weather", 1, "➕ Klein (1 vakje)")),
        el("div", { class: "hint", style: { marginTop: "8px" } }, "Weerdata: Open-Meteo (gratis, zonder account). Alleen de plaats die je hier kiest wordt verstuurd.")),
      el("div", { class: "box" },
        el("h3", {}, "💻 Pc-status"),
        el("div", { class: "hint" }, "Hoe druk je processor en geheugen het hebben. Handig tijdens het gamen of streamen."),
        el("div", { class: "row" }, addBtn("pc_stats", 2, "➕ Zet op deze pagina (2 breed)"), addBtn("pc_stats", 1, "➕ Klein (1 vakje)")))),
    el("div", { class: "help", style: { marginTop: "12px" } },
      "💡 Alle widgets (ook klok, albumhoes, temperaturen, to-do en je eigen widgets) vind je in de ", el("b", {}, "widget-galerij"),
      " rechts naast je deck: klik op een lege plek naast het deck of op 🧩 Widgets bovenaan, en sleep ze erop."));
}

/* ---------- Widget-presets voor de galerij (slepen of klikken) */
const WIDGET_PRESETS = [
  { type: "clock", span: 2, rows: 1, icon: "🕒", name: "Klok + datum", desc: "Tijd met seconden en de datum" },
  { type: "now_playing", span: 3, rows: 1, icon: "🎵", name: "Nu aan het spelen", desc: "Banner met hoes en voortgang" },
  { type: "now_playing", span: 2, rows: 2, icon: "💿", name: "Albumhoes (groot)", desc: "Grote hoes of video-thumbnail" },
  { type: "weather", span: 2, rows: 1, icon: "☀️", name: "Weer", desc: "Temperatuur, min/max, regen" },
  { type: "pc_stats", span: 2, rows: 2, icon: "💻", name: "CPU, GPU en RAM", desc: "Hoe druk je pc het heeft" },
  { type: "temps", span: 2, rows: 1, icon: "🌡️", name: "Temperaturen", desc: "CPU- en GPU-temperatuur" },
  { type: "todo", span: 2, rows: 2, icon: "✅", name: "To-do-lijstje", desc: "Afvinken met een tik" },
  { type: "calendar", span: 2, rows: 4, icon: "📅", name: "Agenda vandaag", desc: "Je afspraken van vandaag (Google Agenda, …)" },
];

/* '+ Pagina': lege pagina, of een opgeslagen pagina-preset (toevoegen of de huidige vervangen) */
function openPageDialog() {
  const close = () => wrap.remove();
  const newId = () => Math.random().toString(16).slice(2, 12);
  const fitButtons = (btns) => {           // pagina-preset passend maken voor het huidige raster
    const out = clone(btns).slice(0, gridSize());
    while (out.length < gridSize()) out.push(emptyButton());
    return out;
  };
  const addPage = async (name, buttons) => {
    const p = { id: newId(), name, buttons };
    S.cfg.pages.push(p); S.pageId = p.id; S.selected = null; saveSoon(); close(); renderAll(); pollWidgets(true);
    toast(`📄 Pagina '${name}' toegevoegd`, "ok");
  };
  const list = el("div", { style: { display: "flex", flexDirection: "column", gap: "6px" } });
  const fill = () => {
    list.innerHTML = "";
    const presetsP = S.library?.pages || [];
    if (!presetsP.length) list.append(el("div", { class: "hint" }, "Nog geen pagina-presets. Gebruik '💾 Pagina opslaan als preset' onder je deck."));
    for (const x of presetsP) {
      const n = x.page.buttons.filter((b) => b.action.type !== "none" || b.label || b.icon).length;
      list.append(el("div", { class: "box row", style: { margin: 0 } },
        el("div", {}, el("b", {}, x.name), el("div", { class: "hint", style: { margin: 0 } }, `${n} knoppen/widgets`)),
        el("button", { class: "small shrink", onclick: async () => {
          const name = await ask("Naam van de nieuwe pagina", x.name); if (name) addPage(name, fitButtons(x.page.buttons));
        } }, "➕ Als nieuwe pagina"),
        el("button", { class: "ghost small shrink", onclick: async () => {
          if (!(await ask(`Pagina '${page().name}' vervangen door '${x.name}'?`, "", { confirmOnly: true, okText: "Vervangen", danger: true }))) return;
          page().buttons = fitButtons(x.page.buttons); S.selected = null; saveSoon(); close(); renderAll(); pollWidgets(true);
          toast(`🔁 '${page().name}' vervangen door '${x.name}'`, "ok");
        } }, "🔁 Deze pagina vervangen"),
        el("button", { class: "ghost small danger shrink", title: "Preset verwijderen", onclick: async () => {
          S.library = await api("library_remove", "pages", x.id); fill();
        } }, "✕")));
    }
  };
  const wrap = el("div", { class: "modal", onclick: (e) => { if (e.target === wrap) close(); } },
    el("div", { class: "modal-box", style: { width: "620px" } },
      el("div", { class: "modal-head" }, el("h2", {}, "📄 Pagina toevoegen"), el("button", { class: "ghost", onclick: close }, "✕")),
      el("div", { class: "modal-body" },
        el("button", { onclick: async () => {
          const name = await ask("Naam van de nieuwe pagina", `Pagina ${S.cfg.pages.length + 1}`); if (name) addPage(name, pageTemplate());
        } }, "➕ Nieuwe pagina (met banner, mediaknoppen en klok)"),
        el("h3", {}, "💾 Pagina-presets"), list)));
  document.body.append(wrap);
  fill();
}

/* Standaardknoppen voor de galerij (algemeen, voor iedereen bruikbaar) */
function presetButton(label, emoji, bg, type, extra = {}) {
  const b = emptyButton();
  b.label = label; b.icon = { kind: "emoji", value: emoji }; b.bg = bg;
  setActionType(b, type);
  Object.assign(b.action, extra);
  return b;
}
const BUTTON_PRESETS = () => [
  presetButton("Mute", "🎙️", "#5865F2", "discord_mute"),
  presetButton("Deafen", "🎧", "#5865F2", "discord_deafen"),
  presetButton("Vorige", "⏮️", "#2b2f45", "media", { key: "prev" }),
  presetButton("Pauze", "⏯️", "#2b2f45", "media", { key: "play_pause" }),
  presetButton("Volgende", "⏭️", "#2b2f45", "media", { key: "next" }),
  presetButton("Volume +", "🔊", "#2b2f45", "media", { key: "volume_up" }),
  presetButton("Volume -", "🔉", "#2b2f45", "media", { key: "volume_down" }),
  presetButton("Geluid uit", "🔇", "#2b2f45", "media", { key: "volume_mute" }),
  presetButton("Stop sounds", "⏹️", "#e67e22", "stop_sounds"),
  presetButton("Geluid", "🔊", "#9b59b6", "sound"),
  presetButton("Sneltoets", "⌨️", "#1f2335", "hotkey", { keys: "" }),
  presetButton("App openen", "🚀", "#1f2335", "open", { target: "" }),
  presetButton("Tekst typen", "💬", "#1f2335", "text", { text: "" }),
];

async function refreshLibrary() {
  try { S.library = await api("library_get"); } catch { S.library = { buttons: [], pages: [], themes: [] }; }
}

/* Huidige knop bewaren als preset in je bibliotheek */
async function saveButtonPreset(b) {
  const name = await ask("Naam voor deze knop-preset", b.label || "Mijn knop");
  if (!name) return;
  const copyB = clone(b);
  S.library = await api("library_add", "buttons", { name, button: copyB });
  toast(`⭐ '${name}' staat bij 'Mijn knoppen' in de galerij (🧩 Widgets)`, "ok");
}

/* Vrij = leeg vakje dat niet onder een andere tegel ligt */
function blockFree(start, cs, rs) {
  const { cols, rows } = settings(), btns = page().buttons, occ = layout().occ;
  const r0 = Math.floor(start / cols), c0 = start % cols;
  if (c0 + cs > cols || r0 + rs > rows) return false;
  for (let y = 0; y < rs; y++) for (let x = 0; x < cs; x++) {
    const i = (r0 + y) * cols + c0 + x, b = btns[i];
    if (occ[i] !== i || b.action.type !== "none" || b.label || b.icon) return false;
  }
  return true;
}

function buttonForWidget(spec) {
  const b = emptyButton();
  b.span = spec.span; b.rows = spec.rows;
  setActionType(b, spec.type);
  if (spec.type === "custom") {
    b.action.widget = spec.widget;
    const info = S.customList.find((w) => w.id === spec.widget);
    b.action.settings = Object.fromEntries((info?.settings || []).map((x) => [x.key, x.default ?? ""]));
  }
  return b;
}

/* Widget neerzetten op vakje i (slepen) of op het eerste vrije plekje (i = null) */
function placeWidget(spec, i = null) {
  let slot = i;
  if (slot === null) {
    for (let k = 0; k < gridSize() && slot === null; k++) if (blockFree(k, spec.span, spec.rows)) slot = k;
    if (slot === null) return toast(`Geen ${spec.span}×${spec.rows} vrije vakjes op deze pagina`, "error");
  } else if (!blockFree(slot, spec.span, spec.rows)) {
    return toast(`Hier is geen plek: deze widget heeft ${spec.span}×${spec.rows} lege vakjes nodig`, "error");
  }
  page().buttons[slot] = spec.button ? clone(spec.button) : buttonForWidget(spec);
  saveSoon(); S.selected = slot;
  if (!$("#settingsModal").hidden) closeSettings();
  renderAll(); pollWidgets(true);
  toast(`${spec.icon || "🧩"} ${spec.name || "Widget"} toegevoegd`, "ok");
}

/* oude aanroep (instellingen → widgets) */
function addWidget(type, span, rows = 1) {
  const p = WIDGET_PRESETS.find((w) => w.type === type) || {};
  placeWidget({ ...p, type, span, rows });
}

/* Paneel rechts als er niets geselecteerd is en de galerij dicht is */
function renderPanelHint() {
  const box = $("#panelEmpty");
  box.innerHTML = "";
  box.classList.add("hint-mode");
  add(box,
    el("div", { class: "big" }, "👈"),
    el("p", {}, "Kies een knop op je deck om hem in te stellen."),
    el("button", { class: "ghost", onclick: () => { S.galleryOpen = true; renderEditor(); } }, "🧩 Widgets toevoegen"));
}

function toggleGallery(open = !S.galleryOpen) {
  S.galleryOpen = open;
  if (open) { if (S.mode !== "edit") setMode("edit"); S.selected = null; renderScreen(); }
  renderEditor();
}

/* De galerij in het paneel rechts (opent via de knop 🧩 Widgets) */
function renderGallery() {
  const box = $("#panelEmpty");
  box.innerHTML = "";
  box.classList.remove("hint-mode");
  const card = (spec, onRemove = null) => {
    const iconEl = spec.iconImg ? el("img", { src: spec.iconImg, style: { width: "26px", height: "26px", objectFit: "contain" } }) : (spec.icon || "🧩");
    const c = el("div", { class: "w-card", draggable: "true", title: "Sleep naar een leeg vakje, of klik om toe te voegen" },
      el("div", { class: "w-card-icon", style: spec.bg ? { background: spec.bg, borderRadius: "8px" } : {} }, iconEl),
      el("div", { class: "w-card-text" }, el("b", {}, spec.name), el("span", {}, spec.error ? "⚠️ fout in het bestand" : spec.desc || "")),
      onRemove ? el("button", { class: "ghost small shrink", title: "Uit je bibliotheek verwijderen", onclick: (e) => { e.stopPropagation(); onRemove(); } }, "✕")
        : el("span", { class: "w-card-size" }, `${spec.span}×${spec.rows}`));
    c.addEventListener("dragstart", (e) => {
      e.dataTransfer.setData("application/x-deck-widget", JSON.stringify(spec));
      e.dataTransfer.effectAllowed = "copy";
    });
    c.addEventListener("click", () => S.mode === "edit" ? placeWidget(spec) : toast("Zet de app op ✏️ Bewerken om widgets toe te voegen"));
    return c;
  };
  add(box,
    el("div", { class: "row", style: { justifyContent: "space-between", marginBottom: "4px" } },
      el("h3", { style: { margin: 0, flex: "none" } }, "🧩 Widgets & knoppen"),
      el("button", { class: "ghost small shrink", title: "Sluiten", onclick: () => toggleGallery(false) }, "✕")),
    el("div", { class: "hint" }, "Sleep een widget naar een leeg plekje op je deck, of klik erop. Klik op een knop op het deck om hem aan te passen."),
    WIDGET_PRESETS.map(card),
    el("h3", {}, "✨ Eigen widgets"),
    S.customList.length ? S.customList.map((w) => card({ type: "custom", widget: w.id, span: w.span, rows: w.rows,
      icon: w.icon, name: w.name, error: w.error, desc: w.id })) : el("div", { class: "hint" }, "Nog geen eigen widgets."),
    el("div", { class: "panel-actions" },
      el("button", { class: "small", onclick: newCustomWidget }, "➕ Eigen widget maken"),
      el("button", { class: "ghost small", onclick: () => refreshCustomWidgets(true) }, "🔄 Herladen"),
      el("button", { class: "ghost small", onclick: () => api("open_widget_folder") }, "📂 Map")),
    el("h3", {}, "🔘 Knoppen"),
    BUTTON_PRESETS().map((b) => card(buttonSpec(b, b.label, S.actionTypes[b.action.type] || ""))),
    el("h3", {}, "⭐ Mijn knoppen"),
    (S.library?.buttons || []).length
      ? S.library.buttons.map((x) => card(buttonSpec(x.button, x.name, S.actionTypes[x.button.action.type] || ""), async () => {
          S.library = await api("library_remove", "buttons", x.id); renderGallery();
        }))
      : el("div", { class: "hint" }, "Nog leeg. Klik op een knop op je deck en kies '⭐ Opslaan als knop-preset'."));
}

/* Een opgeslagen knop klaarmaken voor de galerij */
function buttonSpec(b, name, desc) {
  const img = b.icon?.kind === "image" ? S.assets[b.icon.asset] : null;
  return { kind: "button", button: clone(b), name, desc, span: b.span || 1, rows: b.rows || 1, bg: b.bg,
           icon: b.icon?.kind === "emoji" ? b.icon.value : "🔘", iconImg: img };
}

async function newCustomWidget() {
  const name = await ask("Naam van je nieuwe widget", "Mijn widget");
  if (!name) return;
  const r = await api("create_custom_widget", name);
  toast(`✨ '${r.id}' gemaakt en geopend in ${r.editor}. Pas hem aan, sla op en klik op 🔄 Herladen.`, "ok");
  await refreshCustomWidgets();
}

/* ---------- Presets: hele setup opslaan en terugzetten */
async function settingsPresets(body) {
  const name = el("input", { type: "text", placeholder: "Naam, bv. 'Gaming' of 'School'" });
  const list = el("div", { style: { display: "flex", flexDirection: "column", gap: "6px", marginTop: "10px" } });
  const save = async () => {
    if (!name.value.trim()) return toast("Geef de preset een naam", "error");
    await saveNow();
    const saved = await api("save_preset", name.value.trim());
    toast(`💾 '${saved}' opgeslagen`, "ok"); openSettings("presets");
  };
  name.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });
  body.append(
    el("div", { class: "help" }, "Een preset bewaart je hele setup: alle pagina's, knoppen, achtergronden, widgets en instellingen. ",
      "Zo kun je wisselen tussen bv. een gaming- en een schoolopstelling. Bij het laden wordt wat er nu staat eerst bewaard als 'Automatische backup'."),
    field("Huidige setup opslaan als preset", el("div", { class: "row" }, name, el("button", { class: "shrink", onclick: save }, "💾 Opslaan"))),
    el("h3", {}, "Opgeslagen presets"), list,
    el("h3", {}, "🎁 Delen met vrienden"),
    el("div", { class: "two" },
      el("div", { class: "box" },
        el("b", {}, "📦 Setup als bestand"),
        el("div", { class: "hint" }, "Je knoppen, pagina's, achtergronden, geluiden en eigen widgets in één .deckstudio-bestand. ",
          "Persoonlijke dingen (je woonplaats, geluidsapparaten, snelkoppeling) gaan niet mee."),
        el("div", { class: "row" },
          el("button", { class: "small", onclick: async () => {
            await saveNow();
            const r = await api("export_setup"); if (!r) return;
            toast(`📦 Opgeslagen (${r.size_kb} kB, ${r.assets} afbeeldingen/geluiden${r.widgets ? `, ${r.widgets} widgets` : ""})`, "ok");
          } }, "📤 Exporteren"),
          el("button", { class: "ghost small", onclick: importSetup }, "📥 Importeren"))),
      el("div", { class: "box" },
        el("b", {}, "🎁 De app zelf (deelpakket)"),
        el("div", { class: "hint" }, "Maakt een .zip met Deck Studio, zonder jouw instellingen. Je vriend pakt hem uit en start DeckStudio.exe; er staat een LEES MIJ in met uitleg."),
        el("button", { class: "small", onclick: async (e) => {
          const btn = e.currentTarget; btn.disabled = true; btn.textContent = "⏳ Inpakken… (even geduld)";
          try {
            const r = await api("make_share_package");
            if (r) toast(`🎁 Deelpakket klaar: ${r.size_mb} MB`, "ok");
          } finally { btn.disabled = false; btn.textContent = "🎁 Deelpakket maken"; }
        } }, "🎁 Deelpakket maken"))));
  const presets = await api("list_presets");
  if (!presets.length) list.append(el("div", { class: "hint" }, "Nog geen presets."));
  for (const p of presets) {
    const when = new Date(p.saved * 1000).toLocaleString("nl-BE", { dateStyle: "medium", timeStyle: "short" });
    list.append(el("div", { class: "box row", style: { margin: 0 } },
      el("div", {}, el("b", {}, p.name), el("div", { class: "hint", style: { margin: 0 } }, `${p.pages} pagina's · ${when}`)),
      el("button", { class: "small shrink", onclick: async () => {
        if (!(await ask(`Preset '${p.name}' laden?`, "", { confirmOnly: true, okText: "Laden" }))) return;
        await saveNow();
        const st = await api("load_preset", p.name);
        S.cfg = st.config; S.assets = st.assets; S.toggles = st.toggles; S.widgets = {};
        S.pageId = S.cfg.pages[0].id; S.selected = null;
        applyTheme(); closeSettings(); pollWidgets(true);
        toast(`✅ '${p.name}' geladen`, "ok");
      } }, "Laden"),
      el("button", { class: "ghost small danger shrink", onclick: async () => {
        if (!(await ask(`Preset '${p.name}' verwijderen?`, "", { confirmOnly: true, okText: "Verwijderen", danger: true }))) return;
        await api("delete_preset", p.name); openSettings("presets");
      } }, "🗑️")));
  }
}

/* Een .deckstudio-bestand importeren: komt bij de presets, er wordt niets overschreven */
async function importSetup() {
  const info = await api("pick_setup_file");
  if (!info) return;
  let allow = false;
  if (info.widgets.length) {
    allow = await ask(`Deze setup bevat ${info.widgets.length} eigen widget(s): ${info.widgets.join(", ")}. ` +
      "Eigen widgets zijn stukjes code die op je pc draaien. Alleen toestaan als je de afzender vertrouwt.", "",
      { confirmOnly: true, okText: "Widgets toestaan" });
  }
  const name = await ask("Naam voor deze preset", info.name);
  if (!name) return;
  const saved = await api("import_setup", info.path, name, !!allow);
  await refreshCustomWidgets();
  toast(`📥 '${saved}' staat bij je presets (${info.pages.length} pagina's). Klik op Laden om hem te gebruiken.`, "ok");
  openSettings("presets");
}

/* Wacht niet op de vertraagde opslag, maar sla nu meteen op */
async function saveNow() {
  clearTimeout(saveTimer);
  handleStale(await api("save_config", S.cfg));
}

function settingsDiscord(body) {
  const s = settings();
  const block = (title, key) => el("div", { class: "box" },
    field(title, hotkeyInput(s[key], (v) => { s[key] = v; saveSoon(); })),
    el("button", { class: "ghost small", onclick: async () => {
      await api("send_keys_later", s[key], 3);
      toast("Over 3 seconden druk ik de sneltoets in… klik nu in Discord op het opneemveld!", "ok");
    } }, "⏱ Druk deze toets over 3 sec in"));

  body.append(
    el("div", { class: "help", html: `
      <b>Eenmalig instellen in Discord</b>
      <ol>
        <li>Open Discord → <b>Gebruikersinstellingen</b> (tandwiel) → <b>Sneltoetsen</b> → <b>Een sneltoets toevoegen</b>.</li>
        <li>Kies bij Actie <b>Dempen in-/uitschakelen</b>.</li>
        <li>Klik hieronder op <b>Druk deze toets over 3 sec in</b>, en klik binnen 3 seconden in Discord op het veld <b>Sneltoets opnemen</b>.</li>
        <li>Doe hetzelfde voor <b>Geluid uit in-/uitschakelen</b> (deafen) met de tweede toets.</li>
      </ol>
      Discord-sneltoetsen werken ook als Discord op de achtergrond staat.` }),
    el("div", { class: "two" }, block("Mute-sneltoets", "discord_mute_keys"), block("Deafen-sneltoets", "discord_deafen_keys")),
    el("div", { class: "hint" }, "We gebruiken standaard F13 en F14: die heeft je toetsenbord niet, dus ze botsen nooit met andere sneltoetsen."));
}

function settingsSound(body) {
  const s = settings();
  const devSel = (key, firstLabel) => {
    const sel = el("select", { onchange: (e) => { s[key] = e.target.value || null; saveSoon(); } },
      el("option", { value: "" }, firstLabel),
      S.devices.outputs.map((d) => el("option", { value: d, selected: s[key] === d }, d)));
    return sel;
  };

  body.append(
    ...(!S.features.sound ? [el("div", { class: "help", style: { borderColor: "var(--danger)" } }, "De geluidslibraries ontbreken, dus het soundboard werkt nog niet.")] : []),
    el("div", { class: "two" },
      el("div", {},
        field("Waar hoor jij het geluid?", devSel("sound_monitor_device", "Standaard-uitgang van Windows")),
        field("Geluid naar Discord sturen via", devSel("sound_discord_device", "Niet naar Discord sturen")),
        slider("🎧 Volume voor jezelf", 0, 1.5, 0.05, s.sound_volume_me ?? s.sound_volume, (v) => `${Math.round(v * 100)}%`, (v) => { s.sound_volume_me = v; saveSoon(); }),
        slider("📞 Volume voor de mensen in de call", 0, 1.5, 0.05, s.sound_volume_call ?? s.sound_volume, (v) => `${Math.round(v * 100)}%`, (v) => { s.sound_volume_call = v; saveSoon(); }),
        el("div", { class: "hint" }, "Zet een schuifje op 0% om de geluiden alleen voor jezelf of alleen voor de call af te spelen. Elk geluid heeft daarnaast nog een eigen volume bij de knop zelf."),
        el("div", { class: "row" },
          el("button", { class: "ghost small", onclick: async () => { await api("test_discord_sound"); toast("Ding-dong verstuurd naar de Discord-uitgang", "ok"); } }, "🔔 Test via Discord"),
          el("button", { class: "ghost small", onclick: async () => { await refreshDevices(); openSettings("sound"); toast("Lijst ververst"); } }, "🔄 Lijst verversen"))),
      el("div", { class: "help", html: `
        <b>Zo horen je Discord-vrienden je soundboard</b>
        <p style="margin:6px 0">Discord hoort alleen je microfoon. Het soundboard moet zijn geluid dus naar een <b>virtuele microfoon</b> sturen die Discord als invoer gebruikt.</p>
        <b>Heb je audiosoftware met een eigen virtuele microfoon?</b> (bv. SteelSeries Sonar, Voicemeeter, NVIDIA Broadcast)
        <ol>
          <li>Kies hiernaast bij <i>Geluid naar Discord</i> de virtuele microfoon van die software.</li>
          <li>Kies in Discord → Spraak en video → <b>Invoerapparaat</b> diezelfde virtuele microfoon.</li>
        </ol>
        <b>Anders: de gratis VB-Audio Virtual Cable</b> (vb-audio.com/Cable)
        <ol>
          <li>Installeer hem en herstart je pc.</li>
          <li>Kies hiernaast bij <i>Geluid naar Discord</i>: <code>CABLE Input</code>.</li>
          <li>Laat je microfoon meeluisteren: Windows-instellingen → Geluid → <b>Meer geluidsinstellingen</b> → tab <b>Opnemen</b> → je microfoon → Eigenschappen → tab <b>Luisteren</b> → vink <b>Naar dit apparaat luisteren</b> aan → kies <code>CABLE Input</code>.</li>
          <li>In Discord → Spraak en video → <b>Invoerapparaat</b>: <code>CABLE Output</code>.</li>
        </ol>
        <b>Testen:</b> klik in Discord op <b>Laten we testen</b> (microfoontest) en druk hier op <b>🔔 Test via Discord</b>. Hoor je een ding-dong, dan werkt het. 🎉` })));
}

function settingsKnobs(body) {
  const s = settings();
  s.knobs.forEach((k, i) => {
    const listId = `knob-apps-${i}`;
    const save = () => { saveSoon(); renderKnobs(); };
    const name = el("input", { type: "text", value: k.name }); name.oninput = () => { k.name = name.value; save(); };
    const type = el("select", { onchange: (e) => { k.type = e.target.value; save(); openSettings("knobs"); } },
      Object.entries(S.knobTypes).map(([v, t]) => el("option", { value: v, selected: v === k.type }, t)));
    const pressVal = k.press?.type === "media" ? `media:${k.press.key}` : k.press?.type || "none";
    const press = el("select", { onchange: (e) => {
      const v = e.target.value;
      k.press = v.startsWith("media:") ? { type: "media", key: v.slice(6) } : v === "app_mute" ? { type: "app_mute", app: k.app } : { type: v };
      save();
    } }, Object.entries(KNOB_PRESS).map(([v, t]) => el("option", { value: v, selected: v === pressVal }, t)));

    const extra = [];
    if (k.type === "app_volume") {
      const app = el("input", { type: "text", value: k.app, list: listId, placeholder: "Spotify.exe" });
      app.oninput = () => { k.app = app.value; if (k.press?.type === "app_mute") k.press.app = app.value; save(); };
      extra.push(field("Programma", app, el("datalist", { id: listId }, S.devices.apps.map((n) => el("option", { value: n })))));
    }
    if (k.type === "app_volume" || k.type === "master_volume") {
      extra.push(slider("Stapgrootte per klikje", 1, 10, 1, k.step || 4, (v) => `${v}%`, (v) => { k.step = v; save(); }));
    }
    if (k.type === "hotkeys") {
      extra.push(field("Linksom draaien", hotkeyInput(k.left_keys, (v) => { k.left_keys = v; save(); })));
      extra.push(field("Rechtsom draaien", hotkeyInput(k.right_keys, (v) => { k.right_keys = v; save(); })));
    }
    body.append(el("div", { class: "box" },
      el("div", { class: "two" },
        el("div", {}, field("Naam", name), field("Draaien", type)),
        el("div", {}, field("Indrukken", press), ...extra))));
  });
  body.append(el("div", { class: "hint" }, "Tip: in ▶ Testen-modus kun je met je muiswiel over een draaiknop scrollen om hem te proberen."));
}

function settingsShortcut(body) {
  const s = settings();
  let iconAsset = s.shortcut_icon;
  const prev = el("div", { class: "logo-preview" });
  const showLogo = () => {
    prev.innerHTML = "";
    const url = iconAsset && S.assets[iconAsset];
    prev.append(url ? el("img", { src: url }) : "▦");
  };
  showLogo();
  const name = el("input", { type: "text", value: s.shortcut_name || "Deck Studio" });
  const status = el("div", { class: "hint", style: { marginTop: "6px" } });

  // Elke aanpassing wordt meteen doorgevoerd op de snelkoppeling (als 'automatisch' aan staat)
  let timer = null;
  const sync = (now = false) => {
    clearTimeout(timer);
    if (s.shortcut_auto === false && !now) { status.textContent = "Niet automatisch: klik op 'Nu bijwerken'."; return; }
    status.textContent = "Bijwerken…";
    timer = setTimeout(async () => {
      try {
        const lnk = await api("create_shortcut", name.value, iconAsset);
        s.shortcut_name = name.value.trim() || "Deck Studio"; s.shortcut_icon = iconAsset; s.shortcut_path = lnk;
        status.textContent = "✅ Snelkoppeling op je bureaublad is bijgewerkt";
      } catch { status.textContent = "⚠️ Bijwerken mislukt"; }
    }, now ? 0 : 700);
  };
  name.addEventListener("input", () => sync());

  // --- Helper: starten met Windows
  const auto = el("input", { type: "checkbox", checked: s.autostart !== false, onchange: async (e) => {
    const on = e.target.checked;
    s.autostart = on;
    try { await api("set_autostart", on); toast(on ? "✅ De helper start voortaan met Windows" : "De helper start niet meer met Windows", "ok"); }
    catch { e.target.checked = !on; }
  } });
  // --- Updates (GitHub Releases)
  const upd = el("div", { class: "box" }, el("b", {}, "⬆️ Updates"), el("div", { class: "hint" }, "Laden…"));
  (async () => {
    const u = await api("update_info");
    upd.innerHTML = "";
    const st = u.status;
    add(upd,
      el("b", {}, "⬆️ Updates"),
      el("div", { class: "hint" }, `Je gebruikt versie ${u.current}.`,
        u.dev ? " Dit is de ontwikkelversie: die werkt zichzelf al bij vanuit de broncode." : "",
        st?.available ? ` Versie ${st.latest} is beschikbaar.` : st?.latest ? " Dat is de nieuwste versie." : ""),
      u.dev ? null : el("label", { class: "check" },
        el("input", { type: "checkbox", checked: u.auto, onchange: (e) => api("set_auto_update", e.target.checked) }),
        "Automatisch bijwerken (als de editor dicht is)"),
      el("div", { class: "row", style: { marginTop: "6px" } },
        el("button", { class: "ghost small", onclick: async () => {
          const r = await api("check_update");
          toast(r.available ? `⬆️ Versie ${r.latest} is beschikbaar` : r.latest ? `✅ Je hebt de nieuwste versie (${r.current})` : (r.note || "Geen release gevonden"), "ok");
          openSettings("shortcut");
        } }, "🔎 Zoeken naar updates"),
        !u.dev && st?.available ? el("button", { class: "small", onclick: async () => {
          if (!(await ask(`Nu bijwerken naar versie ${st.latest}? Deck Studio sluit even af en start daarna vanzelf opnieuw.`, "", { confirmOnly: true, okText: "Bijwerken" }))) return;
          toast("⬇️ Update downloaden…");
          await api("install_update");
        } }, `⬆️ Nu bijwerken naar ${st.latest}`) : null));
  })();
  body.append(upd);
  body.append(
    el("div", { class: "box" },
      el("b", {}, "🟣 De Deck Studio-helper"),
      el("div", { class: "hint" },
        "De helper draait op de achtergrond, met alleen een icoontje rechtsonder in de taakbalk (naast de klok). ",
        "Hij voert de acties van je deck uit en gebruikt bijna niets zolang je niets doet. ",
        "Deze editor heb je alleen nodig om je deck aan te passen; als je hem sluit, blijft je deck werken via de helper."),
      el("label", { class: "check" }, auto, "Helper starten met Windows (aangeraden)"),
      el("div", { class: "hint", style: { margin: "6px 0 0" } },
        "Rechtsklik op het icoontje voor: Editor openen, Starten met Windows, Afsluiten. Dubbelklik opent de editor.")),
    el("h3", {}, "Snelkoppeling op het bureaublad"));
  body.append(
    el("div", { class: "help", html: S.frozen
      ? "Hier kies je hoe de snelkoppeling op je bureaublad heet en welk logo hij heeft. Elke aanpassing wordt <b>meteen</b> doorgevoerd; de oude snelkoppeling wordt automatisch vervangen."
      : "Je draait de app nu vanuit Python (ontwikkelmodus). De snelkoppeling werkt al, maar start dan Python. Bouw de .exe met <code>bouw-exe.bat</code> voor een echte app; die maakt de snelkoppeling automatisch opnieuw." }),
    el("div", { class: "row", style: { alignItems: "flex-start", gap: "18px" } },
      el("div", { class: "shrink", style: { display: "flex", flexDirection: "column", gap: "8px", alignItems: "center" } },
        prev,
        el("button", { class: "ghost small", onclick: async () => {
          const r = await api("pick_shortcut_icon"); if (!r) return;
          S.assets[r.asset] = r.url; iconAsset = r.asset; showLogo(); sync();
        } }, "Logo kiezen"),
        el("button", { class: "ghost small danger", onclick: () => { iconAsset = null; showLogo(); sync(); } }, "Standaard")),
      el("div", {},
        field("Naam van de snelkoppeling", name),
        el("div", { class: "hint" }, "Tip: een vierkante PNG van minstens 256×256 ziet er het scherpst uit."),
        el("label", { class: "check", style: { margin: "10px 0" } },
          el("input", { type: "checkbox", checked: s.shortcut_auto !== false, onchange: (e) => {
            s.shortcut_auto = e.target.checked; saveSoon(); if (e.target.checked) sync(true);
          } }),
          "Automatisch bijhouden: elke aanpassing meteen doorvoeren, en bij het opstarten controleren of de snelkoppeling er nog staat"),
        el("button", { onclick: () => sync(true) }, "🖥️ Nu bijwerken"),
        status)),
    el("div", { class: "hint", style: { marginTop: "14px" } }, "Windows toont soms nog even het oude logo. Dat komt door het geheugen van Windows; na een herstart of een paar minuten is het goed."));
}

window.addEventListener("resize", () => { if (S.cfg) renderScreen(); });
