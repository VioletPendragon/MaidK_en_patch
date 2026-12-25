# Handoff: English translation patch for Maid Kyouiku

Context for a new session picking up this project. `README.md` is the user-facing workflow guide.
This file covers **what exists, how it works, what's done, the known pitfalls, and what's next**.

## 1. Locations

| What | Path |
|---|---|
| Game install | `game_dir` in `config.json` (exe: `maid01.exe`) |
| Translation project | `D:\Games\Maid\maid_tl\` (this folder) |
| Patch output (what players get) | `<game>\version.dll` + `<game>\tl_patch\` |
| Hook log | `<game>\krkrtl.log` (written only while `tl_dump\` or `tl_patch\` exists) |

`config.json` holds the game path, the font, and the word-wrap settings (`font_size` 36, `wrap_width` 1200, `max_lines` 3).

## 2. Engine facts (established, no need to re-derive)

* KiriKiri Z (krkrz) built by Purple software / wamsoft, 32-bit, the DMM release. It uses KAGEX, the "world"/scene system.
* The `.xp3` archives are **Hxv4-encrypted**: file names are hashed and contents are encrypted, and the index chunk tag is `Hxv4`.
  They can't be unpacked or repacked offline. The `.sig` files exist only for the bundled corruption-check tool.
* `TVPSystemSecurityOptions forcedataxp3(2)` is set, so loose files are not loaded natively.
* **Solution:** `version.dll` proxy (`hook/krkrtl.cpp`). The exe imports VERSION.dll, so the proxy is loaded automatically.
  It uses Detours to hook the internal `TVPCreateStream` (MSVC fastcall `(ttstr* name, flags)`), found by signature scan.
  The signature sits at file offset 0xE4F0 in `maid01.exe`. Real names arrive as `arc://./<name>`.
  * `tl_patch\<name>` exists → serve that file from memory (a custom `tTJSBinaryStream` subclass).
  * `tl_dump\` exists → save every opened non-media file.
    If `tl_dump\_crawl.txt` exists, then when `title.ks` loads the hook opens every listed name. For `.scn` files it also
    recursively follows the `xxx.txt` strings in each PSB string pool (this is how all scenarios were pulled).
* **Story scripts** are `<name>.txt.scn`. These are PSB v3, unencrypted.
  Per scene there is `texts[i] = [speaker, [[displayName, text, charCount, (readingPlain, basePlain)]], voices, …]`.
  * Markup in `text`: `\n` (a literal backslash-n), `[ruby]base` / `[ruby,n]base`, and `%…;` font codes (e.g. `%p-1;%fＭＳ ゴシック;――%p;%fuser;`).
  * Field [0] `displayName` overrides the name box when it is set. Usually it's null and the speaker name is shown.
  * The game is **linear**: 49 files, 7,588 lines, no choice menus.
    The chain runs `s00_プロローグH01` (opening) → … → `s04_四章h03` → back to `start.ks *gameend_title`.
* `.ks`/`.tjs`/`.txt`/`.ini`/`.csv` data is often "SimpleCrypt" (`FE FE 01`/`02` header; `tools/kdec.py` decodes it).
  Many `.tjs` files are **compiled bytecode** (`TJS2100`), and only their string table is edited (`tools/tjs2.py`).
* UI art is in `.pimg` files. These are PSB containers: `layers[]` metadata plus `<layer_id>.tlg` resources, which are **TLG5** images.
  `tools/tlg.py` decodes them and encodes uncompressed raw TLG5, which the engine accepts.
* The message box is Source Han Sans Bold, 36px, about 1210px line width, 3 lines. The engine wraps per character
  (it splits English words), so `tl.py build` word-wraps using real glyph metrics (`fontmetrics.py` + `fonts/sourcehansansjp-bold.otf`).

## 3. Tools (all in `tools/`)

| Tool | Purpose | Python |
|---|---|---|
| `tl.py extract/build/stats` | story: `dump/*.txt.scn` ⇄ `text/*.json`, plus `names.json` → `tl_patch/*.txt.scn` | system `python` (stdlib only) |
| `ui_text.py` | `ui_text.json` → help tips `help_*.txt` + compiled `.tjs` strings → `tl_patch` | either |
| `ui_img.py [build \| boxes <pimg> <layer>]` | `ui_images.json` → re-lettered `.pimg` files + `preview/*.png` | `.venv` (Pillow, numpy) |
| `psb.py` / `tlg.py` / `tjs2.py` / `kdec.py` / `fontmetrics.py` | format libraries | — |
| `win.ps1` | **in-game test automation**: `shot 0 0 out.png` (client-area screenshot at half scale), `click x y`, `rclick x y`, `move x y`, `key <VK>` (coordinates are at 1920×1080 client scale) | PowerShell |

Hook rebuild: `hook\build.bat` (VS2022 Build Tools x86, Detours already cloned in `hook\Detours`).
The output goes to `hook\bin\version.dll`. Copy it into the game folder.

Useful title-screen coordinates (1920×1080): NEW GAME (256,644), LOAD (256,710), GALLERY (256,790), CONFIG (256,860).
Config tabs are at y=230, x=400/680/960/1240/1510. Useful keys: F2=113, F5=116, F8=119, F10=121, F11=122, ESC=27.
Only one game instance can run, so kill the previous one first (`taskkill /IM maid01.exe /F`).

## 4. Status

| Area | Status |
|---|---|
| Hook, dump, patch pipeline | ✅ working, verified in-game |
| Story extraction (49 files / 7,588 lines / ~248k JP chars) | ✅ in `text/*.json`, **100% translated + agent-proofread (2026-12-25); in-game playthrough in progress** |
| `names.json` (speakers, chapter titles, name-box variants) | ✅ translated (Raizen, Mei, Bart chosen by user) |
| Story word-wrap + overflow warning | ✅ verified in-game |
| Menus/buttons/captions/shortcuts (option, file, extra pimg) | ✅ English, verified in-game |
| Confirmation dialogs (dialog.pimg + dialog strings) | ✅ verified (title, save, quick save) |
| Hover tips (`help_*.txt`) | ✅ verified |
| Startup warning (warning.pimg) | ✅ verified |

`tl_patch\` holds the UI files plus all 49 translated story `.scn` files.
Style/glossary: `STYLE.md`. Per-file helpers: `tools/tl_apply.py` (merge `work/*.patch.json`), `tools/tl_check.py` (untranslated / leftover JP / 3-line overflow).
Some lines start with `%d;` (font reset) — kept intentionally in the English.

## 4b. Repository

Public repo `VioletPendragon/MaidK_en_patch`. `.gitignore` keeps all game-derived material out (dump/, text/, work/, preview/, dist/).
Git tracks `en/*.json` (English + id + jp CRC). **After editing `text/`, run `python tools/tl.py export` before committing.**
Installer exe is published as a GitHub Release asset, not committed.

## 5. Pitfalls already hit (don't repeat)

1. **Never translate bytecode strings containing `よろしいですか`.** The save/load screen builds questions from fragments
   (`セーブ`+`して`+`よろしいですか？`) and matches them against a table in `nocfchkdialog.tjs`.
   Translating the table made the save dialog show blank. Translating the per-type `ConfirmDialogMessages` is fine.
2. Translating strings that are used as lookup keys (character names in csv/tjs, font names, layer names) will break
   things. Only the display fields have been touched.
3. Several `.pimg` layers share the name `caption`, so key `ui_images.json` entries by **layer id**.
4. The shortcuts sheet (option.pimg layer 8644) defeats auto-detection because its connector lines touch the labels.
   It uses `mode: manual` with explicit boxes.
5. The horizontal white band and the "doubled" text seen in config screenshots are **the game's own glitch animation**, not a bug.
6. Scenario `.scn` names are case-insensitive inside the engine (log shows `s00_プロローグh01`), and the dump keeps whatever case it saw.
8. **`&` in story text crashes the game** (`fetchImageSize: cannot open`) — the text renderer treats `&` as an inline image. Avoid `& # $ \ % [ ]` in English; `tl_check.py` flags them.
7. A PSB rebuilt by `psb.py` is smaller than the original because duplicate values get merged. The engine accepts it (verified).

## 6. Next steps / open items

1. **Translate the story** (`text/*.json`, field `en`), then run `python tools/tl.py build` and fix any overflow warnings.
   Start with `names.json` for consistency.
   * The UI voice tabs already use **Tsubaki / Reina / Karen / Poiman** (`ui_images.json` option.pimg 8846–8876).
     Keep `names.json` consistent with these, or change both.
2. **Verify speaker-name override on screen**: `tl.py build` sets field [0] to the translated name on ordinary lines.
   It has only been seen working where field [0] was already set ("？？？"). Check a Reina/Tsubaki line in-game.
3. **Unchecked screens**: the gallery tabs Scene / Movie / Favorite (voice), the backlog with English text, any ending credits
   (`credit.ks` exists in `dump/`), and the voice-mode screen. Look for remaining Japanese in images or tips.
4. Optional: the music player's locked-track placeholder (`??: ????`) and the hidden menubar strings in `override.tjs`.
5. **Distribution**: players copy `version.dll` + `tl_patch\` into the game folder. Delete both to uninstall.
   The `.xp3` files are never modified.
6. **Game update**: re-dump with `tl_dump\_crawl.txt` containing `start.ks` and `s00_プロローグH01.txt.scn`
   (steps in README), then run `tl.py extract`, which keeps translations whose `jp` is unchanged.
   If the exe changes, re-check the `TVPCreateStream` signature in `krkrtl.log` ("Hooked TVPCreateStream").
