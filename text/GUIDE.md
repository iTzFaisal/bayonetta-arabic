# Bayonetta -> Arabic: translation guide

Register: fluent, natural Modern Standard Arabic as in high-quality game/film localization (not literal).
Keep character voice: Bayonetta = teasing, confident, elegant sarcasm (female); Jeanne = proud, stern, refined (female);
Rodin = cool, deep, streetwise (male); Enzo = whiny, fast-talking, crude comic (male); Luka = flirty, dramatic journalist (male);
Cereza = little girl, innocent (calls Bayonetta "Mummy" = ماما); Father Balder = grand, sinister (male);
angels = biblical, archaic, pompous. Mind grammatical gender: Bayonetta/Jeanne/Cereza are addressed in the FEMININE.
Mild profanity -> natural Arabic insults (تبًّا، أيها الوغد، اللعنة...), not obscene. Innuendo stays witty.
Luka calls nicknames; Bayonetta calls Luka "Cheshire" = شيشاير.

NO diacritics (tashkeel) except tanween fath where natural (حقًا، شكرًا) and shadda only if essential for disambiguation.
Use Arabic punctuation ، ؛ ؟ and Western digits 0-9. Ellipsis "...". Quotes "..." (straight). No emoji, no RLM/LRM marks, no kashida.
Write in normal logical order; the build tool does shaping/reversal.

## Format rules (checked by tools/check_ar.py)
- `|` is a line break. Arabic MUST have no more lines than the English, and each line must be no longer (visible characters) than the longest
  English line of that entry (min 24 allowed). For multi-line entries balance the lines. Where `|` separates structural items (bullets, notes) keep the structure.
- Tags like `[8053]` `[8010.64]` `[9014]` `[8035]` ... must all be preserved exactly, same count.
  `[8050]..[8065]` are BUTTON ICONS (part of the sentence, place where grammar requires; do not split from its word by a line break if avoidable).
  `[8035]...[803f]` / `[8030]...[803f]` wrap COLORED (highlighted) text: wrap the matching Arabic words. Opening stays before closing.
  `[8010.xx]` (text size) and `[9014]` stay at the very start of the entry, in the same order as in English. `[8070]`, `[8071.xx]` keep at same position (start/end).
- Entries that are only tags (e.g. `[8109]`) -> copy unchanged.
- Development leftovers ("Dummy") -> copy unchanged. Music/track codes like `GM01`, `EV08` -> keep the code, translate the title.
- Credits (people & company names) -> keep in Latin letters unchanged; translate only job titles.
- `□` / `∞` keep.
- A subtitle entry is one timed line; sentences often run over several consecutive entries. Read neighbours for context, and keep each entry's
  content in step with its English counterpart.

## Glossary
Bayonetta بايونيتا | Jeanne جان | Cereza سيريزا | Luka (Redgrave) لوكا (ريدغريف) | Antonio أنطونيو | Rodin رودان | Enzo إنزو | Father Balder الأب بالدر
Umbra / Umbran أومبرا | Umbra Witch(es) ساحرة/ساحرات أومبرا | Umbra Elder شيخة أومبرا | Lumen Sage(s) حكيم/حكماء لومن | the clan العشيرة
Vigrid فيغريد | Isla del Sol جزيرة الشمس | Ithavoll إيثافول | Crescent Valley وادي الهلال
Paradiso باراديسو | Inferno الجحيم | Purgatorio المَطهَر -> المطهر | Trinity of Realities ثالوث العوالم | World of Chaos عالم الفوضى
Eyes of the World عينا العالم | Left Eye العين اليسرى | Right Eye العين اليمنى | Overseers المشرفان
Creator الخالقة (= Jubileus, female) | Jubileus جوبيليوس | Dea المعبودة | Auditio الأوديتيو | Cardinal Virtues الفضائل الأساسية
Fortitudo فورتيتودو | Temperantia تمبرانتيا | Iustitia يوستيتيا | Sapientia سابينتيا
angel ranks/names: transliterate: Affinity أفينيتي, Applaud أبلود, Ardor أردور, Beloved بيلَفد->بيلفد, Joy جوي, Grace غريس, Glory غلوري, Gracious غريشس, Glorious غلوريوس,
 Fairness فيرنس, Fearless فيرلس, Harmony هارموني, Inspired إنسبايرد, Braveness بريفنس, Irenic آيرينيك, Kinship كينشيب, Enchant إنشانت, Compassion كومباشن, Decorations ديكوريشنز
 hierarchy: Seraphim السرافيم, Cherubim الكروبيم, Thrones العروش, Dominions السيادات, Virtues القوات, Powers السلاطين, Principalities الرئاسات, Archangels رؤساء الملائكة, Angels الملائكة
