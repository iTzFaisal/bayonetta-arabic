# iTzFaisal-Arabic: Bayonetta (Switch) in Arabic

An unofficial fan localization that replaces **English** with **العربية**: subtitles, menus, HUD, tutorials, item, weapon and combo descriptions, and lore books.

Title ID `010076F0049A2000`, built for and tested with **v1.1** (update v65536). You need your own copy of the game.

<div dir="rtl">

## بالعربية

تعريب غير رسمي للعبة Bayonetta على نينتندو سويتش، يحل محل اللغة الإنجليزية ويشمل الترجمة النصية والقوائم والواجهة والشروحات والأوصاف.

**طريقة التثبيت على محاكي Eden:**

1. انسخ المجلد `iTzFaisal-Arabic` إلى `%APPDATA%\eden\load\010076F0049A2000\`
2. شغّل اللعبة ولغة النظام هي **الإنجليزية**. إن كنت قد غيّرت لغة اللعبة إلى الإسبانية من أجل الإصدار السابق، فأعدها إلى الإنجليزية.

لإزالة التعريب، احذف المجلد. لا يعدل التعريب أي ملف من ملفات اللعبة.

</div>

## Install

Get the `iTzFaisal-Arabic` folder from a release, or [build it](#build) (it ends up in `dist/`).

- **Eden and other yuzu-based emulators:** copy `iTzFaisal-Arabic` into the game's mod folder, `%APPDATA%\eden\load\010076F0049A2000\` for Eden.
- **Console (Atmosphere), untested:** copy `iTzFaisal-Arabic/romfs` to `sdmc:/atmosphere/contents/010076F0049A2000/romfs`.

Play with the system language set to **English** (the default in Eden). The voices are not changed.

**Updating from the first release, which replaced Spanish:** delete the old `iTzFaisal-Arabic` folder before copying the new one, and set the game's language back to English (in Eden: right-click the game > Properties > System > Language).

To uninstall, delete the folder. No game file is modified.

## Status

- All text and about 1,600 menu images are translated.
- Checked in-game: title menu, options, save and chapter screens, pause menu, opening and prologue cutscenes, first combat tutorials.
- **Not yet checked in-game:** later chapters, enemy introduction cards, shop, lore books, results screens. Some lines were translated without seeing the scene, so an occasional "you" may have the wrong gender.
- Left in English: the BAYONETTA logo, staff credits and a few stylised titles. Screens are not mirrored. In the options, `English` under subtitle language also gives Arabic; the label is shared with the voice language.

Found a mistake? Open an issue with a screenshot.

## Build

Requires [uv](https://docs.astral.sh/uv/). Developed on Windows; commands below are for Git Bash.

1. Dump the RomFS of your own copy **with update v1.1 applied**, and put `data00.cpk`, `data13.cpk` and `data14.cpk` in `work/romfs/`.
2. Extract the game data (once):

   ```sh
   export PYTHONUTF8=1
   uv sync
   uv run tools/extract_cpk.py    # -> work/x, work/x14
   uv run tools/extract_text.py   # -> text/en.json
   uv run tools/split_chunks.py   # -> text/chunk_*.json
   uv run tools/catalog_ui.py     # -> work/ui_catalog.json, work/crops, work/sheets
   ```

3. Build (about 3 minutes):

   ```sh
   uv run tools/build_mod.py           # everything -> dist/iTzFaisal-Arabic
   uv run tools/verify_ui.py           # overlap / damage check
   uv run tools/build_mod.py release   # dist/iTzFaisal-Arabic.zip
   ```

   After the first full build, `build_mod.py mes pack` rebuilds only the text and `build_mod.py ui pack` only the images.

## Edit the translation

| What | Where |
|---|---|
| Subtitles / descriptions | `text/ar_00..07.json` (id -> Arabic; English in the generated `text/en.json`; `\|` = line break, `[8053]` = button icon) |
| Corrections, global term replacements | `text/fixups.json` |
| Menu images | `text/ui/*.json`, overrides in `text/ui_fixups.json` (numbers refer to `work/crops/NNNN.png`) |
| Glossary and style | `text/GUIDE.md`, `text/UI_GUIDE.md` |

## How it works

- The game looks for loose files in RomFS before its CPK archives, so the mod is only loose files in `mess/us` and `id/us`, the folders used for English. A menu file missing from the current language's folder is looked up in `us`, then `jp`.
- **Text (`.mes`)**: 16-bit glyph codes plus an embedded font per file. Lines are shaped with HarfBuzz, rasterised, and cut at glyph boundaries into unique slices, stored in visual order. Glyph `kind` 3 selects zero letter spacing, so letters join.
- **UI (`.idd`)**: text is baked into sprites. The bundles are made from the Spanish versions, or the US ones where no Spanish version exists. Each sprite is redrawn in the measured style of the original (size, gradient, outline, glow), and the layout elements using it are rescaled by the same ratio so nothing is stretched.

## License

- Code (`tools/`): [MIT](LICENSE)
- Arabic translation and guides (`text/`): [CC BY-NC-SA 4.0](LICENSES/CC-BY-NC-SA-4.0.txt), to the extent of the translator's own rights
- Fonts (`fonts/`): El Messiri and Markazi Text, SIL Open Font License (texts alongside the fonts)

Bayonetta and its content belong to SEGA, PlatinumGames and their respective owners. This project is not affiliated with or endorsed by them or Nintendo. This repository contains no game files or keys; please don't ask for them.
