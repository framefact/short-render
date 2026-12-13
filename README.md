# short-pipeline — خط إنتاج شورتس عمودي بالأدوات المفتوحة

سكربت مكتوب في ملف JSON يدخل، وفيديو عمودي 1080×1920 خارج، بالصوت والكابشن المتزامن والحركة.
كل حاجة محلية: edge-tts للصوت، DeepFilterNet للتنظيف، ffmpeg-normalize للاودنيس،
edge-tts/faster-whisper لتوقيت الكلمات، PIL لرسم الإطارات، ffmpeg/libass لحرق الكابشن.
مفيش أي API مدفوع ومفيش مفتاح مطلوب (إلا لو شغّلت pyannote).

## ١. التثبيت

```bash
git clone <repo> && cd short-pipeline
./setup.sh                    # الأساسيات + الخطوط (دقيقتين)
./setup.sh --with-denoise     # + DeepFilterNet (torch، حوالي ١ جيجا)
./setup.sh --with-images      # + rembg / Real-ESRGAN / GFPGAN لقص الصور
./setup.sh --all              # كله
```

`setup.sh` بيشتغل على Ubuntu 22.04 و24.04 وعلى سيرفر GitHub (`ubuntu-latest`)،
وبيجهز: ffmpeg من apt (فيه libass وharfbuzz وfribidi — ده اللي بيرسم العربي صح)،
venv، الحزم من `requirements/`، وخطوط Tajawal وAlmarai من مستودع Google Fonts الرسمي
في `assets/fonts/`.

## ٢. شكل الملف

```jsonc
{
  "slug": "sunset",                 // اسم مجلد الناتج في build/
  "size": [1080, 1920],
  "fps": 30,
  "voice": "ar-EG-SalmaNeural",     // أي صوت من edge-tts
  "rate": "+4%",
  "gap": 0.22,                      // سكوت بين المشاهد
  "tail": 0.5,                      // ذيل في آخر الفيديو
  "lufs": -16,                      // هدف الاودنيس
  "theme": { "bg_top": "#0a0f24", "bg_bottom": "#1b2a4a",
             "accent": "#ffd166", "accent2": "#4ea8de",
             "text": "#f7f9fc", "muted": "#9fb0c9" },
  "captions": { "font": "Tajawal", "max_words": 3, "max_chars": 17, "margin_v": 210 },
  "timing": { "source": "auto", "model": "small" },
  "scenes": [
    { "kind": "title", "kicker": "وقت الغروب",
      "headline": "ليه السما\nبتبقى حمرا؟", "latin": "Why the sky turns red",
      "text": "بصّ للسماء وقت الغروب. ليه بتبقى حمرا بالشكل ده؟" }
  ]
}
```

`text` هو اللي الصوت بيقراه. `kicker` و`headline` و`latin` هي اللي بتظهر على الشاشة.
`\n` في `headline` بتعمل سطر جديد.

أنواع المشاهد:

| kind | إيه اللي بيظهر |
|---|---|
| `title` | كيكر + عنوان كبير + سطر لاتيني صغير |
| `point` | كيكر + عنوان (سطرين) + سطر لاتيني |
| `image` | صورة (`asset`) بحركة زووم بطيئة + كيكر وعنوان في التلت الأسفل |
| `list` | عنوان + نقاط بتظهر واحدة ورا التانية (`items`) |

## ٣. التشغيل

```bash
.venv/bin/python run.py --config configs/example_sunset.json
```

الخطوات: `tts clean timing captions render sound mux cover qc`.
تقدر تشغّل جزء:

```bash
.venv/bin/python run.py --config configs/example_sunset.json --steps tts,timing
.venv/bin/python run.py --config configs/example_sunset.json --only render,mux
.venv/bin/python run.py --config configs/example_sunset.json --timing-source asr
```

الناتج في `build/<slug>/`: الفيديو `sunset.mp4`، و`cover.png` (صورة الغلاف)،
و`captions.ass` و`captions.srt`، و`timing.json` (توقيت كل كلمة)، و`qc/` فيها ٥ إطارات
للمراجعة، و`stage_timings.json`.

