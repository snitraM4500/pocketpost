# ---------- version 2: contacts, calendar, tasks, tags, addresses, push, import and export ----------

MORE_SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts(user TEXT, id TEXT, name TEXT, data TEXT, ts REAL, PRIMARY KEY(user, id));
CREATE TABLE IF NOT EXISTS events(
  user TEXT, id TEXT, uid TEXT, rid TEXT DEFAULT '', title TEXT, place TEXT, notes TEXT, start REAL, finish REAL, allday INTEGER,
  rrule TEXT DEFAULT '', skip TEXT DEFAULT '[]', remind INTEGER DEFAULT -1, color TEXT, org TEXT DEFAULT '', orgname TEXT DEFAULT '',
  guests TEXT DEFAULT '[]', mine TEXT DEFAULT '', seq INTEGER DEFAULT 0, ts REAL, PRIMARY KEY(user, id));
CREATE INDEX IF NOT EXISTS events_uid ON events(user, uid);
CREATE TABLE IF NOT EXISTS tasks(user TEXT, id TEXT, title TEXT, due TEXT, done REAL, key TEXT, ts REAL, PRIMARY KEY(user, id));
CREATE TABLE IF NOT EXISTS labels(user TEXT, key TEXT, tag TEXT, PRIMARY KEY(user, key, tag));
CREATE TABLE IF NOT EXISTS notes(user TEXT, key TEXT, text TEXT, ts REAL, PRIMARY KEY(user, key));
CREATE TABLE IF NOT EXISTS muted(user TEXT, tid TEXT, PRIMARY KEY(user, tid));
CREATE TABLE IF NOT EXISTS followups(user TEXT, key TEXT, due REAL, told INTEGER DEFAULT 0, PRIMARY KEY(user, key));
CREATE TABLE IF NOT EXISTS aliases(name TEXT PRIMARY KEY, user TEXT, note TEXT, active INTEGER, ts REAL);
CREATE TABLE IF NOT EXISTS answered(user TEXT, addr TEXT, ts REAL, PRIMARY KEY(user, addr));
CREATE TABLE IF NOT EXISTS unsubbed(user TEXT, addr TEXT, ts REAL, PRIMARY KEY(user, addr));
CREATE TABLE IF NOT EXISTS pushes(token TEXT PRIMARY KEY, user TEXT, endpoint TEXT, seen INTEGER, ts REAL);
CREATE TABLE IF NOT EXISTS notices(n INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT, title TEXT, body TEXT, hash TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""


def first_tags():
    return (tr("Important"), "#b3372b"), (tr("Work"), "#9a5a00"), (tr("Personal"), "#157a55"), (tr("To do"), "#2456d6")


def upgrade_db():
    """Adds what version 2 needs. Nothing is removed, so version 1 can still open the same mailbox."""
    with lock:
        _db.executescript(MORE_SCHEMA)
        if "unsub" not in {r["name"] for r in rows("PRAGMA table_info(msgs)")}:
            run("ALTER TABLE msgs ADD COLUMN unsub TEXT")
    for user in load_accounts():
        if not meta("tags:" + user):
            meta("tags:" + user, "1")
            speaking.lang = lang_of(user)
            for i, (name, color) in enumerate(first_tags()):
                run("INSERT INTO folders VALUES(?,?,?,?,2,?)", user, "t-" + secrets.token_hex(5), name, color, i)


def meta(k, v=None):
    if v is not None:
        run("INSERT OR REPLACE INTO meta VALUES(?,?)", k, v)
        return v
    r = one("SELECT v FROM meta WHERE k=?", k)
    return r["v"] if r else ""


def line(v, limit=300):
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(v if v is not None else "")).strip()[:limit]


def block(v, limit=5000):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]+", "", str(v if v is not None else "").replace("\r\n", "\n")).strip()[:limit]


def listed(v):
    return v if isinstance(v, list) else []


# ---- addresses ----

def my_addresses(user):
    return [f"{user}@{DOMAIN}"] + [f"{r['name']}@{DOMAIN}" for r in rows("SELECT name FROM aliases WHERE user=? AND active=1 ORDER BY ts", user)]


def alias_view(user):
    return [{"name": r["name"], "addr": f"{r['name']}@{DOMAIN}", "note": r["note"], "active": r["active"]}
            for r in rows("SELECT * FROM aliases WHERE user=? ORDER BY ts", user)]


def alias_action(user, d):
    name, do = line(d.get("name"), 32).lower().split("@")[0], d.get("do")
    if do == "create":
        if d.get("random"):
            name = re.sub(r"[^a-z0-9]+", "", fold(line(d.get("note"), 12)))[:12] or "extra"
            name += "." + secrets.token_hex(3)
        if not USER_RE.match(name):
            raise Refuse(tr("Use lowercase letters without accents, numbers, dot, hyphen or _."))
        if name in load_accounts() or one("SELECT 1 FROM aliases WHERE name=?", name) or name in ("postmaster", "abuse"):
            raise Refuse(tr("That address is already in use."))
        if one("SELECT COUNT(*) n FROM aliases WHERE user=?", user)["n"] >= 100:
            raise Refuse(tr("You already have 100 addresses."))
        run("INSERT INTO aliases VALUES(?,?,?,1,?)", name, user, line(d.get("note"), 80), time.time())
    elif do == "toggle":
        run("UPDATE aliases SET active=1-active WHERE name=? AND user=?", name, user)
    elif do == "delete":
        run("DELETE FROM aliases WHERE name=? AND user=?", name, user)
    return {"aliases": alias_view(user)}


def owner_of(local):
    """(account, address still wanted) for the part before the @."""
    if local in load_accounts():
        return local, True
    r = one("SELECT * FROM aliases WHERE name=?", local)
    return (r["user"], bool(r["active"])) if r and r["user"] in load_accounts() else (None, False)


# ---- settings ----

def clean_more(user, new, cur):
    if isinstance(new.get("vacation"), dict):
        v = new["vacation"]
        day = lambda x: x if re.fullmatch(r"\d{4}-\d\d-\d\d", str(x or "")) else ""
        cur["vacation"] = {"on": bool(v.get("on")), "subject": line(v.get("subject"), 200), "text": block(v.get("text"), 4000),
                           "from": day(v.get("from")), "until": day(v.get("until"))}
        if v.get("on") and not cur["vacation"]["text"]:
            raise Refuse(tr("Write the automatic reply."))
        run("DELETE FROM answered WHERE user=?", user)
    if "quiet" in new and re.fullmatch(r"|([01]?\d|2[0-3])-([01]?\d|2[0-3])", str(new["quiet"])):
        cur["quiet"] = new["quiet"]
    if new.get("who") in ("all", "known"):
        cur["who"] = new["who"]
    if new.get("remind") in (-1, 0, 10, 30, 60, 1440):
        cur["remind"] = new["remind"]


# ---- contacts ----

def clean_contact(d):
    emails = []
    for e in listed(d.get("emails"))[:20]:
        e = line(e, 254)
        if ADDR_RE.fullmatch(e) and e.lower() not in [x.lower() for x in emails]:
            emails.append(e)
    bday = str(d.get("birthday") or "")
    return {"name": re.sub(r"[<>\"]", "", line(d.get("name"), 100)), "emails": emails,
            "phones": [p for p in (re.sub(r"[^\d+() .-]", "", line(x, 40)).strip() for x in listed(d.get("phones"))[:10]) if p],
            "org": line(d.get("org"), 100), "notes": block(d.get("notes"), 3000),
            "birthday": bday if re.fullmatch(r"(\d{4}|-)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", bday) else "",
            "groups": sorted({g for g in (line(x, 40) for x in listed(d.get("groups"))[:20]) if g})}


def contact_list(user):
    return sorted(({"id": r["id"], **json.loads(r["data"])} for r in rows("SELECT * FROM contacts WHERE user=?", user)), key=lambda c: fold(c["name"] or c["emails"][0] if c["emails"] else c["name"]))


def save_contact(user, d, cid=None):
    c = clean_contact(d)
    if not c["name"] and not c["emails"]:
        raise Refuse(tr("Write the contact's name or email."))
    if (d.get("emails") and not c["emails"]) and any(line(x) for x in listed(d["emails"])):
        raise Refuse(tr("The contact's email isn't right."))
    cid = cid or "c-" + secrets.token_hex(6)
    run("INSERT OR REPLACE INTO contacts VALUES(?,?,?,?,?)", user, cid, c["name"], json.dumps(c), time.time())
    for e in c["emails"]:                # someone in the contacts is someone you trust, unless you blocked them
        run("INSERT OR IGNORE INTO senders VALUES(?,?,'ok')", user, e.lower())
    return cid


def contact_action(user, d):
    do = d.get("do")
    if do == "save":
        cid = str(d.get("id") or "")
        if cid and not one("SELECT 1 FROM contacts WHERE user=? AND id=?", user, cid):
            raise Refuse(tr("This contact no longer exists."))
        return {"id": save_contact(user, d, cid)}
    if do == "delete":
        for i in listed(d.get("ids"))[:5000]:
            run("DELETE FROM contacts WHERE user=? AND id=?", user, str(i))
    return {}


def unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n")).split("\n")


def prop(raw):
    """NAME;PARAM=x:value -> (NAME, {PARAM: x}, value)"""
    m = re.match(r'([A-Za-z0-9.-]+)((?:;(?:"[^"]*"|[^":;])*)*):(.*)$', raw, re.S)
    if not m:
        return "", {}, ""
    params = {}
    for p in re.findall(r';((?:"[^"]*"|[^";])*)', m[2]):
        k, _, v = p.partition("=")
        params[k.upper()] = v.strip('"')
    return m[1].upper().rpartition(".")[2], params, m[3]


def untext(v):
    return re.sub(r"\\(.)", lambda m: "\n" if m[1] in "nN" else m[1], v)


