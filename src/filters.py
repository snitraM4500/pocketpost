

# ---------- filters: one engine for searching, saved searches and rules for new mail ----------
#
# A filter is {"match": "all" | "any" | "none", "rules": [...]}. Each rule is a condition, {"f": field, "op": ..., "v": ...},
# or another filter. The page, the words typed in the search box and the rules for new mail all become this, and this becomes SQL.

TEXT_FIELDS = ("from", "to", "with", "subject", "text", "file")
YES_NO = ("read", "star", "replied", "known", "news", "code", "me")
KINDS = ("image", "pdf", "doc", "sheet", "slides", "media", "zip", "other")
UNITS = {"d": 1, "w": 7, "m": 30, "y": 365}
MAX_CONDITIONS, MAX_DEPTH = 60, 4
DAY = re.compile(r"\d{4}-\d\d-\d\d")


def whole(x, low, high):
    try:
        return min(high, max(low, int(float(x))))
    except (TypeError, ValueError, OverflowError):
        return None


def day_start(text, shift=0):
    try:
        d = time.strptime(str(text), "%Y-%m-%d")
        return time.mktime((d.tm_year, d.tm_mon, d.tm_mday + shift, 0, 0, 0, 0, 0, -1))
    except (ValueError, OverflowError):
        return None


def clean_condition(c):
    """The condition with only what it needs, or None when it says nothing yet."""
    f, op, v = str(c.get("f")), str(c.get("op")), c.get("v")
    if f in TEXT_FIELDS:
        v = [re.sub(r"\s+", " ", str(x)).strip()[:200] for x in (v if isinstance(v, list) else [v]) if x is not None]
        v = list(dict.fromkeys(x for x in v if x))[:30]
        return {"f": f, "op": op if op in ("has", "not", "all", "is", "isnt", "starts", "ends") else "has", "v": v} if v else None
    if f == "files":
        v = [k for k in KINDS if k in v] if isinstance(v, list) else []
        return {"f": f, "op": op, "v": v if op == "kind" else []} if op in ("any", "none") or op == "kind" and v else None
    if f in ("folder", "tag"):
        v = [str(x)[:40] for x in v if x][:60] if isinstance(v, list) else []
        return {"f": f, "op": "not" if op == "not" else "in", "v": v} if v else None
    if f in YES_NO:
        return {"f": f, "op": "is", "v": bool(v)}
    if f == "size":
        try:
            n = round(float(v), 2)
        except (TypeError, ValueError):
            return None
        return {"f": f, "op": "under" if op == "under" else "over", "v": n} if 0 < n < 1e5 else None
    if f == "weekday":
        v = sorted({x for x in v if x in range(7)}) if isinstance(v, list) else []
        return {"f": f, "op": "in", "v": v} if v else None
    if f == "hour":
        v = [whole(x, 0, 24) for x in v] if isinstance(v, list) and len(v) == 2 else [None]
        return {"f": f, "op": "between", "v": v} if None not in v and v[0] != v[1] else None
    if f == "date":
        if op in ("last", "older") and isinstance(v, list) and len(v) == 2 and v[1] in UNITS and whole(v[0], 1, 999):
            return {"f": f, "op": op, "v": [whole(v[0], 1, 999), v[1]]}
        if op == "this" and v in ("day", "yesterday", "week", "month", "year"):
            return {"f": f, "op": op, "v": v}
        if op in ("on", "before", "since") and DAY.fullmatch(str(v)) and day_start(v) is not None:
            return {"f": f, "op": op, "v": v}
        if op == "between" and isinstance(v, list) and len(v) == 2 and all(DAY.fullmatch(str(x)) and day_start(x) is not None for x in v):
            return {"f": f, "op": op, "v": sorted(v)}
    return None


def clean_filter(d, depth=1, left=None):
    left = [MAX_CONDITIONS] if left is None else left
    out = []
    for r in d.get("rules", []) if isinstance(d, dict) and isinstance(d.get("rules"), list) else []:
        if not isinstance(r, dict) or left[0] <= 0:
            continue
        if "rules" in r:
            r = clean_filter(r, depth + 1, left) if depth < MAX_DEPTH else None
            r = r if r and r["rules"] else None
        else:
            r = clean_condition(r)
            left[0] -= 1
        if r:
            out.append(r)
    match = d.get("match") if isinstance(d, dict) else ""
    return {"match": match if match in ("all", "any", "none") else "all", "rules": out}


