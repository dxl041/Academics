"""Drop papers already seen in earlier weeks (cross-week dedupe) for one week's docs."""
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

    seen = {}
    for name in sorted(os.listdir(os.path.join(ROOT, "_data"))):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", name) or name >= a.date:
            continue
        pf = os.path.join(ROOT, "_data", name, "papers_final.json")
        if os.path.exists(pf):
            for p in json.load(open(pf, encoding="utf-8")):
                seen[norm(p["title"])] = name

    report = {"dropped": [], "kept": 0}
    kept_counts = {}
    for fname in ("01-会议论文.md", "02-arXiv论文.md"):
        path = os.path.join(day, fname)
        txt = open(path, encoding="utf-8").read()
        head, *blocks = re.split(r"\n(?=### )", txt)
        kept = []
        for b in blocks:
            title = b.split("\n")[0][4:].strip().rstrip("†").strip()
            k = norm(title)
            wk = seen.get(k)
            if not wk and k:
                best = (None, 0.0)
                for kk, wkk in seen.items():
                    if min(len(k), len(kk)) / max(len(k), len(kk)) < 0.7:
                        continue
                    r = difflib.SequenceMatcher(None, k, kk).ratio()
                    if r > best[1]:
                        best = (wkk, r)
                wk = best[0] if best[1] >= 0.70 else None
            if wk:
                report["dropped"].append({"file": fname, "title": title, "seen_in": wk})
            else:
                kept.append(b)
        kept_counts[fname] = len(kept)
        report["kept"] += len(kept)
        head = re.sub(r"共 (\d+) 篇", f"共 {len(kept)} 篇", head, count=1)
        head = re.sub(r"(?m)^## .*\n?", "", head)
        head = re.sub(r"\n{3,}", "\n\n", head)
        open(path, "w", encoding="utf-8").write(head.rstrip("\n") + "\n\n" + "\n".join(kept))

    json.dump(report, open(os.path.join(data, "dedupe_vs_history.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"kept {kept_counts}, dropped {len(report['dropped'])}")
    from collections import Counter
    print(Counter(x["seen_in"] for x in report["dropped"]))

    p = os.path.join(day, "00-本周总览.md")
    s = open(p, encoding="utf-8").read()
    kc = kept_counts.get("01-会议论文.md", 0)
    ka = kept_counts.get("02-arXiv论文.md", 0)
    s = re.sub(r"会议 \d+ · arXiv \d+", f"会议 {kc} · arXiv {ka}", s, count=1)
    if "跨周去重" not in s:
        s = s.replace("- 排序：", f"- 跨周去重：剔除 {len(report['dropped'])} 篇此前周报已整理过的论文（清单见 `00-过滤结果.md`）。\n- 排序：", 1)
    open(p, "w", encoding="utf-8").write(s)


if __name__ == "__main__":
    main()
