"""Fetch abstracts for papers that only have a Scholar snippet († blocks), via OpenAlex.

Writes _data/<date>/extra_abstracts.json : {title: {"abstract": str, "source": "openalex"|"arxiv", "doi": str}}
Usage: python 19_extra_abstracts.py --date 2026-12-12
"""
import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "scholar-digest/1.0 (mailto:dxl041@example.com)"}


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def inv_to_text(inv):
    if not inv:
        return ""
    pos = {}
    for w, idxs in inv.items():
        for i in idxs:
            pos[i] = w
    return " ".join(pos[i] for i in sorted(pos))


def openalex_by_doi(doi):
    try:
        d = get(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}")
        return inv_to_text(d.get("abstract_inverted_index")), d.get("title", "")
    except Exception:
        return "", ""


def openalex_by_title(title):
    try:
        q = urllib.parse.quote(title[:180])
        d = get(f"https://api.openalex.org/works?search={q}&per-page=3")
        for w in d.get("results", []):
            if w.get("abstract_inverted_index"):
                return inv_to_text(w["abstract_inverted_index"]), w.get("display_name", "")
    except Exception:
        pass
    return "", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    day = os.path.join(ROOT, a.date)
    papers = {p["title"]: p for p in json.load(open(os.path.join(data, "papers_final.json"), encoding="utf-8"))}

    todo = []
    for f in ("01-会议论文.md", "02-arXiv论文.md"):
        txt = open(os.path.join(day, f), encoding="utf-8").read()
        for b in re.split(r"\n(?=### )", txt)[1:]:
            if b.split("\n")[0].rstrip().endswith("†"):
                todo.append(b.split("\n")[0][4:].strip().rstrip("†").strip())

    if not todo:
        src = json.load(open(os.path.join(data, "sources.json"), encoding="utf-8"))
        norm = lambda x: re.sub(r"[^a-z0-9一-鿿]+", "", (x or "").lower())
        todo = [t for t in papers if not (src.get(norm(t)) or {}).get("abstract")]

    out = {}
    for t in todo:
        p = papers.get(t, {})
        doi = (p.get("doi") or "").strip()
        abs_, src = "", ""
        if doi:
            abs_, src = openalex_by_doi(doi)
            if abs_:
                src = "openalex-doi"
        if not abs_:
            abs_, _ = openalex_by_title(t)
            if abs_:
                src = "openalex-title"
        if abs_:
            out[t] = {"abstract": abs_, "source": src, "doi": doi}
        time.sleep(0.3)

    path = os.path.join(data, "extra_abstracts.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"dagger titles {len(todo)}, abstracts found {len(out)}")
    for t in todo:
        print(("OK  " if t in out else "NONE") + " " + t[:80])


if __name__ == "__main__":
    main()
