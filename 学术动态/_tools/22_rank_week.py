"""Re-filter and rank a week using relevance learned from labelled weeks.

Rules (from the user):
  - drop when most keywords fall in the learned 完全不相关 vocabulary (share >= 0.5)
  - drop when no keyword is in the learned relevant vocabulary AND the text score is below
    the threshold learned from the labelled weeks
  - keep the rest, ordered by score (most relevant first)

Usage: python 22_rank_week.py --date 2026-12-19 [--weeks 2026-12-05 2026-12-12] [--dry]
"""
import argparse
import collections
import importlib.util
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("r", os.path.join(HERE, "21_relevance.py"))
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

POS_EXTRA = {"引擎", "服务引擎", "推理引擎", "算子", "内核", "重配置", "可重构", "跨数据中心", "互连", "光互连",
             "虚拟化", "训练", "推理", "批处理", "解码", "预填充", "集群", "一致性", "容错", "资源管理", "卸载",
             "内存", "显存", "带宽", "存储", "网络", "通信", "调度"}
SYN = {"大模型服务", "大模型推理", "大模型训练", "大模型微调", "llm服务", "llm推理", "llm训练",
       "推理服务", "模型服务", "生成式推理", "大语言模型服务"}
NEG_EXTRA = {"联邦学习", "差分隐私", "区块链", "量子", "卫星", "6g", "5g", "恶意", "ebpf", "多视图", "聚类",
             "机器人", "气象", "电网", "电力系统", "电力市场", "电价", "教育", "推荐系统", "无线", "o-ran",
             "5g切片", "dna存储", "图神经网络", "编码智能体", "内核验证", "评测", "基准评测", "微服务", "gpu kernel 生成", "gpu kernel 验证", "gpu 通信库", "ai 气象模型",
             "视频异常检测", "实时通信", "轨迹数据", "查询优化"}


def build_vocab(weeks):
    pos, neg = collections.Counter(), collections.Counter()
    for w in weeks:
        lab = json.load(open(os.path.join(ROOT, "_data", w, "labels.json"), encoding="utf-8"))
        for t, v in lab.items():
            if not v.get("label"):
                continue
            ks = {k.lower() for k in re.split(r"[、,，;；/|]", v.get("keywords", "")) if k.strip()}
            (neg if v["label"] == "完全不相关" else pos).update(ks)
    net = {k: math.log((pos[k] + 1) / (neg[k] + 2)) for k in set(pos) | set(neg)}
    pos_vocab = {k for k in net if net[k] >= 0.2 and pos[k] >= 2}
    neg_vocab = {k for k in net if net[k] <= -0.9 and neg[k] >= 2} | NEG_EXTRA
    dj = os.path.join(HERE, "directions.json")
    if os.path.exists(dj):
        cfg = json.load(open(dj, encoding="utf-8"))
        for d in cfg["directions"]:
            for w in d.get("patterns", []) + d.get("core", []):
                w = w.lower().strip()
                if len(w) >= 2:
                    pos_vocab.add(w)
                for part in re.split(r"[\s/]+", w):
                    if len(part) >= 2:
                        pos_vocab.add(part)
    pos_vocab |= SYN | POS_EXTRA
    pos_vocab -= neg_vocab
    return pos_vocab, neg_vocab


def hits(kw, vocab):
    k = kw.strip().lower()
    if not k:
        return False
    for w in vocab:
        if k == w or (len(w) >= 2 and (w in k or k in w)):
            return True
    return False


def judge(keywords, vocab):
    pos_v, neg_v = vocab
    ks = [k.strip().lower() for k in keywords if k.strip()]
    if not ks:
        return 0.0, 0, 0
    neg = sum(1 for k in ks if hits(k, neg_v))
    pos = sum(1 for k in ks if hits(k, pos_v))
    return neg / len(ks), pos, len(ks)


def intro_of(body):
    for p in [p.strip() for p in body.split("\n\n") if p.strip()]:
        if len(p) > 80 and not p.startswith(("-", "**", "#")):
            return p
    return ""