### صورة الغلاف (cover)

خطوة `cover` بترسم صورة ١٠٨٠×١٨٩٦ PNG بنفس أدوات الفيديو (نفس الألوان، نفس الكارت
الكريمي، نفس الخط)، عنوان واحد قصير كبير يتقري على الشاشة الصغيرة، وتحته رسمة واحدة.
مفيش أي حاجة بتتعمل بالذكاء الاصطناعي ومفيش أي بيانات عن صاحب الفيديو.

```json
"cover": { "enabled": true, "headline": "تحت المية", "kicker": "جسمك بيعمل إيه؟" }
```

لو مفيش `headline`، العنوان الكبير بيبقى الموضوع نفسه (`topic`) اللي اتولد منه الفيديو،
يعني كل فيديو جديد بيطلع بغلاف من غير أي إعداد. تقدر تشغّل الخطوة لوحدها:

```bash
.venv/bin/python run.py --config configs/gh_drowning.json --steps cover
```

### توقيت الكلمات

- `auto` (الافتراضي): حدود الكلمات من edge-tts نفسها. دقيقة ١٠٠٪ من غير أي موديل، لأن
  اللي بيولّد الصوت هو اللي بيقول مكان كل كلمة.
- `asr`: faster-whisper يفرّغ كل مشهد لوحده وبيتبعت له نص السكربت كـ`initial_prompt`،
  وبعدين كلمات السكربت بتترص على اللي اتسمع. مفيد لو جبت الصوت من مكان تاني.
- لو مفيش الاتنين: توزيع تقديري على مدة المشهد، وبيتكتب في اللوج إنه تقديري مش متزامن.

## ٤. على GitHub Actions

`.github/workflows/render.yml` بيشغّل نفس الخط على `ubuntu-latest` (٤ أنوية، ٧ جيجا رام)
وبيرفع الفيديو كـartifact.

1. اعمل ريبو (خاص) وارفع الملفات.
2. من تبويب Actions اختار `render short` → `Run workflow`.
3. المدخلات: `config` (مسار ملف الشورت)، `timing_source`، `asr_model`،
   و`with_denoise` / `with_images` / `with_whisperx` / `with_rife`.
4. الناتج: artifact اسمه `short-<رقم التشغيل>` فيه الـmp4 والكابشن وتوقيت الكلمات وإطارات المراجعة.

سر واحد اختياري: `HF_TOKEN` في Settings → Secrets، وبيحتاجه pyannote بس (الموديلات مقفولة
على HuggingFace). غيره مفيش أسرار.

أدوات بتشتغل على السيرفر ومش على جهاز ٢ جيجا رام: WhisperX بموديل حقيقي (محتاج ~٤ جيجا)،
RIFE (الأوزان على Google Drive)، pyannote. الـworkflow بيثبتهم لما تختارهم.

## ٥. فين بتشتغل كل أداة: هنا / على جيت هوب / مش شغالة

الجدول ده مبني على تشغيل حقيقي، مش على «المفروض تشتغل». «هنا» = جهاز بنواة واحدة
و١.٩ جيجا رام بدون swap. «جيت هوب» = `ubuntu-latest` (٤ أنوية، ٧ جيجا) من خلال
الـworkflows اللي في الريبو ده.

