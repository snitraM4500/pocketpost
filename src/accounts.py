

# ---------- accounts: administrator, recovery, two-step sign-in ----------
# Everything about signing in lives in accounts.json, next to the password, so losing the index never weakens an account.

steps = {}            # a sign-in or a recovery half way through: token -> what is known so far
sudo = {}             # session id -> until when this window may manage accounts without asking the password again
asked = {}            # account (or "*" for everyone) -> when recovery codes were asked for
pending = {}          # account -> authenticator secret, or recovery address, waiting for its first right code
RESERVED = ("postmaster", "abuse", "hostmaster", "webmaster", "mailer-daemon")


def change_account(user, **new):
    """Change some fields of one account. None removes a field."""
    with lock:
        accounts = load_accounts()
        if user not in accounts:
            raise Refuse(tr("This account no longer exists."))
        accounts[user] = {k: v for k, v in {**accounts[user], **new}.items() if v is not None}
        save_accounts(accounts)
        return accounts[user]


def set_password(user, password, must=False):
    if len(password) < 8:
        raise Refuse(tr("The password needs at least 8 characters."))
    if len(password) > 200:
        raise Refuse(tr("The password is too long."))
    salt, digest = hash_pw(password)
    change_account(user, salt=salt, hash=digest, must=True if must else None)
    run("DELETE FROM pushes WHERE user=?", user)


def is_admin(user):
    a = load_accounts().get(user) or {}
    return bool(a.get("admin") and not a.get("off"))


def ensure_admin():
    """Somebody has to be able to open the accounts page: the owner of the domain, or the only account there is."""
    accounts = load_accounts()
    if not accounts or any(a.get("admin") for a in accounts.values()):
        return next((u for u, a in accounts.items() if a.get("admin")), "")
    owner = sorted((u for u in accounts if len(u) > 2 and DOMAIN.startswith(u)), key=len)
    who = owner[-1] if owner else next(iter(accounts)) if len(accounts) == 1 else ""
    if who:
        change_account(who, admin=True)
    return who


def prepare_account(user):
    for name in SYSTEM:
        folder_dir(user, name)
    if not meta("tags:" + user):
        meta("tags:" + user, "1")
        for i, (name, color) in enumerate(first_tags()):
            run("INSERT INTO folders VALUES(?,?,?,?,2,?)", user, "t-" + secrets.token_hex(5), name, color, i)


def sign_out(user, but=""):
    run("DELETE FROM sessions WHERE user=? AND id<>?", user, but)
    run("DELETE FROM pushes WHERE user=?", user)


def local_note(user, subject, text):
    """A message this server writes straight into the inbox: it works even when nothing can be sent."""
    m = EmailMessage(policy=email.policy.SMTP)
    m["From"] = tr("Mail <postmaster@{0}>", DOMAIN)
    m["To"] = f"{user}@{DOMAIN}"
    m["Subject"] = subject
    m["Date"] = email.utils.formatdate(localtime=True)
    m["Message-ID"] = email.utils.make_msgid(domain=DOMAIN)
    m["Auto-Submitted"] = "auto-generated"
    m.set_content(text)
    try:
        raw = m.as_bytes()
        key, rel = store_mail(user, "inbox", raw)
        index_mail(user, "inbox", key, rel, raw, time.time())
        tell(user, "change")
    except Exception:
        traceback.print_exc()


def mail_code(to, subject, code, why):
    """A code to an address outside this server, sent at once and never kept among the sent messages."""
    m = EmailMessage(policy=email.policy.SMTP)
    m["From"] = tr("Mail <no-reply@{0}>", DOMAIN)
    m["To"] = to
    m["Subject"] = subject
    m["Date"] = email.utils.formatdate(localtime=True)
    m["Message-ID"] = email.utils.make_msgid(domain=DOMAIN)
    m["Auto-Submitted"] = "auto-generated"
    m.set_content(tr("{0}\n\nCode: {1}\n\nIt works for 15 minutes. If you didn't ask for it, ignore this message and don't give it to anyone.\n", why, code))
    deliver(m, [to])


def masked(addr):
    name, _, dom = addr.partition("@")
    return f"{name[:1]}{'•' * min(6, max(2, len(name) - 1))}@{dom}"