def names_field(d, field):
    return d["match"] != "none" and any(names_field(r, field) if "rules" in r else r["f"] == field and r["op"] == "in" for r in d["rules"])


@lru_cache(maxsize=4096)
def fold_people(rcpt):
    """The people of a message for searching: "name address", each between marks so a whole address can be asked for."""
    return "".join(f"\x1f{fold(p['name'])} \x1e{fold(p['addr'])}\x1f" for p in json.loads(rcpt or "[]"))


def period(op, v):
    """(from, until) in seconds; either may be None."""
    now = time.localtime()
    today = lambda shift=0: time.mktime((now.tm_year, now.tm_mon, now.tm_mday + shift, 0, 0, 0, 0, 0, -1))
    if op == "last":            # whole days, today included: the last 7 days are today and the 6 before
        return today(1 - v[0] * UNITS[v[1]]), None
    if op == "older":
        return None, today(1 - v[0] * UNITS[v[1]])
    if op == "this":
        return {"day": (today(), None), "yesterday": (today(-1), today()), "week": (today(-now.tm_wday), None),
                "month": (time.mktime((now.tm_year, now.tm_mon, 1, 0, 0, 0, 0, 0, -1)), None), "year": (time.mktime((now.tm_year, 1, 1, 0, 0, 0, 0, 0, -1)), None)}[v]
    if op == "between":
        return day_start(v[0]), day_start(v[1], 1)
    return {"on": (day_start(v), day_start(v, 1)), "before": (None, day_start(v)), "since": (day_start(v), None)}[op]


def escaped(word):
    return fold(word).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def text_sql(user, f, op, words):
    sender, people = "fold(fname)||' '||fold(faddr)", "people(rcpt)"
    col = {"from": sender, "to": people, "with": f"{sender}||' '||{people}", "subject": "fold(subject)", "text": "ftext", "file": "fold(name)"}[f]
    out, args = [], []

    def add(col, pattern):
        out.append(f"{col} LIKE ? ESCAPE '\\'")
        args.append(pattern)
    for w in words:
        e = escaped(w)
        exact, edge = op in ("is", "isnt"), {"starts": e + "%", "ends": "%" + e}.get(op)
        if f in ("from", "to", "with") and (exact or edge):
            domain = w.startswith("@") and not edge
            whole_ = "%" + e if domain else edge or e
            if f in ("from", "with"):
                add("fold(faddr)", whole_)
                if not domain:
                    add("fold(fname)", whole_)
            if f in ("to", "with"):
                add(people, {"starts": f"%\x1f{e}%", "ends": f"%{e}\x1f%"}.get(op, f"%{e}\x1f%" if domain else f"%\x1e{e}\x1f%"))
                if not domain:
                    add(people, {"starts": f"%\x1e{e}%", "ends": f"%{e} \x1e%"}.get(op, f"%\x1f{e} \x1e%"))
        elif f == "text":
            add("replace(ftext,char(10),' ')" if " " in w else "ftext", f"%{e}%")
        else:
            add(col, e if exact else edge or f"%{e}%")
    if f == "file":
        have = [f"EXISTS(SELECT 1 FROM files WHERE files.user=msgs.user AND files.key=msgs.key AND {c})" for c in out]
        out = have
    sql = "(" + (" AND " if op == "all" else " OR ").join(out) + ")"
    return f"NOT {sql}" if op in ("not", "isnt") else sql, args