demons: Gomorrah غومورا, Madama Butterfly مدام باترفلاي, Malphas مالفاس, Phantasmaraneae فانتازمارانيا, Scolopendra سكولوبندرا, Hekatoncheir هيكاتونخير, Queen Sheba الملكة شيبا, Madama Styx مدام ستيكس, Hydra هيدرا
Witch Time زمن الساحرة | Witch Walk مشي الساحرة | Wicked Weave(s) نسيج الشر | Wicked (Punch/Heel/Stomp...) -> لكمة/كعب/دعسة ... الشر | Torture Attack هجوم التعذيب | Climax الذروة | Umbran Climax ذروة أومبرا | Bullet Climax ذروة الرصاص
Dodge المراوغة | Bat Within الخفاش الكامن | Beast Within الوحش الكامن | Panther Within/Form الفهد الكامن/هيئة الفهد | Crow Within الغراب الكامن | Offset إزاحة: Dodge Offset المراوغة المستمرة
Punish العقاب | Taunt استفزاز | Lock-on التثبيت | Combo كومبو (pl. كومبوهات) | Magic Gauge مقياس السحر | Vitality الحيوية | Witch Gauge مقياس السحر
Halo(s) هالة/هالات | Verse مقطع | Chapter فصل | Prologue المقدمة | Epilogue الخاتمة | Alfheim ألفهايم | Muspelheim موسبلهايم
Gates of Hell بوابات الجحيم (Rodin's bar/shop) | Umbran Tears of Blood دموع دم أومبرا | Angelic Hymns Gold LP أسطوانة التراتيل الملائكية الذهبية | Gold LP Piece قطعة أسطوانة ذهبية
Secret Bewitchment سحر خفي | Bewitchment سحر | Hierarchy of Laguna هرمية لاغونا | Antonio's Notebook(s) دفتر/دفاتر أنطونيو
Concoction تركيبة/خلطة | Lollipop مصاصة | Red Hot Shot الطلقة الحمراء | Magic Flute الناي السحري | Moon Pearl لؤلؤة القمر | Broken Moon Pearl لؤلؤة قمر مكسورة | Witch Heart قلب الساحرة | Broken Witch Heart قلب ساحرة مكسور
 Green Herb عشبة خضراء | Purple Magic سحر أرجواني | Yellow Moon قمر أصفر | Bloody Rose وردة دامية | Mega ... -> ... كبيرة | Green Laurel إكليل أخضر | Unicorn Horn قرن وحيد القرن | Baked Gecko أبو بريص مخبوز | Mandragora Root جذر اليبروح
 Arcade Bullet(s) رصاصة/رصاصات أركيد | Angel Attack هجوم الملائكة | Angel Arms أسلحة الملائكة
weapons: Scarborough Fair سكاربورو فير, Onyx Roses أونيكس روزز, Shuraba شورابا, Kulshedra كولشيدرا, Durga دورغا, Odette أوديت, Lt. Col. Kilgore المقدم كيلغور, Col. Slade العقيد سليد, Sai Fung ساي فونغ, Pillow Talk بيلو توك, Rodin رودان, Handguns مسدسات, All 4 One أول فور ون, Elfin Knight إلفين نايت, Parsley بارسلي, Sage سيج, Rosemary روزماري, Thyme تايم, Bazillions بازيليونز, Model 1887s
 (the herb line in dialogue "Parsley, sage, rosemary and thyme": البقدونس والمريمية وإكليل الجبل والزعتر)
accessories: Moon of Mahaa-Kalaa قمر مها كالا, Gaze of Despair نظرة اليأس, Selene's Light ضوء سيلين, Star of Dineta نجمة دينيتا, Evil Harvest Rosary مسبحة الحصاد الشرير, Pulley's Butterfly فراشة بولي, Immortal Marionette الدمية الخالدة, Gaze.., Climax Brace(let) سوار الذروة, Bracelet of Time سوار الزمن, Eternal Testimony الشهادة الأبدية, Super Mirror المرآة الخارقة
Checkpoint نقطة حفظ | Save Data بيانات الحفظ | Title Screen شاشة العنوان | Title Menu قائمة العنوان | Chapter Menu قائمة الفصول | Left Stick العصا اليسرى | Right Stick العصا اليمنى | Pause Menu قائمة الإيقاف
Difficulty: Very Easy سهل جدًا, Easy سهل, Normal عادي, Hard صعب, Non-stop Climax (∞ Climax) ذروة بلا توقف | medals: Stone حجرية, Bronze برونزية, Silver فضية, Gold ذهبية, Platinum بلاتينية, Pure Platinum بلاتينية خالصة
Nintendo costumes: Mushroom Kingdom Princess أميرة مملكة الفطر, Sarasaland Princess أميرة ساراسالاند, Hero of Hyrule بطل هايرول, Galactic Bounty Hunter صائدة الجوائز المجرية
