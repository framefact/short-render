"""Build the drowning short's config from its seven lines.

Run from the repo root:  python tools/make_drowning.py
Writes configs/gh_drowning.json. The voice is Charon, recorded outside the
pipeline and handed in as seven WAVs (voice_mode=files), so timing follows
those takes; the pipeline still owns timing, cards, render and mix.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline import plan as plan_mod  # noqa: E402

# diagram, spoken line, and the cards that line breaks into
SCENES = [
    ("dip", "تخيل نفسك بتحاول تاخد نفس، وفجأة تلاقي مية.",
     ["تخيل نفسك بتحاول تاخد نفس", "وفجأة تلاقي مية."]),
    ("timeline", "بعض الناس صدرها بينقبض جدا في أول ثواني.",
     ["بعض الناس صدرها بينقبض جدا", "في أول ثواني."]),
    ("waterline", "الحلق ممكن يقفل تلقائي، عشان يحاول يمنع دخول المية.",
     ["الحلق ممكن يقفل تلقائي", "عشان يحاول يمنع دخول المية."]),
    ("cutaway", "الأكسجين بيقل في الدم، فممكن تحس بدوخة شديدة.",
     ["الأكسجين بيقل في الدم", "فممكن تحس بدوخة شديدة."]),
    ("cutaway:1", "الوعي ممكن يبدأ يقل تدريجي مع انقطاع النفس تماما.",
     ["الوعي ممكن يبدأ يقل تدريجي", "مع انقطاع النفس تماما."]),
    ("brain", "والجسم بيحاول يحمي المخ قبل أي عضو تاني.",
     ["والجسم بيحاول يحمي المخ", "قبل أي عضو تاني."]),
    ("cta", "تفتكر جسم الإنسان ممكن يتحمل قد إيه من غير هوا؟",
     ["تفتكر جسم الإنسان ممكن يتحمل", "قد إيه من غير هوا؟"]),
]

PUSH = (0.06, 0.075, 0.05, 0.08, 0.065, 0.07, 0.055)


def main():
    scenes = []
    for i, (diagram, text, cards) in enumerate(SCENES):
        scenes.append({
            "kind": "vector",
            "diagram": diagram,
            "cards": [{"text": c, "highlight": plan_mod._highlight(c)}
                      for c in cards],
            "text": text,
            "motion": {"push": PUSH[i % len(PUSH)]},
            "voice_file": f"dr_seg_{i + 1:02d}.wav",
            "kicker": "",
            "headline": "",
            "latin": "",
        })
    cfg = {
        "slug": "drowning",
        "size": [1080, 1920],
        "fps": 30,
        "voice_mode": "files",
        "voice_dir": "../assets/voice/drowning",
        "gap": 0.14,
        "tail": 0.4,
        "lufs": -15,
        "theme": {
            "bg_top": "#E0D0B0",
            "bg_bottom": "#E0D8C8",
            "accent": "#FBCA43",
            "accent2": "#8B6A4B",
            "text": "#2E1C09",
            "muted": "#6B4A32",
        },
        "captions": {"enabled": False, "font": "Noto Sans Arabic", "size": 54,
                     "max_words": 3, "max_chars": 15, "margin_v": 170,
                     "outline": 6},
        "sound": {"enabled": True, "whoosh_gain": 0.06, "hit_gain": 0.07,
                  "ting_gain": 0.03},
        "timing": {"source": "asr", "model": "small"},
        "render": {"transition": 0, "zoom": 0, "crf": 20, "preset": "veryfast"},
        "cover": {"enabled": True, "headline": "تحت المية",
                  "kicker": "جسمك بيعمل إيه؟", "art": "under",
                  "variants": ["deep", "hands"]},
        "scenes": scenes,
    }
    out = os.path.join("configs", "gh_drowning.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    print("wrote", out)
    for sc in scenes:
        print(" ", sc["diagram"], "|", sc["text"])
        for c in sc["cards"]:
            print("     card:", c["text"], "| swipe:", c["highlight"])


if __name__ == "__main__":
    main()
