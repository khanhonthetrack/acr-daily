# Translations

The app and the website speak **English, Polski, Magyar, 日本語, Deutsch, Français, Español, Italiano, Português
(Brasil) and 简体中文**. The commentary on WATCH has its own packs in the same ten languages (see [watch.md](watch.md)),
and CODRIVER's pace notes come in each language's own co-driver words (`server/src/pacenotewords.js`).

## How it works

- **The app** starts in Windows' display language the first time (English if it isn't one of these). SETTINGS or the
  launcher's sign-in screen switch it, and the app restarts in the new language. `ACR_DAILY_LANG=de` forces one while
  developing.
- **The website** follows `?lang=`, then the `lang` cookie set by the header's picker, then the browser's
  Accept-Language. The API answers in the request's language too, so the app gets the server's messages in its own.
- **The words are the English text itself**, marked in the code like gettext: `_('...')` and `n_(one, other, n)` in the
  app (Python `%` formats; `%2$s` in a translation reorders values), `t('...')`, `tq('...')`, `tn(...)` on the server and
  `${tq('...')}`, `F(...)`, `P(...)` inside a page's script (`{0}`, `{1}` for values). `N_('...')` marks a string to be
  translated later, where it's used. The API's error messages are collected from `err('...')` and similar.
- **The catalogs**: `client/acr_daily/locales/<code>.json` (the app) and `server/src/locales/<code>.js` (the website and
  the API), English to the language. A plural is a list of the language's CLDR forms: Polish has three, Hungarian,
  Japanese and Chinese one, the others two. A string with no translation shows in English.

## After changing any text

```bat
python tools/i18n/extract.py api              :: rewrites server/src/locales/api.js (the API's messages)
python tools/i18n/extract.py check            :: what each language is missing, no longer uses, or gets wrong
python tools/i18n/extract.py list app         :: every English string of the app (or web)
node server/test/pages_i18n_check.mjs pl      :: builds every page in a language and compiles its scripts
node server/test/pages_i18n_check.mjs pseudo  :: every word wrapped in quotes and < to catch escaping bugs
```

`check` flags translations whose values (`%s`, `{0}`), plural forms or markup don't match the English. Every language
is fully translated today, so a change that adds text should add its translations in the same commit.

The changelog's lines (`server/src/changelog.js`) are in `N_()`, so `check` lists them too. The website's /changelog and
the app's WHAT'S NEW screen show them in the reader's language; the Discord post and the GitHub release stay English.

## Not translated

The game's own menu names (Racing › Rally › Rally Weekend...), stage and car names, the admin page, Discord posts, and
anything drivers and organizers write (messages, event descriptions, stewards' reasons).

## A new language

Add its catalogs, then an entry in `LANGS` in `client/acr_daily/i18n.py` (with its Windows language id in `_WIN_LANG`)
and in `server/src/i18n.js` (with its import and `CATALOGS` entry). If it counts differently, add a plural rule in
`plural_index` / `pluralIndex` and its number of forms in `NFORMS` in `tools/i18n/extract.py`. A language translated but
not offered yet goes in `PAUSED`; `check --all` includes it.