def totext(v):
    return str(v).replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def folded(lines):
    out = []
    for x in lines:
        b, first = x.encode(), True
        while len(b) > (75 if first else 74):
            cut = 75 if first else 74
            while cut > 1 and b[cut] & 0xC0 == 0x80:
                cut -= 1
            out.append((b"" if first else b" ") + b[:cut])
            b, first = b[cut:], False
        out.append((b"" if first else b" ") + b)
    return (b"\r\n".join(out) + b"\r\n").decode()


def read_vcards(text):
    out, c = [], None
    for raw in unfold(re.sub(r"=\r?\n", "", text) if "QUOTED-PRINTABLE" in text.upper() else text):
        k, p, v = prop(raw)
        if p.get("ENCODING", "").upper() == "QUOTED-PRINTABLE" or "QUOTED-PRINTABLE" in p:
            import quopri
            v = quopri.decodestring(v.encode()).decode(p.get("CHARSET", "utf-8"), "replace")
        if k == "BEGIN":
            c = {"name": "", "emails": [], "phones": [], "groups": []}
        elif c is None:
            continue
        elif k == "END":
            out.append(c)
            c = None
        elif k == "FN":
            c["name"] = untext(v)
        elif k == "N" and not c["name"]:
            n = [untext(x) for x in re.split(r"(?<!\\);", v)] + ["", ""]
            c["name"] = f"{n[1]} {n[0]}".strip()
        elif k == "EMAIL":
            c["emails"].append(v)
        elif k == "TEL":
            c["phones"].append(re.sub(r"^tel:", "", v))
        elif k == "ORG":
            c["org"] = " ".join(untext(x) for x in re.split(r"(?<!\\);", v) if x)
        elif k == "NOTE":
            c["notes"] = untext(v)
        elif k == "BDAY":
            m = re.match(r"(\d{4}|--)-?(\d\d)-?(\d\d)", v)
            c["birthday"] = f"{m[1] if m[1] != '--' else '-'}-{m[2]}-{m[3]}" if m else ""
        elif k == "CATEGORIES":
            c["groups"] = [untext(x) for x in re.split(r"(?<!\\),", v) if x.lower() != "mycontacts"]
    return out


def read_csv_contacts(text):
    import csv
    text = text.lstrip("\ufeff")
    first = text.split("\n", 1)[0]
    got = list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=first.count)))
    if len(got) < 2:
        return []
    heads = [fold(x).strip() for x in got[0]]
    out = []
    for r in got[1:20001]:
        c = {"name": "", "emails": [], "phones": [], "groups": []}
        name = {}
        for k, v in zip(heads, r):
            v = v.strip()
            if not v or re.search(r"\b(type|label|tipo)\b", k):
                continue
            if "mail" in k or ADDR_RE.fullmatch(v):
                c["emails"] += [x.strip() for x in v.split(":::")]
            elif re.search(r"phone|telef|telem|mobile|celular", k):
                c["phones"] += [x.strip() for x in v.split(":::")]
            elif re.search(r"organi[sz]ation name|company|empresa|^organi[sz]ation$|organizacao", k):
                c["org"] = v
            elif re.search(r"^(first name|given name|primeiro nome|nome proprio)$", k):
                name[0] = v
            elif re.search(r"^(middle name|additional name)$", k):
                name[1] = v
            elif re.search(r"^(last name|family name|apelido|sobrenome)$", k):
                name[2] = v
            elif k in ("name", "nome", "display name", "full name"):
                c["name"] = v
            elif k in ("birthday", "aniversario"):
                c["birthday"] = v
            elif k in ("notes", "notas"):
                c["notes"] = v
            elif k in ("group membership", "labels", "groups", "grupos"):
                c["groups"] = [g.strip("* ") for g in v.split(":::") if "mycontacts" not in g.lower()]
        c["name"] = c["name"] or " ".join(name[i] for i in sorted(name))
        out.append(c)
    return out


def import_contacts(user, text):
    new = same = 0
    known_at = {e.lower(): c for c in contact_list(user) for e in c["emails"]}
    with atomic():
        for c in (read_vcards(text) if "BEGIN:VCARD" in text.upper() else read_csv_contacts(text))[:20000]:
            c = clean_contact(c)
            if not c["emails"] and not (c["name"] and c["phones"]):
                continue
            old = next((known_at[e.lower()] for e in c["emails"] if e.lower() in known_at), None)
            if old:                      # fill the gaps, never overwrite what is written here
                merged = {k: (old[k] + [x for x in c[k] if x not in old[k]] if isinstance(old[k], list) else old[k] or c[k]) for k in c}
                save_contact(user, merged, old["id"])
                same += 1
            else:
                cid = save_contact(user, c)
                known_at.update({e.lower(): {"id": cid, **c} for e in c["emails"]})
                new += 1
    return {"new": new, "same": same}


def write_vcards(user):
    out = []
    for c in contact_list(user):
        out += ["BEGIN:VCARD", "VERSION:3.0", "FN:" + totext(c["name"] or c["emails"][0]), "N:" + ";".join(totext(x) for x in ([c["name"].rpartition(" ")[2], c["name"].rpartition(" ")[0]] if c["name"] else ["", ""])) + ";;;"]
        out += ["EMAIL;TYPE=INTERNET:" + e for e in c["emails"]] + ["TEL:" + p for p in c["phones"]]
        out += [f"{k}:{totext(c[f])}" for k, f in (("ORG", "org"), ("NOTE", "notes")) if c[f]]
        if c["birthday"]:
            out.append("BDAY:" + c["birthday"].replace("--", "--", 1))
        if c["groups"]:
            out.append("CATEGORIES:" + ",".join(totext(g) for g in c["groups"]))
        out.append("END:VCARD")
    return folded(out) if out else ""


def people_all(user):
    """Suggestions when writing: contacts and their groups first, then everyone else you exchange mail with."""
    out, seen, groups = [], set(), {}
    for c in contact_list(user):
        for e in c["emails"]:
            seen.add(e.lower())
            out.append({"name": c["name"], "addr": e, "n": 1000})
        for g in c["groups"]:
            if c["emails"]:
                groups.setdefault(g, []).append({"name": c["name"], "addr": c["emails"][0]})
    out += [{"name": g, "addr": "", "group": m} for g, m in sorted(groups.items())]
    return out + [p for p in people(user) if p["addr"].lower() not in seen]


# ---- calendar ----

DAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


def wall(t, utc=False):
    return datetime.fromtimestamp(t, timezone.utc).replace(tzinfo=None) if utc else datetime.fromtimestamp(t)


def epoch(d, utc=False):
    return d.replace(tzinfo=timezone.utc).timestamp() if utc else d.timestamp()


def parse_rule(text):
    r = dict(p.split("=", 1) for p in text.upper().split(";") if "=" in p)
    if r.get("FREQ") not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        return None
    try:
        r["INTERVAL"], r["COUNT"] = max(1, int(r.get("INTERVAL", 1))), int(r.get("COUNT", 0))
        r["BYMONTHDAY"] = [int(x) for x in r.get("BYMONTHDAY", "").split(",") if x]
        r["BYMONTH"] = [int(x) for x in r.get("BYMONTH", "").split(",") if x]
        r["BYDAY"] = [(int(m[1] or 0), DAYS.index(m[2])) for m in re.finditer(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", r.get("BYDAY", ""))]
    except ValueError:
        return None
    return r


def in_month(y, mo, r, first):
    """The days of one month a monthly or yearly rule falls on."""
    last = calendar.monthrange(y, mo)[1]
    if r["BYDAY"]:
        out = set()
        for n, wd in r["BYDAY"]:
            days = [x for x in range(1, last + 1) if calendar.weekday(y, mo, x) == wd]
            out |= set(days) if not n else {days[n - 1 if n > 0 else n]} if abs(n) <= len(days) else set()
        return sorted(out)
    return sorted({x if x > 0 else last + 1 + x for x in (r["BYMONTHDAY"] or [first.day]) if 1 <= abs(x) <= last})


def occurrences(e, lo, hi, limit=800):
    """Starts of an event between two moments, repeating by its rule on the wall clock."""
    length, skip = max(0, e["finish"] - e["start"]), set(json.loads(e["skip"]))
    r = parse_rule(e["rrule"]) if e["rrule"] else None
    if not r:
        return [e["start"]] if e["start"] < hi and e["start"] + max(length, 1) > lo else []
    utc = bool(e["allday"])
    first, out, n = wall(e["start"], utc), [], 0
    until = None
    if m := re.match(r"(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)(Z?))?", r.get("UNTIL", "")):
        try:
            d = datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 23), int(m[5] or 59), int(m[6] or 59))
            until = epoch(d, utc or bool(m[7]))
        except ValueError:
            pass

    def dates():
        k = 0
        while k < 20000:
            step = k * r["INTERVAL"]
            if r["FREQ"] == "DAILY":
                d = first + timedelta(days=step)
                if not r["BYDAY"] or d.weekday() in [w for _, w in r["BYDAY"]]:
                    yield d
            elif r["FREQ"] == "WEEKLY":
                monday = first - timedelta(days=first.weekday()) + timedelta(weeks=step)
                for wd in sorted({w for _, w in r["BYDAY"]} or {first.weekday()}):
                    yield monday + timedelta(days=wd)
            else:
                months = first.year * 12 + first.month - 1 + step if r["FREQ"] == "MONTHLY" else None
                y = months // 12 if months is not None else first.year + step
                if y > 9000:
                    return
                for mo in [months % 12 + 1] if months is not None else sorted(r["BYMONTH"]) or [first.month]:
                    for x in in_month(y, mo, r, first) if 1 <= mo <= 12 else []:
                        yield first.replace(year=y, month=mo, day=x)
            k += 1
    try:
        for d in dates():
            if d < first:
                continue
            t = epoch(d, utc)
            n += 1
            if t >= hi or (until and t > until) or (r["COUNT"] and n > r["COUNT"]) or len(out) >= limit:
                break
            if t + max(length, 1) > lo and int(t) not in skip:
                out.append(t)
    except (OverflowError, ValueError):
        pass
    return out


WINDOWS_ZONE = {"South Africa Standard Time": 2, "GMT Standard Time": 0, "UTC": 0, "W. Central Africa Standard Time": 1}


