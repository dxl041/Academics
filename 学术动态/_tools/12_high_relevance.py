"""Build 05-高相关论文.md: this week's 非常相关 + 一般相关 papers, with intros and links.

Run after the labels are ticked:  python 12_high_relevance.py --date 2026-12-05
"""
import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "_tools", "directions.json"), encoding="utf-8"))


def direction_of(title, keywords, intro):
    blob = " ".join([title, keywords, intro]).lower()
    if any(s in blob for s in CFG["stop"]):
        return ""
    best, score = "", 0
    for d in CFG["directions"]:
        n = sum(len(re.findall(re.escape(x.lower()), blob)) for x in d.get("core", [])) * 3
        n += sum(len(re.findall(re.escape(x.lower()), blob)) for x in d["patterns"])
        if n > score:
            best, score = d["name"], n
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    labels = json.load(open(os.path.join(ROOT, "_data", a.date, "labels.json"), encoding="utf-8"))
    links = {}
    papers = json.load(open(os.path.join(ROOT, "_data", a.date, "papers_final.json"), encoding="utf-8"))
    for p in papers:
        links[p["title"]] = p.get("link", "")

    tiers = [("非常相关", "非常相关"), ("一般相关", "一般相关")]
    body = [f"# 本周高相关论文（{a.date}）", "",
            "只收你标为「非常相关」和「一般相关」的条目，按档位排列；每篇保留出处、关键字、中文介绍与链接。"
            "「相关性弱」「完全不相关」不在本文件内。", ""]
    total = 0
    for label, _ in tiers:
        items = [(t, v) for t, v in labels.items() if v["label"] == label]
        items.sort(key=lambda x: x[0].lower())
        body += [f"## {label}（{len(items)} 篇）", ""]
        total += len(items)
        for t, v in items:
            d = direction_of(t, v["keywords"], v["intro"])
            body.append(f"### {t}")
            if v["venue"]:
                body.append(f"- 出处：{v['venue']}")
            if d:
                body.append(f"- 研究方向：{d}")
            if v["keywords"]:
                body.append(f"- 关键字：{v['keywords']}")
            if links.get(t):
                body.append(f"- 链接：{links[t]}")
            if v["intro"]:
                body += ["", v["intro"]]
            body.append("")
    body.insert(2, f"共 {total} 篇。")
    out = os.path.join(day, "03-高相关论文.md")
    open(out, "w", encoding="utf-8").write("\n".join(body))
    print(f"wrote {out} ({total} papers)")


if __name__ == "__main__":
    main()