def condition_sql(user, c):
    f, op, v = c["f"], c["op"], c["v"]
    if f in TEXT_FIELDS:
        return text_sql(user, f, op, v)
    if f == "files":
        if op != "kind":
            return ("natt>0" if op == "any" else "natt=0"), []
        return f"(natt>0 AND EXISTS(SELECT 1 FROM files WHERE files.user=msgs.user AND files.key=msgs.key AND kind IN ({marks(v)})))", v
    if f == "folder":
        return f"folder {'NOT ' if op == 'not' else ''}IN ({marks(v)})", v
    if f == "tag":              # a tag belongs to the whole conversation, as in the list
        return f"tid {'NOT ' if op == 'not' else ''}IN (SELECT m.tid FROM labels l JOIN msgs m ON m.user=l.user AND m.key=l.key WHERE l.user=? AND l.tag IN ({marks(v)}))", [user, *v]
    if f == "size":
        return ("size<?" if op == "under" else "size>?"), [v * 1_000_000]
    if f == "weekday":          # 0 is Monday here, 0 is Sunday for SQLite
        return f"strftime('%w',ts,'unixepoch','localtime') IN ({marks(v)})", [str((x + 1) % 7) for x in v]
    if f == "hour":
        a, b = v[0] % 24, v[1] % 24
        h = "CAST(strftime('%H',ts,'unixepoch','localtime') AS INTEGER)"
        return (f"({h}>=? AND {h}<?)" if a < b else f"({h}>=? OR {h}<?)"), [a, b or (24 if a < b else 0)]
    if f == "date":
        a, b = period(op, v)
        return "(" + " AND ".join(["ts>=?"] * (a is not None) + ["ts<?"] * (b is not None)) + ")", [x for x in (a, b) if x is not None]
    sql, args = {
        "read": ("seen=1", []), "star": ("star=1", []), "news": ("COALESCE(unsub,'')<>''", []), "code": ("code<>''", []),
        "replied": ("(replied=1 OR EXISTS(SELECT 1 FROM msgs s WHERE s.user=msgs.user AND s.tid=msgs.tid AND s.folder='sent' AND s.ts>msgs.ts))", []),
        "known": ("(LOWER(faddr) IN (SELECT addr FROM senders WHERE user=? AND rule='ok') OR LOWER(faddr) IN (SELECT LOWER(value) FROM contacts, json_each(contacts.data,'$.emails') WHERE contacts.user=?))", [user, user]),
        "me": ("(" + " OR ".join(["people(rcpt) LIKE ? ESCAPE '\\'"] * len(my_addresses(user))) + ")", [f"%\x1e{escaped(a)}\x1f%" for a in my_addresses(user)]) if f == "me" else ("", []),
    }[f]
    return sql if v else f"NOT {sql}", args


def cost(r):
    """Cheap questions first: SQLite stops at the first no, and these need no work per letter."""
    return 9 if "rules" in r else {"folder": 0, "read": 0, "star": 0, "files": 0, "date": 0, "size": 0, "text": 3, "with": 5, "to": 5}.get(r["f"], 2)


def filter_sql(user, d):
    parts, args = [], []
    for r in sorted(d["rules"], key=cost):
        s, a = filter_sql(user, r) if "rules" in r else condition_sql(user, r)
        parts.append(s)
        args += a
    if not parts:
        return "1", []
    sql = "(" + (" AND " if d["match"] == "all" else " OR ").join(parts) + ")"
    return f"NOT {sql}" if d["match"] == "none" else sql, args


# ---- what people type ----

OPERATORS = {"with": "with", "com": "with", "from": "from", "de": "from", "to": "to", "para": "to", "subject": "subject", "assunto": "subject",
             "file": "file", "filename": "file", "ficheiro": "file", "has": "has", "tem": "has", "is": "is", "in": "folder", "em": "folder", "tag": "tag", "etiqueta": "tag",
             "before": "before", "antes": "before", "after": "since", "depois": "since", "larger": "over", "maior": "over", "smaller": "under", "menor": "under",
             "newer": "last", "recente": "last", "older": "older", "antigo": "older"}
FOLDER_WORD = {"entrada": "inbox", "inbox": "inbox", "arquivo": "archive", "archive": "archive", "enviados": "sent", "sent": "sent",
               "spam": "spam", "lixo": "trash", "trash": "trash"}
KIND_WORD = {"image": "image", "picture": "image", "photo": "image", "imagem": "image", "foto": "image", "pdf": "pdf", "document": "doc", "doc": "doc", "documento": "doc",
             "spreadsheet": "sheet", "sheet": "sheet", "folha": "sheet", "presentation": "slides", "apresentacao": "slides", "video": "media", "audio": "media", "zip": "zip"}
