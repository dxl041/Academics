"""One-off migration: rebuild existing 研究方向 entries from the 03/04 blocks.

Older entries were copied from 01/02 (出处/关键字/单段介绍). This rewrites every
'### ' block in 研究方向/*.md using the same field set as 03/04
(来源/第一作者/通信作者/相关性/关键字/链接 + 背景/问题/现有不足/方案).

Usage: python 27_rebuild_directions.py [--dry]
"""
import argparse
import difflib
import glob
import importlib.util
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = os.path.join(ROOT, "研究方向")


def load11():
    spec = importlib.util.spec_from_file_location("m11", os.path.join(ROOT, "_tools", "11_directions.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def source_blocks():
    """title -> (block entry, tier) from every week's 03/04 docs."""
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "20??-??-??", "0[34]-*.md"))):
        tier = "非常相关" if "非常相关" in os.path.basename(f) else "一般相关"
        txt = open(f, encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            title = b.split("\n")[0][4:].strip()
            e = load11().parse_block(b)
            e["tier"] = tier
            out[title] = e
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    m11 = load11()
    src = source_blocks()
    keys = list(src)

    for path in sorted(glob.glob(os.path.join(DIRS, "*.md"))):
        if os.path.basename(path) in ("00-索引.md", "标注待确认.md"):
            continue
        txt = open(path, encoding="utf-8").read()
        parts = re.split(r"\n(?=### )", txt)
        head, blocks = parts[0], parts[1:]
        out = [head.rstrip("\n")]
        for b in blocks:
            title = b.split("\n")[0][4:].strip()
            e = src.get(title)
            if not e:
                hit = difflib.get_close_matches(title, keys, n=1, cutoff=0.9)
                e = src.get(hit[0]) if hit else None
            if not e:
                out.append(b.rstrip("\n"))
                print("  keep as-is:", title[:60])
                continue
            out.append(m11.render(e, e["tier"]).rstrip("\n"))
            print("  rebuilt:", title[:60])
        new = "\n\n".join(out).rstrip("\n") + "\n"
        if not a.dry:
            open(path, "w", encoding="utf-8").write(new)
        print(path, "ok")


if __name__ == "__main__":
    main()