# ---- the authenticator (RFC 6238, what Google Authenticator and the others use) ----

def totp_at(secret, n):
    mac = hmac.new(base64.b32decode(secret), n.to_bytes(8, "big"), hashlib.sha1).digest()
    at = mac[-1] & 15
    return f"{(int.from_bytes(mac[at:at + 4], 'big') & 0x7FFFFFFF) % 1000000:06}"


def totp_step(secret, code, after=0):
    """The 30-second step a code belongs to, allowing one step of clock difference, or 0. Never the same step twice."""
    now, code = int(time.time()) // 30, re.sub(r"[^0-9]", "", str(code))
    return next((n for n in (now, now - 1, now + 1) if n > after and hmac.compare_digest(totp_at(secret, n), code)), 0) if len(code) == 6 else 0


def code_hash(code):
    return hashlib.sha256(re.sub(r"[^a-z0-9]", "", str(code).lower()).encode()).hexdigest()


def new_backup_codes(user):
    codes = ["".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10)) for _ in range(10)]
    change_account(user, backup=[code_hash(c) for c in codes])
    return [f"{c[:5]}-{c[5:]}" for c in codes]


def second_step_ok(user, code):
    """An authenticator code, or one of the backup codes, which then stops working."""
    with lock:
        a = load_accounts().get(user) or {}
        if not a.get("totp"):
            return True
        n = totp_step(a["totp"], code, a.get("totp_last", 0))
        if n:
            change_account(user, totp_last=n)
            return True
        h = code_hash(code)
        if h in a.get("backup", []):
            left = [x for x in a["backup"] if x != h]
            change_account(user, backup=left)
            local_note(user, tr("You used a backup code"), tr("Somebody signed in to your account with a backup code. {0} left.\n\nIf it wasn't you, change your password now in Settings.", len(left)))
            return True
    return False


# ---- a QR code, drawn here because the page may not load anything from outside ----

QR = ((26, 1, 19, ()), (44, 1, 34, (6, 18)), (70, 1, 55, (6, 22)), (100, 1, 80, (6, 26)), (134, 1, 108, (6, 30)), (172, 2, 68, (6, 34)))   # total, blocks, data per block, alignment


