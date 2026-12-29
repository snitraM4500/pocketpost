# Contributing

Bug reports, translations and fixes are welcome. For a larger change, open an issue first so we can agree on it.

- Edit the files in `src/`, never `dist/`. Then run `python3 build.py`.
- No dependencies: the app has to run in Termux on an old phone with nothing but Python.
- Run `python3 -m unittest discover tests` before you open a pull request. Add a test for what you change.
- Never put real mail, addresses or keys in an issue, a test or a screenshot. Use `example.com`.

`src/server.py`, `filters.py`, `extra.py` and `accounts.py` become one Python file. `app.js`, `extra.js` and `filters.js` become one script, and so do the style sheets.

## Translations

The texts are in English in the source, as `tr("Text")`. `lang/<code>.json` gives each one in another language. To add a language:

1. Copy `lang/pt.json` to `lang/<code>.json`, for example `lang/es.json`.
2. At the top, write the language's own name, its locale and its decimal separator: `"": {"name": "Español", "locale": "es-ES", "decimal": ","}`.
3. Translate the text on the right of each line. Leave the English on the left as it is.
4. Run `python3 build.py`. It lists what is missing and stops at what doesn't match. A missing text shows in English.

Some things to know:

- `{0}` and `{1}` are filled in by the app. Keep them, in any order.
- `##` starts a note for you. In `Archive##verb`, only `Archive` is the text. Don't copy the note.
- `{name}` in the texts about sending to each person separately is a word people type. Translate it the same way everywhere.
- Search words such as `from:` and `is:unread` are understood in English and Portuguese only. Leave them in English.
- If your language has more than one plural, write them all in the entry for the plural, separated by `|`, in this order: two, few, many, other. Leave out the ones it doesn't have. Russian: `few|many|other`.

To change an English text, change it in the source and on the left side in every language file.
