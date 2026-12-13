"""Topic in, script and voice out.

One command turns a topic into the two things the pipeline cannot invent for
itself: the words, and the voice that reads them.

    GEMINI_API_KEY=... python -m pipeline.topic \
        --topic "ليه البحر بيقرب من الشط وبيبعد" \
        --template configs/showcase_tides.json \
        --out configs/.gh-topic.json

Gemini writes the script (one short paragraph per scene, plus the on-screen
kicker / headline / English line). Gemini TTS reads each paragraph with the
voice named on the command line, and the wavs land in assets/voice/gen/.
The output config uses voice.mode "files", so the rest of the pipeline (timing,
captions, render, sound, mix) runs exactly as it does with a human voice.

Standard library only: no google SDK, so the runner needs no extra install.
"""
import argparse
import base64
import re
import json
import os
import sys
import time
import urllib.error
import urllib.request
import wave

from .plan import plan as plan_vector

API = "https://generativelanguage.googleapis.com/v1beta/models"

# Model names move: Google retires a version for new keys without warning
# (gemini-2.5-flash answered 404 "no longer available to new users" in
# December 2026). So nothing here is hard-coded: the list is read from the API
# with this key, and the first name that matches wins. Env vars override.
SCRIPT_PREF = ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash",
               "gemini-2.5-flash-lite", "gemini-2.5-flash")
TTS_PREF = ("gemini-3.5-flash-tts", "gemini-3-flash-tts",
            "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts")
SKIP = ("embedding", "image", "vision", "aqa", "live", "native-audio")

SCRIPT_PROMPT = """أنت كاتب شورتس عربي (مصري عامي) بيكتب زي حد بيحكي لصاحبه، مش زي كتاب مدرسة.

الموضوع: {topic}

اكتب سكربت {n} مشاهد، كل مشهد جملة واحدة منطوقة:

1. المشهد الأول = الهوك: أول ٤ كلمات لازم توقف السكرول. سؤال مباشر للمشاهد أو حقيقة
   غريبة محددة. ممنوع مقدمة وممنوع "النهاردة هنتكلم عن".
2. فكرة واحدة بس في الفيديو كله. كل مشهد يبني على اللي قبله.
3. التفاصيل الملموسة: أجزاء الجسم، إحساس محدد، مثال يومي.
4. آخر مشهدين: المشهد قبل الأخير = الخلاصة اللي المشاهد يستفيد بها، والمشهد الأخير =
   سؤال قصير يرجع للمشاهد نفسه.

قواعد الكتابة:
- الجملة من ٦ لـ ١٢ كلمة. لو أطول، اقسمها على مشهدين.
- ممنوع جمل تعريفية من نوع "هو عملية تحدث عندما". اكتب كلام بتقوله بصوتك.
- ممنوع تكرار نفس الكلمة الافتتاحية في مشهدين.
- ممنوع وصف صادم أو دم؛ الموضوع علمي وهادي.

قواعد الدقة العلمية (مهمة جداً):
- ممنوع عدّاد زمني: ممنوع "بعد دقيقة" أو "بعد ٣٠ ثانية" أو أي رقم دقايق/ثواني كأنه
  حاصل لكل الناس. مدة أي حاجة بتختلف حسب الشخص والظرف.
- ممنوع تجربة واحدة للكل: ممنوع "بتحس" أو "بيحصل" كأنه مضمون. استخدم "ممكن"،
  "في حالات"، "بعض الناس"، "أحياناً".
- ممنوع أي رقم أو نسبة أو ادعاء طبي مش متأكد منه. الأفضل وصف عام صحيح من غير أرقام.
- ممنوع كلام عن الموت أو المقاومة أو الاستسلام كأنه قاعدة. اتكلم عن اللي ممكن يحصل
  للتنفس والوعي بصيغة محتملة.
- ممنوع تقول إن الجسم "بيهدى" أو "بيسترخي" أو إن المخ بيوقف المقاومة؛ دي حاجة مش
  مثبتة. ممنوع كمان "تجارب بصرية" أو "نور" أو "أنفاق" — دي حكايات مش علم.
- ممنوع وصف إن الشخص "بيتسلم" أو "بيسلم نفسه" أو إن ده حاصل لكل الناس.
- لو مش متأكد من حاجة، اكتب الحاجة العامة الصح أو سيبها.

لكل مشهد كمان:
- "kicker": كلمة أو كلمتين على الشاشة فوق العنوان (عربي)، مش تكرار للعنوان.
- "headline": عنوان على سطرين، ٢-٣ كلمات للسطر، استخدم \\n بينهم.
- "latin": إنجليزي طبيعي قصير (٣-٦ كلمات) معناه زي العنوان.

رجّع JSON فقط: {{"scenes": [ ... ]}}.
"""


SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "scenes": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "text": {"type": "STRING"},
                    "kicker": {"type": "STRING"},
                    "headline": {"type": "STRING"},
                    "latin": {"type": "STRING"},
                },
                "required": ["text", "kicker", "headline", "latin"],
            },
        }
    },
    "required": ["scenes"],
}


def _loose_json(raw):
    """Parse the model's JSON, repairing the two things it still gets wrong.

    Even with a response schema a flash model sometimes emits a raw newline
    inside a string or a trailing comma, which json.loads rejects. Repairing
    costs nothing and saves a whole run.
    """
    try:
        return json.loads(raw)
    except Exception:
        pass
    out = []
    in_str = False
    esc = False
    for ch in raw:
        if in_str:
            if esc:
                out.append(ch)
                esc = False
                continue
            if ch == "\\":
                out.append(ch)
                esc = True
                continue
            if ch == '"':
                in_str = False
                out.append(ch)
                continue
            if ch == "\n":
                out.append("\\n")
                continue
            if ch == "\r":
                continue
            out.append(ch)
            continue
        if ch == '"':
            in_str = True
        out.append(ch)
    fixed = "".join(out)
    fixed = re.sub(r",\s*([}\]])", r"\1", fixed)
    return json.loads(fixed)

def _post(model, key, body, tries=4):
    url = f"{API}/{model}:generateContent?key={key}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=180) as rsp:
                return json.loads(rsp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            last = f"HTTP {exc.code}: {detail}"
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(4 + attempt * 6)
                continue
            raise SystemExit(f"{model} refused: {last}")
        except Exception as exc:  # network hiccup
            last = f"{type(exc).__name__}: {exc}"
            time.sleep(3 + attempt * 4)
    raise SystemExit(f"{model} failed after {tries} tries: {last}")


def _text_of(resp):
    for cand in resp.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            if "text" in part:
                return part["text"]
    raise SystemExit(f"no text in response: {json.dumps(resp)[:300]}")



def _models(key):
    url = f"{API}?key={key}&pageSize=200"
    out = []
    page = None
    while True:
        u = url + (f"&pageToken={page}" if page else "")
        with urllib.request.urlopen(u, timeout=60) as rsp:
            data = json.loads(rsp.read().decode("utf-8"))
        out.extend(data.get("models") or [])
        page = data.get("nextPageToken")
        if not page:
            return out


def _pick(models, pref, need_audio=False):
    names = {}
    for m in models:
        name = (m.get("name") or "").split("/")[-1]
        methods = m.get("supportedGenerationMethods") or []
        if "generateContent" not in methods:
            continue
        names[name] = m
    for want in pref:
        if want in names:
            return want
    # nothing from the preference list: take the newest flash that is not an
    # embedding/image/live model, preferring ones that advertise audio
    cands = []
    for name, m in names.items():
        low = name.lower()
        if any(k in low for k in SKIP):
            continue
        if need_audio and "tts" not in low and "audio" not in low:
            continue
        if "flash" not in low:
            continue
        cands.append(name)
    if not cands:
        kind = "audio/TTS" if need_audio else "text"
        raise SystemExit(f"no {kind} model available to this key; "
                         f"saw {sorted(names)[:25]}")
    cands.sort(reverse=True)  # gemini-3.5 > gemini-3 > gemini-2.5
    return cands[0]


def resolve_models(key):
    models = _models(key)
    script = os.environ.get("GEMINI_SCRIPT_MODEL") or _pick(models, SCRIPT_PREF)
    tts = os.environ.get("GEMINI_TTS_MODEL") or _pick(models, TTS_PREF, need_audio=True)
    print(f"== models: script={script} tts={tts} (from {len(models)} available)")
    return script, tts

def make_script(topic, n, key, model=None):
    body = {
        "contents": [{"role": "user",
                      "parts": [{"text": SCRIPT_PROMPT.format(topic=topic, n=n)}]}],
        "generationConfig": {"temperature": 1.0,
                             "responseMimeType": "application/json",
                             "responseSchema": SCHEMA},
    }
    raw = _text_of(_post(model or resolve_models(key)[0], key, body)).strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        raw = raw[raw.find("{"):] if "{" in raw else raw
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < 0:
        raise SystemExit(f"script model did not return JSON: {raw[:300]}")
    try:
        data = _loose_json(raw[start:end + 1])
    except Exception as exc:
        raise SystemExit(f"script JSON unreadable ({type(exc).__name__}): {raw[:400]}")
    scenes = data.get("scenes") or []
    if len(scenes) < 3:
        raise SystemExit(f"script model returned {len(scenes)} scenes, need at least 3")
    for i, sc in enumerate(scenes, 1):
        for field in ("text", "kicker", "headline", "latin"):
            sc.setdefault(field, "")
        sc["headline"] = (sc["headline"] or "").replace("\\n", "\n").strip()
        if not sc["text"].strip():
            raise SystemExit(f"scene {i}: empty text")
        if not sc["headline"]:
            # an empty headline leaves the top of the frame blank, so fall back
            # to the first few words of the line itself
            words = sc["text"].split()
            sc["headline"] = " ".join(words[:4]) if len(words) > 4 else sc["text"]
    return scenes


def _pcm_to_wav(pcm, path, rate=24000):
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)