def qr_rows(text):
    """Rows of 0/1 for a short text: byte mode, error correction L, versions 1 to 6."""
    data = text.encode()
    v = next((i for i, (_, b, d, _) in enumerate(QR) if len(data) + 2 <= b * d), None)
    if v is None:
        raise Refuse(tr("The name is too long for a QR code."))
    total, blocks, per, align = QR[v]
    size = 21 + 4 * v
    bits = "0100" + f"{len(data):08b}" + "".join(f"{b:08b}" for b in data)
    bits = (bits + "0000")[:blocks * per * 8]
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [(0xEC, 0x11)[i % 2] for i in range(blocks * per - len(words))]
    exp, x = [0] * 512, 1
    for i in range(255):
        exp[i] = exp[i + 255] = x
        x = x << 1 ^ (0x11D if x & 128 else 0)
    log = {exp[i]: i for i in range(255)}
    mul = lambda a, b: exp[log[a] + log[b]] if a and b else 0
    n = total // blocks - per
    gen = [1]
    for i in range(n):
        gen = [a ^ mul(b, exp[i]) for a, b in zip(gen + [0], [0] + gen)]
    parts, checks = [words[i * per:(i + 1) * per] for i in range(blocks)], []
    for p in parts:
        rest = p + [0] * n
        for i in range(per):
            k = rest[i]
            for j in range(n + 1):
                rest[i + j] ^= mul(gen[j], k)
        checks.append(rest[per:])
    stream = "".join(f"{b:08b}" for group in (parts, checks) for col in zip(*group) for b in col) + "0" * 7
    m = [[None] * size for _ in range(size)]
    for cy, cx in ((3, 3), (3, size - 4), (size - 4, 3)):
        for y in range(cy - 4, cy + 5):
            for x in range(cx - 4, cx + 5):
                if 0 <= y < size and 0 <= x < size:
                    m[y][x] = int(max(abs(y - cy), abs(x - cx)) not in (2, 4))
    for cy in align:
        for cx in align:
            if m[cy][cx] is None:
                for y in range(cy - 2, cy + 3):
                    for x in range(cx - 2, cx + 3):
                        m[y][x] = int(max(abs(y - cy), abs(x - cx)) != 1)
    for i in range(8, size - 8):
        m[6][i] = m[i][6] = 1 - i % 2
    spots = [[(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)],
             [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]]
    for s in spots:
        for y, x in s:
            m[y][x] = 0
    m[size - 8][8] = 1
    free, up = [], True
    for right in (c for c in range(size - 1, 0, -2)):
        right -= right <= 6
        for y in range(size - 1, -1, -1) if up else range(size):
            free += [(y, x) for x in (right, right - 1) if m[y][x] is None]
        up = not up
    masks = (lambda y, x: (y + x) % 2, lambda y, x: y % 2, lambda y, x: x % 3, lambda y, x: (y + x) % 3, lambda y, x: (y // 2 + x // 3) % 2,
             lambda y, x: y * x % 2 + y * x % 3, lambda y, x: (y * x % 2 + y * x % 3) % 2, lambda y, x: ((y + x) % 2 + y * x % 3) % 2)
    best = None
    for k, mask in enumerate(masks):
        g = [r[:] for r in m]
        for (y, x), b in zip(free, stream):
            g[y][x] = int(b) ^ (mask(y, x) == 0)
        f = r = (1 << 3 | k) << 10
        for i in range(14, 9, -1):
            if r >> i & 1:
                r ^= 0x537 << (i - 10)
        f = (f | r) ^ 0x5412
        for s in spots:
            for i, (y, x) in enumerate(s):
                g[y][x] = f >> (14 - i) & 1
        lines = ["".join(map(str, r)) for r in g] + ["".join(map(str, c)) for c in zip(*g)]
        cost = sum(len(r[0]) - 2 for l in lines for r in re.finditer(r"0{5,}|1{5,}", l)) + 40 * sum(l.count("10111010000") + l.count("00001011101") for l in lines) + \
            3 * sum(g[y][x] == g[y + 1][x] == g[y][x + 1] == g[y + 1][x + 1] for y in range(size - 1) for x in range(size - 1)) + \
            10 * int(abs(sum(map(sum, g)) / size / size - .5) * 20)
        if best is None or cost < best[0]:
            best = (cost, lines[:size])
    return best[1]


def qr_svg(text):
    rows_ = qr_rows(text)
    n = len(rows_) + 8
    path = "".join(f"M{x + 4} {y + 4}h1v1h-1z" for y, r in enumerate(rows_) for x, c in enumerate(r) if c == "1")
    return "data:image/svg+xml;base64," + base64.b64encode(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h{n}v{n}H0z"/><path d="{path}"/></svg>'.encode()).decode()


# ---- each person's own security page ----

def security_view(user):
    a = load_accounts().get(user) or {}
    return {"totp": bool(a.get("totp")), "backup": len(a.get("backup", [])), "recovery": a.get("recovery", ""), "recoveryOk": bool(a.get("recovery_ok"))}


def ask_password_again(user, d):
    App.brake(user)
    if not check_pw(user, str(d.get("password", ""))):
        App.missed(user)
        raise Refuse(tr("The password isn't right."))


def outside_address(v):
    addr = line(v, 254)
    if not ADDR_RE.fullmatch(addr) or not addr.isascii():
        raise Refuse(tr("The recovery email isn't right."))
    if addr.lower().rpartition("@")[2] == DOMAIN.lower():
        raise Refuse(tr("Use an email outside {0}, for example a Gmail one: if you lose your password, you can't open this one.", DOMAIN))
    return addr


def may_ask(key, each=3, everyone=30):
    """At most so many codes an hour, for one account and in all, so nobody uses up the day's sending."""
    now = time.time()
    with lock:
        for k, most in ((key, each), ("*", everyone)):
            asked[k] = [t for t in asked.get(k, []) if t > now - 3600]
            if len(asked[k]) >= most:
                return False
        asked[key].append(now)
        asked["*"].append(now)
        for k in [k for k, v in asked.items() if not v or v[-1] < now - 3600]:
            del asked[k]
    return True


def security_action(user, d):
    do = d.get("do")
    if do == "totp-start":
        ask_password_again(user, d)
        secret = base64.b32encode(secrets.token_bytes(20)).decode()
        pending["totp:" + user] = (secret, time.time() + 900)
        url = f"otpauth://totp/{quote(tr('Mail') + ':' + user + '@' + DOMAIN)}?secret={secret}&issuer={quote(tr('Mail'))}"
        try:
            qr = qr_svg(url)
        except Refuse:
            qr = ""
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, 32, 4)), "url": url, "qr": qr}
    if do == "totp-on":
        secret, until = pending.get("totp:" + user, ("", 0))
        if until < time.time():
            raise Refuse(tr("That took too long. Start again."))
        App.brake("2fa:" + user)
        n = totp_step(secret, d.get("code"))
        if not n:
            App.missed("2fa:" + user)
            raise Refuse(tr("The code isn't right. Check that your phone's clock is set automatically and use the code showing now."))
        pending.pop("totp:" + user, None)
        change_account(user, totp=secret, totp_last=n)
        return {"codes": new_backup_codes(user), **security_view(user)}
    if do in ("totp-off", "codes"):
        ask_password_again(user, d)
        if do == "codes":
            if not load_accounts()[user].get("totp"):
                raise Refuse(tr("The authenticator is off."))
            return {"codes": new_backup_codes(user), **security_view(user)}
        App.brake("2fa:" + user)
        if not second_step_ok(user, d.get("code")):
            App.missed("2fa:" + user)
            raise Refuse(tr("The code isn't right."))
        change_account(user, totp=None, totp_last=None, backup=None)
        return security_view(user)
    if do == "recovery":
        ask_password_again(user, d)
        if not line(d.get("addr")):
            change_account(user, recovery=None, recovery_ok=None)
            return security_view(user)
        addr = outside_address(d.get("addr"))
        if not can_send():
            raise Refuse(tr("Sending is not set up on the server, so the email can't be confirmed."))
        if not may_ask("set:" + user, 5):
            raise Refuse(tr("You asked for too many codes. Try again in an hour."))
        code = f"{secrets.randbelow(1000000):06}"
        try:
            mail_code(addr, tr("Confirm your recovery email"), code, tr("This address was chosen to recover the account {0}@{1}.", user, DOMAIN))
        except Exception as e:
            raise Refuse(why_failed(e))
        pending["rec:" + user] = (addr, code, time.time() + 900)
        return {"sent": masked(addr)}
    if do == "recovery-ok":
        addr, code, until = pending.get("rec:" + user, ("", "", 0))
        App.brake("rec:" + user)
        if until < time.time() or not hmac.compare_digest(re.sub(r"[^0-9]", "", str(d.get("code", ""))), code):
            App.missed("rec:" + user)
            raise Refuse(tr("The code isn't right, or it has expired."))
        pending.pop("rec:" + user, None)
        change_account(user, recovery=addr, recovery_ok=True)
        return security_view(user)
    raise Refuse(tr("Unknown action."))


