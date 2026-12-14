"""Single sanity check per weekly doc: is the whole file internally consistent?

Per file (01/02), one pass:
  - declared total ("共 N 篇") equals the number of `### ` blocks
  - every group header ("## X（n 篇）") matches its block count, no empty group
  - every block has a title, a 关键字 line, a non-empty intro, and one
    four-tier checkbox set (very/general/weak/irrelevant)

Prints one OK/FAIL line per file. Usage: python 7_validate_docs.py --date 2026-12-12
"""
import argparse
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIERS = ("非常相关", "一般相关", "相关性弱", "完全不相关")


def check(path):
    raw = open(path, encoding="utf-8").read()
    blocks = re.split(r"\n(?=### )", raw)[1:]
    problems = []

    m = re.search(r"共\s*(\d+)\s*篇", raw[:400])
    if not m:
        problems.append("表头缺少「共 N 篇」")
    elif int(m.group(1)) != len(blocks):
        problems.append(f"表头写 {m.group(1)} 篇，实际 {len(blocks)} 块")

    for g in re.finditer(r"(?m)^##\s+(.*?)（(\d+)\s*篇）\s*$", raw):
        seg = raw[g.end():]
        nxt = re.search(r"(?m)^## ", seg)
        body = seg[:nxt.start()] if nxt else seg
        real = len(re.findall(r"(?m)^### ", body))
        if real != int(g.group(2)) or real == 0:
            problems.append(f"分组「{g.group(1)}」标 {g.group(2)} 篇，实际 {real} 篇")

    for b in blocks:
        title = b.split("\n")[0][4:].strip()
        if not title:
            problems.append("空标题块")
        if "**关键字**：" not in b:
            problems.append(f"缺关键字: {title[:40]}")
        parts = [p.strip() for p in b.split("\n\n") if p.strip()]
        if not any(len(p) > 100 and not p.startswith(("-", "**", "#")) for p in parts):
            problems.append(f"缺中文介绍: {title[:40]}")
        lines = [l.strip() for l in b.split("\n")]
        for t in TIERS:
            if f"- [ ] {t}" not in lines and f"- [x] {t}" not in lines:
                problems.append(f"勾选框缺「{t}」: {title[:40]}")
    return len(blocks), problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    bad = 0
    for fname in ("01-会议论文.md", "02-arXiv论文.md"):
        p = os.path.join(day, fname)
        if not os.path.exists(p):
            continue
        n, probs = check(p)
        print(f"{fname}: {n} 篇 · {'内容自洽' if not probs else '不一致'}")
        for x in probs[:5]:
            print("   -", x)
        bad += bool(probs)
    print("整体检查：" + ("通过（文件自洽，可 review）" if not bad else "未通过"))


if __name__ == "__main__":
    main()
