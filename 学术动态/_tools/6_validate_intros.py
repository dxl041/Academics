#!/usr/bin/env python3
"""Validate a week's intros: counts, lengths, keyword counts, and digits vs source text."""
import argparse, glob, json, os, re

ROOT = r"D:\Academics\学术动态"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, "_data", a.date)
    bad = 0
    for inf in sorted(glob.glob(os.path.join(day, "intro_input", "*.json"))):
        name = os.path.basename(inf)
        res_path = os.path.join(day, "intro_out", name)
        src = json.load(open(inf, encoding="utf-8"))
        if not os.path.exists(res_path):
            print(f"{name}: MISSING OUTPUT ({len(src)} items)"); bad += 1; continue
        res = json.load(open(res_path, encoding="utf-8"))
        by_title = {e["title"]: e for e in res if e.get("title")}
        missing = [s["title"] for s in src if s["title"] not in by_title]
        over = [len(e["intro"]) for e in res if len(e.get("intro", "")) > 500]
        short = [len(e["intro"]) for e in res if len(e.get("intro", "")) < 120]
        badkw = [e["title"] for e in res if not (3 <= len(e.get("keywords", [])) <= 5)]
        badnum = []
        for s in src:
            e = by_title.get(s["title"])
            if not e:
                continue
            text = s.get("text") or ""
            digits = re.sub(r"[^0-9]", "", text)
            for n in set(re.findall(r"\d+(?:\.\d+)?", e.get("intro", ""))):
                if len(n) == 1:
                    continue
                if n not in text and n.replace(".", "") not in digits:
                    badnum.append((n, s["title"][:40]))
        fatal = bool(missing or over or short or badkw) or len(badnum) > 5
        status = "OK" if not fatal else "CHECK"
        print(f"{name}: in={len(src)} out={len(res)} missing={len(missing)} over500={len(over)} short={len(short)} badkw={len(badkw)} digits={len(badnum)} {status}")
        if badnum:
            print("    warn: numbers not found in source (review):", badnum[:5])
        if fatal:
            bad += 1
        for label, arr in (("over", over), ("short", short), ("badkw", badkw[:3])):
            if arr:
                print("   ", label, arr)
    print("FAILURES" if bad else "ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
