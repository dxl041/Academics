"""Stage A2b: LLM judge pre-filter for one week's kept docs.

Makes judge_in_N.json batches (title/keywords/intro-260) from <date>/01,02 docs;
after subagents write judge_out_N.json, 26_apply_judge.py turns drops into
_data/<date>/filter_decisions.json entries and 17_filter_apply.py re-applies.

Usage:
  python 25_llm_prefilter.py --date 2026-12-19 [--batch 25]
"""
import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocks(day):
    out = []
    for f in ("01-会议论文.md", "02-arXiv论文.md"):
        path = os.path.join(day, f)
        if not os.path.exists(path):
            continue
        txt = open(path, encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            lines = b.split("\n")
            title = lines[0][4:].strip().rstrip("†").strip()
            kw = next((l.split("：", 1)[1].strip() for l in lines if l.startswith("**关键字**")), "")
            intro = ""
            for p in [p.strip() for p in b.split("\n\n") if p.strip()]:
                if len(p) > 60 and not p.startswith(("-", "###", "**", "##")):
                    intro = p
                    break
            out.append({"title": title, "keywords": kw, "intro": intro[:260], "file": f})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--batch", type=int, default=25)
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    data = os.path.join(ROOT, "_data", a.date)
    items = blocks(day)
    for old in os.listdir(data):
        if re.fullmatch(r"judge_(in|out)_\d+\.json", old):
            os.remove(os.path.join(data, old))
    for i in range(0, len(items), a.batch):
        b = [{"title": x["title"], "keywords": x["keywords"], "intro": x["intro"]}
             for x in items[i:i + a.batch]]
        n = i // a.batch + 1
        json.dump(b, open(os.path.join(data, f"judge_in_{n}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    print(f"{len(items)} papers -> {(len(items) + a.batch - 1) // a.batch} batches")


if __name__ == "__main__":
    main()
