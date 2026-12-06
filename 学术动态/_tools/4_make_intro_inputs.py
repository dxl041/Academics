#!/usr/bin/env python3
"""Split a week's papers_final.json into subagent batches: _data/<date>/intro_input/*.json"""
import argparse, json, os, re

ROOT = r"D:\Academics\学术动态"


def norm(t):
    return re.sub(r"[^a-z0-9一-鿿]+", "", (t or "").lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--batch", type=int, default=35)
    a = ap.parse_args()
    day = os.path.join(ROOT, "_data", a.date)
    ps = json.load(open(os.path.join(day, "papers_final.json"), encoding="utf-8"))
    enr = json.load(open(os.path.join(day, "enrich.json"), encoding="utf-8")) if os.path.exists(os.path.join(day, "enrich.json")) else {}

    src_path = os.path.join(day, "sources.json")
    srcs = json.load(open(src_path, encoding="utf-8")) if os.path.exists(src_path) else {}

    def text_of(p):
        s = srcs.get(norm(p["title"])) or {}
        if s.get("abstract"):
            body = s["abstract"][:1800]
            if s.get("intro"):
                body += "\n\n[Introduction excerpt] " + s["intro"][:1200]
                return body, "摘要+引言"
            return body, "完整摘要"
        e = enr.get(norm(p["title"])) or {}
        if e.get("abstract"):
            return e["abstract"][:2000], "完整摘要"
        return (p.get("snip") or "")[:600], "摘要片段"

    def build(items):
        out = []
        for i, p in enumerate(items, 1):
            t, kind = text_of(p)
            out.append({"n": i, "title": p["title"], "venue": p.get("vfinal", ""), "kind": kind, "text": t})
        return out

    buckets = {
        "conf": [p for p in ps if p["cat"] == "conf" and not p["noise"]],
        "arxiv": [p for p in ps if p["cat"] == "arxiv"],
        "journal": [p for p in ps if p["cat"] == "journal" and not p["noise"]],
        "other": [p for p in ps if p["cat"] == "other" and not p["noise"]],
    }
    outdir = os.path.join(day, "intro_input")
    os.makedirs(outdir, exist_ok=True)
    for name, items in buckets.items():
        for i in range(0, len(items), a.batch):
            part = items[i:i + a.batch]
            fn = f"{name}_{i // a.batch + 1}.json"
            json.dump(build(part), open(os.path.join(outdir, fn), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(fn, len(part))


if __name__ == "__main__":
    main()