IS_WORD = {"unread": ("read", False), "nao-lida": ("read", False), "read": ("read", True), "lida": ("read", True), "starred": ("star", True), "estrela": ("star", True),
           "replied": ("replied", True), "respondida": ("replied", True), "known": ("known", True), "conhecido": ("known", True), "newsletter": ("news", True), "boletim": ("news", True)}
WORD = re.compile(r'(-?)(?:(\w+):)?("[^"]*"|[^\s"]\S*)')


def typed_condition(user, op, val):
    """What "op:value" means, or None when it is just text with a colon in it."""
    v, what = fold(val), OPERATORS.get(fold(op))
    if what in TEXT_FIELDS:
        return {"f": what, "op": "has", "v": [val]}
    if what in ("has", "is"):
        if v in ("attachment", "anexo"):
            return {"f": "files", "op": "any", "v": []}
        if v in IS_WORD:
            return {"f": IS_WORD[v][0], "op": "is", "v": IS_WORD[v][1]}
        return {"f": "files", "op": "kind", "v": [KIND_WORD[v]]} if v in KIND_WORD else None
    if what in ("folder", "tag"):
        own = next((r["id"] for r in rows("SELECT id,name FROM folders WHERE user=? AND files=?", user, 2 if what == "tag" else 0) if fold(r["name"]) == v), None)
        found = own or (FOLDER_WORD.get(v) if what == "folder" else None)
        return {"f": what, "op": "in", "v": [found]} if found else None
    if what in ("before", "since"):
        d = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", v)
        return {"f": "date", "op": what, "v": f"{d[3]}-{int(d[2]):02}-{int(d[1]):02}" if d else v}
    if what in ("over", "under"):
        n = re.fullmatch(r"(\d+(?:[.,]\d+)?)(k|m|g)?b?", v)
        return {"f": "size", "op": what, "v": float(n[1].replace(",", ".")) * {"k": .001, "g": 1000}.get(n[2], 1)} if n else None
    if what in ("last", "older"):
        n = re.fullmatch(r"(\d+)([dwmysa]?)", v)              # s and a: semana, ano
        return {"f": "date", "op": what, "v": [int(n[1]), {"s": "w", "a": "y"}.get(n[2], n[2] or "d")]} if n else None
    return None


def typed_filter(user, q):
    """The words of the search box as a filter. OR between two of them means either; - before one means without it."""
    out, words, either = [], [], False
    for m in WORD.finditer(q[:300]):
        if m[0] in ("OR", "OU"):
            either = bool(out)
            continue
        c = clean_condition(typed_condition(user, m[2], m[3].strip('"')) or {}) if m[2] else None
        val = m[3].strip('"') if c or not m[2] else m[0][len(m[1]):].replace('"', "")
        c = c or clean_condition({"f": "text", "op": "has", "v": [val]})
        if not c:
            continue
        if m[1]:
            c = {**c, "op": "not"} if c["f"] in (*TEXT_FIELDS, "folder", "tag") else {**c, "op": "none"} if c["op"] == "any" else {**c, "v": not c["v"]} if c["f"] in YES_NO else {"match": "none", "rules": [c]}
        if either:
            last = out.pop()
            out.append({"match": "any", "rules": [*last["rules"], c]} if last.get("match") == "any" else {"match": "any", "rules": [last, c]})
        else:
            out.append(c)
        either = False
    plain = [c for c in out if c.get("f") == "text" and c["op"] == "has"]           # several plain words are one condition: all of them
    if len(plain) > 1:
        out = [{"f": "text", "op": "all", "v": list(dict.fromkeys(w for c in plain for w in c["v"]))}] + [c for c in out if c not in plain]
    return {"match": "all", "rules": out}


def asked_filter(user, q):
    """The search in the address: a filter made on the page, or typed words."""
    if q.startswith("{"):
        try:
            return clean_filter(json.loads(q[:8000]))
        except (ValueError, RecursionError):
            pass
    return typed_filter(user, q)


def search_where(user, d):
    """The filter over the mailbox. Spam and trash stay out unless it names a folder itself."""
    sql, args = filter_sql(user, d)
    return ([] if names_field(d, "folder") else ["folder NOT IN ('spam','trash')"]) + [sql], args


# ---- saved searches and rules for new mail ----

DO = ("move", "archive", "trash", "tag", "star", "read", "nospam", "quiet")