TTS_GAP = float(os.environ.get("GEMINI_TTS_GAP", "22"))
EDGE_VOICE = os.environ.get("EDGE_VOICE", "ar-EG-SalmaNeural")


def make_voice(text, voice, path, key, model=None, tries=4):
    body = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    # the free tier allows only a few TTS requests per minute, so a 429 here
    # is normal: back off and try the same line again rather than losing the run
    last = None
    resp = None
    for attempt in range(tries):
        try:
            resp = _post(model or resolve_models(key)[1], key, body, tries=1)
            break
        except SystemExit as exc:
            last = str(exc)
            if "429" not in last and "quota" not in last.lower():
                raise
            wait = 20 * (attempt + 1)
            print(f"  quota hit, waiting {wait}s: {last[:120]}")
            time.sleep(wait)
    if resp is None:
        raise SystemExit(f"TTS quota kept refusing: {last}")
    for cand in resp.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                pcm = base64.b64decode(inline["data"])
                _pcm_to_wav(pcm, path)
                return round(len(pcm) / 2 / 24000, 3)
    raise SystemExit(f"no audio in TTS response: {json.dumps(resp)[:300]}")



def _edge_all(texts, outdir, voice):
    """Free fallback voice for the whole video.

    Gemini TTS on the free tier refuses often enough that a run should not die
    on it. When it does, every scene is re-read with one local voice, never a
    mix: one video, one voice.
    """
    import asyncio
    import edge_tts

    async def one(text, path):
        comm = edge_tts.Communicate(text, voice)
        audio = bytearray()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk["data"])
        if not audio:
            raise RuntimeError("edge-tts returned no audio")
        with open(path, "wb") as fh:
            fh.write(audio)

    names = []
    for i, text in enumerate(texts, 1):
        name = f"seg_{i:02d}.wav"
        path = os.path.join(outdir, name)
        asyncio.run(one(text, path))
        dur = os.path.getsize(path) / 1.0
        names.append(name)
        print(f"  edge voice {name}: {dur:.0f} bytes")
    return names


ENGLISH_PROMPT = """Rewrite these on-screen English lines so they read like natural English written by a native speaker.
Keep each line 3 to 7 words, keep the meaning of its scene, no punctuation at the end, no numbering.
Return JSON only: {{"lines": ["...", "..."]}} with exactly {n} items, in the same order.

Lines:
{lines}
"""


def _load_library(img_dir):
    path = os.path.join(img_dir, "library.json")
    if not os.path.exists(path):
        return {}
    return json.load(open(path, encoding="utf-8"))