# ---- the administrator's page ----

class NeedPassword(Refuse):
    pass


def temporary_password():
    return "-".join("".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(4)) for _ in range(3))


def accounts_view():
    out = []
    for u, a in load_accounts().items():
        r = one("SELECT COUNT(*) n, COALESCE(SUM(size),0) s FROM msgs WHERE user=?", u)
        out.append({"user": u, "addr": f"{u}@{DOMAIN}", "name": get_settings(u)["name"], "admin": bool(a.get("admin")), "off": bool(a.get("off")), "totp": bool(a.get("totp")), "must": bool(a.get("must")),
                    "recovery": masked(a["recovery"]) if a.get("recovery") else "", "recoveryOk": bool(a.get("recovery_ok")), "n": r["n"], "size": r["s"] + one("SELECT COALESCE(SUM(size),0) n FROM uploads WHERE user=?", u)["n"],
                    "last": float(meta("last:" + u) or 0), "got": float(meta("got:" + u) or 0), "aliases": [x["addr"] for x in alias_view(u)]})
    return {"accounts": sorted(out, key=lambda x: x["user"]), "canSend": can_send()}


def need_admin(user, q=None):
    if not is_admin(user):
        raise Refuse(tr("Only the administrator can do this."))
    return accounts_view()


def admin_action(s, d):
    user, do, who = s["user"], d.get("do"), line(d.get("user"), 64).lower()
    need_admin(user)
    if do == "unlock":
        ask_password_again(user, d)
        sudo[s["id"]] = time.time() + 600
        return {}
    if sudo.get(s["id"], 0) < time.time():
        raise NeedPassword(tr("Confirm your password."))
    if do == "create":
        who = who.split("@")[0]
        if not USER_RE.match(who):
            raise Refuse(tr("Use lowercase letters without accents, numbers, dot, hyphen or _."))
        password, must = str(d.get("password") or ""), not d.get("password") or bool(d.get("must"))
        password = password or temporary_password()
        if len(password) < 8 or len(password) > 200:
            raise Refuse(tr("The password needs at least 8 characters."))
        recovery = outside_address(d["recovery"]) if line(d.get("recovery")) else None
        salt, digest = hash_pw(password)
        with lock:
            accounts = load_accounts()
            if who in accounts:
                raise Refuse(tr("There is already an account with that name."))
            if who in RESERVED or one("SELECT 1 FROM aliases WHERE name=?", who):
                raise Refuse(tr("That address is already in use."))
            if os.path.exists(os.path.join(HOME, who)):
                raise Refuse(tr("There is old mail kept under that name on the server (~/mail/{0}). Choose another name.", who))
            if len(accounts) >= 200:
                raise Refuse(tr("You already have 200 accounts."))
            accounts[who] = {k: v for k, v in {"salt": salt, "hash": digest, "must": must, "recovery": recovery}.items() if v}
            save_accounts(accounts)
        meta("lang:" + who, speaking.lang)        # a guess, until their own browser says
        prepare_account(who)
        if line(d.get("name")):
            clean_settings(who, {"name": line(d["name"], 80)})
        with in_language_of(who):
            local_note(who, tr("Welcome to your mail"), tr("Your address is {0}@{1}.\n\nIn Settings, Security, confirm a recovery email: that is how you get back in if you lose your password. You can also turn on the authenticator there.", who, DOMAIN))
        return {**accounts_view(), "password": password, "user": who}
    accounts = load_accounts()
    a = accounts.get(who)
    if not a:
        raise Refuse(tr("This account no longer exists."))
    last_admin = a.get("admin") and not a.get("off") and sum(bool(x.get("admin") and not x.get("off")) for x in accounts.values()) == 1
    if do in ("off", "delete", "unadmin") and (last_admin or who == user):
        raise Refuse(tr("You can't do this to your own account.") if who == user else tr("There has to be at least one administrator."))
    extra = {}
    if do == "reset":
        if who == user:
            raise Refuse(tr("Change your own in Settings, Password."))
        password = temporary_password()
        set_password(who, password, must=True)
        sign_out(who)
        with in_language_of(who):
            local_note(who, tr("The administrator gave you a new password"), tr("Your password was reset by {0}@{1}. Open sessions were ended.", user, DOMAIN))
        extra = {"password": password, "user": who}
    elif do == "off":
        change_account(who, off=True)
        sign_out(who)
    elif do == "on":
        change_account(who, off=None)
    elif do == "admin":
        change_account(who, admin=True)
    elif do == "unadmin":
        change_account(who, admin=None)
    elif do == "no2fa":
        change_account(who, totp=None, totp_last=None, backup=None)
        with in_language_of(who):
            local_note(who, tr("The authenticator was turned off"), tr("{0}@{1} turned off two-step sign-in for your account. You can turn it on again in Settings, Security.", user, DOMAIN))
    elif do == "signout":
        sign_out(who, s["id"])
    elif do == "test":
        if not can_send():
            raise Refuse(tr("Sending is not set up on the server, so this can't be tested."))
        meta("got:" + who, "0")
        queue_system(user, [{"name": "", "addr": f"{who}@{DOMAIN}"}], tr("Receiving test"), tr("<p>If you are reading this, this address receives mail from outside.</p>"), auto=True)
    elif do == "delete":
        if line(d.get("confirm")).lower() != who:
            raise Refuse(tr("Type the account's name to confirm."))
        delete_account(who)
    else:
        raise Refuse(tr("Unknown action."))
    return {**accounts_view(), **extra}


