"""Pull the current Chinese intros out of the digest docs into rewrite batches.

01/02: intro = the paragraph after the `**关键字**：` line.
03/04: intro = the concatenation of the `**背景**/**问题**/...` lines.

Usage: python prep_focus_inputs.py --date 2026-12-05 [--size 26]
"""
import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocks(path):
    txt = open(path, encoding="utf-8").read()
    return [b for b in re.split(r"\n(?=### )", txt)[1:]]


def intro_of(b):
    lines = b.split("\n")
    seg = [l for l in lines if re.match(r"^\*\*(背景|问题|现有不足|方案|结果)\*\*：", l)]
    if seg:
        return "\n".join(seg)
    for i, l in enumerate(lines):
        if l.startswith("**关键字**"):
            rest = [x.strip() for x in lines[i + 1:] if x.strip()]
            return rest[0] if rest else ""
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--size", type=int, default=26)
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    outdir = os.path.join(ROOT, "_data", a.date, "focus")
    os.makedirs(outdir, exist_ok=True)

    for src, tag in (("01-会议论文.md", "conf"), ("02-arXiv论文.md", "arxiv"),
                     ("03-非常相关论文.md", "high"), ("04-一般相关论文.md", "norm")):
        path = os.path.join(day, src)
        if not os.path.exists(path):
            continue
        items = []
        for b in blocks(path):
            title = b.split("\n")[0][4:].strip()
            intro = intro_of(b)
            kw = next((l.split("：", 1)[1].strip() for l in b.split("\n") if l.startswith("**关键字**")), "")
            items.append({"title": title, "keywords": kw, "intro": intro})
        n = 0
        for i in range(0, len(items), a.size):
            part = items[i:i + a.size]
            n += 1
            fp = os.path.join(outdir, f"in_{tag}{n}.json")
            json.dump(part, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"{os.path.basename(fp)}: {len(part)}")


if __name__ == "__main__":
    main()
