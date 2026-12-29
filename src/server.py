#!/usr/bin/env python3
"""
PocketPost - a complete webmail server in one file (Python standard library only).

Mail stays in plain Maildir folders (~/mail/<user>/<folder>), which any other mail program can read.
A small SQLite index in ~/mail/.app makes lists, search and the files page fast.

Commands
  python mail_app.py setup              first time: asks for the domain and the first account, writes ~/mail/env.sh
  python mail_app.py serve              start the server (after: source ~/mail/env.sh)
  python mail_app.py install            update: put this file in place of ~/mail_app.py and restart the inbox
  python mail_app.py adduser alice      create an account (asks for a password)
  python mail_app.py passwd  alice      change a password (signs that account out everywhere)
  python mail_app.py deluser alice      remove an account (keeps the mail files)
  python mail_app.py admin   alice      let an account manage the others
  python mail_app.py no2fa   alice      switch off two-step sign-in for whoever lost the phone and the backup codes
  python mail_app.py users              list accounts

Environment variables (~/mail/env.sh, written by setup)
  MAIL_SECRET, MAIL_DOMAIN, SMTP_LOGIN, SMTP_KEY
  optional: MAIL_HOME (~/mail), MAIL_PORT (8025), SMTP_HOST, SMTP_PORT (587)
"""
import base64
import calendar
import email
import email.policy
import email.utils
import getpass
import hashlib
import hmac
import html
import http.client
import io
import ipaddress
import json
import math
import mimetypes
import os
import queue
import re
import secrets
import shlex
import shutil
import signal
import smtplib
import socket
import sqlite3
import ssl
import subprocess
import sys
import tarfile
import threading
import time
import traceback
import unicodedata
import urllib.request
import urllib.error
import zipfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.header import decode_header, make_header
from email.message import EmailMessage
from html.parser import HTMLParser
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlparse
from xml.etree import ElementTree
from zlib import error as zlib_error
from zoneinfo import ZoneInfo

HOME = os.path.expanduser(os.environ.get("MAIL_HOME", "~/mail"))
ACCOUNTS = os.path.join(HOME, "accounts.json")
APPDIR = os.path.join(HOME, ".app")          # account names can't start with a dot
STORE = os.path.join(APPDIR, "files")
PORT = int(os.environ.get("MAIL_PORT", "8025"))
DOMAIN = os.environ.get("MAIL_DOMAIN", "").strip().lower()
SECRET = os.environ.get("MAIL_SECRET", "")
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp-relay.brevo.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_LOGIN = os.environ.get("SMTP_LOGIN") or os.environ.get("BREVO_LOGIN", "")
SMTP_KEY = os.environ.get("SMTP_KEY") or os.environ.get("BREVO_KEY", "")
SMTP_PLAIN = os.environ.get("SMTP_PLAIN") == "1"   # tests only: a local server without TLS or login

MB = 1024 * 1024
MAX_MAIL_BYTES = 26 * MB
MAX_JSON_BYTES = 4 * MB
MAX_ATTACH_BYTES = 14 * MB       # most mail relays take 20 to 25 MB per email; files grow by a third when encoded
MAX_DRIVE_BYTES = 90 * MB        # Cloudflare's free plan cuts uploads at 100 MB
MIN_FREE_BYTES = 300 * MB        # other things may live on the same machine: never fill it
SESSION_SHORT = 12 * 3600
SESSION_LONG = 30 * 86400
KEEP_DAYS = 30                   # spam and trash
UNDO_SECONDS = 8
PAGE = 50
SPAM_LIMIT = 5.0

USER_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,31}$")
ADDR_RE = re.compile(r"[^@\s<>,;\"]+@[^@\s<>,;\"]+\.[^@\s<>,;\"]+")
SYSTEM = ("inbox", "archive", "sent", "spam", "trash")   # folders on disk every account has

lock = threading.RLock()
failed = {}      # user -> (attempts, last_attempt_time)
streams = {}     # user -> set of queues (open browser windows)
wake = threading.Event()


# ---------- database ----------

SCHEMA = """
CREATE TABLE IF NOT EXISTS msgs(
  user TEXT, key TEXT, folder TEXT, path TEXT, tid TEXT, mid TEXT,
  fname TEXT, faddr TEXT, rcpt TEXT, subject TEXT, snippet TEXT, ftext TEXT,
  ts REAL, sts REAL, size INTEGER, seen INTEGER, star INTEGER, replied INTEGER, natt INTEGER,
  auth TEXT DEFAULT '', score REAL DEFAULT 0, why TEXT DEFAULT '[]', code TEXT DEFAULT '',
  moved REAL DEFAULT 0, snooze REAL DEFAULT 0, trained TEXT DEFAULT '',
  PRIMARY KEY(user, key));
CREATE INDEX IF NOT EXISTS msgs_folder ON msgs(user, folder, sts);
CREATE INDEX IF NOT EXISTS msgs_tid ON msgs(user, tid);
CREATE TABLE IF NOT EXISTS refs(user TEXT, mid TEXT, tid TEXT, PRIMARY KEY(user, mid));
CREATE TABLE IF NOT EXISTS files(
  user TEXT, key TEXT, part INTEGER, name TEXT, ctype TEXT, kind TEXT, size INTEGER,
  PRIMARY KEY(user, key, part));
CREATE TABLE IF NOT EXISTS uploads(
  id TEXT PRIMARY KEY, user TEXT, name TEXT, ctype TEXT, kind TEXT, size INTEGER, ts REAL, drive INTEGER);
CREATE TABLE IF NOT EXISTS places(user TEXT, ref TEXT, folder TEXT, PRIMARY KEY(user, ref));
CREATE TABLE IF NOT EXISTS folders(
  user TEXT, id TEXT, name TEXT, color TEXT, files INTEGER, pos REAL, PRIMARY KEY(user, id));
CREATE TABLE IF NOT EXISTS drafts(
  id TEXT PRIMARY KEY, user TEXT, data TEXT, ts REAL, state TEXT, due REAL, error TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS settings(user TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS senders(user TEXT, addr TEXT, rule TEXT, PRIMARY KEY(user, addr));
CREATE TABLE IF NOT EXISTS tokens(user TEXT, token TEXT, spam INTEGER, ham INTEGER, PRIMARY KEY(user, token));
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, user TEXT, csrf TEXT, pw TEXT, expires REAL);
"""

_db = None


def open_db():
    global _db
    os.makedirs(STORE, mode=0o700, exist_ok=True)
    os.chmod(APPDIR, 0o700)
    path = os.path.join(APPDIR, "mail.db")
    _db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    os.chmod(path, 0o600)
    _db.row_factory = sqlite3.Row
    _db.execute("PRAGMA journal_mode=WAL")
    _db.execute("PRAGMA synchronous=NORMAL")
    _db.executescript(SCHEMA)


def rows(sql, *args):
    with lock:
        return _db.execute(sql, args).fetchall()


def one(sql, *args):
    with lock:
        return _db.execute(sql, args).fetchone()


def run(sql, *args):
    with lock:
        return _db.execute(sql, args).rowcount


@contextmanager
def atomic():
    """Several writes as one (much faster on a phone, and all or nothing)."""
    with lock:
        if _db.in_transaction:
            yield
            return
        _db.execute("BEGIN")
        try:
            yield
        except BaseException:
            _db.execute("ROLLBACK")
            raise
        _db.execute("COMMIT")


def marks(seq):
    return ",".join("?" * len(seq))


# ---------- languages ----------

LANGS = {}       # filled in by the build from lang/*.json: code -> {"name", "locale", "decimal", "text"}. English is the source.
speaking = threading.local()             # .lang: the language of whoever this thread is answering


def tr(text, *args):
    """The text in the current language. "##" starts a note for translators, {0} {1} are filled from args."""
    lang = LANGS.get(getattr(speaking, "lang", None) or host_lang()) or {"text": {}}
    said = lang["text"].get(text) or text.partition("##")[0]
    return re.sub(r"\{(\d)\}", lambda m: str(args[int(m[1])]), said) if args else said


def pick_lang(wanted):
    """The first known language in a list such as "pt-BR,pt;q=0.9,en"."""
    for code in re.findall(r"[a-z]{2,3}(?=[-_.,;:]|$)", re.sub(r"\s|(?<=[a-z])[-_][a-z0-9-]+", "", str(wanted).lower())):
        if code == "en" or code in LANGS:
            return code
    return ""


def host_lang():
    """What the server itself speaks: MAIL_LANG, else the machine's language."""
    return pick_lang(os.environ.get("MAIL_LANG", "")) or pick_lang(os.environ.get("LC_ALL") or os.environ.get("LANG") or "") or "en"


def lang_of(user):
    """The language someone chose, else the one of the browser they last used."""
    return pick_lang(get_settings(user)["lang"]) or pick_lang(meta("lang:" + user) or "") or host_lang()


@contextmanager
def in_language_of(user):
    before = getattr(speaking, "lang", None)
    speaking.lang = lang_of(user)
    try:
        yield
    finally:
        speaking.lang = before


def page(name):
    """An HTML page from src/, with each {{text}} in the current language."""
    lang = getattr(speaking, "lang", None) or host_lang()
    return fill(ASSETS[name][1].decode()).replace("%LANG%", lang).replace("%DOMAIN%", html.escape(DOMAIN)).replace("%LANGS%", lang_links(lang))


def fill(text):
    return re.sub(r"\{\{(.+?)\}\}", lambda m: html.escape(tr(m[1])), text)


def lang_names():
    return [["en", "English"]] + [[code, x["name"]] for code, x in sorted(LANGS.items(), key=lambda i: i[1]["name"])]


def lang_links(now):
    return '<nav class="langs">' + "".join(f'<a href="/?lang={c}" lang="{c}"{" aria-current=true" if c == now else ""}>{html.escape(n)}</a>' for c, n in lang_names()) + "</nav>"


# ---------- accounts and settings ----------

def load_accounts():
    try:
        with open(ACCOUNTS) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_accounts(accounts):
    os.makedirs(HOME, exist_ok=True)
    tmp = ACCOUNTS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(accounts, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, ACCOUNTS)


def hash_pw(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000)
    return salt, digest.hex()


def check_pw(user, password):
    account = load_accounts().get(user)
    if not account:
        hash_pw(password)  # same delay, so attackers can't tell which users exist
        return False
    return hmac.compare_digest(hash_pw(password, account["salt"])[1], account["hash"])


def pw_mark(user):
    """Changes with the password, so an old session stops working when it does."""
    account = load_accounts().get(user)
    return hashlib.sha256(account["hash"].encode()).hexdigest()[:24] if account and not account.get("off") else None


DEFAULTS = {"name": "", "lang": "", "signature": "", "theme": "auto", "density": "normal", "images": False,
            "notify": False, "sound": True, "undo": UNDO_SECONDS, "spam": True, "rules": [], "templates": [],
            "vacation": {"on": False, "subject": "", "text": "", "from": "", "until": ""}, "quiet": "", "who": "all", "remind": 30}


def get_settings(user):
    r = one("SELECT data FROM settings WHERE user=?", user)
    return {**DEFAULTS, **(json.loads(r["data"]) if r else {})}


def clean_settings(user, new):
    cur = get_settings(user)
    for k, limit in (("name", 80), ("signature", 2000)):
        if k in new:
            cur[k] = str(new[k])[:limit]
    cur["name"] = re.sub(r"[\r\n<>\"]+", " ", cur["name"]).strip()
    if new.get("theme") in ("auto", "light", "dark"):
        cur["theme"] = new["theme"]
    if new.get("density") in ("normal", "compact"):
        cur["density"] = new["density"]
    for k in ("images", "notify", "sound", "spam"):
        if k in new:
            cur[k] = bool(new[k])
    if new.get("undo") in (0, 8, 20, 30):
        cur["undo"] = new["undo"]
    if isinstance(new.get("rules"), list):
        cur["rules"] = [
            {"field": r["field"], "text": str(r["text"])[:200].strip(), "do": r["do"], "folder": str(r.get("folder", ""))[:40]}
            for r in new["rules"][:50] if isinstance(r, dict) and r.get("field") in ("from", "to", "subject", "any")
            and r.get("do") in ("move", "star", "read", "archive", "trash", "tag") and str(r.get("text", "")).strip()]
    if isinstance(new.get("templates"), list):
        cur["templates"] = [{"name": str(t.get("name", ""))[:80], "text": str(t.get("text", ""))[:10000]}
                            for t in new["templates"][:50] if isinstance(t, dict) and str(t.get("name", "")).strip()]
    if "lang" in new:
        cur["lang"] = pick_lang(new["lang"])
    clean_more(user, new, cur)
    run("INSERT OR REPLACE INTO settings VALUES(?,?)", user, json.dumps(cur))
    return cur


# ---------- live updates ----------

def tell(user, kind, **data):
    with lock:
        targets = list(streams.get(user, ()))
    for q in targets:
        try:
            q.put_nowait({"type": kind, **data})
        except queue.Full:
            pass


# ---------- Maildir ----------

def folder_dir(user, name):
    path = os.path.join(HOME, user, name)
    for sub in ("tmp", "new", "cur"):
        os.makedirs(os.path.join(path, sub), mode=0o700, exist_ok=True)
    return path


