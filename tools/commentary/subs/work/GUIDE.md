# Translating ACR Daily commentary subtitles

ACR Daily is a rally-racing app. While people WATCH a rally stage, two TV commentators talk (recorded in English):
**David** (L, the lead / play-by-play, a man), **Ava** (C, the analyst / colour commentator, a woman), and sometimes
**Jimmie** (J, the reporter down at the stage, a man). Your translation is shown as a **subtitle** at the top of the
screen while the English is heard, for viewers whose app language is yours.

## Input

`src/cNN.tsv`, one line each: `<n>\t<who>\t<group>\t<English>`
- who: L / C / J as above (`-` for a country name).
- group: the event the line is for (e.g. `welcome`, `crash`, `finish`), or a scene id: consecutive lines with the same
  scene id are one conversation, so translate them as a dialogue that flows.
- `name_*` groups are templates: `{n}` is a driver's name. Keep `{n}` exactly once.
- `country_xx` groups are a country's name: give its plain dictionary form (nominative, no article: fr "États-Unis",
  pl "Polska"). It is put into the 16 lines with `{COUNTRY}` as is, so translate THOSE lines so that a bare,
  uninflected country name fits grammatically (e.g. pl "Kraj: {COUNTRY}!", "Barwy {COUNTRY}..." is WRONG as it needs a
  genitive; prefer a construction like "{COUNTRY} ma szybkich kierowców" or "Reprezentuje kraj: {COUNTRY}").

## Output

`out/<lang>/cNN.tsv`, one line each: `<n>\t<translation>` with the SAME 5-digit n, one output line for EVERY input
line, in order. No header, no commentary, no blank translations, no tabs or newlines inside a translation.

Write it with Bash, appending ~150-250 lines at a time with a quoted heredoc (so quotes/`$` are safe):

    mkdir -p out/<lang>
    cat >> out/<lang>/cNN.tsv <<'EOF_SUBS'
    00001	...
    EOF_SUBS

Use a real tab character between n and the text. Work through the whole file in order (read it in parts with the
Read tool's offset/limit). If interrupted, check the last n in your output and continue after it; never write a line
twice. At the end run `python3 /home/user/acr-daily/tools/commentary/subs.py check /home/user/acr-daily/tools/commentary/subs/work` and fix anything it
reports for your file (it checks that every n is there and the slots match).

## Rules

1. **Slots stay exactly as written**, the same ones, the same number of times: `{TIME}` `{GAP}` `{CLOCK}` `{RANK}`
   `{RATING}` `{RACES}` `{COUNT}` `{STAGE}` `{COUNTRY}` `{n}`. Never translate or remove them. Rearrange the sentence
   around them as your grammar needs. {TIME} is a stage time (1:23.4), {GAP} a time gap (2.3 s), {CLOCK} the time of
   day (21:05), {RANK} a world-ranking position, {RATING} a rating number, {RACES} a count of races, {COUNT} a number of
   entrants, {STAGE} a stage number, {COUNTRY} a country name.
2. **Natural, idiomatic TV-commentary language**, as a native broadcaster would say it, not word for word. Keep the
   jokes, puns and energy: when a pun can't survive, write an equally light line that fits the moment. Keep it about as
   short as the English (it is a subtitle). Keep exclamation marks and the tone (calm / excited / teasing).
3. **Names stay**: David, Ava, Jimmie, ACR Daily, car models (Lancia Delta, Group B, WRC, Rally2...), rally names
   (Monte Carlo, Safari...). Place names: the usual name in your language if there is a well-known one (e.g. de
   "Schweden", "Wales"), else as written. Real people mentioned in jokes stay as named.
4. **"They" is ONE driver**: the English uses singular "they/them/their" for the driver on the stage. Translate it
   as one person (never a plural "ellos/ils/sie/loro/eles/oni"), gender-neutral.
   **Drivers are never he/she**: the English is written to fit anyone. Keep translations gender-neutral for drivers
   (rephrase: "the driver", "this run", passive, a noun instead of a gendered pronoun or participle). The speaker's
   own gender is known. In the `{n}` (name_*) lines above all: NOTHING may agree in gender with {n} (fr "parti",
   "prêt", "le plus rapide", "content"; pl "pojechał"; es "listo", "contento"; it "pronto", "partito"; pt "pronto";
   hu/ja/zh are fine): rephrase ("c'est parti pour {n}", "el mejor tiempo es de {n}"). The speaker's own gender is known: David and Jimmie are men, Ava is a woman (e.g. pl "byłam" for Ava, "byłem" for David).
5. **Speaking to the viewers**: the same register as the app's own text in your language (see below).
6. Keep punctuation conventions of your language (French spaces before ! ? : ; — « » optional; Spanish ¡ ¿; Japanese
   and Chinese full-width 。！？、).

## Your language

- **fr** (French, France): tutoie the viewer as the app does ("ta langue"); "spéciale" for a stage, "chrono" for a
  time, "pilote" for driver (neutral: "pilote" is epicene; avoid il/elle for drivers).
- **de** (German): duzen ("du", "euch" for the audience); "Wertungsprüfung"/"WP" or "Prüfung" for a stage, "Fahrer"
  ok as a generic but prefer neutral wording ("wer am Steuer sitzt", "die Zeit", "dieser Lauf").
- **es** (Spanish, Spain, neutral enough for Latin America): tú; "tramo" for a stage, "piloto" (epicene).
- **it** (Italian): tu / "voi" for the audience; "prova speciale"/"prova", "pilota" (epicene).
- **pt** (Brazilian Portuguese, the app says "tela", "seu idioma"): você; "especial"/"trecho", "piloto".
- **pl** (Polish): ty / "wy" for the audience; "odcinek specjalny" / "OS", "kierowca" generic; avoid gendered past
  tense for drivers (rephrase with impersonal or present forms).
- **hu** (Hungarian): tegeződés; "gyorsasági szakasz" / "szakasz", "versenyző".
- **ja** (Japanese): natural spoken commentary style (実況), polite-casual like Japanese motorsport TV; "ステージ",
  "SS", "ドライバー"; no 彼/彼女 for drivers. Names in katakana: デイビッド, エイヴァ, ジミー; ACR Daily as is.
- **zh** (Simplified Chinese): natural mainland sports-commentary style; "赛段", "车手" (neutral, never 他/她 for a
  driver: use 车手 / 这位车手 / name); names: 大卫, 艾娃, 吉米; ACR Daily as is.
