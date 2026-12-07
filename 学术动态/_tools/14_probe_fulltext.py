"""Probe every 非常/一般 paper's link for a real PDF and cache the result.

Writes _data/<date>/availability.json : [{title,label,link,pdf,size,venue}]
Only a '%PDF-' response counts as available. Requests carry a browser UA *and*
Accept: application/pdf,*/* — a bare UA 403s some public PDFs.

Usage: python 14_probe_fulltext.py --date 2026-12-05
"""
import argparse
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      "Accept": "application/pdf,text/html;q=0.9,*/*;q=0.8",
      "Accept-Language": "en-US,en;q=0.9"}


def probe(url, timeout=40):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.read(5) != b"%PDF-":
                return False, 0
            return True, int(r.headers.get("Content-Length") or 0)
    except Exception:
        return False, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    labels = json.load(open(os.path.join(data, "labels.json"), encoding="utf-8"))
    papers = json.load(open(os.path.join(data, "papers_final.json"), encoding="utf-8"))
    links = {p["title"]: p.get("link", "") for p in papers}

    out = []
    for t, v in labels.items():
        if v["label"] not in ("非常相关", "一般相关"):
            continue
        link = links.get(t, "")
        ok, size = probe(link) if link else (False, 0)
        out.append(dict(title=t, label=v["label"], link=link, pdf=ok, size=size, venue=v["venue"]))

    out.sort(key=lambda o: (o["label"], o["title"].lower()))
    json.dump(out, open(os.path.join(data, "availability.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    full = sum(1 for o in out if o["pdf"])
    try:
        print(f"availability: {full}/{len(out)} full text")
        for o in out:
            print(("PDF " if o["pdf"] else "NO  ") + o["label"] + " | " + o["title"][:70])
    except OSError:          # stdout closed by a pipe (head/tail) on Windows
        pass


if __name__ == "__main__":
    main()
