# Commentary subtitles: work in progress

The user asked for this on 3 Dec 2026:

> In the meantime without foreign commentary, implement commentary subtitles at the very top (not in a box, just text)
> for the english commentaries, for all 10 (yes, including english) languages. Make sure that any replay signs should
> be below the subtitles. Add in settings that you can turn off or on subtitles.

Branch: `commentary-subtitles` (worktree `D:\ACR-Daily-subs`, from origin/main cc0a7f8d), continued on
`ccr-31a42661-qkrpvf` (translations). Not released yet.

## Done on the branch

- **commentator.py**
  - `DEFAULTS['subs'] = True`. This is a new key, not the old `'text'`, because the bottom-left caption the user
    removed on 1 Dec may still be saved as False on players' PCs.
  - `Booth.subtitle(lang, now)` returns `{'text', 'voice'}` for the line being said, or None. It stays up as long as
    the old caption did (`CAPTION_LINGER_S`).
  - `subs_table(folder, lang)` reads `<bank folder>/subs/<lang>.json` (`{"lines": {line id: words}}`, or a flat
    dict), cached per folder and language. A line with no translation shows its English words.
  - `fill_slots()` writes `{TIME}`, `{GAP}` and `{CLOCK}` as numbers (1:23.5, or 1:23,5 where the language uses a
    decimal comma). `now_line['vals']` keeps the values the line was said with.
  - `subtitle(a, now)` returns the subtitle in the app's language (`app_lang()`), or None when SETTINGS has
    subtitles off.
- **ig_watch.py**
  - `overlay()` wraps `_overlay()` with `_with_subtitle()`, which draws the words as a top layer. They're centred,
    plain text with a shadow and no box, white for the lead and slightly softer for the analyst. Sizes are `SUB_SIZE`
    26 and `SUB_W` 1500 in the 1080-high units.
  - `_band(a)` keeps a `SUB_H` (86) band free at the top of the main layout, the TV replay layout (the REPLAY bug
    now sits below it) and the studio layout. There's no band when commentary or subtitles are off.
- **ig_settings.py**: SETTINGS > Commentary has a new **Subtitles** switch (`comm_subs`).
- **locales**: "Subtitles" and its description are translated into all 9 languages.
- **tests**: `tests/test_commentary_subtitles.py` (6 tests) and an updated `test_commentator` defaults test. The
  commentary tests pass. In the full suite, 5 window/save tests fail only while the game is running.

## Translations (3 Dec 2026, a cloud session)

- `tools/commentary/subs.py` takes every English line straight from `tools/commentary/en/*.txt` (no recorded bank
  needed): 24,078 unique lines (number clips `nl_*`/`nc_*` left out), names.py's 110 templates (`{n}` the driver) and
  numbers.py's countries. Translated by Claude into fr, de, es, it, pt (Brazil), pl, hu, ja and zh, 15 chunks a
  language, then `subs.py check` (every line there, slots kept) and `subs.py build`.
- Keyed by the English words (record.shown), not the line id: a mixed two-voice line's `t2` is found too (the old
  TODO 2 is gone), and a driver's own line is matched by its template with the name put back in.
- Shipped **in the app**: `client/acr_daily/commentary/subs/<lang>.json.gz` (build.bat already bundles
  `acr_daily\commentary`), so no new 700 MB English pack is needed (the old TODO 3 is gone). A readable copy is in
  `tools/commentary/subs/<lang>.json`. `en.json.gz` holds only the countries' English names.
- `fill_slots` now also writes `{RANK}` `{RATING}` `{RACES}` `{COUNT}` `{STAGE}` and `{COUNTRY}` (its name in the
  language).
- When the English script changes: `subs.py split DIR`, translate only the new lines, `check`, `build`.

## TODO

1. **In-game check (not done).** Check on 3440x1440 and on 16:9:
   - The band's height, and that two-line subtitles fit (German and Hungarian run longer than English).
   - Shadow readability on snow and sky.
   - CJK wrapping (ja and zh have no spaces: check that the mod's `wrap` breaks them) and that the font has the glyphs.
   - The TV titles and stand-by screens. The subtitle is drawn over them, with no band.
   - The TV "moving to" notice and graphics 'off'. Neither has a band, so the subtitle is drawn over them.
   - The wipe. The subtitle layer currently sits above it. Decide whether it should hide during a wipe.
   - The mod's appui margin (36x30), in case the words sit too close to the top edge.
2. **Number words for ja and zh.** `fill_slots` writes 1:23.5. Check that this reads naturally, or use 1分23秒5.
3. **Optional:** a subtitles line in WATCH's spectator menu (`watch.py` MENU), and the same text on the OBS feed
   (`broadcastfeed.py`).
4. Changelog entry, release, following the usual release flow. The app part only reaches players in a release.
