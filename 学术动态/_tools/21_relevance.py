"""Learn a relevance lexicon from labelled weeks and re-filter/re-rank a week.

Inputs: labels.json of labelled weeks (12-05, 12-12)
Output: _tools/relevance_lexicon.json  {pos_kw:[...], neg_kw:[...], term_pos:{}, term_neg:{}}

Usage:
  python 21_relevance.py --learn 2026-12-05 2026-12-12
  python 21_relevance.py --apply 2026-12-19 [--dry]
"""
import argparse
import collections
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEX = os.path.join(ROOT, "_tools", "relevance_lexicon.json")
STOP = set("""the of and for with from into using towards toward via under over on in to a an is are be as at by
we our this that these those can not but its their it new based large high low data system systems paper
study approach method results performance design efficient""".split())


def norm(t):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", (t or "").lower())


def kws(v):
    return [x.strip() for x in re.split(r"[、,，;；/|]", v.get("keywords", "")) if x.strip()]


def words(text):
    t = (text or "").lower()
    out = [w for w in re.findall(r"[a-z][a-z0-9\-]{3,}", t) if w not in STOP]
    for seg in re.findall(r"[\u4e00-\u9fff]+", t):
        out += [seg[i:i + 2] for i in range(len(seg) - 1)]
    return out


def learn_terms(weeks):
    """Naive-Bayes log-odds for words/bigrams over title+keywords+intro."""
    pos, neg = collections.Counter(), collections.Counter()
    npos = nneg = 0
    for w in weeks:
        lab = json.load(open(os.path.join(ROOT, "_data", w, "labels.json"), encoding="utf-8"))
        for t, v in lab.items():
            if not v.get("label"):
                continue
            ws = set(words(" ".join([t, v.get("keywords", ""), v.get("intro", "")])))
            if v["label"] == "完全不相关":
                neg.update(ws); nneg += 1
            else:
                pos.update(ws); npos += 1
    return pos, neg, npos, nneg


def nb_score(text, model):
    pos, neg, npos, nneg = model
    s = math.log(npos / max(nneg, 1))
    for w in set(words(text)):
        p = (pos[w] + 1) / (npos + 2)
        q = (neg[w] + 1) / (nneg + 2)
        s += math.log(p / q)
    return s


def learn(weeks):
    kpos, kneg = collections.Counter(), collections.Counter()
    tpos, tneg = collections.Counter(), collections.Counter()
    npos = nneg = 0
    for w in weeks:
        lab = json.load(open(os.path.join(ROOT, "_data", w, "labels.json"), encoding="utf-8"))
        for t, v in lab.items():
            lbl = v.get("label")
            if not lbl:
                continue
            neg = lbl == "完全不相关"
            nneg += neg
            npos += not neg
            ks = set(k.lower() for k in kws(v))
            ws = set(words(" ".join([t, v.get("keywords", ""), v.get("intro", "")])))
            if neg:
                kneg.update(ks)
                tneg.update(ws)
            else:
                kpos.update(ks)
                tpos.update(ws)

    pos_kw = sorted(k for k, c in kpos.items() if c >= 2 and kneg[k] == 0)
    neg_kw = sorted(k for k, c in kneg.items() if c >= 2 and kpos[k] == 0)
    # fallback: single-occurrence strong negatives still useful
    neg_kw += sorted(k for k, c in kneg.items() if c == 1 and kpos[k] == 0 and k not in neg_kw)

    def ratio(a, b):
        return math.log((a + 1) / (b + 1))

    tp = {w: round(ratio(tpos[w], tneg[w]), 3) for w in tpos if tpos[w] + tneg[w] >= 2}
    tn = {w: round(ratio(tneg[w], tpos[w]), 3) for w in tneg if tpos[w] + tneg[w] >= 2}
    lex = dict(pos_kw=pos_kw, neg_kw=neg_kw,
               term_pos=dict(sorted(tp.items(), key=lambda x: -x[1])[:800]),
               term_neg=dict(sorted(tn.items(), key=lambda x: -x[1])[:800]),
               npos=npos, nneg=nneg)
    json.dump(lex, open(LEX, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"labelled: pos={npos} neg={nneg}; pos_kw={len(pos_kw)} neg_kw={len(neg_kw)}")
    print("POS KW:", "、".join(pos_kw[:40]))
    print("NEG KW:", "、".join(neg_kw[:40]))


def hit(kw, lexicon):
    """Does this keyword belong to the given vocabulary?"""
    k = norm(kw)
    if not k:
        return False
    for w in lexicon:
        if k == w or (len(w) >= 2 and (w in k or k in w)):
            return True
    return False


def judge(keywords, lexicon):
    ks = [k for k in keywords if k.strip()]
    if not ks:
        return 0, 0, 0
    nh = sum(1 for k in ks if hit(k, lexicon["neg_kw"]))
    ph = sum(1 for k in ks if hit(k, lexicon["pos_kw"]))
    return nh, ph, len(ks)


def strength(text, lexicon):
    s = 0.0
    for w in set(words(text)):
        s += max(min(lexicon["term_pos"].get(w, 0), 3), -3) + min(lexicon["term_neg"].get(w, 0), 0)
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--learn", nargs="*")
    a = ap.parse_args()
    if a.learn:
        learn(a.learn)