def saved_search(user, sid):
    return next((s for s in get_settings(user)["saved"] if s["id"] == sid), None)


def old_rules(old):
    """Version 2 kept rules as one word in one place. They stay where they were, so going back to it still works."""
    return [{"id": f"r{i}", "name": "", "on": True, "stop": False, "if": {"match": "all", "rules": [{"f": "text" if r["field"] == "any" else r["field"], "op": "has", "v": [r["text"]]}]},
             "then": [{"do": r["do"], "v": r["folder"] if r["do"] in ("move", "tag") else ""}]} for i, r in enumerate(old)]


def clean_saved(new):
    out = []
    for s in new[:40]:
        f = clean_filter(s.get("filter") if isinstance(s, dict) else {})
        if f["rules"] and line(s.get("name"), 60):
            out.append({"id": s["id"] if re.fullmatch(r"q-[0-9a-f]{10}", str(s.get("id"))) else "q-" + secrets.token_hex(5), "name": line(s["name"], 60),
                        "color": s["color"] if re.fullmatch(r"#[0-9a-f]{6}", str(s.get("color"))) else "#2456d6", "filter": f})
    return out


def clean_auto(user, new):
    out = []
    for r in new[:100]:
        if not isinstance(r, dict):
            continue
        f = clean_filter(r.get("if"))
        then = [{"do": a["do"], "v": str(a.get("v") or "")[:40] if a["do"] in ("move", "tag") else ""} for a in r.get("then") or [] if isinstance(a, dict) and a.get("do") in DO][:12]
        if not f["rules"]:
            raise Refuse(tr("Say which messages the rule is for."))
        if not then or any(a["do"] in ("move", "tag") and not a["v"] for a in then):
            raise Refuse(tr("Say what the rule should do."))
        out.append({"id": re.sub(r"[^0-9a-z-]", "", str(r.get("id") or ""))[:20] or "r-" + secrets.token_hex(4), "name": line(r.get("name"), 80), "on": bool(r.get("on", True)), "stop": bool(r.get("stop")), "if": f, "then": then})
    return out


def run_rules(user, key):
    """What the rules say about a message already in the index: {"folder", "seen", "star", "nospam", "quiet", "tags"}."""
    out = {"tags": []}
    for r in get_settings(user)["auto"]:
        if not r["on"]:
            continue
        sql, args = filter_sql(user, r["if"])
        if not one(f"SELECT 1 FROM msgs WHERE user=? AND key=? AND {sql}", user, key, *args):
            continue
        for a in r["then"]:
            if a["do"] == "move" and folder_ok(user, a["v"]):
                out["folder"] = a["v"]
            elif a["do"] in ("archive", "trash"):
                out["folder"] = a["do"]
            elif a["do"] == "tag" and one("SELECT 1 FROM folders WHERE user=? AND id=? AND files=2", user, a["v"]):
                out["tags"].append(a["v"])
            elif a["do"] in ("star", "read", "nospam", "quiet"):
                out[{"read": "seen"}.get(a["do"], a["do"])] = 1
        if r["stop"]:
            break
    return out


def try_filter(user, d):
    """How many messages a filter finds and the newest of them, while it is being written. keys: also every key, to act on all."""
    f = asked_filter(user, d["q"]) if isinstance(d.get("q"), str) else clean_filter(d.get("filter"))
    where, args = search_where(user, f)
    if d.get("rule"):                  # a rule looks at mail that arrives, never at what was sent
        where.append("folder<>'sent'")
    cond = " AND ".join(["user=?", *where])
    n = one(f"SELECT COUNT(*) n, COUNT(DISTINCT tid) t FROM msgs WHERE {cond}", user, *args)
    newest = rows(f"SELECT * FROM msgs WHERE {cond} ORDER BY ts DESC LIMIT 20", user, *args)
    if not d.get("rule"):              # a search finds conversations: one line for each
        newest = list({m["tid"]: m for m in reversed(newest)}.values())[::-1]
    out = {"filter": f, "n": n["n"], "threads": n["t"], "sample": [msg_view(m) for m in newest[:4]]}
    if d.get("keys"):
        out["keys"] = [r["key"] for r in rows(f"SELECT key FROM msgs WHERE {cond} ORDER BY ts DESC LIMIT 20000", user, *args)]
    return out
