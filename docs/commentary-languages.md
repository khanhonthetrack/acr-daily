# Commentary in other languages (F0 only)

The user, 2 Dec 2026: revisit the 9 other languages, bring in everything built in the game, let players pick the
commentary (and so download it), the same quality as English, **David, Ava and Jimmie in every language**, and record
**only on the F0 (free) Azure key**. F0 gives 500,000 characters a month (`record.py --f0` keeps to 490,000, counts
Chinese and Japanese double, logs `tools/commentary/usage-f0.json`).

## Where each language stands (2 Dec 2026)

| | Lines (English 15,371) | Every in-game feature | Booth | Driver names |
|---|---|---|---|---|
| English | 15,371 | yes | David, Ava, Jimmie (S0) | all 931, ~48 clips each |
| fr | 6,135 written | written; recorded with the recast | **David, Ava, Jimmie** (recast under way) | not yet |
| de it es pt pl hu ja zh | ~5,850-6,240 | yes (recorded 2 Dec) | their own pair (Florian/Seraphina...) | 579 drivers, 6 clips each |

"Every in-game feature" = the groups English got after 30 Nov: gap to the leader, rank / rating / races / country,
battles on the clock, team radio, ranked and special-event welcomes, studio entry / session / gaps, ranked stages and
results, picking a chat up again (`<lang>/50_features.txt`), and the numbers they need: 60-99, hundreds, thousands,
the 64 ranking countries (`numbers.py`, joined by each language's rules in `commentator.number_keys`).

French ships its current pack (Rémy and Vivienne, `fr-cba3556b8f`) until its recast is fully recorded, so its booth
never mixes two casts.

## Picking a language

SETTINGS > Commentary > Language: APP LANGUAGE (the default) or any language with a pack (its size shown until
downloaded). Picking one downloads its pack (`commentator.packs.ensure`); English plays until it lands, then the booth
switches. Setting: `commentary.lang`.

## The months ahead (F0)

Full English parity is ~2M characters a language (lines ~365k, driver names ~1.6M), ~18M for all 9: years on F0. In
order, each month as the quota allows:

1. **January**: finish the French recast (~75k), then the Japanese recast (David, Ava, Jimmie speaking Japanese,
   ~215k counted), then French names for the most active drivers (`--names-limit`).
2. Then one or two recasts a month (de, it, es, pt, pl, hu, zh: ~200-270k each), each language's text renamed first
   (as `fr`: names, French elision; check the reporter's grammatical gender: Jimmie is a man).
3. Then the lines English has beyond these (its 2x banter and scenes: ~10,000 lines a language) and every driver's
   names (`names.py --from-file` with the live `players` table, then `record.py --f0 --names-limit N`).

Run one recorder at a time (usage logs clobber each other). Never pass `--no-names` to a language whose names are
recorded in its current voices: `write_bank` deletes clips not in the bank.

## Note on F0 audio

On 1 Dec 2026 the F0 audio was judged not to be shippable (`D:\ACR-Daily-archive\commentary-F0\README.txt`); on 2 Dec
the user decided to ship F0 recordings ("Yes, ship F0 audio").
