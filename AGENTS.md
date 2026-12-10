# Bayonetta (Switch) Arabic mod

Replaces English with Arabic using loose RomFS files in `mess/us` and `id/us`. `README.md` covers installing and the file formats. Follow `text/GUIDE.md` (glossary, voice, tags) for any text and `text/UI_GUIDE.md` for sprite JSON.

## Running the tools
- Run from the repo root: scripts use relative `tools/`, `text/` and `work/` paths.
- Use `.venv/Scripts/python` with `PYTHONUTF8=1` set. Dependencies are in `pyproject.toml` / `uv.lock` (`uv sync`, `uv add`).
- Write scripts containing Arabic or `\u` escapes with a file tool; shell heredocs have mangled backslashes here.

```sh
python tools/build_mod.py [mes] [ui] [pack]   # default: all three, about 3 min; `release` zips the packed mod
python tools/check_ar.py text/ar_03.json text/chunk_03.json   # same number in both
python tools/preview_mes.py pause 0,1 r       # .mes name, message ids, r|c -> work/preview.png
python tools/preview_ui.py out.png core.idd:1 # built bundle[:texture index]
python tools/verify_ui.py                     # after every ui build; overlaps/altered/empty must all be 0
```

- There is no test suite. `mes` must report `missing strings 0`, `verify_ui.py` must be clean, and changed sprites or lines need a look in a preview.
- `check_ar.py` reads the raw `ar_*.json`, so it does not see `text/fixups.json`.

## Data flow
- `work/x` (base) and `work/x14` (update, takes priority for UI) -> `work/out` -> `dist/`. Edit `text/` or `tools/`, never `work/out` or `dist/`.
- `pack` deletes `dist/` and copies all of `work/out`, so both `mes` and `ui` output must already be there.
- `work/` is git-ignored and holds the extracted game data and sprite catalog. Do not clean it; regenerating needs a RomFS dump (README, Build).
- `text/en.json` and `text/chunk_*.json` are the game's own script: generated and git-ignored. This repo is meant to be public, so never commit them or any other game content.
- Text is built from the **US** `.mes` files (structure and timing), UI from the **Spanish** `.idd` files, or the US one where there is no Spanish version (`source()` in `catalog_ui.py`). Both are written to the `us` folders. The game looks for a UI file in the current language, then `us`, then `jp`.

## Easy to break
- Translations are keyed by position: `text/en.json` ids (`extract_text.py`) and sprite numbers (`catalog_ui.py`). Changing extraction order, filtering or deduplication silently attaches translations to the wrong lines or sprites.
- `fixups.json`: `id` entries replace the whole string and skip the `replace` list. `ui_fixups.json` merges over `text/ui/*.json`; `null` drops a sprite, `"replace": true` discards the base entry.
- Keep Arabic in logical order in JSON. The builder shapes and reverses it; do not pre-shape, or add RLM/LRM marks or kashida.
- Do not check sprite changes with `ui_build.py <file.idd>`: it skips the layout rescaling and leaves stretched text. Run the full `ui` step, which clears its output first because layouts are patched in place.
- Glyph `KIND = 3` in `mes_build.py` gives zero letter spacing; any other value separates joined letters.
- `cpk_build.py` and `infer_align.py` are not part of the build.

## Testing in the emulator
- The `work/` scripts named here exist only on the original machine, not in a clone.
- Building does not install. Copy `dist/iTzFaisal-Arabic` to `%APPDATA%\eden\load\010076F0049A2000\`, with the game closed (it locks the files).
- Do not use the user's own Eden profile for automated testing. `work/mkeden.py` creates an isolated copy in `work/eden_test`, and `work/ctl.py` sends keys and takes screenshots of that window only. `work/restart.sh` also needs `work/eden_test/run.ps1`, which was deleted and must be recreated (start `eden.exe -g <nsp>`).
- `work/eden_test` contains copied console keys: delete it when finished, and never commit it, the game dump, or anything else from `work/`.
