"""Topic filter for a week's papers, calibrated against last week's four-tier labels.

Score = sum of weighted term hits over title + keywords + intro.
  >= KEEP_AT   -> keep (in the user's research directions)
  <= DROP_AT   -> drop (完全不相关)
  in between   -> undecided (print for manual review)

Usage: python 16_classify_week.py --date 2026-12-12 [--prev 2026-12-05] [--eval]
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KEEP_STRONG = """llm 服务|llm 推理|llm 训练|大模型服务|kv cache|kv 缓存|前缀缓存|前缀复用|集合通信|all-reduce|all-gather|
all-to-all|reduce-scatter|张量并行|流水并行|专家并行|上下文并行|序列并行|数据并行|moe|专家卸载|混合专家|
rdma|roce|拥塞控制|拥塞|数据中心网络|可编程交换机|p4|网内|in-network|smartnic|dpdk|尾延迟|尾延迟|
prefill|decode|pd 分离|p/d 分离|投机解码|批处理|调度|slo|goodput|智能体负载|agentic|多智能体|多租户|
gpu 调度|光交换|ocs|光电路|分布式训练|检查点|checkpoint|cxl|内存带宽|显存|带宽|重路由|跨数据中心|
集合通讯|通信库|nccl|nvlink|液冷|集群|训练系统|推理系统|服务系统|缓存淘汰|租户隔离|
nsdi|sigcomm|sosp|osdi|atc|asplos|micro|isca|hpca|mlsys|eurosys|fast|sc26|socc|vldb|sigmod"""
KEEP_WEAK = """负载均衡|自动扩缩容|冷启动|无服务器|分层存储|云存储|公平性|可用性|容错|弹性|多路径|
测量|表征|characteriz|benchmark|测试床|testbed|仿真平台"""

DROP = """联邦学习|federated|差分隐私|differential privacy|隐私|privacy|恶意|malware|攻击|attack|入侵|intrusion|
ebpf|bpf|卫星|satellite|leo|6g|5g|o-ran|ran|无线|wireless|蜂窝|量子|quantum|区块链|blockchain|consensus|
机器人|robot|embodied|气象|weather|多视图|multi-view|聚类|clustering|推荐系统|recommend|医学|医疗|生物|
bio|基因组|教育|认知|芯片架构|chiplet|noc|处理器设计|simulator|仿真器|近似算法|approximation algorithm|
理论|theorem|下界|复杂度|形式化|蒸馏|distillation|评测框架|survey|综述|评测|evaluating|characteriz|auto-tuning|自动调优|学习型|learned|
决策树|decision tree|serverless|无服务器|边缘计算|edge computing|quic|视频|media|
编译器|compiler|llvm|bitcode|代码生成|code generation|kernel 生成|
微服务|microservice|可观测性|observability|编码智能体|coding agent|内核验证|验证器|verifier|弹性伸缩|
图神经网络|云原生|cloud-native|基准评测|依赖图|dependency graph|沙箱|sandbox|装箱|bin packing|
性能诊断|数据库|database|oltp|htap|功率|功耗|电源|power|扩散语言模型|扩散模型|diffusion llm|
递归自我改进|self-improvement|硬件文档|视频|异常检测|回滚|rollback|意图驱动|智能体编程|任务分解|
资源定容|垂直扩缩容|影子模拟|服务引擎编译|维度压缩|键值存储|key-value|线性化|复制协议|replication|
车联网|车载|汽车|ecu|内存越界|data race|安全漏洞|模型水印|后门"""


def pat(s):
    out = []
    for x in re.split(r"[|\n]", s):
        x = x.strip()
        if not x:
            continue
        if re.fullmatch(r"[a-z0-9\- ]+", x):
            out.append(r"\b" + re.escape(x) + r"\b")
        else:
            out.append(re.escape(x))
    return [re.compile(p, re.I) for p in out]


KEEP_S, KEEP_W, DROPT = pat(KEEP_STRONG), pat(KEEP_WEAK), pat(DROP)


def _name(p):
    return p.pattern.replace(r"\b", "")


def score(text):
    t = text.lower()
    s, hit = 0.0, []
    for p in KEEP_S:
        if p.search(t):
            s += 2
            hit.append("+" + _name(p))
    for p in KEEP_W:
        if p.search(t):
            s += 1
            hit.append("+" + _name(p))
    for p in DROPT:
        if p.search(t):
            s -= 2
            hit.append("-" + _name(p))
    return s, hit


def blocks(path):
    txt = open(path, encoding="utf-8").read()
    out = []
    for b in re.split(r"\n(?=### )", txt)[1:]:
        title = b.split("\n")[0][4:].strip().rstrip("†").strip()
        kw = next((l.split("：", 1)[1].strip() for l in b.split("\n") if l.startswith("**关键字**")), "")
        intro = ""
        for p in [p.strip() for p in b.split("\n\n") if p.strip()]:
            if len(p) > 80 and not p.startswith(("-", "###", "**")):
                intro = p
                break
        out.append(dict(title=title, keywords=kw, intro=intro, file=os.path.basename(path)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--prev", default="2026-12-05")
    ap.add_argument("--eval", action="store_true")
    ap.add_argument("--keep-at", type=float, default=2)
    ap.add_argument("--drop-at", type=float, default=-2)
    a = ap.parse_args()

    if a.eval:
        lab = json.load(open(os.path.join(ROOT, "_data", a.prev, "labels.json"), encoding="utf-8"))
        ok = tot = 0
        fps, fns = [], []
        for t, v in lab.items():
            if v["label"] not in ("非常相关", "一般相关", "相关性弱", "完全不相关"):
                continue
            s, hit = score(" ".join([t, v.get("keywords", ""), v.get("intro", "")]))
            pred = "keep" if s >= a.keep_at else ("drop" if s <= a.drop_at else "edge")
            truth = "drop" if v["label"] == "完全不相关" else "keep"
            if pred == "edge":
                continue
            tot += 1
            ok += pred == truth
            if pred != truth:
                (fps if pred == "drop" else fns).append((t[:70], s, v["label"]))
        print(f"eval: {ok}/{tot} = {ok / max(tot, 1):.1%} (edge excluded)")
        print("wrong-drop (should keep):")
        for x in fps[:10]:
            print("  ", x)
        print("wrong-keep (should drop):")
        for x in fns[:10]:
            print("  ", x)
        return

    day = os.path.join(ROOT, a.date)
    rows = []
    for f in ("01-会议论文.md", "02-arXiv论文.md"):
        p = os.path.join(day, f)
        if os.path.exists(p):
            for b in blocks(p):
                b["score"], b["hits"] = score(" ".join([b["title"], b["keywords"], b["intro"]]))
                rows.append(b)
    keep = [b for b in rows if b["score"] >= a.keep_at]
    drop = [b for b in rows if b["score"] <= a.drop_at]
    edge = [b for b in rows if a.drop_at < b["score"] < a.keep_at]
    print(f"papers {len(rows)}: keep {len(keep)} / drop {len(drop)} / undecided {len(edge)}")
    print("\n== DROP")
    for b in sorted(drop, key=lambda x: x["score"]):
        print(f"  {b['score']:+.0f} {b['file'][:2]} {b['title'][:75]}")
    print("\n== UNDECIDED")
    for b in sorted(edge, key=lambda x: -x["score"]):
        print(f"  {b['score']:+.0f} {b['file'][:2]} {b['title'][:75]} | {' '.join(b['hits'][:4])}")


if __name__ == "__main__":
    main()
