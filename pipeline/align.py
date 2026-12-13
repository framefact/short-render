"""Map script words onto recognised/synthesised word times.

The speech engine rarely returns exactly the script: it may merge two words,
drop a filler, or (for ASR) mis-spell an Egyptian word. We align the two token
streams on normalised forms, keep the times of the words that match, and share
the time of a mismatched run across the script words in it.
"""
import difflib
import re

_TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_NON_ARABIC = re.compile(r"[^\u0621-\u064A0-9A-Za-z]")


def norm(word):
    w = _TASHKEEL.sub("", word)
    w = (w.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
          .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي"))
    return _NON_ARABIC.sub("", w)


def align(script_words, heard):
    """heard: [(t0, t1, word)] -> [(t0, t1)] for every script word."""
    sn = [norm(w) for w in script_words]
    an = [norm(w) for _, _, w in heard]
    out = [None] * len(script_words)
    sm = difflib.SequenceMatcher(a=sn, b=an, autojunk=False)
    matched = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                out[i1 + k] = (heard[j1 + k][0], heard[j1 + k][1])
            matched += i2 - i1
        elif tag == "replace" and j2 > j1:
            t0, t1 = heard[j1][0], heard[j2 - 1][1]
            lens = [max(1, len(sn[i])) for i in range(i1, i2)]
            total = sum(lens)
            cur = t0
            for k, i in enumerate(range(i1, i2)):
                span = (t1 - t0) * lens[k] / total
                out[i] = (cur, cur + span)
                cur += span
    known = [i for i, v in enumerate(out) if v]
    for i in range(len(out)):
        if out[i] is not None:
            continue
        prev = max([k for k in known if k < i], default=None)
        nxt = min([k for k in known if k > i], default=None)
        if prev is None and nxt is None:
            out[i] = (0.0, 0.1)
        elif prev is None:
            out[i] = (max(0.0, out[nxt][0] - 0.25), out[nxt][0])
        elif nxt is None:
            out[i] = (out[prev][1], out[prev][1] + 0.25)
        else:
            a, b = out[prev][1], out[nxt][0]
            span = (b - a) / (nxt - prev)
            off = i - prev
            out[i] = (a + span * (off - 1), a + span * off)
    fixed = []
    for t0, t1 in out:
        t0 = max(t0, fixed[-1][1] - 0.02 if fixed else 0.0)
        t1 = max(t1, t0 + 0.10)
        fixed.append((round(t0, 3), round(t1, 3)))
    rate = matched / max(1, len(script_words))
    return fixed, rate
