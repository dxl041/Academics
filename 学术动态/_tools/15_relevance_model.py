"""Learn what "完全不相关" looks like from last week's labels, then score this week.

Train: _data/<prev>/labels.json (four tiers). Test: _data/<date>/papers_final.json + labels from docs.
Naive Bayes over English words + Chinese bigrams from title/keywords/intro, log-odds scoring.
"""
import argparse
import collections
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STOP = set("""the of and for with from into using towards toward via under over on in to a an is are be as at by
we our this that these those can not but its their it new based large high low data system systems paper
study approach method results performance design efficient""".split())


def toks(text):
    t = text.lower()
    out = [w for w in re.findall(r"[a-z][a-z0-9\-]{3,}", t) if w not in STOP]
    zh = re.findall(r"[\u4e00-\u9fff]+", t)
    for seg in zh:
        out += [seg[i:i + 2] for i in range(len(seg) - 1)]
        if len(seg) <= 6:
            out.append(seg)
    return out


def load_train(prev):
    lab = json.load(open(os.path.join(ROOT, "_data", prev, "labels.json"), encoding="utf-8"))
    rows = []
    for title, v in lab.items():
        if not v["label"]:
            continue
        text = " ".join([title, v.get("keywords", ""), v.get("intro", "")])
        rows.append((toks(text), v["label"] in ("非常相关", "一般相关", "相关性弱")))
    return rows


def fit(rows):
    pos = collections.Counter()
    neg = collections.Counter()
    for tk, keep in rows:
        (pos if keep else neg).update(set(tk))
    npos, nneg = sum(1 for _, k in rows if k), sum(1 for _, k in rows if not k)
    vocab = set(pos) | set(neg)
    prior = math.log(npos / max(nneg, 1))

    def score(tk):
        s = prior
        for w in set(tk):
            p = (pos[w] + 1) / (npos + 2)
            q = (neg[w] + 1) / (nneg + 2)
            s += math.log(p / q)
        return s

    return score, pos, neg, vocab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prev", default="2026-12-05")
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    rows = load_train(a.prev)
    score, pos, neg, vocab = fit(rows)

    # threshold: pick the cut that best separates the training labels
    cand = sorted({score(tk) for tk, _ in rows})
    best = (0, 0.0)
    for c in cand:
        acc = sum(1 for tk, k in rows if (score(tk) >= c) == k) / len(rows)
        if acc > best[1]:
            best = (c, acc)
    cut, acc = best
    print(f"train {len(rows)} papers, cut={cut:.2f}, train acc={acc:.2%}")

    for w in sorted(pos, key=lambda w: (pos[w] + 1) / (neg[w] + 1), reverse=True)[:15]:
        print(f"  KEEP {w}: pos={pos[w]} neg={neg[w]}")
    for w in sorted(neg, key=lambda w: (neg[w] + 1) / (pos[w] + 1), reverse=True)[:15]:
        print(f"  DROP {w}: pos={pos[w]} neg={neg[w]}")


if __name__ == "__main__":
    main()
