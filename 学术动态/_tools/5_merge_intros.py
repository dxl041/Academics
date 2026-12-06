#!/usr/bin/env python3
"""Merge keywords+intros from _data/<date>/intro_out/*.json into the week's 00-04 docs.

Not idempotent: always regenerate the docs (weekly.py) right before running this.
"""
import argparse, glob, json, os, re

ROOT = r"D:\Academics\学术动态"

NOTES = {
    "01-会议论文.md": "每篇给出关键字与简介（≤500 字，依据 abstract / introduction 整理）。标题带 † 的条目未能取到完整摘要，简介依据 Google Scholar 推送里的摘要片段撰写。",
    "02-arXiv论文.md": "每篇给出关键字与简介（≤500 字，依据 arXiv 摘要整理）。",
    "03-期刊论文.md": "每篇给出关键字与简介（≤500 字）。标题带 † 的条目出版方未公开摘要，简介依据摘要片段撰写，相对简略。",
    "04-其他与疑似误报.md": "第一篇目给出关键字与简介；疑似误报条目只列标题与出处。",
}


def norm(t):
    return re.sub(r"[^a-z0-9一-鿿]+", "", (t or "").lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, "_data", a.date)
    out = os.path.join(ROOT, a.date)
    enr = json.load(open(os.path.join(day, "enrich.json"), encoding="utf-8"))
    full = {k for k, v in enr.items() if v.get("abstract")}

    intros = {}
    for f in sorted(glob.glob(os.path.join(day, "intro_out", "*.json"))):
        try:
            for e in json.load(open(f, encoding="utf-8")):
                if e.get("title") and e.get("intro"):
                    kw = e.get("keywords")
                    if isinstance(kw, str):
                        e["keywords"] = [x.strip() for x in re.split(r"[、,，;；/|]", kw) if x.strip()]
                    intros[e["title"].strip()] = e
        except Exception as exc:
            print("skip", f, exc)
    print("intros:", len(intros))

    for fname, note in NOTES.items():
        path = os.path.join(out, fname)
        if not os.path.exists(path):
            print("missing doc", fname)
            continue
        lines = open(path, encoding="utf-8").read().split("\n")
        res, i, inj, miss, part = [], 0, 0, [], 0
        while i < len(lines):
            line = lines[i]
            if line.startswith("共 ") and i < 6:
                res.append(line); res.append(""); res.append(note)
                i += 1
                continue
            if line.startswith("### "):
                title = line[4:].strip().rstrip("†").strip()
                is_full = norm(title) in full
                res.append(("### " + title) if is_full else ("### " + title + " †"))
                if not is_full:
                    part += 1
                i += 1
                while i < len(lines) and lines[i].strip() != "":
                    res.append(lines[i]); i += 1
                e = intros.get(title)
                if e:
                    res += ["", "**关键字**：" + "、".join(e["keywords"]), "", e["intro"].strip()]
                    inj += 1
                else:
                    miss.append(title)
                continue
            res.append(line)
            i += 1
        open(path, "w", encoding="utf-8").write("\n".join(res))
        print(f"{fname}: injected {inj}, missing {len(miss)}, partial {part}")
        for m in miss[:5]:
            print("   MISS:", m[:80])


if __name__ == "__main__":
    main()
