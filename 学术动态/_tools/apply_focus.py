"""Apply the rewritten intros (focus on 背景/问题/方案, no results) back into the docs.

01/02: replace the intro paragraph (the text between `**关键字**：` and the four-tier checkboxes).
03/04: replace the `**背景**/**问题**/...` segment lines with the new segments.

Usage: python apply_focus.py --date 2026-12-05 [--dry]
"""
import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIER = re.compile(r"^- \[[ x]\] (非常相关|一般相关|相关性弱|完全不相关)\s*$")
SEG = re.compile(r"^\*\*(背景|问题|现有不足|方案|结果)\*\*：")
KEEP = re.compile(r"^-\s*\[[x ]\]\s*(收录到研究方向|不收录)")


def key(t):
    return re.sub(r"[^a-z0-9]+", "", t.lower())


def load(date):
    data = os.path.join(ROOT, "_data", date, "focus")
    plain, segs = {}, {}
    for f in glob.glob(os.path.join(data, "out_*.json")):
        for e in json.load(open(f, encoding="utf-8")):
            if e.get("segments"):
                segs[key(e["title"])] = e["segments"]
            elif e.get("intro"):
                plain[key(e["title"])] = e["intro"]
    return plain, segs


def rewrite_plain(block, text):
    lines = block.split("\n")
    try:
        k = next(i for i, l in enumerate(lines) if l.startswith("**关键字**"))
    except StopIteration:
        return block, False
    start = k + 1
    end = len(lines)
    for i in range(k + 1, len(lines)):
        if TIER.match(lines[i].strip()):
            end = i
            break
    body = [l for l in lines[start:end] if l.strip()]
    if not body:
        return block, False
    new = lines[:start] + ["", text, ""] + lines[end:]
    return "\n".join(new), True


def rewrite_segments(block, segments):
    lines = block.split("\n")
    idx = [i for i, l in enumerate(lines) if SEG.match(l)]
    if not idx:
        return block, False
    new_seg = []
    for s in segments:
        new_seg.append(f"**{s['k']}**：{s['t']}")
        new_seg.append("")
    out = lines[:idx[0]] + new_seg + lines[idx[-1] + 1:]
    return "\n".join(out), True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    plain, segs = load(a.date)
    print(f"focus texts: plain {len(plain)}, segmented {len(segs)}")

    for fname, mode in (("01-会议论文.md", "plain"), ("02-arXiv论文.md", "plain"),
                        ("03-非常相关论文.md", "seg"), ("04-一般相关论文.md", "seg")):
        p = os.path.join(day, fname)
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8").read()
        parts = re.split(r"\n(?=### )", txt)
        hit = miss = 0
        for i, b in enumerate(parts):
            if not b.startswith("### "):
                continue
            title = b.split("\n")[0][4:].strip()
            k = key(title)
            if mode == "plain" and k in plain:
                parts[i], ok = rewrite_plain(b, plain[k])
                hit += ok
                miss += not ok
            elif mode == "seg" and k in segs:
                parts[i], ok = rewrite_segments(b, segs[k])
                hit += ok
                miss += not ok
        if not a.dry:
            open(p, "w", encoding="utf-8").write("\n".join(parts))
        print(f"{fname}: {hit} rewritten, {miss} failed")


if __name__ == "__main__":
    main()