def zone_offset(tzid, zones, local):
    """Seconds east of UTC for a wall-clock time. Phones often lack the time zone files, so the invite's own rules are the fallback."""
    try:
        return ZoneInfo(tzid).utcoffset(local).total_seconds()
    except Exception:
        pass
    best = None
    for z in zones.get(tzid, []):
        try:
            begin = datetime.strptime(z["DTSTART"][:15], "%Y%m%dT%H%M%S")
            sign = z["TZOFFSETTO"]
            off = (int(sign[1:3]) * 3600 + int(sign[3:5]) * 60) * (-1 if sign[0] == "-" else 1)
        except (KeyError, ValueError, IndexError):
            continue
        r = parse_rule(z.get("RRULE", "")) if z.get("RRULE") else None
        for y in (local.year, local.year - 1):
            on = begin
            if r and r["FREQ"] == "YEARLY":
                mo = (r["BYMONTH"] or [begin.month])[0]
                days = in_month(y, mo, r, begin)
                if not days:
                    continue
                on = begin.replace(year=y, month=mo, day=days[0])
            if on <= local and (best is None or on > best[0]):
                best = (on, off)
        if best is None:
            best = (datetime.min, off)
    if best:
        return best[1]
    return WINDOWS_ZONE[tzid] * 3600 if tzid in WINDOWS_ZONE else None


def ics_time(v, p, zones):
    """(epoch, all day)"""
    v = v.strip()
    if re.fullmatch(r"\d{8}", v):
        return epoch(datetime.strptime(v, "%Y%m%d"), True), 1
    d = datetime.strptime(v.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    if v.endswith("Z"):
        return epoch(d, True), 0
    off = zone_offset(p["TZID"], zones, d) if p.get("TZID") else None
    return (epoch(d, True) - off if off is not None else epoch(d)), 0


def read_ics(text):
    """(method, events) of a calendar file. Lenient: an event it can't read is left out."""
    method, out, zones, stack, cur, zone, tzid = "", [], {}, [], None, None, ""
    for raw in unfold(text[:3_000_000]):
        k, p, v = prop(raw)
        if k == "BEGIN":
            stack.append(v.strip().upper())
            if stack[-1] == "VEVENT":
                cur = {"guests": [], "skip": [], "alarm": -1}
            elif stack[-1] in ("STANDARD", "DAYLIGHT"):
                zone = {}
        elif k == "END":
            what = stack.pop() if stack else ""
            if what == "VEVENT" and cur is not None:
                out.append(cur)
                cur = None
            elif what in ("STANDARD", "DAYLIGHT") and zone is not None:
                zones.setdefault(tzid, []).append(zone)
                zone = None
        elif not stack:
            continue
        elif stack[-1] == "VTIMEZONE" and k == "TZID":
            tzid = v
        elif zone is not None:
            zone[k] = v.strip()
        elif stack[-1] == "VALARM" and k == "TRIGGER" and cur is not None:
            m = re.match(r"-?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?", v)
            if m and v[0] in "-P":
                cur["alarm"] = int(m[1] or 0) * 10080 + int(m[2] or 0) * 1440 + int(m[3] or 0) * 60 + int(m[4] or 0)
        elif stack[-1] == "VEVENT" and cur is not None:
            if k == "ATTENDEE":
                cur["guests"].append({"name": line(p.get("CN", ""), 100), "addr": re.sub(r"(?i)^mailto:", "", v).strip()[:254], "status": p.get("PARTSTAT", "NEEDS-ACTION").upper()})
            elif k == "EXDATE":
                cur["skip"] += [(x, p) for x in v.split(",")]
            elif k:
                cur[k] = (v, p)
        elif k == "METHOD":
            method = v.strip().upper()
    events = []
    for c in out[:5000]:
        try:
            get = lambda k: untext(c[k][0]) if k in c else ""
            start, allday = ics_time(*c["DTSTART"], zones)
            if "DTEND" in c:
                end = ics_time(*c["DTEND"], zones)[0]
            else:
                m = re.fullmatch(r"P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?", get("DURATION").strip())
                end = start + (int(m[1] or 0) * 604800 + int(m[2] or 0) * 86400 + int(m[3] or 0) * 3600 + int(m[4] or 0) * 60 if m and get("DURATION") else 86400 if allday else 0)
            org = c.get("ORGANIZER", ("", {}))
            events.append({"uid": line(get("UID"), 250) or secrets.token_hex(12), "rid": str(int(ics_time(*c["RECURRENCE-ID"], zones)[0])) if "RECURRENCE-ID" in c else "",
                           "title": line(get("SUMMARY"), 200), "place": line(get("LOCATION"), 300), "notes": block(get("DESCRIPTION"), 5000), "start": start, "finish": max(start, end),
                           "allday": allday, "rrule": line(c["RRULE"][0], 300) if "RRULE" in c and parse_rule(c["RRULE"][0]) else "", "skip": [int(ics_time(x, p, zones)[0]) for x, p in c["skip"]][:500],
                           "remind": min(c["alarm"], 40320), "org": re.sub(r"(?i)^mailto:", "", org[0]).strip().lower()[:254], "orgname": line(org[1].get("CN", ""), 100),
                           "guests": c["guests"][:200], "seq": int(get("SEQUENCE") or 0) if get("SEQUENCE").isdigit() else 0, "status": get("STATUS").upper()})
        except (KeyError, ValueError, OverflowError, OSError):
            continue
    return method, events


def write_ics(events, method=""):
    def at(k, t, allday):
        return f"{k};VALUE=DATE:{wall(t, True):%Y%m%d}" if allday else f"{k}:{wall(t, True):%Y%m%dT%H%M%SZ}"
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//PocketPost//EN", "CALSCALE:GREGORIAN"] + ([f"METHOD:{method}"] if method else [])
    # repeats follow the wall clock, so they need the phone's own zone; a fixed offset is right where clocks never change
    off = datetime.now().astimezone().utcoffset().total_seconds()
    tz = f"{'-' if off < 0 else '+'}{int(abs(off) // 3600):02}{int(abs(off) % 3600 // 60):02}"
    repeats = any(e["rrule"] and not e["allday"] for e in events)
    if repeats:
        out += ["BEGIN:VTIMEZONE", "TZID:Local", "BEGIN:STANDARD", "DTSTART:19700101T000000", f"TZOFFSETFROM:{tz}", f"TZOFFSETTO:{tz}", "END:STANDARD", "END:VTIMEZONE"]
    for e in events:
        zoned = e["rrule"] and not e["allday"]
        put = (lambda k, t, _: f"{k};TZID=Local:{wall(t + off, True):%Y%m%dT%H%M%S}") if zoned else at
        out += ["BEGIN:VEVENT", "UID:" + e["uid"], f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}", put("DTSTART", e["start"], e["allday"]), put("DTEND", e["finish"], e["allday"]),
                "SUMMARY:" + totext(e["title"]), f"SEQUENCE:{e['seq']}", "STATUS:" + ("CANCELLED" if method == "CANCEL" else "CONFIRMED")]
        if e["rid"]:
            out.append(at("RECURRENCE-ID", float(e["rid"]), e["allday"]))
        if e["rrule"]:
            out.append("RRULE:" + e["rrule"])
            out += [put("EXDATE", t, e["allday"]) for t in json.loads(e["skip"])]
        out += [f"{k}:{totext(e[f])}" for k, f in (("LOCATION", "place"), ("DESCRIPTION", "notes")) if e[f]]
        q = lambda s: '"' + re.sub(r'["\x00-\x1f]', "", s) + '"'
        if e["org"]:
            out.append(f"ORGANIZER;CN={q(e['orgname'] or e['org'])}:mailto:{e['org']}")
            out += [f"ATTENDEE;CN={q(g['name'] or g['addr'])};ROLE=REQ-PARTICIPANT;PARTSTAT={g['status']};RSVP=TRUE:mailto:{g['addr']}" for g in json.loads(e["guests"])]
        if e["remind"] >= 0 and not method:
            out += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + totext(e["title"]), f"TRIGGER:-PT{e['remind']}M", "END:VALARM"]
        out.append("END:VEVENT")
    return folded(out + ["END:VCALENDAR"])


def event_view(e, user=None):
    return {k: e[k] for k in ("id", "uid", "title", "place", "notes", "start", "finish", "allday", "rrule", "remind", "color", "org", "orgname", "mine")} | \
        {"guests": json.loads(e["guests"]), "own": not e["org"] or e["org"] in my_addresses(user or e["user"])}


def put_event(user, e, eid=None):
    eid = eid or "e-" + secrets.token_hex(6)
    run("INSERT OR REPLACE INTO events(user,id,uid,rid,title,place,notes,start,finish,allday,rrule,skip,remind,color,org,orgname,guests,mine,seq,ts) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        user, eid, e["uid"], e["rid"], e["title"] or tr("(no title)"), e["place"], e["notes"], e["start"], e["finish"], e["allday"], e["rrule"], json.dumps(e["skip"]), e["remind"],
        e.get("color") or "#2456d6", e["org"], e["orgname"], json.dumps(e["guests"]), e.get("mine", ""), e["seq"], time.time())
    if e["rid"]:                          # one changed day of a series: that day leaves the series
        for m in rows("SELECT * FROM events WHERE user=? AND uid=? AND rid=''", user, e["uid"]):
            run("UPDATE events SET skip=? WHERE user=? AND id=?", json.dumps(sorted(set(json.loads(m["skip"])) | {int(e["rid"])})), user, m["id"])
    wake.set()
    return eid


def find_event(user, uid, rid=""):
    return one("SELECT * FROM events WHERE user=? AND uid=? AND rid=?", user, uid, rid)


def import_events(user, text):
    n = 0
    with atomic():
        got = read_ics(text)[1]
        for e in sorted(got, key=lambda e: bool(e["rid"])):
            if e["status"] == "CANCELLED":
                continue
            old = find_event(user, e["uid"], e["rid"])
            put_event(user, {**e, "color": old["color"] if old else ""}, old["id"] if old else None)
            n += 1
    if not got:
        raise Refuse(tr("There are no events in that file."))
    return {"n": n}