def folder_ok(user, name):
    return name in SYSTEM or bool(one("SELECT 1 FROM folders WHERE user=? AND id=? AND files=0", user, name))


def file_of(m):
    """The message's file. The index knows where it is; search only if something else moved it."""
    base = os.path.join(HOME, m["user"], m["folder"])
    path = os.path.join(base, m["path"])
    if os.path.exists(path):
        return path
    for sub in ("cur", "new"):
        try:
            for name in os.listdir(os.path.join(base, sub)):
                if name.split(":")[0] == m["key"]:
                    return os.path.join(base, sub, name)
        except FileNotFoundError:
            pass
    return None


def read_raw(m):
    path = file_of(m)
    if not path:
        return None
    with open(path, "rb") as f:
        return f.read()


def place(m, **change):
    """Move a message and/or change its flags. A rename: the file itself is never rewritten."""
    with lock:
        cur = one("SELECT * FROM msgs WHERE user=? AND key=?", m["user"], m["key"])
        if not cur:
            return
        new = dict(cur)
        new.update(change)
        src = file_of(cur)
        if not src:
            run("DELETE FROM msgs WHERE user=? AND key=?", m["user"], m["key"])
            return
        flags = ("F" if new["star"] else "") + ("R" if new["replied"] else "") + ("S" if new["seen"] else "")
        rel = os.path.join("cur", f"{m['key']}:2,{flags}") if flags or cur["path"].startswith("cur") \
            else os.path.join("new", m["key"])
        dst = os.path.join(folder_dir(m["user"], new["folder"]), rel)
        if src != dst:
            os.rename(src, dst)
        new["path"] = rel
        if new["folder"] != cur["folder"]:
            new["moved"] = time.time()
        run("UPDATE msgs SET folder=?,path=?,seen=?,star=?,replied=?,moved=?,snooze=?,sts=? WHERE user=? AND key=?",
            new["folder"], rel, new["seen"], new["star"], new["replied"], new["moved"], new["snooze"], new["sts"],
            m["user"], m["key"])


def store_mail(user, folder, data, flags=""):
    """Write a message safely (tmp, then rename). Returns its key and its path in the folder."""
    base = folder_dir(user, folder)
    key = f"{int(time.time())}.{secrets.token_hex(8)}.phone"
    tmp = os.path.join(base, "tmp", key)
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    rel = os.path.join("cur", f"{key}:2,{flags}") if flags else os.path.join("new", key)
    os.rename(tmp, os.path.join(base, rel))
    return key, rel


def erase(m):
    with lock:
        path = file_of(m)
        if path:
            os.remove(path)
        run("DELETE FROM msgs WHERE user=? AND key=?", m["user"], m["key"])
        for f in rows("SELECT part FROM files WHERE user=? AND key=?", m["user"], m["key"]):
            run("DELETE FROM places WHERE user=? AND ref=?", m["user"], f"m:{m['key']}:{f['part']}")
        run("DELETE FROM files WHERE user=? AND key=?", m["user"], m["key"])
        for t in ("labels", "notes", "followups"):
            run(f"DELETE FROM {t} WHERE user=? AND key=?", m["user"], m["key"])


# ---------- reading a message ----------

def dh(value):
    """Decode a header like =?utf-8?b?...?= into readable text."""
    if not value:
        return ""
    try:
        out = str(make_header(decode_header(str(value))))
    except Exception:
        out = str(value)
    return re.sub(r"\s+", " ", out.encode("utf-8", "replace").decode()).strip()


def parse(raw):
    return email.message_from_bytes(raw)      # the lenient parser: real mail is often malformed


def addresses(value):
    """Decode after splitting, so a comma inside an encoded name can't split an address."""
    return [(dh(n), a.strip()) for n, a in email.utils.getaddresses([str(value or "")]) if a.strip()]


def leaves(msg):
    """Every leaf part in order. An attached email is one part, not opened."""
    out = []

    def walk(p):
        if p.is_multipart() and p.get_content_type() != "message/rfc822":
            for c in p.get_payload():
                walk(c)
        else:
            out.append(p)
    walk(msg)
    return out


def part_bytes(p):
    if p.get_content_type() == "message/rfc822":
        inner = p.get_payload()
        return inner[0].as_bytes() if isinstance(inner, list) and inner else b""
    return p.get_payload(decode=True) or b""


def part_text(p):
    data = part_bytes(p)
    for charset in (p.get_content_charset(), "utf-8", "cp1252"):
        try:
            return data.decode(charset or "utf-8")
        except (LookupError, UnicodeDecodeError):
            pass
    return data.decode("utf-8", "replace")


def part_name(p):
    try:
        name = dh(p.get_filename())
    except Exception:
        name = ""
    return safe_name(name)


def safe_name(name):
    name = re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", "", str(name or ""))
    return re.sub(r"[\\/:*?\"<>|]", "_", name).strip(". ")[:150]


KINDS = {
    "image": "png jpg jpeg gif webp bmp svg heic heif tif tiff avif ico",
    "pdf": "pdf",
    "doc": "doc docx docm odt rtf txt md pages tex epub",
    "sheet": "xls xlsx xlsm ods csv tsv numbers",
    "slides": "ppt pptx odp key",
    "media": "mp3 m4a wav ogg flac aac opus wma mp4 mov avi mkv webm m4v 3gp",
    "zip": "zip rar 7z tar gz tgz bz2 xz",
}
KIND_OF = {ext: kind for kind, exts in KINDS.items() for ext in exts.split()}
# Only these open inside the browser. SVG and HTML can carry scripts, so they only download.
INLINE = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp",
          "bmp": "image/bmp", "avif": "image/avif", "pdf": "application/pdf", "txt": "text/plain; charset=utf-8",
          "md": "text/plain; charset=utf-8", "csv": "text/plain; charset=utf-8", "log": "text/plain; charset=utf-8",
          "mp3": "audio/mpeg", "m4a": "audio/mp4", "wav": "audio/wav", "ogg": "audio/ogg", "opus": "audio/ogg",
          "mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime"}


def ext_of(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def kind_of(name, ctype):
    kind = KIND_OF.get(ext_of(name))
    if kind:
        return kind
    main = (ctype or "").split("/")[0]
    return {"image": "image", "audio": "media", "video": "media", "text": "doc"}.get(main, "other")


def read_parts(msg):
    """Split a message into its text, its HTML and its attachments."""
    plain = page = None
    atts = []
    for i, p in enumerate(leaves(msg)):
        ctype = p.get_content_type()
        disp = (p.get_content_disposition() or "").lower()
        name = part_name(p)
        if disp != "attachment" and not name and ctype in ("text/plain", "text/html"):
            if ctype == "text/plain" and plain is None:
                plain = p
                continue
            if ctype == "text/html" and page is None:
                page = p
                continue
        cid = (p.get("Content-ID") or "").strip().strip("<>")
        if not name:
            ext = {"message/rfc822": ".eml", "text/calendar": ".ics"}.get(ctype) or mimetypes.guess_extension(ctype) or ".bin"
            name = (tr("message") if ext == ".eml" else tr("picture") if ctype.startswith("image/") else tr("attachment")) + f"-{i}{ext}"
        atts.append({"part": i, "name": name, "ctype": ctype, "cid": cid, "p": p})
    page_text = part_text(page) if page is not None else ""
    for a in atts:
        a["inline"] = bool(a["cid"]) and ("cid:" + a["cid"]) in unquote(page_text)
    return (part_text(plain) if plain is not None else ""), page_text, atts


BLOCK = r"p|div|tr|h[1-6]|li|table|ul|ol|pre"


def html_to_text(page):
    text = re.sub(r"(?is)<(script|style|head|title)\b.*?</\1\s*>", "", page)
    text = re.sub(r"(?s)<!--.*?-->", "", text)
    text = re.sub(r"[\x00-\x08]", "", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)<blockquote\b[^>]*>", "\x01\x02", text)      # 1: a new line if not on one, 2 and 3: quote in and out
    text = re.sub(r"(?i)</blockquote>", "\x01\x03", text)
    text = re.sub(r"(?i)<li\b[^>]*>", "\x01- ", text)
    text = re.sub(r"(?i)</p>", "\n", text)
    text = re.sub(rf"(?i)</?({BLOCK})\b[^>]*>", "\x01", text)
    text = html.unescape(re.sub(r"<[^>]*>", "", text))
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff\u034f\u00ad]", "", text).replace("\xa0", " ")
    text = re.sub(r"[ \t]*([\n\x01])[ \t]*", r"\1", text)
    out, depth, start = [], 0, True
    for ch in re.split(r"([\n\x01\x02\x03])", text):
        if ch == "\x02":
            depth += 1
        elif ch == "\x03":
            depth = max(0, depth - 1)
        elif ch == "\n" or (ch == "\x01" and not start):
            if start and depth:
                out.append(">" * min(depth, 9))
            out.append("\n")
            start = True
        elif ch and ch != "\x01":
            if start and depth:
                out.append(">" * min(depth, 9) + " ")
            out.append(ch)
            start = False
    return re.sub(r"\n{3,}", "\n\n", "".join(out)).strip()


SAFE_URL = re.compile(r"(?i)^\s*(https?:|mailto:|tel:|#)")
DROP = {"script", "iframe", "object", "embed", "applet", "frame", "frameset", "noscript", "svg", "math", "template", "title"}
VOID = {"br", "hr", "img", "wbr", "col", "area"}
SKIP_TAG = {"html", "body", "head", "meta", "link", "base", "form", "input", "button", "textarea", "select", "option", "source",
            "audio", "video", "track", "param"}


class Cleaner(HTMLParser):
    """Rewrites an email's HTML without anything active. The page's own policy and the
    sandboxed frame it opens in block scripts too: this is the first of three fences."""

    def __init__(self, cid_url):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.cid_url, self.remote, self.style = [], 0, cid_url, False, False

    def handle_starttag(self, tag, attrs):
        if tag in DROP:
            self.skip += 1
            return
        if self.skip or (tag in SKIP_TAG and tag != "body"):
            return
        self.style = tag == "style"
        keep = []
        for k, v in attrs:
            v = v or ""
            if k.startswith("on") or k in ("srcset", "ping", "srcdoc", "formaction", "target", "rel", "id", "name") or not re.fullmatch(r"[a-z-]+", k):
                continue
            if k == "href" and not SAFE_URL.match(v):
                continue
            if k in ("src", "background", "poster"):
                if v.lower().startswith("cid:"):
                    v = self.cid_url(unquote(v[4:]))
                elif re.match(r"(?i)^\s*(https?:)?//", v):
                    self.remote = True
                elif not re.match(r"(?i)^data:image/(png|jpe?g|gif|webp)", v):
                    continue
            if k == "style" and re.search(r"(?i)url\(\s*['\"]?\s*https?:", v):
                self.remote = True
            keep.append(f' {k}="{html.escape(v, quote=True)}"')
        if tag == "body":
            self.out.append(f"<div{''.join(keep)}>")
            return
        extra = ' target="_blank" rel="noopener noreferrer"' if tag == "a" else ""
        self.out.append(f"<{tag}{''.join(keep)}{extra}>")

    def handle_startendtag(self, tag, attrs):
        if tag not in DROP:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in DROP:
            self.skip = max(0, self.skip - 1)
        elif not self.skip and tag == "body":
            self.out.append("</div>")
        elif not self.skip and tag not in VOID and tag not in SKIP_TAG:
            self.style = False
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if self.skip:
            return
        if self.style:
            if re.search(r"(?i)url\(\s*['\"]?\s*https?:", data):
                self.remote = True
            self.out.append(data.replace("<", ""))
        else:
            self.out.append(html.escape(data, quote=False))


def clean_html(page, cid_url=lambda c: ""):
    c = Cleaner(cid_url)
    try:
        c.feed(page)
        c.close()
    except Exception:
        return html.escape(html_to_text(page)).replace("\n", "<br>"), False
    return "".join(c.out), c.remote


def fold(text):
    """Lowercase without accents, so 'joao' finds 'João'."""
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c)).lower()


CODE_WORD = re.compile(r"(?i)c[oó]digo|\bcode\b|\botp\b|passcode|verifica|\bpin\b")


def find_code(subject, text):
    """A sign-in code in the message, so it can be copied with one tap."""
    body = f"{subject}\n{text[:3000]}"
    if not CODE_WORD.search(body):
        return ""
    best = ""
    for m in re.finditer(r"(?<![\d./:#-])(\d{3}[ -]?\d{3}|\d{4,8})(?![\d./:-]*\d)", body):
        near = body[max(0, m.start() - 90):m.end() + 60]
        if CODE_WORD.search(near) and not re.fullmatch(r"(19|20)\d\d", m[1]):
            best = re.sub(r"\D", "", m[1])
            break
    return best


# ---------- spam ----------

