"""Rebuild D:/Academics/00-深度分析清单.md from the weeks' 03/04 documents.

Rows = papers whose heading is ticked 「需要深度分析」 (or legacy 「收录到研究方向」).
Columns: 收录时间 | 论文标题 | 来源 | 是否已归类
  收录时间 = week folder name (from 03/04)
  论文标题 / 来源 = from the 03/04 entry
  是否已归类 = user's own review verdict on the deep-analysis output (是 = 已 review 深度分析并
               决定归类到某研究方向). Default 否; the script preserves any 是 already written in
             the existing 00-深度分析清单.md, so hand edits survive regeneration.

Usage: python 30_update_depth_list.py [--dry]
"""
import argparse
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), "00-深度分析清单.md")
TICK = re.compile(r"^-\s*\[x\]\s*(需要深度分析|收录到研究方向)", re.I)
YES_ROW = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|(.+?)\|(.+?)\|\s*是\s*\|\s*$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    yes = set()
    if os.path.exists(OUT):
        for line in open(OUT, encoding="utf-8"):
            m = YES_ROW.match(line.rstrip("\n"))
            if m:
                yes.add(m.group(2).strip())

    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "20??-??-??", "0[34]-*.md"))):
        date = os.path.basename(os.path.dirname(f))
        txt = open(f, encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            lines = b.split("\n")
            if not any(TICK.match(l.strip()) for l in lines[1:14]):
                continue
            title = lines[0][4:].strip()
            src = next((l.split("：", 1)[1].strip() for l in lines if l.startswith("- 来源：")), "—")
            rows.append((date, title, src))

    seen, order = set(), []
    for d, t, s in rows:
        if t in seen:
            continue
        seen.add(t)
        order.append((d, t, s))
    rows = order

    L = ["# 深度分析清单", "",
         "> 由 `学术动态/_tools/30_update_depth_list.py` 从各周 03/04 里勾了「需要深度分析」的条目生成。",
         "> 「是否已归类」= 是否已 review 完该论文的深度分析结果并决定归类到某个研究方向（自己改成 是/否，脚本重跑会保留）。", "",
         "| 收录时间 | 论文标题 | 来源 | 是否已归类 |", "|---|---|---|---|"]
    L += [f"| {d} | {t} | {s} | {'是' if t in yes else '否'} |" for d, t, s in rows]
    text = "\n".join(L) + "\n"
    if not a.dry:
        open(OUT, "w", encoding="utf-8").write(text)
    print(f"{len(rows)} rows ({sum(1 for r in rows if r[1] in yes)} 是) -> {OUT}")

    # report ticked papers that have no main-dir folder yet
    main = os.path.dirname(ROOT)
    dirs = [x.lower() for x in os.listdir(main) if os.path.isdir(os.path.join(main, x))]
    miss = [t for _, t, _ in rows
            if not any(t.split(":")[0].split("：")[0].strip().lower() in d for d in dirs)]
    if miss:
        print(f"no main-dir folder yet: {len(miss)}")
        for t in miss:
            print("  -", t[:70])


if __name__ == "__main__":
    main()