| الأداة | هنا | على جيت هوب | الدليل |
|---|---|---|---|
| edge-tts (الصوت) | ✅ | ✅ | ٦ مشاهد في ١٤.٦ ث هنا، ١.٩ ث على السيرفر |
| ffmpeg-normalize | ✅ | ✅ | -16.0 LUFS في الناتج في المكانين |
| DeepFilterNet 3 | ✅ | ✅ | «DeepFilterNet3 ok» في لوج السيرفر، ٦.٦ ث للـ٣٦ ث صوت |
| توقيت الكلمات من حدود edge-tts | ✅ | ✅ | ٥٥/٥٥ كلمة مطابقة في المكانين |
| faster-whisper (asr) | ✅ | لم يُختبر | small int8: ١٨ ث صوت في ٨ ث هنا |
| WhisperX | ❌ OOM | ✅ | على السيرفر: ٦ مشاهد في ٧٢.٧ ث (small + محاذاة)، المطابقة ٣٣–٨٩٪. هنا: الموديل small بيتقتل عند ١.٨ جيجا |
| pyannote | ❌ | ❌ | على السيرفر: `GatedRepoError 401` — الموديل مقفول ومحتاج توكن HF وقبول الشروط |
| auto-editor | ⚠️ | لم يُختبر | الملف التنفيذي محتاج glibc 2.38؛ ويل 23.4.1 مع numpy<2 بيشتغل بتحذيرات |
| MoviePy | ✅ | لم يُختبر | — |
| rembg | ✅ | لم يُختبر | بيشيل الخطوط الرفيعة (أشعة الشمس اختفت) |
| Real-ESRGAN | ✅ بطيء | لم يُختبر | ٣٦٠×٣٦٠ → ١٤٤٠×١٤٤٠ في ٥١ ث على المعالج |
| GFPGAN | ⚠️ | لم يُختبر | بيشتغل بس مفيش وش حقيقي في صورة الاختبار |
| Demucs | ✅ | لم يُختبر | ١٨ ث صوت اتفصلوا في ٢٨ ث |
| yt-dlp | ⚠️ | لم يُختبر | يوتيوب بيرفض IP السيرفر: «Sign in to confirm you're not a bot» |
| Motion Canvas | ⚠️ | ✅ (بناء فقط) | على السيرفر: الحزم بتتثبت و`vite build` بينجح بعد إضافة `@motion-canvas/ui`؛ تصدير الفيديو نفسه محتاج مشغّل المتصفح ولسه مش متأكد |
| RIFE | ❌ | ❌ | الأوزان على Google Drive والرابط بيرجع 404 — مش بيتنزّل آليًا |
| Wav2Lip | ❌ | ❌ | ريبو Python 3.6 + محتاج GPU |
| AnimatedDrawings | ❌ | ❌ | Docker + TorchServe + ١٦ جيجا رام |
| Inochi2D | ❌ | ❌ | تطبيق سطح مكتب (D + OpenGL) |

ملاحظات مهمة على الجدول:
- **WhisperX وDeepFilterNet مش بيتجاوروا في venv واحد**: DeepFilterNet 0.5.6 محتاج
  torchaudio 2.1.2 (الأحدث شال `torchaudio.backend`)، وWhisperX بيسحب torch أحدث.
  عشان كده الـworkflow بيشيل الـdenoise لما تشغّل whisperx.
- **مساحة الديسك على السيرفر** هي اللي بتوقف تثبيت WhisperX، مش الرام: أول محاولة
  فشلت بـ`No space left on device`، فبقى الـworkflow بيفضي أدوات مش مستخدمة
  وبيثبت بـ`--no-cache-dir`.
- **pyannote** مش مسألة رام: الموديلات مقفولة على HuggingFace، ومحتاجة `HF_TOKEN`
  في أسرار الريبو وقبول الشروط من حساب صاحب التوكن.

## ٦. حاجات وقعت فيها بالفعل (متكررة)

- **خط الكابشن**: في ASS لازم اسم العيلة مش اسم الملف. وأهم من كده: ملفات Tajawal
  وAlmarai من مستودع Google Fonts بتطلع مربعات في libass عند الحروف الموصولة الأخيرة
  (اتجربت على نفس الـffmpeg: `ب` لوحدها = مربع)، بينما `Noto Sans Arabic` بتطلع صح
  ١٠٠٪. عشان كده الكابشن الافتراضي Noto Sans Arabic، وTajawal/Almarai مستخدمين في
  العناوين اللي بترسم بـPillow (هناك شغالين تمام).
- **`ffmpeg-normalize`**: `-o out/` بيفشل، الصح `-of out` للمجلد أو `-o file.wav` للملف.
- **auto-editor**: الملف التنفيذي متبني لـglibc 2.38 (Ubuntu 24.04+). على 22.04
  استخدم ويل `auto-editor==23.4.1` مع `numpy<2`، وبيطلع تحذيرات بس بيشتغل.
