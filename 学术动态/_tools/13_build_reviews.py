"""Rebuild 03/04: the high-relevance documents, analysis included.

Each paper gets, under its heading:
  - 收录到研究方向 / 不收录 checkbox pair   (read back by 11_directions.py)
  - 来源（会议简写或 arXiv 编号）、第一作者、通信作者+课题组、关键字、链接
  - 依据全文重写的中文介绍（背景 → 问题 → 做法 → 关键结果）

Papers whose PDF could not be fetched are dropped entirely (user rule).

Usage: python 13_build_reviews.py --date 2026-12-05
"""
import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FILES = [("非常相关", "03-非常相关论文.md", "本周非常相关论文"),
         ("一般相关", "04-一般相关论文.md", "本周一般相关论文")]


def key(t):
    return re.sub(r"[^a-z0-9]+", "", t.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    data = os.path.join(ROOT, "_data", a.date)
    labels = json.load(open(os.path.join(data, "labels.json"), encoding="utf-8"))
    av = json.load(open(os.path.join(data, "availability.json"), encoding="utf-8"))
    have = {o["title"] for o in av if o["pdf"]}
    links = {o["title"]: o["link"] for o in av}

    analysis = {}
    for f in glob.glob(os.path.join(data, "analysis", "batch*.json")):
        for e in json.load(open(f, encoding="utf-8")):
            analysis[key(e["title"])] = e

    split = {}
    for f in glob.glob(os.path.join(data, "split", "out*.json")):
        for e in json.load(open(f, encoding="utf-8")):
            split[key(e["title"])] = e

    for label, fname, title in FILES:
        items = sorted([(t, v) for t, v in labels.items() if v["label"] == label and t in have],
                       key=lambda x: x[0].lower())
        missing = [t for t, _ in items if key(t) not in analysis]
        L = [f"# {title}（{a.date}）", "",
             f"共 {len(items)} 篇。标题下勾「收录到研究方向」，我才会把它写进 `研究方向/<方向>.md`；不勾默认不收录。", ""]
        for t, v in items:
            e = analysis.get(key(t), {})
            L.append(f"### {t}")
            L += ["- [ ] 收录到研究方向", "- [ ] 不收录", ""]
            if e.get("source") or v["venue"]:
                L.append(f"- 来源：{e.get('source') or v['venue']}")
            if e.get("first_author"):
                L.append(f"- 第一作者：{e['first_author']}")
            if e.get("corr_author"):
                L.append(f"- 通信作者：{e['corr_author']}")
            if v["keywords"]:
                L.append(f"- 关键字：{v['keywords']}")
            if links.get(t):
                L.append(f"- 链接：{links[t]}")
            sp = split.get(key(t))
            if sp and not sp.get("single") and sp.get("segments"):
                L.append("")
                for seg in sp["segments"]:
                    L += [f"**{seg['k']}**：{seg['t']}", ""]
            else:
                intro = e.get("intro") or v["intro"]
                if intro:
                    L += ["", intro]
                L.append("")
        open(os.path.join(day, fname), "w", encoding="utf-8").write("\n".join(L))
        print(f"wrote {fname} ({len(items)} papers, analysis missing {len(missing)})")
        for t in missing:
            print("   MISSING ANALYSIS:", t[:70])


if __name__ == "__main__":
    main()
