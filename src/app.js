"use strict";
(() => {
// ---------- small tools ----------
const $ = (s, r = document) => r.querySelector(s);
const NS = "http://www.w3.org/2000/svg";
const ICONS = {
  menu: "M4 7h16M4 12h16M4 17h16", search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4", x: "M6 6l12 12M18 6L6 18",
  inbox: "M4 13l3-8h10l3 8v6H4zM4 13h5l1 3h4l1-3h5", star: "M12 4l2.500 5.200 5.700.8-4.100 4 1 5.700L12 17l-5.100 2.700 1-5.700-4.100-4 5.700-.8z", clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  send: "M21 3L10 14M21 3l-7 18-4-7-7-4z", draft: "M5 3h9l5 5v13H5zM14 3v5h5M9 13h6M9 17h4", archive: "M3 5h18v4H3zM5 9v10h14V9M10 13h4", spam: "M8 3h8l5 5v8l-5 5H8l-5-5V8zM12 8v5M12 16.500v.01",
  trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5", all: "M3 7l9 6 9-6M3 7v11h18V7zM3 7l0-1h18v1", folder: "M3 6h6l2 2h10v11H3z", files: "M8 3h8l4 4v10H8zM16 3v4h4M4 7v14h12", plus: "M12 5v14M5 12h14",
  back: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7", reply: "M10 7L4 12l6 5M4 12h9a7 7 0 0 1 7 7", all2: "M13 7l-6 5 6 5M8 7l-6 5 6 5M7 12h8a6 6 0 0 1 6 6", forward: "M14 7l6 5-6 5M20 12h-9a7 7 0 0 0-7 7", clip: "M20 11l-8.500 8.500a5 5 0 0 1-7-7L13 4a3.400 3.400 0 0 1 4.800 4.800L9.500 17a1.700 1.700 0 0 1-2.400-2.400L14.500 7",
  more: "M12 5.500v.01M12 12v.01M12 18.500v.01", unread: "M3 6h18v12H3zM3 7l9 6 9-6", down: "M12 4v11M7 11l5 5 5-5M4 20h16", check: "M5 12.500l4.500 4.500L19 7", gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2.500v3M12 18.500v3M2.500 12h3M18.500 12h3M5.300 5.300l2.100 2.100M16.600 16.600l2.100 2.100M18.700 5.300l-2.100 2.100M7.400 16.600l-2.100 2.100", out: "M14 4h5v16h-5M10 8l-4 4 4 4M6 12h9",
  print: "M7 9V3h10v6M7 17H4V9h16v8h-3M7 14h10v7H7z", list: "M8 6h12M8 12h12M8 18h12M4 6v.01M4 12v.01M4 18v.01", grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", copy: "M9 9h11v11H9zM5 15H4V4h11v1", tag: "M4 4h8l8 8-8 8-8-8z", ban: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM5.700 5.700l12.600 12.600", big: "M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7", min: "M5 18h14", up: "M12 20V9M7 13l5-5 5 5M4 4h16", caret: "M7 10l5 5 5-5", text: "M5 6h14M12 6v13", refresh: "M20 5v5h-5M4 19v-5h5M19 10a7.500 7.500 0 0 0-13-3M5 14a7.500 7.500 0 0 0 13 3", keys: "M3 6h18v12H3zM7 10v.01M11 10v.01M15 10v.01M8 14h8", moon: "M20 14A8 8 0 1 1 10 4a6.500 6.500 0 0 0 10 10z", shield: "M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6z", quote: "M6 8h4v5c0 2-1 3-3 4M14 8h4v5c0 2-1 3-3 4",
};
function icon(name) {
  const s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i"); s.dataset.i = name; s.setAttribute("aria-hidden", "true");
  p.setAttribute("d", ICONS[name] || ""); s.append(p); return s;
}
// Every piece of the page is built here, with text always as text: an email can't inject anything.
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "style") for (const [n, x] of Object.entries(v)) e.style.setProperty(n, x);
    else if (k === "value" || k === "checked" || k === "disabled" || k === "hidden") e[k] = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...kids.flat(9).filter((k) => k != null && k !== false && k !== ""));
  return e;
}
const ib = (ic, label, onclick, cls = "") => h("button", { type: "button", class: "ib " + cls, "aria-label": label, title: label, onclick }, icon(ic));
const btn = (label, onclick, cls = "", ic) => h("button", { type: "button", class: "btn " + cls, onclick }, ic && icon(ic), label);
// The language file is loaded first, by the page. "##" starts a note for translators; {0} {1} are filled in.
const L = window.LANG, LOC = navigator.languages.find((l) => l.split("-")[0] === L.code) || L.locale;
const tr = (s, ...a) => { const t = L.text[s] || s.split("##")[0]; return a.length ? t.replace(/\{(\d)\}/g, (_, i) => a[i]) : t; };
// A language with more than one plural writes them all in the second text, in this order: "two|few|many|other", leaving out what it lacks.
const forms = new Intl.PluralRules(L.code), KINDS = ["two", "few", "many", "other"].filter((k) => forms.resolvedOptions().pluralCategories.includes(k));
const plural = (n, a, b) => { const k = forms.select(n), bs = b.split("|"); return `${n.toLocaleString(LOC)} ${k === "one" ? a : bs[Math.min(Math.max(KINDS.indexOf(k), 0), bs.length - 1)]}`; };
const dec = (n, d) => n.toLocaleString(LOC, { minimumFractionDigits: d, maximumFractionDigits: d });
const bytes = (n) => n < 1000 ? n + " B" : n < 1e6 ? Math.round(n / 1e3) + " KB" : n < 1e9 ? dec(n / 1e6, n < 1e7 ? 1 : 0) + " MB" : dec(n / 1e9, 1) + " GB";
const fmtD = (t, o) => new Date(t * 1000).toLocaleString(LOC, o);
const midnight = (d = 0) => { const x = new Date(); x.setHours(0, 0, 0, 0); x.setDate(x.getDate() + d); return x.getTime() / 1000; };
const hour = (t) => fmtD(t, { hour: "2-digit", minute: "2-digit" });
const when = (t) => t >= midnight() ? hour(t) : t >= midnight(-6) ? fmtD(t, { weekday: "short" }).replace(".", "") : fmtD(t, new Date(t * 1000).getFullYear() === new Date().getFullYear() ? { day: "numeric", month: "short" } : { day: "2-digit", month: "2-digit", year: "2-digit" });
const full = (t) => fmtD(t, { weekday: "short", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
const soon = (t) => fmtD(t, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const day = (t) => t >= midnight() ? tr("Today") : t >= midnight(-1) ? tr("Yesterday") : t >= midnight(-6) ? tr("This week") : fmtD(t, { month: "long", year: "numeric" }).replace(/^./, (c) => c.toUpperCase());
const mailOk = (a) => /^[^@\s<>,;"]+@[^@\s<>,;"]+\.[^@\s<>,;"]+$/.test(a);
const fold = (s) => (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const store = { get: (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private window */ } } };

const COLORS = ["#2456d6", "#b3372b", "#157a55", "#9a5a00", "#6b45c4", "#0c7286", "#a92f74", "#4a5578"];
const colorOf = (s) => COLORS[[...(s || "?").toLowerCase()].reduce((n, c) => (n * 31 + c.codePointAt(0)) >>> 0, 7) % COLORS.length];
const initials = (n) => { const w = (n || "?").replace(/["'()<>]/g, "").trim().split(/[\s._-]+/).filter(Boolean); return ((w[0]?.[0] || "?") + (w.length > 1 ? w.at(-1)[0] : "")).toUpperCase(); };
const nameOf = (p) => p.name || p.addr.split("@")[0] || tr("(no sender)");
const stamp = (p) => h("span", { class: "stamp", "aria-hidden": "true", style: { "--c": colorOf(p.addr || p.name) } }, initials(nameOf(p)));

const KIND = { image: [tr("Pictures"), "#b3372b"], pdf: ["PDF", "#a92f74"], doc: [tr("Documents"), "#2456d6"], sheet: [tr("Spreadsheets"), "#157a55"], slides: [tr("Presentations"), "#9a5a00"], media: [tr("Audio and video"), "#6b45c4"], zip: [tr("Archives"), "#4a5578"], other: [tr("Other"), "#0c7286"] };
const extOf = (n) => n.includes(".") ? n.split(".").pop().slice(0, 4).toUpperCase() : "?";
const sheet = (f) => h("span", { class: "sheet", "aria-hidden": "true", style: { "--c": (KIND[f.kind] || KIND.other)[1] } }, extOf(f.name));
const WEB_IMG = /\.(png|jpe?g|gif|webp|bmp|avif)$/i;
const refOf = (f) => f.ref || `m:${f.key}:${f.part}`;
const fileUrl = (ref, dl) => `/api/file?ref=${encodeURIComponent(ref)}${dl ? "&dl=1" : ""}`;

const SYS = [["inbox", tr("Inbox"), "inbox"], ["starred", tr("Starred"), "star"], ["snoozed", tr("Snoozed"), "clock"], ["sent", tr("Sent"), "send"], ["drafts", tr("Drafts"), "draft"], ["outbox", tr("Scheduled"), "clock"], ["archive", tr("Archive"), "archive"], ["all", tr("All mail"), "all"], ["spam", tr("Spam"), "spam"], ["trash", tr("Trash"), "trash"]];
const EMPTY = {
  inbox: [tr("Your inbox is clear"), tr("New messages appear here by themselves, without reloading the page.")], spam: [tr("No spam"), tr("Suspicious messages come here, with the reason written on them.")], trash: [tr("The trash is empty"), tr("What you delete stays here for 30 days.")],
  starred: [tr("Nothing starred"), tr("Tap the star on a message to find it quickly.")], snoozed: [tr("Nothing snoozed"), tr("Snooze a message and it comes back to the inbox when you choose.")], drafts: [tr("No drafts"), tr("What you write and don't send is kept here.")],
  outbox: [tr("Nothing scheduled"), tr("Use the arrow beside Send to choose a day and time.")], sent: [tr("Nothing sent yet"), tr("Messages you send stay here.")], archive: [tr("The archive is empty"), tr("Archive what you have dealt with to clear the inbox without deleting.")],
};

// ---------- server ----------
let B = null;              // what /api/boot says: user, settings, folders, counts
async function api(path, body) {
  let r;
  try {
    r = await fetch("/api/" + path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-CSRF": B.csrf }, body: JSON.stringify(body) });
  } catch { throw new Error(tr("Can't reach the server. Check your internet connection.")); }
  if (r.status === 401) { location.reload(); throw new Error(tr("Your session has ended.")); }
  let d;
  try { d = await r.json(); } catch { throw new Error(tr("The server didn't answer. Try again in a moment.")); }
  if (!r.ok) throw Object.assign(new Error(d.error || tr("Something went wrong.")), { need: d.need });
  return d;
}
const attempt = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message, { err: true }); } };

// ---------- toasts, menus, dialogs ----------
const toasts = h("div", { class: "toasts", role: "status", "aria-live": "polite" });
function toast(text, { action, run, ms = 5000, err } = {}) {
  const t = h("div", { class: "toast" + (err ? " err" : "") }, h("span", {}, text), action && h("button", { type: "button", onclick: () => { t.remove(); run(); } }, action));
  while (toasts.children.length > 1) toasts.firstChild.remove();
  toasts.append(t); setTimeout(() => t.remove(), ms); return t;
}
let closeMenu = () => {};
function menu(at, items) {
  closeMenu();
  const from = document.activeElement;
  const m = h("div", { class: "menu", role: "menu" }, items.filter(Boolean).map((i) => i === "-" ? h("hr") : i.title ? h("div", { class: "t" }, i.title) :
    h("button", { type: "button", role: "menuitem", class: i.danger ? "danger" : "", onclick: () => { closeMenu(); i.run(); } }, i.color ? h("i", { class: "dot", style: { "--c": i.color } }) : i.icon && icon(i.icon), i.label, i.hint && h("small", {}, i.hint))));
  (at.closest?.("dialog") || document.body).append(m);
  const r = at.getBoundingClientRect ? at.getBoundingClientRect() : { left: at.x, right: at.x, top: at.y, bottom: at.y };
  const w = m.offsetWidth, H = m.offsetHeight;
  m.style.left = Math.max(6, Math.min(r.left, innerWidth - w - 6)) + "px";
  m.style.top = (r.bottom + H + 6 > innerHeight ? Math.max(6, r.top - H - 4) : r.bottom + 4) + "px";
  const away = (e) => { if (!m.contains(e.target)) closeMenu(); };
  const keys = (e) => {
    const b = [...m.querySelectorAll("button")], n = b.indexOf(document.activeElement);
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeMenu(); }
    if (e.key === "ArrowDown") { e.preventDefault(); b[(n + 1) % b.length].focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); b[(n - 1 + b.length) % b.length].focus(); }
  };
  closeMenu = () => { m.remove(); removeEventListener("pointerdown", away, true); removeEventListener("keydown", keys, true); closeMenu = () => {}; from?.focus?.(); };
  addEventListener("pointerdown", away, true); addEventListener("keydown", keys, true);
  m.querySelector("button")?.focus();
}
function dialog(content, cls = "") {
  const d = h("dialog", { class: cls }, content);
  d.addEventListener("close", () => d.remove());
  d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
  document.body.append(d); d.showModal(); d.append(toasts);
  d.addEventListener("close", () => document.body.append(toasts));
  return d;
}
function ask(title, text, yes, danger) {
  return new Promise((ok) => {
    const d = dialog(h("div", { class: "dlg" }, h("h2", {}, title), h("p", {}, text), h("div", { class: "foot" }, btn(tr("Cancel"), () => d.close()), btn(yes, () => { ok(true); d.close(); }, danger ? "danger" : "primary"))));
    d.addEventListener("close", () => ok(false));
  });
}
function folderDialog({ title, name = "", color = COLORS[0], yes }) {
  return new Promise((ok) => {
    const inp = h("input", { value: name, maxlength: 60, id: "fn" });
    const cs = h("div", { class: "colors", role: "group", "aria-label": tr("Colour") }, COLORS.map((c, i) => h("button", { type: "button", "aria-label": tr("Colour {0}", i + 1), class: c === color ? "on" : "", style: { "--c": c }, onclick: (e) => { color = c; for (const b of cs.children) b.classList.toggle("on", b === e.target); } })));
    const d = dialog(h("form", { class: "dlg", onsubmit: (e) => { e.preventDefault(); if (inp.value.trim()) { ok({ name: inp.value.trim(), color }); d.close(); } } },
      h("h2", {}, title), h("label", { for: "fn" }, tr("Name")), inp, h("label", {}, tr("Colour")), cs, h("div", { class: "foot" }, btn(tr("Cancel"), () => d.close()), h("button", { class: "btn primary" }, yes))));
    inp.focus(); inp.select(); d.addEventListener("close", () => ok(null));
  });
}
function pickTime(title, run) {
  const at = (d, hh) => { const x = new Date(); x.setDate(x.getDate() + d); x.setHours(hh, 0, 0, 0); return x.getTime() / 1000; };
  const now = new Date(), monday = ((8 - now.getDay()) % 7) || 7;
  return [{ title }, now.getHours() < 17 && [tr("This evening"), at(0, 18)], [tr("Tomorrow morning"), at(1, 8)], [tr("Tomorrow afternoon"), at(1, 14)], [tr("Next Monday"), at(monday, 8)]]
    .filter(Boolean).map((x) => Array.isArray(x) ? { label: x[0], hint: soon(x[1]), icon: "clock", run: () => run(x[1]) } : x)
    .concat(["-", { label: tr("Choose day and time"), icon: "clock", run: () => {
      const x = new Date(Date.now() + 36e5), pad = (n) => String(n).padStart(2, "0");
      const inp = h("input", { type: "datetime-local", id: "dt", required: true, value: `${x.getFullYear()}-${pad(x.getMonth() + 1)}-${pad(x.getDate())}T${pad(x.getHours())}:${pad(x.getMinutes())}` });
      const d = dialog(h("form", { class: "dlg", onsubmit: (e) => { e.preventDefault(); const t = new Date(inp.value).getTime() / 1000; if (!(t > Date.now() / 1000 + 60)) return toast(tr("Choose a time in the future."), { err: true }); d.close(); run(t); } },
        h("h2", {}, title), h("label", { for: "dt" }, tr("Day and time")), inp, h("div", { class: "foot" }, btn(tr("Cancel"), () => d.close()), h("button", { class: "btn primary" }, tr("Confirm")))));
    } }]);
}

// ---------- state and address ----------
const S = { view: "mail", folder: "inbox", q: "", filter: "", items: [], more: false, sel: new Set(), open: null, thread: null, cursor: -1, by: "", v: "", fq: "", grid: store.get("grid", true), sort: "date", fsel: new Set() };
const go = (x) => { if (location.hash === x) route(); else location.hash = x; };
const listHash = () => S.q ? "#/search/" + encodeURIComponent(S.q) : "#/" + S.folder;
const folderInfo = (id) => B.folders.find((f) => f.id === id);
const folderName = (id) => (SYS.find((s) => s[0] === id) || [])[1] || folderInfo(id)?.name || B.settings.saved.find((s) => s.id === id)?.name || tr("Folder");

let routed = 0;
async function route() {
  const my = ++routed;
  document.body.classList.remove("open"); shell.classList.remove("open"); closeMenu(); closeView(true);
  const [a = "inbox", b = "", c = ""] = location.hash.replace(/^#\/?/, "").split("/").map((x) => { try { return decodeURIComponent(x); } catch { return x; } });
  if (a === "files") {
    Object.assign(S, { view: "files", by: b, v: c, fq: b === "search" ? c : "", open: null }); S.fsel.clear();
    drawSide(); return drawFiles();
  }
  if (["calendar", "contacts", "subscriptions", "accounts"].includes(a) && (a !== "accounts" || B.admin)) {
    const was = S.view; Object.assign(S, { view: a, open: null }); drawSide();
    if (a === "calendar") return drawCalendar(); if (a === "subscriptions") return drawNews(); if (a === "accounts") return drawAccounts();
    Q.at = b; return drawContacts(was === a);
  }
  const q = a === "search" ? b : "", folder = q ? S.folder : (a || "inbox"), open = c && q ? c : q ? null : b || null;
  const same = S.view === "mail" && S.q === q && S.folder === folder && S.items.length && !S.editSaved && $(".panes");
  Object.assign(S, { view: "mail", q, folder, open });
  if (q || document.activeElement !== searchBox) { searchBox.value = boxText(q); clearQ.hidden = !q; }
  if (!same) { S.sel.clear(); S.every = null; S.asked = null; S.filter = ""; S.items = []; if (q) remember(q); S.cursor = -1; drawSide(); drawMail(); await load(); if (my !== routed) return; if (S.editSaved) { S.editSaved = false; openFilter(); } }
  drawReader();
}

// ---------- frame ----------
const searchBox = h("input", { type: "search", placeholder: tr("Search mail and files"), "aria-label": tr("Search"), enterkeyhint: "search", onkeydown: (e) => { if (e.key === "Escape") e.target.blur(); }, oninput: () => { clearQ.hidden = !searchBox.value; } });
const clearQ = ib("x", tr("Clear search"), () => { searchBox.value = ""; clearQ.hidden = true; go(S.view === "files" ? "#/files" : "#/" + S.folder); });
clearQ.hidden = true;
const live = h("span", { class: "live off", title: tr("Connection status") }, h("i"), h("span", {}, tr("Connecting")));
const side = h("nav", { class: "side", "aria-label": tr("Folders") }), main = h("main", { class: "main" });
const shell = h("div", { class: "shell" });
function frame() {
  shell.append(
    h("header", { class: "top" }, ib("menu", tr("Open folders"), () => shell.classList.add("open"), "menu-b"),
      h("a", { class: "brand", href: "#/inbox" }, h("img", { src: "/assets/icon.svg", alt: "" }), tr("Mail")),
      h("form", { class: "search", role: "search", onsubmit: (e) => { e.preventDefault(); const q = searchBox.value.trim(); searchBox.blur(); go(S.view === "files" ? (q ? "#/files/search/" + encodeURIComponent(q) : "#/files") : q ? "#/search/" + encodeURIComponent(q) : "#/" + S.folder); } }, icon("search"), searchBox, clearQ),
      h("div", { class: "end" }, live, h("button", { type: "button", class: "ib", "aria-label": tr("Account and settings"), onclick: (e) => accountMenu(e.currentTarget) }, stamp({ name: B.settings.name || B.user, addr: B.user })))),
    side, main, h("div", { class: "scrim", onclick: () => shell.classList.remove("open") }),
    h("button", { type: "button", class: "btn primary fab", onclick: () => compose() }, icon("draft"), tr("Compose")));
  searchHelpers($("form.search", shell));
  $("#app").replaceChildren(shell); document.body.append(toasts);
}
const accountMenu = (at) => menu(at, [{ title: `${B.user}@${B.domain}` }, { label: tr("Settings"), icon: "gear", run: () => settings() }, { label: tr("Rules and filters"), icon: "tag", run: () => settings("rules") },
  { label: tr("Addresses"), icon: "at", run: () => settings("addresses") }, { label: tr("Automatic reply"), icon: "plane", run: () => settings("away"), hint: B.settings.vacation.on ? tr("On##account") : "" }, { label: tr("Go to… (Ctrl K)"), icon: "cmd", run: palette }, { label: tr("Keyboard shortcuts"), icon: "keys", run: shortcuts }, { label: dark() ? tr("Light theme") : tr("Dark theme"), icon: "moon", run: () => saveSettings({ theme: dark() ? "light" : "dark" }) }, "-",
  { label: tr("Sign out"), icon: "out", run: attempt(async () => { await pushOff(); await api("logout", {}); location.href = "/"; }) }]);

let sideNow = "";
let sideLater = false;
function drawSide() {
  if (dragging) { if (!sideLater) { sideLater = true; released().then(() => { sideLater = false; drawSide(); }); } return; }
  const c = B.counts;
  // unchanged: leave it alone, or a click that lands during a refresh would be lost
  const now = JSON.stringify([c, B.folders, B.settings.saved, S.view, S.folder, !!S.q, B.storage.used]); if (now === sideNow) return; sideNow = now;
  const row = ([id, label, ic], f) => {
    const un = id === "drafts" || id === "outbox" || id === "snoozed" ? 0 : c.unread[id] || 0, tot = ["drafts", "outbox", "snoozed", "waiting"].includes(id) ? c.total[id] || 0 : 0;
    const a = h("a", { class: "nav" + (S.view === "mail" && !S.q && S.folder === id ? " on" : ""), href: "#/" + id, "aria-current": S.view === "mail" && S.folder === id ? "page" : null, onclick: () => { shell.classList.remove("open"); if (location.hash === "#/" + id) load(); } },
      f ? h("i", { class: "dot", style: { "--c": f.color } }) : icon(ic), h("span", {}, label), un ? h("b", { "aria-label": tr("{0} unread", un) }, un) : tot ? h("em", {}, tot) : null);
    if (f || ["inbox", "archive", "spam", "trash"].includes(id)) dropTarget(a, "text/mail", (keys) => f?.files === 2 ? act(keys, "tag", id, null, tr("Tag {0}.", f.name)) : moveTo(keys, id));
    return a;
  };
  const mails = B.folders.filter((f) => !f.files);
  side.replaceChildren(btn(tr("Compose"), () => compose(), "primary compose", "draft"),
    ...SYS.filter(([id]) => !["snoozed", "outbox", "waiting"].includes(id) || c.total[id] || S.folder === id).map((s) => row(s)),
    h("h2", {}, tr("More")),
    ...[...APPS, ...(B.admin ? [["accounts", tr("Accounts"), "shield"]] : [])].map(([id, l, ic]) => { const on = S.view === (id === "files" ? "files" : id), n = id === "calendar" ? c.total.tasks : 0; return h("a", { class: "nav" + (on ? " on" : ""), href: "#/" + id, "aria-current": on ? "page" : null, onclick: () => shell.classList.remove("open") }, icon(ic), h("span", {}, l), n ? h("b", { "aria-label": plural(n, tr("task for today"), tr("tasks for today")) }, n) : ""); }),
    h("h2", {}, tr("Saved searches"), ib("plus", tr("New saved search"), () => openFilter(emptyFilter()))),
    ...B.settings.saved.map((s) => h("div", { class: "navrow" }, row([s.id, s.name], s), ib("more", tr("Options for {0}", s.name), (e) => savedMenu(e.currentTarget, s)))),
    h("h2", {}, tr("My folders"), ib("plus", tr("New folder"), () => newFolder(0))),
    ...mails.map((f) => h("div", { class: "navrow" }, row([f.id, f.name], f), ib("more", tr("Options for {0}", f.name), (e) => folderMenu(e.currentTarget, f)))),
    mails.length ? "" : h("p", { class: "hint", style: { padding: "0 .7rem" } }, tr("Create folders and drag messages into them.")),
    h("h2", {}, tr("Tags"), ib("plus", tr("New tag"), () => newFolder(2))),
    ...TAGS().map((f) => h("div", { class: "navrow" }, row([f.id, f.name], f), ib("more", tr("Options for {0}", f.name), (e) => folderMenu(e.currentTarget, f)))),
    h("div", { class: "meter" }, h("div", { class: "bar" }, h("i", { style: { width: Math.min(100, 100 * (1 - B.storage.free / B.storage.total)) + "%" } })), tr("{0} of mail · {1} free on the server", bytes(B.storage.used), bytes(B.storage.free))));
  const n = c.unread.inbox || 0;
  document.title = tr("{0}Mail · {1}", n ? `(${n}) ` : "", B.domain);
  try { n ? navigator.setAppBadge?.(n) : navigator.clearAppBadge?.(); } catch { /* not supported */ }
}
function dropTarget(e, type, run, box = e) {
  let deep = 0;
  e.addEventListener("dragenter", (x) => { if (x.dataTransfer.types.includes(type)) { deep++; box.classList.add("drop"); x.preventDefault(); } });
  e.addEventListener("dragover", (x) => { if (x.dataTransfer.types.includes(type)) x.preventDefault(); });
  e.addEventListener("dragleave", () => { if (--deep <= 0) { deep = 0; box.classList.remove("drop"); } });
  e.addEventListener("drop", (x) => { const d = x.dataTransfer.getData(type); deep = 0; box.classList.remove("drop"); if (d) { x.preventDefault(); x.stopPropagation(); run(JSON.parse(d)); } });
}
const newFolder = attempt(async (files) => {
  const r = await folderDialog({ title: files === 2 ? tr("New tag") : files ? tr("New files folder") : tr("New folder"), yes: files === 2 ? tr("Create tag") : tr("Create folder") });
  if (!r) return null;
  const { id } = await api("folder", { do: "create", files, ...r });
  await reboot(); if (S.view === "files") drawFiles();
  return id;
});
const folderMenu = (at, f) => menu(at, [{ label: tr("Change name or colour"), icon: "draft", run: attempt(async () => { const r = await folderDialog({ title: f.files === 2 ? tr("Change tag") : tr("Change folder"), name: f.name, color: f.color, yes: tr("Save") }); if (r) { await api("folder", { do: "rename", id: f.id, ...r }); await reboot(); refreshView(); } }) },
  { label: f.files === 2 ? tr("Delete tag") : tr("Delete folder"), icon: "trash", danger: true, run: attempt(async () => {
    if (!await ask(tr("Delete {0} \"{1}\"?", f.files === 2 ? tr("the tag") : tr("the folder"), f.name), f.files === 2 ? tr("The messages stay where they are, only without the tag.") : f.files ? tr("The files are not deleted: they just leave this folder.") : tr("The messages are not deleted: they go to the Archive."), tr("Delete"), true)) return;
    await api("folder", { do: "delete", id: f.id }); await reboot();
    if (S.view === "mail" && S.folder === f.id) go(f.files ? "#/inbox" : "#/archive"); else if (S.v === f.id) go("#/files"); else refreshView();
  }) }]);
async function reboot() { B = await api("boot"); drawSide(); }
const refreshView = () => S.view === "files" ? drawFiles() : S.view === "mail" ? load(true) : S.view === "calendar" ? drawCalendar(true) : null;

// ---------- list ----------
let rowsBox, listHead, chipBox, reader, panes;
function drawMail() {
  listHead = h("div", { class: "lh" }); chipBox = h("div", { class: "chips" }); rowsBox = h("div", { class: "rows", tabindex: -1 });
  reader = h("section", { class: "pane reader", "aria-label": tr("Message") });
  panes = h("div", { class: "panes" }, h("section", { class: "pane list", "aria-label": tr("Messages") }, listHead, chipBox, rowsBox), reader);
  rowsBox.addEventListener("scroll", () => { if (S.more && !S.busy && rowsBox.scrollTop + rowsBox.clientHeight > rowsBox.scrollHeight - 600) load(true, true); });
  main.replaceChildren(panes); drawHead(); drawReader();
}
let loads = 0;
// a refresh waits for a finger or mouse button to come up, so rows never move under a click
let pressing = false; const waiting = [];
addEventListener("pointerdown", () => { pressing = true; }, true);
let dragging = false;                    // a drag ends the press (pointercancel) long before the drop
addEventListener("dragstart", () => { dragging = true; }, true);
for (const n of ["pointerup", "pointercancel", "dragend", "drop", "pointermove"]) addEventListener(n, () => (n !== "pointermove" || dragging) && setTimeout(() => { if (n !== "pointercancel") dragging = false; if (dragging) return; pressing = false; waiting.splice(0).forEach((f) => f()); }, 30), true);
const released = () => pressing ? new Promise((ok) => { waiting.push(ok); setTimeout(() => { dragging = false; ok(); }, dragging ? 20000 : 3000); }) : Promise.resolve();
const load = attempt(async (quiet, next) => {
  const my = ++loads; S.busy = true;
  if (!quiet) rowsBox.replaceChildren(h("p", { class: "boot" }, tr("Loading…")));
  try {
    const off = next ? S.items.length : 0;
    const p = new URLSearchParams({ f: S.folder, q: S.q, filter: S.filter, offset: off });
    let r = await api("list?" + p);
    // a quiet refresh keeps the pages already scrolled to
    while (quiet && !next && r.more && r.items.length < S.items.length && my === loads) { p.set("offset", r.items.length); const m = await api("list?" + p); r = { ...m, items: r.items.concat(m.items) }; }
    if (quiet) await released();
    if (my !== loads || S.view !== "mail") return;
    const known = new Set(next ? S.items.map((i) => i.tid || i.id) : []);
    if (!next && !quiet) S.every = null; if (!next) { S.asked = r.filter || null; S.found = r.found; }
    S.items = next ? S.items.concat(r.items.filter((i) => !known.has(i.tid || i.id))) : r.items; S.more = r.more; B.counts = r.counts;
    drawRows(); drawSide(); drawHead();
  } catch (e) {
    if (!quiet && my === loads) rowsBox.replaceChildren(h("div", { class: "empty" }, h("h2", {}, tr("Couldn't load this")), h("p", {}, e.message), btn(tr("Try again"), () => load(), "", "refresh")));
    if (quiet) throw e;
  } finally { if (my === loads) S.busy = false; }
});
const allKeys = (items) => items.flatMap((i) => i.keys);
const picked = () => S.every ? [S.every] : S.items.filter((i) => S.sel.has(i.tid));
const clearSel = () => { S.sel.clear(); S.every = null; drawRows(); drawHead(); };
const isDraftList = () => !S.q && (S.folder === "drafts" || S.folder === "outbox");

function drawHead() {
  const f = folderInfo(S.folder), it = picked();
  if (it.length) {
    listHead.replaceChildren(ib("x", tr("Clear selection"), clearSel), h("h1", { title: plural(S.every?.n || it.length, tr("selected##one"), tr("selected##several")) }, String(S.every?.n || it.length), h("span", { class: "selw" }, " " + plural(S.every?.n || it.length, tr("selected##one"), tr("selected##several")).replace(/^\S+\s/, ""))), ...actionBar(it, true));
  } else {
    const saved = isSaved(), total = S.asked ? S.found : B.counts.total[S.folder];
    listHead.replaceChildren(h("h1", {}, S.q ? tr("Results") : folderName(S.folder), total ? h("span", { class: "n" }, " " + total.toLocaleString(LOC)) : ""),
      !S.q && ["spam", "trash"].includes(S.folder) && S.items.length ? btn(tr("Empty it"), emptyFolder, "small danger") : "",
      f ? ib("more", tr("Folder options"), (e) => folderMenu(e.currentTarget, f)) : "", saved ? ib("more", tr("Options for {0}", saved.name), (e) => savedMenu(e.currentTarget, saved)) : "", S.q ? ib("search", tr("Search help"), searchHelp) : "", ib("refresh", tr("Refresh"), () => load(true)));
  }
  chipBox.hidden = isDraftList();
  chipBox.replaceChildren(h("button", { type: "button", class: "chip ic", onclick: () => openFilter() }, icon("sliders"), tr("Filter")), ...filterChips(), h("button", { type: "button", class: "chip", onclick: () => { const all = S.sel.size === S.items.length && S.items.length; S.every = null; S.sel = new Set(all ? [] : S.items.map((i) => i.tid)); drawRows(); drawHead(); } }, S.sel.size && S.sel.size === S.items.length ? tr("None") : tr("Select all")),
    ...(S.asked ? [] : [["unread", tr("Unread")], ["files", tr("With attachments")], ["star", tr("Starred")]].map(([k, l]) => h("button", { type: "button", class: "chip" + (S.filter.split(",").includes(k) ? " on" : ""), "aria-pressed": String(S.filter.split(",").includes(k)), onclick: () => { const on = S.filter.split(",").filter(Boolean); S.filter = (on.includes(k) ? on.filter((x) => x !== k) : [...on, k]).join(","); S.sel.clear(); S.every = null; load(); } }, l))));
}
const emptyFolder = attempt(async () => {
  if (!await ask(tr("Empty {0}?", folderName(S.folder)), tr("Every message in here is deleted for good."), tr("Delete for good"), true)) return;
  for (let r = { items: S.items, more: S.more }; r.items.length; r = r.more ? await api("list?f=" + S.folder) : { items: [] }) await api("act", { keys: allKeys(r.items), do: "erase" });
  if (S.open) go(listHash()); await load(true); toast(tr("Folder emptied."));
});
function drawRows() {
  if (!rowsBox) return;
  if (!S.items.length) {
    const [t, d] = S.asked ? [tr("Nothing found"), S.asked.rules.length > 1 ? tr("Remove a condition above to find more.") : tr("Try another word, or use the filter.")] : S.filter ? [tr("Nothing with this filter"), tr("Turn the filter off to see the rest.")] : EMPTY[S.folder] || [tr("Empty folder"), tr("Drag messages here, or use Move.")];
    rowsBox.replaceChildren(h("div", { class: "empty" }, h("img", { src: "/assets/icon.svg", alt: "" }), h("h2", {}, t), h("p", {}, d))); return;
  }
  const top = rowsBox.scrollTop, out = []; let last = "";
  if (S.sel.size && S.sel.size === S.items.length && (S.more || S.every)) out.push(h("div", { class: "allbar" }, S.every ? tr("Everything is selected, {0}.", plural(S.every.n, tr("message"), tr("messages"))) : tr("The {0} on screen are selected.", S.items.length), h("button", { type: "button", class: "link", onclick: () => S.every ? clearSel() : selectEvery() }, S.every ? tr("Clear selection") : tr("Select everything here"))));
  if (!S.q && S.folder === "spam") out.push(h("p", { class: "day" }, tr("Deleted by themselves after {0} days.", B.keepDays)));
  S.items.forEach((m, i) => {
    if (isDraftList()) return out.push(draftRow(m));
    const d = day(m.ts); if (d !== last) { out.push(h("div", { class: "day" }, d)); last = d; }
    out.push(row(m, i));
  });
  const spot = document.activeElement?.closest?.(".row"), nth = spot ? [...spot.querySelectorAll("a,button")].indexOf(document.activeElement) : -1, tid = spot?.dataset.tid;
  rowsBox.replaceChildren(...out); rowsBox.scrollTop = top;
  if (tid) [...rowsBox.querySelectorAll(".row")].find((e) => e.dataset.tid === tid)?.querySelectorAll("a,button")[nth]?.focus({ preventScroll: true });
}
function who(m) {
  if (m.folder === "sent" && m.people.length === 1) return tr("To {0}", m.to.map(nameOf).join(", ") || tr("nobody"));
  const mine = `${B.user}@${B.domain}`;
  return m.people.map((p) => p.addr.toLowerCase() === mine ? tr("me") : m.people.length > 1 ? nameOf(p).split(" ")[0] : nameOf(p)).join(", ");
}
function row(m, i) {
  const face = m.folder === "sent" && m.to[0] ? m.to[0] : m.people.find((p) => p.addr.toLowerCase() !== `${B.user}@${B.domain}`) || m.from;
  const st = stamp(face), href = `${listHash()}/${encodeURIComponent(m.key)}`, sel = S.sel.has(m.tid);
  const e = h("article", { class: "row" + (m.seen ? "" : " unread") + (sel ? " sel" : "") + (S.thread?.tid === m.tid && S.open ? " on" : "") + (S.cursor === i ? " cursor" : ""), "data-tid": m.tid, draggable: "true",
    onclick: (x) => { if (x.target.closest("button")) return; if (x.target.closest("a") && (x.ctrlKey || x.metaKey)) return; x.preventDefault(); S.cursor = i; S.sel.size && matchMedia("(pointer:coarse)").matches ? toggle(m) : go(href); },
    oncontextmenu: (x) => { if (matchMedia("(pointer:coarse)").matches) { x.preventDefault(); if (!S.sel.has(m.tid)) toggle(m); return; } x.preventDefault(); rowMenu({ x: x.clientX, y: x.clientY }, S.sel.has(m.tid) ? picked() : [m]); },
    ondragstart: (x) => x.dataTransfer.setData("text/mail", JSON.stringify(allKeys(S.sel.has(m.tid) ? picked() : [m]))) },
    h("button", { type: "button", class: "stamp", style: { "--c": st.style.getPropertyValue("--c") }, "aria-label": tr("Select message from {0}", nameOf(m.from)), "aria-pressed": sel, onclick: (x) => toggle(m, x.shiftKey) }, h("span", {}, st.textContent), icon("check")),
    h("div", { class: "mid" }, h("a", { class: "who", href }, !m.seen && h("span", { class: "sr" }, tr("Unread. ")), who(m), m.keys.length > 1 ? h("small", {}, " " + m.keys.length) : ""),
      h("div", { class: "sub" }, m.subject || tr("(no subject)")), h("div", { class: "snip" }, m.snippet || " "), m.tags?.length ? h("div", { class: "tgs" }, m.tags.map((t) => tagChip(t))) : "",
      m.files.length || m.code ? h("div", { class: "pills" }, m.code && Date.now() / 1000 - m.ts < 86400 ? h("button", { type: "button", class: "pill code", title: tr("Copy code"), onclick: () => copy(m.code, tr("Code copied.")) }, icon("copy"), m.code) : "",
        m.files.slice(0, 2).map((f) => h("button", { type: "button", class: "pill", title: f.name, onclick: () => openView(m.files, f) }, icon("clip"), h("span", {}, f.name))), m.natt > 2 ? h("span", { class: "pill" }, "+" + (m.natt - 2)) : "") : ""),
    h("div", { class: "end" }, h("time", { title: full(m.ts) }, S.folder === "snoozed" && m.snooze ? soon(m.snooze) : when(m.ts)),
      h("div", { class: "marks" }, m.replied ? icon("reply") : "", S.q || S.folder.startsWith("q-") || ["all", "starred"].includes(S.folder) ? h("small", {}, folderName(m.folder)) : "", ib("star", m.star ? tr("Remove star") : tr("Add star"), () => act([m], m.star ? "unstar" : "star"), "star" + (m.star ? " on" : "")))));
  return e;
}
function draftRow(m) {
  const to = m.to.map(nameOf).join(", ") || tr("No recipient");
  return h("article", { class: "row", onclick: (e) => { if (!e.target.closest("button")) e.currentTarget.querySelector("a").click(); } }, stamp(m.to[0] || { name: "?", addr: "" }),
    h("div", { class: "mid" }, h("a", { class: "who", href: "#", onclick: (e) => { e.preventDefault(); e.stopPropagation(); openDraft(m); } }, to), h("div", { class: "sub" }, m.subject || tr("(no subject)")), h("div", { class: "snip" }, m.snippet || tr("(empty)")),
      m.error ? h("p", { class: "err", style: { margin: ".4rem 0 0" } }, m.error) : ""),
    h("div", { class: "end" }, h("time", {}, m.state === "queued" ? tr("Goes out {0}", soon(m.due)) : m.state === "sending" ? tr("Sending") : when(m.ts)),
      h("div", { class: "marks" }, m.files.length ? icon("clip") : "", ib("trash", m.state === "queued" ? tr("Cancel sending and delete") : tr("Delete draft"), attempt(async () => { if (await ask(tr("Delete this message?"), tr("Drafts don't go through the trash."), tr("Delete"), true)) { await api("discard", { id: m.id }); load(true); } }), "star"))));
}
const openDraft = attempt(async (m) => compose(m.state === "queued" ? await api("unsend", { id: m.id }) : m));
let lastPick = null;
function toggle(m, range) {
  S.every = null;
  const ids = S.items.map((i) => i.tid), a = ids.indexOf(lastPick), b = ids.indexOf(m.tid);
  if (range && a >= 0) ids.slice(Math.min(a, b), Math.max(a, b) + 1).forEach((t) => S.sel.add(t));
  else S.sel.has(m.tid) ? S.sel.delete(m.tid) : S.sel.add(m.tid);
  lastPick = m.tid; drawRows(); drawHead();
}
const copy = attempt(async (t, msg) => { await navigator.clipboard.writeText(t).catch(() => { throw new Error(tr("The browser didn't allow copying.")); }); toast(msg); });

// ---------- actions ----------
const DONE = { archive: tr("Archived"), trash: tr("Moved to the trash"), inbox: tr("Moved to the inbox"), spam: tr("Marked as spam") };
const act = attempt(async (items, what, value, said) => {
  const keys = Array.isArray(items) && typeof items[0] === "string" ? items : allKeys(items);
  if (!keys.length) return;
  const flag = { read: ["seen", 1], unread: ["seen", 0], star: ["star", 1], unstar: ["star", 0] }[what], hit = S.items.filter((i) => i.keys.some((k) => keys.includes(k)));
  const leaves = !flag && !["tag", "untag", "mute", "unmute"].includes(what);
  if (flag) for (const i of hit) i[flag[0]] = flag[1];
  else if (S.view === "mail" && !S.q && leaves && !["all", "starred", "waiting"].includes(S.folder) && !/^[tq]-/.test(S.folder)) S.items = S.items.filter((i) => !hit.includes(i));
  if (leaves || what === "unread") { hit.forEach((i) => S.sel.delete(i.tid)); if (S.open && (S.thread?.messages.some((m) => keys.includes(m.key)))) after(hit); }
  drawRows(); drawHead();
  try {
    const r = { undo: [] }; S.every = null;
    for (let i = 0; i < keys.length; i += 1000) { const x = await api("act", { keys: keys.slice(i, i + 1000), do: what, value }); r.undo.push(...x.undo); B.counts = x.counts; } drawSide();
    if (said) toast(said, r.undo.length ? { action: tr("Undo"), run: attempt(async () => { for (let i = 0; i < r.undo.length; i += 1000) { const u = r.undo.slice(i, i + 1000); await api("act", { keys: u.map((x) => x.key), do: "restore", value: u }); } load(true); }) } : {});
    if (S.thread && flag) { S.thread.messages.forEach((m) => { if (keys.includes(m.key)) m[flag[0]] = flag[1]; }); if (S.open && what !== "read") drawReader(true); }
  } finally { if (S.view === "mail") load(true); }
});
function after() { S.thread = null; go(listHash()); }
const moveTo = (keys, id) => id === "spam" ? act(keys, "spam", null, tr("Marked as spam.")) : act(keys, "move", id, (DONE[id] || tr("Moved to {0}", folderName(id))) + ".");
const moveMenu = (at, keys, here) => menu(at, [{ title: tr("Move to") }, ...SYS.filter(([id]) => ["inbox", "archive", "spam", "trash"].includes(id) && id !== here).map(([id, l, ic]) => ({ label: l, icon: ic, run: () => moveTo(keys, id) })), "-",
  ...B.folders.filter((f) => !f.files && f.id !== here).map((f) => ({ label: f.name, color: f.color, run: () => moveTo(keys, f.id) })), { label: tr("New folder"), icon: "plus", run: async () => { const id = await newFolder(0); if (id) moveTo(keys, id); } }]);
const snoozeMenu = (at, items) => menu(at, pickTime(tr("Back to the inbox"), (t) => act(items, "snooze", t, tr("Snoozed until {0}.", soon(t)))));
const erase = async (items) => { if (await ask(tr("Delete for good?"), tr("It can't be recovered afterwards."), tr("Delete for good"), true)) act(items, "erase", null, tr("Deleted for good.")); };
function actionBar(items, short) {
  const f = items[0].folder, keys = typeof items[0].keys === "object" ? allKeys(items) : items.map((m) => m.key), bin = f === "trash" || f === "spam", un = items.some((i) => !i.seen);
  return [
    bin ? ib("inbox", f === "spam" ? tr("Not spam") : tr("Restore to inbox"), () => f === "spam" ? act(keys, "ham", null, tr("Moved to the inbox. This sender is now trusted.")) : moveTo(keys, "inbox")) : f === "archive" ? ib("inbox", tr("Move to the inbox"), () => moveTo(keys, "inbox")) : f !== "sent" ? ib("archive", tr("Archive (e)"), () => moveTo(keys, "archive")) : "",
    f === "spam" || f === "sent" ? "" : f === "trash" ? "" : ib("spam", tr("Mark as spam (!)"), () => moveTo(keys, "spam")),
    ib("trash", bin ? tr("Delete for good") : tr("Delete (#)"), () => bin ? erase(keys) : moveTo(keys, "trash")),
    ib("unread", un && short ? tr("Mark as read") : tr("Mark as unread (u)"), () => act(keys, un && short ? "read" : "unread")),
    f === "inbox" ? ib("clock", tr("Snooze"), (e) => snoozeMenu(e.currentTarget, keys), "hd") : "", ib("folder", tr("Move to a folder (v)"), (e) => moveMenu(e.currentTarget, keys, f)), ib("tag", tr("Tags (l)"), (e) => tagMenu(e.currentTarget, keys, items.length === 1 ? items[0].tags || [] : S.open && S.thread ? S.thread.messages.flatMap((m) => m.tags) : []), short ? "" : "hd"),
  ];
}
const rowMenu = (at, items) => { const keys = allKeys(items), f = items[0].folder; menu(at, [
  items.length === 1 && { label: tr("Reply"), icon: "reply", run: () => replyTo(items[0].key, "reply") }, f !== "archive" && { label: tr("Archive##verb"), icon: "archive", run: () => moveTo(keys, "archive") },
  { label: items.some((i) => !i.seen) ? tr("Mark as read") : tr("Mark as unread"), icon: "unread", run: () => act(keys, items.some((i) => !i.seen) ? "read" : "unread") }, f === "inbox" && { label: tr("Snooze"), icon: "clock", run: () => snoozeMenu(at, keys) },
  { label: tr("Move to a folder"), icon: "folder", run: () => moveMenu(at, keys, f) }, { label: tr("Tags"), icon: "tag", run: () => tagMenu(at, keys, items.length === 1 ? items[0].tags : []) }, "-", f === "spam" ? { label: tr("Not spam"), icon: "shield", run: () => act(keys, "ham", null, tr("Moved to the inbox.")) } : { label: tr("Mark as spam"), icon: "spam", run: () => moveTo(keys, "spam") },
  ["trash", "spam"].includes(f) ? { label: tr("Delete for good"), icon: "trash", danger: true, run: () => erase(keys) } : { label: tr("Delete"), icon: "trash", danger: true, run: () => moveTo(keys, "trash") }]); };

// ---------- reading ----------
let reads = 0;
async function drawReader(keep) {
  if (!reader) return;
  const my = ++reads;
  panes.classList.toggle("reading", !!S.open); document.body.classList.toggle("reading-now", !!S.open);
  if (!S.open) { S.thread = null; reader.replaceChildren(h("div", { class: "empty" }, h("img", { src: "/assets/icon.svg", alt: "" }), h("h2", {}, tr("Choose a message")), h("p", {}, tr("Or press C to write a new one.")))); for (const r of rowsBox.querySelectorAll(".on")) r.classList.remove("on"); return; }
  if (!keep) {
    if (S.thread && !S.thread.messages.some((m) => m.key === S.open)) S.thread = null;
    if (!S.thread) reader.replaceChildren(h("p", { class: "boot" }, tr("Opening…")));
    try { S.thread = await api("thread?k=" + encodeURIComponent(S.open)); } catch (e) { if (my === reads) { S.thread = null; reader.replaceChildren(h("div", { class: "empty" }, h("h2", {}, tr("Couldn't open it")), h("p", {}, e.message), btn(tr("Back"), () => go(listHash())))); } return; }
    if (my !== reads) return;
  }
  const t = S.thread, ms = t.messages, last = ms.at(-1), un = ms.filter((m) => !m.seen);
  if (!last) return go(listHash());
  const scroll = keep ? $(".read", reader)?.scrollTop : 0;
  const box = h("div", { class: "read" }, h("h1", {}, t.subject || tr("(no subject)")), t.muted || ms.some((m) => m.tags.length) ? h("div", { class: "tgs" }, t.muted ? h("span", { class: "opt" }, icon("mute"), tr("Muted ")) : "", [...new Set(ms.flatMap((m) => m.tags))].map((x) => tagChip(x, () => act(ms.map((m) => m.key), "untag", x).then(reopen)))) : "",
    ms.map((m, i) => message(m, i === ms.length - 1 || !m.seen || m.key === S.open)),
    last.folder === "spam" ? "" : h("div", { class: "reply" }, btn(tr("Reply"), () => replyTo(last.key, "reply"), "", "reply"), last.to.length + (last.replyTo.length || 1) > 2 ? btn(tr("Reply to all"), () => replyTo(last.key, "all"), "", "all2") : "", btn(tr("Forward"), () => replyTo(last.key, "forward"), "", "forward")));
  reader.replaceChildren(h("div", { class: "rh" }, ib("back", tr("Back to the list"), () => go(listHash()), "back"), ...actionBar(ms.length ? ms.filter((m) => m.folder === (ms.find((x) => x.key === S.open) || last).folder) : ms), h("span", { class: "gap" }),
    ib("star", tr("Star (s)"), () => act([last.key], last.star ? "unstar" : "star"), last.star ? "on" : ""), ib("more", tr("More"), (e) => moreMenu(e.currentTarget, last))), box);
  if (keep) box.scrollTop = scroll;
  drawRows();
  if (un.length && !keep) {
    api("act", { keys: un.map((m) => m.key), do: "read" }).then((r) => { B.counts = r.counts; const it = S.items.find((i) => i.tid === t.tid); if (it) it.seen = 1; drawRows(); drawSide(); }).catch(() => {});
    un.forEach((m) => { m.seen = 1; });
  }
}
const moreMenu = (at, m) => menu(at, [...extrasMenu(at, m), m.folder !== "sent" && { label: tr("Snooze"), icon: "clock", run: () => snoozeMenu(at, [m.key]) }, { label: tr("Create a rule from this one"), icon: "tag", run: () => ruleForm({ if: { match: "all", rules: [{ f: "from", op: "has", v: [m.from.addr] }] } }) }, { label: tr("Find more like this one"), icon: "sliders", run: () => openFilter({ match: "all", rules: [{ f: "from", op: "has", v: [m.from.addr] }, { f: "subject", op: "has", v: [m.subject.replace(/^((re|fw|fwd|enc|res)\s*:\s*)+/i, "").trim()].filter(Boolean) }] }) },
  { label: tr("Print"), icon: "print", run: () => print() }, { label: tr("Download original (.eml)"), icon: "down", run: () => { location.href = "/api/raw?k=" + encodeURIComponent(m.key); } },
  m.unsub && { label: tr("Unsubscribe"), icon: "x", run: () => unsubscribe(m) }, m.folder !== "sent" && "-", m.folder !== "sent" && { label: tr("Block {0}", m.from.addr), icon: "ban", danger: true, run: () => block(m) }]);
const block = attempt(async (m) => { if (!await ask(tr("Block {0}?", m.from.addr), tr("The next messages from this address go straight to spam. You can unblock it in settings."), tr("Block"), true)) return; B.blocked = (await api("sender", { addr: m.from.addr, rule: "block" })).blocked; act([m.key], "spam", null, tr("Sender blocked.")); });
const unsubscribe = async (m) => { try { const r = await api("unsubscribe", { key: m.key }); if (r.done) return toast(tr("Unsubscribed. One last message may still arrive.")); } catch { /* by hand, then */ } if (m.unsub.startsWith("https:")) { if (await ask(tr("Unsubscribe?"), tr("Opens a page at {0} in a new tab.", new URL(m.unsub).hostname), tr("Open page"))) open(m.unsub, "_blank", "noopener"); } else { const [a, q] = m.unsub.slice(7).split("?"); compose({ to: [{ name: "", addr: decodeURIComponent(a) }], subject: new URLSearchParams(q).get("subject") || "unsubscribe" }); } };

function message(m, open) {
  const box = h("article", { class: "msg" });
  const draw = () => {
    if (!open) { box.replaceChildren(h("div", { class: "mh fold", role: "button", tabindex: 0, onclick: () => { open = true; draw(); }, onkeydown: (e) => { if (e.key === "Enter") { open = true; draw(); } } }, stamp(m.from), h("div", { class: "p" }, h("b", {}, nameOf(m.from)), h("div", { class: "snip" }, m.snippet)), h("span", { class: "t" }, h("time", {}, when(m.ts))))); return; }
    const mine = m.folder === "sent";
    box.replaceChildren(h("div", { class: "mh" }, stamp(m.from),
      h("div", { class: "p" }, h("b", {}, nameOf(m.from)), " ", !mine && m.auth === "pass" ? h("span", { class: "ok", title: tr("The domain confirmed that it sent this message") }, tr("✓ verified sender")) : !mine && m.auth === "fail" ? h("span", { class: "ok no" }, tr("not verified")) : "",
        h("div", { class: "a" }, m.from.addr), h("div", { class: "a" }, tr("To {0}", m.to.map((p) => B.addresses.includes(p.addr.toLowerCase()) ? tr("me") : nameOf(p)).join(", ") || tr("hidden recipients")))),
      h("div", { class: "t" }, h("time", { title: full(m.ts) }, when(m.ts) + (m.ts < midnight() ? ", " + hour(m.ts) : "")), ib("reply", tr("Reply to this one"), () => replyTo(m.key, "reply")))),
      m.folder === "spam" ? h("div", { class: "note bad" }, h("div", {}, h("b", {}, tr("This is in spam. Don't open its links or attachments.")), m.why.length ? h("ul", {}, m.why.map((w) => h("li", {}, w))) : ""), btn(tr("Not spam"), () => act([m.key], "ham", null, tr("Moved to the inbox. This sender is now trusted.")), "small", "shield")) :
        !mine && m.score >= 2.5 ? h("div", { class: "note warn" }, h("div", {}, h("b", {}, tr("Be careful with this message.")), h("ul", {}, m.why.map((w) => h("li", {}, w)))), btn(tr("It's spam"), () => moveTo([m.key], "spam"), "small", "spam")) : "",
      m.code ? h("div", {}, h("div", { class: "codebox" }, h("b", {}, m.code), btn(tr("Copy"), () => copy(m.code, tr("Code copied.")), "small", "copy"))) : "",
      m.note ? h("button", { type: "button", class: "memo", title: tr("Edit the note"), onclick: () => noteForm(m) }, icon("note"), m.note) : "", m.follow ? h("p", { class: "hint", style: { "margin-top": ".8rem" } }, m.follow < Date.now() / 1000 ? tr("No reply yet.") : tr("You'll be told if there is no reply by {0}.", soon(m.follow))) : "", inviteCard(m), m.html ? htmlBody(m) : textBody(m.text), attachments(m));
  };
  draw(); return box;
}
function htmlBody(m) {
  const wrap = h("div"), spam = m.folder === "spam";
  const show = (img) => {
    const f = h("iframe", { class: "html", title: tr("Message"), sandbox: "allow-same-origin allow-popups allow-popups-to-escape-sandbox", src: `/api/body?k=${encodeURIComponent(m.key)}${img ? "&img=1" : ""}` });
    f.addEventListener("load", () => {
      const d = f.contentDocument; if (!d?.body) return;
      const fit = () => { f.style.height = "0"; f.style.height = d.documentElement.scrollHeight + 2 + "px"; };
      fit(); d.querySelectorAll("img").forEach((i) => i.addEventListener("load", fit)); new ResizeObserver(() => { if (f.clientWidth !== f._w) { f._w = f.clientWidth; fit(); } }).observe(f);
      d.addEventListener("keydown", (e) => keys(e));
    });
    wrap.replaceChildren(m.remote && !img ? h("div", { class: "note" }, h("div", {}, tr("Pictures from the internet are hidden, so the sender can't tell that you opened this.")), btn(tr("Show pictures"), () => show(true), "small", "files")) : "", f);
  };
  show(B.settings.images && !spam); return wrap;
}
function textBody(text) {
  const lines = (text || tr("(message without text)")).split("\n"); let cut = lines.length;
  while (cut > 0 && (/^\s*>/.test(lines[cut - 1]) || !lines[cut - 1].trim())) cut--;
  if (cut < lines.length && cut > 0 && /(escreveu|wrote|écrit|escribió):?\s*$/i.test(lines[cut - 1])) cut--;
  const quoted = lines.slice(cut).join("\n").trim(), q = quoted && cut > 0 ? h("div", { class: "txt quoted", hidden: true }, links(quoted)) : null;
  return h("div", {}, h("div", { class: "txt" }, links(lines.slice(0, cut || undefined).join("\n"))), q && h("button", { type: "button", class: "link", onclick: (e) => { q.hidden = !q.hidden; e.target.textContent = q.hidden ? tr("Show quoted message") : tr("Hide quoted message"); } }, tr("Show quoted message")), q);
}
const links = (t) => t.split(/(https?:\/\/[^\s<>"']+[^\s<>"'.,;:!?)\]])/).map((p, i) => i % 2 ? h("a", { href: p, target: "_blank", rel: "noopener noreferrer" }, p) : p);
function attachments(m) {
  if (!m.files.length) return "";
  return h("div", { class: "atts" }, h("h3", {}, plural(m.files.length, tr("attachment"), tr("attachments")), " · ", bytes(m.files.reduce((n, f) => n + f.size, 0)), m.files.length > 1 ? h("a", { href: "/api/zip?k=" + encodeURIComponent(m.key) }, tr("Download all")) : ""),
    h("div", { class: "cards" }, m.files.map((f) => fileCard(f, m.files, { noPic: m.folder === "spam", who: "" }))));
}

// ---------- files ----------
function fileCard(f, all, o = {}) {
  const ref = refOf(f), pic = !o.noPic && WEB_IMG.test(f.name) && f.size < 8e6;
  return h("div", { class: "fc" + (S.fsel.has(ref) ? " sel" : ""), draggable: "true", ondragstart: (e) => e.dataTransfer.setData("text/file", JSON.stringify(S.fsel.has(ref) ? [...S.fsel] : [ref])) },
    h("button", { type: "button", class: "pic", "aria-label": tr("Open {0}", f.name), onclick: () => openView(all, f) }, pic ? h("img", { src: fileUrl(ref), alt: "", loading: "lazy" }) : sheet(f)),
    h("div", { class: "cap" }, h("b", { title: f.name }, f.name), h("small", {}, bytes(f.size) + (f.ts ? " · " + when(f.ts) : "")), o.who === "" ? "" : h("small", {}, f.who ? (f.sent ? tr("Sent by me##one file") : f.who) : tr("Uploaded by me##one file"))),
    o.pick ? h("input", { type: "checkbox", class: "tick", "aria-label": tr("Select {0}", f.name), checked: S.fsel.has(ref), onchange: () => pickFile(ref) }) : "", ib("more", tr("Options for {0}", f.name), (e) => fileMenu(e.currentTarget, [f])));
}
const pickFile = (ref) => { S.fsel.has(ref) ? S.fsel.delete(ref) : S.fsel.add(ref); drawFiles(true); };
function fileMenu(at, fs) {
  const refs = fs.map(refOf), f = fs[0], one = fs.length === 1, own = refs.every((r) => r.startsWith("u:"));
  menu(at, [one && { title: f.name }, { label: tr("Download"), icon: "down", run: () => { location.href = one ? fileUrl(refs[0], true) : "/api/zip?refs=" + encodeURIComponent(refs.join(",")); } },
    { label: tr("Send by email"), icon: "send", run: attempt(async () => { toast(tr("Attaching…"), { ms: 1500 }); compose({ files: (await api("files", { do: "attach", refs })).files }); }) },
    { label: tr("Save to a folder"), icon: "folder", run: () => fileFolderMenu(at, refs, f.folder) }, one && f.key && S.view === "files" && { label: tr("Open the message"), icon: "unread", run: () => go(`#/${f.sent ? "sent" : "all"}/${encodeURIComponent(f.key)}`) },
    own && "-", own && { label: tr("Delete file"), icon: "trash", danger: true, run: attempt(async () => { if (await ask(tr("Delete for good?"), one ? f.name : plural(fs.length, tr("file"), tr("files")), tr("Delete"), true)) { await api("files", { do: "delete", refs }); S.fsel.clear(); drawFiles(); } }) }]);
}
const putIn = attempt(async (refs, id) => { await api("files", { do: "place", refs, folder: id }); S.fsel.clear(); toast(id ? tr("Saved in {0}.", folderName(id)) : tr("Removed from the folder.")); if (S.view === "files") drawFiles(); });
const fileFolderMenu = (at, refs, here) => menu(at, [{ title: tr("Save in") }, ...B.folders.filter((x) => x.files === 1 && x.id !== here).map((x) => ({ label: x.name, color: x.color, run: () => putIn(refs, x.id) })), { label: tr("New folder"), icon: "plus", run: async () => { const id = await newFolder(1); if (id) putIn(refs, id); } }, here && "-", here && { label: tr("Remove from this folder"), icon: "x", run: () => putIn(refs, "") }]);

let fdraw = 0, fcache = null;
const drawFiles = attempt(async (same) => {
  const my = ++fdraw; document.body.classList.remove("reading-now");
  if (S.fq || document.activeElement !== searchBox) { searchBox.value = S.fq; clearQ.hidden = !S.fq; }
  let page = $(".fpage");
  if (!page || !same) { page = h("div", { class: "fpage" }, h("p", { class: "boot" }, tr("Opening the files…"))); main.replaceChildren(h("section", { class: "pane", "aria-label": tr("Files") }, h("div", { class: "lh" }), page)); }
  const home = !S.by, inFolder = S.by === "folder" ? folderInfo(S.v) : null;
  const title = S.by === "kind" ? KIND[S.v]?.[0] : S.by === "folder" ? inFolder?.name || tr("Folder") : S.by === "person" ? S.v : S.by === "sent" ? tr("Sent by me") : S.by === "mine" ? tr("Uploaded by me") : S.by === "search" ? `"${S.fq}"` : S.by ? tr("All") : "";
  if (!same) fcache = home ? await api("fileshome") : await api("files?" + new URLSearchParams({ by: S.by === "search" || S.by === "every" ? "" : S.by, v: S.v, q: S.fq, sort: S.sort }));
  if (my !== fdraw || S.view !== "files") return;
  const d = fcache, head = $(".lh", main), sel = (home ? d.recent : d.items).filter((f) => S.fsel.has(refOf(f)));
  if (sel.length) head.replaceChildren(ib("x", tr("Clear selection"), () => { S.fsel.clear(); drawFiles(true); }), h("h1", {}, plural(sel.length, tr("file"), tr("files"))), btn(tr("Actions"), (e) => fileMenu(e.currentTarget, sel), "small", "more"));
  else head.replaceChildren(h("div", { class: "crumb" }, home ? h("span", {}, tr("Files")) : [h("a", { href: "#/files" }, tr("Files")), "/", h("span", {}, title)]), inFolder ? ib("more", tr("Folder options"), (e) => folderMenu(e.currentTarget, inFolder)) : "",
    home ? "" : ib("caret", tr("Sort"), (e) => menu(e.currentTarget, [["date", tr("Newest")], ["name", tr("Name")], ["size", tr("Size")]].map(([k, l]) => ({ label: l, icon: S.sort === k ? "check" : "", run: () => { S.sort = k; drawFiles(); } })))),
    home ? "" : ib(S.grid ? "list" : "grid", S.grid ? tr("View as list") : tr("View as grid"), () => { S.grid = !S.grid; store.set("grid", S.grid); drawFiles(true); }), btn(tr("Upload"), () => chooseFiles((fs) => uploadHere(fs)), "small", "up"));
  const folder = (href, name, sub, color, peek, id) => { const e = h("a", { class: "folder", href, style: { "--c": color } }, h("span", { class: "tab" }), h("span", { class: "peek" }, peek.map((r) => h("img", { src: fileUrl(r), alt: "", loading: "lazy" }))), h("span", { class: "front" }, h("b", {}, name), h("small", {}, sub))); if (id) dropTarget(e, "text/file", (refs) => putIn(refs, id)); return e; };
  const info = (g) => `${plural(g.n, tr("file"), tr("files"))} · ${bytes(g.size)}`;
  if (home) {
    const own = B.folders.filter((f) => f.files === 1), got = new Map(d.own.map((g) => [g.v, g]));
    page.replaceChildren(...[h("h2", {}, tr("My folders"), btn(tr("New folder"), () => newFolder(1), "small", "plus")),
      own.length ? h("div", { class: "folders" }, own.map((f) => { const g = got.get(f.id); return folder("#/files/folder/" + f.id, f.name, g ? info(g) : tr("Empty"), f.color, g?.peek || [], f.id); })) : h("p", { class: "hint" }, tr("Create folders to gather files from different messages, for example Invoices or Contracts.")),
      d.kinds.length ? [h("h2", {}, tr("By type")), h("div", { class: "folders" }, d.kinds.map((g) => folder("#/files/kind/" + g.v, (KIND[g.v] || KIND.other)[0], info(g), (KIND[g.v] || KIND.other)[1], g.peek)))] : "",
      d.people.length ? [h("h2", {}, tr("By person")), h("div", { class: "folders" }, d.people.slice(0, 12).map((g) => folder("#/files/person/" + encodeURIComponent(g.v), g.who || g.v, info(g), colorOf(g.v), g.peek)))] : "",
      h("h2", {}, tr("Recent"), h("a", { class: "btn small", href: "#/files/every" }, tr("See all")), h("a", { class: "btn small hd", href: "#/files/mine" }, tr("Uploaded by me")), h("a", { class: "btn small hd", href: "#/files/sent" }, tr("Sent by me"))),
      d.recent.length ? h("div", { class: "cards" }, d.recent.map((f) => fileCard(f, d.recent, { pick: true }))) : h("p", { class: "hint" }, tr("Attachments you receive and send appear here. You can also drag files from your computer onto this page."))].flat());
  } else if (!d.items.length) page.replaceChildren(h("div", { class: "empty" }, h("h2", {}, S.fq ? tr("Nothing found") : tr("No files here")), h("p", {}, inFolder ? tr("Drag files here, or use Save to a folder.") : "")));
  else {
    const more = d.more ? h("p", { style: { "text-align": "center", "margin-top": "1.2rem" } }, btn(tr("Show more"), attempt(async () => { const r = await api("files?" + new URLSearchParams({ by: ["search", "every"].includes(S.by) ? "" : S.by, v: S.v, q: S.fq, sort: S.sort, offset: d.items.length })); d.items.push(...r.items); d.more = r.more; drawFiles(true); }))) : "";
    page.replaceChildren(S.grid ? h("div", { class: "cards" }, d.items.map((f) => fileCard(f, d.items, { pick: true }))) :
      h("table", { class: "tbl" }, h("thead", {}, h("tr", {}, h("th", {}, tr("Name")), h("th", { class: "hm" }, tr("From")), h("th", {}, tr("Date")), h("th", {}, tr("Size")), h("th", {}, h("span", { class: "sr" }, tr("Options"))))),
        h("tbody", {}, d.items.map((f) => h("tr", {}, h("td", {}, h("button", { type: "button", onclick: () => openView(d.items, f) }, f.name)), h("td", { class: "hm" }, f.sent ? tr("me") : f.who || tr("me")), h("td", {}, when(f.ts)), h("td", {}, bytes(f.size)), h("td", {}, ib("more", tr("Options for {0}", f.name), (e) => fileMenu(e.currentTarget, [f]))))))), more);
  }
  page.dataset.drop = inFolder ? tr("Drop to save in {0}", inFolder.name) : tr("Drop to save in your files"); osDrop(page, uploadHere);
});
const uploadHere = attempt(async (fs) => {
  const folder = S.by === "folder" ? S.v : ""; let ok = 0;
  for (const f of fs) { const t = toast(tr("Uploading {0}…", f.name), { ms: 6e5 }), s = t.firstChild; try { await upload(f, (p) => { s.textContent = tr("Uploading {0}: {1}%", f.name, Math.round(p * 100)); }, { drive: 1, folder }); ok++; } catch (e) { toast(`${f.name}: ${e.message}`, { err: true, ms: 9000 }); } t.remove(); }
  if (ok) { toast(plural(ok, tr("file saved."), tr("files saved."))); if (S.view === "files") drawFiles(); }
});
function osDrop(e, run) {
  if (e._drop) return; e._drop = true; e.dataset.drop ||= tr("Drop here to attach"); let deep = 0; const has = (x) => x.dataTransfer?.types.includes("Files");
  e.addEventListener("dragenter", (x) => { if (has(x)) { x.preventDefault(); deep++; e.classList.add("dropping"); } }); e.addEventListener("dragover", (x) => { if (has(x)) x.preventDefault(); });
  e.addEventListener("dragleave", () => { if (--deep <= 0) { deep = 0; e.classList.remove("dropping"); } });
  e.addEventListener("drop", (x) => { deep = 0; e.classList.remove("dropping"); if (has(x) && x.dataTransfer.files.length) { x.preventDefault(); x.stopPropagation(); run([...x.dataTransfer.files]); } });
}
function chooseFiles(run) { const i = h("input", { type: "file", multiple: true, hidden: true }); i.onchange = () => { run([...i.files]); i.remove(); }; document.body.append(i); i.click(); }
function upload(file, onprogress, o = {}) {
  const max = o.drive ? B.limits.drive : B.limits.attach; let x;
  const p = new Promise((ok, no) => {
    if (file.size > max) return no(new Error(tr("is over {0} MB", Math.floor(max / 1048576))));
    x = new XMLHttpRequest(); x.open("POST", "/api/upload?" + new URLSearchParams({ name: file.name || tr("picture.png"), ...o }));
    x.setRequestHeader("X-CSRF", B.csrf); x.setRequestHeader("Content-Type", file.type || "application/octet-stream");
    x.upload.onprogress = (e) => e.lengthComputable && onprogress(e.loaded / e.total);
    x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch { /* not ours */ } x.status === 200 ? ok(d) : no(new Error(d.error || tr("couldn't be sent"))); };
    x.onerror = () => no(new Error(tr("the connection dropped"))); x.onabort = () => no(new Error("cancelado")); x.send(file);
  });
  p.stop = () => x?.abort(); return p;
}

// viewer
let viewer = null;
addEventListener("popstate", () => { if (viewer) closeView(true); else if (C?.hist) { C.hist = false; C.close().then((ok) => { if (!ok && C) { C.hist = true; history.pushState({ over: 1 }, ""); } }); } });
function closeView(quiet) { if (!viewer) return; const v = viewer; viewer = null; if (!quiet && history.state?.over) history.back(); v.el.remove(); removeEventListener("keydown", v.keys, true); if (!quiet) v.from?.focus?.(); }
function openView(all, f) {
  closeView(true); let i = Math.max(0, all.indexOf(f)); const from = document.activeElement, el = h("div", { class: "view", role: "dialog", "aria-modal": "true", "aria-label": tr("View file") });
  const step = (n) => { if (all.length > 1) { i = (i + n + all.length) % all.length; draw(); } };
  const draw = () => {
    const x = all[i], ref = refOf(x), url = fileUrl(ref), ext = extOf(x.name).toLowerCase(); let body;
    if (WEB_IMG.test(x.name)) body = h("img", { src: url, alt: x.name });
    else if (["mp4", "webm", "mov"].includes(ext)) body = h("video", { src: url, controls: true });
    else if (["mp3", "m4a", "wav", "ogg", "opus"].includes(ext)) body = h("audio", { src: url, controls: true });
    else if ((ext === "pdf" && navigator.pdfViewerEnabled !== false) || ["txt", "md", "csv", "log"].includes(ext)) body = h("iframe", { src: url, title: x.name });
    else if (READS.includes(extFull(x.name))) body = readDoc(ref);
    else body = h("div", { class: "none" }, sheet(x), h("p", {}, ext === "pdf" ? tr("This browser opens PDFs in another tab.") : tr("This kind of file opens on your device.")), h("p", { style: { "margin-top": "1rem" } }, h("a", { class: "btn primary", href: ext === "pdf" ? url : fileUrl(ref, true), target: ext === "pdf" ? "_blank" : null, rel: "noopener" }, icon("down"), ext === "pdf" ? tr("Open PDF") : tr("Download"))));
    el.replaceChildren(h("header", {}, ib("x", tr("Close"), () => closeView()), h("div", {}, h("b", {}, x.name), h("small", {}, bytes(x.size) + (all.length > 1 ? tr(" · {0} of {1}", i + 1, all.length) : ""))), h("a", { class: "ib", href: fileUrl(ref, true), "aria-label": tr("Download"), title: tr("Download") }, icon("down")), ib("more", tr("More options"), (e) => fileMenu(e.currentTarget, [x]))),
      h("div", { class: "stage", onclick: (e) => { if (e.target === e.currentTarget) closeView(); } }, body, all.length > 1 ? [ib("back", tr("Previous"), () => step(-1), "go prev"), ib("next", tr("Next"), () => step(1), "go next")] : ""));
    el.querySelector("button").focus();
  };
  const keysV = (e) => { if ($(".menu")) return; const k = { Escape: () => closeView(), ArrowLeft: () => step(-1), ArrowRight: () => step(1) }[e.key]; if (k) { e.preventDefault(); e.stopPropagation(); k(); } else if (e.key === "Tab") { const b = [...el.querySelectorAll("button,a,video,audio,iframe")], n = b.indexOf(document.activeElement); if (e.shiftKey && n <= 0) { e.preventDefault(); b.at(-1).focus(); } else if (!e.shiftKey && n === b.length - 1) { e.preventDefault(); b[0].focus(); } } };
  viewer = { el, keys: keysV, from }; history.pushState({ over: 1 }, ""); document.body.append(el); addEventListener("keydown", keysV, true); draw();
}

// ---------- writing ----------
let C = null, contacts = null;
const esc = (t) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const toHtml = (t) => esc(t).replace(/\n/g, "<br>");
const signature = () => B.settings.signature ? `<br><br>${toHtml(B.settings.signature)}` : "";
const replyTo = attempt(async (key, how) => {
  const t = S.thread?.messages.find((m) => m.key === key) || (await api("thread?k=" + encodeURIComponent(key))).messages.find((m) => m.key === key);
  const mine = B.addresses, from = t.folder === "sent" ? mine.find((a) => a === t.from.addr.toLowerCase()) : mine.find((a) => t.to.some((p) => p.addr.toLowerCase() === a)), others = (l) => l.filter((p, i) => !mine.includes(p.addr.toLowerCase()) && l.findIndex((x) => x.addr.toLowerCase() === p.addr.toLowerCase()) === i);
  const pre = (p, s) => new RegExp(`^${p}:`, "i").test(s) ? s : `${p}: ${s}`;
  const back = t.folder === "sent" ? t.to.filter((p) => p.kind === "To") : t.replyTo.length ? t.replyTo : [t.from];
  if (how === "forward") {
    let files = []; if (t.files.length) { toast(tr("Adding the attachments…"), { ms: 2000 }); files = (await api("files", { do: "attach", refs: t.files.map(refOf) })).files; }
    return compose({ from, forward: true, reply: key, files, subject: pre("Fwd", t.subject), html: tr("<br>{0}<br><br>---------- Forwarded message ----------<br>From: {1} &lt;{2}&gt;<br>Date: {3}<br>Subject: {4}<br><br>{5}", signature(), esc(nameOf(t.from)), esc(t.from.addr), esc(full(t.ts)), esc(t.subject), toHtml(t.text)) });
  }
  compose({ from, reply: key, to: how === "all" ? others([...back, ...t.to.filter((p) => p.kind === "To")]) : others(back).length ? others(back) : back, cc: how === "all" ? others(t.to.filter((p) => p.kind === "Cc")).filter((p) => !back.some((b) => b.addr === p.addr)) : [], subject: pre("Re", t.subject),
    html: tr("<br>{0}<br><br>{1}, {2} wrote:<blockquote>{3}</blockquote>", signature(), esc(full(t.ts)), esc(nameOf(t.from)), toHtml(t.text.slice(0, 60000))) });
});
async function compose(d = {}) {
  if (C) { if (C.el.classList.contains("min")) C.el.classList.remove("min"); if (!await C.close()) return; }
  if (!B.canSend) toast(tr("Sending is not set up on the server: SMTP_LOGIN and SMTP_KEY are missing."), { err: true });
  api("people").then((p) => { contacts = p; }).catch(() => {});
  const c = C = { id: d.id || "", files: (d.files || []).map((f) => ({ ...f, done: 1 })), dirty: false, saving: null, dead: false };
  const status = h("small", { role: "status" }), title = h("span", {}, d.subject || tr("New message"));
  const change = () => { c.dirty = true; status.textContent = ""; clearTimeout(c.timer); c.timer = setTimeout(() => save().catch(() => { status.textContent = tr("Not saved"); }), 1500); };
  const F = { to: people(tr("To"), d.to), cc: people("Cc", d.cc), bcc: people("Bcc", d.bcc) };
  F.cc.el.hidden = !d.cc?.length; F.bcc.el.hidden = !d.bcc?.length;
  if (F.cc.el.hidden || F.bcc.el.hidden) F.to.el.append(h("button", { type: "button", class: "link", onclick: (e) => { F.cc.el.hidden = F.bcc.el.hidden = false; e.target.remove(); F.cc.input.focus(); } }, "Cc Bcc"));
  const fromSel = B.addresses.length > 1 || d.from ? h("select", { id: "c-from", onchange: () => change() }, B.addresses.map((a) => h("option", { value: a, selected: a === d.from }, a))) : null;
  const opt = { each: !!d.each, remind: d.remind || 0 }, opts = h("div", { class: "opts", hidden: true });
  const drawOpts = () => { opts.hidden = !opt.each && !opt.remind; opts.replaceChildren(...[opt.each && ["people", tr("A separate message for each person"), () => { opt.each = false; }], opt.remind && ["bell", tr("Tell me if there is no reply in {0}", plural(opt.remind, tr("day"), tr("days"))), () => { opt.remind = 0; }]].filter(Boolean).map(([i, l, f]) => h("span", { class: "opt" }, icon(i), l, ib("x", tr("Remove: {0}", l), () => { f(); drawOpts(); change(); })))); };
  const optMenu = (e) => { const b = e.currentTarget; menu(b, [{ label: tr("Tell me if they don't reply"), icon: "bell", run: () => menu(b, followItems((n) => { opt.remind = n; drawOpts(); change(); })) }, { label: tr("Send to each person separately"), icon: "people", run: () => { opt.each = true; drawOpts(); change(); toast(tr("Each person gets their own copy and doesn't see the others. Write {name} where you want their name."), { ms: 9000 }); } }, { label: tr("Insert {name}"), icon: "text", run: () => { cmd("insertText", tr("{name}")); opt.each = true; drawOpts(); } }]); };
  const subject = h("input", { id: "c-sub", value: d.subject || "", maxlength: 500, oninput: () => { title.textContent = subject.value || tr("New message"); change(); } });
  const ed = h("div", { class: "ed", contenteditable: "true", role: "textbox", "aria-multiline": "true", "aria-label": tr("Message"), "data-ph": tr("Write here"), oninput: change });
  setHtml(ed, d.html ?? (signature() ? "<br>" + signature() : ""));
  const ups = h("div", { class: "up", hidden: true }), fmt = h("div", { class: "fmt", hidden: true, role: "toolbar", "aria-label": tr("Formatting") });
  const cmd = (n, v) => { ed.focus(); document.execCommand(n, false, v); change(); };
  fmt.append(...[["N", tr("Bold"), "bold", "font-weight:900"], ["I", tr("Italic"), "italic", "font-style:italic"], ["S", tr("Underline"), "underline", "text-decoration:underline"]].map(([l, t, k]) => h("button", { type: "button", class: "ib", title: t, "aria-label": t, onmousedown: (e) => e.preventDefault(), onclick: () => cmd(k), style: k === "italic" ? { "font-style": "italic" } : k === "underline" ? { "text-decoration": "underline" } : {} }, l)),
    ...[["list", tr("List"), () => cmd("insertUnorderedList")], ["quote", tr("Quote"), () => cmd("formatBlock", "blockquote")], ["x", tr("Clear formatting"), () => cmd("removeFormat")]].map(([i, l, f]) => { const b = ib(i, l, f); b.onmousedown = (e) => e.preventDefault(); return b; }));
  const data = () => ({ id: c.id, to: F.to.list, cc: F.cc.list, bcc: F.bcc.list, subject: subject.value, html: ed.innerHTML, files: c.files.filter((f) => f.id).map((f) => ({ id: f.id })), reply: d.reply || "", forward: !!d.forward, from: fromSel?.value || "", each: opt.each, remind: opt.remind });
  // one save at a time, so a new draft is never created twice
  const save = () => { clearTimeout(c.timer); const run = async () => { if (!c.dirty || c.dead) return; c.dirty = false; status.textContent = tr("Saving…"); try { const r = await api("draft", data()); c.id = r.id; status.textContent = tr("Saved"); if (S.view === "mail" && S.folder === "drafts") load(true); } catch (e) { c.dirty = true; throw e; } }; c.saving = (c.saving || Promise.resolve()).catch(() => {}).then(run); return c.saving; };
  const empty = () => !F.to.list.length && !F.cc.list.length && !F.bcc.list.length && !subject.value.trim() && !c.files.length && !ed.innerText.replace(B.settings.signature || "\0", "").trim();
  const drawUps = () => { ups.hidden = !c.files.length; const total = c.files.reduce((n, f) => n + f.size, 0);
    ups.replaceChildren(...c.files.map((f) => h("div", { class: "upf" + (f.err ? " bad" : "") }, icon("clip"), h("span", { title: f.err || f.name }, f.err ? `${f.name}: ${f.err}` : f.name), f.err ? "" : h("small", {}, bytes(f.size)), ib("x", tr("Remove {0}", f.name), () => { f.job?.stop(); c.files = c.files.filter((x) => x !== f); drawUps(); change(); }), f.done < 1 && !f.err ? h("i", { style: { width: f.done * 100 + "%" } }) : "")), total > B.limits.attach ? h("p", { class: "err", style: { margin: 0 } }, tr("The attachments are over {0} MB in total.", Math.floor(B.limits.attach / 1048576))) : ""); };
  const attach = (fs) => fs.forEach((file) => { const f = { name: file.name || tr("picture.png"), size: file.size, done: 0 }; c.files.push(f); drawUps(); f.job = upload(file, (p) => { f.done = Math.min(p, .99); drawUps(); }); f.job.then((r) => { Object.assign(f, r, { done: 1, job: null }); if (!c.dead) { drawUps(); change(); } }, (e) => { f.err = e.message; if (!c.dead) drawUps(); }); });
  const end = () => { c.dead = true; if (c.hist && history.state?.over) { c.hist = false; history.back(); } c.hist = false; clearTimeout(c.timer); c.el.remove(); if (C === c) C = null; };
  c.close = async () => { F.to.commit(); F.cc.commit(); F.bcc.commit(); if (empty()) { if (c.id) await api("discard", { id: c.id }).catch(() => {}); end(); return true; }
    if (c.files.some((f) => f.job)) { if (!await ask(tr("Attachments are still uploading"), tr("If you close now, those attachments won't be in the draft."), tr("Close"))) return false; c.files.forEach((f) => f.job?.stop()); }
    try { await save(); } catch (e) { toast(tr("The draft was not saved: {0}", e.message), { err: true }); return false; } const kept = c.id; end(); if (kept) toast(tr("Saved in drafts.")); reboot().catch(() => {}); return true; };
  const send = attempt(async (at) => {
    if (sendB.disabled) return;
    for (const f of Object.values(F)) f.commit();
    const all = [...F.to.list, ...F.cc.list, ...F.bcc.list], bad = all.find((p) => !mailOk(p.addr));
    if (!all.length) { F.to.input.focus(); throw new Error(tr("Choose at least one recipient.")); }
    if (bad) throw new Error(tr("This address isn't right: {0}", bad.addr));
    if (c.files.some((f) => f.job)) throw new Error(tr("Wait for the attachments to finish uploading."));
    if (c.files.some((f) => f.err)) throw new Error(tr("An attachment failed. Remove it or add it again."));
    const own = ed.cloneNode(true); own.querySelectorAll("blockquote").forEach((b) => b.remove());
    if (!d.forward && !c.files.length && /\b(em anexo|segue(m)? (em )?anex|anexei|attached|attachment)/i.test(own.textContent) && !await ask(tr("Forgot the attachment?"), tr("You mention an attachment, but the message has none."), tr("Send anyway"))) return;
    if (!subject.value.trim() && !await ask(tr("Send without a subject?"), tr("The message has no subject."), tr("Send"))) return;
    sendB.disabled = true;
    try {
      clearTimeout(c.timer); c.dirty = false; await (c.saving || Promise.resolve()).catch(() => {});
      const r = await api("send", { ...data(), at }); end(); const undo = attempt(async () => compose(await api("unsend", { id: r.id })));
      if (r.scheduled) toast(tr("Scheduled for {0}.", soon(r.due)), { action: tr("Undo"), run: undo, ms: 9000 }); else { const s = B.settings.undo; toast(tr("Sending…"), s ? { action: tr("Undo"), run: undo, ms: s * 1000 } : { ms: 2500 }); }
      reboot().catch(() => {});
    } catch (e) { sendB.disabled = false; c.dirty = true; throw e; }
  });
  const sendB = btn(tr("Send"), () => send(), "primary");
  c.el = h("section", { class: "composer letter", role: "dialog", "aria-label": tr("Write message") },
    h("div", { class: "ch" }, title, status, ib("min", tr("Minimise"), () => c.el.classList.toggle("min"), "size"), ib("big", tr("Enlarge"), () => { c.el.classList.remove("min"); c.el.classList.toggle("big"); }, "size"), ib("x", tr("Save and close"), () => c.close())),
    fromSel ? h("div", { class: "fld" }, h("label", { for: "c-from" }, tr("From")), fromSel) : "", F.to.el, F.cc.el, F.bcc.el, h("div", { class: "fld" }, h("label", { for: "c-sub" }, tr("Subject")), subject), ed, opts, ups, fmt,
    h("div", { class: "cf" }, h("div", { class: "split" }, sendB, h("button", { type: "button", class: "btn primary", "aria-label": tr("Schedule sending"), title: tr("Schedule sending"), onclick: (e) => menu(e.currentTarget, pickTime(tr("Send later"), (t) => send(t))) }, icon("caret"))),
      ib("clip", tr("Attach files"), (e) => menu(e.currentTarget, [{ label: tr("From this device"), icon: "up", run: () => chooseFiles(attach) }, { label: tr("From my files"), icon: "files", run: () => pickExisting((fs) => { c.files.push(...fs.map((f) => ({ ...f, done: 1 }))); drawUps(); change(); }) }])),
      ib("text", tr("Formatting"), () => { fmt.hidden = !fmt.hidden; }), ib("draft", tr("Templates"), (e) => templates(e.currentTarget, ed, subject, change)), ib("more", tr("More sending options"), optMenu), h("span", { class: "gap" }),
      ib("trash", tr("Discard"), attempt(async () => { if (!empty() && !await ask(tr("Discard this message?"), tr("The draft is deleted."), tr("Discard"), true)) return; const s = c.saving; end(); await s?.catch(() => {}); if (c.id) await api("discard", { id: c.id }); reboot(); if (S.folder === "drafts") load(true); }))));
  c.el.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); send(); } if (e.key === "Escape" && !$(".menu") && !$(".sug")) { e.preventDefault(); c.close(); } e.stopPropagation(); });
  ed.addEventListener("paste", (e) => { const fs = [...e.clipboardData.files]; e.preventDefault(); if (fs.length) return attach(fs); document.execCommand("insertText", false, e.clipboardData.getData("text/plain")); });
  osDrop(c.el, attach); document.body.append(c.el); drawUps(); drawOpts();
  if (matchMedia("(max-width:760px)").matches) { c.hist = true; history.pushState({ over: 1 }, ""); }
  if (d.error) toast(d.error, { err: true, ms: 9000 });
  if (d.to?.length) { ed.focus(); getSelection().collapse(ed, 0); } else F.to.input.focus();

  function people(label, init = []) {
    const f = { list: [...init] }, id = "c-" + label, sug = h("div", { class: "sug", hidden: true }); let hits = [], at = 0;
    const input = f.input = h("input", { id, autocomplete: "off", autocapitalize: "none", spellcheck: "false", inputmode: "email", oninput: () => { if (/[,;]/.test(input.value)) f.commit(); else suggest(); }, onblur: () => setTimeout(() => { sug.hidden = true; f.commit(); }, 150),
      onpaste: (e) => { const t = e.clipboardData.getData("text"); if (/[,;\n]/.test(t)) { e.preventDefault(); input.value = t.replace(/\n/g, ","); f.commit(); } },
      onkeydown: (e) => { if (e.key === "Backspace" && !input.value && f.list.length) { f.list.pop(); draw(); change(); } else if (e.key === "ArrowDown" && hits.length) { e.preventDefault(); at = (at + 1) % hits.length; mark(); } else if (e.key === "ArrowUp" && hits.length) { e.preventDefault(); at = (at - 1 + hits.length) % hits.length; mark(); } else if (e.key === "Enter" && !(e.ctrlKey || e.metaKey) || e.key === "Tab" && input.value) { if (!sug.hidden && hits[at]) { e.preventDefault(); add(hits[at]); } else if (input.value.trim()) { e.preventDefault(); f.commit(); } } else if (e.key === "Escape" && !sug.hidden) { e.stopPropagation(); sug.hidden = true; hits = []; } } });
    const box = h("div", { class: "to", onclick: (e) => { if (e.target === box) input.focus(); } });
    const draw = () => { box.replaceChildren(...f.list.map((p) => h("span", { class: "tag" + (mailOk(p.addr) ? "" : " bad"), title: p.addr }, h("span", {}, p.name || p.addr), h("button", { type: "button", "aria-label": tr("Remove {0}", p.addr), onclick: () => { f.list = f.list.filter((x) => x !== p); draw(); change(); } }, icon("x")))), input); };
    const add = (p) => { if (p.group) { for (const x of p.group) if (!f.list.some((y) => y.addr.toLowerCase() === x.addr.toLowerCase())) f.list.push({ ...x }); } else if (!f.list.some((x) => x.addr.toLowerCase() === p.addr.toLowerCase())) f.list.push({ name: p.name || "", addr: p.addr }); input.value = ""; hits = []; sug.hidden = true; draw(); input.focus(); change(); };
    f.commit = () => { const v = input.value.trim(); if (!v || c.dead) return; input.value = ""; for (const one of v.split(/[,;]/).map((x) => x.trim()).filter(Boolean)) { const m = one.match(/^(.*?)<([^<>]+)>$/), addr = (m ? m[2] : one).trim(); if (!f.list.some((x) => x.addr.toLowerCase() === addr.toLowerCase())) f.list.push({ name: m ? m[1].replace(/"/g, "").trim() : "", addr }); } draw(); change(); };
    const mark = () => [...sug.children].forEach((b, i) => b.classList.toggle("on", i === at));
    const suggest = () => { const q = fold(input.value.trim()); at = 0; hits = q ? (contacts || []).filter((p) => fold(p.name + " " + p.addr).includes(q) && !f.list.some((x) => x.addr === p.addr)).slice(0, 6) : []; sug.hidden = !hits.length; sug.replaceChildren(...hits.map((p) => h("button", { type: "button", tabindex: -1, onmousedown: (e) => { e.preventDefault(); add(p); } }, stamp(p), h("span", {}, nameOf(p), h("small", {}, p.group ? tr("Group, {0}", plural(p.group.length, tr("person"), tr("people"))) : p.addr))))); mark(); };
    f.el = h("div", { class: "fld" }, h("label", { for: id }, label), box, sug); draw(); return f;
  }
}
// Draft HTML comes from our own server already cleaned; parsed apart so nothing in it can run or load.
function setHtml(el, html) { const d = new DOMParser().parseFromString(html, "text/html"); d.querySelectorAll("script,style,iframe,object,embed,link,meta,img:not([src^='data:'])").forEach((x) => x.remove()); d.querySelectorAll("*").forEach((x) => [...x.attributes].forEach((a) => { if (a.name.startsWith("on") || (a.name === "href" && !/^(https?:|mailto:)/i.test(a.value))) x.removeAttribute(a.name); })); el.replaceChildren(...d.body.childNodes); }
const templates = (at, ed, subject, change) => menu(at, [{ title: B.settings.templates.length ? tr("Insert template") : tr("Keep the texts you write often.") }, ...B.settings.templates.map((t) => ({ label: t.name, icon: "draft", run: () => { const box = h("div"); setHtml(box, toHtml(t.text)); ed.prepend(...box.childNodes, h("br")); if (!subject.value) { subject.value = t.name; } ed.focus(); change(); } })), "-",
  { label: tr("Save this text as a template"), icon: "plus", run: async () => { const own = ed.cloneNode(true); own.querySelectorAll("blockquote").forEach((b) => b.remove()); document.body.append(own); const text = own.innerText.trim(); own.remove(); if (!text) return toast(tr("Write the text first."), { err: true }); const r = await folderDialog({ title: tr("Save template"), name: subject.value, yes: tr("Save") }); if (r && await saveSettings({ templates: [...B.settings.templates, { name: r.name, text }] })) toast(tr("Template saved.")); } }, { label: tr("Manage templates"), icon: "gear", run: () => settings("templates") }]);
const pickExisting = attempt(async (done) => {
  const sel = new Map(), box = h("div", { class: "cards", style: { "margin-top": "1rem" } }), ok = btn(tr("Attach"), attempt(async () => { ok.disabled = true; try { done((await api("files", { do: "attach", refs: [...sel.keys()] })).files); d.close(); } finally { ok.disabled = false; } }), "primary"); ok.disabled = true; let t;
  const find = async (q) => { const r = await api("files?" + new URLSearchParams({ q })); box.replaceChildren(...r.items.slice(0, 60).map((f) => { const ref = refOf(f), e = h("div", { class: "fc" + (sel.has(ref) ? " sel" : "") }, h("button", { type: "button", class: "pic", "aria-label": f.name, "aria-pressed": sel.has(ref), onclick: (x) => { sel.has(ref) ? sel.delete(ref) : sel.set(ref, f); e.classList.toggle("sel"); x.currentTarget.setAttribute("aria-pressed", sel.has(ref)); ok.disabled = !sel.size; } }, WEB_IMG.test(f.name) && f.size < 8e6 ? h("img", { src: fileUrl(ref), alt: "", loading: "lazy" }) : sheet(f)), h("div", { class: "cap" }, h("b", { title: f.name }, f.name), h("small", {}, bytes(f.size)))); return e; })); if (!r.items.length) box.replaceChildren(h("p", { class: "hint" }, tr("No files."))); };
  const d = dialog(h("div", { class: "dlg" }, h("h2", {}, tr("Attach from my files")), h("input", { type: "search", placeholder: tr("Search files"), "aria-label": tr("Search files"), oninput: (e) => { clearTimeout(t); t = setTimeout(() => find(e.target.value).catch(() => {}), 250); } }), box, h("div", { class: "foot" }, btn(tr("Cancel"), () => d.close()), ok))); await find("");
});

// ---------- settings ----------
const dark = () => document.documentElement.dataset.theme === "dark";
const media = matchMedia("(prefers-color-scheme: dark)");
function look() { const t = B.settings.theme; document.documentElement.dataset.theme = t === "auto" ? (media.matches ? "dark" : "light") : t; document.documentElement.dataset.density = B.settings.density; $("meta[name=theme-color]").content = dark() ? "#0f1220" : "#e9edf6"; }
media.addEventListener("change", () => B && look());
const saveSettings = attempt(async (d) => { B.settings = await api("settings", d); look(); return true; });
function settings(tab = "general") {
  const body = h("section"), nav = h("nav", { "aria-label": tr("Settings") }), s = () => B.settings;
  const sw = (k, label, hint, extra) => [h("label", { class: "check" }, h("input", { type: "checkbox", checked: s()[k], onchange: async (e) => { if (extra && !await extra(e.target.checked)) { e.target.checked = false; return; } saveSettings({ [k]: e.target.checked }); } }), label), hint && h("p", { class: "hint", style: { "padding-left": "1.75rem" } }, hint)];
  const select = (k, id, opts) => h("select", { id, onchange: (e) => saveSettings({ [k]: isNaN(e.target.value) ? e.target.value : +e.target.value }) }, opts.map(([v, l]) => h("option", { value: v, selected: s()[k] === v }, l)));
  const tabs = {
    general: [tr("General"), "gear", () => { const name = h("input", { id: "s-n", value: s().name, maxlength: 80, placeholder: B.user }), sig = h("textarea", { id: "s-s", value: s().signature, maxlength: 2000 });
      return [h("h2", {}, tr("General")), h("label", { for: "s-n" }, tr("Name people see")), name, h("label", { for: "s-s" }, tr("Signature")), sig, h("p", { style: { "margin-top": ".8rem" } }, btn(tr("Save"), async () => { if (await saveSettings({ name: name.value, signature: sig.value })) toast(tr("Saved.")); }, "primary")),
        h("div", { class: "two" }, h("div", {}, h("label", { for: "s-l" }, tr("Language")), h("select", { id: "s-l", onchange: async (e) => { if (await saveSettings({ lang: e.target.value })) location.reload(); } }, [["", tr("Same as the browser")], ...B.langs].map(([v, l]) => h("option", { value: v, lang: v || null, selected: s().lang === v }, l)))), h("div", {}, h("label", { for: "s-t" }, tr("Theme")), select("theme", "s-t", [["auto", tr("Same as the device")], ["light", tr("Light")], ["dark", tr("Dark")]])), h("div", {}, h("label", { for: "s-d" }, tr("List")), select("density", "s-d", [["normal", tr("Comfortable")], ["compact", tr("Compact")]])), h("div", {}, h("label", { for: "s-u" }, tr("Time to undo sending")), select("undo", "s-u", [[0, tr("Off")], [8, tr("8 seconds")], [20, tr("20 seconds")], [30, tr("30 seconds")]]))),
        h("p", { class: "btns" }, btn(tr("Notifications"), () => { tab = "alerts"; draw(); }, "", "bell"))]; }],
    spam: [tr("Spam and privacy"), "shield", () => [h("h2", {}, tr("Spam and privacy")), sw("spam", tr("Send suspicious messages to Spam"), tr("Checks who sent it, the links, the attachments and what you marked as spam before.")), sw("images", tr("Always show pictures from the internet"), tr("The sender can tell when you open the message.")), h("h3", {}, tr("Blocked senders")),
      B.blocked.length ? B.blocked.map((a) => h("div", { class: "rule" }, h("span", {}, a), btn(tr("Unblock"), attempt(async () => { B.blocked = (await api("sender", { addr: a, rule: "" })).blocked; draw(); }), "small"))) : h("p", { class: "hint" }, tr("Nobody. You can block from a message's menu."))]],
    rules: [tr("Rules"), "bolt", () => rulesTab(draw)],
    templates: [tr("Templates"), "draft", () => { const n = h("input", { id: "t-n", maxlength: 80 }), x = h("textarea", { id: "t-t" }); return [h("h2", {}, tr("Templates")), h("p", { class: "hint" }, tr("Ready-made texts to insert while you write.")), s().templates.map((t, i) => h("div", { class: "rule" }, h("span", {}, t.name), ib("trash", tr("Delete template"), async () => { await saveSettings({ templates: s().templates.filter((_, k) => k !== i) }); draw(); }))),
      h("label", { for: "t-n" }, tr("Name")), n, h("label", { for: "t-t" }, tr("Text")), x, h("p", { style: { "margin-top": ".8rem" } }, btn(tr("Save template"), async () => { if (!n.value.trim() || !x.value.trim()) return toast(tr("Fill in the name and the text."), { err: true }); if (await saveSettings({ templates: [...s().templates, { name: n.value, text: x.value }] })) draw(); }, "primary"))]; }],
    password: [tr("Password"), "shield", () => { const f = (id, l, ac) => [h("label", { for: id }, l), h("input", { id, type: "password", autocomplete: ac, required: true, minlength: ac === "new-password" ? 8 : null })]; return [h("h2", {}, tr("Password")), h("form", { onsubmit: attempt(async (e) => { e.preventDefault(); const [a, b, c] = ["p-a", "p-b", "p-c"].map((i) => $("#" + i).value); if (b !== c) throw new Error(tr("The two new passwords are not the same.")); await api("password", { now: a, new: b }); toast(tr("Password changed. Your other devices were signed out.")); draw(); }) }, h("input", { type: "text", autocomplete: "username", value: B.user, hidden: true }), f("p-a", tr("Current"), "current-password"), f("p-b", tr("New (8 characters or more)"), "new-password"), f("p-c", tr("Repeat the new one"), "new-password"), h("p", { style: { "margin-top": "1rem" } }, h("button", { class: "btn primary" }, tr("Change password"))))]; }],
  };
  const draw = () => { if (!tabs.move) { const { password, ...rest } = tabs; for (const k in tabs) delete tabs[k]; Object.assign(tabs, rest, moreTabs(s, sw, draw), { password }); } nav.replaceChildren(...Object.entries(tabs).map(([k, [l, i]]) => h("button", { type: "button", class: "nav" + (k === tab ? " on" : ""), onclick: () => { tab = k; draw(); } }, icon(i), h("span", {}, l)))); body.replaceChildren(ib("x", tr("Close"), () => d.close(), "closer"), ...tabs[tab][2]().flat(9).filter(Boolean)); body.firstChild.style.cssText = "float:right"; };
  const d = dialog(h("div", { class: "grid" }, nav, body), "set"); draw();
}
const helpBox = (title, list) => { const d = dialog(h("div", { class: "dlg" }, h("h2", {}, title), h("table", { class: "tbl" }, h("tbody", {}, list.map(([a, b]) => h("tr", {}, h("th", { scope: "row" }, h("kbd", {}, a)), h("td", { style: { width: "auto", "max-width": "none", "white-space": "normal" } }, b))))), h("div", { class: "foot" }, btn(tr("Close"), () => d.close(), "primary")))); };
const shortcuts = () => helpBox(tr("Keyboard shortcuts"), [["c", tr("Compose")], ["/", tr("Search")], ["Shift F", tr("Advanced filter")], ["j k", tr("Next or previous message")], ["Enter", tr("Open")], ["x", tr("Select")], ["r a f", tr("Reply, to all, forward")], ["e", tr("Archive##verb")], ["#", tr("Delete")], ["!", tr("Mark as spam")], ["s", tr("Star")], ["u", tr("Mark as unread")], ["v", tr("Move to a folder")], ["l", tr("Tags")], ["Ctrl K", tr("Go to a folder, person or action")], ["Ctrl Enter", tr("Send")], ["Esc", tr("Back")]]);
const searchHelp = () => helpBox(tr("Search better"), [[tr("with:ana"), tr("Exchanged with Ana, both ways")], [tr("from:ana"), tr("Messages from Ana")], [tr("to:company"), tr("Sent to that address")], [tr("subject:invoice"), tr("Only in the subject")], [tr("has:attachment"), tr("With files")], [tr("is:unread"), tr("Not read yet")], ["has:pdf", tr("With a PDF (or image, document, spreadsheet, video)")], ["newer:7d", tr("From the last 7 days (also 2w, 3m, 1y)")], ["older:1y", tr("Older than a year")], ["larger:5mb", tr("Bigger than 5 MB")], ["-newsletter", tr("Without that word")], ["ana OR rui", tr("Either of them")], [tr("in:spam"), tr("Inside spam (or trash, archive, sent)")], [tr("after:2026-12-01"), tr("From that day on")], [tr("before:2026-12-31"), tr("Before that day")]]);
function keys(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); return palette(); }
  if (e.ctrlKey || e.metaKey || e.altKey || $("dialog[open]") || $(".menu") || viewer || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
  const cur = S.items[S.cursor], t = S.open && S.thread, last = t?.messages.at(-1), items = picked().length ? picked() : cur ? [cur] : [];
  const ks = t ? t.messages.filter((m) => m.folder === last.folder).map((m) => m.key) : allKeys(items.filter((i) => i.keys));
  const step = (n) => { if (S.view !== "mail" || isDraftList() || !S.items.length) return; S.cursor = Math.max(0, Math.min(S.items.length - 1, S.cursor + n)); if (S.open) go(`${listHash()}/${encodeURIComponent(S.items[S.cursor].key)}`); else drawRows(); $(".row.cursor")?.scrollIntoView({ block: "nearest" }); };
  const on = ks.length, map = { c: () => compose(), "/": () => searchBox.focus(), F: () => openFilter(), "?": shortcuts, j: () => step(1), k: () => step(-1), ArrowDown: () => !S.open && step(1), ArrowUp: () => !S.open && step(-1), Escape: () => S.sel.size ? clearSel() : S.open && go(listHash()),
    Enter: () => cur && !S.open && e.target.tagName !== "BUTTON" && e.target.tagName !== "A" && go(`${listHash()}/${encodeURIComponent(cur.key)}`), x: () => cur && !S.open && toggle(cur), r: () => (last || cur) && replyTo((last || cur).key, "reply"), a: () => (last || cur) && replyTo((last || cur).key, "all"), f: () => (last || cur) && replyTo((last || cur).key, "forward"),
    e: () => on && moveTo(ks, "archive"), "#": () => on && moveTo(ks, "trash"), "!": () => on && moveTo(ks, "spam"), u: () => on && act(ks, "unread"), s: () => on && act(t ? [last.key] : ks, (last || cur).star ? "unstar" : "star"), l: () => on && tagMenu(t ? reader : rowsBox, ks, t ? last.tags : cur?.tags || []), v: () => on && moveMenu(t ? reader : rowsBox, ks, (last || cur).folder) };
  if (map[e.key] && S.view === "mail" || ["c", "/", "?"].includes(e.key)) { if (["Enter", "ArrowDown", "ArrowUp"].includes(e.key) && !cur && S.view !== "mail") return; if (e.key !== "Enter" || (cur && !S.open && !["BUTTON", "A"].includes(e.target.tagName))) e.preventDefault(); map[e.key](); }
}

//@EXTRA@

// ---------- live ----------
let refreshT;
const refreshSoon = () => { clearTimeout(refreshT); refreshT = setTimeout(() => { if (S.view === "mail") { load(true); if (S.open && S.thread) checkThread(); } else reboot().then(() => { if (S.view === "calendar" && !$("dialog[open]") && !$(".menu") && !$(".tasks input:focus")) drawCalendar(true); }).catch(() => {}); }, 250); };
async function checkThread() { try { const t = await api("thread?k=" + encodeURIComponent(S.open)); if (S.thread && t.tid === S.thread.tid && t.messages.length > S.thread.messages.length) { S.thread = t; drawReader(); } } catch { /* it was moved or erased: the list already says so */ } }
let audio;
function ping() { try { audio ||= new AudioContext(); const t = audio.currentTime; [[660, 0], [990, .11]].forEach(([f, d]) => { const o = audio.createOscillator(), g = audio.createGain(); o.frequency.value = f; g.gain.setValueAtTime(0, t + d); g.gain.linearRampToValueAtTime(.09, t + d + .015); g.gain.exponentialRampToValueAtTime(.0001, t + d + .35); o.connect(g).connect(audio.destination); o.start(t + d); o.stop(t + d + .4); }); } catch { /* no sound until the page is touched */ } }
function listen() {
  let was = false; const es = new EventSource("/api/events");
  const state = (on) => { live.classList.toggle("off", !on); live.lastChild.textContent = on ? tr("Live") : tr("Offline"); live.title = on ? tr("New mail appears by itself") : tr("Trying to reach the server"); };
  es.onopen = () => { state(true); if (was) refreshSoon(); was = true; };
  es.onerror = () => { state(false); if (es.readyState === 2) { es.close(); setTimeout(listen, 8000); } };
  es.onmessage = (m) => {
    const d = JSON.parse(m.data); refreshSoon();
    if (d.type === "sent") toast(d.refused?.length ? tr("Sent, but refused for {0}.", d.refused.join(", ")) : d.n > 1 ? tr("Sent to {0} people, one by one.", d.n) : tr("Message sent."), { err: !!d.refused?.length });
    if (d.type === "accounts" && S.view === "accounts") drawAccounts();
    if (d.type === "remind") { if (B.settings.sound) ping(); toast(`${d.title}: ${d.body}`, { action: tr("View"), run: () => go("#/calendar"), ms: 30000 }); }
    if (d.type === "nudge") toast(tr("{0} hasn't replied yet: {1}", d.who, d.subject), { action: tr("Open"), run: () => go("#/waiting/" + encodeURIComponent(d.key)), ms: 15000 });
    if (d.type === "import") { if (d.done || d.n % 100 === 0) toast(d.error || (d.done ? tr("Import finished: {0}{1}{2}.", plural(d.n, tr("new message"), tr("new messages")), d.same ? tr(", {0} already here", d.same) : "", d.bad ? tr(", {0} couldn't be read", d.bad) : "") : tr("Importing: {0} messages…", d.n)), { err: !!d.error, ms: d.done ? 12000 : 4000 }); }
    if (d.type === "sendfail") toast(d.error, { err: true, ms: 15000, action: tr("Open"), run: () => go("#/drafts") });
    if (d.type === "new" && !["spam", "trash"].includes(d.folder) && !d.seen && !d.quiet) {
      const hash = `#/${d.folder}/${encodeURIComponent(d.key)}`; if (B.settings.sound) ping();
      toast(`${d.from || tr("Somebody")}: ${d.subject || tr("(no subject)")}`, { action: d.code ? tr("Copy {0}", d.code) : tr("Open"), run: () => d.code ? copy(d.code, tr("Code copied.")) : go(hash), ms: 8000 });
      if (B.settings.notify && !store.get("push", "") && document.hidden && window.Notification?.permission === "granted") navigator.serviceWorker?.ready.then((r) => r.showNotification(d.from || tr("New mail"), { body: d.subject || tr("(no subject)"), icon: "/assets/icon-192.png", tag: d.key, data: { hash } })).catch(() => {});
    }
  };
}

(async () => {
  try { B = await api("boot"); } catch (e) { $("#app").replaceChildren(h("div", { class: "empty" }, h("h2", {}, tr("Your mail didn't open")), h("p", {}, e.message), btn(tr("Try again"), () => location.reload(), "primary"))); return; }
  look(); frame(); drawSide(); if (B.settings.vacation.on) toast(tr("The automatic reply is on."), { action: tr("View"), run: () => settings("away"), ms: 8000 });
  addEventListener("hashchange", route); addEventListener("keydown", keys);
  addEventListener("dragover", (e) => e.dataTransfer?.types.includes("Files") && e.preventDefault()); addEventListener("drop", (e) => e.preventDefault());
  addEventListener("beforeunload", (e) => { if (C?.dirty || C?.files.some((f) => f.job)) e.preventDefault(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshSoon(); });
  if ("serviceWorker" in navigator) { navigator.serviceWorker.register("/sw.js").catch(() => {}); navigator.serviceWorker.addEventListener("message", (e) => { if (e.data?.hash) go(e.data.hash); }); }
  await route(); listen();
})();
})();
