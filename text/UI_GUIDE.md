# UI sprite translation

The game's menu text is baked into sprites. `work/sheets/{diff,nous,same}_NN.png` show unique sprites, each with a small YELLOW NUMBER above its top-left corner.
In `diff` sheets the Spanish sprite is on top and the US English version right below it (same number). `nous`/`same` sheets show one image only.
Bundles without a Spanish version are numbered last (2777 and up) and use the US sprite.
Individual crops at native resolution: `work/crops/<NNNN>.png` (4-digit, RGBA) and `<NNNN>_en.png` (US version, if any).

Output: `text/ui/<sheet>.json` (e.g. `text/ui/diff_00.json`), ONE file per sheet, UTF-8 JSON object keyed by sprite number (string):

  "44": {"en": "Vigrid, City of Deja Vu", "ar": "فيغريد، مدينة الديجافو"}

Rules
- Translate from the ENGLISH version when there is one (the Spanish is only a hint). Follow text/GUIDE.md (register + glossary, same terms!). No tashkeel except tanween/shadda when needed.
- Every sprite containing readable words must be present: also English-only ones in `same`/`nous` sheets (Halo, Map, Continue, book titles...). Fix source typos silently ("Countinue" = Continue = متابعة).
- SKIP (omit): pictures/icons without text, digits, lone Roman numerals, punctuation, single letters/button names (A, B, X, Y, L, R, ZL, ZR, HOME, +, -),
  fictional Enochian script, company/product logos (BAYONETTA, SEGA, CRIWARE, Dolby, ESRB, Nintendo, "Cutie J"), credits (people's names), leftover Japanese text.
- For abbreviations in chapter lists: P = م (Prologue), E/EP = خ (Epilogue), LC/CP = ف.م (Lost Chapter), RT/MT = ر.ذ (Remembrance of Time), ALL/TC = الكل.
- CHAPTER + roman numeral: "الفصل 5" with Western digits. LOST CHAPTER = الفصل المفقود. "The Remembrance of Time" = ذكرى الزمن.
- Language names stay as they are (omit), including "English": the options screen uses the same sprite for the voice language.
- Fit: the Arabic must fit the Spanish sprite's box at the same letter height. Keep it concise; aim for no more characters than the longer of es/en.
  Multi-line sprites: use `|` for line breaks, not more lines than the Spanish one.
- Multi-line alignment: add "align": "l" | "c" | "r" as laid out in the Spanish sprite (an Arabic paragraph that is flush-left in Spanish -> "r").
- Sprites that contain text TOGETHER with art (icon above a word, button icons inside a sentence, a photo/board with captions) need:
  "mixed": [ {"box":[x0,y0,x1,y1], "ar":"...", "align":"c"}, ... ]  instead of the top-level "ar" : each box is in native crop pixels of the SPANISH crop
  (open work/crops/NNNN.png to measure) and tightly covers one text region that will be erased and redrawn with the Arabic. Boxes must NOT cover the art.
  For a sentence with inline button icons, use "inline": true on the sprite and put the icons in the Arabic string as {x0,y0,x1,y1} = pixel rect of the icon in the Spanish crop,
  e.g. "ar": "اضغط {120,4,150,32} للقفز" ; the tool cuts those rects and re-composes the sentence right-to-left.
- Validate that the file parses as JSON and that each number really appears on that sheet. Zoom into crops whenever the sheet is unclear.
