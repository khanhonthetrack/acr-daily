# Commentary subtitles: work in progress

The user asked for this on 3 Dec 2026:

> In the meantime without foreign commentary, implement commentary subtitles at the very top (not in a box, just text)
> for the english commentaries, for all 10 (yes, including english) languages. Make sure that any replay signs should
> be below the subtitles. Add in settings that you can turn off or on subtitles.

Branch: `commentary-subtitles` (worktree `D:\ACR-Daily-subs`, from origin/main cc0a7f8d). It isn't pushed or
released. The user is moving the rest of this task to another Claude session.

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

## TODO

1. **Translations (the big part, still to decide).** Write `tools/commentary/subs.py`, which builds
   `tools/commentary/recorded/en/subs/<lang>.json` for fr, de, es, it, pt, pl, hu, ja and zh.
   - Lines: 25,292 in the bank, 24,316 unique texts, about 900k characters. That's about 8M characters across the 9
     languages. Translate each unique text once and map it back to every id that uses it.
   - Leave `{TIME}`, `{GAP}` and `{CLOCK}` untouched (539 lines have them). Skip the `nl_*` and `nc_*` number clips
     (626), which are never subtitled on their own.
   - Driver-name lines: 44,688 clips in `bank['names'][sid]['lines'][kind]`, each with its own `id`. They come from
     names.py templates, so translate the templates once and put each driver's name in. Don't translate the clips one
     by one.
   - The method hasn't been chosen. The options given to the user were Azure Translator (needs a Translator resource:
     Free tier 2M characters a month, or S1 at about $80), a Claude API batch with a key file, or Claude subagents.
     Ask the user before spending anything.
2. **Mixed two-voice lines.** 60 lines have `t2`, but the bank has no `id2`, so the second half always shows in
   English. Either make record.py's mix write `id2`, or have subs.py key that half as `<id>#2` and change
   `Booth.subtitle` to match.
3. **Pack.** `pack.py` only zips the files that bank.json points at, so add `subs/*.json` to the English pack. Then
   make a new pack version, update `client/acr_daily/commentary/packs.json`, and upload to the `commentary-packs`
   release. The upload needs the user's OK.
4. **In-game check (not done).** Check on 3440x1440 and on 16:9:
   - The band's height, and that two-line subtitles fit.
   - Shadow readability on snow and sky.
   - CJK wrapping (ja and zh have no spaces: check that the mod's `wrap` breaks them).
   - The TV titles and stand-by screens. The subtitle is drawn over them, with no band.
   - The TV "moving to" notice and graphics 'off'. Neither has a band, so the subtitle is drawn over them.
   - The wipe. The subtitle layer currently sits above it. Decide whether it should hide during a wipe.
   - The mod's appui margin (36x30), in case the words sit too close to the top edge.
5. **Number words for ja and zh.** `fill_slots` writes 1:23.5. Check that this reads naturally, or use 1分23秒5.
6. **Optional:** a subtitles line in WATCH's spectator menu (`watch.py` MENU), and the same text on the OBS feed
   (`broadcastfeed.py`).
7. Changelog entry, push, release, following the usual release flow. The app part only reaches players in a release.
