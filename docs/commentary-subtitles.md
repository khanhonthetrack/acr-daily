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

## Done since (4 Dec 2026, merged into ccr-a78dda31-3btseq)

- **tools/commentary/subs.py** builds `recorded/en/subs/<lang>.json` for the 9 languages from the recorded English
  bank: unique texts translated once and mapped back to every id; slots and `{n}` checked (a bad answer is asked again,
  then left in English); resumable cache; backends `--backend claude` (ANTHROPIC_API_KEY), `--backend azure`, or
  `--export` / `--import` for any other translator; `--count` to see the size without a key. NOT RUN: the recorded
  bank isn't in git, and nothing was spent.
- **Driver-name lines** are translated as one template with `{n}`; `name_line()` now carries `nm` and `subtitle()`
  puts the name in.
- **Two voices at once:** record.py writes `id2`; subs.py keys the second half `id2` or `<id>#2` (what the existing
  bank has) and `Booth.subtitle` looks up the same.
- **pack.py** puts `subs/*.json` in the pack and in its version hash (so players fetch the new one).
- **ja / zh** write a time as 1分23秒5.
- **Changelog:** a 0.2.7 entry with its translations (server catalogs). `__version__` is NOT bumped.
- Tests: `test_commentary_subtitles.py` (11). The client tests that need tkinter can't run in the cloud sandbox.

## Still to do (needs the user's machine, money or OK)

1. Run `python tools/commentary/subs.py <langs> --backend claude|azure` on the machine with the recorded bank (cost:
   about 8M characters), then `python tools/commentary/pack.py en`, update `client/acr_daily/commentary/packs.json`,
   upload to the `commentary-packs` release.
2. In-game check on 3440x1440 and 16:9: band height and two-line subtitles; shadow on snow and sky; ja/zh wrapping
   (no spaces: does the mod's `wrap` break them?); TV titles / stand-by screens, the "moving to" notice and graphics
   'off' (no band, subtitle drawn over); the wipe (the layer sits above it: should it hide?); the mod's appui margin
   (36x30).
3. Optional, not done: a subtitles line in WATCH's spectator menu (`watch.py` MENU) and the text on the OBS feed
   (`broadcastfeed.py`).
4. Release: bump `__version__` to 0.2.7, the usual flow.
