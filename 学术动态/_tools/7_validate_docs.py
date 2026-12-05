#!/usr/bin/env python3
"""Doc-level check: every ### block has keywords + intro, lengths sane, numbers traceable to source text."""
import argparse, json, os, re

ROOT = r"D:\Academics\学术动态"


def norm(t):
    return re.sub(r"[^a-z0-9一-鿿]+", "", (t or "").lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    day = os.path.join(ROOT, "_data", a.date)
    out = os.path.join(ROOT, a.date)
    ps = json.load(open(os.path.join(day, "papers_final.json"), encoding="utf-8"))
    enr = json.load(open(os.path.join(day, "enrich.json"), encoding="utf-8"))
    src = {}
    for p in ps:
        e = enr.get(norm(p["title"])) or {}
        src[p["title"]] = (e.get("abstract") or p.get("snip") or "")

    total = bad = 0
    warned = 0
    for fname in sorted(os.listdir(out)):
        if not fname.endswith(".md") or fname.startswith("00"):
            continue
        blocks = re.split(r"\n(?=### )", open(os.path.join(out, fname), encoding="utf-8").read())[1:]
        kw = para = 0
        lens, over, short, digs = [], [], [], []
        for b in blocks:
            total += 1
            title = b.split("\n")[0][4:].strip().rstrip("†").strip()
            parts = b.split("\n\n")
            idx = [i for i, x in enumerate(parts) if x.startswith("**关键字**")]
            if idx:
                kw += 1
                kws = parts[idx[0]][len("**关键字**："):]
                if not (1 <= len([x for x in re.split(r"[、,，]", kws) if x.strip()]) <= 6):
                    bad += 1
                    print(f"  {fname}: keyword count odd -> {title[:50]}")
                if idx[0] + 1 < len(parts):
                    para += 1
                    intro = parts[idx[0] + 1].strip()
                    lens.append(len(intro))
                    if len(intro) > 500:
                        over.append((len(intro), title[:40]))
                    if len(intro) < 120:
                        short.append((len(intro), title[:40]))
                    text = src.get(title, "")
                    digits = re.sub(r"[^0-9]", "", text)
                    for n in set(re.findall(r"\d+(?:\.\d+)?", intro)):
                        if len(n) < 2:
                            continue
                        if n not in text and n.replace(".", "") not in digits:
                            digs.append((n, title[:30]))
        st = "OK"
        if len(blocks) != kw or len(blocks) != para or over or short:
            st = "FAIL"
            bad += 1
        print(f"{fname}: blocks={len(blocks)} kw={kw} intro={para} len[{min(lens) if lens else 0}-{max(lens) if lens else 0}] "
              f"over500={len(over)} short={len(short)} digit-warn={len(digs)} {st}")
        if over or short:
            print("   ", over[:3], short[:3])
        if digs:
            warned += len(digs)
    print(f"TOTAL blocks={total} {'FAILURES' if bad else 'ALL CHECKS PASSED'} (digit warnings: {warned})")


if __name__ == "__main__":
    main()
