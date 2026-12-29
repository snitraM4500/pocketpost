"""End-to-end tests: build the app, start it on a temporary mailbox with a fake SMTP relay, use it over HTTP.

    python3 -m unittest discover tests
"""
import base64
import email
import email.policy
import email.utils
import hashlib
import hmac
import http.client
import io
import json
import os
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import warnings
import zipfile
from email.message import EmailMessage
from urllib.parse import urlencode

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "dist", "mail_app.py")
DOMAIN, SECRET, PASSWORD = "example.com", "test-secret-test-secret-test", "correct horse"
VERIFIED = "mx.cloudflare.net; dkim=pass header.d=x; dmarc=pass; spf=pass"
sent = []                 # (recipients, message) for everything that reached the fake relay


class Relay(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write(text.encode() + b"\r\n")

    def handle(self):
        self.say("220 test")
        to = []
        while line := self.rfile.readline():
            cmd = line.strip().upper()
            if cmd == b"DATA":
                self.say("354 go")
                data = b""
                while (line := self.rfile.readline()) != b".\r\n":
                    data += line
                sent.append((to, email.message_from_bytes(data, policy=email.policy.default)))
                to = []
            elif cmd == b"QUIT":
                return self.say("221 bye")
            elif cmd.startswith(b"RCPT"):
                to.append(re.search(rb"<(.*?)>", line)[1].decode())
            self.say("250 ok")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait(check, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        if result := check():
            return result
        time.sleep(0.1)
    raise AssertionError("waited too long")


def make_account(password):
    """Let the app itself make the hash, so the tests don't need to know how."""
    code = "import runpy,sys,json;a=runpy.run_path(sys.argv[1]);print(json.dumps(dict(zip(('salt','hash'),a['hash_pw'](sys.argv[2])))))"
    return json.loads(subprocess.run([sys.executable, "-c", code, APP, password], capture_output=True, text=True, check=True).stdout)


def setUpModule():
    global port, home, server, relay
    subprocess.run([sys.executable, os.path.join(ROOT, "build.py")], check=True, stdout=subprocess.DEVNULL)
    relay = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Relay)
    relay.daemon_threads = True
    threading.Thread(target=relay.serve_forever, daemon=True).start()
    port, home = free_port(), tempfile.mkdtemp(prefix="pocketpost-")
    accounts = {user: make_account(PASSWORD) for user in ("alice", "bob")}
    accounts["alice"]["admin"] = True
    with open(os.path.join(home, "accounts.json"), "w") as f:
        json.dump(accounts, f)
    env = {**os.environ, "MAIL_HOME": home, "MAIL_PORT": str(port), "MAIL_DOMAIN": DOMAIN, "MAIL_SECRET": SECRET,
           "SMTP_HOST": "127.0.0.1", "SMTP_PORT": str(relay.server_address[1]), "SMTP_PLAIN": "1", "MAIL_LANG": "en"}
    with open(os.path.join(home, "log"), "w") as log:
        server = subprocess.Popen([sys.executable, APP, "serve"], env=env, stdout=log, stderr=subprocess.STDOUT)
    wait(lambda: request("GET", "/health", quiet=True))


def tearDownModule():
    server.terminate()
    server.wait()
    relay.shutdown()
    relay.server_close()
    with open(os.path.join(home, "log")) as f:
        log = f.read()
    shutil.rmtree(home)
    assert "Traceback" not in log, log


def request(method, path, body=None, headers=None, quiet=False):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        return r.status, r.headers, r.read()
    except OSError:
        if quiet:
            return None
        raise
    finally:
        c.close()


def mail(sender, subject, text="Hello", to="alice", html=None, files=(), **headers):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, f"{to}@{DOMAIN}", subject
    m["Date"], m["Message-ID"] = email.utils.formatdate(), email.utils.make_msgid()
    for k, v in {"Authentication_Results": VERIFIED, **headers}.items():
        m[k.replace("_", "-")] = v
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
    for name, data, ctype in files:
        maintype, subtype = ctype.split("/")
        m.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return m


def deliver(message, to="alice", secret=SECRET):
    """Hand a message over the way the Worker does."""
    raw = message if isinstance(message, bytes) else message.as_bytes()
    return request("POST", "/inbox", raw, {"Authorization": f"Bearer {secret}", "X-Mail-To": f"{to}@{DOMAIN}", "X-Mail-From": "x@y.z"})[0]


class Browser:
    def __init__(self, user=None, password=PASSWORD):
        self.cookie = self.csrf = self.token = self.page = ""
        if user:
            assert self.form("/login", user=user, password=password) == 303, self.page
            self.csrf = self.get("boot")["csrf"]

    def raw(self, method, path, body=None, **headers):
        r = request(method, path, body, {"Cookie": self.cookie, "X-CSRF": self.csrf, **headers})
        cookie = r[1].get("Set-Cookie") or ""
        if cookie.startswith("sid="):
            self.cookie = cookie.split(";")[0]
        return r

    def form(self, path, **fields):
        status, _, body = self.raw("POST", path, urlencode(fields), **{"Content-Type": "application/x-www-form-urlencoded"})
        self.page = body.decode()
        found = re.search(r'name="t" value="([^"]*)"', self.page)
        self.token = found[1] if found else ""
        return status

    def step(self, **fields):
        return self.form("/signin", t=self.token, **fields)

    def get(self, path):
        return json.loads(self.raw("GET", "/api/" + path)[2])

    def post(self, path, **data):
        status, _, body = self.raw("POST", "/api/" + path, json.dumps(data))
        return status, json.loads(body)

    def list(self, folder="inbox"):
        return self.get(f"list?f={folder}")["items"]

    def find(self, subject, folder="inbox"):
        return next((m for m in self.list(folder) if m["subject"] == subject), None)


class Receiving(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alice, cls.bob = Browser("alice"), Browser("bob")

    def test_needs_the_secret_and_an_account(self):
        self.assertEqual(deliver(mail("a@b.co", "no"), secret="wrong"), 401)
        self.assertEqual(deliver(mail("a@b.co", "no"), to="nobody"), 404)

    def test_only_its_owner_sees_it(self):
        self.assertEqual(deliver(mail("Ann <ann@b.co>", "The plan", files=[("plan.pdf", b"%PDF-1.4", "application/pdf")])), 200)
        m = wait(lambda: self.alice.find("The plan"))
        self.assertIsNone(self.bob.find("The plan"))
        for path in ("thread", "body", "raw"):
            self.assertEqual(self.alice.raw("GET", f"/api/{path}?k={m['key']}")[0], 200)
            self.assertEqual(self.bob.raw("GET", f"/api/{path}?k={m['key']}")[0], 404)
        ref = f"m:{m['files'][0]['key']}:{m['files'][0]['part']}"
        self.assertEqual(self.alice.raw("GET", "/api/file?ref=" + ref)[2].strip(), b"%PDF-1.4")
        self.assertEqual(self.bob.raw("GET", "/api/file?ref=" + ref)[0], 404)

    def test_plus_address(self):
        self.assertEqual(deliver(mail("a@b.co", "tagged"), to="alice+shop"), 200)
        wait(lambda: self.alice.find("tagged"))

    def test_scam_goes_to_spam_with_reasons(self):
        deliver(mail('"support@bank.com" <x@promo.example>', "URGENT!!! YOUR ACCOUNT IS BLOCKED", "Verify your account. Act now.",
                     html='<p>Verify your account</p><a href="http://185.2.3.4/x">www.bank.com</a>',
                     Authentication_Results="mx; dmarc=fail; spf=fail"))
        m = wait(lambda: next(iter(self.alice.list("spam")), None))
        self.assertGreater(len(self.alice.get("thread?k=" + m["key"])["messages"][0]["why"]), 2)

    def test_html_is_harmless(self):
        deliver(mail("a@b.co", "active", html='<script>x()</script><img src=x onerror="x()"><a href="javascript:x()">a</a>'
                     '<img src="https://track.example/p.gif">'))
        m = wait(lambda: self.alice.find("active"))
        _, headers, body = self.alice.raw("GET", "/api/body?k=" + m["key"])
        for bad in (b"<script", b"onerror", b"javascript:"):
            self.assertNotIn(bad, body.lower())
        policy = headers["Content-Security-Policy"]
        self.assertIn("sandbox", policy)
        self.assertNotIn("https:", policy)                   # remote pictures stay blocked until the reader asks

    def test_broken_mail_breaks_nothing(self):
        for raw in (b"x", b"\n\n", b"Subject: \xff\xfe\nFrom: ,,,<\n\n", b"Content-Type: multipart/mixed; boundary=x\n\n",
                    b"From: =?x?q?=?= <a@b.c>\nDate: zz\nContent-Transfer-Encoding: base64\n\n!!!"):
            self.assertEqual(deliver(raw), 200)
        for m in self.alice.list("all"):
            self.assertEqual(self.alice.raw("GET", "/api/thread?k=" + m["key"])[0], 200)


class Sending(unittest.TestCase):
    def test_send(self):
        alice = Browser("alice")
        status, _ = alice.post("send", to=[{"name": "a\r\nBcc: z@z.zz", "addr": "ann@b.co"}], bcc=[{"addr": "hidden@b.co"}],
                               subject="Hi\r\nBcc: e@e.ee", html="<b>hello</b><script>1</script>")
        self.assertEqual(status, 200)
        to, m = wait(lambda: next((s for s in sent if "hidden@b.co" in s[0]), None))
        self.assertEqual(sorted(to), ["ann@b.co", "hidden@b.co"])
        self.assertIsNone(m["Bcc"])
        self.assertNotIn("<script", m.as_string())
        self.assertNotIn("hidden@b.co", m.as_string())
        self.assertEqual(alice.post("send", to=[{"addr": "nope"}])[0], 400)
        wait(lambda: alice.list("sent"))

    def test_csrf(self):
        alice = Browser("alice")
        alice.csrf = "wrong"
        self.assertEqual(alice.post("send", to=[{"addr": "ann@b.co"}])[0], 403)

    def test_one_copy_each(self):
        alice = Browser("alice")
        alice.post("send", to=[{"name": "Ann Lee", "addr": "a1@b.co"}, {"name": "Rob", "addr": "r1@b.co"}], subject="Hi {name}", html="x", each=True)
        got = lambda: {(to[0], m["Subject"]) for to, m in sent if to[0] in ("a1@b.co", "r1@b.co")}
        wait(lambda: len(got()) == 2)
        self.assertEqual(got(), {("a1@b.co", "Hi Ann"), ("r1@b.co", "Hi Rob")})


def totp(secret):
    mac = hmac.new(base64.b32decode(secret.replace(" ", "")), (int(time.time()) // 30).to_bytes(8, "big"), hashlib.sha1).digest()
    at = mac[-1] & 15
    return f"{(int.from_bytes(mac[at:at + 4], 'big') & 0x7FFFFFFF) % 10 ** 6:06}"


def code_sent(address, before):
    _, m = wait(lambda: next((s for s in sent[before:] if s[0] == [address]), None))
    return re.search(r"\b\d{6}\b", m.get_body(("plain",)).get_content())[0]


class Accounts(unittest.TestCase):
    def setUp(self):
        self.admin = Browser("alice")
        self.assertEqual(self.admin.post("admin", do="unlock", password=PASSWORD)[0], 200)

    def create(self, name):
        status, answer = self.admin.post("admin", do="create", user=name)
        self.assertEqual(status, 200, answer)
        b = Browser()
        self.assertEqual(b.form("/login", user=name, password=answer["password"]), 200)
        self.assertEqual(b.cookie, "")                       # a generated password must be changed first
        self.assertEqual(b.step(a="my own password", b="my own password"), 303)
        return Browser(name, "my own password")

    def test_only_the_administrator(self):
        bob = Browser("bob")
        for do in ("unlock", "create", "reset", "off", "admin", "no2fa", "delete"):
            self.assertIn(bob.post("admin", do=do, user="alice", password=PASSWORD, confirm="alice")[0], (400, 403))
        self.assertEqual(Browser("alice").post("admin", do="create", user="x1")[0], 403)      # needs the password again
        for do in ("off", "delete", "unadmin"):
            self.assertEqual(self.admin.post("admin", do=do, user="alice", confirm="alice")[0], 400)

    def test_off_still_receives(self):
        dave = self.create("dave")
        self.admin.post("admin", do="off", user="dave")
        self.assertEqual(dave.raw("GET", "/api/boot")[0], 401)
        self.assertEqual(Browser().form("/login", user="dave", password="my own password"), 403)
        self.assertEqual(deliver(mail("a@b.co", "later", to="dave"), to="dave"), 200)

    def test_deleted_name_starts_empty(self):
        self.create("erin")
        deliver(mail("a@b.co", "private", to="erin"), to="erin")
        self.assertEqual(self.admin.post("admin", do="delete", user="erin", confirm="erin")[0], 200)
        self.assertNotIn("private", [m["subject"] for m in self.create("erin").list("all")])

    def test_recovery(self):
        frank, n = self.create("frank"), len(sent)
        self.assertEqual(frank.post("security", do="recovery", addr=f"x@{DOMAIN}", password="my own password")[0], 400)
        self.assertEqual(frank.post("security", do="recovery", addr="frank@b.co", password="my own password")[0], 200)
        self.assertEqual(frank.post("security", do="recovery-ok", code=code_sent("frank@b.co", n))[0], 200)
        n, known, unknown = len(sent), Browser(), Browser()
        self.assertEqual(known.form("/signin", user="frank"), unknown.form("/signin", user="nobody"))
        self.assertTrue(known.token)
        self.assertEqual(known.page.replace(known.token, ""), unknown.page.replace(unknown.token, ""))
        code = code_sent("frank@b.co", n)
        self.assertEqual(unknown.step(code=code), 401)
        self.assertEqual(known.step(code=code), 200)
        self.assertEqual(known.step(a="another password", b="another password"), 303)
        self.assertEqual(frank.raw("GET", "/api/boot")[0], 401)
        Browser("frank", "another password")

    def test_authenticator(self):
        grace = self.create("grace")
        secret = grace.post("security", do="totp-start", password="my own password")[1]["secret"]
        code = totp(secret)
        codes = grace.post("security", do="totp-on", code=code)[1]["codes"]
        b = Browser()
        self.assertEqual(b.form("/login", user="grace", password="my own password"), 200)
        self.assertEqual(b.step(code=code), 401)                         # the same code never works twice
        self.assertEqual(b.step(code=codes[0]), 303)
        b = Browser()
        b.form("/login", user="grace", password="my own password")
        self.assertEqual(b.step(code=codes[0]), 401)                     # nor does a backup code

    def test_lockout(self):
        self.create("heidi")
        for _ in range(12):
            last = Browser().form("/login", user="heidi", password="guess")
        self.assertEqual(last, 429)
        self.assertEqual(Browser().form("/login", user="heidi", password="my own password"), 429)


class Rest(unittest.TestCase):
    def test_calendar(self):
        alice, bob, start = Browser("alice"), Browser("bob"), 1830000000
        self.assertEqual(alice.post("event", do="save", title="Tea, with Ann", place="", notes="", allday=False, rrule="FREQ=WEEKLY", remind=-1,
                                    color="#2456d6", guests=[], start=start, finish=start + 3600)[0], 200)
        look = f"calendar?from={start - 60}&to={start + 15 * 86400}"
        self.assertEqual(len(alice.get(look)["items"]), 3)
        self.assertEqual(bob.get(look)["items"], [])
        self.assertIn(rb"Tea\, with Ann", alice.raw("GET", "/api/export?what=calendar")[2])

    def test_extra_address(self):
        alice = Browser("alice")
        self.assertEqual(alice.post("alias", do="create", name="shopping")[0], 200)
        self.assertEqual(alice.post("alias", do="create", name="bob")[0], 400)
        self.assertEqual(deliver(mail("a@b.co", "order"), to="shopping"), 200)
        wait(lambda: alice.find("order"))

    def test_hostile_documents(self):
        alice = Browser("alice")
        for name, xml in (("laughs.docx", '<!DOCTYPE l [<!ENTITY a "a">]><x>&a;</x>'), ("bomb.docx", b"<a>" + b"x" * (60 << 20) + b"</a>")):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("word/document.xml", xml)
            up = json.loads(alice.raw("POST", f"/api/upload?name={name}&drive=1", b.getvalue())[2])
            self.assertEqual(alice.raw("GET", "/api/preview?ref=u:" + up["id"])[0], 400)

    def test_unsubscribe_never_calls_the_home_network(self):
        alice = Browser("alice")
        for i, url in enumerate(("https://127.0.0.1/x", "https://192.168.1.1/", "https://[::1]/", "https://169.254.169.254/")):
            deliver(mail(f"s{i}@b.co", f"news {i}", List_Unsubscribe=f"<{url}>", List_Unsubscribe_Post="List-Unsubscribe=One-Click"))
            m = wait(lambda: alice.find(f"news {i}") or alice.find(f"news {i}", "spam"))
            self.assertFalse(alice.post("unsubscribe", key=m["key"])[1].get("done"))

    def test_nothing_without_signing_in(self):
        for path in ("boot", "list?f=inbox", "contacts", "tasks", "accounts", "export?what=zip"):
            self.assertEqual(request("GET", "/api/" + path)[0], 401)


class Filters(unittest.TestCase):
    """A mailbox of its own, so every count is exact."""
    @classmethod
    def setUpClass(cls):
        alice = Browser("alice")
        alice.post("admin", do="unlock", password=PASSWORD)
        password = alice.post("admin", do="create", user="vera")[1]["password"]
        b = Browser()
        b.form("/login", user="vera", password=password)
        b.step(a="my own password", b="my own password")
        cls.me = Browser("vera", "my own password")
        welcome = cls.me.list()[0]
        cls.me.post("act", keys=welcome["keys"], do="move", value="trash")
        for args in (dict(sender="João Reis <joao@school.example>", subject="Relatório final", text="The year in\nnumbers", files=[("report.pdf", b"%PDF-1.4", "application/pdf")]),
                     dict(sender="Ana Lima <ana@school.example>", subject="Photos 100%", text="From the trip", files=[("lake.png", b"\x89PNG" + b"x" * 1_500_000, "image/png")]),
                     dict(sender="Shop <news@shop.example>", subject="Big sale", text="Only today", List_Unsubscribe="<https://shop.example/u>"),
                     dict(sender="Joao Costa <jc@other.example>", subject="Lunch", text="At noon?")):
            assert deliver(mail(to="vera", **args), to="vera") == 200
        wait(lambda: len(cls.me.list()) == 4)

    def found(self, *rules, match="all"):
        d = {"match": match, "rules": list(rules)}
        got = self.me.get("list?" + urlencode({"q": json.dumps(d)}))
        self.assertEqual(self.me.post("try", filter=d)[1]["threads"], len(got["items"]))
        self.assertEqual(got["found"], len(got["items"]))
        return sorted(m["subject"].split()[0] for m in got["items"])

    def typed(self, q):
        return sorted(m["subject"].split()[0] for m in self.me.get("list?" + urlencode({"q": q}))["items"])

    def test_conditions(self):
        c = lambda f, op, *v: {"f": f, "op": op, "v": list(v)}
        everything = ["Big", "Lunch", "Photos", "Relatório"]
        for rule, want in (
            (c("from", "has", "joao"), ["Lunch", "Relatório"]), (c("from", "not", "joao"), ["Big", "Photos"]), (c("from", "is", "@school.example"), ["Photos", "Relatório"]),
            (c("from", "is", "joao@school.example"), ["Relatório"]), (c("from", "is", "ana lima"), ["Photos"]), (c("from", "isnt", "news@shop.example"), ["Lunch", "Photos", "Relatório"]),
            (c("from", "has", "ana", "shop"), ["Big", "Photos"]), (c("to", "is", "vera@example.com"), everything), (c("to", "is", "era@example.com"), []), (c("to", "starts", "vera"), everything),
            (c("with", "has", "costa"), ["Lunch"]), (c("subject", "starts", "RELATORIO"), ["Relatório"]), (c("subject", "ends", "sale"), ["Big"]), (c("subject", "is", "lunch"), ["Lunch"]),
            (c("subject", "has", "100%"), ["Photos"]), (c("subject", "has", "%"), ["Photos"]), (c("text", "has", "year in numbers"), ["Relatório"]), (c("text", "all", "trip", "photos"), ["Photos"]), (c("text", "all", "trip", "lunch"), []),
            (c("file", "ends", ".pdf"), ["Relatório"]), (c("file", "not", "lake"), ["Big", "Lunch", "Relatório"]), (c("files", "any"), ["Photos", "Relatório"]), (c("files", "none"), ["Big", "Lunch"]), (c("files", "kind", "image"), ["Photos"]),
            ({"f": "size", "op": "over", "v": 1.5}, ["Photos"]), ({"f": "size", "op": "under", "v": 1}, ["Big", "Lunch", "Relatório"]),
            ({"f": "news", "v": True}, ["Big"]), ({"f": "read", "v": True}, []), ({"f": "read", "v": False}, everything), ({"f": "me", "v": True}, everything), ({"f": "known", "v": True}, []), ({"f": "replied", "v": False}, everything),
            ({"f": "date", "op": "last", "v": [1, "d"]}, everything), ({"f": "date", "op": "older", "v": [1, "d"]}, []), ({"f": "date", "op": "this", "v": "day"}, everything), ({"f": "date", "op": "this", "v": "yesterday"}, []),
            ({"f": "date", "op": "on", "v": time.strftime("%Y-%m-%d")}, everything), ({"f": "date", "op": "before", "v": time.strftime("%Y-%m-%d")}, []), ({"f": "date", "op": "between", "v": ["2001-01-01", "2002-01-01"]}, []),
            (c("weekday", "in", time.localtime().tm_wday), everything), (c("weekday", "in", (time.localtime().tm_wday + 2) % 7), []), (c("hour", "between", time.localtime().tm_hour, time.localtime().tm_hour + 1), everything),
            (c("folder", "in", "trash"), ["Welcome"]), (c("folder", "not", "inbox"), []), (c("folder", "not", "archive"), everything),
        ):
            with self.subTest(rule):
                self.assertEqual(self.found(rule), want)

    def test_groups(self):
        joao, pdf, sale = {"f": "from", "op": "has", "v": ["joao"]}, {"f": "files", "op": "kind", "v": ["pdf"]}, {"f": "subject", "op": "has", "v": ["sale"]}
        self.assertEqual(self.found(joao, pdf), ["Relatório"])
        self.assertEqual(self.found(pdf, sale, match="any"), ["Big", "Relatório"])
        self.assertEqual(self.found(joao, sale, match="none"), ["Photos"])
        self.assertEqual(self.found({"match": "any", "rules": [joao, sale]}, {"match": "none", "rules": [pdf]}), ["Big", "Lunch"])
        self.assertEqual(self.found({"f": "from", "op": "has", "v": [" "]}, {"f": "nonsense"}, {"f": "date", "op": "on", "v": "2026-99-99"}, joao), ["Lunch", "Relatório"])

    def test_typed(self):
        for q, want in (("joao", ["Lunch", "Relatório"]), ("joao -lunch", ["Relatório"]), ("lunch OR sale", ["Big", "Lunch"]), ('"year in numbers"', ["Relatório"]), ("from:ana", ["Photos"]), ("de:ana tem:imagem", ["Photos"]),
                        ("-from:ana has:attachment", ["Relatório"]), ("has:pdf", ["Relatório"]), ("larger:1mb", ["Photos"]), ("maior:1,2", ["Photos"]), ("newer:7d is:newsletter", ["Big"]), ("older:1w", []), ("in:lixo", ["Welcome"]), ("is:unread joao noon", ["Lunch"]), ("nothing:like this", [])):
            with self.subTest(q):
                self.assertEqual(self.typed(q), want)
        got = self.me.get("list?" + urlencode({"q": "trip photos from:ana"}))["filter"]         # what the page shows as chips
        self.assertEqual(got["rules"], [{"f": "text", "op": "all", "v": ["trip", "photos"]}, {"f": "from", "op": "has", "v": ["ana"]}])

    def test_junk_never_breaks_the_list(self):
        for q in ('{', '{"rules": 5}', '{"rules": [1, {"f": "size", "v": "x"}, {"f": "tag", "v": 7}, {"f": "hour", "v": [1]}]}', "[" * 5000, '{"a":' * 900, "-", "OR OR", 'from:"', "size:>1", "before:99999-99-99", "older:999999999999d"):
            self.assertEqual(self.me.raw("GET", "/api/list?" + urlencode({"q": q}))[0], 200, q[:40])
        deep = {"f": "read", "v": False}
        for _ in range(30):
            deep = {"rules": [deep]}
        self.assertEqual(self.me.post("try", filter=deep)[0], 200)

    def test_saved_search(self):
        s = self.me.post("settings", saved=[{"name": "From João", "filter": {"match": "all", "rules": [{"f": "from", "op": "has", "v": ["joao"]}]}}, {"name": "empty", "filter": {}}])[1]["saved"]
        self.assertEqual([x["name"] for x in s], ["From João"])
        got = self.me.get("list?f=" + s[0]["id"])
        self.assertEqual((got["found"], got["counts"]["unread"][s[0]["id"]]), (2, 2))
        self.assertEqual(self.me.get(f"list?f={s[0]['id']}&filter=files")["found"], 1)
        self.me.post("settings", saved=[])
        self.assertEqual(self.me.get("list?f=" + s[0]["id"])["items"], [])

    def test_rules(self):
        me, rule = self.me, lambda words, *then, **more: {"if": {"match": "all", "rules": [{"f": "subject", "op": "has", "v": [words]}]}, "then": [{"do": d, "v": v} for d, v in then], **more}
        self.addCleanup(me.post, "settings", auto=[])
        folder, label = me.post("folder", do="create", name="Bills")[1]["id"], me.post("folder", do="create", name="Pay", files=2)[1]["id"]
        self.assertEqual(me.post("settings", auto=[rule("x")])[0], 400)
        self.assertEqual(me.post("settings", auto=[{"if": {}, "then": [{"do": "star"}]}])[0], 400)
        me.post("settings", auto=[rule("bill", ("move", folder), ("tag", label), ("star", ""), stop=True), rule("bill", ("trash", "")), rule("off", ("trash", ""), on=False), rule("gone", ("move", "f-gone")), rule("prize", ("nospam", ""))])
        for subject in ("Bill 7", "off", "gone"):
            deliver(mail("a@b.co", subject, to="vera"), to="vera")
        spam = dict(html='<a href="http://185.2.3.4/x">www.bank.com</a>', Authentication_Results="mx.cloudflare.net; dkim=none; dmarc=fail; spf=fail")
        deliver(mail('"support@bank.com" <x@promo.example>', "URGENT!!! ACCOUNT BLOCKED prize", "Verify your account now. Act now.", to="vera", **spam), to="vera")
        deliver(mail('"support@bank.com" <x@promo.example>', "URGENT!!! ACCOUNT BLOCKED", "Verify your account now. Act now.", to="vera", **spam), to="vera")
        m = wait(lambda: me.find("Bill 7", folder))
        self.assertEqual((m["star"], m["tags"]), (1, [label]))
        wait(lambda: me.find("off") and me.find("gone") and me.find("URGENT!!! ACCOUNT BLOCKED prize") and me.find("URGENT!!! ACCOUNT BLOCKED", "spam"))
        t = me.post("try", rule=True, keys=True, filter=rule("bill")["if"])[1]
        self.assertEqual((t["n"], t["keys"]), (1, [m["key"]]))
        for subject in ("Bill 7", "off", "gone", "URGENT!!! ACCOUNT BLOCKED prize"):
            for f in (folder, "inbox"):
                if x := me.find(subject, f):
                    me.post("act", keys=x["keys"], do="move", value="spam")

    def test_old_rules_still_work(self):
        """Version 2 wrote them another way."""
        import sqlite3
        self.me.post("settings", theme="dark")
        db = sqlite3.connect(os.path.join(home, ".app", "mail.db"), timeout=10)
        old = json.loads(db.execute("SELECT data FROM settings WHERE user='vera'").fetchone()[0])
        self.addCleanup(self.me.post, "settings", auto=[])
        with db:
            db.execute("UPDATE settings SET data=? WHERE user='vera'", (json.dumps({**{k: v for k, v in old.items() if k != "auto"}, "rules": [{"field": "any", "text": "Quarterly", "do": "archive", "folder": ""}]}),))
        db.close()
        deliver(mail("a@b.co", "x", "the quarterly numbers", to="vera"), to="vera")
        m = wait(lambda: self.me.find("x", "archive"))
        self.assertEqual(self.me.get("boot")["settings"]["auto"][0]["then"], [{"do": "archive", "v": ""}])
        self.me.post("act", keys=m["keys"], do="move", value="spam")


class Setup(unittest.TestCase):
    def test_first_run(self):
        """Answer the questions on a real terminal, then check what was written."""
        import pty
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        target = os.path.join(folder, "mail")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MAIL_", "SMTP_", "BREVO_"))}
        env["MAIL_HOME"] = target
        with warnings.catch_warnings():                       # the fake relay is a thread, the child replaces itself at once
            warnings.simplefilter("ignore", DeprecationWarning)
            pid, fd = pty.fork()
        if not pid:
            os.execve(sys.executable, [sys.executable, APP, "setup"], env)
        for answer in ("My.Example.org", "sam", PASSWORD, PASSWORD, "me", "", "it's $HOME"):
            out = b""
            while not out.endswith(b": "):
                out += os.read(fd, 1024)
            time.sleep(0.2)
            os.write(fd, answer.encode() + b"\n")
        out = b""
        try:
            while chunk := os.read(fd, 1024):
                out += chunk
        except OSError:                                       # how Linux says the other end closed
            pass
        self.assertEqual(os.waitpid(pid, 0)[1], 0, out)
        settings = os.path.join(target, "env.sh")
        self.assertEqual(os.stat(settings).st_mode & 0o777, 0o600)
        show = '. "$1"; printf "%s|%s|%s" "$MAIL_DOMAIN" "$SMTP_KEY" "${#MAIL_SECRET}"'
        got = subprocess.run(["bash", "-c", show, "x", settings], capture_output=True, text=True).stdout
        self.assertEqual(got.rsplit("|", 1)[0], "my.example.org|it's $HOME")
        self.assertGreater(int(got.rsplit("|", 1)[1]), 30)
        with open(os.path.join(target, "accounts.json")) as f:
            self.assertTrue(json.load(f)["sam"]["admin"])
        self.assertNotEqual(subprocess.run([sys.executable, APP, "setup"], env=env, capture_output=True).returncode, 0)


class Languages(unittest.TestCase):
    with open(os.path.join(ROOT, "lang", "pt.json"), encoding="utf-8") as f:
        pt = json.load(f)

    def test_the_browser_decides_until_you_do(self):
        def signin(**headers):
            return request("GET", "/", headers=headers)[2].decode()
        self.assertIn('<html lang="en">', signin())
        self.assertIn("Your mail", signin())
        self.assertIn("O seu correio", signin(**{"Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}))
        self.assertIn("Your mail", signin(**{"Accept-Language": "xx-YY,en;q=0.5"}))
        status, headers, _ = request("GET", "/?lang=pt")
        self.assertEqual((status, headers["Location"]), (303, "/"))
        chosen = headers["Set-Cookie"].split(";")[0]
        self.assertIn('<html lang="pt">', signin(**{"Cookie": chosen, "Accept-Language": "en"}))
        self.assertIn(self.pt["Recover your account"], request("GET", "/recover", headers={"Cookie": chosen})[2].decode())
        self.assertNotIn("Set-Cookie", request("GET", "/?lang=../x")[1])

    def test_two_people_two_languages(self):
        alice, bob = Browser("alice"), Browser("bob")
        self.assertEqual(bob.get("boot")["settings"]["lang"], "")
        self.assertIn(["pt", "Português"], bob.get("boot")["langs"])
        self.assertEqual(bob.post("settings", lang="pt")[1]["lang"], "pt")
        self.addCleanup(bob.post, "settings", lang="")
        self.assertIn("/assets/lang-pt.js", bob.raw("GET", "/")[2].decode())
        self.assertIn("/assets/lang-en.js", alice.raw("GET", "/")[2].decode())
        self.assertEqual(json.loads(request("GET", "/manifest.webmanifest?lang=pt")[2])["name"], self.pt["Mail"])
        self.assertIn(self.pt["There is something new in your mail."], bob.raw("GET", "/sw.js")[2].decode())
        errors = [who.post("password", now="wrong", new="long enough")[1]["error"] for who in (alice, bob)]
        self.assertNotEqual(*errors)
        self.assertEqual(errors[1], self.pt[errors[0]])

    def test_what_is_written_for_you_is_in_your_language(self):
        alice = Browser("alice")
        alice.post("admin", do="unlock", password=PASSWORD)
        ines = Browser()
        for do, subject in (("create", "Welcome to your mail"), ("reset", self.pt["The administrator gave you a new password"])):
            status, answer = alice.post("admin", do=do, user="ines")
            self.assertEqual(status, 200, answer)
            ines.form("/login", user="ines", password=answer["password"])
            ines.step(a="my own password", b="my own password")
            ines.csrf = ines.get("boot")["csrf"]
            wait(lambda: ines.find(subject))
            ines.post("settings", lang="pt")              # so the second note is in Portuguese; Alice stays in English


if __name__ == "__main__":
    unittest.main()
