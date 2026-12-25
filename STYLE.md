# Translation style guide — Maid Kyouiku

Adult visual novel by Kyockcho (Maid Kyouiku). Setting: a prosperous, Victorian-English-flavoured town
(Kisshua) ruled by Lord Poiman. Tsubaki Rurikawa, daughter of a fallen noble family, enters his mansion
as a maid. Narration is Tsubaki's first person ("I"), past tense. The game is linear.

## Names (must match names.json exactly)
Tsubaki Rurikawa (瑠璃川椿) · Poiman (ポイマン) · Reina (レイナ) · Karen (カレン) · Anna (アンナ) ·
Gillian (ジリアン) · Marie (マリー) · Mei (メイ) · Jane (ジェーン) · Raizen (ライゼン) · Bart (バルト) ·
Old Man Brown (ブラウン老人)

Places/things: キッシュア = Kisshua (the town) · ニンフェア = Nymphea (the painting / nymph) ·
マイフェア = Myfair (butcher) · アーニッシュベーカリー = Arnish Bakery · フォートナム＆メイソン = Fortnum and Mason ·
瑠璃川家 = the Rurikawa family / House Rurikawa

## Forms of address
* ご主人様 → "Master" (servants addressing Poiman). 旦那様 → "Master" / "the master".
* ポイマン卿 → "Lord Poiman"; ライゼン卿 → "Lord Raizen"; バルト卿 → "Lord Bart".
* ポイマン様 → "Master Poiman" from servants, "Lord Poiman" from townsfolk/outsiders. 領主様 → "His Lordship" / "milord".
* 大旦那様 / 大奥様 → "the late master" / "the late mistress" (Poiman's parents). 奥様 → "the mistress".
* Poiman's 〜君 (瑠璃川君, レイナ君) → plain name or surname: "Rurikawa", "Reina". Do not use "-kun".
* 瑠璃川さん → "Miss Rurikawa"; 椿さん / 椿ちゃん → "Tsubaki". No Japanese honorifics in English at all.
* Staff titles: 執事長 = head butler · ハウスキーパー = housekeeper · レディーズメイド / 侍女 = lady's maid ·
  ガヴァネス = governess · 庭師 = gardener · 倉庫番 = storekeeper · スティルルーム = stillroom · シェフ = chef.

## Voice
* Poiman: soft-spoken, courteous, quietly domineering gentleman. Tsubaki: proud, formal, stiff at first;
  her inner thoughts (（…）) are sharper. Karen/Mei etc.: casual. Townsfolk: earthy and friendly.
* Natural, fluent English prose — not literal. Keep the meaning, tone and every story detail;
  rephrase freely for flow. British-flavoured vocabulary is welcome but don't overdo it.
* H-scenes: translate faithfully and explicitly as adult fiction; natural English for moans and SFX
  ("Ahh...", "Nngh!"), not romaji. Keep it readable; don't pad.

## Format rules (the engine is picky)
* Dialogue: 「…」 → “…” (curly double quotes). Spoken thoughts 「（…）」 → bare (…) — no quotes around the brackets. 『…』 → ‘…’ or italics-free quotes. Inner thoughts （…） → (…).
* Do NOT put "\n" in English — the build tool word-wraps automatically. Drop the Japanese \n and the
  full-width indent "　" that follows it. (Only use "\n" for a deliberate break, rarely.)
* HARD LIMIT: each line must fit 3 lines of the message box (~190 characters of ordinary English).
  `tools/tl_check.py` reports OVERFLOW — condense the wording until it fits. Never split a line into two ids.
* Font codes `%…;` : the common `%p-1;%fＭＳ ゴシック;――%p;%fuser;` just draws a long dash. In English, replace
  the whole sequence with "—" (em dash). Do not leave any other %codes unless you understand them.
* Ruby `[reading]base` / `[reading,n]base`: no ruby in English. Translate the intended meaning
  (e.g. `[レディーズメイド,1]侍女` → "lady's maid"; `[この男,3]ポイマン` → "this man, Poiman" / whatever fits).
* NEVER use & # $ \ % [ ] in English text (engine markup; "&" crashed the game) — write "and".
* "……" → "..." ; "――" → "—" ; "！？" → "?!" ; full-width "！？" → ASCII. Use only ASCII plus “ ” ‘ ’ — and é etc.
* Every line gets a translation, including one-word grunts ("「……」" → “...”).

## Harmonised decisions (after the translation pass — these override any earlier batch choice)
* 教育 / メイド教育 (Poiman's euphemism) → "education" / "maid education"; when quoted in the source (『教育』“教育”)
  use single curly quotes: ‘education’. Never "training" for 教育 (訓練 may be "training").
* Poiman's special concept 『メイド』 → ‘Maid’ (capital M, single quotes) in 四章; elsewhere ‘maid’ as quoted.
* レイナさん → "Reina" (never "Miss Reina"). 椿先輩 (Karen/others to Tsubaki) → "Tsubaki"; 瑠璃川先輩 (before they're close) → "Miss Rurikawa"; descriptive 先輩 → "senior".
* ブラウンさん spoken to him → "Mr. Brown". ポイマン辺境伯 → "Margrave Poiman"; 辺境伯 → "margrave".
* 女学院 → "the girls' academy" (later just "the academy"). ブリム/プリム → "cap". お仕着せ → "livery".
* 仕事日誌 / 業務日誌 → "work journal". 王妃の水 → ‘Queen's Water’. 仮面 → "mask". 寵愛 → "favour".
* ポイマン家 → "the Poiman household" / "House Poiman". 使用人用食堂 → "servants' hall". 森番 → gamekeeper.
* ニンフェア様 → "Lady Nymphea". 水蓮 (grandmother) → "Suiren". 代父さま → "Godfather".
* Spelling: British (colour, favour, realise, parlour). Apostrophes plain ASCII '; quotes curly “ ” ‘ ’.
* `%d;` at the start of some lines is an engine font reset — keep it exactly where the source has it.
* Narrators (name=null) are NOT always Tsubaki: Poiman in s00_プロローグH01; Reina in s01_一章_05, s01_一章h02,
  s04_四章_03, s00_プロローグh02 from 0:25, s04_四章h03 0:0–0:210; Karen in s03_三章_09, s04_四章h02.
  Determine the narrator from context before judging a line.

## Workflow per file
1. Read `text/<file>.json` (entries: id, name, jp, en).
2. Write `work/<file>.patch.json` = {"<id>": "<english>", ...} for all ids (write in chunks if large, merge at end).
3. `python tools/tl_apply.py text/<file>.json work/<file>.patch.json`
4. `python tools/tl_check.py text/<file>.json` → fix every problem, re-apply, until clean.
