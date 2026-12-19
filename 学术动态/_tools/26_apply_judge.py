"""Apply LLM-judge verdicts (ensemble with 16 rules) + report agreement with user labels.

Ensemble rule (validated on 2026-12-19 labels: 64% of 完全不相关 caught, 6% false drop):
  drop = judge said drop AND 16-rule score <= 2

Usage:
  python 26_apply_judge.py --date 2026-12-19 [--write-decisions]
"""
import argparse
import glob
import importlib.util
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(t):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", (t or "").lower())


def load16():
    spec = importlib.util.spec_from_file_location("c16", os.path.join(ROOT, "_tools", "16_classify_week.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--score-max", type=float, default=2)
    ap.add_argument("--write-decisions", action="store_true")
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    c16 = load16()

    verdicts = {}
    for f in sorted(glob.glob(os.path.join(data, "judge*_out_*.json"))):
        for e in json.load(open(f, encoding="utf-8")):
            verdicts[norm(e["title"])] = (e.get("verdict", "keep"), e.get("reason", ""))

    lp = os.path.join(data, "labels.json")
    lab = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
    dec = {}
    tp = fp = fn = tn = 0
    for t, v in lab.items():
        j = verdicts.get(norm(t))
        if not j:
            continue
        s, _ = c16.score(" ".join([t, v.get("keywords", ""), v.get("intro", "")]))
        drop = j[0] == "drop" and s <= a.score_max
        irr = v.get("label") == "完全不相关"
        if drop and irr:
            tp += 1
        elif drop:
            fp += 1
        elif irr:
            fn += 1
        else:
            tn += 1
        if drop:
            dec[norm(t)] = (t, j[1])
    if lab:
        print(f"ensemble vs labels: caught {tp}/{tp + fn} 完全不相关 | false-drop {fp}/{fp + tn} "
              f"| precision {tp}/{max(tp + fp, 1)}")
    print("judge said drop:", sum(1 for v in verdicts.values() if v[0] == "drop"),
          "| ensemble drop:", len(dec))

    if a.write_decisions:
        p = os.path.join(data, "filter_decisions.json")
        cur = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        for k, (t, r) in dec.items():
            cur[k] = f"drop:LLM判定不相关（{r}）"
        json.dump(cur, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote decisions", len(cur))


if __name__ == "__main__":
    main()
