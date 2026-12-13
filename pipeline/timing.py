"""Step 4 - word timings and the global scene timeline.

Source "auto" uses the edge-tts word boundaries (exact, free) and falls back
to faster-whisper when the boundaries are missing or do not line up. Source
"asr" always transcribes with faster-whisper.
"""
import json
import os

from .align import align
from .config import paths


def _boundary_words(entry):
    return [(b["t0"], b["t1"], b["w"]) for b in entry.get("boundaries") or []]


def _asr_words(cfg, media, prompt):
    t = cfg["timing"]
    model = _asr_words.model
    segs, _info = model.transcribe(
        media, language=t["language"], word_timestamps=True, beam_size=1,
        initial_prompt=prompt, condition_on_previous_text=False, vad_filter=False)
    heard = []
    for seg in segs:
        for w in seg.words or []:
            heard.append((w.start, w.end, w.word.strip()))
    return heard


def _whisperx_words(cfg, media):
    """WhisperX: whisper transcription plus a wav2vec2 alignment pass."""
    import whisperx
    t = cfg["timing"]
    device = "cpu"
    audio = whisperx.load_audio(media)
    model = _whisperx_words.model
    result = model.transcribe(audio, batch_size=4, language=t["language"])
    align_model, meta = _whisperx_words.align
    aligned = whisperx.align(result["segments"], align_model, meta, audio, device,
                             return_char_alignments=False)
    heard = []
    for seg in aligned["segments"]:
        for w in seg.get("words") or []:
            if w.get("start") is None:
                continue
            heard.append((w["start"], w["end"], w.get("word", "")))
    return heard


def _get_whisperx(cfg):
    import whisperx
    t = cfg["timing"]
    print(f"  loading whisperx {t['model']} (cpu, {t['compute_type']})")
    model = whisperx.load_model(t["model"], "cpu", compute_type=t["compute_type"],
                                language=t["language"])
    align_model, meta = whisperx.load_align_model(language_code=t["language"], device="cpu")
    return model, (align_model, meta)


def _estimate(script, dur):
    """Last resort: share the scene's duration across its words by length."""
    weights = [max(1, len(w)) for w in script]
    total = sum(weights)
    out, t = [], 0.0
    for w in weights:
        span = dur * w / total
        out.append((t, t + span, ""))
        t += span
    return out


def _get_model(cfg):
    from faster_whisper import WhisperModel
    t = cfg["timing"]
    print(f"  loading faster-whisper {t['model']} ({t['compute_type']})")
    return WhisperModel(t["model"], device="cpu",
                        compute_type=t["compute_type"],
                        cpu_threads=max(1, (os.cpu_count() or 1)))


def run(cfg, force=False):
    p = paths(cfg)
    meta = json.load(open(os.path.join(p["tts"], "tts.json"), encoding="utf-8"))
    source = cfg["timing"]["source"]
    if source == "asr":
        _asr_words.model = _get_model(cfg)
    if source == "whisperx":
        _whisperx_words.model, _whisperx_words.align = _get_whisperx(cfg)

    words, scenes = [], []
    t = 0.0
    for sc in cfg["scenes"]:
        entry = meta[str(sc["id"])]
        media = entry["file"]
        script = sc["text"].split()
        heard = _boundary_words(entry) if source in ("auto", "tts") else []
        used = "edge-tts boundaries"
        if source == "whisperx":
            heard = _whisperx_words(cfg, media)
            used = f"whisperx {cfg['timing']['model']}"
        if source == "asr" or len(heard) < max(2, len(script) * 0.6):
            if not hasattr(_asr_words, "model"):
                try:
                    _asr_words.model = _get_model(cfg)
                except ImportError:
                    _asr_words.model = None
                    print("  faster-whisper not installed: "
                          "pip install -r requirements/asr.txt")
            if _asr_words.model is not None:
                heard = _asr_words(cfg, media, sc["text"])
                used = f"faster-whisper {cfg['timing']['model']}"
            elif not heard:
                heard = _estimate(script, entry["dur"])
                used = "estimated (even split, NOT word-synced)"
        times, rate = align(script, heard)
        scenes.append({
            "id": sc["id"], "kind": sc["kind"], "kicker": sc["kicker"],
            "headline": sc["headline"], "latin": sc["latin"],
            "items": sc["items"], "text": sc["text"],
            "asset": sc.get("_asset"),
            "bg": sc.get("_bg"),
            "subject": sc.get("_subject"),
            "subject_box": sc.get("subject_box"),
            "overlay": sc.get("overlay", "none"),
            "diagram": sc.get("diagram"),
            "cards": sc.get("cards") or [],
            "motion": sc.get("motion") or {},
            "start": round(t, 3),
            "speech_end": round(t + entry["dur"], 3),
            "timing": used, "match": round(rate, 3),
        })
        for w, (a, b) in zip(script, times):
            words.append({"t0": round(t + a, 3), "t1": round(t + b, 3),
                          "w": w, "scene": sc["id"]})
        print(f"  scene {sc['id']}: {len(script)} words, {used}, "
              f"match {rate:.0%}, {entry['dur']:.2f}s")
        t += entry["dur"] + cfg["gap"]

    total = round(t - cfg["gap"] + cfg["tail"], 3)
    data = {"slug": cfg["slug"], "total": total, "words": words, "scenes": scenes}
    json.dump(data, open(p["timing"], "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"[timing] {len(words)} words, {len(scenes)} scenes, total {total:.2f}s")
    return data
