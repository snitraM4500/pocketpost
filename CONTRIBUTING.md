# Contributing

Bug reports, translations and fixes are welcome. For a larger change, open an issue first so we can agree on it.

- Edit the files in `src/`, never `dist/`. Then run `python3 build.py`.
- No dependencies: the app has to run in Termux on an old phone with nothing but Python.
- Run `python3 -m unittest discover tests` before you open a pull request. Add a test for what you change.
- Never put real mail, addresses or keys in an issue, a test or a screenshot. Use `example.com`.

`src/server.py`, `extra.py` and `accounts.py` become one Python file. `app.js` and `extra.js` become one script, and so do the two style sheets.

## Translations

`lang/pt.json` pairs each English text in the source with its Portuguese one. To add a language, copy it to `lang/<code>.json`, translate the right-hand side, keep names in braces such as `{name}` as they are, and run `python3 build.py <code>`. A key may include some code around a word when the same English word needs two translations; keep that code unchanged.

If you change an English text, the build tells you which entries no longer match.
