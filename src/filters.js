// ---------- filters: one builder for finding mail and for rules ----------
Object.assign(ICONS, {
  sliders: "M4 7h10M18 7h2M4 17h2M10 17h10M16 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM8 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z", mark: "M6 3h12v18l-6-4.500L6 21z", weight: "M6 9h12l2 11H4zM12 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", bolt: "M13 3L5 14h6l-1 7 8-11h-6z",
  key: "M8 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 12h9M18 12v3", group: "M4 5h16v14H4zM8 10h8M8 14h5", bellx: "M6 16V11a6 6 0 0 1 9.500-4.900M18 11v5l1.500 2H8M10.500 21h3M4 4l16 16", upa: "M12 19V6M6 11l6-6 6 6", downa: "M12 5v13M6 13l6 6 6-6", dup: "M9 9h11v11H9zM5 15H4V4h11v1", eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
});
const NAMES = { has: tr("contains"), all: tr("contains all of"), not: tr("doesn't contain"), is: tr("is exactly"), isnt: tr("isn't"), starts: tr("starts with"), ends: tr("ends with") };
const OPS = { ...NAMES, in: tr("is one of"), over: tr("larger than"), under: tr("smaller than"), any: tr("any kind"), none: tr("none##attachments"), kind: tr("of the kind"), last: tr("in the last"), older: tr("older than"), this: tr("during"), on: tr("on the day"), since: tr("since"), before: tr("before"), between: tr("between") };
const pickOps = (...k) => k.map((x) => [x, OPS[x]]);
const NOTIN = [["in", tr("is one of")], ["not", tr("is none of")]], WORDS = pickOps("has", "all", "not", "is", "isnt", "starts", "ends");
// id: [name, icon, colour, how it is asked, choices of comparison]
const FIELDS = {
  from: [tr("From"), "people", 0, "people", WORDS.filter(([k]) => k !== "all")], to: [tr("To"), "send", 0, "people", WORDS.filter(([k]) => k !== "all")], with: [tr("From or to"), "reply", 0, "people", WORDS.filter(([k]) => k !== "all")],
  known: [tr("Do I know them?"), "shield", 0, "yes", [tr("Someone I know"), tr("Someone new")]], me: [tr("Addressed to me"), "at", 0, "yes", [tr("My address is in it"), tr("My address isn't in it")]],
  text: [tr("Any words"), "search", 1, "words", pickOps("has", "all", "not")], subject: [tr("Subject"), "text", 1, "words", WORDS], files: [tr("Attachments"), "clip", 1, "files", pickOps("any", "none", "kind")], file: [tr("File name"), "files", 1, "words", WORDS],
  news: [tr("Newsletter"), "news", 1, "yes", [tr("Newsletters"), tr("Not newsletters")]], code: [tr("Sign-in code"), "key", 1, "yes", [tr("With a sign-in code"), tr("Without a sign-in code")]],
  date: [tr("Date"), "cal", 2, "date", pickOps("last", "older", "this", "on", "since", "before", "between")], weekday: [tr("Day of the week"), "cal", 2, "weekday"], hour: [tr("Time of day"), "clock", 2, "hour"], size: [tr("Size"), "weight", 2, "size", pickOps("over", "under")],
  read: [tr("Read or not"), "unread", 3, "yes", [tr("Read##messages"), tr("Unread")]], star: [tr("Star"), "star", 3, "yes", [tr("Starred"), tr("Not starred")]], replied: [tr("My reply"), "reply", 3, "yes", [tr("I replied"), tr("I haven't replied")]], folder: [tr("Folder"), "folder", 3, "folder", NOTIN], tag: [tr("Tag"), "tag", 3, "tag", NOTIN],
};
const FGROUPS = [tr("People"), tr("Content"), tr("Time and size"), tr("State and place")], HUES = ["#2456d6", "#157a55", "#9a5a00", "#6b45c4"];
const IN_RULES = (f) => !["read", "star", "replied", "folder", "tag", "date"].includes(f);      // a message that just arrived has none of these yet
const FKINDS = Object.entries(KIND), UNIT = { d: tr("days"), w: tr("weeks"), m: tr("months"), y: tr("years") };
const DURING = { day: tr("Today"), yesterday: tr("Yesterday"), week: tr("This week"), month: tr("This month"), year: tr("This year") };
const WEEK = [0, 1, 2, 3, 4, 5, 6].map((i) => new Date(2024, 0, 1 + i).toLocaleDateString(LOC, { weekday: "short" }).replace(".", ""));
const blank = { people: () => ({ op: "has", v: [] }), words: () => ({ op: "has", v: [] }), yes: () => ({ op: "is", v: true }), files: () => ({ op: "any", v: [] }), date: () => ({ op: "last", v: [30, "d"] }), weekday: () => ({ op: "in", v: [] }), hour: () => ({ op: "between", v: [9, 18] }), size: () => ({ op: "over", v: 5 }), folder: () => ({ op: "in", v: [] }), tag: () => ({ op: "in", v: [] }) };
const fresh = (f) => ({ f, ...blank[FIELDS[f][3]](), ...(["read", "replied"].includes(f) ? { v: false } : {}) });
const emptyFilter = () => ({ match: "all", rules: [] });
const clone = (x) => JSON.parse(JSON.stringify(x));
const listOf = (v, type = "disjunction") => new Intl.ListFormat(LOC, { type }).format(v);
const dayText = (d) => new Date(d + "T12:00").toLocaleDateString(LOC, { day: "numeric", month: "short", year: "numeric" });
const hourText = (n) => new Date(2024, 0, 1, n).toLocaleTimeString(LOC, { hour: "2-digit", minute: "2-digit" });