def calendar_view(user, q):
    lo, hi = float(q.get("from") or 0), float(q.get("to") or 0)
    if not 0 < hi - lo <= 400 * 86400:
        raise Refuse(tr("Invalid period."))
    items, events = [], {}
    for e in rows("SELECT * FROM events WHERE user=? AND start<?", user, hi + 86400):
        for t in occurrences(e, lo - 86400, hi + 86400):
            events[e["id"]] = event_view(e, user)
            items.append({"id": e["id"], "start": t, "finish": t + e["finish"] - e["start"]})
    for c in contact_list(user):
        if c["birthday"]:
            mo, dd = int(c["birthday"][-5:-3]), int(c["birthday"][-2:])
            for y in range(wall(lo).year, wall(hi).year + 1):
                try:
                    t = epoch(datetime(y, mo, dd), True)
                except ValueError:
                    continue
                if lo - 86400 <= t < hi + 86400:
                    items.append({"bday": c["name"], "start": t, "finish": t + 86400})
    return {"items": sorted(items, key=lambda x: x["start"]), "events": events, "tasks": task_list(user)}


def notify_guests(user, e, guests, method, text):
    """Invitations go through the same queue as any other mail, so a failed one is not lost."""
    if not guests:
        return
    when = f"{wall(e['start'], e['allday']):%d/%m/%Y}" + ("" if e["allday"] else tr(" at {0}", f"{wall(e['start']):%H:%M}"))
    subject = {"REQUEST": tr("Invitation"), "CANCEL": tr("Cancelled")}[method] + f": {e['title']}, {when}"
    body = f"<p>{html.escape(text)}</p><p><b>{html.escape(e['title'])}</b><br>{when}" + (f"<br>{html.escape(e['place'])}" if e["place"] else "") + "</p>" + \
        (f"<p>{html.escape(e['notes'])}</p>".replace("\n", "<br>") if e["notes"] else "")
    queue_system(user, [{"name": g["name"], "addr": g["addr"]} for g in guests], subject, body, sender=e["org"], ics={"text": write_ics([e], method), "method": method}, each=len(guests) > 1)


def queue_system(user, to, subject, body, sender="", ics=None, each=False, auto=False, reply=""):
    data = {"to": to, "cc": [], "bcc": [], "subject": line(subject, 500), "html": body, "files": [], "reply": reply, "forward": False, "from": sender, "ics": ics, "each": each, "auto": auto}
    run("INSERT INTO drafts VALUES(?,?,?,?,'queued',?,'')", secrets.token_hex(12), user, json.dumps(data), time.time(), time.time())
    wake.set()


def can_send():
    return bool(DOMAIN and (SMTP_PLAIN or (SMTP_LOGIN and SMTP_KEY)))


def event_action(user, d):
    do = d.get("do")
    old = one("SELECT * FROM events WHERE user=? AND id=?", user, str(d.get("id") or ""))
    if d.get("id") and not old:
        raise Refuse(tr("This event no longer exists."))
    if do == "delete":
        own = event_view(old, user)["own"]
        if d.get("only"):                 # one day of a series
            skip = sorted(set(json.loads(old["skip"])) | {int(float(d["only"]))})
            run("UPDATE events SET skip=?, seq=seq+1 WHERE user=? AND id=?", json.dumps(skip), user, old["id"])
            new = one("SELECT * FROM events WHERE user=? AND id=?", user, old["id"])
            if own and new["org"]:
                notify_guests(user, new, json.loads(new["guests"]), "REQUEST", tr("One of this event's days was cancelled. The dates were updated."))
            return {}
        run("DELETE FROM events WHERE user=? AND (id=? OR (uid=? AND rid<>'' AND ?=''))", user, old["id"], old["uid"], old["rid"])
        if own and old["org"]:
            notify_guests(user, {**dict(old), "seq": old["seq"] + 1}, json.loads(old["guests"]), "CANCEL", tr("This event was cancelled."))
        return {}
    if do != "save":
        raise Refuse(tr("Unknown action."))
    try:
        start, finish = float(d["start"]), float(d["finish"])
        wall(start), wall(finish)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        raise Refuse(tr("Choose the day and time."))
    allday = int(bool(d.get("allday")))
    if finish < start or finish - start > 366 * 86400:
        raise Refuse(tr("It has to end after it starts."))
    title = line(d.get("title"), 200)
    if not title:
        raise Refuse(tr("Give the event a title."))
    if old and not event_view(old, user)["own"]:         # someone else's event: only your reminder and colour are yours to change
        run("UPDATE events SET remind=?, color=? WHERE user=? AND id=?", clean_remind(d), clean_color(d), user, old["id"])
        return {"id": old["id"]}
    guests, before = [], {g["addr"].lower(): g for g in json.loads(old["guests"])} if old else {}
    mine = my_addresses(user)
    for g in listed(d.get("guests"))[:50]:
        a = line(g.get("addr") if isinstance(g, dict) else "", 254)
        if not ADDR_RE.fullmatch(a) or not a.isascii():
            raise Refuse(tr("Invalid address: {0}", a))
        if a.lower() not in mine and a.lower() not in [x["addr"].lower() for x in guests]:
            guests.append({"name": line(g.get("name"), 100), "addr": a, "status": before.get(a.lower(), {}).get("status", "NEEDS-ACTION")})
    if guests and not can_send():
        raise Refuse(tr("Sending is not set up on the server, so you can't invite people."))
    rule = line(d.get("rrule"), 300)
    e = {"uid": old["uid"] if old else f"{secrets.token_hex(12)}@{DOMAIN}", "rid": old["rid"] if old else "", "title": title, "place": line(d.get("place"), 300), "notes": block(d.get("notes"), 5000),
         "start": start, "finish": finish, "allday": allday, "rrule": rule if rule and parse_rule(rule) else "", "skip": json.loads(old["skip"]) if old and old["start"] == start else [],
         "remind": clean_remind(d), "color": clean_color(d), "org": (old["org"] if old and old["org"] else mine[0]) if guests else "", "orgname": get_settings(user)["name"] if guests else "",
         "guests": guests, "mine": "", "seq": old["seq"] + 1 if old else 0}
    changed = not old or any(old[k] != e[k] for k in ("title", "place", "notes", "start", "finish", "allday", "rrule"))
    if old and any(old[k] != e[k] for k in ("start", "finish", "allday", "rrule")):
        for g in guests:                                # a new time is a new question
            g["status"] = "NEEDS-ACTION"
    eid = put_event(user, e, old["id"] if old else None)
    row = one("SELECT * FROM events WHERE user=? AND id=?", user, eid)
    now = {g["addr"].lower() for g in guests}
    notify_guests(user, row, [g for g in guests if changed or g["addr"].lower() not in before], "REQUEST", tr("You are invited to this event.") if not old else tr("This event was updated."))
    gone = [g for a, g in before.items() if a not in now]
    if gone:
        notify_guests(user, {**dict(row), "org": old["org"], "guests": json.dumps(gone)}, gone, "CANCEL", tr("You are no longer on this event's guest list."))
    return {"id": eid}


def clean_remind(d):
    try:
        return max(-1, min(40320, int(d.get("remind", -1))))
    except (TypeError, ValueError):
        return -1


def clean_color(d):
    return d["color"] if re.fullmatch(r"#[0-9a-f]{6}", str(d.get("color", ""))) else "#2456d6"


def ics_of(msg):
    for p in leaves(msg):
        if p.get_content_type() == "text/calendar" or ext_of(part_name(p)) == "ics":
            return part_text(p)
    return ""


def invite_view(user, msg):
    """What an email's calendar part asks, and what this account answered."""
    text = ics_of(msg)
    if not text:
        return None
    method, events = read_ics(text)
    if not events:
        return None
    e = events[0]
    have = find_event(user, e["uid"], e["rid"])
    fresh = have and have["seq"] >= e["seq"]
    return {"method": method or "PUBLISH", "title": e["title"], "place": e["place"], "start": e["start"], "finish": e["finish"], "allday": e["allday"], "rrule": e["rrule"],
            "org": e["org"], "orgname": e["orgname"], "guests": e["guests"][:50], "n": len(events), "answer": (have["mine"] or "SAVED") if fresh else "", "changed": bool(have and not fresh),
            "clash": [x["title"] for x in rows("SELECT * FROM events WHERE user=? AND start<? AND allday=0", user, e["finish"]) if x["uid"] != e["uid"] and occurrences(x, e["start"], e["finish"])][:3] if not e["allday"] and e["finish"] > e["start"] else []}


def answer_invite(user, d):
    m = get_msg(user, d.get("key"))
    raw = read_raw(m) if m else None
    method, events = read_ics(ics_of(parse(raw))) if raw else ("", [])
    if not events:
        raise Refuse(tr("The invitation is no longer here."))
    say = d.get("answer")
    if method == "CANCEL":
        for e in events:
            have = find_event(user, e["uid"], e["rid"])
            if have and have["org"] and have["org"] != m["faddr"].lower() and m["auth"] == "fail":
                raise Refuse(tr("This notice didn't come from whoever organised the event."))
            run("DELETE FROM events WHERE user=? AND uid=?" + (" AND rid=?" if e["rid"] else ""), user, e["uid"], *([e["rid"]] if e["rid"] else []))
            if e["rid"]:
                for s in rows("SELECT * FROM events WHERE user=? AND uid=? AND rid=''", user, e["uid"]):
                    run("UPDATE events SET skip=? WHERE user=? AND id=?", json.dumps(sorted(set(json.loads(s["skip"])) | {int(e["rid"])})), user, s["id"])
        return {"answer": "GONE"}
    if method != "REQUEST" or say == "SAVED":
        for e in events:
            old = find_event(user, e["uid"], e["rid"])
            put_event(user, e, old["id"] if old else None)
        return {"answer": "SAVED"}
    if say not in ("ACCEPTED", "TENTATIVE", "DECLINED"):
        raise Refuse(tr("Unknown answer."))
    if not can_send():
        raise Refuse(tr("Sending is not set up on the server, so the answer can't go out."))
    mine = my_addresses(user)
    for e in events:
        me = next((g["addr"].lower() for g in e["guests"] if g["addr"].lower() in mine), mine[0])
        for g in e["guests"]:
            if g["addr"].lower() == me:
                g["status"] = say
        old = find_event(user, e["uid"], e["rid"])
        put_event(user, {**e, "mine": say, "color": old["color"] if old else "", "remind": old["remind"] if old else get_settings(user)["remind"]}, old["id"] if old else None)
    e = events[0]
    if ADDR_RE.fullmatch(e["org"]) and e["org"].isascii():
        row = {**e, "guests": json.dumps([{"name": get_settings(user)["name"], "addr": me, "status": say}]), "skip": "[]"}
        word = {"ACCEPTED": tr("Accepted##answer"), "TENTATIVE": tr("Maybe"), "DECLINED": tr("Declined##answer")}[say]
        queue_system(user, [{"name": e["orgname"], "addr": e["org"]}], f"{word}: {e['title']}", f"<p>{word}: {html.escape(e['title'])}</p>", sender=me,
                     ics={"text": write_ics([row], "REPLY"), "method": "REPLY"})
    return {"answer": say}


