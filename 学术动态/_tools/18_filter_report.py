"""Render 00-过滤结果.md from _data/<date>/filter_report.json."""
import argparse
import json
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CCF_NOTE = """- SC26 / SC26-W → SC（CCF A；workshop 按主会计）
- SOSP（ACM SIGOPS Annual，DOI 前缀 3828523）→ A
- SIGCOMM（PACM Networking，DOI 3856979）→ A
- SIGMETRICS（PACM Measurement and Analysis，DOI 3857366/3857364）→ A
- MICRO（Proceedings of the 59th ...）→ A
- NeurIPS → A
- CCS（SIGSAC）→ A
- SoCC → B ｜ Middleware（DOI 3801927）→ B ｜ ICSOC → B ｜ CIKM（DOI 3767308）→ B"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    day = os.path.join(ROOT, a.date)
    r = json.load(open(os.path.join(data, "filter_report.json"), encoding="utf-8"))

    keep = r["keep"]
    drop = r["drop"]
    kc = sum(1 for x in keep if x["file"].startswith("01"))
    ka = sum(1 for x in keep if x["file"].startswith("02"))
    N = len(keep) + len(drop)
    c = Counter(re.split(r"[（(]", x["reason"])[0] for x in drop)

    L = [f"# 2026-12-12 周报过滤结果", "",
         f"本周去重 {N} 篇，过滤后保留 **{len(keep)} 篇**（会议 {kc} · arXiv {ka}），过滤 {len(drop)} 篇。", "",
         "## 过滤规则", "",
         "1. **方向相关性**：先沿用你上周对同题论文的四档标注（完全不相关→剔除）；其余按关键词规则打分，",
         "   命中方向词（LLM 服务、KV 缓存、集合通信、并行、RDMA、拥塞控制、数据中心网络、MoE、智能体负载等）加分，",
         "   命中外围词（联邦学习、隐私、恶意软件、eBPF、卫星/6G、量子、区块链、机器人、聚类、编译器、评测类等）减分；",
         "   边界条目逐条人工裁决。",
         "2. **会议质量**：会议论文需在《CCF 第七版推荐目录》内，不在目录里的整篇剔除（arXiv 不适用）。", "",
         "## 过滤原因分布", ""]
    for k, v in c.most_common():
        L.append(f"- {k}：{v} 篇")
    L += ["", "## 会议认定（CCF 第七版）", "", CCF_NOTE, "",
          "## 被过滤的论文", "",
          "| 文件 | 分数 | 标题 | 原因 |", "|---|---|---|---|"]
    for x in sorted(drop, key=lambda y: (y["file"], y["score"])):
        L.append(f"| {x['file'][:2]} | {x['score']:+.0f} | {x['title'][:80]} | {x['reason']} |")

    L += ["", "## 保留清单", "", f"### 会议（{kc} 篇）", ""]
    for x in keep:
        if x["file"].startswith("01"):
            L.append(f"- {x['title']}")
    L += ["", f"### arXiv（{ka} 篇）", ""]
    for x in keep:
        if x["file"].startswith("02"):
            L.append(f"- {x['title']}")
    L += ["", "> 过滤前的原文备份在 `_data/2026-12-12/pre_filter/`；如需恢复某一篇，告诉我标题即可。", ""]

    out = os.path.join(day, "00-过滤结果.md")
    open(out, "w", encoding="utf-8").write("\n".join(L))

    # refresh the counts line in 00-本周总览.md
    p = os.path.join(day, "00-本周总览.md")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"会议 \d+ · arXiv \d+", f"会议 {kc} · arXiv {ka}", s, count=1)
    if "00-过滤结果.md" not in s:
        s = s.replace("## 文件索引\n", "## 文件索引\n\n- `00-过滤结果.md` — 本周过滤规则、被剔除的论文与原因\n")
    open(p, "w", encoding="utf-8").write(s)
    print("wrote", out)


if __name__ == "__main__":
    main()