let known = null;
const knownPeople = async () => known ||= await api("people").catch(() => []);
const personName = (v) => known?.find((p) => p.addr.toLowerCase() === v.toLowerCase())?.name || v;
// a condition or a whole filter, in words
function say(c) {
  if (c.rules) return c.match === "none" ? tr("None of: {0}", c.rules.map(say).join("; ")) : c.rules.map((r) => r.rules && r.rules.length > 1 ? `(${say(r)})` : say(r)).join(c.match === "any" ? ` ${tr("or")} ` : " · ");
  const [name, , , kind, ops] = FIELDS[c.f], v = kind === "people" ? c.v.map(personName) : c.v;
  if (kind === "yes") return ops[v ? 0 : 1];
  if (kind === "people" || kind === "words") return c.op === "has" ? `${name}: ${listOf(v)}` : `${name} ${OPS[c.op]}: ${listOf(v, c.op === "all" ? "conjunction" : "disjunction")}`;
  if (kind === "files") return c.op === "any" ? tr("With attachments") : c.op === "none" ? tr("Without attachments") : listOf(v.map((k) => KIND[k][0]));
  if (kind === "folder" || kind === "tag") return `${name}${c.op === "not" ? " " + tr("isn't") : ""}: ${listOf(v.map(folderName))}`;
  if (kind === "size") return (c.op === "over" ? tr("Larger than {0} MB", v.toLocaleString(LOC)) : tr("Smaller than {0} MB", v.toLocaleString(LOC)));
  if (kind === "weekday") return listOf(v.map((d) => WEEK[d]));
  if (kind === "hour") return tr("From {0} to {1}", hourText(v[0]), hourText(v[1]));
  return { last: () => tr("Last {0} {1}", v[0], UNIT[v[1]]), older: () => tr("Older than {0} {1}", v[0], UNIT[v[1]]), this: () => DURING[v], on: () => dayText(v), since: () => tr("Since {0}", dayText(v)), before: () => tr("Before {0}", dayText(v)), between: () => tr("{0} to {1}", dayText(v[0]), dayText(v[1])) }[c.op]();
}
// the same filter as words for the search box, or null when words can't say it
function asWords(d) {
  if (d.match !== "all") return null;
  const q = (x) => /[\s"]/.test(x) ? `"${x.replace(/"/g, "")}"` : x, out = [];
  for (const c of d.rules) {
    const no = c.op === "not" ? "-" : "", one = c.v?.length === 1;
    if (c.rules) return null;
    if (c.f === "text") { if (!no && c.op !== "all" && !one || no && !one || c.v.some((x) => /^-|^OR$|^OU$|^\w+:/.test(x))) return null; out.push(...c.v.map((x) => no + q(x))); }
    else if (["from", "to", "with", "subject", "file"].includes(c.f) && one && ["has", "not"].includes(c.op)) out.push(`${no}${c.f}:${q(c.v[0])}`);
    else if (c.f === "files" && (c.op === "any" || c.op === "none")) out.push((c.op === "none" ? "-" : "") + "has:attachment");
    else if (c.f === "files" && one && c.v[0] !== "other") out.push(no + "has:" + ({ sheet: "spreadsheet", slides: "presentation", media: "video", doc: "document" }[c.v[0]] || c.v[0]));
    else if (c.f === "read") out.push(c.v ? "is:read" : "is:unread"); else if (c.f === "star") out.push((c.v ? "" : "-") + "is:starred"); else if (c.f === "replied" || c.f === "known") out.push((c.v ? "" : "-") + "is:" + c.f); else if (c.f === "news") out.push((c.v ? "" : "-") + "is:newsletter");
    else if (c.f === "size") out.push((c.op === "over" ? "larger:" : "smaller:") + c.v + "mb");
    else if (c.f === "date" && ["last", "older"].includes(c.op)) out.push((c.op === "last" ? "newer:" : "older:") + c.v.join("")); else if (c.f === "date" && c.op === "before") out.push("before:" + c.v); else if (c.f === "date" && c.op === "since") out.push("after:" + c.v);
    else if (c.f === "folder" && one && ["inbox", "archive", "sent", "spam", "trash"].includes(c.v[0])) out.push(`${no}in:${c.v[0]}`); else return null;
  }
  const words = out.join(" "); return words.length < 280 ? words : null;
}
const searchHash = (d) => { if (!d.rules.length) return "#/" + (S.folder.startsWith("q-") ? "inbox" : S.folder); return "#/search/" + encodeURIComponent(asWords(d) || JSON.stringify(d)); };
const boxText = (q) => q.startsWith("{") ? "" : q;
const find = (d) => go(searchHash(d));
const isSaved = () => !S.q && S.folder.startsWith("q-") && B.settings.saved.find((s) => s.id === S.folder);

// ---- pieces of the builder ----
function toggles(all, picked, change, label) {      // all: [value, text, colour?, icon?]
  const box = h("div", { class: "tgls", role: "group", "aria-label": label }, all.map(([v, text, colour, ic]) => h("button", { type: "button", class: "tgl", "aria-pressed": String(picked.includes(v)), style: colour ? { "--c": colour } : {}, onclick: (e) => { const i = picked.indexOf(v); i < 0 ? picked.push(v) : picked.splice(i, 1); e.currentTarget.setAttribute("aria-pressed", String(i < 0)); change(); } }, ic ? icon(ic) : colour ? h("i", { class: "dot", style: { "--c": colour } }) : "", text)));
  return box;
}
function tokens(c, change, people) {
  const sug = h("div", { class: "sug", role: "listbox", hidden: true }); let hits = [], at = -1;
  const input = h("input", { "aria-label": FIELDS[c.f][0], placeholder: c.v.length ? "" : people ? tr("Name, address or @company.com") : c.f === "file" ? tr("For example .pdf or invoice") : tr("Word or phrase, then Enter"), autocomplete: "off", autocapitalize: "none", spellcheck: "false", enterkeyhint: "enter",
    oninput: () => { input.style.minWidth = input.value ? Math.min(input.value.length + 2, 22) + "ch" : ""; if (/[,;]$/.test(input.value)) { input.value = input.value.slice(0, -1); add(input.value); } else suggest(); }, onfocus: () => suggest(), onblur: () => { sug.hidden = true; if (input.value.trim()) add(input.value, true); },
    onkeydown: (e) => {
      if (e.key === "Backspace" && !input.value && c.v.length) { c.v.pop(); draw(); input.focus(); change(); }
      else if (["ArrowDown", "ArrowUp"].includes(e.key) && !sug.hidden) { e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length; mark(); }
      else if (e.key === "Enter") { if (at >= 0 && !sug.hidden) { e.preventDefault(); add(hits[at].addr); } else if (input.value.trim()) { e.preventDefault(); add(input.value); } }
      else if (e.key === "Escape" && !sug.hidden) { e.preventDefault(); e.stopPropagation(); sug.hidden = true; }
    } });
  const box = h("div", { class: "to toks", onclick: (e) => { if (e.target === box) input.focus(); } }, input);
  const nice = (v) => people ? personName(v) : v;
  const draw = () => { while (input.previousSibling) input.previousSibling.remove(); input.before(...c.v.flatMap((v, i) => [i ? h("small", { class: "or" }, c.op === "all" ? tr("and") : tr("or")) : "", h("span", { class: "tag", title: v }, h("span", {}, nice(v)), h("button", { type: "button", "aria-label": tr("Remove {0}", v), onclick: () => { c.v = c.v.filter((x) => x !== v); draw(); input.focus(); change(); } }, icon("x")))]).filter(Boolean)); };
  const add = (v, away) => { v = v.trim(); if (v && !c.v.includes(v)) c.v.push(v); sug.hidden = true; const show = () => { input.value = input.style.minWidth = input.placeholder = ""; draw(); }; if (away) setTimeout(show, 180); else { show(); input.focus(); } change(); };      // leaving the box to click something: nothing moves until the click is done
  const mark = () => [...sug.children].forEach((b, i) => { b.classList.toggle("on", i === at); if (i === at) b.scrollIntoView({ block: "nearest" }); });
  const suggest = async () => {
    if (!people) return; const all = await knownPeople(), q = fold(input.value.trim()); at = -1; if (document.activeElement !== input) return;
    hits = all.filter((p) => p.addr && fold(p.name + " " + p.addr).includes(q) && !c.v.includes(p.addr)).slice(0, 5); const dom = q.length > 1 ? [...new Set(all.map((p) => "@" + p.addr.split("@")[1]))].find((x) => x.includes(q.replace(/^@/, "")) && !c.v.includes(x)) : null;
    if (dom) hits.push({ name: tr("Everyone at {0}", dom.slice(1)), addr: dom });
    sug.hidden = !hits.length; sug.replaceChildren(...hits.map((p) => h("button", { type: "button", role: "option", tabindex: -1, onpointerdown: (e) => { e.preventDefault(); add(p.addr); } }, stamp(p), h("span", {}, nameOf(p), h("small", {}, p.addr))))); if (hits.length) sug.scrollIntoView({ block: "nearest" });
  };
  draw(); if (people) knownPeople().then(draw); return h("div", { class: "tokw" }, box, sug);
}
const num = (value, label, change, max = 999) => h("input", { type: "number", min: 1, max, step: "any", inputmode: "decimal", value, "aria-label": label, class: "num1", oninput: (e) => { const n = parseFloat(e.target.value); if (n > 0) change(n); } });
const choose = (opts, value, label, change) => h("select", { "aria-label": label, onchange: (e) => change(e.target.value) }, opts.map(([v, l]) => h("option", { value: v, selected: String(v) === String(value) }, l)));
const today = (d = 0) => { const x = new Date(); x.setDate(x.getDate() + d); return new Date(x - x.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
function valueOf(c, change, redraw) {
  const kind = FIELDS[c.f][3], set = (v) => { c.v = v; change(); };
  if (kind === "people" || kind === "words") return tokens(c, change, kind === "people");
  if (kind === "yes") return h("span", { class: "seg", role: "group", "aria-label": FIELDS[c.f][0] }, FIELDS[c.f][4].map((l, i) => h("button", { type: "button", class: c.v === !i ? "on" : "", "aria-pressed": String(c.v === !i), onclick: () => { set(!i); redraw(); } }, l)));
  if (kind === "files") return c.op === "kind" ? toggles(FKINDS.map(([k, [l, col]]) => [k, l, col]), c.v, change, tr("Kind of file")) : null;
  if (kind === "folder") return toggles([...["inbox", "archive", "sent", "spam", "trash"].map((id) => [id, folderName(id), null, SYS.find((s) => s[0] === id)[2]]), ...B.folders.filter((f) => !f.files).map((f) => [f.id, f.name, f.color])], c.v, change, tr("Folder"));
  if (kind === "tag") return TAGS().length ? toggles(TAGS().map((f) => [f.id, f.name, f.color]), c.v, change, tr("Tag")) : h("p", { class: "hint" }, tr("You have no tags yet."));
  if (kind === "weekday") return toggles(WEEK.map((l, i) => [i, l]), c.v, change, tr("Day of the week"));
  if (kind === "size") return h("span", { class: "inl" }, num(c.v, tr("Size in megabytes"), set, 9999), h("span", {}, "MB"), h("span", { class: "tgls" }, [1, 5, 10, 25].map((n) => h("button", { type: "button", class: "tgl", "aria-pressed": String(c.v === n), onclick: () => { set(n); redraw(); } }, n + " MB"))));
  if (kind === "hour") { const hs = [...Array(24).keys()].map((n) => [n, hourText(n)]); return h("span", { class: "inl" }, choose(hs, c.v[0], tr("From##time"), (v) => set([+v, c.v[1]])), h("span", {}, tr("to##time")), choose(hs, c.v[1], tr("Until"), (v) => set([c.v[0], +v]))); }
  if (c.op === "last" || c.op === "older") return h("span", { class: "inl" }, num(c.v[0], tr("How many"), (n) => set([Math.round(n) || 1, c.v[1]])), choose(Object.entries(UNIT), c.v[1], tr("Unit"), (u) => { set([c.v[0], u]); redraw(); }), h("span", { class: "tgls" }, [[7, "d"], [30, "d"], [3, "m"], [1, "y"]].map(([n, u]) => h("button", { type: "button", class: "tgl", "aria-pressed": String(c.v[0] === n && c.v[1] === u), onclick: () => { set([n, u]); redraw(); } }, { 7: tr("1 week"), 30: tr("30 days"), 3: tr("3 months"), 1: tr("1 year") }[n]))));
  if (c.op === "this") return h("span", { class: "tgls" }, Object.entries(DURING).map(([k, l]) => h("button", { type: "button", class: "tgl", "aria-pressed": String(c.v === k), onclick: () => { set(k); redraw(); } }, l)));
  const date = (value, label, put) => h("input", { type: "date", value, "aria-label": label, class: "date1", onchange: (e) => e.target.value && put(e.target.value) });
  return c.op === "between" ? h("span", { class: "inl" }, date(c.v[0], tr("First day"), (v) => set([v, c.v[1]])), h("span", {}, tr("to##time")), date(c.v[1], tr("Last day"), (v) => set([c.v[0], v]))) : date(c.v, tr("Day"), set);
}
const DATE_START = { last: () => [30, "d"], older: () => [1, "y"], this: () => "week", on: () => today(), since: () => today(-30), before: () => today(), between: () => [today(-30), today()] };
const fieldMenu = (at, run, rules, group) => menu(at, [...FGROUPS.flatMap((g, n) => { const fs = Object.entries(FIELDS).filter(([k, x]) => x[2] === n && (!rules || IN_RULES(k))); return fs.length ? [{ title: g }, ...fs.map(([k, [l, ic]]) => ({ label: l, icon: ic, run: () => run(k) }))] : []; }), ...(group ? ["-", { label: tr("A group of conditions"), icon: "group", run: group }] : [])]);
// d is changed in place; change() is called after every edit
function builder(d, change, rules, depth = 0) {
  const box = h("div", { class: "fb" + (depth ? " sub" : "") }); let focus = null;
  const redraw = () => {
    const rowsNow = d.rules.map((c, i) => {
      const drop = () => { d.rules.splice(i, 1); redraw(); change(); };
      if (c.rules) return h("div", { class: "fgrp" }, builder(c, change, rules, depth + 1), ib("x", tr("Remove the group"), drop));
      const [name, ic, hue, kind, ops] = FIELDS[c.f], val = valueOf(c, change, redraw);
      return h("div", { class: "fr", role: "group", "aria-label": name, style: { "--c": HUES[hue] } }, h("button", { type: "button", class: "ff", title: tr("Change what to look at"), onclick: (e) => fieldMenu(e.currentTarget, (f) => { if (f === c.f) return; const same = FIELDS[f][3] === kind || ["people", "words"].includes(kind) && ["people", "words"].includes(FIELDS[f][3]), n = fresh(f); if (same && kind !== "yes") { n.v = c.v; if (FIELDS[f][4]?.some(([k]) => k === c.op)) n.op = c.op; } d.rules[i] = n; focus = i; redraw(); change(); }, rules) }, h("i", { class: "fic" }, icon(ic)), h("span", {}, name), icon("caret")),
        kind !== "yes" && ops ? choose(ops, c.op, tr("How to compare"), (op) => { if (kind === "date") c.v = ["last", "older"].includes(op) && ["last", "older"].includes(c.op) || ["on", "since", "before"].includes(op) && ["on", "since", "before"].includes(c.op) ? c.v : DATE_START[op](); if (kind === "files") c.v = []; c.op = op; focus = i; redraw(); change(); }) : "", val && h("div", { class: "fv" }, val), ib("x", tr("Remove: {0}", name), drop));
    });
    const add = (f) => { d.rules.push(fresh(f)); focus = d.rules.length - 1; redraw(); change(); };
    box.replaceChildren(...[(d.rules.length > 1 || depth || d.match !== "all") && h("div", { class: "fm" }, h("span", {}, tr("Must match")), h("span", { class: "seg", role: "group", "aria-label": tr("Must match") }, [["all", tr("all of these")], ["any", tr("any of these")], ["none", tr("none of these")]].map(([k, l]) => h("button", { type: "button", class: d.match === k ? "on" : "", "aria-pressed": String(d.match === k), onclick: () => { d.match = k; redraw(); change(); } }, l)))),
      ...rowsNow.flatMap((r, i) => [i ? h("div", { class: "join", "aria-hidden": "true" }, d.match === "all" ? tr("and") : tr("or")) : "", r]),
      h("div", { class: "fadd" }, h("button", { type: "button", class: "btn small", onclick: (e) => fieldMenu(e.currentTarget, add, rules, depth < 2 && (() => { d.rules.push({ match: d.match === "any" ? "all" : "any", rules: [fresh("from"), fresh("subject")] }); redraw(); change(); })) }, icon("plus"), tr("Add a condition")), !d.rules.length ? ["from", "text", "files", "date"].map((f) => h("button", { type: "button", class: "chip", onclick: () => add(f) }, icon(FIELDS[f][1]), FIELDS[f][0])) : "")].filter(Boolean));
    if (focus != null) { const n = focus; focus = null; const put = () => { const r = box.querySelectorAll(":scope>.fr,:scope>.fgrp")[n]; (r?.querySelector(".fv input,.fv .tgl,.fv .seg button") || r?.querySelector("select"))?.focus(); }; put(); setTimeout(put, 0); }
  };
  redraw(); return box;
}
// what was typed and not yet turned into a condition, and conditions without a value, don't count
const ready = (d) => ({ match: d.match, rules: d.rules.map((c) => c.rules ? ready(c) : c).filter((c) => c.rules ? c.rules.length : Array.isArray(c.v) && !(c.f === "files" && c.op !== "kind") ? c.v.length : true) });
function preview(get, rule, after) {
  const count = h("b", { role: "status" }), box = h("div", { class: "pv" }), el = h("div", { class: "pvw" }, h("div", { class: "pvh" }, count), box); let t, n = 0, last = "";
  const show = async () => {
    const f = ready(get()), my = ++n; if (!f.rules.length) { last = ""; count.textContent = rule ? tr("Add a condition to see what the rule would catch") : tr("Add a condition to start"); box.replaceChildren(); return after(null, f); }
    el.classList.add("busy");
    try {
      const r = await api("try", { filter: f, rule }); if (my !== n) return; const k = r.threads + JSON.stringify(r.sample.map((m) => m.key));
      count.textContent = r.n ? rule ? tr("Would have caught {0} you already have", plural(r.n, tr("message"), tr("messages"))) : plural(r.threads, tr("conversation found"), tr("conversations found")) : tr("Nothing matches yet");
      if (k !== last) box.replaceChildren(...r.sample.slice(0, 3).map((m) => h("div", { class: "pvr" }, stamp(m.from), h("div", { class: "g" }, h("b", {}, nameOf(m.from)), h("span", {}, m.subject || tr("(no subject)"))), h("time", {}, when(m.ts))))); last = k; after(r, f);
    } catch (e) { if (my === n) { count.textContent = e.message; after(null, f); } } finally { if (my === n) el.classList.remove("busy"); }
  };
  return { el, soon: () => { clearTimeout(t); t = setTimeout(show, 220); }, show };
}
const IDEAS = [
  [tr("Unread from people I know"), "people", [{ f: "read", op: "is", v: false }, { f: "known", op: "is", v: true }]], [tr("Waiting for my reply"), "reply", [{ f: "replied", op: "is", v: false }, { f: "known", op: "is", v: true }, { f: "folder", op: "in", v: ["inbox"] }]], [tr("Big and old"), "weight", [{ f: "size", op: "over", v: 5 }, { f: "date", op: "older", v: [6, "m"] }]],
  [tr("PDFs this month"), "clip", [{ f: "files", op: "kind", v: ["pdf"] }, { f: "date", op: "this", v: "month" }]], [tr("Old newsletters"), "news", [{ f: "news", op: "is", v: true }, { f: "date", op: "older", v: [30, "d"] }]], [tr("Photos I received"), "image1", [{ f: "files", op: "kind", v: ["image"] }, { f: "folder", op: "not", v: ["sent"] }]],
];
ICONS.image1 = "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15 9v.01";
const here = () => S.q || isSaved() ? null : TAGS().some((t) => t.id === S.folder) ? { f: "tag", op: "in", v: [S.folder] } : ["sent", "spam", "trash"].includes(S.folder) || S.folder.startsWith("f-") ? { f: "folder", op: "in", v: [S.folder] } : null;

function openFilter(start) {
  const editing = !start && isSaved(), at = here(), quick = S.view === "mail" && !start && !S.q ? S.filter.split(",") : [];
  const d = start ? clone(start) : S.view === "mail" && (S.q || editing) && S.asked ? clone(S.asked) : { match: "all", rules: [at, quick.includes("unread") && { f: "read", op: "is", v: false }, quick.includes("files") && fresh("files"), quick.includes("star") && fresh("star")].filter(Boolean) };
  if (!start && !d.rules.length && searchBox.value.trim() && S.view === "mail") d.rules.push({ f: "text", op: "all", v: searchBox.value.trim().split(/\s+/) });
  let bld, shown = null; const ideas = h("div", { class: "ideas" });
  const go1 = h("button", { type: "submit", class: "btn primary" }, tr("Show results"));
  const pv = preview(() => d, false, (r, f) => { shown = f; go1.disabled = save.disabled = rule.disabled = !f.rules.length; go1.textContent = r?.threads ? tr("Show {0}", r.threads.toLocaleString(LOC)) : tr("Show results"); ideas.hidden = d.rules.length > 0; });
  const change = () => pv.soon(), set = (x) => { Object.assign(d, clone(x)); const n = builder(d, change); bld.replaceWith(n); bld = n; change(); };
  const keep = attempt(async () => {
    const f = ready(d); if (editing) { await saveSettings({ saved: B.settings.saved.map((s) => s.id === editing.id ? { ...s, filter: f } : s) }); dlg.close(); toast(tr("Search saved.")); await reboot(); S.items = []; drawMail(); return load(); }
    const r = await folderDialog({ title: tr("Save this search"), name: say(f).slice(0, 60), yes: tr("Save") }); if (!r) return;
    const old = new Set(B.settings.saved.map((s) => s.id)); await saveSettings({ saved: [...B.settings.saved, { ...r, filter: f }] }); const mine = B.settings.saved.find((s) => !old.has(s.id)); dlg.close(); await reboot(); toast(tr("Saved. It's in the menu on the left.")); if (mine) go("#/" + mine.id);
  });
  const save = btn(editing ? tr("Save changes") : tr("Save search"), () => keep(), "", "mark"), rule = btn(tr("Make a rule"), () => { const f = ready(d); dlg.close(); ruleForm({ if: forRule(f) }); }, "", "bolt");
  ideas.append(h("h3", {}, tr("Or start from an idea")), h("div", { class: "idg" }, IDEAS.map(([l, ic, rules]) => h("button", { type: "button", onclick: () => set({ match: "all", rules }) }, icon(ic), h("span", {}, l)))));
  bld = builder(d, change);
  const dlg = dialog(h("form", { class: "flt", onsubmit: (e) => { e.preventDefault(); const f = ready(d); if (!f.rules.length) return; dlg.close(); find(f); } }, h("header", {}, h("h2", {}, editing ? editing.name : tr("Find messages")), h("button", { type: "button", class: "link", onclick: () => set(emptyFilter()) }, tr("Clear")), ib("x", tr("Close"), () => dlg.close())),
    h("div", { class: "fbody" }, bld, ideas, pv.el), h("footer", {}, save, rule, h("span", { class: "g" }), go1)), "fltd");
  pv.show(); if (!d.rules.length) bld.querySelector(".fadd .btn")?.focus();
}
const forRule = (f) => ({ match: f.match, rules: f.rules.map((c) => c.rules ? forRule(c) : c).filter((c) => c.rules ? c.rules.length : IN_RULES(c.f)) });

// ---- the search box: people, saved and recent searches while you type ----
function searchHelpers(form) {
  const sug = h("div", { class: "sug qs", role: "listbox", hidden: true }); let hits = [], at = -1; form.append(sug, ib("sliders", tr("Advanced filter"), () => { close(); if (S.view !== "mail") { const q = searchBox.value.trim(); return openFilter(q ? { match: "all", rules: [{ f: "text", op: "all", v: q.split(/\s+/) }] } : emptyFilter()); } openFilter(); }, "sl"));
  const close = () => { sug.hidden = true; at = -1; }, mark = () => [...sug.querySelectorAll("button")].forEach((b, i) => b.classList.toggle("on", i === at));
  const run = (q) => { close(); searchBox.value = q; searchBox.blur(); go("#/search/" + encodeURIComponent(q)); };
  const show = async () => {
    if (S.view !== "mail") return close(); const text = searchBox.value, q = text.trim(), bits = text.match(/^(.*?)(\S*)$/), w = fold(bits[2]), all = w.length > 1 && !w.includes(":") ? await knownPeople() : []; if (document.activeElement !== searchBox || searchBox.value !== text) return;
    const quote = (x) => /\s/.test(x) ? `"${x}"` : x; hits = [];
    if (!q) hits = [...store.get("recent", []).slice(0, 4).map((r) => ["clock", r, () => run(r)]), ...B.settings.saved.slice(0, 4).map((s) => ["mark", s.name, () => { close(); searchBox.blur(); go("#/" + s.id); }]), ["unread", tr("Unread"), () => run("is:unread")], ["clip", tr("With attachments"), () => run("has:attachment")], ["cal", tr("Last 7 days"), () => run("newer:7d")]].slice(0, 9);
    else {
      hits = [["search", tr("Search for \"{0}\"", q), () => run(q)]]; const people = all.filter((p) => p.addr && fold(p.name + " " + p.addr).includes(w)).slice(0, 3);
      for (const p of people) hits.push([p, tr("From {0}", nameOf(p)), () => run(`${bits[1]}from:${p.addr}`.trim()), p.addr]); if (people[0]) hits.push([people[0], tr("With {0}, both ways", nameOf(people[0])), () => run(`${bits[1]}with:${people[0].addr}`.trim()), people[0].addr]);
      if (w.length > 1) { for (const t of TAGS()) if (fold(t.name).includes(w)) hits.push(["tag", tr("Tag: {0}", t.name), () => run(`${bits[1]}tag:${quote(t.name)}`.trim())]); for (const [k, word] of [["image", "image"], ["pdf", "pdf"], ["doc", "document"], ["sheet", "spreadsheet"], ["slides", "presentation"], ["media", "video"]]) if (fold(KIND[k][0]).includes(w)) hits.push(["clip", tr("With {0}", KIND[k][0]), () => run(`${bits[1]}has:${word}`.trim())]); for (const s of B.settings.saved) if (fold(s.name).includes(w)) hits.push(["mark", s.name, () => { close(); go("#/" + s.id); }]); }
      hits = hits.slice(0, 9);
    }
    at = -1; sug.replaceChildren(...hits.map(([ic, l, f, small]) => h("button", { type: "button", role: "option", tabindex: -1, onpointerdown: (e) => { e.preventDefault(); f(); } }, typeof ic === "string" ? h("i", { class: "fic" }, icon(ic)) : stamp(ic), h("span", {}, l, small && h("small", {}, small)))), h("div", { class: "qf" }, h("button", { type: "button", tabindex: -1, onpointerdown: (e) => { e.preventDefault(); close(); searchBox.blur(); openFilter(); } }, icon("sliders"), tr("Advanced filter")))); sug.hidden = false;
  };
  searchBox.addEventListener("focus", show); searchBox.addEventListener("input", show); searchBox.addEventListener("blur", () => setTimeout(close, 120));
  searchBox.addEventListener("keydown", (e) => { if (sug.hidden) return; if (["ArrowDown", "ArrowUp"].includes(e.key)) { e.preventDefault(); const n = hits.length; at = e.key === "ArrowDown" ? (at + 1) % n : (at < 1 ? n : at) - 1; mark(); } else if (e.key === "Enter" && at >= 0) { e.preventDefault(); hits[at][2](); } });
}
const remember = (q) => { if (q && !q.startsWith("{")) store.set("recent", [q, ...store.get("recent", []).filter((x) => x !== q)].slice(0, 8)); };

// ---- above the list: the conditions in use, each removable ----
function filterChips() {
  const d = S.asked; chipBox.classList.toggle("wrap", !!d); if (!d) return [];
  if (!known) knownPeople().then(() => S.asked === d && drawHead());
  const chip = (c, i) => h("span", { class: "fchip", style: { "--c": HUES[c.rules ? 3 : FIELDS[c.f][2]] } }, h("button", { type: "button", onclick: () => openFilter(), title: tr("Change the filter") }, icon(c.rules ? "group" : FIELDS[c.f][1]), h("span", {}, say(c))), h("button", { type: "button", "aria-label": tr("Remove: {0}", say(c)), onclick: () => { const n = clone(d); n.rules.splice(i, 1); find(n); } }, icon("x")));
  return [d.match === "none" ? h("small", { class: "or" }, tr("none of these")) : "", ...d.rules.flatMap((c, i) => [i && d.match !== "all" ? h("small", { class: "or" }, tr("or")) : "", chip(c, i)])].filter(Boolean);
}
const savedMenu = (at, s) => menu(at, [{ label: tr("Change the filter"), icon: "sliders", run: () => { if (S.folder === s.id && !S.q && S.view === "mail" && S.asked) openFilter(); else { S.editSaved = true; go("#/" + s.id); } } }, { label: tr("Change name or colour"), icon: "draft", run: attempt(async () => { const r = await folderDialog({ title: tr("Change saved search"), name: s.name, color: s.color, yes: tr("Save") }); if (r) { await saveSettings({ saved: B.settings.saved.map((x) => x.id === s.id ? { ...x, ...r } : x) }); sideNow = ""; drawSide(); if (isSaved()) drawHead(); } }) },
  { label: tr("Make a rule"), icon: "bolt", run: () => ruleForm({ if: forRule(s.filter) }) }, { label: tr("Delete saved search"), icon: "trash", danger: true, run: attempt(async () => { const old = B.settings.saved; await saveSettings({ saved: old.filter((x) => x.id !== s.id) }); if (S.folder === s.id) go("#/inbox"); sideNow = ""; drawSide(); toast(tr("Saved search deleted. The messages stay where they are."), { action: tr("Undo"), run: attempt(async () => { await saveSettings({ saved: old }); await reboot(); }) }); }) }]);
const selectEvery = attempt(async () => { const r = await api("list?" + new URLSearchParams({ f: S.folder, q: S.q, filter: S.filter, keys: 1 })); S.every = { ...S.items[0], tid: "*", keys: r.keys, tags: [], n: r.keys.length }; drawHead(); drawRows(); });

// ---- rules ----
const THEN = { move: tr("move to {0}"), archive: tr("archive"), trash: tr("move to the trash"), tag: tr("add the tag {0}"), star: tr("add star"), read: tr("mark as read"), nospam: tr("never treat as spam"), quiet: tr("don't notify me") };
const lost = (a) => ["move", "tag"].includes(a.do) && !folderInfo(a.v);
const sayThen = (then) => listOf(then.map((a) => THEN[a.do].replace("{0}", lost(a) ? tr("(deleted)") : folderInfo(a.v)?.name || "")), "conjunction");
const applyRule = attempt(async (r, keys) => {
  const undo = []; let done = 0; const steps = r.then.filter((a) => !["nospam", "quiet"].includes(a.do) && !lost(a)).sort((a, b) => ["move", "archive", "trash"].includes(a.do) - ["move", "archive", "trash"].includes(b.do));
  if (!steps.length || !keys.length) return;
  for (let i = 0; i < keys.length; i += 500) { const some = keys.slice(i, i + 500); for (const a of steps) { const x = await api("act", { keys: some, ...(["archive", "trash"].includes(a.do) ? { do: "move", value: a.do } : { do: a.do, value: a.v }) }); undo.push(...x.undo); B.counts = x.counts; } done += some.length; if (keys.length > 500) toast(tr("{0} of {1}…", done.toLocaleString(LOC), keys.length.toLocaleString(LOC)), { ms: 1500 }); }
  drawSide(); if (S.view === "mail") load(true);
  toast(tr("Done with {0}.", plural(keys.length, tr("message"), tr("messages"))), undo.length ? { action: tr("Undo the move"), ms: 12000, run: attempt(async () => { for (let i = 0; i < undo.length; i += 500) { const u = undo.slice(i, i + 500); await api("act", { keys: u.map((x) => x.key), do: "restore", value: u }); } reboot(); if (S.view === "mail") load(true); }) } : {});
});
function ruleForm(start = {}, done) {
  const r = clone({ id: "", name: "", on: true, stop: false, if: emptyFilter(), then: [], ...start }), has = (k) => r.then.some((a) => a.do === k), put = (k, on, v = "") => { r.then = r.then.filter((a) => a.do !== k || (k === "tag" && a.v !== v)); if (on) r.then.push({ do: k, v }); };
  let hit = null; const name = h("input", { id: "ru-n", maxlength: 80, value: r.name }), now = h("input", { type: "checkbox", id: "ru-now" }), nowText = h("span"), nowRow = h("label", { class: "check", hidden: true }, now, nowText), stop = h("input", { type: "checkbox", checked: r.stop }), ok = h("button", { class: "btn primary" }, tr("Save rule")), bad = h("p", { class: "err", role: "alert", hidden: true }), then = h("div", { class: "then" });
  const label = () => { const f = ready(r.if); name.placeholder = f.rules.length ? say(f).slice(0, 80) : tr("Fills itself in"); nowRow.hidden = !hit || !r.then.some((a) => !["nospam", "quiet"].includes(a.do)); nowText.textContent = hit ? tr("Also do this now to the {0} that already match", plural(hit, tr("message"), tr("messages"))) : ""; ok.disabled = !f.rules.length || !r.then.length; };
  const pv = preview(() => r.if, true, (x) => { hit = x?.n || 0; label(); });
  const place1 = () => r.then.find((a) => ["move", "archive", "trash"].includes(a.do)), clear = () => { r.then = r.then.filter((a) => !["move", "archive", "trash"].includes(a.do)); };
  const draw = () => {
    const p = place1(), t1 = (on, l, run, c, ic) => h("button", { type: "button", class: "tgl", "aria-pressed": String(!!on), style: c ? { "--c": c } : {}, onclick: () => { run(); draw(); label(); } }, c ? h("i", { class: "dot", style: { "--c": c } }) : icon(ic), l);
    then.replaceChildren(h("h4", {}, tr("Where it goes")), h("div", { class: "tgls", role: "group", "aria-label": tr("Where it goes") }, t1(!p, tr("Inbox"), clear, null, "inbox"), ...B.folders.filter((f) => !f.files).map((f) => t1(p?.do === "move" && p.v === f.id, f.name, () => { clear(); put("move", true, f.id); }, f.color)), t1(p?.do === "archive", tr("Archive"), () => { clear(); put("archive", true); }, null, "archive"), t1(p?.do === "trash", tr("Trash"), () => { clear(); put("trash", true); }, null, "trash"), btn(tr("New folder"), async () => { const id = await newFolder(0); if (id) { clear(); put("move", true, id); draw(); label(); } }, "small", "plus")),
      h("h4", {}, tr("Tags")), h("div", { class: "tgls", role: "group", "aria-label": tr("Tags") }, ...TAGS().map((f) => { const on = r.then.some((a) => a.do === "tag" && a.v === f.id); return t1(on, f.name, () => put("tag", !on, f.id), f.color); }), btn(tr("New tag"), async () => { const id = await newFolder(2); if (id) { put("tag", true, id); draw(); label(); } }, "small", "plus")),
      h("h4", {}, tr("And also")), h("div", { class: "tgls", role: "group", "aria-label": tr("And also") }, ...[["star", tr("Add star"), "star"], ["read", tr("Mark as read"), "check"], ["quiet", tr("Don't notify me"), "bellx"], ["nospam", tr("Never treat as spam"), "shield"]].map(([k, l, ic]) => t1(has(k), l, () => put(k, !has(k)), null, ic))),
      p?.do === "move" && lost(p) || r.then.some((a) => a.do === "tag" && lost(a)) ? h("p", { class: "err" }, tr("This rule uses a folder or tag that was deleted. Choose another.")) : "");
  };
  draw();
  const dlg = dialog(h("form", { class: "flt", onsubmit: async (e) => { e.preventDefault(); ok.disabled = true; bad.hidden = true;
    try { const f = ready(r.if), out = { ...r, if: f, stop: stop.checked, name: name.value.trim(), then: r.then.filter((a) => !lost(a)) }, keys = now.checked && !nowRow.hidden ? (await api("try", { filter: f, rule: true, keys: true })).keys : [], old = B.settings.auto; B.settings = await api("settings", { auto: r.id && old.some((x) => x.id === r.id) ? old.map((x) => x.id === r.id ? out : x) : [...old, out] }); dlg.close(); toast(tr("Rule saved.")); done?.(); if (keys.length) applyRule(out, keys); }
    catch (x) { bad.textContent = x.message; bad.hidden = false; label(); } } },
    h("header", {}, h("h2", {}, r.id ? tr("Change rule") : tr("New rule")), ib("x", tr("Close"), () => dlg.close())),
    h("div", { class: "fbody" }, h("h3", { class: "step" }, h("i", {}, "1"), tr("When a message arrives and…")), builder(r.if, () => { pv.soon(); label(); }, true), pv.el, h("h3", { class: "step" }, h("i", {}, "2"), tr("…do this")), then,
      h("h3", { class: "step" }, h("i", {}, "3"), tr("Finish")), h("label", { for: "ru-n" }, tr("Name (optional)")), name, nowRow, h("label", { class: "check" }, stop, tr("Then skip the rules below this one")), bad), h("footer", {}, h("span", { class: "g" }), btn(tr("Cancel"), () => dlg.close()), ok)), "fltd");
  pv.show(); label();
}
function rulesTab(draw) {
  const list = B.settings.auto, save = attempt(async (auto) => { await saveSettings({ auto }); draw(); return true; });
  const swap = (i, j) => { const n = [...list]; [n[i], n[j]] = [n[j], n[i]]; save(n); };
  return [h("h2", {}, tr("Rules")), h("p", { class: "hint" }, tr("They sort your mail as it arrives, from top to bottom.")), h("p", { class: "btns" }, btn(tr("New rule"), () => ruleForm({}, draw), "primary", "plus")),
    list.length ? h("ol", { class: "rls" }, list.map((r, i) => h("li", { class: r.on ? "" : "isoff" }, h("label", { class: "switch", title: r.on ? tr("On##rule") : tr("Off##rule") }, h("input", { type: "checkbox", role: "switch", checked: r.on, "aria-label": tr("Rule on: {0}", r.name || say(r.if)), onchange: (e) => save(list.map((x) => x === r ? { ...r, on: e.target.checked } : x)) }), h("i")),
      h("button", { type: "button", class: "g", onclick: () => ruleForm(r, draw) }, r.name && h("b", {}, r.name), h("span", { class: "rif" }, say(r.if)), h("span", { class: "rth" + (r.then.some(lost) ? " late" : "") }, icon("forward"), sayThen(r.then), r.stop ? ` · ${tr("then stop")}` : "")),
      list.length > 1 ? [ib("upa", tr("Move up"), () => i && swap(i, i - 1)), ib("downa", tr("Move down"), () => i < list.length - 1 && swap(i, i + 1))] : "",
      ib("more", tr("More"), (e) => menu(e.currentTarget, [{ label: tr("Change"), icon: "draft", run: () => ruleForm(r, draw) }, { label: tr("Run now on the mail you have"), icon: "bolt", run: attempt(async () => { const x = await api("try", { filter: r.if, rule: true, keys: true }); if (!x.n) return toast(tr("Nothing matches this rule.")); if (await ask(tr("Run this rule now?"), tr("{0} match. The rule will {1}.", plural(x.n, tr("message"), tr("messages")), sayThen(r.then)), tr("Run"))) applyRule(r, x.keys); }) }, { label: tr("See the messages"), icon: "eye", run: () => { document.querySelector("dialog.set")?.close(); find(r.if); } }, { label: tr("Duplicate"), icon: "dup", run: () => save([...list.slice(0, i + 1), { ...clone(r), id: "", name: r.name && tr("{0} (copy)", r.name) }, ...list.slice(i + 1)]) }, "-",
        { label: tr("Delete rule"), icon: "trash", danger: true, run: async () => { if (await save(list.filter((x) => x !== r))) toast(tr("Rule deleted."), { action: tr("Undo"), run: () => save(list) }); } }]))))) : h("div", { class: "empty" }, h("h2", {}, tr("No rules yet")), h("p", {}, tr("For example: put invoices in a folder, or star everything from the school.")))];
}