def guest_answered(user, m, msg):
    """A guest's answer updates the event by itself, when it really comes from that guest."""
    text = ics_of(msg)
    if not text or m["auth"] == "fail":
        return
    method, events = read_ics(text)
    if method != "REPLY":
        return
    for e in events:
        have = find_event(user, e["uid"], e["rid"]) or find_event(user, e["uid"])
        if not have or have["org"] not in my_addresses(user):
            continue
        guests = json.loads(have["guests"])
        for g in guests:
            for a in e["guests"]:
                if g["addr"].lower() == a["addr"].lower() == m["faddr"].lower() and a["status"] in ("ACCEPTED", "TENTATIVE", "DECLINED"):
                    g["status"] = a["status"]
        run("UPDATE events SET guests=? WHERE user=? AND id=?", json.dumps(guests), user, have["id"])


# ---- tasks, notes ----

def task_list(user):
    return [{k: r[k] for k in ("id", "title", "due", "done", "key")} for r in
            rows("SELECT * FROM tasks WHERE user=? AND (done=0 OR done>?) ORDER BY done>0, due='', due, ts", user, time.time() - 14 * 86400)]


def task_action(user, d):
    do, tid = d.get("do"), str(d.get("id") or "")
    if do == "save":
        title, due = line(d.get("title"), 300), str(d.get("due") or "")
        if not title:
            raise Refuse(tr("Write the task."))
        due = due if re.fullmatch(r"\d{4}-\d\d-\d\d", due) else ""
        if tid:
            run("UPDATE tasks SET title=?, due=? WHERE user=? AND id=?", title, due, user, tid)
        else:
            run("INSERT INTO tasks VALUES(?,?,?,?,0,?,?)", user, "k-" + secrets.token_hex(6), title, due, str(d.get("key") or "")[:100], time.time())
    elif do == "done":
        run("UPDATE tasks SET done=? WHERE user=? AND id=?", time.time() if d.get("value") else 0, user, tid)
    elif do == "delete":
        run("DELETE FROM tasks WHERE user=? AND id=?", user, tid)
    return {"tasks": task_list(user)}


def note_action(user, d):
    key, text = str(d.get("key") or ""), block(d.get("text"), 5000)
    if not get_msg(user, key):
        raise Refuse(tr("This message is no longer here."))
    run("DELETE FROM notes WHERE user=? AND key=?", user, key)
    if text:
        run("INSERT INTO notes VALUES(?,?,?,?)", user, key, text, time.time())
    return {"note": text}


def extras_of(user, m, msg):
    """What the reader shows beside a message."""
    n = one("SELECT text FROM notes WHERE user=? AND key=?", user, m["key"])
    f = one("SELECT due FROM followups WHERE user=? AND key=?", user, m["key"])
    return {"note": n["text"] if n else "", "invite": invite_view(user, msg) if m["folder"] != "sent" else None, "follow": f["due"] if f else 0}


def tags_of(user, keys):
    return [r["tag"] for r in rows(f"SELECT DISTINCT l.tag FROM labels l JOIN folders f ON f.user=l.user AND f.id=l.tag WHERE l.user=? AND l.key IN ({marks(keys)}) ORDER BY f.pos", user, *keys)]


# ---- what happens when mail arrives ----

def arrived(user, key, msg, rcpt, wanted):
    m = get_msg(user, key)
    if not m:
        return
    if not wanted and m["folder"] != "spam":
        place(m, folder="spam")
        run("UPDATE msgs SET why=? WHERE user=? AND key=?", json.dumps([tr("You turned off the address {0}", rcpt)]), user, key)
        return
    if m["folder"] == "spam":
        return
    run("DELETE FROM followups WHERE user=? AND key IN (SELECT key FROM msgs WHERE user=? AND tid=?)", user, user, m["tid"])
    if one("SELECT 1 FROM muted WHERE user=? AND tid=?", user, m["tid"]):
        place(m, folder="archive" if m["folder"] == "inbox" else m["folder"], seen=1)
        return
    guest_answered(user, m, msg)
    vacation(user, m, msg)
    if not m["seen"] and m["folder"] not in ("trash", "archive") and (user, key) not in hushed:
        notice(user, m["fname"] or tr("New mail"), m["subject"] or tr("(no subject)"), f"#/{m['folder']}/{quote(key)}", m["faddr"])


def vacation(user, m, msg):
    v = get_settings(user)["vacation"]
    today = time.strftime("%Y-%m-%d")
    if not v["on"] or (v["from"] and today < v["from"]) or (v["until"] and today > v["until"]) or not can_send():
        return
    addr, mine = m["faddr"].lower(), my_addresses(user)
    to_me = [a.lower() for h in ("To", "Cc") for _, a in addresses(msg.get(h)) if a.lower() in mine]
    robot = str(msg.get("Auto-Submitted") or "no").lower() != "no" or re.search(r"(?i)bulk|junk|list|auto", str(msg.get("Precedence") or "")) or \
        any(msg.get(h) for h in ("List-Id", "List-Unsubscribe", "X-Auto-Response-Suppress")) or \
        re.search(r"(?i)^(no-?reply|no-?responder|nao-?responda|donotreply|mailer-daemon|postmaster|bounce|notifications?)\b", addr)
    # never to robots, to forged senders or to a copy that wasn't for you, and once in four days to each person
    if robot or not to_me or m["auth"] == "fail" or addr in mine or not ADDR_RE.fullmatch(addr) or not addr.isascii():
        return
    last = one("SELECT ts FROM answered WHERE user=? AND addr=?", user, addr)
    if last and last["ts"] > time.time() - 4 * 86400:
        return
    if one("SELECT COUNT(*) n FROM answered WHERE user=? AND ts>?", user, time.time() - 3600)["n"] >= 20:
        return                            # a wave of mail must not use up the day's sending allowance
    run("INSERT OR REPLACE INTO answered VALUES(?,?,?)", user, addr, time.time())
    queue_system(user, [{"name": m["fname"], "addr": m["faddr"]}], v["subject"] or tr("Automatic reply: {0}", m['subject']),
                 "<p>" + html.escape(v["text"]).replace("\n", "<br>") + "</p>", sender=to_me[0], auto=True, reply=m["key"])


# ---- notifications with the app closed (Web Push, RFC 8030 and 8292) ----

PUSH_HOSTS = re.compile(r"(^|\.)(fcm\.googleapis\.com|push\.services\.mozilla\.com|push\.apple\.com|notify\.windows\.com)$")
P = 2**256 - 2**224 + 2**192 + 2**96 - 1
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296, 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def ec_mul(k, pt):
    """k * point on P-256 (a = -3), Jacobian coordinates."""
    def dbl(p):
        x, y, z = p
        if not y or not z:
            return (0, 1, 0)
        s = 4 * x * y * y % P
        m = 3 * (x - z * z) * (x + z * z) % P
        x3 = (m * m - 2 * s) % P
        return x3, (m * (s - x3) - 8 * pow(y, 4, P)) % P, 2 * y * z % P

    def add(p, q):
        if not p[2]:
            return q
        if not q[2]:
            return p
        z1, z2 = p[2] * p[2] % P, q[2] * q[2] % P
        u1, u2, s1, s2 = p[0] * z2 % P, q[0] * z1 % P, p[1] * z2 * q[2] % P, q[1] * z1 * p[2] % P
        if u1 == u2:
            return dbl(p) if s1 == s2 else (0, 1, 0)
        hh, r = (u2 - u1) % P, (s2 - s1) % P
        h2 = hh * hh % P
        h3, v = h2 * hh % P, u1 * h2 % P
        x3 = (r * r - h3 - 2 * v) % P
        return x3, (r * (v - x3) - s1 * h3) % P, hh * p[2] * q[2] % P
    r0, r1 = (0, 1, 0), (*pt, 1)
    for i in range(256, -1, -1):          # the same steps whatever the bits are
        if k >> i & 1:
            r0, r1 = add(r0, r1), dbl(r1)
        else:
            r1, r0 = add(r0, r1), dbl(r0)
    zi = pow(r0[2], -1, P)
    return r0[0] * zi * zi % P, r0[1] * pow(zi, 3, P) % P


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def vapid():
    """(private number, public key as browsers want it): made once, kept in the mailbox."""
    k = meta("vapid")
    if not k:
        k = meta("vapid", hex(secrets.randbelow(N - 1) + 1))
    d = int(k, 16)
    x, y = ec_mul(d, G)
    return d, b64u(b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big"))


def es256(d, data):
    z = int.from_bytes(hashlib.sha256(data).digest(), "big")
    while True:
        k = secrets.randbelow(N - 1) + 1
        r = ec_mul(k, G)[0] % N
        s = pow(k, -1, N) * (z + r * d) % N
        if r and s:
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")


tokens_for, push_queue = {}, queue.Queue(maxsize=500)


def push_auth(endpoint):
    u = urlparse(endpoint)
    aud = f"{u.scheme}://{u.netloc}"
    got = tokens_for.get(aud)
    if not got or got[1] < time.time():
        d, pub = vapid()
        body = b64u(b'{"typ":"JWT","alg":"ES256"}') + "." + b64u(json.dumps({"aud": aud, "exp": int(time.time()) + 43200, "sub": f"mailto:postmaster@{DOMAIN}"}).encode())
        got = tokens_for[aud] = (f"vapid t={body}.{b64u(es256(d, body.encode()))}, k={pub}", time.time() + 36000)
    return got[0]


def push_worker():
    """An empty push wakes the phone; its service worker then asks this server what is new. So the
    push companies never see who wrote or about what."""
    while True:
        token = push_queue.get()
        try:
            r = one("SELECT * FROM pushes WHERE token=?", token)
            if not r:
                continue
            req = urllib.request.Request(r["endpoint"], data=b"", method="POST", headers={"Authorization": push_auth(r["endpoint"]), "TTL": "86400", "Urgency": "high", "Content-Length": "0"})
            try:
                urllib.request.urlopen(req, timeout=20).close()
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):          # the browser cancelled it
                    run("DELETE FROM pushes WHERE token=?", token)
                else:
                    print(f"PUSH {e.code} {e.read(200)!r}", flush=True)
        except Exception as e:
            print(f"PUSH FAILED {e!r}", flush=True)


