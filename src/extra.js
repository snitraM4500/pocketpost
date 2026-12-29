// ---------- version 2: calendar, contacts, tags, tasks, newsletters, invitations ----------
Object.assign(ICONS, {
  cal: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", people: "M9 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM2.500 20c0-4 3-6 6.500-6s6.500 2 6.500 6M16 4.500a3.500 3.500 0 0 1 0 6.500M18 14.500c2.200.8 3.500 2.700 3.500 5.500", news: "M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7 9h7M7 12.500h7M7 16h4",
  bell: "M6 16V11a6 6 0 0 1 12 0v5l1.500 2h-15zM10 21h4", mute: "M6 16V11a6 6 0 0 1 9-5.200M18 11v5l1.500 2H8M10 21h4M4 4l16 16", at: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM16 8v5.500a2.500 2.500 0 0 0 5 0V12a9 9 0 1 0-3.500 7.100", note: "M5 4h14v11l-5 5H5zM14 20v-5h5M8 8.500h8M8 12h5",
  task: "M4 5h16v14H4zM8 12l3 3 5-6", plane: "M3 13l18-8-6 16-3-7z", box: "M4 8l8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9", place: "M12 21c4-5 6-8 6-11a6 6 0 1 0-12 0c0 3 2 6 6 11zM12 12a2 2 0 1 0 0-4 2 2 0 0 0 0 4z", loop: "M4 11a7 7 0 0 1 12-4.500L19 9M19 4v5h-5M20 13a7 7 0 0 1-12 4.500L5 15M5 20v-5h5", phone: "M6 3h4l1.500 5-2.500 1.500a11 11 0 0 0 5.500 5.500L16 12.500l5 1.500v4a3 3 0 0 1-3 3A15 15 0 0 1 3 6a3 3 0 0 1 3-3z", cmd: "M4 6h16M4 12h10M4 18h7M17 15l3 3-3 3",
});
SYS.splice(3, 0, ["waiting", "Waiting for a reply", "bell"]);
EMPTY.waiting = ["Nobody owes you a reply", "When writing, choose to be told if they don't reply. Those messages stay here until an answer comes."];
const APPS = [["files", "Files", "files"], ["calendar", "Calendar", "cal"], ["contacts", "Contacts", "people"], ["subscriptions", "Subscriptions", "news"]];
const TAGS = () => B.folders.filter((f) => f.files === 2);
const tagChip = (id, off) => { const f = folderInfo(id); return f ? h("span", { class: "tg", style: { "--c": f.color } }, f.name, off ? h("button", { type: "button", "aria-label": "Remove tag " + f.name, onclick: off }, icon("x")) : "") : ""; };
const tagMenu = (at, keys, has = []) => menu(at, [{ title: "Tags" }, ...TAGS().map((f) => ({ label: f.name, color: f.color, hint: has.includes(f.id) ? "✓" : "", run: () => act(keys, has.includes(f.id) ? "untag" : "tag", f.id).then(() => S.open && reopen()) })), "-",
  { label: "New tag", icon: "plus", run: async () => { const id = await newFolder(2); if (id) await act(keys, "tag", id); if (S.open) reopen(); } }]);
async function reopen() { if (!S.open) return; try { S.thread = await api("thread?k=" + encodeURIComponent(S.open)); drawReader(true); } catch { /* gone */ } }

// a page beside the mail: a title, buttons and a body
function pageFrame(title, tools, cls = "") {
  document.body.classList.remove("reading-now");
  const head = h("div", { class: "lh" }, h("h1", {}, title), tools), body = h("div", { class: "fpage " + cls });
  main.replaceChildren(h("section", { class: "pane", "aria-label": title }, head, body)); return { head, body };
}

// ----- calendar -----
const DAY = 86400, pad2 = (n) => String(n).padStart(2, "0"), ymd = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
const cap = (s) => s.replace(/^./, (c) => c.toUpperCase());
const dayOf = (t, allday) => { const d = new Date(t * 1000); return allday ? new Date(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) : new Date(d.getFullYear(), d.getMonth(), d.getDate()); };
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const secs = (d) => d.getTime() / 1000, monday = (d) => addDays(d, -((d.getDay() + 6) % 7));
const utcDay = (s) => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 1000;
const K = { mode: store.get("cal", matchMedia("(max-width:760px)").matches ? "agenda" : "month"), at: new Date(), pick: null };
const spanText = (e, x = e) => { const a = dayOf(x.start, e.allday), z = dayOf(e.allday ? x.finish - DAY : x.finish, e.allday), f = (d) => cap(d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "long" }));
  if (e.allday) return z > a ? `${f(a)} a ${f(z)}` : f(a) + ", all day"; return +a === +z ? `${f(a)}, ${hour(x.start)}${x.finish > x.start ? " at " + hour(x.finish) : ""}` : `${f(a)}, ${hour(x.start)} a ${f(z)}, ${hour(x.finish)}`; };
