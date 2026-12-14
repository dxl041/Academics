"""Week filter: (1) relevance by nearest neighbours of last week's labels, (2) CCF venue check.

Usage:
  python 15_filter_week.py --date 2026-12-12 --prev 2026-12-05 --dry
"""
import argparse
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
    for seg in re.findall(r"[\u4e00-\u9fff]+", t):
        out += [seg[i:i + 2] for i in range(len(seg) - 1)]
    return out


def blocks(path):
    txt = open(path, encoding="utf-8").read()
    out = []
    for b in re.split(r"\n(?=### )", txt)[1:]:
        title = b.split("\n")[0][4:].strip().rstrip("†").strip()
        kw = next((l.split("：", 1)[1].strip() for l in b.split("\n") if l.startswith("**关键字**")), "")
        intro = ""
        for p in [p.strip() for p in b.split("\n\n") if p.strip()]:
            if len(p) > 80 and not p.startswith(("-", "###", "**")):
                intro = p
                break
        out.append(dict(title=title, keywords=kw, intro=intro, raw=b))
    return out


class Vec:
    def __init__(self, docs):
        df = {}
        for d in docs:
            for w in set(d):
                df[w] = df.get(w, 0) + 1
        n = len(docs)
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.v = []
        for d in docs:
            tf = {}
            for w in d:
                tf[w] = tf.get(w, 0) + 1
            v = {w: (1 + math.log(c)) * self.idf[w] for w, c in tf.items() if w in self.idf}
            norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
            self.v.append({w: x / norm for w, x in v.items()})

    def cos(self, a, b):
        if len(a) > len(b):
            a, b = b, a
        return sum(x * b.get(w, 0) for w, x in a.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--prev", default="2026-12-05")
    a = ap.parse_args()

    lab = json.load(open(os.path.join(ROOT, "_data", a.prev, "labels.json"), encoding="utf-8"))
    train = []
    for t, v in lab.items():
        if not v["label"]:
            continue
        train.append((t, v["label"], toks(" ".join([t, v.get("keywords", ""), v.get("intro", "")]))))

    day = os.path.join(ROOT, a.date)
    test = []
    for f in ("01-会议论文.md", "02-arXiv论文.md"):
        p = os.path.join(day, f)
        if os.path.exists(p):
            for b in blocks(p):
                b["file"] = f
                b["tk"] = toks(" ".join([b["title"], b["keywords"], b["intro"]]))
                test.append(b)

    allv = Vec([x[2] for x in train] + [b["tk"] for b in test])
    tv = allv.v[:len(train)]
    qv = allv.v[len(train):]

    pos = ("非常相关", "一般相关", "相关性弱")
    drops = []
    for i, b in enumerate(test):
        sims = sorted(((allv.cos(qv[i], tv[j]), train[j][1], train[j][0]) for j in range(len(train))),
                      reverse=True)[:5]
        negvotes = sum(1 for s, lbl, _ in sims if lbl == "完全不相关")
        b["nn"] = sims
        if negvotes >= 4:
            drops.append(b)

    print(f"train {len(train)} / this week {len(test)} -> drop {len(drops)}")
    for b in drops:
        print("\nDROP", b["file"], "|", b["title"][:80])
        for s, lbl, t in b["nn"][:3]:
            print(f"   {s:.2f} {lbl} {t[:70]}")


if __name__ == "__main__":
    main()