def quiet_now(conf):
    m = re.fullmatch(r"(\d+)-(\d+)", conf["quiet"] or "")
    if not m or m[1] == m[2]:
        return False
    a, b, now = int(m[1]), int(m[2]), time.localtime().tm_hour
    return a <= now < b if a < b else now >= a or now < b


def notice(user, title, body, hash_, sender=None):
    conf = get_settings(user)
    if quiet_now(conf) or (sender and conf["who"] == "known" and not one("SELECT 1 FROM contacts WHERE user=? AND data LIKE ? ESCAPE '\\'", user, '%"' + re.sub(r"([%_\\])", r"\\\1", sender) + '"%')):
        return
    run("INSERT INTO notices(user,title,body,hash,ts) VALUES(?,?,?,?,?)", user, line(title, 100), line(body, 200), hash_, time.time())
    for r in rows("SELECT token FROM pushes WHERE user=?", user):
        try:
            push_queue.put_nowait(r["token"])
        except queue.Full:
            pass


def push_action(user, d):
    if d.get("do") == "off":
        run("DELETE FROM pushes WHERE token=? AND user=?", str(d.get("token")), user)
        return {}
    if d.get("do") == "test":
        notice(user, tr("It works"), tr("Notifications reach this device with the app closed."), "#/inbox")
        return {"quiet": quiet_now(get_settings(user))}
    u = urlparse(str(d.get("endpoint", "")))
    if u.scheme != "https" or u.port or not PUSH_HOSTS.search(u.hostname or ""):
        raise Refuse(tr("This browser uses a notification service I don't know."))
    run("DELETE FROM pushes WHERE endpoint=?", u.geturl())
    token = secrets.token_urlsafe(24)
    last = one("SELECT COALESCE(MAX(n),0) n FROM notices")["n"]
    run("INSERT INTO pushes VALUES(?,?,?,?,?)", token, user, u.geturl()[:1000], last, time.time())
    run("DELETE FROM pushes WHERE user=? AND token NOT IN (SELECT token FROM pushes WHERE user=? ORDER BY ts DESC LIMIT 10)", user, user)
    return {"token": token}


def push_news(token):
    """For the service worker: what this device has not shown yet. The token opens nothing else."""
    r = one("SELECT * FROM pushes WHERE token=?", token)
    if not r:
        return None
    got = rows("SELECT * FROM notices WHERE user=? AND n>? AND ts>? ORDER BY n DESC LIMIT 5", r["user"], r["seen"], time.time() - 86400)
    if got:
        run("UPDATE pushes SET seen=? WHERE token=?", got[0]["n"], token)
    n = counts(r["user"])["unread"].get("inbox", 0)
    return {"items": [{"n": x["n"], "title": x["title"], "body": x["body"], "hash": x["hash"]} for x in reversed(got)], "unread": n}


def chores(now):
    """Every minute at most: reminders and messages nobody answered. Returns when it is next needed."""
    last = float(meta("reminded") or 0) or now
    last = max(last, now - 6 * 3600)      # after a long time off, old reminders are only noise
    soon = now + 60
    for e in rows("SELECT * FROM events WHERE remind>=0 AND mine<>'DECLINED'"):
        ahead = e["remind"] * 60
        shift = (8 * 3600 - (epoch(wall(e["start"], True), True) - epoch(wall(e["start"], True)))) if e["allday"] else 0   # all day: 8 in the morning, here
        for t in occurrences(e, last + ahead - shift, soon + ahead - shift + 1):
            at = t + shift - ahead
            if last < at <= now:
                speaking.lang = lang_of(e["user"])
                when = tr("all day") if e["allday"] else f"{wall(t):%H:%M}" if wall(t).date() == wall(now).date() else f"{wall(t):%d/%m %H:%M}"
                body = when + (f", {e['place']}" if e["place"] else "")
                notice(e["user"], e["title"], body, "#/calendar")
                tell(e["user"], "remind", title=e["title"], body=body)
            elif now < at < soon:
                soon = at
    meta("reminded", str(now))
    for f in rows("SELECT * FROM followups WHERE told=0 AND due<=?", now):
        m = get_msg(f["user"], f["key"])
        run("UPDATE followups SET told=1 WHERE user=? AND key=?", f["user"], f["key"])
        if m:
            speaking.lang = lang_of(f["user"])
            to = json.loads(m["rcpt"])
            who = (to[0]["name"] or to[0]["addr"]) if to else ""
            notice(f["user"], tr("{0} hasn't replied yet", who), m["subject"] or tr("(no subject)"), "#/waiting/" + quote(m["key"]))
            tell(f["user"], "nudge", who=who, subject=m["subject"], key=m["key"])
    return soon


# ---- newsletters ----

def newsletters(user):
    off = {r["addr"]: r["ts"] for r in rows("SELECT * FROM unsubbed WHERE user=?", user)}
    return [{"name": r["fname"], "addr": r["faddr"], "n": r["n"], "unread": r["u"], "ts": r["t"], "key": r["key"], "off": off.get(r["faddr"].lower(), 0)} for r in
            rows("SELECT faddr, fname, key, COUNT(*) n, SUM(seen=0) u, MAX(ts) t FROM msgs WHERE user=? AND unsub<>'' AND folder NOT IN ('spam','trash','sent') GROUP BY LOWER(faddr) ORDER BY n DESC LIMIT 300", user)]


