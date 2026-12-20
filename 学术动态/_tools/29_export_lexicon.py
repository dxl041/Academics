"""Export the learned relevance lexicon to 学术动态/相关性词典.md (for weekly reference).

Learns from every _data/<week>/labels.json: which keywords / title terms the user marks
相关 (非常/一般/弱) vs 完全不相关, and merges with the 5 directions in directions.json.
Run after collecting labels:  python 29_export_lexicon.py
"""
import collections
import glob
import json
import os
import re
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "相关性词典.md")


def kws(v):
    return [x.strip() for x in re.split(r"[、,，;；/|]", v.get("keywords", "")) if x.strip()]


def main():
    weeks = []
    rel = collections.Counter()
    irr = collections.Counter()
    tiers = collections.defaultdict(collections.Counter)
    per_week = []
    for w in sorted(glob.glob(os.path.join(ROOT, "_data", "20??-??-??", "labels.json"))):
        d = os.path.basename(os.path.dirname(w))
        lab = json.load(open(w, encoding="utf-8"))
        c = collections.Counter()
        for t, v in lab.items():
            lbl = v.get("label")
            if lbl not in ("非常相关", "一般相关", "相关性弱", "完全不相关"):
                continue
            c[lbl] += 1
            for k in set(kws(v)):
                (irr if lbl == "完全不相关" else rel)[k] += 1
                tiers[k][lbl] += 1
        per_week.append((d, c))
        weeks.append(d)

    cfg = json.load(open(os.path.join(ROOT, "_tools", "directions.json"), encoding="utf-8"))
    L = ["# 相关性词典（从每周标注学习）", "",
         f"- 更新时间：{date.today().isoformat()}；依据周：{'、'.join(weeks) or '无'}",
         "- 用途：每周整理学术动态时的参考口径（过滤 + 排序）。数据来自你在 01/02 里勾的四档标注。",
         "- 维护：每周收完标注后跑 `python _tools/29_export_lexicon.py` 重生成；词表变动时同步 `_tools/16_classify_week.py` 的 KEEP/DROP。", "",
         "## 标注统计", "", "| 周 | 非常相关 | 一般相关 | 相关性弱 | 完全不相关 |", "|---|---|---|---|---|"]
    for d, c in per_week:
        L.append(f"| {d} | {c['非常相关']} | {c['一般相关']} | {c['相关性弱']} | {c['完全不相关']} |")

    L += ["", "## 五个研究方向（核心词）", ""]
    for d in cfg["directions"]:
        core = "、".join(d.get("core", [])[:12]) or "—"
        L += [f"### {d['name']}（`{d['slug']}`）", f"- 定义：{d['desc']}", f"- 核心词：{core}", ""]

    L += ["## 正向关键词（出现在相关论文里的关键字）", "",
          "| 关键词 | 相关次数 | 非常 | 一般 | 弱 | 完全不相关 |", "|---|---|---|---|---|---|"]
    for k, n in rel.most_common(120):
        if n < 2 and irr[k] == 0:
            continue
        tt = tiers[k]
        L.append(f"| {k} | {n} | {tt['非常相关']} | {tt['一般相关']} | {tt['相关性弱']} | {tt['完全不相关']} |")

    L += ["", "## 负向关键词（完全不相关方向）", "",
          "| 关键词 | 完全不相关次数 | 相关次数 |", "|---|---|---|"]
    for k, n in irr.most_common():
        if n >= 2:
            L.append(f"| {k} | {n} | {rel[k]} |")

    L += ["", "## 明确剔除的八类主题（写进 LLM 预筛 rubric）", "",
          "1. 算法/模型层：量化、KV 压缩算法、扩散语言模型、模型结构、强化学习训练、微调算法",
          "2. 训练框架/编译器：训练可观测性与诊断、并行网格折叠、服务引擎编译器",
          "3. 平台运维：K8s 多智能体平台、沙箱/装箱调度、微服务过载、功耗/电源、可观测性",
          "4. 存储/数据库/键值存储",
          "5. 评测/基准",
          "6. 编码智能体/硬件文档",
          "7. 无线/6G/边缘协同",
          "8. 视频视觉/安全隐私/联邦学习/eBPF",
          "",
          "## 每周怎么用", "",
          "- 过滤（阶段 A2）：`16_classify_week.py --date <d> --drop-at -1`（词表规则）→ `25_llm_prefilter.py` 出批次 → 子代理按上面 5 方向 + 8 类 rubric 判 keep/drop → `26_apply_judge.py`（集成：judge=drop 且规则分 ≤2 才剔）→ `17_filter_apply.py` 重放。",
          "- 排序（阶段 A3）：`21_relevance.py --learn <已标注周...>` 写 `_tools/relevance_lexicon.json` → `22_rank_week.py --date <d>` 按学到的相关性从强到弱排。",
          "- 词表边界说明：用户尺度会跨周漂移（同一关键词在不同周可能标「弱」或「完全不相关」），所以规则只用来打分和排序，「弱 vs 完全不相关」交给语义预筛 + 人工 review。",
          ""]
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("wrote", OUT, "rel", len(rel), "irr", len(irr))


if __name__ == "__main__":
    main()
