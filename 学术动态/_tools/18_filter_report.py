"""Put a 2-3 sentence filtering summary into 00-本周总览.md (no separate report file).

Reads _data/<date>/{filter_report,rank_report,dedupe_vs_history}.json when present.
Usage: python 18_filter_report.py --date 2026-12-19
"""
import argparse
import json
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    day = os.path.join(ROOT, a.date)

    fr = load(os.path.join(data, "filter_report.json"))
    rr = load(os.path.join(data, "rank_report.json"))
    dd = load(os.path.join(data, "dedupe_vs_history.json"))

    parts = []
    if fr:
        c = Counter(re.split(r"[（(]", x["reason"])[0].strip() for x in fr["drop"])
        detail = "、".join(f"{k} {v}" for k, v in c.most_common())
        total = len(fr["keep"]) + len(fr["drop"])
        parts.append(f"方向+会议过滤：{total} 篇留 {len(fr['keep'])} 篇（剔 {len(fr['drop'])}：{detail}）")
    if dd and dd.get("dropped"):
        parts.append(f"跨周去重：剔 {len(dd['dropped'])} 篇（此前周报已出现）")
    if rr and rr.get("drop"):
        parts.append(f"按标注学到的相关性重筛：剔 {len(rr['drop'])} 篇")
    if not parts:
        print("no filter data, nothing written")
        return

    line = "- 过滤：" + "；".join(parts) + f"。被剔明细在 `_data/{a.date}/` 的 json 里。"
    p = os.path.join(day, "00-本周总览.md")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"(?m)^- (过滤|跨周去重|排序)：.*\n?", "", s)
    s = s.replace("- 条目：", line + "\n- 条目：", 1)
    s = re.sub(r"(?m)^- `00-过滤结果\.md`.*\n?", "", s)
    s = re.sub(r"（方向 \+ CCF 过滤：[^）]*）", "", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    open(p, "w", encoding="utf-8").write(s)
    print("updated", p)


if __name__ == "__main__":
    main()