MONEY = [r"\bviagra|cialis\b", r"\bcasino|casa de apostas|\bbet(ting)?\b", r"\blottery|lotaria|\bjackpot\b",
         r"you('ve| have) won|voce ganhou|foi (selecionado|sorteado)|\bwinner\b", r"inheritance|heranca|next of kin|beneficiary|beneficiario",
         r"\b(bitcoin|crypto|usdt)\b.{0,60}(invest|profit|wallet|lucro|carteira)|investimento garantido", r"wire transfer|western union|transferencia urgente",
         r"(account|conta)\b.{0,40}(suspend|limited|blocked|bloquead|suspens|encerrad|desativad)", r"verify your (account|identity)|(confirme|atualize|valide) (os seus dados|a sua conta|seus dados|sua conta)",
         r"act now|limited time|oferta (imperdivel|limitada)|ultima oportunidade", r"100% (free|gratis)|risk[- ]free|sem risco|dinheiro facil|easy money|ganhe dinheiro",
         r"\bseo (services|expert|ranking)|first page of google|primeira pagina do google", r"weight loss|perder peso rapido|emprestimo (rapido|facil)|loan offer|pre-approved",
         r"dear (friend|customer|sir/madam|beneficiary)|caro (cliente|beneficiario)"]
BAD_FILES = {"exe", "scr", "bat", "cmd", "com", "pif", "js", "jse", "vbs", "vbe", "wsf", "hta", "jar", "msi", "lnk", "iso", "img", "ps1", "apk", "reg", "html", "htm", "shtml"}
FREEMAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "proton.me", "protonmail.com", "aol.com", "mail.ru", "yandex.ru", "gmx.com"}


def site(host):
    bits = host.lower().strip(".").split(".")
    return ".".join(bits[-3:] if len(bits) > 2 and len(bits[-1]) == 2 and len(bits[-2]) <= 3 else bits[-2:])


def auth_of(msg):
    """What the receiving server said about SPF, DKIM and DMARC: only the newest header counts."""
    for h in ("Authentication-Results", "ARC-Authentication-Results"):
        v = msg.get(h)
        if v:
            v = str(v).lower()
            got = {k: m[1] for k in ("dmarc", "spf", "dkim") if (m := re.search(rf"\b{k}=(\w+)", v))}
            if got:
                return got
    return {}


def words(subject, text, faddr):
    found = set(re.findall(r"[a-z]{4,20}", fold(f"{subject} {text[:4000]}")))
    return sorted(found)[:300] + ["from:" + faddr.lower(), "dom:" + faddr.lower().rpartition("@")[2]]


def bayes(user, toks):
    """How much this looks like what this account marked as spam before, or None while there is little to go on."""
    tot = one("SELECT spam, ham FROM tokens WHERE user=? AND token=''", user)
    if not tot or tot["spam"] < 3 or tot["ham"] < 3:
        return None
    probs = []
    for r in rows(f"SELECT * FROM tokens WHERE user=? AND token IN ({marks(toks)})", user, *toks):
        n = r["spam"] + r["ham"]
        if n >= 2:
            s, h = r["spam"] / tot["spam"], r["ham"] / tot["ham"]
            p = (0.5 + n * (s / (s + h))) / (1 + n)
            probs.append(p)
    probs = sorted(probs, key=lambda p: -abs(p - 0.5))[:15]
    if len(probs) < 3:
        return None
    x = sum(math.log(p / (1 - p)) for p in probs)
    return 1 / (1 + math.exp(-max(-20, min(20, x))))


def known(user, addr):
    """Someone this account wrote to, or marked as safe."""
    r = one("SELECT rule FROM senders WHERE user=? AND addr=?", user, addr)
    return bool(r and r["rule"] == "ok")


def judge(user, msg, info, text, page, atts):
    """Returns (score, reasons in words, auth). From SPAM_LIMIT up it goes to the spam folder."""
    score, why = 0.0, []

    def add(points, reason):
        nonlocal score
        score += points
        why.append(reason)

    addr, dom = info["faddr"].lower(), info["faddr"].lower().rpartition("@")[2]
    a = auth_of(msg)
    bad = a.get("dmarc") == "fail" or (a.get("spf") in ("fail", "softfail") and a.get("dkim") != "pass")
    auth = "fail" if bad else "pass" if a.get("dmarc") == "pass" or a.get("dkim") == "pass" else ""
    rule = one("SELECT rule FROM senders WHERE user=? AND addr=?", user, addr)
    if rule and rule["rule"] == "block":
        return 99.0, [tr("You blocked this sender")], auth
    if known(user, addr) and not bad:
        return 0.0, [], auth

    if rule and rule["rule"] == "spam":
        add(6, tr("You marked this sender as spam before"))
    if a.get("dmarc") == "fail":
        add(3, tr("The sender's domain says this message isn't theirs (DMARC)"))
    elif bad:
        add(2, tr("The server that sent it isn't authorised by the sender (SPF)"))
    if dom == DOMAIN and DOMAIN and bad:
        add(4, tr("Pretends to come from {0}", DOMAIN))
    try:
        cf = float(msg.get("X-CF-SpamH-Score") or 0)     # some routed mail carries it; absent is neutral
    except ValueError:
        cf = 0
    if cf >= 5:
        add(3, tr("Cloudflare gave it a high spam score"))
    if not addr:
        add(3, tr("It has no sender"))
    shown = ADDR_RE.search(info["fname"])
    if shown and site(shown[0].rpartition("@")[2]) != site(dom):
        add(3, tr("The name shows an address different from the real one"))
    reply = addresses(msg.get("Reply-To"))
    if reply:
        rdom = reply[0][1].lower().rpartition("@")[2]
        if site(rdom) != site(dom) and rdom in FREEMAIL:
            add(2, tr("Replies would go to a different personal address"))
    subject = info["subject"]
    letters = [c for c in subject if c.isalpha()]
    if len(letters) > 10 and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        add(1, tr("Subject all in capitals"))
    if re.search(r"[!$€]{2,}", subject):
        add(1, tr("Too much punctuation in the subject"))
    flat = fold(f"{subject} {text[:6000]}")
    hits = sum(bool(re.search(p, flat)) for p in MONEY)
    if hits:
        add(min(4.5, 1.6 * hits), tr("Phrases typical of scams or advertising"))
    for m in re.finditer(r"(?is)<a\b[^>]*href\s*=\s*[\"']?(https?://[^\"'\s>]+)[^>]*>(.*?)</a>", page[:200_000]):
        host = (urlparse(m[1]).hostname or "") if "[" not in m[1] else ""
        label = re.sub(r"<[^>]*>|\s", "", m[2])
        seen_host = re.match(r"(?i)(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})(?:[/?#]|$)", label)
        if re.fullmatch(r"[\d.]+", host) or host.startswith("xn--") or ".xn--" in host:
            add(2.5, tr("Has links to disguised addresses"))
            break
        if seen_host and site(seen_host[1]) != site(host) and "list-unsubscribe" not in {k.lower() for k in msg.keys()}:
            add(2.5, tr("A link shows one site and opens another"))
            break
    if any(ext_of(x["name"]) in BAD_FILES for x in atts):
        add(3, tr("Carries a file that could be dangerous"))
    if not msg.get("Message-ID") or not msg.get("Date"):
        add(1.5, tr("It lacks details that normal emails have"))
    if page and len(html_to_text(page)) < 40 and "<img" in page.lower():
        add(1.5, tr("It's only a picture, with no text"))
    p = bayes(user, words(subject, text, addr))
    if p is not None and p > 0.6:
        add((p - 0.5) * 10, tr("Looks like what you marked as spam before"))
    elif p is not None and p < 0.3:
        score -= (0.5 - p) * 6
    return round(max(0, score), 1), why, auth


def train(user, m, label):
    """Learn from a decision ('spam' or 'ham'); a changed mind takes the first lesson back."""
    if m["trained"] == label:
        return
    raw = read_raw(m)
    if raw is None:
        return
    text, page, _ = read_parts(parse(raw))
    toks = words(m["subject"], text or html_to_text(page), m["faddr"]) + [""]
    with atomic():
        for col, step in ((m["trained"], -1), (label, 1)):
            if col:
                for t in toks:
                    run("INSERT OR IGNORE INTO tokens VALUES(?,?,0,0)", user, t)
                    run(f"UPDATE tokens SET {col}=MAX(0,{col}+?) WHERE user=? AND token=?", step, user, t)
        run("UPDATE msgs SET trained=? WHERE user=? AND key=?", label, user, m["key"])


# ---------- index ----------

def index_mail(user, folder, key, rel, raw, ts, fresh=False):
    """Read one message into the index. fresh: just arrived, so spam and rules apply. Returns its folder."""
    msg = parse(raw)
    text, page, atts = read_parts(msg)
    if not text.strip():
        text = html_to_text(page)
    sender = addresses(msg.get("From")) or [("", "")]
    info = {"fname": sender[0][0] or sender[0][1].split("@")[0], "faddr": sender[0][1], "subject": dh(msg.get("Subject"))}
    rcpt = [{"name": n, "addr": a, "kind": h} for h in ("To", "Cc", "Bcc") for n, a in addresses(msg.get(h))][:100]
    score, why, auth = (0.0, [], "")
    if folder != "sent":
        score, why, auth = judge(user, msg, info, text, page, atts)
    flags = rel.partition(":2,")[2]
    seen, star, replied = int("S" in flags or folder == "sent"), int("F" in flags), int("R" in flags)
    target = folder
    if fresh:
        conf = get_settings(user)
        if score >= 99 or (conf["spam"] and score >= SPAM_LIMIT):
            target = "spam"
        else:
            hay = {"from": f"{info['fname']} {info['faddr']}", "to": json.dumps(rcpt, ensure_ascii=False), "subject": info["subject"]}
            hay["any"] = " ".join(hay.values()) + " " + text[:20000]
            for r in conf["rules"]:
                if fold(r["text"]) in fold(hay[r["field"]]):
                    if r["do"] == "move" and folder_ok(user, r["folder"]):
                        target = r["folder"]
                    elif r["do"] in ("archive", "trash"):
                        target = r["do"]
                    elif r["do"] == "star":
                        star = 1
                    elif r["do"] == "read":
                        seen = 1
                    elif r["do"] == "tag" and one("SELECT 1 FROM folders WHERE user=? AND id=? AND files=2", user, r["folder"]):
                        run("INSERT OR IGNORE INTO labels VALUES(?,?,?)", user, key, r["folder"])
    ids = re.findall(r"<[^<>\s]+>", f"{msg.get('Message-ID') or ''} {msg.get('In-Reply-To') or ''} {msg.get('References') or ''}")[:60]
    mid = (re.findall(r"<[^<>\s]+>", str(msg.get("Message-ID") or "")) or [""])[0]
    shown = [a for a in atts if not a["inline"]]
    snippet = re.sub(r"\s+", " ", re.sub(r"(?m)^>.*$", "", text)).strip()[:220]
    ftext = fold(" ".join([info["subject"], info["fname"], info["faddr"], " ".join(f"{r['name']} {r['addr']}" for r in rcpt),
                           " ".join(a["name"] for a in atts), text[:30000], words_inside(atts)]))
    with atomic():
        if one("SELECT 1 FROM msgs WHERE user=? AND key=?", user, key):
            return folder
        if not os.path.exists(os.path.join(HOME, user, folder, rel)):
            return folder                  # the account was deleted meanwhile: leave no trace for the next one with that name
        tids = [r["tid"] for r in rows(f"SELECT DISTINCT tid FROM refs WHERE user=? AND mid IN ({marks(ids)})", user, *ids)] if ids else []
        tid = tids[0] if tids else key
        for old in tids[1:]:
            run("UPDATE msgs SET tid=? WHERE user=? AND tid=?", tid, user, old)
            run("UPDATE refs SET tid=? WHERE user=? AND tid=?", tid, user, old)
            run("UPDATE OR IGNORE muted SET tid=? WHERE user=? AND tid=?", tid, user, old)
        for i in ids:
            run("INSERT OR REPLACE INTO refs VALUES(?,?,?)", user, i, tid)
        run("INSERT INTO msgs(user,key,folder,path,tid,mid,fname,faddr,rcpt,subject,snippet,ftext,ts,sts,size,seen,star,replied,natt,auth,score,why,code,moved,unsub)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            user, key, folder, rel, tid, mid, info["fname"], info["faddr"], json.dumps(rcpt), info["subject"], snippet, ftext,
            ts, ts, len(raw), seen, star, replied, len(shown), auth, score, json.dumps(why), find_code(info["subject"], text), time.time(), unsub_of(msg))
        for a in shown:
            run("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?,?)", user, key, a["part"], a["name"], a["ctype"],
                kind_of(a["name"], a["ctype"]), len(part_bytes(a["p"])))
        if folder == "sent":
            for r in rcpt:
                run("INSERT OR IGNORE INTO senders VALUES(?,?,'ok')", user, r["addr"].lower())
    if target != folder or (fresh and (seen or star)):
        place({"user": user, "key": key}, folder=target, seen=seen, star=star)
    return target