- **Pillow stroke بيكسر وصلات العربي**؛ الحل المستخدم هنا توسيع الماسك بـ`MaxFilter`.
- **rembg** بيشيل الخطوط الرفيعة (أشعة الشمس مثلًا) وبيسيب الجسم الأساسي.
- **yt-dlp** على يوتيوب من IP سيرفر: `Sign in to confirm you're not a bot` — محتاج cookies.
- **WhisperX** بموديل `small` بيتقتل OOM على ٢ جيجا رام؛ على السيرفر عادي.

### صورة لكل مشهد من مكتبة صغيرة

`assets/img/library.json` فيه ١٠ صور من ويكيميديا كومنز (CC0 أو CC BY مع ذكر
المصدر، والقائمة في `docs/CREDITS.md`)، وكل صورة معاها الكلمات اللي بتجاوب عليها.
`pipeline/topic.py` بيختار لكل مشهد الصورة اللي كلامه فيه كلماتها، وبيتجنب تكرار
نفس الصورة في مشهدين ورا بعض. الخط الإنجليزي كمان بيعدي على تصحيح لغوي واحد قبل
الرندر، والعربي ما بيلمسوش.

### صورة جاهزة على GHCR (بدل التثبيت كل مرة)

`.github/workflows/image.yml` بيبني صورة فيها الاعتماديات بس (ffmpeg، الخطوط،
venv كامل) وبينشرها على `ghcr.io/<owner>/<repo>:latest`. الـrender job بيجرّب
يسحبها الأول: لو سحبت، السكربت والرندر بيشتغلوا جواها (الكود من الـcheckout
بيتحمّل فوقها)، ولو السحب فشل بيرجع يثبّت زي الأول ويطبع تحذير. التغيير في
الاعتماديات بس هو اللي بيحتاج صورة جديدة؛ تغيير الكود مش محتاج.

### موضوع لوحده يكفي (سكربت + فويس)

مش لازم تكتب السكربت ولا تسجل الصوت. الـworkflow فيه input اسمه `topic`؛ لو مليته،
`pipeline/topic.py` بيعمل التالي قبل الرندر:

1. يطلب من Gemini (`gemini-2.5-flash`) سكربت عربي مصري مقسوم على ٧ مشاهد، ومعاه
   لكل مشهد `kicker` و`headline` (سطرين) و`latin`.
2. يقرا كل مشهد بصوت Gemini TTS (`gemini-2.5-flash-preview-tts`)، الصوت الافتراضي
   `Charon`، والـWAV بينزل في `assets/voice/gen/seg_01.wav ...`.
3. يبني كونفيج من `configs/showcase_tides.json` بـ`voice_mode: files` و`voice_dir`
   على الـWAVات دي، والرندر بيكمل عادي (توقيت، كابشن، صوت، مكس).

من غير ما تفتح المتصفح: Actions → render short → Run workflow → اكتب الموضوع في
`topic` وسيب `config` زي ما هو. المفتاح لازم يكون في الأسرار باسم `GEMINI_API_KEY`.

```bash
GEMINI_API_KEY=... .venv/bin/python -m pipeline.topic \
  --topic "ليه البحر بيقرب من الشط وبيبعد" \
  --out configs/.gh-topic.json
.venv/bin/python run.py --config configs/.gh-topic.json
```

ملاحظة صريحة: الصور لسه هي الصور الـCC0 الثلاثة بتتكرر على المشاهد، فالفيديو
الكامل من موضوع لوحده بيطلع بصوت وسكربت وكابشن صح، لكن مش بصور مخصصة للموضوع.

## ٧. فيديو جديد

```bash
cp configs/example_sunset.json configs/my_short.json
# عدّل slug والنصوص والمشاهد
.venv/bin/python run.py --config configs/my_short.json
```

لو رفعت الكونفيج على الريبو، الـworkflow بيشتغل لوحده (trigger على `configs/**`).

الترخيص: MIT.
