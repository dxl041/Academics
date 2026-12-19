"""Replace intros of † blocks with rewrites based on full abstracts, and drop the † marker.

Reads _data/<date>/intro_out2.json ; updates 01/02 in place, keeping checkboxes.
Usage: python 20_merge_extra.py --date 2026-12-12
"""
import argparse
import difflib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(t):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", (t or "").lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    day = os.path.join(ROOT, a.date)
    items = json.load(open(os.path.join(data, "intro_out2.json"), encoding="utf-8"))
    idx = {norm(e["title"]): e for e in items}

    for fname in ("01-会议论文.md", "02-arXiv论文.md"):
        path = os.path.join(day, fname)
        txt = open(path, encoding="utf-8").read()
        parts = re.split(r"\n(?=### )", txt)
        hit = 0
        for i, b in enumerate(parts):
            if not b.startswith("### "):
                continue
            head = b.split("\n")[0]
            title = head[4:].strip().rstrip("†").strip()
            k = norm(title)
            e = idx.get(k)
            if not e:
                c = difflib.get_close_matches(k, list(idx.keys()), n=1, cutoff=0.9)
                e = idx[c[0]] if c else None
            if not e:
                continue
            lines = b.split("\n")
            lines[0] = "### " + title
            if "**关键字**" not in b:
                continue
            out, j = [], 0
            while j < len(lines):
                if lines[j].startswith("**关键字**："):
                    out.append("**关键字**：" + "、".join(e["keywords"]))
                    j += 1
                    # skip blank + old intro paragraph
                    while j < len(lines) and not lines[j].strip():
                        j += 1
                    while j < len(lines) and lines[j].strip():
                        j += 1
                    out += ["", e["intro"].strip(), ""]
                    continue
                out.append(lines[j])
                j += 1
            parts[i] = "\n".join(out)
            hit += 1
        open(path, "w", encoding="utf-8").write("\n".join(parts))
        print(f"{fname}: replaced {hit}")


if __name__ == "__main__":
    main()
