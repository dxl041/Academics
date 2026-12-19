"""Apply the two filters to a week and write filtered docs + a summary.

1) relevance: last week's labels (name reuse) + rule score (16_classify_week) + manual decisions
2) venue: conference must appear in the CCF v7 list (manual mapping table below)

Usage: python 17_filter_apply.py --date 2026-12-12 [--dry]
"""
import argparse
import json
import os
import re
import difflib
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("cw", os.path.join(HERE, "16_classify_week.py"))
cw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cw)

# venue pattern -> CCF acronym (all present in the v7 catalogue); None = not listed
CCF = [
    (r"SC26", "SC"), (r"computer\.org/.*?/sc/", "SC"),
    (r"NeurIPS|Annual Conference on Neural", "NeurIPS"),
    (r"SoCC|Symposium on Cloud", "SoCC"),
    (r"Middleware|3801927", "Middleware"),
    (r"SIGMETRICS|Measurement and|3857366|3857364", "SIGMETRICS"),
    (r"SIGOPS|3828523", "SOSP"),
    (r"SIGSAC", "CCS"),
    (r"Service-Oriented|ICSOC", "ICSOC"),
    (r"3767308|International Conference on Information and Knowledge", "CIKM"),
    (r"MICRO|micro26", "MICRO"),
    (r"3856979|3856973|3856975|PACM.*Networking|PACM on Networking", "SIGCOMM"),
    (r"3828161", "SoCC"),
    (r"3801920", "Middleware"),
    (r"3844665|CoNEXT", "CoNEXT"),
    (r"3856347|3856350|3856377|Management of Data", "SIGMOD"),
    (r"3857377", "SIGMETRICS"),
    (r"3860904|3843192|scidar\.kg\.ac\.rs|epstem\.net", None),
    (r"Multidisciplinary", None),
    (r"Future Data and Security", None),
    (r"Asian Internet Engineering", None),
    (r"Intelligent Traffic", None),
    (r"3858062|21st Asian", None),
]



def regroup(text):
    """Recount `## Name（N 篇）` headers, drop empty groups, keep the rest."""
    lines = text.split("\n")
    out = []
    head = []
    i = 0
    while i < len(lines) and not lines[i].startswith("## "):
        head.append(lines[i]); i += 1
    out += head
    while i < len(lines):
        if not lines[i].startswith("## "):
            out.append(lines[i]); i += 1
            continue
        m = re.match(r"##\s+(.*?)（\d+\s*篇）\s*$", lines[i])
        name = m.group(1) if m else lines[i][3:].strip()
        j = i + 1
        while j < len(lines) and not lines[j].startswith("## "):
            j += 1
        body = lines[i + 1:j]
        n = sum(1 for l in body if l.startswith("### "))
        if n:
            out.append(f"## {name}（{n} 篇）")
            out += body
        i = j
    txt = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", txt)

def venue_ok(p):
    blob = " ".join([p.get("vfinal") or "", p.get("venue") or "", p.get("link") or ""])
    for pat, acr in CCF:
        if re.search(pat, blob):
            return acr
    return "UNMAPPED"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--prev", default="2026-12-05")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    day = os.path.join(ROOT, a.date)
    data = os.path.join(ROOT, "_data", a.date)

    prev = json.load(open(os.path.join(ROOT, "_data", a.prev, "labels.json"), encoding="utf-8"))
    pnorm = {cw.__dict__.get("norm", lambda x: x)(t): v for t, v in prev.items()} if False else \
        {re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", t.lower()): v for t, v in prev.items()}
    decisions = json.load(open(os.path.join(data, "filter_decisions.json"), encoding="utf-8"))
    dnorm = {re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", k.lower()): v for k, v in decisions.items() if not k.startswith("_")}

    def decide(k):
        if k in dnorm:
            return dnorm[k]
        hit = difflib.get_close_matches(k, list(dnorm.keys()), n=1, cutoff=0.88)
        return dnorm[hit[0]] if hit else None

    papers = {p["title"]: p for p in json.load(open(os.path.join(data, "papers_final.json"), encoding="utf-8"))}

    report = {"keep": [], "drop": []}
    for fname in ("01-会议论文.md", "02-arXiv论文.md"):
        path = os.path.join(day, fname)
        txt = open(path, encoding="utf-8").read()
        head, *parts = re.split(r"\n(?=### )", txt)
        kept = [head]
        seen = set()
        for b in parts:
            title = b.split("\n")[0][4:].strip().rstrip("†").strip()
            k = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", title.lower())
            s, hits = cw.score(" ".join([title, b]))
            reason = None
            dup = k in seen or any(
                (len(x) >= 25 and len(k) >= 25 and (k.startswith(x) or x.startswith(k)))
                or difflib.SequenceMatcher(None, k, x).ratio() > 0.92 for x in seen)
            if dup:
                reason = "重复条目（与前面同题）"
            seen.add(k)
            dec = decide(k)
            if dec:
                if dec == "drop":
                    reason = "人工裁决：不属于关注方向"
            elif k in pnorm and pnorm[k]["label"] == "完全不相关":
                reason = "上周同题标注为完全不相关"
            elif k in pnorm and pnorm[k]["label"] in ("非常相关", "一般相关", "相关性弱"):
                reason = None        # 上周已判为相关：同题沿用，不再被规则否决
            elif s <= -2:
                reason = "规则判定不相关 (" + " ".join(hits[:3]) + ")"
            if reason is None and fname.startswith("01"):
                acr = venue_ok(papers.get(title, {}))
                if acr is None:
                    reason = "会议未收录于 CCF 第七版目录"
                elif acr == "UNMAPPED":
                    reason = "会议无法确认是否在 CCF 目录内"
            if reason:
                report["drop"].append(dict(file=fname, title=title, score=s, reason=reason, hits=hits))
            else:
                kept.append(b)
                report["keep"].append(dict(file=fname, title=title, score=s))
        kept[0] = re.sub(r"共 \d+ 篇", f"共 {len(kept) - 1} 篇", kept[0], count=1)
        if not a.dry:
            bak = os.path.join(data, "pre_filter")
            os.makedirs(bak, exist_ok=True)
            if not os.path.exists(os.path.join(bak, fname)):
                shutil.copy2(path, bak)
            open(path, "w", encoding="utf-8").write(regroup("\n".join(kept)))

    kc = sum(1 for x in report["keep"] if x["file"].startswith("01"))
    ka = sum(1 for x in report["keep"] if x["file"].startswith("02"))
    print(f"keep: 会议 {kc} / arXiv {ka} = {len(report['keep'])}; drop {len(report['drop'])}")
    for r in report["drop"]:
        print(f"  - {r['file'][:2]} {r['score']:+.0f} {r['title'][:60]} | {r['reason']}")
    if not a.dry:
        json.dump(report, open(os.path.join(data, "filter_report.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