def delete_account(who):
    """The account goes; its messages stay on the phone, set aside where no new account with that name can see them."""
    if importing.get(who):
        raise Refuse(tr("An import is running in this account. Try again in a moment."))
    with lock:
        accounts = load_accounts()
        accounts.pop(who, None)
        save_accounts(accounts)
        for r in rows("SELECT id FROM uploads WHERE user=?", who):
            if os.path.exists(upload_path(r["id"])):
                os.remove(upload_path(r["id"]))
        for t in [r["name"] for r in rows("SELECT name FROM sqlite_master WHERE type='table'")]:
            if "user" in {c["name"] for c in rows(f"PRAGMA table_info({t})")}:
                run(f"DELETE FROM {t} WHERE user=?", who)
        feed = meta("feedof:" + who)
        for k in ["tags:" + who, "lang:" + who, "last:" + who, "got:" + who, "feedof:" + who] + (["feed:" + feed] if feed else []):
            run("DELETE FROM meta WHERE k=?", k)
        if os.path.isdir(os.path.join(HOME, who)):
            aside = os.path.join(APPDIR, "removed-accounts")
            os.makedirs(aside, mode=0o700, exist_ok=True)
            os.rename(os.path.join(HOME, who), os.path.join(aside, f"{who}-{time.strftime('%Y%m%d-%H%M%S')}"))


