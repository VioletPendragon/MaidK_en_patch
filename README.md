# MaidK_en_patch — English patch for Maid Kyouiku

Fan English translation of **Maid Kyouiku** (Kyockcho), DMM release ver1.00.
**Adult (18+) content.** This repository contains no game files. You need your own legitimately purchased copy.

> [!IMPORTANT]
> This repository will be removed when the game is released on Steam. Please support the official release.

![In-game dialogue with the English patch](docs/screenshot.png)
![Translated settings screen](docs/screenshot_config.png)

Covered: the whole story (49 scenarios, 7,588 lines), speaker names, chapter titles, menus, buttons, config screens,
dialogs, hover tips and the startup warning.

## Install (players)

1. Download `MaidKyouiku_EN_Patch.exe` from [Releases](../../releases).
2. Run it. It finds the game folder automatically, or you click **Browse…** and pick the folder containing `maid01.exe`.
3. Click **Install** and start the game normally. To remove the patch, run the exe again and click **Uninstall**.

The original `.xp3` archives are never modified. The patch is a `version.dll` loader plus a `tl_patch\` folder.
Windows SmartScreen may warn "unknown publisher" (the exe is unsigned): choose *More info → Run anyway*.

## Contributing / building from source

Requirements: Windows, Python 3 (stdlib; the UI image tool also needs Pillow + numpy), VS2022 Build Tools (x86) for the hook.

```
git clone https://github.com/microsoft/Detours hook/Detours      # hook dependency
# font for word-wrap metrics: Source Han Sans JP Bold (OFL) from https://github.com/adobe-fonts/source-han-sans
#   -> save as fonts/sourcehansansjp-bold.otf
hook\build.bat                                                     # -> hook/bin/version.dll, copy into the game folder
```

The Japanese script is **not** in this repo. Pull it from your own copy of the game:
copy `config.example.json` to `config.json` and set `game_dir` to your game folder, then follow *Re-dumping* below (creates `dump/`), and run

```
python tools/tl.py extract     # dump/*.scn -> text/*.json (Japanese + empty English)
python tools/tl.py import      # en/*.json  -> text/*.json (fills in the English)
python tools/tl.py build       # -> <game>/tl_patch/*.scn
python tools/make_dist.py      # -> dist/MaidKyouiku_EN_Patch.exe
```

Edit translations in `text/*.json` (style rules: `STYLE.md`; checker: `python tools/tl_check.py text/*.json`),
then run `python tools/tl.py export` before committing. Git tracks only `en/*.json`: English text, line ids and a
CRC fingerprint of each Japanese line, so `import` can tell when a line changed in a game update.

## License

The tools, hook, installer and translation files in this repository are released under the [MIT License](LICENSE).
The game itself, its script, artwork and all other original assets belong to their respective rights holders and are
not covered by this license. Third-party dependencies (Microsoft Detours, MIT; Source Han Sans, SIL OFL 1.1) keep their own licenses.

---

# Translation kit internals

The game runs on KiriKiri Z with **Hxv4-encrypted** archives (hashed file names, encrypted data),
so files cannot simply be unpacked and repacked. This kit hooks the engine instead:

* `hook/bin/version.dll` sits in the game folder and is loaded automatically by `maid01.exe`.
  It hooks the engine's internal `TVPCreateStream`. Whenever the game opens a file, the hook
  checks `<game>\tl_patch\` for a file with the same name and, if it finds one, serves that
  file instead. The original `.xp3` archives are never modified.
* The story lives in 49 compiled scenario files (`*.txt.scn`, PSB format, 7,588 text lines).
  `tools/tl.py` extracts them to editable JSON and rebuilds them with your translations.

## Folder layout

| Path | What |
|---|---|
| `text/*.json` | **Translate here.** One file per scenario. Fill in `"en"`. (local only, contains the Japanese) |
| `en/*.json` | English-only export of `text/` (what git tracks): `tl.py export` / `tl.py import` |
| `names.json` | Speaker names and chapter titles (`"椿": "Tsubaki"`, `"一章": "Chapter 1"`) |
| `config.json` | Game path, word-wrap settings |
| `dump/` | Decrypted originals pulled from the game (scenarios, `.ks`/`.tjs` scripts, csv, fonts) |
| `tools/` | `tl.py` (extract/build/stats), `psb.py` (PSB reader/writer), `kdec.py` (decodes encrypted `.ks`/`.tjs` text), `fontmetrics.py` |
| `ui_text.json`, `ui_images.json` | UI translations (see below) |
| `hook/` | Hook DLL source (`krkrtl.cpp`), `build.bat`, prebuilt `bin/version.dll` |

## Workflow

```
python tools/tl.py build     # text/*.json + names.json  ->  <game>\tl_patch\*.txt.scn
python tools/tl.py stats     # progress per file
python tools/tl.py extract   # re-extract from dump/ (keeps existing translations)
```

Then start `maid01.exe` normally. Changed scenes load the translated text. If the game is
already running, saves made mid-scene may need the scene re-entered to pick up changes.

### Writing translations

```json
{ "id": "0:1", "name": null, "jp": "汗まみれの体が…", "en": "A sweat-soaked body writhed beneath me…" }
```

* Leave `en` empty to keep the Japanese line.
* **Word wrap is automatic.** The build measures each line with the game's own font
  (Source Han Sans Bold, 36px, 1200px line width), so you don't need to insert line breaks.
  Without this the engine breaks lines mid-word.
* The message box shows **3 lines**. `build` prints a warning for each line that is too long. Shorten those.
* Optional markup, same as the original: `\\n` (written as `\\n` in JSON) forces a line break,
  `[reading]base` is ruby, and `%p-1;%fＭＳ ゴシック;…%p;%fuser;` switches font (used for some dashes).
* Do not change `id` or `jp`. They are used to match lines back. If a game update changes a line,
  `extract` keeps your translation only for lines whose `jp` is unchanged.

## Distributing the patch

Run `python tools/make_dist.py` → **`dist\MaidKyouiku_EN_Patch.exe`** (single-file installer, ~9 MB).
Source: `installer\Installer.cs` (+ `app.manifest`, `icon.ico`), compiled with the .NET Framework `csc` that ships with Windows;
`version.dll` + all `tl_patch` files are embedded as a deflate payload.
Players run the exe: it auto-finds the game folder (its own folder/parent, or the installed-programs registry),
or they Browse to it; buttons **Install / Reinstall** and **Uninstall**. It backs up a foreign `version.dll` to
`version.dll.bak` (restored on uninstall), refuses while that game copy is running, warns if `maid01.exe` isn't the
DMM ver1.00 build, and offers to relaunch as admin if the folder isn't writable.
Unattended: `MaidKyouiku_EN_Patch.exe --install|--uninstall [--dir=<game>]` (exit 0 ok / 1 no game / 2 running / 3 error).
Manual install: `version.dll` + the `tl_patch\` folder copied into the game folder; delete both to uninstall.
Re-run `make_dist.py` after every `tl.py build`.

## Re-dumping (e.g. after a game update)

1. Create `<game>\tl_dump\` and put a file `_crawl.txt` in it containing:
   ```
   start.ks
   s00_プロローグH01.txt.scn
   ```
2. Run the game to the title screen and wait a few seconds. Then quit. The hook opens the listed
   files at the title screen and follows the scene links (`nexts`) recursively, so this gets every scenario.
   Each file is also dumped when the game opens it during normal play.
3. Copy `tl_dump\*` to `dump\`, delete `<game>\tl_dump\`, then run `python tools/tl.py extract`.

`<game>\krkrtl.log` lists every file opened/patched while `tl_dump` or `tl_patch` exists.

## Menus, tips and dialogs (UI)

Requires the project venv (`.venv`, has Pillow + numpy). Run from the repository root:

```
.venv\Scripts\python tools\ui_text.py      # ui_text.json   -> help/tips .txt + compiled .tjs strings
.venv\Scripts\python tools\ui_img.py       # ui_images.json -> re-lettered .pimg UI images (+ preview\*.png)
```

* **`ui_text.json`**
  * `text_files`: the hover tips (`help_*.txt`), as Japanese → English.
  * `bytecode`: strings in compiled `.tjs` scripts (dialog fallback text, notices).
    Never translate strings containing `よろしいですか`. The save/load screen builds those questions from
    fragments and matches them against a table, and translating the table breaks the dialog (it shows blank).
* **`ui_images.json`**: the Japanese baked into button/label images (`option`, `file`, `extra`, `dialog`, `warning`).
  The key is a layer id (or layer name). The value can be one of:
  * `"TEXT"`: buttons and plain text layers. The tool erases the Japanese, then draws English in the detected colour.
    Each button has 3 states (selected/hover/normal), so each label appears 3 times.
  * `["T1", "T2", ...]`: a sheet with several captions. Boxes are auto-detected in reading order.
    `ui_img.py boxes option.pimg <layer>` writes a numbered preview to `preview\`.
  * `{"mode": "manual", "boxes": [[x0,y0,x1,y1,"text"], ...]}`: explicit boxes (used for the shortcuts sheet).
  * Extra keys: `size`, `font` (a Bahnschrift variation, e.g. `"SemiBold Condensed"`), `color` `"#rrggbb"`, `max_width`, `align: "left"`.
* Check `preview\*.png` after a build, then check in-game.
* Voice-tab character names in `ui_images.json` are romanized as Tsubaki / Reina / Karen / Poiman.
  Keep them in step with `names.json`.

## Not covered yet

* The hidden window menubar (`override.tjs`, mostly debug options) and developer error messages.
* The font name shown on the Message tab (`源ノ角ゴシックB`) is the font's own name.
