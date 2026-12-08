"""Maintain one running digest per research direction.

A paper enters 研究方向/ only when the user ticks 「收录到研究方向」 under its heading in
03-非常相关论文.md or 04-一般相关论文.md.  Direction assignment uses keyword scoring on
title + keywords + intro; each paper may land in at most two directions, and a title is
recorded only once (state in 研究方向/_state.json). 00-索引.md is regenerated from state.

Usage: python 11_directions.py --date 2026-12-05
"""
import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "研究方向")
CFG = json.load(open(os.path.join(ROOT, "_tools", "directions.json"), encoding="utf-8"))
TIERS = ["非常相关", "一般相关"]
KEEP = re.compile(r"^-\s*\[x\]\s*收录到研究方向", re.I)


def load(date):
    day = os.path.join(ROOT, "_data", date)
    papers = json.load(open(os.path.join(day, "papers_final.json"), encoding="utf-8"))
    labels = json.load(open(os.path.join(day, "labels.json"), encoding="utf-8")) if os.path.exists(
        os.path.join(day, "labels.json")) else {}
    return papers, labels


def ticked(date):
    """Titles whose 收录 box is ticked, mapped to the tier of the file they came from."""
    picks = {}
    for f in sorted(glob.glob(os.path.join(ROOT, date, "0[34]-*.md"))):
        tier = "非常相关" if "非常相关" in os.path.basename(f) else "一般相关"
        txt = open(f, encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            head = b.split("\n")[0][4:].strip()
            if any(KEEP.match(l.strip()) for l in b.split("\n")[1:12]):
                picks[head] = tier
    return picks


def lead(text, n=900):
    out = ""
    for sent in re.split(r"(?<=。)", text):
        if len(out) + len(sent) > n:
            break
        out += sent
    return out or text[:n]


def assign(title, lab):
    blob = " ".join([title, lab.get("keywords", ""), lab.get("intro", "")]).lower()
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
    papers, labels = load(a.date)
    meta = {p["title"]: p for p in papers}
    picked = ticked(a.date)
    os.makedirs(OUT, exist_ok=True)
    state_path = os.path.join(OUT, "_state.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}

    by_slug = {d["slug"]: [] for d in CFG["directions"]}
    for title, tier in picked.items():
        lab = labels.get(title, {})
        p = meta.get(title, {})
        for s in assign(title, lab):
            by_slug[s].append(dict(title=title, tier=tier,
                                   venue=p.get("vfinal") or p.get("venue", ""),
                                   link=p.get("link", ""),
                                   keywords=lab.get("keywords", ""),
                                   intro=lead(lab.get("intro", ""))))

    for d in CFG["directions"]:
        slug, items = d["slug"], by_slug[d["slug"]]
        items.sort(key=lambda x: (TIERS.index(x["tier"]), x["title"]))
        seen = state.setdefault(slug, [])
        new = [i for i in items if i["title"] not in seen]
        state[slug] = seen + [i["title"] for i in new]
        path = os.path.join(OUT, f"{slug}.md")
        if not os.path.exists(path):
            open(path, "w", encoding="utf-8").write(
                f"# {d['name']}\n\n{d['desc']}\n\n> 本文件由 `_tools/11_directions.py` 维护：只收你在 "
                f"03/04 里勾了「收录到研究方向」的论文，每周追加一节，同一篇只记录一次。\n")
        if new:
            L = [f"\n## {a.date}（新增 {len(new)} 篇）\n"]
            for i in new:
                L.append(f"### {i['title']}")
                if i["venue"]:
                    L.append(f"- 出处：{i['venue']}")
                if i["tier"]:
                    L.append(f"- 相关性：{i['tier']}")
                if i["keywords"]:
                    L.append(f"- 关键字：{i['keywords']}")
                if i["link"]:
                    L.append(f"- 链接：{i['link']}")
                if i["intro"]:
                    L.append("")
                    L.append(i["intro"])
                L.append("")
            open(path, "a", encoding="utf-8").write("\n".join(L))
        print(f"{slug}: {len(items)} picked, {len(new)} new")

    L = ["# 研究方向索引", "", "只收录你在每周 03/04 文档里勾选「收录到研究方向」的论文。", "",
         "| 研究方向 | 累计篇数 | 最近更新 |", "|---|---|---|"]
    for d in CFG["directions"]:
        L.append(f"| [{d['name']}]({d['slug']}.md) | {len(state.get(d['slug'], []))} | {a.date} |")
    L += ["", "## 方向定义", ""]
    for d in CFG["directions"]:
        L.append(f"- **{d['name']}**：{d['desc']}")
    open(os.path.join(OUT, "00-索引.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"index written ({len(picked)} ticked)")


if __name__ == "__main__":
    main()