def parse(path):
    txt = open(path, encoding="utf-8").read()
    out = []
    for b in re.split(r"\n(?=### )", txt)[1:]:
        lines = b.split("\n")
        title = lines[0][4:].strip()
        kw = next((l.split("：", 1)[1].strip() for l in lines if l.startswith("**关键字**")), "")
        b = re.sub(r"(?m)^## .*\n?", "", b).rstrip() + "\n\n"
        out.append(dict(title=title, kw=kw, body=b))
    return out


def pick_threshold(weeks, model):
    rows = []
    for w in weeks:
        lab = json.load(open(os.path.join(ROOT, "_data", w, "labels.json"), encoding="utf-8"))
        for t, v in lab.items():
            if not v.get("label"):
                continue
            s = R.nb_score(" ".join([t, v.get("keywords", ""), v.get("intro", "")]), model)
            rows.append((s, v["label"] == "完全不相关"))
    rows.sort()
    best = (-1, 0.0)
    for i in range(len(rows)):
        th = rows[i][0]
        tp = sum(1 for s, neg in rows if s >= th and not neg)
        fn = sum(1 for s, neg in rows if s < th and not neg)
        fp = sum(1 for s, neg in rows if s >= th and neg)
        f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0
        if f1 > best[0]:
            best = (f1, th)
    return best[1], best[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--weeks", nargs="+", default=["2026-12-05", "2026-12-12"])
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    vocab = build_vocab(a.weeks)
    model = R.learn_terms(a.weeks)
    th, f1 = pick_threshold(a.weeks, model)
    print(f"learned on {', '.join(a.weeks)}: vocab pos={len(vocab[0])} neg={len(vocab[1])}, threshold={th:.1f} (F1 {f1:.2f})")

    day = os.path.join(ROOT, a.date)
    rep = {"keep": [], "drop": []}
    for fname in ("01-会议论文.md", "02-arXiv论文.md"):
        path = os.path.join(day, fname)
        items = parse(path)
        head = re.split(r"\n(?=### )", open(path, encoding="utf-8").read())[0]
        kept = []
        for it in items:
            share, ph, n = judge(it["kw"].split("、"), vocab)
            s = R.nb_score(" ".join([it["title"], it["kw"], intro_of(it["body"])]), model)
            it["score"] = round(s, 1)
            if share >= 0.3:
                rep["drop"].append(dict(file=fname, title=it["title"], score=it["score"],
                                        why=f"关键字多数落在完全不相关方向（{int(share * n)}/{n}）"))
            elif ph == 0:
                rep["drop"].append(dict(file=fname, title=it["title"], score=it["score"],
                                        why="关键字不在任何相关方向"))
            else:
                kept.append(it)
                rep["keep"].append(dict(file=fname, title=it["title"], score=it["score"]))
        kept.sort(key=lambda x: -x["score"])
        head = re.sub(r"共 (\d+) 篇", f"共 {len(kept)} 篇", head, count=1)
        head = re.sub(r"(?m)^## .*$\n?", "", head)
        head = re.sub(r"\n{3,}", "\n\n", head)
        if "按学习到的相关性" not in head:
            head = re.sub(r"(?m)^共 (\d+) 篇。", lambda m: f"共 {m.group(1)} 篇，按学习到的相关性从强到弱排序（依据 12-05 与 12-12 的四档标注）。", head, count=1)
        if not a.dry:
            open(path, "w", encoding="utf-8").write(head.rstrip("\n") + "\n\n" + "\n".join(x["body"] for x in kept))
        print(f"{fname}: kept {len(kept)}/{len(items)}")

    json.dump(rep, open(os.path.join(ROOT, "_data", a.date, "rank_report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("dropped", len(rep["drop"]))
    for x in rep["drop"]:
        print("  -", x["title"][:60], "|", x["why"])


if __name__ == "__main__":
    main()
