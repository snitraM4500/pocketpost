#!/usr/bin/env python3
"""Pack src/ and lang/ into one file.

  python build.py            -> dist/mail_app.py, with every language in lang/
  python build.py --check    only checks lang/ against the source

The texts are written in English in the source, as tr("Text"). lang/<code>.json gives each one in another
language. A text that is missing there shows in English; one the source no longer has stops the build.
"""
import base64, hashlib, html, json, os, re, sys, zlib

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "src")
TYPES = {"svg": "image/svg+xml", "woff2": "font/woff2", "css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8",
         "html": "text/html; charset=utf-8", "png": "image/png", "webmanifest": "application/manifest+json"}
CALL = re.compile(r"""\btr\(("(?:[^"\\\n]|\\.)*"|'[^'"\\\n]*')""")
HOLES = re.compile(r"\{\d\}")


def read(name):
    with open(os.path.join(src, name), "rb") as f:
        return f.read()


def texts(*names):
    found = set()
    for name in names:
        code = read(name).decode()
        found |= {json.loads('"' + m[1:-1] + '"') for m in CALL.findall(code)} | {html.unescape(m) for m in re.findall(r"\{\{(.+?)\}\}", code) if name != "server.py"}
    return found


def languages(wanted):
    """Every lang/<code>.json: its header and its texts, checked against the source."""
    langs, wrong = {}, []
    for file in sorted(os.listdir(os.path.join(here, "lang"))):
        code = file.removesuffix(".json")
        with open(os.path.join(here, "lang", file), encoding="utf-8") as f:
            table = json.load(f)
        head = table.pop("", {})
        if not re.fullmatch(r"[a-z]{2,3}", code) or not head.get("name") or not head.get("locale"):
            wrong.append(f'{file}: name it <code>.json and start it with "": {{"name": "...", "locale": "..."}}')
        for text, said in table.items():
            if text not in wanted:
                wrong.append(f"{file}: not in the source any more: {text!r}")
            elif said and sorted(set(HOLES.findall(text))) != sorted(set(HOLES.findall(said))):
                wrong.append(f"{file}: the names in braces differ: {text!r} -> {said!r}")
        missing = sorted(wanted - {t for t, said in table.items() if said})
        if missing:
            print(f"{file}: {len(missing)} texts are not translated and will show in English:\n  " + "\n  ".join(map(repr, missing)))
        langs[code] = {"name": head.get("name", code), "locale": head.get("locale", code), "decimal": head.get("decimal", "."), "text": {t: said for t, said in table.items() if said}}
    if wrong:
        sys.exit("\n".join(wrong))
    return langs


def build():
    names = sorted(n for n in os.listdir(src) if n.rsplit(".", 1)[-1] in TYPES and not n.startswith(("extra.", "filters.")))
    page = texts("app.js", "extra.js", "filters.js")
    server = texts("server.py", "extra.py", "filters.py", "accounts.py", "sw.js", *(n for n in names if n.endswith(".html")))
    langs = languages(page | server)
    if "--check" in sys.argv:
        return
    raw = {n: read(n) for n in names}
    assert b"//@EXTRA@" in raw["app.js"]
    raw["app.js"] = raw["app.js"].replace(b"//@EXTRA@", read("extra.js") + read("filters.js"))
    raw["app.css"] += read("extra.css") + read("filters.css")
    for code, x in {"en": {"locale": "en-GB", "text": {}}, **langs}.items():
        said = {"code": code, "locale": x["locale"], "text": {t: s for t, s in x["text"].items() if t in page}}
        raw[f"lang-{code}.js"] = f"window.LANG = {json.dumps(said, ensure_ascii=False)};\n".encode()
    version = hashlib.sha256(b"".join(raw.values())).hexdigest()[:10]
    lines = ["import zlib"]

    def pack(b):
        return f"zlib.decompress(base64.b85decode({base64.b85encode(zlib.compress(b, 9)).decode()!r}))"

    for n, b in raw.items():
        ext = n.rsplit(".", 1)[-1]
        if ext == "html":
            b = b.replace(b"%V%", version.encode())
        if ext == "js":
            b = b.replace(b'"/assets/icon.svg"', f'"/assets/icon.svg?v={version}"'.encode())
        lines.append(f"ASSETS[{n!r}] = ({TYPES[ext]!r}, {pack(b)})")
    for code, x in langs.items():
        said = {**x, "text": {t: s for t, s in x["text"].items() if t in server}}
        lines.append(f"LANGS[{code!r}] = json.loads({pack(json.dumps(said, ensure_ascii=False).encode())})")
    code = read("server.py").decode()
    assert "#@ASSETS@" in code and "#@EXTRA@" in code
    code = code.replace("#@EXTRA@", (read("filters.py") + read("extra.py") + read("accounts.py")).decode()).replace("#@ASSETS@", "\n".join(lines))
    out = os.path.join(here, "dist", "mail_app.py")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(code)
    print(f"{os.path.relpath(out, here)}  {len(code) // 1024} KB  assets {version}  languages en {' '.join(langs)}")


if __name__ == "__main__":
    build()