def sync(user):
    """Bring the index in line with the files on disk (first start, or mail put there by something else)."""
    added = 0
    for folder in ["sent"] + [f for f in SYSTEM if f != "sent"] + [r["id"] for r in rows("SELECT id FROM folders WHERE user=? AND files=0", user)]:
        base = folder_dir(user, folder)
        with lock:
            disk = {name.split(":")[0]: os.path.join(sub, name) for sub in ("new", "cur") for name in os.listdir(os.path.join(base, sub))
                    if not name.startswith(".")}
            index = {r["key"] for r in rows("SELECT key FROM msgs WHERE user=? AND folder=?", user, folder)}
            for gone in index - disk.keys():
                run("DELETE FROM msgs WHERE user=? AND key=?", user, gone)
                run("DELETE FROM files WHERE user=? AND key=?", user, gone)
        for key in sorted(disk.keys() - index):
            path = os.path.join(base, disk[key])
            try:
                with open(path, "rb") as f:
                    raw = f.read()
                index_mail(user, folder, key, disk[key], raw, os.path.getmtime(path))
                added += 1
            except FileNotFoundError:
                continue
            except Exception:
                print(f"INDEX FAILED {user}/{folder}/{key}", flush=True)
                traceback.print_exc()
    return added


# ---------- lists ----------

def person(r):
    return {"name": r["fname"], "addr": r["faddr"]}


def msg_view(m):
    return {"key": m["key"], "folder": m["folder"], "from": person(m), "to": json.loads(m["rcpt"]), "subject": m["subject"],
            "snippet": m["snippet"], "ts": m["ts"], "size": m["size"], "seen": m["seen"], "star": m["star"], "replied": m["replied"],
            "natt": m["natt"], "auth": m["auth"], "score": m["score"], "why": json.loads(m["why"]), "code": m["code"],
            "snooze": m["snooze"] if m["snooze"] > time.time() else 0}


OPERATOR = re.compile(r'(?i)(?<!\S)(com|with|de|from|para|to|assunto|subject|tem|has|is|antes|before|depois|after|em|in):("[^"]*"|\S+)')
FOLDER_WORD = {"entrada": "inbox", "inbox": "inbox", "arquivo": "archive", "archive": "archive", "enviados": "sent", "sent": "sent",
               "spam": "spam", "lixo": "trash", "trash": "trash"}


def like(col, word):
    esc = fold(word).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"{col} LIKE ? ESCAPE '\\'", f"%{esc}%"


def search_sql(q):
    where, args, folder = [], [], None
    for op, val in OPERATOR.findall(q):
        op, val = op.lower(), val.strip('"')
        if op in ("de", "from"):
            c, a = like("fold(fname||' '||faddr)", val)
        elif op in ("com", "with"):
            c, a = like("fold(faddr||' '||fname||' '||rcpt)", val)
        elif op in ("para", "to"):
            c, a = like("fold(rcpt)", val)
        elif op in ("assunto", "subject"):
            c, a = like("fold(subject)", val)
        elif op in ("em", "in"):
            folder = FOLDER_WORD.get(fold(val))
            continue
        elif op in ("antes", "before", "depois", "after"):
            try:
                t = time.mktime(time.strptime(val, "%Y-%m-%d" if val[:4].isdigit() else "%d/%m/%Y"))
            except (ValueError, OverflowError):
                continue
            where.append("ts<?" if op in ("antes", "before") else "ts>=?")
            args.append(t)
            continue
        else:
            v = fold(val)
            where.append({"anexo": "natt>0", "attachment": "natt>0", "estrela": "star=1", "starred": "star=1",
                          "nao-lida": "seen=0", "unread": "seen=0", "lida": "seen=1", "read": "seen=1"}.get(v, "1"))
            continue
        where.append(c)
        args.append(a)
    for word in OPERATOR.sub(" ", q).split()[:8]:
        c, a = like("ftext", word.strip('"'))
        where.append(c)
        args.append(a)
    return where, args, folder


def list_threads(user, folder, q="", flt="", offset=0):
    now = time.time()
    where, args = ["user=?"], [user]
    if q:
        w, a, only = search_sql(q)
        where += w
        args += a
        where.append("folder=?" if only else "folder NOT IN ('spam','trash')")
        args += [only] if only else []
    elif folder == "starred":
        where.append("star=1 AND folder NOT IN ('spam','trash')")
    elif folder == "all":
        where.append("folder NOT IN ('spam','trash')")
    elif folder == "waiting":
        where.append("key IN (SELECT key FROM followups WHERE user=?)")
        args.append(user)
    elif folder.startswith("t-"):
        where.append("folder NOT IN ('spam','trash') AND tid IN (SELECT m.tid FROM labels l JOIN msgs m ON m.user=l.user AND m.key=l.key WHERE l.user=? AND l.tag=?)")
        args += [user, folder]
    elif folder == "snoozed":
        where.append("snooze>?")
        args.append(now)
    else:
        where.append("folder=?")
        args.append(folder)
        if folder == "inbox":
            where.append("snooze<=?")
            args.append(now)
    where += {"unread": ["seen=0"], "files": ["natt>0"], "star": ["star=1"]}.get(flt, [])
    cond = " AND ".join(where)
    heads = rows(f"SELECT tid, MAX(sts) t FROM msgs WHERE {cond} GROUP BY tid ORDER BY t DESC, tid LIMIT ? OFFSET ?", *args, PAGE + 1, offset)
    out = []
    for h in heads[:PAGE]:
        ms = rows(f"SELECT * FROM msgs WHERE {cond} AND tid=? ORDER BY ts", *args, h["tid"])
        if not ms:
            continue
        last = msg_view(ms[-1])
        people = []
        for m in ms:
            if person(m) not in people:
                people.append(person(m))
        keys = [m["key"] for m in ms]
        last.update(tid=h["tid"], keys=keys, people=people, ts=h["t"], seen=int(all(m["seen"] for m in ms)), star=int(any(m["star"] for m in ms)),
                    natt=sum(m["natt"] for m in ms), subject=ms[0]["subject"] or last["subject"], tags=tags_of(user, keys),
                    files=[dict(f) for f in rows(f"SELECT key,part,name,kind,size FROM files WHERE user=? AND key IN ({marks(keys)}) LIMIT 3", user, *keys)] if any(m["natt"] for m in ms) else [])
        out.append(last)
    return {"items": out, "more": len(heads) > PAGE}


def counts(user):
    now = time.time()
    unread = {r["folder"]: r["n"] for r in rows("SELECT folder, COUNT(DISTINCT tid) n FROM msgs WHERE user=? AND seen=0 AND snooze<=? GROUP BY folder", user, now)}
    total = {r["folder"]: r["n"] for r in rows("SELECT folder, COUNT(DISTINCT tid) n FROM msgs WHERE user=? GROUP BY folder", user)}
    d = {r["state"]: r["n"] for r in rows("SELECT state, COUNT(*) n FROM drafts WHERE user=? GROUP BY state", user)}
    total["drafts"] = d.get("draft", 0)
    total["outbox"] = d.get("queued", 0) + d.get("sending", 0)
    total["snoozed"] = one("SELECT COUNT(DISTINCT tid) n FROM msgs WHERE user=? AND snooze>?", user, now)["n"]
    total["waiting"] = one("SELECT COUNT(*) n FROM followups WHERE user=?", user)["n"]
    unread["waiting"] = one("SELECT COUNT(*) n FROM followups WHERE user=? AND told=1", user)["n"]
    total["tasks"] = one("SELECT COUNT(*) n FROM tasks WHERE user=? AND done=0 AND due<>'' AND due<=?", user, time.strftime("%Y-%m-%d"))["n"]
    return {"unread": unread, "total": total}


def boot(s):
    user = s["user"]
    used = one("SELECT COALESCE(SUM(size),0) n FROM msgs WHERE user=?", user)["n"] + one("SELECT COALESCE(SUM(size),0) n FROM uploads WHERE user=?", user)["n"]
    disk = shutil.disk_usage(HOME)
    return {"user": user, "admin": is_admin(user), "security": security_view(user), "domain": DOMAIN, "csrf": s["csrf"], "settings": get_settings(user), "counts": counts(user),
            "folders": [dict(r) for r in rows("SELECT id,name,color,files FROM folders WHERE user=? ORDER BY pos", user)],
            "blocked": [r["addr"] for r in rows("SELECT addr FROM senders WHERE user=? AND rule='block' ORDER BY addr", user)],
            "storage": {"used": used, "free": disk.free, "total": disk.total}, "canSend": bool(SMTP_PLAIN or (SMTP_LOGIN and SMTP_KEY)),
            "langs": lang_names(), "limits": {"attach": MAX_ATTACH_BYTES, "drive": MAX_DRIVE_BYTES}, "keepDays": KEEP_DAYS,
            "aliases": alias_view(user), "addresses": my_addresses(user), "feed": meta("feedof:" + user), "importing": bool(importing.get(user))}


def get_msg(user, key):
    return one("SELECT * FROM msgs WHERE user=? AND key=?", user, str(key or ""))


def thread_view(user, key):
    m = get_msg(user, key)
    if not m:
        return None
    ms = [m] if m["folder"] in ("spam", "trash") else rows("SELECT * FROM msgs WHERE user=? AND tid=? AND folder NOT IN ('spam','trash') ORDER BY ts", user, m["tid"])
    out = []
    for x in ms:
        v = msg_view(x)
        raw = read_raw(x)
        if raw is None:
            continue
        msg = parse(raw)
        text, page, _ = read_parts(msg)
        v["html"] = bool(page.strip())
        v["text"] = (text or html_to_text(page))[:400_000]
        v["remote"] = clean_html(page)[1] if page else False
        v["files"] = [dict(f) for f in rows("SELECT f.key,f.part,f.name,f.kind,f.size,p.folder FROM files f LEFT JOIN places p ON p.user=f.user "
                                            "AND p.ref='m:'||f.key||':'||f.part WHERE f.user=? AND f.key=? ORDER BY part", user, x["key"])]
        reply = addresses(msg.get("Reply-To"))
        v["replyTo"] = [{"name": n, "addr": a} for n, a in reply]
        unsub = re.findall(r"<((?:https|mailto):[^<>\s]+)>", str(msg.get("List-Unsubscribe") or ""))
        v.update(extras_of(user, x, msg), tags=tags_of(user, [x["key"]]))
        v["unsub"] = next((u for u in unsub if u.startswith("https:")), unsub[0] if unsub else "")
        out.append(v)
    return {"tid": m["tid"], "subject": ms[0]["subject"], "messages": out, "muted": bool(one("SELECT 1 FROM muted WHERE user=? AND tid=?", user, m["tid"]))}


def file_view(r):
    return {"ref": r["ref"], "name": r["name"], "kind": r["kind"], "size": r["size"], "ts": r["ts"], "who": r["who"], "addr": r["addr"],
            "key": r["key"], "subject": r["subject"], "folder": r["place"] or "", "sent": r["sent"]}


FILES_SQL = """
SELECT 'm:'||f.key||':'||f.part ref, f.name, f.kind, f.size, m.ts, m.fname who, m.faddr addr, m.key, m.subject,
       m.folder='sent' sent, p.folder place, fold(f.name||' '||m.fname||' '||m.faddr||' '||m.subject) ftext
  FROM files f JOIN msgs m ON m.user=f.user AND m.key=f.key LEFT JOIN places p ON p.user=f.user AND p.ref='m:'||f.key||':'||f.part
 WHERE f.user=:u AND m.folder NOT IN ('spam','trash')
UNION ALL
SELECT 'u:'||d.id, d.name, d.kind, d.size, d.ts, '', '', '', '', 0, p.folder, fold(d.name)
  FROM uploads d LEFT JOIN places p ON p.user=d.user AND p.ref='u:'||d.id WHERE d.user=:u AND d.drive=1
"""


def files_view(user, q):
    """One folder of the files page: by kind, by person, one of your own, or a search."""
    where, args = [], {"u": user}
    group, value = q.get("by", ""), q.get("v", "")
    if group == "kind":
        where.append("kind=:v")
    elif group == "person":
        where.append("addr=:v AND sent=0")
    elif group == "folder":
        where.append("place=:v")
    elif group == "sent":
        where.append("sent=1")
    elif group == "mine":
        where.append("ref LIKE 'u:%'")
    args["v"] = value
    for i, w in enumerate(q.get("q", "").split()[:6]):
        c, a = like("ftext", w)
        where.append(c.replace("?", f":w{i}"))
        args[f"w{i}"] = a
    order = {"name": "name COLLATE NOCASE", "size": "size DESC"}.get(q.get("sort"), "ts DESC")
    try:
        off = max(0, int(q.get("offset", 0)))
    except ValueError:
        off = 0
    args["o"] = off
    with lock:
        got = _db.execute(f"SELECT * FROM ({FILES_SQL}) {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY {order}, ref LIMIT 101 OFFSET :o", args).fetchall()
    return {"items": [file_view(r) for r in got[:100]], "more": len(got) > 100}


