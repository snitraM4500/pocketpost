#!/usr/bin/env python3
"""Pack src/ into one file.

  python build.py            English  -> dist/mail_app.py
  python build.py pt         Portuguese -> dist/mail_app.pt.py  (any lang/<code>.json works the same way)

A language file maps pieces of the English source to their translation. The longest match wins, so an
entry may include a little of the code around a word when the same word needs two translations.
"""
import base64, hashlib, json, os, re, sys, zlib

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "src")
TYPES = {"svg": "image/svg+xml", "woff2": "font/woff2", "css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8",
         "html": "text/html; charset=utf-8", "png": "image/png", "webmanifest": "application/manifest+json"}
BINARY = ("png", "woff2")


def build(lang="en"):
    table = json.load(open(os.path.join(here, "lang", lang + ".json"), encoding="utf-8")) if lang != "en" else {}
    find = re.compile("|".join(map(re.escape, sorted(table, key=len, reverse=True)))) if table else None
    used = set()

    def read(name):
        with open(os.path.join(src, name), "rb") as f:
            data = f.read()
        if not find or name.rsplit(".", 1)[-1] in BINARY:
            return data
        return find.sub(lambda m: used.add(m[0]) or table[m[0]], data.decode()).encode()

    names = sorted(n for n in os.listdir(src) if n.rsplit(".", 1)[-1] in TYPES and not n.startswith("extra."))
    raw = {n: read(n) for n in names}
    assert b"//@EXTRA@" in raw["app.js"]
    raw["app.js"] = raw["app.js"].replace(b"//@EXTRA@", read("extra.js"))
    raw["app.css"] += read("extra.css")
    version = hashlib.sha256(b"".join(raw.values())).hexdigest()[:10]
    lines = ["import zlib"]
    for n, b in raw.items():
        ext = n.rsplit(".", 1)[-1]
        if ext == "html":
            b = b.replace(b"%V%", version.encode())
        if ext == "js":
            b = b.replace(b'"/assets/icon.svg"', f'"/assets/icon.svg?v={version}"'.encode())
        packed = base64.b85encode(zlib.compress(b, 9)).decode()
        lines.append(f"ASSETS[{n!r}] = ({TYPES[ext]!r}, zlib.decompress(base64.b85decode({packed!r})))")
    code = read("server.py").decode()
    assert "#@ASSETS@" in code and "#@EXTRA@" in code
    code = code.replace("#@EXTRA@", read("extra.py").decode() + read("accounts.py").decode()).replace("#@ASSETS@", "\n".join(lines))
    stale = sorted(set(table) - used)
    if stale:
        sys.exit("These entries of lang/%s.json no longer match the source:\n%s" % (lang, "\n".join(stale)))
    out = os.path.join(here, "dist", "mail_app.py" if lang == "en" else f"mail_app.{lang}.py")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(code)
    print(f"{os.path.relpath(out, here)}  {len(code) // 1024} KB  assets {version}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "en")
