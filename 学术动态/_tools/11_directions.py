"""Maintain one running digest per research direction.

A paper enters 研究方向/ only when the user ticks 「收录到研究方向」 under its heading in
03-非常相关论文.md or 04-一般相关论文.md.  Entries are copied from the 03/04 block
itself (来源 / 第一作者 / 通信作者 / 关键字 / 链接 + 背景/问题/现有不足/方案 segments),
so the direction files carry the same rich metadata as the review docs.
Direction assignment uses keyword scoring on title + keywords + segments; each paper
lands in exactly one direction (the best-scoring one), and a title is recorded only once
(state in 研究方向/_state.json). 00-索引.md is regenerated from state.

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
FIELDS = [("来源", "source"), ("第一作者", "first_author"), ("通信作者", "corr_author"),
          ("关键字", "keywords"), ("链接", "link")]
SEG_LABELS = ("背景", "问题", "现有不足", "方案")


def parse_block(b):
    """Structured entry from a 03/04 '### ' block."""
    lines = b.split("\n")
    e = {"title": lines[0][4:].strip()}
    for k, v in FIELDS:
        line = next((l for l in lines if l.startswith(f"- {k}：")), "")
        if line:
            e[v] = line.split("：", 1)[1].strip()
    e["segments"] = re.findall(r"^\*\*(%s)\*\*：(.+)$" % "|".join(SEG_LABELS), b, re.M)
    return e


def ticked(date):
    """Titles whose 收录 box is ticked -> {tier, entry parsed from the 03/04 block}."""
    picks = {}
    for f in sorted(glob.glob(os.path.join(ROOT, date, "0[34]-*.md"))):
        tier = "非常相关" if "非常相关" in os.path.basename(f) else "一般相关"
        txt = open(f, encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            if any(KEEP.match(l.strip()) for l in b.split("\n")[1:12]):
                e = parse_block(b)
                e["tier"] = tier
                picks[e["title"]] = e
    return picks


def assign(title, e):
    blob = " ".join([title, e.get("keywords", "")] + [t for _, t in e.get("segments", [])]).lower()
    if any(s in blob for s in CFG["stop"]):
        return []
    scored = []
    for d in CFG["directions"]:
        hits = sum(len(re.findall(re.escape(x.lower()), blob)) for x in d["patterns"])
        core = sum(len(re.findall(re.escape(x.lower()), blob)) for x in d.get("core", []))
        if core or hits >= 3:
            scored.append((core * 3 + hits, d["slug"]))
    scored.sort(reverse=True)
    return [scored[0][1]] if scored else []


def render(e, tier):
    """Markdown block for one archived paper (same fields as the 03/04 entry)."""
    L = [f"### {e['title']}"]
    if e.get("source"):
        L.append(f"- 来源：{e['source']}")
    if e.get("first_author"):
        L.append(f"- 第一作者：{e['first_author']}")
    if e.get("corr_author"):
        L.append(f"- 通信作者：{e['corr_author']}")
    L.append(f"- 相关性：{tier}")
    if e.get("keywords"):
        L.append(f"- 关键字：{e['keywords']}")
    if e.get("link"):
        L.append(f"- 链接：{e['link']}")
    for k, t in e.get("segments", []):
        L += ["", f"**{k}**：{t}"]
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    picked = ticked(a.date)
    os.makedirs(OUT, exist_ok=True)
    state_path = os.path.join(OUT, "_state.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}

    by_slug = {d["slug"]: [] for d in CFG["directions"]}
    for title, e in picked.items():
        for s in assign(title, e):
            by_slug[s].append(e)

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
                f"03/04 里勾了「收录到研究方向」的论文，每周追加一节，同一篇只记录一次；"
                f"条目直接拷自 03/04（来源/第一作者/通信作者/关键字/链接 + 分段介绍）。\n")
        if new:
            L = [f"\n## {a.date}（新增 {len(new)} 篇）\n"]
            L += [render(i, i["tier"]) for i in new]
            open(path, "a", encoding="utf-8").write("\n".join(L))
        print(f"{slug}: {len(items)} picked, {len(new)} new")

    L = ["# 研究方向索引", "", "只收录你在每周 03/04 文档里勾选「收录到研究方向」的论文。", "",
         "| 研究方向 | 累计篇数 | 最近更新 |", "|---|---|---|"]
    for d in CFG["directions"]:
        dp = os.path.join(OUT, f"{d['slug']}.md")
        dates = re.findall(r"^## (\d{4}-\d{2}-\d{2})", open(dp, encoding="utf-8").read(), re.M) if os.path.exists(dp) else []
        L.append(f"| [{d['name']}]({d['slug']}.md) | {len(state.get(d['slug'], []))} | {max(dates) if dates else '—'} |")
    L += ["", "## 方向定义", ""]
    for d in CFG["directions"]:
        L.append(f"- **{d['name']}**：{d['desc']}")
    open(os.path.join(OUT, "00-索引.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"index written ({len(picked)} ticked)")


if __name__ == "__main__":
    main()
