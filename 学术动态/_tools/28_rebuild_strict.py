"""Rebuild 研究方向/ with strict single-direction assignment (one paper -> one direction).

Replays every week's ticked 03/04 entries through 11_directions.assign(), keeping only the
best-scoring direction, then rewrites the five direction pages, _state.json and 00-索引.md.

Usage: python 28_rebuild_strict.py [--dry]
"""
import argparse
import glob
import importlib.util
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "研究方向")


def load11():
    spec = importlib.util.spec_from_file_location("m11", os.path.join(ROOT, "_tools", "11_directions.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    m11 = load11()
    cfg = m11.CFG
    entries = []  # (date, entry, slug)
    for f in sorted(glob.glob(os.path.join(ROOT, "20??-??-??", "0[34]-*.md"))):
        date = os.path.basename(os.path.dirname(f))
        tier = "非常相关" if "非常相关" in os.path.basename(f) else "一般相关"
        txt = open(f, encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            if not any(m11.KEEP.match(l.strip()) for l in b.split("\n")[1:12]):
                continue
            e = m11.parse_block(b)
            e["tier"] = tier
            got = m11.assign(e["title"], e)
            if not got:
                print("  no direction:", e["title"][:60])
                continue
            entries.append((date, e, got[0]))

    # one record per paper: keep the earliest week it was ticked
    seen_titles = set()
    dedup = []
    for dt, e, slug in sorted(entries, key=lambda x: x[0]):
        if e["title"] in seen_titles:
            print("  dedupe:", e["title"][:60], dt)
            continue
        seen_titles.add(e["title"])
        dedup.append((dt, e, slug))
    entries = dedup

    state = {}
    for d in cfg["directions"]:
        slug = d["slug"]
        mine = sorted([x for x in entries if x[2] == slug], key=lambda x: (x[0], m11.TIERS.index(x[1]["tier"]), x[1]["title"]))
        state[slug] = [e["title"] for _, e, _ in mine]
        head = (f"# {d['name']}\n\n{d['desc']}\n\n> 本文件由 `_tools/11_directions.py` 维护：只收你在 "
                f"03/04 里勾了「收录到研究方向」的论文，每篇只归最相关的一个方向，每周追加一节；"
                f"条目直接拷自 03/04（来源/第一作者/通信作者/关键字/链接 + 分段介绍）。\n")
        L = [head]
        dates = sorted({dt for dt, _, _ in mine})
        for dt in dates:
            group = [e for d2, e, _ in mine if d2 == dt]
            L.append(f"## {dt}（新增 {len(group)} 篇）\n")
            L += [m11.render(e, e["tier"]).rstrip("\n") for e in group]
        text = "\n\n".join(x.rstrip("\n") for x in L if x is not None).rstrip("\n") + "\n"
        if not a.dry:
            open(os.path.join(OUT, f"{slug}.md"), "w", encoding="utf-8").write(text)
        print(f"{slug}: {len(mine)}")

    latest = {}
    for dt, e, slug in entries:
        latest[slug] = max(latest.get(slug, ""), dt)
    L = ["# 研究方向索引", "", "只收录你在每周 03/04 文档里勾选「收录到研究方向」的论文；每篇只归最相关的一个方向。", "",
         "| 研究方向 | 累计篇数 | 最近更新 |", "|---|---|---|"]
    for d in cfg["directions"]:
        L.append(f"| [{d['name']}]({d['slug']}.md) | {len(state[d['slug']])} | {latest.get(d['slug'], '—')} |")
    L += ["", "## 方向定义", ""]
    for d in cfg["directions"]:
        L.append(f"- **{d['name']}**：{d['desc']}")
    if not a.dry:
        open(os.path.join(OUT, "00-索引.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
        json.dump(state, open(os.path.join(OUT, "_state.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("state saved", {k: len(v) for k, v in state.items()})


if __name__ == "__main__":
    main()
