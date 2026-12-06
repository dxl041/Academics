"""Maintain one running digest per research direction.

For each paper of a week it decides which direction(s) it belongs to (keyword scoring on
title + keywords + intro), then appends it to 研究方向/<slug>.md inside the week's section,
skipping titles already recorded. 00-索引.md is regenerated from _state.json.

Usage: python 11_directions.py --date 2026-12-05
"""
import argparse
import json
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "研究方向")
CFG = json.load(open(os.path.join(ROOT, "_tools", "directions.json"), encoding="utf-8"))
TIERS = ["非常相关", "一般相关", "相关性弱", "完全不相关"]


def load(date):
    day = os.path.join(ROOT, "_data", date)
    papers = json.load(open(os.path.join(day, "papers_final.json"), encoding="utf-8"))
    labels = json.load(open(os.path.join(day, "labels.json"), encoding="utf-8")) if os.path.exists(
        os.path.join(day, "labels.json")) else {}
    srcs = json.load(open(os.path.join(day, "sources.json"), encoding="utf-8")) if os.path.exists(
        os.path.join(day, "sources.json")) else {}
    return papers, labels, srcs


def lead(text, n=170):
    """First sentences of the intro, cut on a sentence boundary."""
    out = ""
    for sent in re.split(r"(?<=。)", text):
        if len(out) + len(sent) > n:
            break
        out += sent
    return out or text[:n]


def assign(p, lab):
    blob = " ".join([p.get("title", ""), lab.get("keywords", ""), lab.get("intro", "")]).lower()
    if any(s in blob for s in CFG["stop"]):
        return []
    scored = []
    for d in CFG["directions"]:
        hits = sum(len(re.findall(re.escape(x.lower()), blob)) for x in d["patterns"])
        core = sum(len(re.findall(re.escape(x.lower()), blob)) for x in d.get("core", []))
        if core or hits >= 3:
            scored.append((core * 3 + hits, d["slug"]))
    scored.sort(reverse=True)
    return [s for _, s in scored[:2]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    papers, labels, _ = load(a.date)
    os.makedirs(OUT, exist_ok=True)
    state_path = os.path.join(OUT, "_state.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}

    by_slug = {d["slug"]: [] for d in CFG["directions"]}
    for p in papers:
        if p.get("cat") == "journal" or p.get("noise"):
            continue
        title = p["title"]
        lab = labels.get(title, {})
        if lab.get("label") == "完全不相关":
            continue
        slugs = assign(p, lab)
        for s in slugs:
            by_slug[s].append(dict(title=title, venue=p.get("vfinal") or p.get("venue", ""),
                                   link=p.get("link", ""), label=lab.get("label", ""),
                                   keywords=lab.get("keywords", ""), intro=lead(lab.get("intro", ""))))

    order = {t: i for i, t in enumerate(TIERS)}
    week = a.date
    for d in CFG["directions"]:
        slug, items = d["slug"], by_slug[d["slug"]]
        items.sort(key=lambda x: (order.get(x["label"], 9), x["title"]))
        seen = state.setdefault(slug, [])
        new = [i for i in items if i["title"] not in seen]
        state[slug] = seen + [i["title"] for i in new]
        path = os.path.join(OUT, f"{slug}.md")
        if not os.path.exists(path):
            open(path, "w", encoding="utf-8").write(
                f"# {d['name']}\n\n{d['desc']}\n\n> 本文件由 `_tools/11_directions.py` 维护，每周追加一节；"
                f"同一篇论文只记录一次。\n")
        if new:
            L = [f"\n## {week}（新增 {len(new)} 篇）\n"]
            for i in new:
                L.append(f"### {i['title']}")
                if i["venue"]:
                    L.append(f"- 出处：{i['venue']}")
                if i["label"]:
                    L.append(f"- 你的标注：{i['label']}")
                if i["keywords"]:
                    L.append(f"- 关键字：{i['keywords']}")
                if i["link"]:
                    L.append(f"- 链接：{i['link']}")
                if i["intro"]:
                    L.append("")
                    L.append(i["intro"])
                L.append("")
            open(path, "a", encoding="utf-8").write("\n".join(L))
        print(f"{slug}: {len(items)} matched, {len(new)} new")

    # index
    L = ["# 研究方向索引", "", "每个方向一份持续更新的动态列表，按周追加。", "",
         "| 研究方向 | 累计篇数 | 最近一周 |", "|---|---|---|"]
    for d in CFG["directions"]:
        n = len(state.get(d["slug"], []))
        L.append(f"| [{d['name']}]({d['slug']}.md) | {n} | {week} |")
    L += ["", "## 方向定义", ""]
    for d in CFG["directions"]:
        L.append(f"- **{d['name']}**：{d['desc']}")
    open(os.path.join(OUT, "00-索引.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("index written")


if __name__ == "__main__":
    main()