let calDraw = 0;
const drawCalendar = attempt(async (quiet) => {
  const my = ++calDraw, at = K.at, m0 = new Date(at.getFullYear(), at.getMonth(), 1);
  const from = K.mode === "month" ? monday(m0) : K.mode === "week" ? monday(at) : new Date(at.getFullYear(), at.getMonth(), at.getDate());
  const days = K.mode === "month" ? Math.round((monday(new Date(at.getFullYear(), at.getMonth() + 1, 6)) - from) / 864e5 / 7) * 7 || 42 : K.mode === "week" ? 7 : 60, to = addDays(from, days);
  const title = K.mode === "agenda" ? "Coming days" : cap(at.toLocaleDateString("en-GB", { month: "long", year: "numeric" }));
  const move = (n) => { K.at = K.mode === "month" ? new Date(at.getFullYear(), at.getMonth() + n, 1) : addDays(at, n * (K.mode === "week" ? 7 : 30)); K.pick = null; drawCalendar(); };
  const d = await api(`calendar?from=${secs(from)}&to=${secs(to)}`);
  if (quiet) await released();
  if (my !== calDraw || S.view !== "calendar") return;
  const old = quiet && $(".calbox")?.scrollTop;
  const { body } = pageFrame(title, [h("span", { class: "seg", role: "group", "aria-label": "View as" }, [["month", "Month"], ["week", "Week"], ["agenda", "List"]].map(([k, l]) => h("button", { type: "button", class: K.mode === k ? "on" : "", "aria-pressed": String(K.mode === k), onclick: () => { K.mode = k; store.set("cal", k); drawCalendar(); } }, l))),
    ib("back", "Previous", () => move(-1), "show"), btn("Today", () => { K.at = new Date(); K.pick = null; drawCalendar(); }, "small"), ib("next", "Next", () => move(1)), btn("New event", () => eventForm({ day: K.pick || undefined }), "small primary hd", "plus"), ib("more", "More", (e) => calMenu(e.currentTarget))], "cal");
  const by = new Map();
  for (const x of d.items) { const e = x.bday ? { title: `${x.bday}'s birthday`, allday: 1, color: "#a92f74", bday: true } : d.events[x.id];
    for (let k = dayOf(x.start, e.allday), z = e.allday ? dayOf(x.finish - 1, 1) : dayOf(Math.max(x.start, x.finish - 1)); k <= z; k = addDays(k, 1)) { const s = ymd(k); if (!by.has(s)) by.set(s, []); by.get(s).push({ ...x, e }); } }
  for (const l of by.values()) l.sort((a, b) => b.e.allday - a.e.allday || a.start - b.start);
  const open = (x) => () => x.e.bday ? go("#/contacts") : eventCard(x.e, x);
  const pill = (x, day) => h("button", { type: "button", class: "ev" + (x.e.allday ? " full" : "") + (x.e.mine === "DECLINED" ? " no" : "") + (x.e.mine === "TENTATIVE" ? " maybe" : ""), style: { "--c": x.e.color }, title: x.e.title, onclick: (e) => { e.stopPropagation(); open(x)(); } }, x.e.allday || (day && +dayOf(x.start) !== +day) ? "" : h("time", {}, hour(x.start)), h("span", {}, x.e.title));
  const list = (day) => (by.get(ymd(day)) || []).map((x) => h("button", { type: "button", class: "agrow" + (x.e.mine === "DECLINED" ? " no" : ""), style: { "--c": x.e.color }, onclick: open(x) }, h("span", { class: "bar2" }), h("time", {}, x.e.allday ? "All day" : +dayOf(x.start) === +day ? hour(x.start) : "Continues"), h("span", { class: "g" }, h("b", {}, x.e.title), x.e.place ? h("small", {}, x.e.place) : ""), x.e.guests?.length ? icon("people") : "", x.e.rrule ? icon("loop") : ""));
  const today = ymd(new Date());
  let view;
  if (K.mode === "month") {
    const pick = K.pick && ymd(K.pick);
    view = h("div", { class: "calbox" }, h("div", { class: "month", role: "grid" }, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((x) => h("div", { class: "dow" }, x)),
      Array.from({ length: days }, (_, i) => { const day = addDays(from, i), k = ymd(day), xs = by.get(k) || []; const cell = h("div", { class: "cell" + (day.getMonth() !== at.getMonth() ? " out" : "") + (k === today ? " today" : "") + (k === pick ? " pick" : ""), onclick: () => { if (matchMedia("(max-width:760px)").matches) { K.pick = day; drawCalendar(true); } else eventForm({ day }); } },
        h("button", { type: "button", class: "num", "aria-label": day.toLocaleDateString("en-GB", { day: "numeric", month: "long" }) + (xs.length ? `, ${plural(xs.length, "event", "events")}` : "") }, day.getDate()), h("div", { class: "evs" }, xs.slice(0, xs.length > 3 ? 2 : 3).map((x) => pill(x, day)), xs.length > 3 ? h("button", { type: "button", class: "ev more", onclick: (e) => { e.stopPropagation(); K.at = day; K.mode = "agenda"; drawCalendar(); } }, `${xs.length - 2} more`) : ""), h("div", { class: "dots" }, xs.slice(0, 4).map((x) => h("i", { style: { "--c": x.e.color } }))));
        dropTarget(cell, "text/task", ([id, t]) => setDue(id, t, k)); return cell; })),
      h("div", { class: "picked" }, h("h2", {}, (K.pick || new Date()).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }).replace(/^./, (c) => c.toUpperCase())), list(K.pick || new Date()).length ? list(K.pick || new Date()) : h("p", { class: "hint" }, "Nothing planned.")));
  } else if (K.mode === "week") {
    const ds = Array.from({ length: 7 }, (_, i) => addDays(from, i)), H = 46;
    const grid = h("div", { class: "week" }, h("div", { class: "whead" }, h("span"), ds.map((x) => h("div", { class: ymd(x) === today ? "today" : "" }, h("b", {}, x.getDate()), cap(x.toLocaleDateString("en-GB", { weekday: "short" })).slice(0, 3), (by.get(ymd(x)) || []).filter((y) => y.e.allday).map((y) => pill(y))))),
      h("div", { class: "wbody", style: { height: H * 24 + "px" } }, h("div", { class: "hours" }, Array.from({ length: 24 }, (_, i) => h("span", { style: { top: i * H + "px" } }, i ? pad2(i) + ":00" : ""))),
        ds.map((day) => { const xs = (by.get(ymd(day)) || []).filter((x) => !x.e.allday), t0 = secs(day), lanes = []; const put = xs.map((x) => { const a = Math.max(0, (x.start - t0) / 3600), z = Math.min(24, Math.max(a + .5, (x.finish - t0) / 3600)); let n = lanes.findIndex((end) => end <= a); if (n < 0) { n = lanes.length; lanes.push(z); } else lanes[n] = z; return { x, a, z, n }; });
          return h("div", { class: "wday" + (ymd(day) === today ? " today" : ""), onclick: (e) => { const at2 = Math.floor((e.clientY - e.currentTarget.getBoundingClientRect().top) / H * 2) / 2; eventForm({ start: t0 + at2 * 3600 }); } }, put.map(({ x, a, z, n }) => { const p = pill(x, day); p.classList.add("abs"); Object.assign(p.style, { top: a * H + "px", height: (z - a) * H - 2 + "px", left: n / lanes.length * 100 + "%", width: 100 / lanes.length + "%" }); return p; }),
            ymd(day) === today ? h("i", { class: "now", style: { top: (Date.now() / 1000 - t0) / 3600 * H + "px" } }) : ""); })));
    view = h("div", { class: "calbox" }, grid); requestAnimationFrame(() => { if (!quiet) view.scrollTop = H * 7; });
  } else {
    const some = Array.from({ length: days }, (_, i) => addDays(from, i)).filter((x) => by.has(ymd(x)));
    view = h("div", { class: "calbox" }, some.length ? some.map((x) => [h("h2", { class: ymd(x) === today ? "today" : "" }, ymd(x) === today ? "Today" : cap(x.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }))), list(x)]) : h("div", { class: "empty" }, h("h2", {}, "Nothing planned"), h("p", {}, "Create an event, or accept an invitation that arrives by mail."), btn("New event", () => eventForm({}), "primary", "plus")));
  }
  body.replaceChildren(view, tasksPanel(d.tasks));
  body.parentElement.append(h("button", { type: "button", class: "btn primary fab2", "aria-label": "New event", onclick: () => eventForm({ day: K.pick || undefined }) }, icon("plus"), "Event"));
  if (old) $(".calbox").scrollTop = old;
});
const calMenu = (at) => menu(at, [{ label: "Import calendar (.ics)", icon: "up", run: () => importFile("calendar", ".ics,text/calendar") }, { label: "Export calendar (.ics)", icon: "down", run: () => { location.href = "/api/export?what=calendar"; } }, "-", { label: "View in another app", icon: "phone", run: feedDialog }]);
function feedDialog() {
  const box = h("div"), url = () => `${location.origin}/cal/${B.feed}.ics`;
  const set = attempt(async (on) => { B.feed = (await api("feed", { on })).feed; draw(); });
  const draw = () => box.replaceChildren(...(B.feed ? [h("p", {}, "Paste this address into Google Calendar (Other calendars, From URL) or your phone. It is read only."), h("input", { readonly: true, value: url(), "aria-label": "Calendar address", onclick: (e) => e.target.select() }), h("p", { class: "hint", style: { "margin-top": ".5rem" } }, "Anyone with this address can see your events. If it gets out, make another: the old one stops working."),
    h("div", { class: "foot" }, btn("Turn off", () => set(false), "danger"), btn("Make another", () => set(true)), btn("Copy", () => copy(url(), "Address copied."), "primary", "copy"))] : [h("p", {}, "Makes a secret address to see this calendar in Google Calendar or on your phone."), h("div", { class: "foot" }, btn("Cancel", () => d.close()), btn("Create address", () => set(true), "primary"))]));
  const d = dialog(h("div", { class: "dlg" }, h("h2", {}, "View in another app"), box)); draw();
}
const REPEAT = [["", "Doesn't repeat"], ["FREQ=DAILY", "Every day"], ["FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "Working days"], ["FREQ=WEEKLY", "Every week"], ["FREQ=WEEKLY;INTERVAL=2", "Every two weeks"], ["FREQ=MONTHLY", "Every month"], ["FREQ=YEARLY", "Every year"]];
const REMIND = [[-1, "No reminder"], [0, "On time"], [10, "10 minutes before"], [30, "30 minutes before"], [60, "1 hour before"], [1440, "1 day before"]];
const ruleParts = (r) => { const until = (r.match(/UNTIL=(\d{4})(\d\d)(\d\d)/) || []).slice(1).join("-"); return { base: r.split(";").filter((x) => !x.startsWith("UNTIL=")).join(";"), until }; };
const ruleText = (r) => { const p = ruleParts(r); return (REPEAT.find((x) => x[0] === p.base) || [0, "Repeats"])[1] + (p.until ? ` until ${p.until.split("-").reverse().join("/")}` : ""); };
const STATUS = { ACCEPTED: "aceitou", TENTATIVE: "talvez", DECLINED: "recusou", "NEEDS-ACTION": "not answered" };
function eventCard(e, x) {
  const gone = attempt(async (only) => { if (!only && (e.rrule || e.guests.length) && !await ask("Delete the event?", (e.rrule ? "Deletes every day of this event. " : "") + (e.own && e.guests.length ? "The guests are told that it was cancelled." : ""), "Delete", true)) return; await api("event", { do: "delete", id: e.id, only }); d.close(); toast(only ? "That day was deleted." : "Event deleted."); drawCalendar(true); });
  const d = dialog(h("div", { class: "dlg" }, h("h2", {}, e.title), h("p", { class: "ln" }, icon("clock"), spanText(e, x)), e.rrule ? h("p", { class: "ln" }, icon("loop"), ruleText(e.rrule)) : "", e.place ? h("p", { class: "ln" }, icon("place"), h("span", {}, /^https?:/.test(e.place) ? links(e.place) : h("a", { href: "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(e.place), target: "_blank", rel: "noopener noreferrer" }, e.place))) : "",
    e.org ? h("p", { class: "ln" }, icon("people"), h("span", {}, "Organised by " + (e.own ? "you" : e.orgname || e.org))) : "", e.guests.length ? h("ul", { class: "guests" }, e.guests.map((g) => h("li", {}, stamp(g), h("span", {}, nameOf(g)), h("small", { class: g.status }, STATUS[g.status] || "")))) : "", e.notes ? h("p", { class: "txt" }, links(e.notes)) : "",
    h("div", { class: "foot" }, btn("Delete", (ev) => e.rrule ? menu(ev.currentTarget, [{ label: "Only this day", run: () => gone(x.start) }, { label: "Every day", danger: true, run: () => gone() }]) : gone(), "danger"), e.guests.length ? btn("Write to everyone", () => { d.close(); compose({ to: [...e.guests, ...(e.own ? [] : [{ name: e.orgname, addr: e.org }])].filter((g) => !B.addresses.includes(g.addr.toLowerCase())), subject: e.title }); }) : "", btn("Change", () => { d.close(); eventForm({ e }); }, "primary"))));
}
async function eventForm({ e, day, start, title = "", notes = "", guests = [] }) {
  if (!contacts) contacts = await api("people").catch(() => []);
  const now = new Date(), next = Math.ceil(now / 18e5) * 1800, own = !e || e.own;
  const s0 = e ? e.start : start || (day ? secs(day) + (ymd(day) === ymd(now) ? next - secs(dayOf(next)) : 9 * 3600) : next), f0 = e ? e.finish : s0 + 3600;
  const loc = (t) => { const x = new Date(t * 1000); return `${ymd(x)}T${pad2(x.getHours())}:${pad2(x.getMinutes())}`; }, utc = (t) => new Date(t * 1000).toISOString().slice(0, 10);
  const f = (id, p) => h("input", { id, ...p }), r0 = ruleParts(e?.rrule || "");
  const T = f("e-t", { value: e?.title || title, maxlength: 200, placeholder: "Meeting, appointment, birthday…", required: true }), all = h("input", { type: "checkbox", checked: !!e?.allday, onchange: () => flip() });
  const a = f("e-a", { type: "datetime-local", value: e?.allday ? utc(s0) + "T09:00" : loc(s0), required: true }), z = f("e-z", { type: "datetime-local", value: e?.allday ? utc(f0 - DAY) + "T10:00" : loc(f0), required: true });
  const flip = () => { for (const i of [a, z]) { const v = i.value; i.type = all.checked ? "date" : "datetime-local"; i.value = all.checked ? v.slice(0, 10) : (v.length === 10 ? v + (i === a ? "T09:00" : "T10:00") : v); } };
  let span = f0 - s0; a.addEventListener("change", () => { if (!a.value) return; if (all.checked) { if (z.value < a.value) z.value = a.value; } else z.value = loc(new Date(a.value) / 1000 + Math.max(0, span)); }); z.addEventListener("change", () => { if (!all.checked && z.value && a.value) span = (new Date(z.value) - new Date(a.value)) / 1000; });
  const rep = h("select", { id: "e-r", onchange: () => { uw.hidden = !rep.value; } }, REPEAT.concat(REPEAT.some((x) => x[0] === r0.base) ? [] : [[r0.base, "As it is now"]]).map(([v, l]) => h("option", { value: v, selected: v === r0.base }, l))), until = f("e-u", { type: "date", value: r0.until }), uw = h("div", { hidden: !r0.base }, h("label", { for: "e-u" }, "Until (optional)"), until);
  const place = f("e-p", { value: e?.place || "", maxlength: 300 }), rem = h("select", { id: "e-m" }, REMIND.map(([v, l]) => h("option", { value: v, selected: v === (e ? e.remind : B.settings.remind) }, l))), note = h("textarea", { id: "e-n", value: e?.notes || notes, maxlength: 5000 });
  const g = f("e-g", { value: (e?.guests || guests).map((p) => p.addr).join(", "), placeholder: "ana@example.com, sam@example.com", list: "e-gl", autocomplete: "off", inputmode: "email" }), dl = h("datalist", { id: "e-gl" });
  g.addEventListener("input", () => { const cut = g.value.lastIndexOf(",") + 1, pre = g.value.slice(0, cut) + (cut ? " " : ""); const q = fold(g.value.slice(cut).trim()); dl.replaceChildren(...(q ? contacts.filter((p) => p.addr && fold(p.name + p.addr).includes(q)).slice(0, 8).map((p) => h("option", { value: pre + p.addr }, p.name)) : [])); });
  let color = e?.color || COLORS[0]; const cs = h("div", { class: "colors", role: "group", "aria-label": "Colour" }, COLORS.map((c, i) => h("button", { type: "button", "aria-label": "Colour " + (i + 1), class: c === color ? "on" : "", style: { "--c": c }, onclick: (x) => { color = c; for (const b of cs.children) b.classList.toggle("on", b === x.target); } })));
  const save = h("button", { class: "btn primary" }, "Save");
  const d = dialog(h("form", { class: "dlg", onsubmit: attempt(async (ev) => { ev.preventDefault(); save.disabled = true; try {
    const st = all.checked ? utcDay(a.value) : new Date(a.value) / 1000, fi = all.checked ? utcDay(z.value) + DAY : new Date(z.value) / 1000;
    const list = g.value.split(/[,;\s]+/).filter(Boolean).map((x) => ({ addr: x, name: contacts.find((p) => p.addr?.toLowerCase() === x.toLowerCase())?.name || "" }));
    await api("event", { do: "save", id: e?.id, title: T.value, start: st, finish: fi, allday: all.checked, rrule: rep.value ? rep.value + (until.value ? `;UNTIL=${until.value.replace(/-/g, "")}` : "") : "", place: place.value, notes: note.value, remind: +rem.value, color, guests: list });
    d.close(); toast(own && list.length ? "Saved. The invitations go out by mail." : "Event saved."); if (S.view === "calendar") drawCalendar(true); } finally { save.disabled = false; } }) },
    h("h2", {}, e ? "Change event" : "New event"), own ? [h("label", { for: "e-t" }, "Title"), T, h("label", { class: "check" }, all, "All day"), h("div", { class: "two" }, h("div", {}, h("label", { for: "e-a" }, "Starts"), a), h("div", {}, h("label", { for: "e-z" }, "Ends"), z)), h("div", { class: "two" }, h("div", {}, h("label", { for: "e-r" }, "Repeat"), rep), uw), h("label", { for: "e-p" }, "Place or link"), place, h("label", { for: "e-g" }, "Invite"), g, dl, h("p", { class: "hint" }, "They get an invitation they can accept in Gmail, in Outlook or here. The answers show on the event.")] : h("p", { class: "hint" }, `${e.orgname || e.org} organises this one. Here you only change your reminder and the colour.`),
    h("label", { for: "e-m" }, "Remind"), rem, h("label", {}, "Colour"), cs, own ? [h("label", { for: "e-n" }, "Notes"), note] : "", h("div", { class: "foot" }, btn("Cancel", () => d.close()), save)));
  if (e?.allday) flip(); if (own) T.focus();
}
const REPLY = { ACCEPTED: "Accepted", TENTATIVE: "Answered maybe", DECLINED: "Declined", SAVED: "On the calendar", GONE: "Taken off the calendar" };
function inviteCard(m) {
  const v = m.invite; if (!v) return ""; const box = h("div", { class: "invite" }), d0 = dayOf(v.start, v.allday);
  const say = attempt(async (answer) => { v.answer = (await api("invite", { key: m.key, answer })).answer; v.changed = false; draw(); toast(answer === "SAVED" ? "Saved to the calendar." : v.answer === "GONE" ? "Taken off the calendar." : "Answer on its way."); });
  const draw = () => box.replaceChildren(h("div", { class: "leaf" }, h("small", {}, d0.toLocaleDateString("en-GB", { month: "short" }).replace(".", "")), h("b", {}, d0.getDate())), h("div", { class: "g" }, h("b", {}, v.method === "CANCEL" ? "Cancelled: " + v.title : v.method === "REPLY" ? v.title : v.title || "Event"), h("div", {}, spanText(v)), v.rrule ? h("div", { class: "hint" }, ruleText(v.rrule)) : "", v.place ? h("div", { class: "hint" }, links(v.place)) : "", v.n > 1 ? h("div", { class: "hint" }, `Has ${v.n} events`) : "",
    v.clash.length && v.method === "REQUEST" ? h("div", { class: "clash" }, "At the same time you have: " + v.clash.join(", ")) : "", v.changed ? h("div", { class: "clash" }, "This event changed since your answer.") : "",
    v.method === "REPLY" ? h("div", {}, v.guests.map((g) => `${nameOf(g)} ${STATUS[g.status] || ""}`).join(", ")) : h("div", { class: "acts" }, v.method === "CANCEL" ? (v.answer && v.answer !== "GONE" || v.changed ? btn("Take off the calendar", () => say("GONE"), "small") : "") : v.method === "REQUEST" ? [["ACCEPTED", "Accept"], ["TENTATIVE", "Maybe"], ["DECLINED", "Decline"]].map(([k, l]) => { const b = btn(l, () => say(k), "small" + (v.answer === k ? " primary" : ""), v.answer === k ? "check" : null); b.setAttribute("aria-pressed", v.answer === k); return b; }) : v.answer ? "" : btn("Save to the calendar", () => say("SAVED"), "small", "cal"),
      v.answer && v.answer !== "GONE" ? h("a", { class: "btn small", href: "#/calendar", onclick: () => { K.at = d0; K.pick = d0; } }, "See on the calendar") : ""), v.answer ? h("small", { class: "hint" }, REPLY[v.answer] || "") : ""));
  draw(); return box;
}

// ----- tasks -----
const setDue = attempt(async (id, title, due) => { await api("task", { do: "save", id, title, due }); drawCalendar(true); });
function tasksPanel(list) {
  const add = h("input", { placeholder: "New task", "aria-label": "New task", maxlength: 300 }), due = h("input", { type: "date", "aria-label": "Due" }), today = ymd(new Date());
  const change = attempt(async (d) => { await api("task", d); await reboot(); drawCalendar(true); });
  return h("aside", { class: "tasks", "aria-label": "Tasks" }, h("h2", {}, "Tasks"), h("form", { onsubmit: (e) => { e.preventDefault(); if (add.value.trim()) change({ do: "save", title: add.value, due: due.value }); } }, add, h("div", {}, due, h("button", { class: "btn small" }, "Add"))),
    list.length ? list.map((t) => h("div", { class: "task" + (t.done ? " done" : ""), draggable: "true", ondragstart: (e) => e.dataTransfer.setData("text/task", JSON.stringify([t.id, t.title])) }, h("input", { type: "checkbox", checked: !!t.done, "aria-label": "Done: " + t.title, onchange: (e) => change({ do: "done", id: t.id, value: e.target.checked }) }), h("div", { class: "g" }, h("span", {}, t.title), t.due ? h("small", { class: !t.done && t.due < today ? "late" : "" }, t.due === today ? "Today" : t.due.split("-").reverse().join("/") + (!t.done && t.due < today ? ", late" : "")) : ""),
      t.key ? ib("unread", "Open the message", () => go("#/all/" + encodeURIComponent(t.key))) : "", ib("more", "Task options", (e) => menu(e.currentTarget, [{ label: "Change", icon: "draft", run: () => taskForm(t) }, { label: "Delete", icon: "trash", danger: true, run: () => change({ do: "delete", id: t.id }) }])))) : h("p", { class: "hint" }, "Add one here, or make one from a message. Drag it to a day to give it a due date."));
}
function taskForm(t = {}) {
  const T = h("input", { id: "k-t", value: t.title || "", maxlength: 300, required: true }), D = h("input", { id: "k-d", type: "date", value: t.due || "" });
  const d = dialog(h("form", { class: "dlg", onsubmit: attempt(async (e) => { e.preventDefault(); await api("task", { do: "save", id: t.id, title: T.value, due: D.value, key: t.key }); d.close(); toast("Task saved.", S.view === "calendar" ? {} : { action: "See tasks", run: () => go("#/calendar") }); await reboot(); if (S.view === "calendar") drawCalendar(true); }) }, h("h2", {}, t.id ? "Change task" : "New task"), h("label", { for: "k-t" }, "What needs doing"), T, h("label", { for: "k-d" }, "Due (optional)"), D, h("div", { class: "foot" }, btn("Cancel", () => d.close()), h("button", { class: "btn primary" }, "Save"))));
  T.focus(); T.select();
}
function noteForm(m) {
  const t = h("textarea", { id: "n-t", value: m.note, maxlength: 5000 });
  const d = dialog(h("form", { class: "dlg", onsubmit: attempt(async (e) => { e.preventDefault(); m.note = (await api("note", { key: m.key, text: t.value })).note; d.close(); drawReader(true); }) }, h("h2", {}, "Note"), h("label", { for: "n-t" }, "Only you see it. It doesn't go out with replies."), t, h("div", { class: "foot" }, btn("Cancel", () => d.close()), h("button", { class: "btn primary" }, "Save")))); t.focus();
}
const extrasMenu = (at, m) => { const t = S.thread; return [{ label: "Tags", icon: "tag", run: () => tagMenu(at, [m.key], m.tags) }, { label: m.note ? "Edit the note" : "Write a note", icon: "note", run: () => noteForm(m) }, { label: "Create task", icon: "task", run: () => taskForm({ title: m.subject, key: m.key }) },
  { label: "Create event", icon: "cal", run: () => eventForm({ title: m.subject.replace(/^((re|fwd?|enc):\s*)+/i, ""), notes: m.text.slice(0, 1500), guests: m.folder === "sent" ? m.to.filter((p) => mailOk(p.addr)) : [m.from] }) },
  m.folder !== "sent" && { label: "Save to contacts", icon: "people", run: () => contactForm({ name: m.from.name, emails: [m.from.addr] }) }, m.folder === "sent" && { label: m.follow ? "Stop waiting for a reply" : "Tell me if they don't reply", icon: "bell", run: () => m.follow ? setFollow(m, 0) : menu(at, followItems((n) => setFollow(m, n))) },
  { label: t.muted ? "Tell me about this conversation again" : "Mute conversation", icon: t.muted ? "bell" : "mute", run: attempt(async () => { await api("act", { keys: [m.key], do: t.muted ? "unmute" : "mute" }); t.muted = !t.muted; toast(t.muted ? "Muted: replies go straight to the archive, already read." : "The conversation shows in the inbox again."); }) }, "-"]; };
const followItems = (run) => [{ title: "Tell me if nobody replies" }, ...[[1, "In a day"], [2, "In 2 days"], [3, "In 3 days"], [7, "In a week"], [14, "In 2 weeks"]].map(([n, l]) => ({ label: l, icon: "bell", run: () => run(n) }))];
const setFollow = attempt(async (m, days) => { await api("follow", { key: m.key, days }); toast(days ? "You'll be told if there is no reply." : "No longer waiting for a reply."); await reboot(); reopen(); });

// ----- contacts -----
const Q = { list: [], group: "", q: "", at: "" };
const drawContacts = attempt(async (quiet) => {
  if (!quiet || !Q.list.length) Q.list = await api("contacts"); if (S.view !== "contacts") return;
  document.body.classList.toggle("reading-now", !!Q.at);
  const groups = [...new Set(Q.list.flatMap((c) => c.groups))].sort((a, b) => a.localeCompare(b, "pt")), c = Q.list.find((x) => x.id === Q.at);
  const rowsC = h("div", { class: "rows" }), box = h("section", { class: "pane reader", "aria-label": "Contact" });
  const find = h("input", { type: "search", value: Q.q, placeholder: "Search contacts", "aria-label": "Search contacts", oninput: () => { Q.q = find.value; fill(); } });
  const label = (x) => x.name || x.emails[0] || "?", face = (x) => stamp({ name: label(x), addr: x.emails[0] || label(x) });
  const fill = async () => {
    if (Q.group === "?") { const p = (await api("people")).filter((x) => x.n < 1000 && x.addr); rowsC.replaceChildren(h("p", { class: "day" }, "People you exchange mail with"), ...p.map((x) => h("div", { class: "row plain" }, stamp(x), h("div", { class: "mid" }, h("span", { class: "who" }, nameOf(x)), h("div", { class: "snip" }, x.addr)), btn("Save", () => contactForm({ name: x.name, emails: [x.addr] }), "small", "plus")))); if (!p.length) rowsC.replaceChildren(h("div", { class: "empty" }, h("h2", {}, "No suggestions"))); return; }
    const q = fold(Q.q), hit = Q.list.filter((x) => (!Q.group || x.groups.includes(Q.group)) && (!q || fold([x.name, x.org, ...x.emails, ...x.phones].join(" ")).includes(q))); let letter = "";
    rowsC.replaceChildren(...hit.slice(0, 2000).flatMap((x) => { const l = fold(label(x))[0]?.toUpperCase() || "#", head = l !== letter ? [h("div", { class: "day" }, l)] : []; letter = l; return [...head, h("a", { class: "row" + (x.id === Q.at ? " on" : ""), href: "#/contacts/" + x.id }, face(x), h("div", { class: "mid" }, h("span", { class: "who" }, label(x)), h("div", { class: "snip" }, x.org || x.emails[0] || x.phones[0] || "")))]; }));
    if (!hit.length) rowsC.replaceChildren(h("div", { class: "empty" }, h("h2", {}, Q.list.length ? "Nobody found" : "You have no contacts yet"), h("p", {}, Q.list.length ? "" : "Create one, import from your phone or Google, or look at the suggestions."), Q.list.length ? "" : btn("Import contacts", () => importFile("contacts", ".vcf,.csv"), "primary", "up")));
  };
  const lookG = (g) => { Q.group = Q.group === g ? "" : g; drawContacts(true); };
  main.replaceChildren(h("div", { class: "panes contacts" + (c ? " reading" : "") }, h("section", { class: "pane list", "aria-label": "Contacts" }, h("div", { class: "lh" }, h("h1", {}, "Contacts", h("span", { class: "n" }, " " + (Q.list.length || ""))), btn("New", () => contactForm({}), "small", "plus"), ib("more", "More", (e) => menu(e.currentTarget, [Q.group && Q.group !== "?" && { label: `Write to ${Q.group}`, icon: "send", run: () => compose({ to: Q.list.filter((x) => x.groups.includes(Q.group) && x.emails.length).map((x) => ({ name: x.name, addr: x.emails[0] })), each: true }) }, { label: "Import (.vcf or .csv)", icon: "up", run: () => importFile("contacts", ".vcf,.csv") }, { label: "Export (.vcf)", icon: "down", run: () => { location.href = "/api/export?what=contacts"; } }]))), h("div", { class: "cfind" }, find),
    h("div", { class: "chips" }, h("button", { type: "button", class: "chip" + (Q.group === "?" ? " on" : ""), onclick: () => lookG("?") }, "Suggestions"), groups.map((g) => h("button", { type: "button", class: "chip" + (Q.group === g ? " on" : ""), onclick: () => lookG(g) }, g))), rowsC), box));
  await fill();
  if (!c) return box.replaceChildren(h("div", { class: "empty" }, icon("people"), h("h2", {}, "Choose a contact"), h("p", {}, "Here you see the details, messages and files of that person.")));
  const ln = (ic, a, b) => h("p", { class: "ln" }, icon(ic), a, b || "");
  const msgs = h("div", { class: "cmsgs" });
  box.replaceChildren(h("div", { class: "rh" }, ib("back", "Back to the list", () => go("#/contacts"), "back"), h("span", { class: "gap" }), ib("draft", "Change contact", () => contactForm(c)), ib("trash", "Delete contact", attempt(async () => { if (await ask(`Delete ${label(c)}?`, "This person's messages are not deleted.", "Delete", true)) { await api("contact", { do: "delete", ids: [c.id] }); contacts = null; go("#/contacts"); } }))),
    h("div", { class: "read card1" }, h("div", { class: "cface" }, face(c), h("div", {}, h("h1", {}, label(c)), c.org ? h("p", { class: "hint" }, c.org) : "")), h("div", { class: "reply" }, c.emails.length ? btn("Compose", () => compose({ to: [{ name: c.name, addr: c.emails[0] }] }), "primary", "draft") : "", btn("Plan event", () => eventForm({ guests: c.emails.slice(0, 1).map((addr) => ({ addr })) }), "", "cal"), c.emails.length ? h("a", { class: "btn", href: "#/files/person/" + encodeURIComponent(c.emails[0]) }, icon("files"), "Files") : ""),
      c.emails.map((x) => ln("at", h("button", { type: "button", class: "link", onclick: () => compose({ to: [{ name: c.name, addr: x }] }) }, x), ib("copy", "Copy " + x, () => copy(x, "Copied.")))), c.phones.map((x) => ln("phone", h("a", { href: "tel:" + x.replace(/[^\d+]/g, "") }, x), x.replace(/\D/g, "").length > 8 ? h("a", { class: "btn small", href: "https://wa.me/" + x.replace(/\D/g, "").replace(/^(8\d{8})$/, "258$1"), target: "_blank", rel: "noopener noreferrer" }, "WhatsApp") : "")),
      c.birthday ? ln("cal", "Birthday on " + new Date(2000, +c.birthday.slice(-5, -3) - 1, +c.birthday.slice(-2)).toLocaleDateString("en-GB", { day: "numeric", month: "long" })) : "", c.groups.length ? ln("people", c.groups.join(", ")) : "", c.notes ? h("p", { class: "txt" }, links(c.notes)) : "", msgs));
  if (c.emails.length) { const r = await api("list?" + new URLSearchParams({ q: "with:" + c.emails[0] })).catch(() => null); if (r?.items.length) msgs.replaceChildren(h("h2", {}, "Messages", h("a", { class: "btn small", href: "#/search/" + encodeURIComponent("with:" + c.emails[0]) }, "See all")), ...r.items.slice(0, 8).map((m) => h("a", { class: "cm", href: `#/all/${encodeURIComponent(m.key)}` }, h("span", {}, m.subject || "(no subject)"), h("time", {}, when(m.ts))))); }
});
function contactForm(c) {
  const f = (id, l, v, p = {}) => [h("label", { for: id }, l), h("input", { id, value: v || "", ...p })], g = (id) => $("#" + id).value;
  const d = dialog(h("form", { class: "dlg", onsubmit: attempt(async (e) => { e.preventDefault(); const cut = (id) => g(id).split(/[,;\n]+/).map((x) => x.trim()).filter(Boolean); const b = g("c-b");
    const r = await api("contact", { do: "save", id: c.id, name: g("c-n"), emails: cut("c-e"), phones: cut("c-p"), org: g("c-o"), birthday: b || (c.birthday?.startsWith("--") ? c.birthday : ""), groups: cut("c-g"), notes: g("c-x") }); contacts = null; d.close(); toast("Contact saved."); if (S.view === "contacts") { Q.list = []; Q.group = Q.group === "?" ? "?" : Q.group; Q.group === "?" ? drawContacts() : go("#/contacts/" + r.id); } }) },
    h("h2", {}, c.id ? "Change contact" : "New contact"), f("c-n", "Name", c.name, { maxlength: 100 }), f("c-e", "Email (separate several with commas)", (c.emails || []).join(", "), { inputmode: "email", autocapitalize: "none" }), f("c-p", "Phone", (c.phones || []).join(", "), { inputmode: "tel" }), h("div", { class: "two" }, h("div", {}, f("c-o", "Company or school", c.org, { maxlength: 100 })), h("div", {}, f("c-b", "Birthday", c.birthday?.startsWith("--") ? "" : c.birthday, { type: "date" }))), f("c-g", "Groups (separate with commas)", (c.groups || []).join(", "), { placeholder: "Clients, Suppliers" }), h("label", { for: "c-x" }, "Notes"), h("textarea", { id: "c-x", value: c.notes || "" }), h("div", { class: "foot" }, btn("Cancel", () => d.close()), h("button", { class: "btn primary" }, "Save")))); $("#c-n").focus();
}

// ----- newsletters -----
const drawNews = attempt(async () => {
  const list = await api("newsletters"); if (S.view !== "subscriptions") return;
  const { body } = pageFrame("Subscriptions", "");
  const stop = attempt(async (x) => { const r = await api("unsubscribe", { key: x.key }); if (r.done) toast(`Unsubscribed: ${x.name}.`); else if (r.url && await ask("Unsubscribe on their page?", `${new URL(r.url).hostname} asks you to confirm there. It opens in a new tab.`, "Open page")) open(r.url, "_blank", "noopener"); drawNews(); });
  const clear = attempt(async (x) => { if (!await ask(`Delete the ${x.n} messages from ${x.name}?`, "They go to the trash and stay there for 30 days.", "Delete", true)) return; const r = await api("sweep", { addr: x.addr }); toast(plural(r.n, "message in the trash.", "messages in the trash."), { action: "Undo", run: attempt(async () => { await api("act", { keys: r.undo.map((u) => u.key), do: "restore", value: r.undo }); drawNews(); }) }); await reboot(); drawNews(); });
  body.replaceChildren(h("p", { class: "hint" }, "Who sends you newsletters and advertising, from the most frequent to the least."), ...(list.length ? list.map((x) => h("div", { class: "news" }, stamp({ name: x.name, addr: x.addr }), h("div", { class: "g" }, h("a", { href: "#/search/" + encodeURIComponent("from:" + x.addr) }, x.name || x.addr), h("small", {}, `${plural(x.n, "message", "messages")}${x.unread ? `, ${x.unread} unread` : ""} · last ${when(x.ts)}`), x.off ? h("small", { class: x.ts > x.off + 3 * DAY ? "late" : "" }, x.ts > x.off + 3 * DAY ? "You unsubscribed, but it keeps writing. Block it." : "Unsubscribed on " + when(x.off)) : ""), h("div", { class: "acts" }, x.off && x.ts > x.off + 3 * DAY ? btn("Block", attempt(async () => { B.blocked = (await api("sender", { addr: x.addr, rule: "block" })).blocked; toast("Blocked."); }), "small danger") : x.off ? "" : btn("Unsubscribe", () => stop(x), "small"), btn("Delete all", () => clear(x), "small")))) : [h("div", { class: "empty" }, h("h2", {}, "No subscriptions"), h("p", {}, "When a newsletter or an advert arrives, you can cancel it here in one tap."))]));
});

// ----- import, push -----
const importFile = (what, accept, folder) => { const i = h("input", { type: "file", accept, hidden: true }); i.onchange = attempt(async () => { const f = i.files[0]; i.remove(); if (!f) return; const t = toast(`Uploading ${f.name}…`, { ms: 6e5 }); let up;
  try { up = await upload(f, (p) => { t.firstChild.textContent = `Uploading ${f.name}: ${Math.round(p * 100)}%`; }, { drive: 1 }); const r = await api("import", { id: up.id, what, folder }); t.remove();
    if (what === "contacts") { toast(`${plural(r.new, "new contact", "new contacts")}, ${r.same} already here.`); contacts = null; Q.list = []; if (S.view === "contacts") drawContacts(); } else if (what === "calendar") { toast(plural(r.n, "event saved.", "events saved.")); if (S.view === "calendar") drawCalendar(true); } else toast("Importing. You can go on using your mail.", { ms: 9000 }); } finally { t.remove(); } }); document.body.append(i); i.click(); };
const keepToken = async (t) => { const c = await caches.open("correio"); if (t) await c.put("/push-token", new Response(t)); else await c.delete("/push-token"); store.set("push", t || ""); };
async function pushOn() {
  if (!("PushManager" in window) || !("serviceWorker" in navigator)) throw new Error(/iphone|ipad/i.test(navigator.userAgent) ? "On an iPhone, first add this app to the home screen (Share, Add to Home Screen) and open it from there." : "This browser can't receive notifications while the app is closed.");
  if (await Notification.requestPermission() !== "granted") throw new Error("The browser blocked notifications from this site. Allow them in the browser's settings.");
  const { key } = await api("pushkey"), raw = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)), reg = await navigator.serviceWorker.ready;
  await (await reg.pushManager.getSubscription())?.unsubscribe();
  let s; try { s = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: raw }); } catch { throw new Error("The browser couldn't connect to its notification service. Check your internet connection and try again."); }
  await keepToken((await api("push", { do: "on", endpoint: s.endpoint })).token);
}
async function pushOff() { const t = store.get("push", ""); if (t) await api("push", { do: "off", token: t }).catch(() => {}); if ("caches" in window) await keepToken(""); try { await (await (await navigator.serviceWorker.getRegistration())?.pushManager?.getSubscription())?.unsubscribe(); } catch { /* already off */ } }

// ----- documents, opened as text -----
function readDoc(ref) {
  const box = h("div", { class: "paper" }, h("p", { class: "boot" }, "Opening…"));
  const table = (rows, first) => h("div", { class: "tw" }, h("table", {}, rows.map((r, i) => h("tr", {}, first && h("th", {}, i + 1), r.map((c) => h("td", { class: /^-?[\d .]+(,\d+)?%?$/.test(c) ? "num" : "" }, c))))));
  api("preview?ref=" + encodeURIComponent(ref)).then((d) => {
    if (d.kind === "sheet") { const show = (i) => { const s = d.sheets[i]; box.replaceChildren(d.sheets.length > 1 ? h("div", { class: "chips" }, d.sheets.map((x, n) => h("button", { type: "button", class: "chip" + (n === i ? " on" : ""), onclick: () => show(n) }, x.name))) : "", s?.rows.length ? table(s.rows, true) : h("p", { class: "hint" }, "Empty sheet."), s?.more ? h("p", { class: "hint" }, "Shows only the beginning. Download it to see everything.") : ""); }; show(0); }
    else box.replaceChildren(...(d.blocks.length ? d.blocks.map((b) => b.t === "table" ? table(b.rows) : h(b.t === "li" ? "p" : b.t, { class: b.t === "li" ? "li" : "" }, b.x)) : [h("p", { class: "hint" }, "The document has no text.")]));
  }).catch((e) => box.replaceChildren(h("p", { class: "boot" }, e.message + " You can download it.")));
  return box;
}
const READS = ["docx", "docm", "xlsx", "xlsm", "pptx", "odt", "ods", "odp", "eml", "zip"];
const extFull = (n) => n.includes(".") ? n.split(".").pop().toLowerCase() : "";

// ----- jump anywhere -----
async function palette() {
  if ($("dialog[open]")) return; if (!contacts) contacts = await api("people").catch(() => []);
  const cmds = [["Write message", "draft", () => compose()], ["New event", "cal", () => eventForm({})], ["New task", "task", () => taskForm()], ["New contact", "people", () => contactForm({})], ...SYS.map(([id, l, i]) => [l, i, () => go("#/" + id)]), ...APPS.map(([id, l, i]) => [l, i, () => go("#/" + id)]), ...(B.admin ? [["Accounts", "shield", () => go("#/accounts")], ["Create account", "plus", () => accountForm()]] : []), ["Security", "shield", () => settings("security")], ...B.folders.filter((f) => f.files !== 1).map((f) => [f.name, f.files ? "tag" : "folder", () => go("#/" + f.id)]), ["Settings", "gear", () => settings()], ["Rules", "tag", () => settings("rules")], ["Automatic reply", "plane", () => settings("away")], ["Addresses", "at", () => settings("addresses")], ["Notifications", "bell", () => settings("alerts")], ["Import and export", "box", () => settings("move")], [dark() ? "Light theme" : "Dark theme", "moon", () => saveSettings({ theme: dark() ? "light" : "dark" })]];
  let hits = [], at = 0; const list = h("div", { class: "plist" }), inp = h("input", { type: "search", placeholder: "Go to a folder, a person or an action", "aria-label": "Go to", autocomplete: "off", oninput: () => fill(), onkeydown: (e) => { const n = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (n) { e.preventDefault(); at = (at + n + hits.length) % hits.length; mark(); } if (e.key === "Enter") { e.preventDefault(); run(hits[at]); } } });
  const run = (x) => { if (!x) return; d.close(); x[2](); }, mark = () => [...list.children].forEach((b, i) => { b.classList.toggle("on", i === at); if (i === at) b.scrollIntoView({ block: "nearest" }); });
  const fill = () => { const q = fold(inp.value.trim()); at = 0; hits = cmds.filter((c) => !q || fold(c[0]).includes(q)).slice(0, 8); if (q) { hits.push(...contacts.filter((p) => p.addr && fold(p.name + " " + p.addr).includes(q)).slice(0, 5).map((p) => [`Write to ${nameOf(p)}`, "send", () => compose({ to: [{ name: p.name, addr: p.addr }] })]), [`Search for "${inp.value.trim()}" in your mail`, "search", () => go("#/search/" + encodeURIComponent(inp.value.trim()))]); } list.replaceChildren(...hits.map((x) => h("button", { type: "button", onclick: () => run(x) }, icon(x[1]), h("span", {}, x[0])))); mark(); };
  const d = dialog(h("div", { class: "pal" }, inp, list), "palette"); fill(); inp.focus();
}

// ----- settings pages -----
const moreTabs = (s, sw, draw) => ({
  security: ["Security", "shield", () => securityTab(draw)],
  addresses: ["Addresses", "at", () => { const n = h("input", { id: "a-n", placeholder: "shopping", maxlength: 32, autocapitalize: "none" }), w = h("input", { id: "a-w", placeholder: "What it's for", maxlength: 80 });
    const go2 = attempt(async (d) => { B.aliases = (await api("alias", d)).aliases; await reboot(); draw(); });
    return [h("h2", {}, "Addresses"), h("p", { class: "hint" }, `Create extra addresses that arrive in this same mailbox, for example one for each shop. If one starts getting spam, turn off just that one.`), h("div", { class: "rule" }, h("span", {}, h("b", {}, B.addresses[0])), h("small", { class: "hint" }, "Main")), B.aliases.map((a) => h("div", { class: "rule" }, h("span", {}, h("b", { class: a.active ? "" : "offd" }, a.addr), a.note ? h("small", { class: "hint" }, " " + a.note) : ""), ib("copy", "Copy " + a.addr, () => copy(a.addr, "Address copied.")), btn(a.active ? "Turn off" : "Turn on", () => go2({ do: "toggle", name: a.name }), "small"), ib("trash", "Delete " + a.addr, async () => { if (await ask(`Delete ${a.addr}?`, "Mail for this address stops arriving here. To just silence it, use Turn off.", "Delete", true)) go2({ do: "delete", name: a.name }); }))),
      h("h3", {}, "New address"), h("div", { class: "two" }, h("div", {}, h("label", { for: "a-n" }, `Name (before @${B.domain})`), n), h("div", {}, h("label", { for: "a-w" }, "Note"), w)), h("p", { class: "btns" }, btn("Create", () => go2({ do: "create", name: n.value, note: w.value }), "primary"), btn("Create a random one", () => go2({ do: "create", random: true, note: w.value }))), h("p", { class: "hint" }, "For these to work, Cloudflare has to deliver every address of the domain (the catch-all rule) to the same Worker.")]; }],
  away: ["Away", "plane", () => { const v = s().vacation, on = h("input", { type: "checkbox", checked: v.on }), sub = h("input", { id: "v-s", value: v.subject, placeholder: "I'm away" }), t = h("textarea", { id: "v-t", value: v.text, placeholder: "Thank you for your message. I'm back on 5 January and will reply then." }), a = h("input", { id: "v-a", type: "date", value: v.from }), z = h("input", { id: "v-z", type: "date", value: v.until });
    return [h("h2", {}, "Automatic reply"), h("label", { class: "check" }, on, "Reply by itself to whoever writes to me"), h("label", { for: "v-s" }, "Subject"), sub, h("label", { for: "v-t" }, "Message"), t, h("div", { class: "two" }, h("div", {}, h("label", { for: "v-a" }, "From (optional)"), a), h("div", {}, h("label", { for: "v-z" }, "Until (optional)"), z)), h("p", { class: "btns" }, btn("Save", async () => { if (await saveSettings({ vacation: { on: on.checked, subject: sub.value, text: t.value, from: a.value, until: z.value } })) toast(on.checked ? "Automatic reply is on." : "Saved."); }, "primary")), h("p", { class: "hint" }, "Each person gets at most one reply in four days. Spam, newsletters and unverified senders never get one.")]; }],
  alerts: ["Notifications", "bell", () => { const has = !!store.get("push", ""), q = s().quiet, [a, z] = q ? q.split("-") : ["22", "7"], hrs = (id, v, f) => h("select", { id, onchange: f }, Array.from({ length: 24 }, (_, i) => h("option", { value: i, selected: i === +v }, pad2(i) + ":00")));
    const save = () => saveSettings({ quiet: qon.checked ? `${$("#q-a").value}-${$("#q-z").value}` : "" }), qon = h("input", { type: "checkbox", checked: !!q, onchange: save });
    return [h("h2", {}, "Notifications"), h("label", { class: "check" }, h("input", { type: "checkbox", checked: has, onchange: async (e) => { const b = e.target; b.disabled = true; try { if (b.checked) { await pushOn(); await saveSettings({ notify: true }); toast("On for this device."); } else { await pushOff(); toast("Off for this device."); } } catch (x) { toast(x.message, { err: true, ms: 9000 }); } draw(); } }), "Notify on this device, even with the app closed"), h("p", { class: "hint in" }, "New mail, calendar reminders and messages without a reply. Turn it on for each phone and computer you use."), has ? h("p", { class: "btns in" }, btn("Try it", attempt(async () => { const r = await api("push", { do: "test" }); toast(r.quiet ? "It's within quiet hours: nothing will show." : "Close the app: the notification arrives in seconds."); }), "small", "bell")) : "",
      sw("notify", "Also notify while the app is open in another tab", "", async (on) => !on || (window.Notification && await Notification.requestPermission() === "granted") || (toast("The browser blocked notifications from this site.", { err: true }), false)), sw("sound", "Play a sound"), h("label", { for: "w-w" }, "Notify about"), h("select", { id: "w-w", onchange: (e) => saveSettings({ who: e.target.value }) }, [["all", "Everybody"], ["known", "Only my contacts"]].map(([v, l]) => h("option", { value: v, selected: s().who === v }, l))),
      h("h3", {}, "Quiet hours"), h("label", { class: "check" }, qon, "Don't notify during the night"), h("div", { class: "two" }, h("div", {}, h("label", { for: "q-a" }, "From"), hrs("q-a", a, save)), h("div", {}, h("label", { for: "q-z" }, "Until"), hrs("q-z", z, save))), h("label", { for: "w-r" }, "Usual reminder for events"), h("select", { id: "w-r", onchange: (e) => saveSettings({ remind: +e.target.value }) }, REMIND.map(([v, l]) => h("option", { value: v, selected: s().remind === v }, l)))]; }],
  move: ["Import", "box", () => { const fo = h("select", { id: "m-f" }, h("option", { value: "auto" }, "The same folders, when the file names them"), ["inbox", "archive", "sent"].map((id) => h("option", { value: id }, folderName(id))), B.folders.filter((f) => !f.files).map((f) => h("option", { value: f.id }, f.name))), ex = h("select", { id: "m-x" }, ["inbox", "archive", "sent", "spam", "trash"].map((id) => h("option", { value: id }, folderName(id))), B.folders.filter((f) => !f.files).map((f) => h("option", { value: f.id }, f.name)));
    return [h("h2", {}, "Import and export"), h("h3", {}, "Bring mail in"), h("p", { class: "hint" }, "From Thunderbird, Gmail (Google Takeout) or another program: .mbox or .eml files, or a .zip of them, up to 90 MB each. Messages already here are not repeated."), h("label", { for: "m-f" }, "Save in"), fo, h("p", { class: "btns" }, btn("Choose file", () => importFile("mail", ".mbox,.mbx,.eml,.zip", fo.value), "primary", "up")),
      h("h3", {}, "Take a copy with you"), h("p", { class: "hint" }, "Everything in a .zip: messages, files, contacts and calendar. You can import the messages here again."), h("p", { class: "btns" }, h("a", { class: "btn", href: "/api/export?what=zip" }, icon("down"), "Download everything")), h("label", { for: "m-x" }, "Or one folder as .mbox, to open in Thunderbird"), ex, h("p", { class: "btns" }, btn("Download folder", () => { location.href = "/api/export?what=mbox&f=" + encodeURIComponent(ex.value); }, "", "down"))]; }],
});

// ----- signing in: recovery address and authenticator -----
const pwField = (id, label = "Your password") => [h("label", { for: id }, label), h("input", { id, type: "password", autocomplete: "current-password", required: true })];
const codeField = (id, label) => [h("label", { for: id }, label), h("input", { id, inputmode: "numeric", autocomplete: "one-time-code", maxlength: 12, required: true, class: "codein" })];
// a small form in a dialog: the fields, then what to do with them; it closes when that works
function sheetForm(title, text, fields, yes, run) {
  const go = h("button", { class: "btn primary" }, yes), bad = h("p", { class: "err", role: "alert", hidden: true });
  const d = dialog(h("form", { class: "dlg", onsubmit: async (e) => { e.preventDefault(); go.disabled = true; bad.hidden = true; try { await run(d); d.close(); } catch (x) { bad.textContent = x.message; bad.hidden = false; } finally { go.disabled = false; } } }, h("h2", {}, title), text && h("p", {}, text), fields, bad, h("div", { class: "foot" }, btn("Cancel", () => d.close()), go)));
  d.querySelector("input:not([type=checkbox])")?.focus(); return d;
}
function showCodes(codes) {
  const text = codes.join("\n"), url = URL.createObjectURL(new Blob([`Mail backup codes for ${B.user}@${B.domain}\nEach one works once.\n\n${text}\n`], { type: "text/plain" }));
  const d = dialog(h("div", { class: "dlg" }, h("h2", {}, "Keep these backup codes"), h("p", {}, "If you lose your phone, each one lets you in once. They won't be shown again."), h("pre", { class: "codes" }, text), h("div", { class: "foot" }, btn("Copy", () => copy(text, "Codes copied."), "", "copy"), h("a", { class: "btn", href: url, download: "backup-codes.txt" }, icon("down"), "Download"), btn("I've saved them", () => d.close(), "primary"))));
  d.addEventListener("close", () => URL.revokeObjectURL(url));
}
function securityTab(draw) {
  const x = B.security, set = (r) => { B.security = { ...B.security, ...r }; draw(); };
  const start = () => sheetForm("Turn on the authenticator", "You need an app such as Google Authenticator on your phone.", pwField("y-p"), "Continue", async () => {
    const r = await api("security", { do: "totp-start", password: $("#y-p").value });
    setTimeout(() => sheetForm("Add this account to the app", "Scan the code with the app and type the 6 digits it shows.", [r.qr ? h("img", { src: r.qr, class: "qr", alt: "QR code for the authenticator" }) : "", h("p", { class: "btns" }, h("a", { class: "btn small", href: r.url }, icon("phone"), "Open in this phone's app")), h("p", { class: "hint" }, "Or type this key by hand: ", h("b", { class: "key" }, r.secret)), codeField("y-c", "Code")], "Turn on", async () => {
      const { codes, ...now } = await api("security", { do: "totp-on", code: $("#y-c").value }); set(now); setTimeout(() => showCodes(codes)); }));
  });
  const stop = () => sheetForm("Turn off the authenticator", "The password alone will be enough to sign in.", [pwField("y-p"), codeField("y-c", "Code from the app, or a backup code")], "Turn off", async () => { set(await api("security", { do: "totp-off", password: $("#y-p").value, code: $("#y-c").value })); toast("Authenticator is off."); });
  const again = () => sheetForm("Make new codes", "The old ones stop working.", pwField("y-p"), "Create", async () => { const { codes, ...now } = await api("security", { do: "codes", password: $("#y-p").value }); set(now); setTimeout(() => showCodes(codes)); });
  const mail = () => sheetForm("Recovery email", "It must be an address outside this mail server. We send it a code to confirm.", [h("label", { for: "y-m" }, "Email"), h("input", { id: "y-m", type: "email", value: x.recovery, required: true, placeholder: "name@example.com", autocapitalize: "none" }), pwField("y-p")], "Send code", async () => {
    const r = await api("security", { do: "recovery", addr: $("#y-m").value, password: $("#y-p").value });
    setTimeout(() => sheetForm("Type the code", `We sent a code to ${r.sent}. Check spam too.`, codeField("y-c", "Code"), "Confirm", async () => { set(await api("security", { do: "recovery-ok", code: $("#y-c").value })); toast("Recovery email confirmed."); })); });
  const drop = () => sheetForm("Remove the recovery email", "If you lose your password, only the administrator can help you.", pwField("y-p"), "Remove", async () => { set(await api("security", { do: "recovery", addr: "", password: $("#y-p").value })); });
  return [h("h2", {}, "Security"), h("h3", {}, "Recovery email"), h("p", { class: "hint" }, "If you lose your password, a code goes there so you can choose another."),
    x.recovery ? h("p", { class: "ln" }, icon(x.recoveryOk ? "check" : "at"), h("span", {}, x.recovery, x.recoveryOk ? "" : h("small", { class: "late" }, " not confirmed"))) : "", h("p", { class: "btns" }, btn(!x.recovery ? "Choose email" : x.recoveryOk ? "Change" : "Confirm", mail, x.recoveryOk ? "" : "primary"), x.recovery && btn("Remove", drop)),
    h("h3", {}, "Authenticator"), h("p", { class: "hint" }, "Besides the password, it asks for a code from your phone when you sign in. It's optional."), h("p", { class: "ln" }, icon("shield"), x.totp ? "On" : "Off", x.totp ? h("small", { class: x.backup < 3 ? "late" : "hint" }, `${plural(x.backup, "backup code", "backup codes")} left`) : ""),
    h("p", { class: "btns" }, x.totp ? [btn("Turn off", stop), btn("Make new backup codes", again)] : btn("Turn on", start, "primary")), B.admin ? "" : h("p", { class: "hint" }, "Without your phone and without codes, ask the administrator to turn it off.")];
}

// ----- the administrator's page: everyone's accounts -----
// managing accounts asks for the administrator's password once every ten minutes
async function manage(d) {
  try { return await api("admin", d); } catch (e) {
    if (e.need !== "password") throw e;
    return new Promise((ok, no) => { let done = false; const f = sheetForm("Confirm it's you", "To manage accounts, type your password.", pwField("z-p"), "Continue", async () => { await api("admin", { do: "unlock", password: $("#z-p").value }); done = true; api("admin", d).then(ok, no); }); f.addEventListener("close", () => { if (!done) no(Object.assign(new Error("Nothing was changed."), {})); }); });
  }
}
function showPassword(r, title) {
  const text = `Address: ${r.user}@${B.domain}\nPassword: ${r.password}\nSign in at: ${location.origin}`;
  const d = dialog(h("div", { class: "dlg" }, h("h2", {}, title), h("p", {}, "Hand this to the person. The password won't be shown here again."), h("pre", { class: "codes" }, text), h("div", { class: "foot" }, btn("Copy", () => copy(text, "Copied."), "", "copy"), btn("I've saved them", () => d.close(), "primary"))));
}
function accountForm() {
  const own = h("input", { type: "checkbox", onchange: () => { pw.hidden = !own.checked; $("#z-w").required = own.checked; } }), pw = h("div", { hidden: true }, h("label", { for: "z-w" }, "Password (8 characters or more)"), h("input", { id: "z-w", type: "text", minlength: 8, maxlength: 200, autocomplete: "off", autocapitalize: "none", spellcheck: "false" }));
  sheetForm("Create account", "", [h("label", { for: "z-u" }, `Name (before @${B.domain})`), h("input", { id: "z-u", required: true, maxlength: 32, autocapitalize: "none", spellcheck: "false", placeholder: "sam" }), h("label", { for: "z-n" }, "Person's name"), h("input", { id: "z-n", maxlength: 80 }), h("label", { for: "z-r" }, "Recovery email (optional)"), h("input", { id: "z-r", type: "email", placeholder: "sam@example.com" }), h("p", { class: "hint" }, "The person confirms it later, in Settings, Security."),
    h("label", { class: "check" }, own, "Choose the password myself"), pw, h("p", { class: "hint" }, "Otherwise we make one. Either way, the person picks their own when they first sign in.")], "Create account", async () => {
    const r = await manage({ do: "create", user: $("#z-u").value, name: $("#z-n").value, recovery: $("#z-r").value, password: own.checked ? $("#z-w").value : "", must: true }); setTimeout(() => { showPassword(r, "Account created"); if (S.view === "accounts") drawAccounts(r); }); });
}
let accountsDraw = 0;
const drawAccounts = attempt(async (got) => {
  const my = ++accountsDraw, r = got?.accounts ? got : await api("accounts"); if (my !== accountsDraw || S.view !== "accounts") return;
  const { body } = pageFrame("Accounts", [btn("Create account", accountForm, "small primary", "plus")], "accounts");
  const run = (d, said) => attempt(async () => { const x = await manage(d); if (x.password) showPassword(x, "New password"); else if (said) toast(said); drawAccounts(x); })();
  const sure = async (title, text, yes, d, said) => { if (await ask(title, text, yes, true)) run(d, said); };
  const more = (a) => (e) => { const u = a.user, me = u === B.user; menu(e.currentTarget, [
    !me && { label: "Give a new password", icon: "shield", run: () => sure(`New password for ${u}?`, "The current one stops working and open sessions end. The person chooses another when signing in.", "Make a new one", { do: "reset", user: u }) },
    a.totp && { label: "Turn off the authenticator", icon: "phone", run: () => sure(`Turn off ${u}'s authenticator?`, "Do this if the person lost their phone and you are sure it's really them asking.", "Turn off", { do: "no2fa", user: u }, "Authenticator is off.") },
    { label: "End open sessions", icon: "out", run: () => run({ do: "signout", user: u }, me ? "The other devices were signed out." : "Sessions ended.") },
    { label: "Test whether it receives mail", icon: "send", run: () => run({ do: "test", user: u }, "Test message on its way. The result shows here.") },
    !me && { label: a.admin ? "Remove as administrator" : "Make administrator", icon: "people", run: () => a.admin ? run({ do: "unadmin", user: u }, "No longer an administrator.") : sure(`Make ${u} an administrator?`, "They will be able to create, turn off and delete accounts, including yours.", "Make administrator", { do: "admin", user: u }, "Now an administrator.") },
    !me && "-", !me && (a.off ? { label: "Turn account on", icon: "check", run: () => run({ do: "on", user: u }, "Account is on.") } : { label: "Turn account off", icon: "mute", run: () => sure(`Turn off the account ${u}?`, "The person can no longer sign in. Mail keeps arriving and nothing is deleted.", "Turn off", { do: "off", user: u }, "Account is off.") }),
    !me && { label: "Delete account", icon: "trash", danger: true, run: () => sheetForm(`Delete the account ${u}?`, "Deletes its contacts, calendar and saved files. The messages are set aside in a folder on the server. The address stops receiving. To only stop them signing in, use Turn account off.", [h("label", { for: "z-d" }, `Type ${u} to confirm`), h("input", { id: "z-d", required: true, autocapitalize: "none", autocomplete: "off" })], "Delete account", async () => { const x = await manage({ do: "delete", user: u, confirm: $("#z-d").value }); toast("Account deleted."); drawAccounts(x); }) }]); };
  body.replaceChildren(h("p", { class: "hint" }, `Who has mail at @${B.domain}. A new address only receives outside mail if Cloudflare delivers it to the Worker: with the catch-all rule it works at once, without it add a rule for that address.`), ...r.accounts.map((a) => h("div", { class: "news acc" + (a.off ? " isoff" : "") }, stamp({ name: a.name || a.user, addr: a.addr }), h("div", { class: "g" }, h("b", {}, a.name || a.user, a.user === B.user ? h("small", { class: "inl" }, " (you)") : ""), h("small", {}, a.addr), h("small", {}, `${plural(a.n, "message", "messages")}, ${bytes(a.size)} · ${a.last ? "signed in " + when(a.last) : "no sign-ins recorded"}`),
    h("div", { class: "tgs" }, a.off && h("span", { class: "tg", style: { "--c": "#b3372b" } }, "Off"), a.admin && h("span", { class: "tg", style: { "--c": "#2456d6" } }, "Administrator"), a.must && h("span", { class: "tg", style: { "--c": "#9a5a00" } }, "Has to choose a password"), a.totp && h("span", { class: "tg", style: { "--c": "#157a55" } }, "Authenticator"), a.recoveryOk ? h("span", { class: "tg", style: { "--c": "#157a55" }, title: a.recovery }, "Has recovery") : h("span", { class: "tg", style: { "--c": "#59617c" } }, a.recovery ? "Recovery not confirmed" : "No recovery"), a.got ? h("span", { class: "tg", style: { "--c": "#157a55" } }, "Receives mail") : h("span", { class: "tg", style: { "--c": "#59617c" } }, "Receiving not tested"))),
    ib("more", "Options for account " + a.user, more(a)))));
});