# ---- signing in, one page at a time, without any script ----

LETTER = ('<!doctype html><html lang="%%LANG%%"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><title>%s</title>'
          '<link rel="icon" href="/assets/icon.svg"><link rel="stylesheet" href="/assets/app.css"></head><body class="login"><main><form method="post" action="/signin" class="letter">'
          '<img class="mark" src="/assets/icon.svg" alt=""><h1>%s</h1>%s%s<input type="hidden" name="t" value="%s">%s<button class="btn primary wide">%s</button><p class="alt"><a href="/">{{Back to sign in}}</a></p></form></main></body></html>')


def field(name, label, **more):
    more = {"type": "text", "required": "", **more}
    return f'<label for="{name}">{label}</label><input id="{name}" name="{name}" ' + " ".join(f'{k.replace("_", "-")}="{v}"' if v != "" else k for k, v in more.items()) + ">"


def step_page(kind, token="", error="", st=None):
    code = dict(inputmode="numeric", autocomplete="one-time-code", autofocus="", maxlength="12", autocapitalize="none", spellcheck="false")
    title, text, fields, button = {
        "ask": (tr("Recover your account"), tr("We send a code to the recovery email you confirmed in settings."), field("user", tr("User"), autocomplete="username", autocapitalize="none", spellcheck="false", autofocus=""), tr("Send code")),
        "mail": (tr("Check your other email"), tr("If that account exists and has a confirmed recovery email, the code is on its way. If it doesn't arrive, ask the administrator for a new password."), field("code", tr("6-digit code"), **code), tr("Continue")),
        "totp": (tr("Authenticator code"), tr("Open the app on your phone and type the 6-digit code. Without your phone, use a backup code."), field("code", tr("Code"), **{**code, "inputmode": "text"}), tr("Sign in")),
        "new": (tr("Choose a new password"), tr("8 characters or more. Your other devices will have to sign in again."), '<input type="text" autocomplete="username" value="%s" hidden>' % html.escape((st or {}).get("user", "")) +
                field("a", tr("New password"), type="password", autocomplete="new-password", minlength="8", maxlength="200", autofocus="") + field("b", tr("Repeat the new one"), type="password", autocomplete="new-password", minlength="8", maxlength="200"), tr("Save and sign in")),
    }[kind]
    return fill(LETTER).replace("%%LANG%%", speaking.lang) % (title, title, f'<p class="sub">{text}</p>', f'<p class="err" role="alert">{html.escape(error)}</p>' if error else "", html.escape(token), fields, button)


def start_step(user, need, stay=False, **more):
    """need: the pages still to pass, in order."""
    now = time.time()
    with lock:
        for k in [k for k, v in steps.items() if v["until"] < now]:
            del steps[k]
        while len(steps) >= 2000:
            del steps[next(iter(steps))]
        token = secrets.token_urlsafe(24)
        steps[token] = {"user": user, "need": need, "stay": stay, "until": now + 900, "tries": 0, "mark": pw_mark(user), **more}
    return token


