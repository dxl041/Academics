"""Build 05-高相关论文.md: this week's 非常相关 + 一般相关 papers, with intros and links.

Run after the labels are ticked:  python 12_high_relevance.py --date 2026-12-05
"""
import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "_tools", "directions.json"), encoding="utf-8"))

FILES = [("非常相关", "03-非常相关论文.md"), ("一般相关", "04-一般相关论文.md")]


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

    for label, fname in FILES:
        items = [(t, v) for t, v in labels.items() if v["label"] == label]
        items.sort(key=lambda x: x[0].lower())
        head = "本周非常相关论文" if label == "非常相关" else "本周一般相关论文"
        body = [f"# {head}（{a.date}）", ""]
        body += [f"共 {len(items)} 篇，只收你标为「{label}」的条目。",
                 "每篇标题下有一组勾选框：读完后勾「需要深度分析」，我会按学术论文分析流程在主目录 "
                 "建目录并写 running_notes.md；不勾默认不深度分析。", ""]
        for t, v in items:
            d = direction_of(t, v["keywords"], v["intro"])
            body.append(f"### {t}")
            body += ["- [ ] 需要深度分析", "- [ ] 暂不深度分析", ""]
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
        out = os.path.join(day, fname)
        open(out, "w", encoding="utf-8").write("\n".join(body))
        print(f"wrote {fname} ({len(items)} papers)")


if __name__ == "__main__":
    main()