def public_post(url):
    """POST to a sender's one-click address. Only to the public internet: never to this phone or the home network."""
    u = urlparse(url)
    if u.scheme != "https" or not u.hostname:
        raise ValueError("not https")
    ips = {i[4][0] for i in socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM)}
    if not ips or not all(ipaddress.ip_address(i).is_global for i in ips):
        raise ValueError("not public")
    con = http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=20, context=ssl.create_default_context())
    con._create_connection = lambda addr, *a, **k: socket.create_connection((sorted(ips)[0], addr[1]), *a, **k)   # the address just checked
    try:
        con.request("POST", (u.path or "/") + ("?" + u.query if u.query else ""), body="List-Unsubscribe=One-Click", headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Mail"})
        return con.getresponse().status
    finally:
        con.close()


def unsubscribe(user, d):
    m = get_msg(user, d.get("key"))
    raw = read_raw(m) if m else None
    if raw is None:
        raise Refuse(tr("This message is no longer here."))
    msg = parse(raw)
    urls = re.findall(r"<((?:https|mailto):[^<>\s]+)>", str(msg.get("List-Unsubscribe") or ""))
    web, mail = next((u for u in urls if u.startswith("https:")), ""), next((u for u in urls if u.startswith("mailto:")), "")
    done = lambda: run("INSERT OR REPLACE INTO unsubbed VALUES(?,?,?)", user, m["faddr"].lower(), time.time())
    if web and "one-click" in str(msg.get("List-Unsubscribe-Post") or "").lower() and m["auth"] == "pass":
        try:
            if public_post(web) < 300:
                done()
                return {"done": True}
        except Exception as e:
            print(f"UNSUBSCRIBE {e!r}", flush=True)
    if web:
        return {"url": web}
    if mail:
        addr, _, rest = mail[7:].partition("?")
        addr = unquote(addr)
        if ADDR_RE.fullmatch(addr) and addr.isascii() and can_send():
            q = parse_qs(rest)
            queue_system(user, [{"name": "", "addr": addr}], q.get("subject", ["unsubscribe"])[0], html.escape(q.get("body", ["unsubscribe"])[0]), auto=True)
            done()
            return {"done": True}
    raise Refuse(tr("This message doesn't say how to unsubscribe."))


def sweep(user, d):
    ms = rows("SELECT key FROM msgs WHERE user=? AND LOWER(faddr)=? AND folder NOT IN ('spam','trash','sent')", user, str(d.get("addr", "")).lower())
    return act(user, {"keys": [m["key"] for m in ms], "do": "move", "value": "trash"}) | {"n": len(ms)}


# ---- reading Office files without Office ----

MAX_XML = 30 * MB


def xml_of(z, name):
    info = z.getinfo(name)
    if info.file_size > MAX_XML:
        raise Refuse(tr("The document is too large to show here."))
    data = z.read(name)
    if b"<!DOCTYPE" in data[:4000] or b"<!ENTITY" in data:
        raise Refuse(tr("The document has something that isn't safe to open."))
    return ElementTree.fromstring(data)


def tag(e):
    return e.tag.rpartition("}")[2]


def attr(e, name):
    return next((v for k, v in e.attrib.items() if k.rpartition("}")[2] == name), "")


def read_docx(z, limit=3000):
    def text_of(p):
        out = []
        for x in p.iter():
            t = tag(x)
            if t == "t":
                out.append(x.text or "")
            elif t == "tab":
                out.append("\t")
            elif t in ("br", "cr"):
                out.append("\n")
        return "".join(out)

    def blocks(parent):
        for x in parent:
            if len(out) >= limit:
                return
            t = tag(x)
            if t == "p":
                style = next((attr(s, "val") for s in x.iter() if tag(s) == "pStyle"), "")
                m = re.match(r"(?i)(?:heading|t[ií]tulo|title)\s*(\d?)", style)
                text = text_of(x)
                if text.strip():
                    out.append({"t": f"h{min(3, int(m[1] or 1))}" if m else "li" if any(tag(s) == "numPr" for s in x.iter()) or re.match(r"(?i)list|lista", style) else "p", "x": text})
            elif t == "tbl":
                out.append({"t": "table", "rows": [["\n".join(filter(None, (text_of(p) for p in c.iter() if tag(p) == "p"))) for c in r if tag(c) == "tc"] for r in x if tag(r) == "tr"][:500]})
            elif t in ("sdt", "sdtContent"):
                blocks(x)
    out = []
    blocks(next(e for e in xml_of(z, "word/document.xml") if tag(e) == "body"))
    return {"kind": "doc", "blocks": out}


def read_xlsx(z, max_rows=500, max_cols=40):
    names = set(z.namelist())
    shared = ["".join(t.text or "" for t in si.iter() if tag(t) == "t") for si in xml_of(z, "xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in names else []
    dates = set()
    if "xl/styles.xml" in names:
        st = xml_of(z, "xl/styles.xml")
        custom = {attr(f, "numFmtId"): attr(f, "formatCode") for f in st.iter() if tag(f) == "numFmt"}
        for xfs in (x for x in st if tag(x) == "cellXfs"):
            for i, xf in enumerate(xfs):
                f = attr(xf, "numFmtId")
                code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", custom.get(f, ""))
                if f.isdigit() and (14 <= int(f) <= 22 or 45 <= int(f) <= 47) or re.search(r"[ymdhs]", code, re.I) and "0" not in code:
                    dates.add(i)
    rels = {attr(r, "Id"): attr(r, "Target") for r in xml_of(z, "xl/_rels/workbook.xml.rels")}
    book = xml_of(z, "xl/workbook.xml")
    base = datetime(1904, 1, 1) if any(attr(p, "date1904") in ("1", "true") for p in book if tag(p) == "workbookPr") else datetime(1899, 12, 30)
    sheets = []
    for s in [x for x in book.iter() if tag(x) == "sheet"][:20]:
        target = rels.get(next((v for k, v in s.attrib.items() if k.endswith("}id")), ""), "")
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        if path not in names:
            continue
        grid, more = [], False
        for r in (x for x in xml_of(z, path).iter() if tag(x) == "row"):
            if len(grid) >= max_rows:
                more = True
                break
            cells = {}
            for i, c in enumerate(x for x in r if tag(x) == "c"):
                col = 0
                for ch in re.match(r"[A-Z]*", attr(c, "r"))[0]:
                    col = col * 26 + ord(ch) - 64
                col = col - 1 if col else i
                if col >= max_cols:
                    more = True
                    continue
                kind = attr(c, "t")
                v = next((x.text or "" for x in c if tag(x) == "v"), "")
                if kind == "s":
                    v = shared[int(v)] if v.isdigit() and int(v) < len(shared) else ""
                elif kind == "inlineStr":
                    v = "".join(t.text or "" for t in c.iter() if tag(t) == "t")
                elif kind == "b":
                    v = tr("TRUE") if v == "1" else tr("FALSE")
                elif kind in ("", "n") and v:
                    try:
                        n = float(v)
                        if attr(c, "s").isdigit() and int(attr(c, "s")) in dates and 0 <= n < 2958466:
                            d = base + timedelta(days=n)
                            v = f"{d:%H:%M}" if n < 1 else f"{d:%d/%m/%Y}" + (f" {d:%H:%M}" if n % 1 else "")
                        else:
                            v = f"{n:.10g}".replace(".", LANGS.get(speaking.lang, {}).get("decimal", ".")) if "e" not in f"{n:.10g}" else f"{n:.0f}"
                    except (ValueError, OverflowError):
                        pass
                cells[col] = v
            if cells:
                grid.append([cells.get(i, "") for i in range(max(cells) + 1)])
        width = max((len(r) for r in grid), default=0)
        sheets.append({"name": attr(s, "name"), "rows": [r + [""] * (width - len(r)) for r in grid], "more": more})
    return {"kind": "sheet", "sheets": sheets}


def read_pptx(z):
    out = []
    files = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=lambda n: int(re.search(r"(\d+)\.xml", n)[1]))
    for i, n in enumerate(files[:200], 1):
        out.append({"t": "h2", "x": tr("Slide {0}", i)})
        for p in (x for x in xml_of(z, n).iter() if tag(x) == "p"):
            text = "".join(t.text or "" for t in p.iter() if tag(t) == "t").strip()
            if text:
                out.append({"t": "p", "x": text})
    return {"kind": "doc", "blocks": out}


def read_odf(z):
    out, sheets = [], []
    for x in xml_of(z, "content.xml").iter():
        t = tag(x)
        if t == "table":
            grid = [["\n".join("".join(p.itertext()) for p in c if tag(p) == "p") for c in r if tag(c) == "table-cell"][:40] for r in x.iter() if tag(r) == "table-row"][:500]
            sheets.append({"name": attr(x, "name"), "rows": [r for r in grid if any(r)], "more": False})
        elif t in ("h", "p") and (text := "".join(x.itertext()).strip()) and len(out) < 3000:
            out.append({"t": "h2" if t == "h" else "p", "x": text})
    return {"kind": "sheet", "sheets": sheets} if "spreadsheet" in z.read("mimetype").decode("ascii", "ignore") else {"kind": "doc", "blocks": out}


OFFICE = {"docx": read_docx, "docm": read_docx, "xlsx": read_xlsx, "xlsm": read_xlsx, "pptx": read_pptx, "odt": read_odf, "ods": read_odf, "odp": read_odf}


def look_inside(name, data):
    """A document as plain blocks of text, or None when it is not one this can read."""
    ext = ext_of(name)
    try:
        if ext in OFFICE:
            with zipfile.ZipFile(data if isinstance(data, str) else io.BytesIO(data)) as z:
                return OFFICE[ext](z)
        if ext == "zip":
            with zipfile.ZipFile(data if isinstance(data, str) else io.BytesIO(data)) as z:
                return {"kind": "sheet", "sheets": [{"name": tr("Contents"), "rows": [[tr("Name"), tr("Size")]] + [[i.filename, f"{max(1, i.file_size // 1000)} KB"] for i in z.infolist() if not i.is_dir()][:500], "more": len(z.infolist()) > 500}]}
        if ext == "eml":
            if isinstance(data, str):
                with open(data, "rb") as f:
                    data = f.read()
            msg = parse(data)
            text, page, atts = read_parts(msg)
            head = [{"t": "p", "x": f"{l}: {dh(msg.get(h))}"} for l, h in ((tr("From"), "From"), (tr("To"), "To"), (tr("Date"), "Date")) if msg.get(h)]
            return {"kind": "doc", "blocks": [{"t": "h1", "x": dh(msg.get("Subject")) or tr("(no subject)")}] + head + [{"t": "p", "x": p} for p in (text or html_to_text(page)).split("\n\n")[:2000]] + [{"t": "li", "x": a["name"]} for a in atts]}
    except Refuse:
        raise
    except (zipfile.BadZipFile, KeyError, StopIteration, ValueError, ElementTree.ParseError, RuntimeError, NotImplementedError, zlib_error, RecursionError):
        return None
    return None


def words_inside(atts):
    """Text of attached documents, so search finds a word written inside a Word or Excel file."""
    out = []
    for a in atts[:20]:
        ext = ext_of(a["name"])
        if ext in OFFICE or ext in ("txt", "csv", "md"):
            data = part_bytes(a["p"])
            if len(data) > 8 * MB:
                continue
            try:
                if ext in OFFICE:
                    got = look_inside(a["name"], data) or {}
                    out += [b.get("x") or " ".join(" ".join(r) for r in b.get("rows", [])) for b in got.get("blocks", [])] + [" ".join(r) for s in got.get("sheets", []) for r in s["rows"]]
                else:
                    out.append(data[:60000].decode("utf-8", "replace"))
            except Refuse:
                pass
    return re.sub(r"\s+", " ", " ".join(out))[:40000]


def unsub_of(msg):
    return "1" if re.search(r"<(https|mailto):", str(msg.get("List-Unsubscribe") or "")) else ""


def backfill():
    """Mail indexed by version 1 lacks two things: slowly, one message at a time, so a small machine stays free for its other work."""
    while True:
        m = one("SELECT * FROM msgs WHERE unsub IS NULL LIMIT 1")
        if not m:
            return
        unsub, more = "", ""
        try:
            msg = parse(read_raw(m) or b"")
            unsub, more = unsub_of(msg), words_inside(read_parts(msg)[2])
        except Exception:
            traceback.print_exc()
        run("UPDATE msgs SET unsub=?, ftext=ftext||? WHERE user=? AND key=?", unsub, (" " + fold(more)) if more else "", m["user"], m["key"])
        time.sleep(0.05)


# ---- import and export ----

importing = {}


def each_mail(path, name):
    """(folder name, message bytes) for an .mbox, an .eml or a .zip of them, one at a time."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                if i.is_dir():
                    continue
                if i.filename.lower().endswith(".eml") and i.file_size <= MAX_MAIL_BYTES:
                    yield os.path.basename(os.path.dirname(i.filename)), z.read(i)
                elif i.filename.lower().endswith((".mbox", ".mbx")) and i.file_size <= 2000 * MB:
                    with z.open(i) as f:
                        for raw in split_mbox(f):
                            yield os.path.splitext(os.path.basename(i.filename))[0], raw
        return
    with open(path, "rb") as f:
        start = f.read(5)
        f.seek(0)
        if start == b"From ":
            for raw in split_mbox(f):
                yield os.path.splitext(name)[0], raw
        elif re.search(rb"(?im)^(from|date|subject|received|message-id):", f.read(20000)):
            f.seek(0)
            yield "", f.read(MAX_MAIL_BYTES + 1)


def split_mbox(f):
    buf, size, blank = [], 0, True
    for x in f:
        if blank and x.startswith(b"From ") and re.match(rb"From \S.*\d\d:\d\d", x):
            if buf and size <= MAX_MAIL_BYTES:
                yield b"".join(buf[:-1] if len(buf) > 1 and buf[-1] in (b"\n", b"\r\n") else buf)     # the blank line belongs to the .mbox, not to the message
            buf, size = [], 0
        else:
            size += len(x)
            if size <= MAX_MAIL_BYTES:
                buf.append(x[1:] if re.match(rb">+From ", x) else x)
        blank = x in (b"\n", b"\r\n")
    if buf and size <= MAX_MAIL_BYTES:
        yield b"".join(buf[:-1] if len(buf) > 1 and buf[-1] in (b"\n", b"\r\n") else buf)


FOLDER_NAMES = {"inbox": "inbox", "entrada": "inbox", "caixa de entrada": "inbox", "sent": "sent", "enviados": "sent", "enviadas": "sent", "sent mail": "sent", "enviado": "sent", "correio enviado": "sent",
                "archive": "archive", "arquivo": "archive", "arquivado": "archive", "spam": "spam", "junk": "spam", "trash": "trash", "lixo": "trash", "all mail": "archive", "todo o correio": "archive"}


def import_mail(user, up, target):
    state = importing[user]
    speaking.lang = lang_of(user)
    try:
        mine = {a.lower() for a in my_addresses(user)}
        have = {r["mid"] for r in rows("SELECT mid FROM msgs WHERE user=? AND mid<>''", user)}
        for hint, raw in each_mail(upload_path(up["id"]), up["name"]):
            if shutil.disk_usage(HOME).free < MIN_FREE_BYTES + 50 * MB:
                state["error"] = tr("The server is almost out of space. I stopped halfway.")
                break
            try:
                msg = parse(raw)
                if not (msg.get("From") or msg.get("Date") or msg.get("Subject")):
                    continue
                mid = (re.findall(r"<[^<>\s]+>", str(msg.get("Message-ID") or "")) or [""])[0]
                if mid and mid in have:
                    state["same"] += 1
                    continue
                have.add(mid)
                gmail = [fold(x).strip().strip('"') for x in dh(msg.get("X-Gmail-Labels")).split(",")] if msg.get("X-Gmail-Labels") else []
                folder = target
                if target == "auto":
                    named = next((FOLDER_NAMES[g] for g in gmail if g in FOLDER_NAMES), "archive") if gmail else FOLDER_NAMES.get(fold(hint).strip())
                    own = one("SELECT id FROM folders WHERE user=? AND files=0 AND name=? COLLATE NOCASE", user, line(hint, 60)) if hint and not named else None
                    sender = (addresses(msg.get("From")) or [("", "")])[0][1].lower()
                    folder = named or (own["id"] if own else "sent" if sender in mine else "archive")
                try:
                    ts = email.utils.parsedate_to_datetime(str(msg.get("Date"))).timestamp()
                    ts = ts if 0 < ts < time.time() + 86400 else time.time()
                except Exception:
                    ts = time.time()
                unread = "unread" in gmail or "por ler" in gmail or "nao lida" in gmail
                key, rel = store_mail(user, folder, raw, "" if unread else "S")
                os.utime(os.path.join(HOME, user, folder, rel), (ts, ts))
                index_mail(user, folder, key, rel, raw, ts)
                state["n"] += 1
                if state["n"] % 25 == 0:
                    tell(user, "import", **state)
            except Exception:
                traceback.print_exc()
                state["bad"] += 1
        if not (state["n"] or state["same"] or state["bad"] or state["error"]):
            state["error"] = tr("No messages found in that file. Use .mbox, .eml or a .zip of them.")
    except Exception as e:
        traceback.print_exc()
        state["error"] = tr("The import stopped: {0}", e)[:200]
    finally:
        file_action(user, {"do": "delete", "refs": ["u:" + up["id"]]})
        state["done"] = True
        tell(user, "import", **state)
        importing.pop(user, None)


def start_import(user, d):
    up = one("SELECT * FROM uploads WHERE id=? AND user=? AND drive=1", str(d.get("id")), user)
    if not up:
        raise Refuse(tr("The file didn't reach the server. Try again."))
    if d.get("what") in ("contacts", "calendar"):
        try:
            with open(upload_path(up["id"]), "rb") as f:
                raw = f.read(20 * MB)
            text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace") if b"\x00" not in raw[:1000] else ""
            return import_contacts(user, text) if d["what"] == "contacts" else import_events(user, text)
        finally:
            file_action(user, {"do": "delete", "refs": ["u:" + up["id"]]})
    target = str(d.get("folder") or "auto")
    if target != "auto" and not folder_ok(user, target):
        raise Refuse(tr("That folder no longer exists."))
    with lock:
        if user in importing:
            raise Refuse(tr("An import is already running."))
        importing[user] = {"n": 0, "same": 0, "bad": 0, "error": "", "done": False}
    threading.Thread(target=import_mail, args=(user, dict(up), target), daemon=True).start()
    return {}


def export_names(user):
    return {"inbox": tr("Inbox"), "archive": tr("Archive"), "sent": tr("Sent"), "spam": tr("Spam"), "trash": tr("Trash")} | \
        {r["id"]: safe_name(r["name"]) or r["id"] for r in rows("SELECT id,name FROM folders WHERE user=? AND files=0", user)}


class Outward:
    """Lets zipfile write straight to the browser, so an export never needs free space on the phone."""
    def __init__(self, w):
        self.w = w

    def write(self, b):
        self.w.write(b)
        return len(b)

    def flush(self):
        self.w.flush()


def send_export(app, user, q):
    what, stamp_ = q.get("what", "zip"), time.strftime("%Y-%m-%d")
    if what == "contacts":
        return app.respond(200, write_vcards(user), "text/vcard; charset=utf-8", headers=[app.disposition("attachment", f"contactos-{stamp_}.vcf")])
    if what == "calendar":
        return app.respond(200, write_ics(rows("SELECT * FROM events WHERE user=?", user)), "text/calendar; charset=utf-8", headers=[app.disposition("attachment", f"calendario-{stamp_}.ics")])
    names = export_names(user)
    if what == "mbox":
        folder = q.get("f", "inbox")
        if folder not in names:
            raise Refuse(tr("That folder no longer exists."))
        app.close_connection = True
        app.head(200, "application/mbox", headers=[app.disposition("attachment", f"{names[folder]}.mbox")])
        for r in rows("SELECT user,key FROM msgs WHERE user=? AND folder=? ORDER BY ts", user, folder):
            m = get_msg(user, r["key"])
            raw = read_raw(m) if m else None
            if raw is not None:
                raw = re.sub(rb"(?m)^(>*From )", rb">\1", raw.replace(b"\r\n", b"\n"))
                app.wfile.write(f"From {re.sub(r'[^!-~]', '', m['faddr']) or 'MAILER-DAEMON'} {time.asctime(time.gmtime(m['ts']))}\n".encode() + raw + (b"\n" if raw.endswith(b"\n") else b"\n\n"))
        return None
    app.close_connection = True
    app.head(200, "application/zip", headers=[app.disposition("attachment", tr("mail-{0}-{1}.zip", user, stamp_))])
    with zipfile.ZipFile(Outward(app.wfile), "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        z.writestr("contactos.vcf", write_vcards(user))
        z.writestr("calendario.ics", write_ics(rows("SELECT * FROM events WHERE user=?", user)))
        for r in rows("SELECT key FROM msgs WHERE user=? ORDER BY ts", user):
            m = get_msg(user, r["key"])
            raw = read_raw(m) if m else None
            if raw is not None:
                z.writestr(f"{names.get(m['folder'], tr('Archive'))}/{time.strftime('%Y-%m-%d', time.localtime(m['ts']))} {(safe_name(m['subject']) or tr('message'))[:60]} {m['key'][-20:-6]}.eml", raw)
        for u in rows("SELECT * FROM uploads WHERE user=? AND drive=1", user):
            if os.path.exists(upload_path(u["id"])):
                z.write(upload_path(u["id"]), tr("Files/{0} {1}", u['id'][:6], u['name']))
    return None


# ---- the web server's extra doors ----

def feed_action(user, d):
    """A secret address other calendar apps can read (Google Calendar, a phone). Making a new one closes the old."""
    old = meta("feedof:" + user)
    if old:
        run("DELETE FROM meta WHERE k IN (?,?)", "feed:" + old, "feedof:" + user)
    if d.get("on"):
        token = secrets.token_urlsafe(24)
        meta("feed:" + token, user)
        meta("feedof:" + user, token)
        return {"feed": token}
    return {"feed": ""}


def preview(user, q):
    got = file_bytes(user, q.get("ref"))
    if not got:
        raise Refuse(tr("The file is no longer here."))
    seen = look_inside(got[0], got[2])
    if not seen:
        raise Refuse(tr("I couldn't read this file."))
    return seen


GETS = {"contacts": lambda u, q: contact_list(u), "calendar": calendar_view, "tasks": lambda u, q: task_list(u), "newsletters": lambda u, q: newsletters(u), "preview": preview,
        "pushkey": lambda u, q: {"key": vapid()[1]}}
POSTS = {"contact": contact_action, "event": event_action, "task": task_action, "note": note_action, "alias": alias_action, "invite": answer_invite, "push": push_action,
         "unsubscribe": unsubscribe, "sweep": sweep, "import": start_import, "try": try_filter, "feed": feed_action,
         "follow": lambda u, d: follow(u, str(d.get("key") or ""), d.get("days"))}


def follow(user, key, days):
    run("DELETE FROM followups WHERE user=? AND key=?", user, key)
    if get_msg(user, key) and days in (1, 2, 3, 5, 7, 14):
        run("INSERT INTO followups VALUES(?,?,?,0)", user, key, time.time() + days * 86400)
    return {}