def sign_in(app, user, stay):
    life = SESSION_LONG if stay else SESSION_SHORT
    token = secrets.token_urlsafe(32)
    run("INSERT INTO sessions VALUES(?,?,?,?,?)", hashlib.sha256(token.encode()).hexdigest(), user, secrets.token_urlsafe(16), pw_mark(user), time.time() + life)
    meta("last:" + user, str(time.time()))
    app.send_response(303)
    app.send_header("Location", "/")
    app.send_header("Content-Length", "0")
    app.send_header("Set-Cookie", f"sid={token}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age={life}")
    app.end_headers()


def after_password(app, user, stay):
    """The password is right. What else does this account ask for?"""
    a = load_accounts()[user]
    need = (["totp"] if a.get("totp") else []) + (["new"] if a.get("must") else [])
    if not need:
        return sign_in(app, user, stay)
    token = start_step(user, need, stay)
    app.respond(200, step_page(need[0], token, st={"user": user}))


def send_recovery(token, user):
    st = steps.get(token)
    a = load_accounts().get(user) or {}
    if not st or a.get("off") or not a.get("recovery_ok") or not can_send() or not may_ask("get:" + user):
        return
    speaking.lang = lang_of(user)
    code = f"{secrets.randbelow(1000000):06}"
    st["code"] = code
    try:
        mail_code(a["recovery"], tr("Code to recover your account"), code, tr("Somebody asked to recover the account {0}@{1}.", user, DOMAIN))
        print(f"Recovery code sent  user={user}", flush=True)
    except Exception as e:
        print(f"RECOVERY FAILED  user={user}  error={e!r}", flush=True)


def entering(app, f):
    """POST /signin: the pages after the password, and the ones for who forgot it."""
    token = f.get("t", "")
    if "user" in f and not token:
        user = f["user"].strip().lower().split("@")[0][:64]
        token = start_step(user, ["mail", "new"], code="", recovering=True)
        threading.Thread(target=send_recovery, args=(token, user), daemon=True).start()      # the answer takes the same time for a name that doesn't exist
        return app.respond(200, step_page("mail", token))
    st = steps.get(token)
    if not st or st["until"] < time.time() or st["mark"] != pw_mark(st["user"]):
        steps.pop(token, None)
        return app.respond(400, step_page("ask", error=tr("That took too long. Start again.")))
    user, kind = st["user"], st["need"][0]
    wrong = lambda why, code=400: app.respond(code, step_page(kind, token, why, st))
    if kind in ("mail", "totp"):
        key = ("rec:" if kind == "mail" else "2fa:") + user
        try:
            app.brake(key)
        except Refuse as e:
            return wrong(str(e), 429)
        given = f.get("code", "")
        if kind == "mail":
            good = bool(st["code"]) and hmac.compare_digest(re.sub(r"[^0-9]", "", given), st["code"])
        else:
            good = second_step_ok(user, given)
        if not good:
            app.missed(key)
            return wrong(tr("The code isn't right."), 401)
        with lock:
            failed.pop(key, None)
        st["code"] = ""
        if kind == "mail" and load_accounts()[user].get("totp"):
            st["need"].insert(1, "totp")              # the email proves one thing, the authenticator still proves the other
    elif kind == "new":
        if f.get("a", "") != f.get("b", ""):
            return wrong(tr("The two passwords are not the same."))
        if check_pw(user, f.get("a", "")):
            return wrong(tr("Choose one different from the last."))
        try:
            set_password(user, f.get("a", ""))
        except Refuse as e:
            return wrong(str(e))
        sign_out(user)
        st["mark"] = pw_mark(user)
        with lock:
            failed.pop(user, None)
        if st.get("recovering"):
            local_note(user, tr("Your password was changed"), tr("A new password was chosen with a code sent to your recovery email.\n\nIf it wasn't you, change it now and check that the recovery email is still yours."))
    st["need"].pop(0)
    if st["need"]:
        return app.respond(200, step_page(st["need"][0], token, st=st))
    steps.pop(token, None)
    sign_in(app, user, st["stay"])


GETS["accounts"] = need_admin
GETS["security"] = lambda u, q: security_view(u)
POSTS["security"] = security_action