def _norm(text):
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text or "")   # harakat
    text = re.sub(r"[^\w\s]", " ", text.lower())
    return text.split()


def _stem(tok):
    """Strip the Arabic article and the common prefixes so القمر matches قمر."""
    for pre in ("وال", "بال", "كال", "فال", "لل", "ال"):
        if tok.startswith(pre) and len(tok) > len(pre) + 2:
            return tok[len(pre):]
    return tok


def _tokens(text):
    return {_stem(t) for t in _norm(text) if len(t) > 1}


def pick_background(text, library, previous=None, used=None):
    """Choose the photo whose words the scene actually says.

    Score is how many of the scene's words a photo answers; a photo already
    used is penalised so a seven-scene video does not show the same picture
    three times, and the previous scene's photo is avoided outright.
    """
    if not library:
        return None
    words = _tokens(text)
    used = used or set()
    best, best_score = None, -9.0
    for name, item in library.items():
        photo_words = set()
        for w in item.get("words") or []:
            photo_words |= _tokens(w)
        hits = len(words & photo_words)
        score = float(hits)
        if hits == 0:
            score = -0.5
        if name in used:
            score -= 0.6
        if name == previous:
            score -= 1.5
        if score > best_score:
            best, best_score = name, score
    return best


def polish_english(lines, key, model):
    """One grammar pass over the English only; the Arabic is never touched."""
    if not lines:
        return lines
    body = {
        "contents": [{"role": "user", "parts": [{
            "text": ENGLISH_PROMPT.format(n=len(lines),
                                          lines="\n".join(f"{i}. {l}" for i, l in enumerate(lines, 1)))}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }
    try:
        raw = _text_of(_post(model, key, body, tries=3)).strip()
        start, end = raw.find("{"), raw.rfind("}")
        data = _loose_json(raw[start:end + 1])
        out = [str(x).strip().rstrip(".") for x in data.get("lines") or []]
        if len(out) != len(lines):
            print(f"  english pass returned {len(out)} lines for {len(lines)} scenes, keeping the originals")
            return lines
        for i, (old, new) in enumerate(zip(lines, out), 1):
            if new and new != old:
                print(f"  english {i}: {old!r} -> {new!r}")
        return out
    except SystemExit as exc:
        print(f"  english pass skipped: {str(exc)[:120]}")
        return lines
    except Exception as exc:
        print(f"  english pass failed ({type(exc).__name__}), keeping the originals")
        return lines


def build_config_vector(template_path, scenes, voice_files, out_path, slug, voice):
    """Vector style: no photos, no English on screen, cards carry the words."""
    cfg = json.load(open(template_path, encoding="utf-8"))
    planned = plan_vector(scenes)
    for i, sc in enumerate(planned):
        sc["voice_file"] = voice_files[i]
        sc["kicker"] = ""
        sc["headline"] = ""
        sc["latin"] = ""
    cfg["slug"] = slug
    cfg["scenes"] = planned
    cfg["voice_mode"] = "files"
    cfg["voice_dir"] = "../assets/voice/gen"
    cfg["voice"] = voice
    cfg.pop("build", None)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    return out_path


def build_config(template_path, scenes, voice_files, out_path, slug, voice,
                 library=None):
    cfg = json.load(open(template_path, encoding="utf-8"))
    tpl = cfg["scenes"]
    out_scenes = []
    used = set()
    previous = None
    for i, sc in enumerate(scenes):
        base = dict(tpl[i % len(tpl)])
        base.pop("subject", None)
        base.pop("subject_box", None)
        # the photo is chosen from what the scene says, not from its position
        pick = pick_background(sc["text"] + " " + sc.get("kicker", "") + " "
                               + sc.get("latin", ""), library or {}, previous, used)
        if pick:
            base["bg"] = "../assets/img/" + library[pick]["file"]
            used.add(pick)
            previous = pick
            print(f"  scene {i + 1} photo: {pick} ({library[pick]['licence']})")
        base["text"] = sc["text"]
        base["voice_file"] = voice_files[i]
        # the camera never sits still and never moves the same way twice in a
        # row: push in, push out, pan across, drift up
        move = i % 4
        if move == 0:
            base["motion"] = {"push": 0.22, "panx": 0.02}
        elif move == 1:
            base["motion"] = {"push": -0.16, "pany": -0.03}
        elif move == 2:
            base["motion"] = {"push": 0.12, "panx": -0.06}
        else:
            base["motion"] = {"push": 0.18, "pany": 0.04}
        if sc.get("kicker"):
            base["kicker"] = sc["kicker"]
        if sc.get("headline"):
            base["headline"] = sc["headline"]
        if sc.get("latin"):
            base["latin"] = sc["latin"]
        out_scenes.append(base)
    cfg["slug"] = slug
    cfg["scenes"] = out_scenes
    cfg["voice_mode"] = "files"
    cfg["voice_dir"] = "../assets/voice/gen"
    cfg["voice"] = voice
    cfg.pop("build", None)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="topic -> script -> voice -> config")
    ap.add_argument("--topic", required=True)
    ap.add_argument("--segments", type=int, default=7)
    ap.add_argument("--voice", default="Charon")
    ap.add_argument("--template", default="configs/showcase_tides.json")
    ap.add_argument("--out", default="configs/.gh-topic.json")
    ap.add_argument("--voice-dir", default="assets/voice/gen")
    ap.add_argument("--slug", default=None)
    ap.add_argument("--img-dir", default="assets/img")
    ap.add_argument("--style", choices=["photo", "vector"], default="vector")
    ap.add_argument("--vector-template", default="configs/style_vector.json")
    args = ap.parse_args(argv)

    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set")

    script_model, tts_model = resolve_models(key)
    print(f"== script: {args.segments} scenes about {args.topic!r}")
    scenes = make_script(args.topic, args.segments, key, script_model)[:args.segments]
    for i, sc in enumerate(scenes, 1):
        print(f"  {i}. {sc['text']}")

    os.makedirs(args.voice_dir, exist_ok=True)
    files = []
    used_voice = f"gemini tts ({args.voice})"
    try:
        if os.environ.get("TTS_MODE") == "edge":
            raise SystemExit("TTS_MODE=edge: Gemini TTS skipped on purpose")
        for i, sc in enumerate(scenes, 1):
            name = f"seg_{i:02d}.wav"
            path = os.path.join(args.voice_dir, name)
            if os.path.exists(path) and os.path.getsize(path) > 2000:
                dur = round(os.path.getsize(path) / 2 / 24000, 3)
                print(f"  voice {name}: reused ({dur:.2f}s)")
            else:
                dur = make_voice(sc["text"], args.voice, path, key, tts_model)
                if TTS_GAP:
                    time.sleep(TTS_GAP)
            files.append(name)
            print(f"  voice {name}: {dur:.2f}s")
    except SystemExit as exc:
        # one video, one voice: drop the Gemini takes and re-read every scene
        print(f"== gemini tts unavailable ({str(exc)[:140]})")
        print(f"== falling back to {EDGE_VOICE} for all {len(scenes)} scenes")
        for name in files:
            try:
                os.remove(os.path.join(args.voice_dir, name))
            except OSError:
                pass
        files = _edge_all([sc["text"] for sc in scenes], args.voice_dir, EDGE_VOICE)
        used_voice = f"edge tts ({EDGE_VOICE})"
    print(f"VOICE: {used_voice}")

    print("== english pass")
    polished = polish_english([sc["latin"] for sc in scenes], key, script_model)
    for sc, line in zip(scenes, polished):
        if line:
            sc["latin"] = line

    library = _load_library(args.img_dir)
    slug = args.slug or ("topic-" + str(int(time.time())))
    if args.style == "vector":
        out = build_config_vector(args.vector_template, scenes, files, args.out,
                                  slug, used_voice)
    else:
        out = build_config(args.template, scenes, files, args.out, slug,
                           used_voice, library)
    # the topic is the cover's headline unless the config overrides it: it is
    # the one sentence every run already has, and it is written to be read
    cfg = json.load(open(out, encoding="utf-8"))
    cfg["topic"] = args.topic
    cover = cfg.setdefault("cover", {})
    cover.setdefault("enabled", True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    print(f"== cover headline: {args.topic}")
    print(f"== config: {out} (slug {slug}, voice {used_voice})")
    print(json.dumps({"config": out, "slug": slug, "scenes": len(scenes),
                      "voice": used_voice}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
