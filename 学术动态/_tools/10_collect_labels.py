"""Collect the user's four-tier relevance ticks from a week's digest.

Writes _data/<date>/labels.json : {title: {label, venue, keywords, intro, file}}
Usage: python 10_collect_labels.py --date 2026-12-05
"""
import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIERS = ["非常相关", "一般相关", "相关性弱", "完全不相关"]


def parse(path):
    txt = open(path, encoding="utf-8").read()
    out = {}
    for b in re.split(r"\n(?=### )", txt)[1:]:
        lines = b.split("\n")
        title = lines[0][4:].strip().rstrip("†").strip()
        venue = next((l.split("：", 1)[1].strip() for l in lines if l.startswith("- 来源：")), "")
        kw = next((l.split("：", 1)[1].strip() for l in lines if l.startswith("**关键字**")), "")
        intro = ""
        for p in [p.strip() for p in b.split("\n\n") if p.strip()]:
            if len(p) > 80 and not p.startswith(("-", "###", "**")):
                intro = p
                break
        tag = next((l.split("：", 1)[1].strip() for l in lines if l.startswith("- 关键词：")), "")
        label = ""
        for l in lines:
            m = re.match(r"- \[x\]\s*(非常相关|一般相关|相关性弱|完全不相关)", l.strip())
            if m:
                label = m.group(1)
        out[title] = dict(label=label, venue=venue, keywords=kw, intro=intro,
                          file=os.path.basename(path), tag=tag)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    data = {}
    for f in sorted(glob.glob(os.path.join(day, "0[1-4]-*.md"))):
        data.update(parse(f))
    out = os.path.join(ROOT, "_data", a.date, "labels.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    c = Counter(v["label"] or "未标注" for v in data.values())
    print(f"{len(data)} papers -> {out}")
    print(" ".join(f"{k}={v}" for k, v in c.items()))


if __name__ == "__main__":
    main()