def files_home(user):
    def group(by, col, extra="1"):
        with lock:
            got = _db.execute(f"SELECT {col} v, MAX(who) who, COUNT(*) n, SUM(size) size, MAX(ts) ts FROM ({FILES_SQL}) WHERE {extra} GROUP BY {col} ORDER BY ts DESC LIMIT 60", {"u": user}).fetchall()
            out = []
            for r in got:
                peek = _db.execute(f"SELECT ref FROM ({FILES_SQL}) WHERE {extra} AND {col}=:v AND kind='image' AND size<3000000 ORDER BY ts DESC LIMIT 2", {"u": user, "v": r["v"]}).fetchall()
                out.append({"by": by, "v": r["v"], "who": r["who"], "n": r["n"], "size": r["size"], "peek": [p["ref"] for p in peek]})
            return out
    return {"kinds": group("kind", "kind"), "people": group("person", "addr", "addr<>'' AND sent=0"), "own": group("folder", "place", "place IS NOT NULL"),
            "recent": files_view(user, {})["items"][:12]}


def people(user):
    """Who to suggest when writing: those you write to first, then those who write to you."""
    seen = {}
    for r in rows("SELECT rcpt FROM msgs WHERE user=? AND folder='sent' ORDER BY ts DESC LIMIT 500", user):
        for p in json.loads(r["rcpt"]):
            e = seen.setdefault(p["addr"].lower(), {"name": p["name"], "addr": p["addr"], "n": 0})
            e["n"] += 3
            e["name"] = e["name"] or p["name"]
    for r in rows("SELECT faddr, MAX(fname) fname, COUNT(*) n FROM msgs WHERE user=? AND folder NOT IN ('spam','trash','sent') GROUP BY LOWER(faddr) ORDER BY n DESC LIMIT 500", user):
        if re.search(r"(?i)no-?reply|no-?responder|mailer-daemon|bounce", r["faddr"]):
            continue
        e = seen.setdefault(r["faddr"].lower(), {"name": r["fname"], "addr": r["faddr"], "n": 0})
        e["n"] += r["n"]
        e["name"] = r["fname"] or e["name"]
    return sorted((p for p in seen.values() if p["addr"]), key=lambda p: -p["n"])[:400]


# ---------- actions on messages ----------

def act(user, d):
    keys = [k for k in d.get("keys", []) if isinstance(k, str)][:2000]
    what, value = d.get("do"), d.get("value")
    ms = [m for m in (get_msg(user, k) for k in keys) if m]
    undo = [{"key": m["key"], "folder": m["folder"]} for m in ms]
    if what == "move" and not folder_ok(user, value):
        raise Refuse(tr("That folder no longer exists."))
    if what == "restore":            # undo of a move: every message back to where it was
        back = {b["key"]: b["folder"] for b in value if folder_ok(user, b.get("folder"))}
        for m in ms:
            if m["key"] in back:
                place(m, folder=back[m["key"]])
        return {"undo": []}
    if what in ("spam", "ham"):
        for m in ms:
            train(user, m, what)
            addr = m["faddr"].lower()
            if what == "ham":
                run("INSERT OR REPLACE INTO senders VALUES(?,?,'ok')", user, addr)
            else:
                run("INSERT OR REPLACE INTO senders SELECT ?,?,'spam' WHERE NOT EXISTS(SELECT 1 FROM senders WHERE user=? AND addr=? AND rule='block')", user, addr, user, addr)
    with atomic():
        for m in ms:
            if what == "read":
                place(m, seen=1)
            elif what == "unread":
                place(m, seen=0)
            elif what == "star":
                place(m, star=1)
            elif what == "unstar":
                place(m, star=0)
            elif what == "move":
                place(m, folder=value, snooze=0)
            elif what == "spam":
                place(m, folder="spam", snooze=0)
            elif what == "ham":
                place(m, folder="inbox")
            elif what == "snooze":
                t = float(value or 0)
                place(m, snooze=t, folder="inbox") if t > time.time() else place(m, snooze=0)
            elif what == "tag":
                if not one("SELECT 1 FROM folders WHERE user=? AND id=? AND files=2", user, str(value)):
                    raise Refuse(tr("That tag no longer exists."))
                run("INSERT OR IGNORE INTO labels VALUES(?,?,?)", user, m["key"], value)
            elif what == "untag":
                run("DELETE FROM labels WHERE user=? AND tag=? AND key IN (SELECT key FROM msgs WHERE user=? AND tid=?)", user, str(value), user, m["tid"])
            elif what == "mute":
                run("INSERT OR IGNORE INTO muted VALUES(?,?)", user, m["tid"])
            elif what == "unmute":
                run("DELETE FROM muted WHERE user=? AND tid=?", user, m["tid"])
            elif what == "erase":
                if m["folder"] in ("trash", "spam"):
                    erase(m)
            else:
                raise Refuse(tr("Unknown action."))
    return {"undo": undo if what in ("move", "spam", "ham") else []}


class Refuse(Exception):
    """An error whose text is shown to the person."""


def folder_action(user, d):
    do, fid = d.get("do"), str(d.get("id", ""))
    name = re.sub(r"\s+", " ", str(d.get("name", ""))).strip()[:60]
    color = d.get("color") if re.fullmatch(r"#[0-9a-f]{6}", str(d.get("color", ""))) else "#2456d6"
    files = d.get("files") if d.get("files") in (1, 2) else 0      # 0 mail, 1 files, 2 a tag
    if do == "create":
        if not name:
            raise Refuse(tr("Give the folder a name."))
        if one("SELECT 1 FROM folders WHERE user=? AND files=? AND name=? COLLATE NOCASE", user, files, name):
            raise Refuse(tr("You already have a tag with that name.") if files == 2 else tr("You already have a folder with that name."))
        fid = ("t-" if files == 2 else "f-") + secrets.token_hex(5)
        run("INSERT INTO folders VALUES(?,?,?,?,?,?)", user, fid, name, color, files, time.time())
        if not files:
            folder_dir(user, fid)
        return {"id": fid}
    f = one("SELECT * FROM folders WHERE user=? AND id=?", user, fid)
    if not f:
        raise Refuse(tr("That folder no longer exists."))
    if do == "rename":
        run("UPDATE folders SET name=?, color=? WHERE user=? AND id=?", name or f["name"], color, user, fid)
    elif do == "delete":
        if f["files"]:
            run("DELETE FROM places WHERE user=? AND folder=?", user, fid)
            run("DELETE FROM labels WHERE user=? AND tag=?", user, fid)
        else:                                # its messages are kept: they go to the archive
            for m in rows("SELECT * FROM msgs WHERE user=? AND folder=?", user, fid):
                place(m, folder="archive")
        run("DELETE FROM folders WHERE user=? AND id=?", user, fid)
    return {"id": fid}


# ---------- files ----------

def upload_path(uid):
    return os.path.join(STORE, uid)


