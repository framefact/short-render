"""Turn a script into vector shots.

The script gives seven spoken lines; the visual language wants more, faster
beats: a card every two or three seconds inside a shot, and a new picture every
six or so. This module decides, from the words themselves, which diagram a line
is about and how that line breaks into cards.

No model call here: the mapping is a small, inspectable table, so the same
script always produces the same shots.
"""
import re

# order matters: the first match wins
DIAGRAMS = (
    ("cta", ("متابعة", "تابع", "اشترك", "سؤال", "رأيك", "قولي")),
    ("wrong", ("غلط", "صح", "تعافر", "عافر", "يعافر", "بتتعافر", "تحاول",
               "مقاومة", "تشد", "تصارع", "تقاوم")),
    ("cutaway", ("رئة", "رئتين", "صدر", "نفس", "تنفس", "أكسجين", "هوا")),
    ("pulse", ("نبض", "قلب", "دقة", "دقات", "خوف", "رعب", "هلع")),
    ("depth", ("عمق", "تحت", "متر", "غويط", "قاع")),
    ("timeline", ("ثانية", "ثواني", "دقيقة", "وقت", "لحظة", "دقايق")),
    ("waterline", ("ميه", "ماء", "بحر", "سطح", "غرق", "شط", "موج")),
)

FILLER = ("يعني", "كده", "بجد", "طب", "بس", "ده", "دي", "اللي", "إن", "ان")


AMBIGUOUS = {"نفس"}   # "سألت نفسك" is not about lungs


def _tokens(text):
    """Words with the Arabic article and the common one-letter prefixes off."""
    toks = []
    for raw in re.split(r"[\s،.؟!?]+", (text or "").strip()):
        t = raw
        if t.startswith("ال") and len(t) > 4:
            t = t[2:]
        elif len(t) > 3 and t[0] in "وفبكل":
            t = t[1:]
        toks.append(t)
    return [t for t in toks if t]


def _diagram_for(text):
    """Match whole words, not substrings: نفسك must not mean نفس."""
    toks = _tokens(text)
    for name, words in DIAGRAMS:
        for w in words:
            for t in toks:
                if t == w:
                    return name
                if (len(w) >= 4 and w not in AMBIGUOUS
                        and t.startswith(w)):
                    return name
    return "waterline"


def _phrases(text, max_words=5):
    """Split one spoken line into card-sized phrases without cutting words."""
    words = [w for w in re.split(r"\s+", (text or "").strip()) if w]
    if not words:
        return []
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words:
            out.append(" ".join(cur))
            cur = []
    if cur:
        if out and len(cur) <= 2:          # avoid a lonely one-word card
            out[-1] = out[-1] + " " + " ".join(cur)
        else:
            out.append(" ".join(cur))
    return out[:3]


def _highlight(phrase):
    """The word the yellow swipe sits under: the longest meaningful one."""
    words = [w for w in phrase.split() if w.strip("؟!،.") not in FILLER]
    if not words:
        return None
    return max(words, key=len).strip("؟!،.") or None


# how many distinct drawings each diagram type can produce
VARIANTS = {"timeline": 2, "cutaway": 2, "waterline": 2}


def _key(name, variant):
    return f"{name}:{variant}" if variant else name


def _hits(text, words):
    toks = _tokens(text)
    n = 0
    for w in words:
        for t in toks:
            if t == w or (len(w) >= 4 and w not in AMBIGUOUS and t.startswith(w)):
                n += 1
                break
    return n


def _best_unused(text, used):
    """The unused drawing that best fits the line, or the first unused one."""
    best, best_n = None, 0
    for name, words in DIAGRAMS:
        if name == "cta":
            continue
        for v in range(VARIANTS.get(name, 1)):
            if _key(name, v) in used:
                continue
            n = _hits(text, words)
            if n > best_n:
                best, best_n = _key(name, v), n
    if best:
        return best
    for name, words in DIAGRAMS:
        if name == "cta":
            continue
        for v in range(VARIANTS.get(name, 1)):
            if _key(name, v) not in used:
                return _key(name, v)
    return _diagram_for(text)


def _pick(text, used):
    """One drawing per scene: no two scenes share a drawing in a video."""
    base = _diagram_for(text)
    for v in range(VARIANTS.get(base, 1)):
        if _key(base, v) not in used:
            return _key(base, v)
    return _best_unused(text, used)


def plan(scenes):
    """Script scenes in, vector scene dicts out (one per spoken line)."""
    out = []
    last = len(scenes) - 1
    used = set()
    for i, sc in enumerate(scenes):
        text = sc.get("text", "")
        if i == last and len(scenes) > 3:
            diagram = "cta"
        else:
            diagram = _pick(text, used)
        used.add(diagram)
        phrases = _phrases(text)
        cards = [{"text": p, "highlight": _highlight(p)} for p in phrases]
        if not cards:
            cards = [{"text": text[:24], "highlight": None}]
        # the camera drifts every shot, alternating direction so two shots in a
        # row never move the same way
        push = (0.06, 0.075, 0.05, 0.08)[i % 4]
        out.append({
            "kind": "vector",
            "diagram": diagram,
            "cards": cards,
            "text": text,
            "motion": {"push": push},
        })
    return out