def add_upload(user, name, ctype, src, drive, limit, length=None):
    """Save a stream (or bytes) as an upload. Returns what the browser needs to show it."""
    if shutil.disk_usage(HOME).free < MIN_FREE_BYTES + (length or 0):
        raise Refuse(tr("The server is almost out of space."))
    uid = secrets.token_hex(12)
    tmp, size = upload_path(uid) + ".part", 0
    try:
        with open(tmp, "wb") as f:
            left = length if length is not None else None
            while left is None or left > 0:
                chunk = src.read(min(256 * 1024, left) if left is not None else 256 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > limit:
                    raise Refuse(tr("The file is over {0} MB.", limit // MB))
                f.write(chunk)
                if left is not None:
                    left -= len(chunk)
        if length is not None and size != length:
            raise Refuse(tr("The upload was interrupted."))
        os.rename(tmp, upload_path(uid))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    name = safe_name(name) or tr("file")
    kind = kind_of(name, ctype)
    run("INSERT INTO uploads VALUES(?,?,?,?,?,?,?,?)", uid, user, name, ctype[:100], kind, size, time.time(), int(drive))
    return {"id": uid, "name": name, "size": size, "kind": kind}


def file_bytes(user, ref):
    """(name, declared type, bytes or path) of a file reference: m:<message>:<part> or u:<upload>."""
    kind, _, rest = (ref or "").partition(":")
    if kind == "u":
        r = one("SELECT * FROM uploads WHERE id=? AND user=?", rest, user)
        if r and os.path.exists(upload_path(rest)):
            return r["name"], r["ctype"], upload_path(rest)
    elif kind == "m":
        key, _, part = rest.rpartition(":")
        m = get_msg(user, key)
        raw = read_raw(m) if m and part.isdigit() else None
        if raw is not None:
            ps = leaves(parse(raw))
            if int(part) < len(ps):
                p = ps[int(part)]
                r = one("SELECT name FROM files WHERE user=? AND key=? AND part=?", user, key, int(part))
                return (r["name"] if r else part_name(p) or tr("attachment-{0}", part)), p.get_content_type(), part_bytes(p)
    return None


def file_action(user, d):
    do = d.get("do")
    refs = [r for r in d.get("refs", []) if isinstance(r, str)][:500]
    if do == "place":
        folder = d.get("folder")
        if folder and not one("SELECT 1 FROM folders WHERE user=? AND id=? AND files=1", user, folder):
            raise Refuse(tr("That folder no longer exists."))
        with atomic():
            for r in refs:
                run("DELETE FROM places WHERE user=? AND ref=?", user, r)
                if folder:
                    run("INSERT INTO places VALUES(?,?,?)", user, r, folder)
    elif do == "delete":                     # only files uploaded here; an email's stay with the email
        for r in refs:
            if r.startswith("u:") and run("DELETE FROM uploads WHERE id=? AND user=? AND drive=1", r[2:], user):
                run("DELETE FROM places WHERE user=? AND ref=?", user, r)
                if os.path.exists(upload_path(r[2:])):
                    os.remove(upload_path(r[2:]))
    elif do == "attach":                     # copy into a message being written
        out = []
        for r in refs[:20]:
            got = file_bytes(user, r)
            if got:
                name, ctype, data = got
                src = open(data, "rb") if isinstance(data, str) else io.BytesIO(data)
                with src:
                    out.append(add_upload(user, name, ctype, src, False, MAX_ATTACH_BYTES))
        return {"files": out}
    return {}


# ---------- drafts and sending ----------

def clean_draft(user, d):
    def addrs(v):
        return [{"name": re.sub(r"[\r\n<>\"]+", " ", str(p.get("name", "")))[:100].strip(), "addr": str(p.get("addr", "")).strip()[:254]}
                for p in (v if isinstance(v, list) else [])[:99] if isinstance(p, dict)]
    ids = [str(a.get("id")) for a in d.get("files", []) if isinstance(a, dict)][:50]
    files = [{"id": r["id"], "name": r["name"], "size": r["size"], "kind": r["kind"]}
             for i in ids if (r := one("SELECT * FROM uploads WHERE id=? AND user=?", i, user))]
    return {"to": addrs(d.get("to")), "cc": addrs(d.get("cc")), "bcc": addrs(d.get("bcc")),
            "subject": re.sub(r"[\r\n]+", " ", str(d.get("subject", "")))[:500].strip(), "html": clean_html(str(d.get("html", ""))[:2_000_000])[0],
            "files": files, "reply": str(d.get("reply", ""))[:200], "forward": bool(d.get("forward")),
            "from": d["from"] if d.get("from") in my_addresses(user) else "", "each": bool(d.get("each")), "ics": None,
            "remind": d["remind"] if d.get("remind") in (1, 2, 3, 5, 7, 14) else 0}


def draft_view(r):
    d = json.loads(r["data"])
    return {"id": r["id"], "ts": r["ts"], "state": r["state"], "due": r["due"], "error": r["error"], **d,
            "snippet": re.sub(r"\s+", " ", html_to_text(d["html"]))[:200]}


def save_draft(user, d):
    did = str(d.get("id") or "")
    data = clean_draft(user, d)
    with lock:
        old = one("SELECT * FROM drafts WHERE id=? AND user=?", did, user) if did else None
        if did and not old:
            raise Refuse(tr("This draft was already sent or deleted."))
        if old and old["state"] != "draft":
            raise Refuse(tr("This message is already being sent."))
        did = did or secrets.token_hex(12)
        if old:                           # an invitation that failed keeps its calendar part when it is sent again
            data["ics"] = json.loads(old["data"]).get("ics")
        run("INSERT OR REPLACE INTO drafts VALUES(?,?,?,?,'draft',0,'')", did, user, json.dumps(data), time.time())
    return did, data


def queue_send(user, d):
    did, data = save_draft(user, d)
    everyone = data["to"] + data["cc"] + data["bcc"]
    if not everyone:
        raise Refuse(tr("Choose at least one recipient."))
    if len(everyone) > 50:
        raise Refuse(tr("At most 50 recipients at a time."))
    for p in everyone:
        if not ADDR_RE.fullmatch(p["addr"]) or not p["addr"].isascii():
            raise Refuse(tr("Invalid address: {0}", p['addr']))
    if data["each"] and (data["cc"] or data["bcc"]):
        raise Refuse(tr("When sending separately, use only the To field."))
    if sum(f["size"] for f in data["files"]) > MAX_ATTACH_BYTES:
        raise Refuse(tr("The attachments are over {0} MB in total.", MAX_ATTACH_BYTES // MB))
    if not DOMAIN or not (SMTP_PLAIN or (SMTP_LOGIN and SMTP_KEY)):
        raise Refuse(tr("Sending is not set up: SMTP_LOGIN and SMTP_KEY are missing on the server."))
    now = time.time()
    try:
        at = float(d.get("at") or 0)
    except (TypeError, ValueError):
        at = 0
    due = at if at > now + 60 else now + get_settings(user)["undo"]
    run("UPDATE drafts SET state='queued', due=?, error='' WHERE id=? AND user=?", due, did, user)
    wake.set()
    return {"id": did, "due": due, "scheduled": at > now + 60}


def build(user, d):
    conf = get_settings(user)
    msg = EmailMessage()

    def fmt(ps):
        return ", ".join(email.utils.formataddr((p["name"], p["addr"])) for p in ps)
    msg["From"] = email.utils.formataddr((conf["name"], d.get("from") if d.get("from") in my_addresses(user) else f"{user}@{DOMAIN}"))
    for h, k in (("To", "to"), ("Cc", "cc"), ("Bcc", "bcc")):
        if d[k]:
            msg[h] = fmt(d[k])
    msg["Subject"] = d["subject"]
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid(domain=DOMAIN or None)
    origin = get_msg(user, d["reply"]) if d["reply"] else None
    if origin and origin["mid"] and not d["forward"]:
        refs = re.findall(r"<[^<>\s]+>", str(parse(read_raw(origin) or b"").get("References") or ""))[-10:]
        msg["In-Reply-To"] = origin["mid"]
        msg["References"] = " ".join(refs + [origin["mid"]])
    if d.get("auto"):
        msg["Auto-Submitted"] = "auto-replied"
        msg["Precedence"] = "auto_reply"
    msg.set_content(html_to_text(d["html"]) + "\n")
    msg.add_alternative(f'<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.5">{d["html"]}</div>', subtype="html")
    if d.get("ics"):
        msg.add_alternative(d["ics"]["text"], subtype="calendar", params={"method": d["ics"]["method"]})
    for f in d["files"]:
        path = upload_path(f["id"])
        r = one("SELECT ctype FROM uploads WHERE id=? AND user=?", f["id"], user)
        if not r or not os.path.exists(path):
            raise RuntimeError(tr("the attachment {0} no longer exists", f['name']))
        ctype = mimetypes.guess_type(f["name"])[0] or r["ctype"] or ""
        if not re.fullmatch(r"[\w.+-]+/[\w.+-]+", ctype) or ctype.startswith(("message/", "multipart/")):
            ctype = "application/octet-stream"
        with open(path, "rb") as fh:
            main, sub = ctype.split("/")
            msg.add_attachment(fh.read(), maintype=main, subtype=sub, filename=f["name"])
    return msg, origin


def deliver(msg, to):
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=60) as smtp:
        if not SMTP_PLAIN:
            smtp.starttls(context=ssl.create_default_context())   # checks the relay's certificate before the key is sent
            smtp.login(SMTP_LOGIN, SMTP_KEY)
        return smtp.send_message(msg, to_addrs=to)     # leaves Bcc out of what is sent


def why_failed(exc):
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return tr("The mail relay refused the login or key (error 535). Check SMTP_LOGIN and SMTP_KEY in ~/mail/env.sh.")
    if isinstance(exc, (TimeoutError, ConnectionError, OSError)) and not isinstance(exc, smtplib.SMTPException):
        return tr("The server couldn't connect to the mail relay. Check its internet connection and try again.")
    return tr("Sending failed: {0}", exc)[:400]


def for_person(d, p):
    """One person's own copy: {name} and {email} become theirs. The word may be in any of the app's languages."""
    word = "|".join({"name", re.escape(tr("{name}")[1:-1])} | {re.escape(x["text"].get("{name}", "{name}")[1:-1]) for x in LANGS.values()})
    first = (p["name"] or "").split(" ")[0]
    def fill(text, safe):
        text = re.sub(r"(?i) ?\{(?:" + word + r")\}", lambda m: (" " if m[0][0] == " " else "") + safe(first) if first else "", text)
        text = re.sub(r"(?i) ?\{(?:nome completo|full name)\}", lambda m: (" " if m[0][0] == " " else "") + safe(p["name"]) if p["name"] else "", text)
        return re.sub(r"(?i)\{email\}", lambda m: safe(p["addr"]), text)
    return {**d, "to": [p], "subject": fill(d["subject"], str), "html": fill(d["html"], html.escape)}


def send_queued(r):
    user, d = r["user"], json.loads(r["data"])
    speaking.lang = lang_of(user)
    copies = [for_person(d, p) for p in d["to"]] if d.get("each") and len(d["to"]) > 1 else [for_person(d, d["to"][0])] if d.get("each") and d["to"] else [d]
    left, refused, keys, bad = list(copies), [], [], None
    try:
        for c in copies:
            msg, origin = build(user, c)
            everyone = [p["addr"] for p in c["to"] + c["cc"] + c["bcc"]]
            try:
                refused += list(deliver(msg, everyone))
            except smtplib.SMTPRecipientsRefused as exc:
                if len(copies) == 1:
                    raise
                bad = exc                                      # one wrong address must not hold back everyone after it
                continue
            left.remove(c)
            print(f"Sent  from={user}  recipients={len(everyone)}", flush=True)
            if len(copies) > 1:                                # a crash from here on must not send this person a second copy
                run("UPDATE drafts SET data=? WHERE id=?", json.dumps({**d, "to": [p for x in left for p in x["to"]]}), r["id"])
            elif not left:
                run("DELETE FROM drafts WHERE id=?", r["id"])  # first: whatever happens next, it is never sent twice
            if d.get("auto"):
                continue
            try:
                raw = msg.as_bytes()
                key, rel = store_mail(user, "sent", raw, "S")
                index_mail(user, "sent", key, rel, raw, time.time())
                keys.append(key)
                if origin:
                    place(origin, replied=1)
                    if not d["forward"] and origin["folder"] not in ("spam", "trash", "sent"):
                        train(user, origin, "ham")
            except Exception:
                traceback.print_exc()
        if bad:
            raise bad
    except Exception as exc:
        for k in keys if d.get("remind") else []:
            follow(user, k, d["remind"])
        print(f"SEND FAILED  from={user}  error={exc!r}", flush=True)
        if d.get("auto"):                                      # an automatic answer is not worth keeping
            run("DELETE FROM drafts WHERE id=?", r["id"])
            return
        done = len(copies) - len(left)
        why = why_failed(exc) + (tr(" It already went to {0}: only the missing ones are left here.", done) if done else "")
        run("UPDATE drafts SET state='draft', error=? WHERE id=?", why, r["id"])
        tell(user, "sendfail", id=r["id"], error=why)
        notice(user, tr("A message didn't go out"), why, "#/drafts")
        return
    run("DELETE FROM drafts WHERE id=?", r["id"])
    try:
        if d.get("remind"):
            for k in keys:
                follow(user, k, d["remind"])
        drop_uploads(user, [f["id"] for f in d["files"]])
    except Exception:
        traceback.print_exc()
    if not d.get("auto"):
        tell(user, "sent", subject=d["subject"], refused=refused, n=len(copies))


def drop_uploads(user, ids):
    """Delete attachments no other draft uses. Files saved on the files page stay."""
    used = {f["id"] for r in rows("SELECT data FROM drafts WHERE user=?", user) for f in json.loads(r["data"])["files"]}
    for i in ids:
        if i not in used and run("DELETE FROM uploads WHERE id=? AND user=? AND drive=0", i, user) and os.path.exists(upload_path(i)):
            os.remove(upload_path(i))


def clockwork():
    """Sends what is due, wakes snoozed messages, empties old spam and trash."""
    last_clean = 0
    while True:
        due = time.time() + 60
        try:
            now = time.time()
            while True:
                with lock:
                    r = one("SELECT * FROM drafts WHERE state='queued' AND due<=? ORDER BY due LIMIT 1", time.time())
                    if not r:
                        break
                    run("UPDATE drafts SET state='sending' WHERE id=?", r["id"])
                send_queued(r)
            for m in rows("SELECT * FROM msgs WHERE snooze>0 AND snooze<=?", now):
                speaking.lang = lang_of(m["user"])
                place(m, snooze=0, seen=0, sts=now)
                tell(m["user"], "new", key=m["key"], **{"from": m["fname"], "subject": m["subject"], "folder": m["folder"], "back": True})
                notice(m["user"], m["fname"], tr("Back in the inbox: {0}", m['subject']), f"#/{m['folder']}/{quote(m['key'])}")
            due = chores(now)
            if now - last_clean > 3600:
                last_clean = now
                for m in rows("SELECT * FROM msgs WHERE folder IN ('spam','trash') AND moved>0 AND moved<?", now - KEEP_DAYS * 86400):
                    erase(m)
                for u in rows("SELECT id,user FROM uploads WHERE drive=0 AND ts<?", now - 2 * 86400):
                    drop_uploads(u["user"], [u["id"]])
                run("DELETE FROM sessions WHERE expires<?", now)
                run("DELETE FROM notices WHERE ts<?", now - 2 * 86400)
        except Exception:
            traceback.print_exc()
        r = one("SELECT MIN(t) t FROM (SELECT MIN(due) t FROM drafts WHERE state='queued' UNION ALL SELECT MIN(snooze) FROM msgs WHERE snooze>0)")
        wait = max(0.2, min(60, due - time.time(), r["t"] - time.time() if r["t"] else 60))
        wake.wait(wait)
        wake.clear()


#@EXTRA@


# ---------- web server ----------

ASSETS = {}      # filled in by the build: name -> (type, bytes)
#@ASSETS@

APP_CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; "
           "connect-src 'self'; frame-src 'self'; media-src 'self'; manifest-src 'self'; worker-src 'self'; form-action 'self'; "
           "base-uri 'none'; frame-ancestors 'none'")
FILE_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; media-src 'self'; frame-ancestors 'self'"


class App(BaseHTTPRequestHandler):
    server_version = "PocketPost"
    sys_version = ""
    timeout = 90

    def log_message(self, fmt, *args):
        pass

    # responses
    def head(self, code, ctype, length=None, csp=APP_CSP, cache="no-store", headers=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("Content-Security-Policy", csp)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", cache)
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()

    def respond(self, code, body, ctype="text/html; charset=utf-8", **kw):
        data = body if isinstance(body, bytes) else body.encode("utf-8", "replace")
        self.head(code, ctype, len(data), **kw)
        self.wfile.write(data)

    def text(self, code, body):
        self.respond(code, body, "text/plain; charset=utf-8")

    def json(self, data, code=200, headers=()):
        self.respond(code, json.dumps(data, ensure_ascii=False), "application/json; charset=utf-8", headers=headers)

    def refuse(self, message, code=400):
        self.json({"error": message}, code)

    # who is asking
    def session(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("sid")
        except CookieError:
            return None
        if not cookie:
            return None
        s = one("SELECT * FROM sessions WHERE id=? AND expires>?", hashlib.sha256(cookie.value.encode()).hexdigest(), time.time())
        if not s or s["pw"] != pw_mark(s["user"]):
            return None
        speaking.lang = pick_lang(get_settings(s["user"])["lang"]) or speaking.lang
        return s

    def language(self):
        """For whoever hasn't chosen one in the settings: the choice on the sign-in page, else the browser's."""
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("lang")
        except CookieError:
            cookie = None
        return pick_lang(cookie.value if cookie else "") or pick_lang(self.headers.get("Accept-Language", "")) or host_lang()

    def length(self):
        try:
            return int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return -1

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionError, TimeoutError):
            self.close_connection = True

    def guarded(self, fn):
        speaking.lang = self.language()
        try:
            fn()
        except NeedPassword as e:
            self.json({"error": str(e), "need": "password"}, 403)
        except Refuse as e:
            self.refuse(str(e))
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception:
            traceback.print_exc()
            try:
                self.refuse(tr("Something went wrong on the server. Try again."), 400)   # not 5xx: Cloudflare would hide it
            except Exception:
                pass

    # GET
    def do_GET(self):
        self.guarded(self.get)

    def get(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        path = url.path
        if path == "/health":
            return self.text(200, "mail receiver running")
        if path.startswith("/assets/") or path in ("/sw.js", "/manifest.webmanifest"):
            asset = ASSETS.get(path.rsplit("/", 1)[-1])
            if not asset:
                return self.text(404, "not found")
            if path == "/manifest.webmanifest":                 # asked for without cookies
                speaking.lang = pick_lang(q.get("lang", "")) or speaking.lang
                return self.respond(200, json.dumps({**json.loads(asset[1]), "name": tr("Mail"), "short_name": tr("Mail"), "lang": speaking.lang}, ensure_ascii=False), asset[0], cache="no-cache")
            if path == "/sw.js":
                self.session()                                  # for its language
                said = {k: tr(k) for k in ("Mail", "There is something new in your mail.")}
                return self.respond(200, f"const tr = (s) => ({json.dumps(said, ensure_ascii=False)})[s];\n" + asset[1].decode(), asset[0], cache="no-cache")
            cache = "public, max-age=31536000, immutable" if path.startswith("/assets/") and q.get("v") else "no-cache"
            return self.respond(200, asset[1], asset[0], cache=cache)
        if path == "/api/news":                      # the service worker, woken by an empty push
            news = push_news(q.get("t", ""))
            return self.json(news) if news else self.refuse("not found", 404)
        if path.startswith("/cal/") and path.endswith(".ics"):
            owner = meta("feed:" + path[5:-4])
            if not owner or owner not in load_accounts():
                return self.text(404, "not found")
            return self.respond(200, write_ics(rows("SELECT * FROM events WHERE user=?", owner)), "text/calendar; charset=utf-8")
        s = self.session()
        if path == "/recover" and not s:
            return self.respond(200, step_page("ask"))
        if path == "/" and pick_lang(q.get("lang", "")):          # a language chosen on the sign-in page
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Set-Cookie", f"lang={pick_lang(q['lang'])}; Path=/; Max-Age=31536000; Secure; SameSite=Lax")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path == "/":
            return self.respond(200, page("app.html" if s else "login.html").replace("%ERROR%", ""))
        if not path.startswith("/api/"):
            self.send_response(303)              # old addresses such as /sent and /compose
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if not s:
            return self.refuse(tr("Your session has ended."), 401)
        user = s["user"]
        name = path[5:]
        if name == "boot":
            if meta("lang:" + user) != self.language():
                meta("lang:" + user, self.language())          # for what is written while no page is open
            return self.json(boot(s))
        if name == "list":
            off = int(q["offset"]) if q.get("offset", "").isdigit() else 0
            folder = q.get("f", "inbox")
            if folder in ("drafts", "outbox"):
                states = ("draft",) if folder == "drafts" else ("queued", "sending")
                got = rows(f"SELECT * FROM drafts WHERE user=? AND state IN ({marks(states)}) ORDER BY ts DESC LIMIT 200", user, *states)
                return self.json({"items": [draft_view(r) for r in got], "more": False, "counts": counts(user)})
            return self.json({**list_threads(user, folder, q.get("q", "")[:300], q.get("filter", ""), off), "counts": counts(user)})
        if name == "thread":
            t = thread_view(user, q.get("k"))
            return self.json(t) if t else self.refuse(tr("This message is no longer here."), 404)
        if name == "body":
            return self.body(user, q)
        if name == "file":
            return self.file(user, q)
        if name == "raw":
            m = get_msg(user, q.get("k"))
            raw = read_raw(m) if m else None
            if raw is None:
                return self.text(404, "not found")
            return self.respond(200, raw, "application/octet-stream", headers=[self.disposition("attachment", (safe_name(m["subject"]) or tr("message")) + ".eml")])
        if name == "zip":
            return self.zip(user, q)
        if name == "files":
            return self.json(files_view(user, q))
        if name == "fileshome":
            return self.json(files_home(user))
        if name == "people":
            return self.json(people_all(user))
        if name == "events":
            return self.events(user)
        if name == "export":
            return send_export(self, user, q)
        if name in GETS:
            return self.json(GETS[name](user, q))
        self.refuse("not found", 404)

    def body(self, user, q):
        """An email's HTML, for the sandboxed frame. Remote pictures only when asked for."""
        m = get_msg(user, q.get("k"))
        raw = read_raw(m) if m else None
        if raw is None:
            return self.text(404, "not found")
        _, page, atts = read_parts(parse(raw))
        cids = {a["cid"]: a["part"] for a in atts if a["cid"]}
        def cid_url(c):
            return f"/api/file?ref={quote('m:%s:%d' % (m['key'], cids[c]))}" if c in cids else ""
        out, _ = clean_html(page, cid_url)
        img = "'self' data: https: http:" if q.get("img") == "1" else "'self' data:"
        doc = ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><style>'
               'html{color-scheme:light;background:#fff}body{margin:0;padding:4px;font:15px/1.55 system-ui,sans-serif;color:#1a1d29;overflow-wrap:anywhere}'
               'img{max-width:100%;height:auto}table{max-width:100%}pre{white-space:pre-wrap}a{color:#2456d6}blockquote{margin:.6em 0;padding-left:.9em;border-left:3px solid #d5d9e6;color:#555b70}'
               f'</style></head><body>{out}</body></html>')
        self.respond(200, doc, csp=f"default-src 'none'; style-src 'unsafe-inline'; img-src {img}; form-action 'none'; base-uri 'none'; "
                                   "frame-ancestors 'self'; sandbox allow-same-origin allow-popups allow-popups-to-escape-sandbox")

    @staticmethod
    def disposition(how, name):
        ascii_name = re.sub(r'[^\x20-\x7e]|["\\]', "_", name)
        return ("Content-Disposition", f"{how}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}")

    def file(self, user, q):
        got = file_bytes(user, q.get("ref"))
        if not got:
            return self.text(404, "not found")
        name, ctype, data = got
        ext = ext_of(name)
        if ext not in INLINE:
            ext = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp", "application/pdf": "pdf"}.get(ctype, ext)
        show = INLINE.get(ext) if q.get("dl") != "1" else None
        size = os.path.getsize(data) if isinstance(data, str) else len(data)
        start, end, code = 0, size - 1, 200
        headers = [self.disposition("inline" if show else "attachment", name), ("Accept-Ranges", "bytes")]
        rng = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if rng and size and (rng[1] or rng[2]):
            if rng[1]:
                start, end = int(rng[1]), min(int(rng[2]) if rng[2] else size - 1, size - 1)
            else:
                start = max(0, size - int(rng[2]))
            if start > end:
                return self.head(416, "text/plain", 0, headers=[("Content-Range", f"bytes */{size}")])
            code = 206
            headers.append(("Content-Range", f"bytes {start}-{end}/{size}"))
        self.head(code, show or "application/octet-stream", end - start + 1, csp=FILE_CSP, cache="private, max-age=3600", headers=headers)
        with (open(data, "rb") if isinstance(data, str) else io.BytesIO(data)) as f:
            f.seek(start)
            left = end - start + 1
            while left > 0 and (chunk := f.read(min(256 * 1024, left))):
                self.wfile.write(chunk)
                left -= len(chunk)

    def zip(self, user, q):
        refs = q.get("refs", "").split(",")[:200]
        if q.get("k"):
            refs = [f"m:{q['k']}:{r['part']}" for r in rows("SELECT part FROM files WHERE user=? AND key=? ORDER BY part", user, q["k"])]
        os.makedirs(STORE, exist_ok=True)
        path = os.path.join(STORE, "zip-" + secrets.token_hex(8))
        try:
            total, used = 0, set()
            with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
                for ref in refs:
                    got = file_bytes(user, ref)
                    if not got:
                        continue
                    name, _, data = got
                    total += os.path.getsize(data) if isinstance(data, str) else len(data)
                    if total > 300 * MB or shutil.disk_usage(HOME).free < MIN_FREE_BYTES:
                        raise Refuse(tr("Too many files for a single ZIP."))
                    base, n = name, 2
                    while name in used:
                        stem, dot, ext = base.rpartition(".")
                        name = f"{stem or ext} ({n}){dot + ext if stem else ''}"
                        n += 1
                    used.add(name)
                    z.write(data, name) if isinstance(data, str) else z.writestr(name, data)
            self.head(200, "application/zip", os.path.getsize(path), headers=[self.disposition("attachment", tr("attachments.zip"))])
            with open(path, "rb") as f:
                shutil.copyfileobj(f, self.wfile)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def events(self, user):
        q = queue.Queue(maxsize=100)
        with lock:
            mine = streams.setdefault(user, set())
            if len(mine) >= 12:
                return self.refuse(tr("Too many windows open."), 429)
            mine.add(q)
        try:
            self.head(200, "text/event-stream; charset=utf-8", headers=[("X-Accel-Buffering", "no")])
            self.wfile.write(b"retry: 4000\n: hello\n\n")
            until = time.time() + 1800                     # then the browser reconnects, and its session is checked again
            while time.time() < until:
                try:
                    data = json.dumps(q.get(timeout=20), ensure_ascii=False)
                    if not self.session():
                        break                                  # signed out or switched off meanwhile: not one more line
                    self.wfile.write(f"data: {data}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")        # keeps Cloudflare from closing a quiet connection
                self.wfile.flush()
        finally:
            with lock:
                streams.get(user, set()).discard(q)

    # POST
    def do_POST(self):
        self.guarded(self.post)

    def post(self):
        url = urlparse(self.path)
        path = url.path
        if path == "/inbox":
            return self.receive()
        if path == "/login":
            return self.login()
        if path == "/signin":
            n = self.length()
            if n < 0 or n > 10_000:
                return self.text(413, "too large")
            return entering(self, {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode("utf-8", "replace")).items()})
        s = self.session()
        if not s:
            return self.refuse(tr("Your session has ended."), 401)
        if not hmac.compare_digest(self.headers.get("X-CSRF", "").encode(), s["csrf"].encode()):
            return self.refuse(tr("Reload the page and try again."), 403)
        user = s["user"]
        if path == "/api/upload":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            drive = q.get("drive") == "1"
            limit = MAX_DRIVE_BYTES if drive else MAX_ATTACH_BYTES
            n = self.length()
            if n < 0 or n > limit:
                return self.refuse(tr("The file is over {0} MB.", limit // MB), 413)
            folder = q.get("folder", "")
            up = add_upload(user, q.get("name", ""), self.headers.get("Content-Type", ""), self.rfile, drive, limit, n)
            if drive and folder:
                file_action(user, {"do": "place", "refs": ["u:" + up["id"]], "folder": folder})
            return self.json(up)
        n = self.length()
        if n < 0 or n > MAX_JSON_BYTES:
            return self.refuse(tr("Too large."), 413)
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.refuse(tr("Invalid request."))
        if not isinstance(d, dict):
            return self.refuse(tr("Invalid request."))
        name = path[5:] if path.startswith("/api/") else ""
        if name == "act":
            out = act(user, d)
            tell(user, "change")
            return self.json({**out, "counts": counts(user)})
        if name == "folder":
            return self.json(folder_action(user, d))
        if name == "files":
            return self.json(file_action(user, d))
        if name == "admin":
            return self.json(admin_action(s, d))
        if name in POSTS:
            out = POSTS[name](user, d)
            if name in ("event", "task", "invite", "sweep", "follow"):
                tell(user, "change")
            return self.json(out)
        if name == "draft":
            did, data = save_draft(user, d)
            return self.json({"id": did, "files": data["files"]})
        if name == "discard":
            with lock:
                r = one("SELECT * FROM drafts WHERE id=? AND user=? AND state<>'sending'", str(d.get("id")), user)
                if r:
                    run("DELETE FROM drafts WHERE id=?", r["id"])
                    drop_uploads(user, [f["id"] for f in json.loads(r["data"])["files"]])
            return self.json({})
        if name == "send":
            return self.json(queue_send(user, d))
        if name == "unsend":
            with lock:
                n = run("UPDATE drafts SET state='draft', due=0 WHERE id=? AND user=? AND state='queued'", str(d.get("id")), user)
                r = one("SELECT * FROM drafts WHERE id=? AND user=?", str(d.get("id")), user)
            if not n:
                return self.refuse(tr("It was already sent, it can't be undone."))
            return self.json(draft_view(r))
        if name == "settings":
            return self.json(clean_settings(user, d))
        if name == "sender":
            addr = str(d.get("addr", "")).strip().lower()[:254]
            if d.get("rule") in ("block", "ok") and ADDR_RE.fullmatch(addr):
                run("INSERT OR REPLACE INTO senders VALUES(?,?,?)", user, addr, d["rule"])
            else:
                run("DELETE FROM senders WHERE user=? AND addr=?", user, addr)
            return self.json({"blocked": boot(s)["blocked"]})
        if name == "password":
            now, new = str(d.get("now", "")), str(d.get("new", ""))
            self.brake(user)
            if not check_pw(user, now):
                self.missed(user)
                raise Refuse(tr("The current password isn't right."))
            with lock:
                set_password(user, new)
                run("UPDATE sessions SET pw=? WHERE id=?", pw_mark(user), s["id"])   # this window stays, the others leave
            return self.json({})
        if name == "logout":
            run("DELETE FROM sessions WHERE id=?", s["id"])
            return self.json({}, headers=[("Set-Cookie", "sid=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax"), ("Clear-Site-Data", '"cache"')])
        self.refuse("not found", 404)

    @staticmethod
    def brake(user):
        with lock:
            attempts, last = failed.get(user, (0, 0))
        if attempts >= 5 and time.time() - last < 900:
            raise Refuse(tr("Too many attempts. Try again in 15 minutes."))

    @staticmethod
    def missed(user):
        with lock:
            now = time.time()
            attempts, last = failed.get(user, (0, 0))
            if len(failed) > 5000:
                failed.clear()
            failed[user] = ((attempts + 1) if now - last < 900 else 1, now)

    def login(self):
        n = self.length()
        if n < 0 or n > 10_000:
            return self.text(413, "too large")
        f = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode("utf-8", "replace")).items()}
        user = f.get("user", "").strip().lower().split("@")[0]

        def again(message, code):
            self.respond(code, page("login.html").replace("%ERROR%", f'<p class="err" role="alert">{html.escape(message)}</p>'))
        try:
            self.brake(user)
        except Refuse as e:
            return again(str(e), 429)
        if not check_pw(user, f.get("password", "")):
            self.missed(user)
            return again(tr("Wrong user or password."), 401)
        with lock:
            failed.pop(user, None)
        if (load_accounts().get(user) or {}).get("off"):
            return again(tr("This account is turned off. Talk to the administrator."), 403)
        after_password(self, user, bool(f.get("stay")))

    def receive(self):
        """Mail from the Cloudflare Worker. The answers are the ones it already expects."""
        auth = self.headers.get("Authorization", "")
        if not hmac.compare_digest(auth.encode(), f"Bearer {SECRET}".encode()):
            return self.text(401, "unauthorized")
        length = self.length()
        if length <= 0 or length > MAX_MAIL_BYTES:
            return self.text(413, "bad size")
        if shutil.disk_usage(HOME).free < MIN_FREE_BYTES / 2:
            return self.text(507, "phone full")             # the Worker then forwards to the backup address, or the sender tries again
        data = self.rfile.read(length)
        if len(data) != length:
            return self.text(400, "incomplete")
        rcpt = (self.headers.get("X-Mail-To") or "").strip().lower()
        local, _, domain = rcpt.partition("@")
        local = local.split("+")[0]           # alice+news@ -> alice
        user, wanted = owner_of(local)
        if (DOMAIN and domain != DOMAIN) or not user:
            return self.text(404, "no such user")
        speaking.lang = lang_of(user)
        try:
            key, rel = store_mail(user, "inbox", data)
        except Exception as exc:
            print(f"ERROR saving mail: {exc}", flush=True)
            return self.text(500, "store failed")
        self.text(200, "ok")                   # saved: from here on nothing may lose or repeat it
        folder = "inbox"
        try:
            folder = index_mail(user, "inbox", key, rel, data, time.time(), fresh=True)
            arrived(user, key, parse(data), rcpt, wanted)
            m = get_msg(user, key)
            if not m:
                return                     # the account was deleted in between
            folder = m["folder"]
        except Exception:
            traceback.print_exc()
        print(f"Received  to={user}  folder={folder}", flush=True)
        if not float(meta("got:" + local) or 0):
            meta("got:" + local, str(time.time()))              # proof that Cloudflare delivers this address
            for u, a in load_accounts().items():
                if a.get("admin"):
                    tell(u, "accounts")
        m = get_msg(user, key)
        if m:
            tell(user, "new", **{"key": key, "from": m["fname"], "subject": m["subject"], "folder": folder, "seen": m["seen"], "code": m["code"]})


# ---------- command line ----------

def ask_password():
    pw = getpass.getpass(tr("Password: "))
    if len(pw) < 8:
        sys.exit(tr("The password needs at least 8 characters."))
    if getpass.getpass(tr("Repeat: ")) != pw:
        sys.exit(tr("The passwords don't match."))
    return pw


def serve():
    if len(SECRET) < 20:
        sys.exit(tr("Set MAIL_SECRET (20+ characters), the same as the Worker's SHARED_SECRET."))
    if not DOMAIN:
        sys.exit(tr("Set MAIL_DOMAIN, for example example.com"))
    if not SMTP_PLAIN and not (SMTP_LOGIN and SMTP_KEY):
        print(tr("Warning: SMTP_LOGIN/SMTP_KEY are missing - receiving works, sending doesn't."), flush=True)
    open_db()
    _db.create_function("fold", 1, fold, deterministic=True)
    upgrade_db()
    # a message caught mid-send by a crash may have gone out: never resend it alone
    for r in rows("SELECT id,user FROM drafts WHERE state='sending'"):
        speaking.lang = lang_of(r["user"])
        run("UPDATE drafts SET state='draft', error=? WHERE id=?", tr("The server stopped halfway through sending. Check your mail relay's log to see whether it went out before you repeat it."), r["id"])
    for f in os.listdir(STORE):
        if f.startswith("zip-") or f.endswith(".part"):
            os.remove(os.path.join(STORE, f))
    accounts = load_accounts()
    boss = ensure_admin()
    print(tr("Administrator: {0}", boss) if boss else tr("No administrator: choose one with  python ~/mail_app.py admin <name>"), flush=True)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), App)
    server.daemon_threads = True

    def catch_up():
        for user in accounts:
            try:
                n = sync(user)
                if n:
                    print(tr("{0}: {1} messages indexed", user, n), flush=True)
                    tell(user, "change")
            except Exception:
                traceback.print_exc()
        try:
            backfill()
        except Exception:
            traceback.print_exc()
    threading.Thread(target=push_worker, daemon=True).start()
    threading.Thread(target=catch_up, daemon=True).start()
    threading.Thread(target=clockwork, daemon=True).start()
    print(tr("PocketPost at http://127.0.0.1:{0}  ({1} accounts, folder {2})", PORT, len(accounts), HOME), flush=True)
    server.serve_forever()


def healthy(new=True, tries=20):
    for _ in range(tries):
        time.sleep(1)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/" + ("assets/app.js" if new else ""), timeout=3) as r:
                if r.status == 200 and (not new or r.read() == ASSETS["app.js"][1]):      # this very version, not a leftover one
                    return True
        except OSError:
            pass
    return False


def stop_leftover(live):
    """Stop an inbox running outside tmux. Matches the exact program, never a text search over command
    lines: that would also hit the tmux server, which may hold other programs' sessions."""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                argv = f.read().decode("utf-8", "replace").split("\0")
            if "python" in os.path.basename(argv[0]) and argv[2:3] == ["serve"] \
                    and os.path.realpath(os.path.join(f"/proc/{pid}/cwd", argv[1])) == os.path.realpath(live):
                os.kill(int(pid), signal.SIGTERM)
        except (OSError, IndexError):
            continue


def setup():
    """The first run: write the settings file, make the first account, say what comes next."""
    env = os.path.join(HOME, "env.sh")
    if os.path.exists(env) or os.path.exists(ACCOUNTS):
        sys.exit(tr("There is already a mailbox in {0}: nothing was changed. To update the app, use install.", HOME))
    domain = input(tr("Your domain (for example example.com): ")).strip().lower().lstrip("@")
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", domain):
        sys.exit(tr("That doesn't look like a domain."))
    name = input(tr("Name of the first account (the part before the @): ")).strip().lower().split("@")[0]
    if not USER_RE.match(name) or name in RESERVED:
        sys.exit(tr("Use lowercase letters without accents, numbers, dot, hyphen or _."))
    salt, digest = hash_pw(ask_password())
    print(tr("To send mail you need an SMTP relay (Brevo, Mailgun, Amazon SES...). Leave the login empty to do it later."))
    login = input(tr("SMTP login: ")).strip()
    host = input(tr("SMTP server [{0}]: ", SMTP_HOST)).strip() or SMTP_HOST if login else SMTP_HOST
    key = getpass.getpass(tr("SMTP key or password: ")).strip() if login else ""
    secret = secrets.token_urlsafe(32)
    os.makedirs(HOME, mode=0o700, exist_ok=True)
    with open(os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        for k, v in (("MAIL_DOMAIN", domain), ("MAIL_SECRET", secret), ("SMTP_HOST", host), ("SMTP_PORT", str(SMTP_PORT)), ("SMTP_LOGIN", login), ("SMTP_KEY", key), ("MAIL_LANG", host_lang())):
            f.write(f"export {k}={shlex.quote(v)}\n")
    save_accounts({name: {"salt": salt, "hash": digest, "admin": True}})
    for folder in SYSTEM:
        folder_dir(name, folder)
    print(tr("\nDone. {0}@{1} is the administrator.\n\nThe Worker's SHARED_SECRET (also kept in {2}):\n\n    {3}\n\nStart the mail with:\n\n    source {4} && python3 {5} serve", name, domain, env, secret, env, os.path.abspath(__file__)))


def install():
    """Back up, swap ~/mail_app.py and restart only the 'mail' tmux session. Anything wrong: back to the old one."""
    home = os.path.expanduser("~")
    me, live, old = os.path.abspath(__file__), os.path.join(home, "mail_app.py"), os.path.join(home, "mail_app.old.py")
    if not os.path.exists(ACCOUNTS) or not os.path.exists(os.path.join(HOME, "env.sh")):
        sys.exit(tr("Couldn't find {0} and env.sh: nothing was changed.", ACCOUNTS))
    if me == live:
        sys.exit(tr("This file is already the installed one."))
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(HOME) for f in fs)
    if shutil.disk_usage(HOME).free < size + MIN_FREE_BYTES:
        sys.exit(tr("There is no space for the backup: nothing was changed."))
    backup = os.path.join(home, time.strftime("mail-backup-%Y%m%d-%H%M%S.tgz"))
    print(tr("1/3 Backing up the mail..."))
    with open(os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f, tarfile.open(fileobj=f, mode="w:gz") as t:
        db = os.path.join(APPDIR, "mail.db")
        for d, _, fs in os.walk(HOME):
            t.add(d, arcname=os.path.normpath(os.path.join("mail", os.path.relpath(d, HOME))), recursive=False)
            for name in fs:
                path = os.path.join(d, name)
                if path.startswith(db):
                    continue                                   # in use right now: copied properly below
                try:
                    t.add(path, arcname=os.path.join("mail", os.path.relpath(path, HOME)))
                except FileNotFoundError:
                    pass                                       # a message moved at that very moment
        if os.path.exists(db):
            copy = os.path.join(home, f".mail-copy-{os.getpid()}.db")
            a, b = sqlite3.connect(db, timeout=30), sqlite3.connect(copy)
            a.backup(b)
            a.close(), b.close()
            t.add(copy, arcname="mail/.app/mail.db")
            os.remove(copy)
    print(f"    {backup}")
    print(tr("2/3 Swapping the app..."))
    if os.path.exists(live):
        shutil.copy2(live, old)
    shutil.copyfile(me, live + ".new")
    os.replace(live + ".new", live)

    def restart():
        # only the inbox: anything else running in tmux on this machine is not touched
        subprocess.run(["tmux", "kill-session", "-t", "=mail"], stderr=subprocess.DEVNULL)
        stop_leftover(live)
        time.sleep(1)
        subprocess.run(["tmux", "new-session", "-d", "-s", "mail", f"bash -c 'source ~/mail/env.sh && {sys.executable} ~/mail_app.py serve; echo; echo \"[mail stopped - press Enter]\"; read'"], check=True)
    print(tr("3/3 Restarting only the mail..."))
    restart()
    if healthy():
        print(tr("\nDone. Open https://inbox.") + (DOMAIN or tr("your-domain")) + tr(" and sign in with the same password."))
        boss = next((u for u, a in load_accounts().items() if a.get("admin")), "")
        print(tr("The account {0} manages the others. To change that: python ~/mail_app.py admin <name>", boss) if boss else tr("Choose who manages the accounts with: python ~/mail_app.py admin <name>"))
        return
    print(tr("\nThe new version didn't start. What it said:"))
    said = subprocess.run(["tmux", "capture-pane", "-p", "-t", "=mail:"], capture_output=True, text=True)
    print(said.stdout.strip())
    if os.path.exists(old):
        shutil.copyfile(old, live)
        restart()
        print(tr("The previous version is back, and it works.") if healthy(new=False) else
              tr("The previous version is back, but it didn't answer either. Look with: tmux attach -t mail"))
    sys.exit(1)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    arg = sys.argv[2].strip().lower() if len(sys.argv) > 2 else ""
    if cmd == "serve":
        return serve()
    if cmd == "setup":
        return setup()
    if cmd == "install":
        return install()
    accounts = load_accounts()
    if cmd in ("admin", "no2fa"):
        if arg not in accounts:
            sys.exit(tr("{0} doesn't exist.", arg or '?'))
        if cmd == "admin":
            accounts[arg]["admin"] = True
            accounts[arg].pop("off", None)
        else:
            for k in ("totp", "totp_last", "backup"):
                accounts[arg].pop(k, None)
        save_accounts(accounts)
        print(tr("{0} is now an administrator.", arg) if cmd == "admin" else tr("{0}'s authenticator is off.", arg))
        return
    if cmd in ("adduser", "passwd", "deluser"):
        if not USER_RE.match(arg):
            sys.exit(tr("Invalid name: use lowercase letters, numbers, '.', '-' or '_'."))
        if cmd == "adduser" and arg in accounts:
            sys.exit(tr("{0} already exists. Use: passwd {1}", arg, arg))
        if cmd in ("passwd", "deluser") and arg not in accounts:
            sys.exit(tr("{0} doesn't exist.", arg))
        if cmd == "deluser":
            del accounts[arg]
            save_accounts(accounts)
            print(tr("Account {0} removed. The emails are still in {1}", arg, os.path.join(HOME, arg)))
            return
        salt, digest = hash_pw(ask_password())
        accounts[arg] = {**accounts.get(arg, {}), "salt": salt, "hash": digest}
        save_accounts(accounts)
        for name in SYSTEM:
            folder_dir(arg, name)
        print(tr("Done: {0}@{1}", arg, DOMAIN or '<MAIL_DOMAIN>'))
    elif cmd == "users":
        for name in sorted(accounts):
            print(f"{name}@{DOMAIN}")
        if not accounts:
            print(tr("There are no accounts yet. Create one: python mail_app.py adduser <name>"))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
