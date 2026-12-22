# Decode Token Parallelism (TKNP) — running notes

> 逐段中英对照见 `.pages/译文_中英对照.md`；全文提取在 `.pages/fulltext.txt`。本文件只放要点、精炼与判断。判断凡非原文一律标注【论文明确陈述】或【推论/我的判断】。

---

## 论文基本信息分析

### 论文来源
- **状态**: arXiv 预印本 (arXiv:2611.13293v1 [cs.DC])，2026-11-09 提交，暂未标注投稿会议或期刊；arXiv comment 为 "14 pages, 12 figures"，另有 cs.CL / cs.LG 交叉分类。
- **本地文件**: `DecodeTP.pdf`（14 页，12 图，0 附录）

### 论文标题
**Decode Token Parallelism: Memory-Efficient Distributed Attention Parallelism for Scalable LLM Decoding**

### 作者与单位
| 作者 | 单位 |
|------|------|
| Susav Shrestha | NVIDIA，Santa Clara, CA, USA（footnote 1，通讯作者） |
| Brad Settlemyer | NVIDIA，Santa Clara, CA, USA |
| Narasimha Reddy | Texas A&M University，College Station, TX, USA（footnote 2） |

**课题组**: 通讯作者 Susav Shrestha（sshrestha@nvidia.com），NVIDIA 侧；Narasimha Reddy 为 Texas A&M 教授，与 Shrestha 有多篇前作合作（ESPN ISMM'24、Polar Sparsity 2025、Token-driven GammaTune 2025），形成 NVIDIA + Texas A&M 的合作线。【推论/我的判断】Shrestha 疑为 Reddy 在 TAMU 的学生、现以 NVIDIA 身份发表；论文未明说师徒关系与具体课题组名称。

### 致谢与资助
- **Shepherd**: 无（预印本）
- **致谢/资助**: 全文无 Acknowledgments 段，无资助项目编号、无计算资源致谢、无 AI 使用声明（已全文检索 acknowledg 关键词，零命中）。

### 论文摘要概述
长上下文、高并发 LLM decode 中，KV-cache 容量与 attention 带宽随 decode 池增长，现有并行方案只能二选一：DP 复制权重吃容量，TP 在 KV-head 数封顶且把稠密集合通信推向跨节点，DCP 靠切序列换容量但要跨节点归并部分注意力结果。作者观察到 decode 阶段稠密层可跨 batch 摊薄权重读取、单 NVLink 域内即高效，而注意力开销随每个活跃请求的 KV 线性增长。据此提出 TKNP：单份权重按均衡层块分散到各节点，持块节点用节点内 TP 为全 batch 算投影与 MLP，各节点只对自己请求算注意力。vLLM 实现，最多 64 H100，相对 DCP 最高 1.7×、相对 DP 最高 2.06× 吞吐。

### 四要素提取
1. **研究背景**: 长上下文高并发 decode 需要随池规模增长的 KV 容量与 attention 带宽。
2. **要解决的问题**: 多节点 decode 池如何在同时扩 attention 带宽与 KV 容量的同时，不复制模型权重。
3. **现有方案不足**: DP 复制权重、TP 受 KV-head 封顶并跨节点 all-reduce、DCP 需归并部分结果、PP 不并行层内注意力。
4. **本文解决思路**: 权重按层块均衡分散，稠密操作只在持块节点的 NVLink 域内做，各节点按请求本地算 attention。

### 章节结构
- §1 Introduction
- §2 Background（2.1 Inference Optimizations and Disaggregation；2.2 Parallelism Strategies for Inference）
- §3 Motivation（3.1 Dense computation and attention need different scaling；3.2 Memory efficiency determines feasible concurrency and throughput）
- §4 Token Parallelism（4.1 Architecture and Ownership；4.2 Balanced Weight Placement；4.3 Decode Execution and Communication；4.4 Token Parallel Communication Efficiency；4.5 Dual-Active-Root Microbatching）
- §5 Evaluation（5.1 Experimental Setup；5.2 Performance across Concurrency and Context Length；5.3 Scaling and Microbatching；5.4 Mixed-Length Serving Workloads）
- §6 Limitations and Future Work
- §7 Conclusion
- References（pp. 11–14）

---

## 论文一页版总结

### 基本信息
- **标题**: Decode Token Parallelism: Memory-Efficient Distributed Attention Parallelism for Scalable LLM Decoding
- **会议**: arXiv:2611.13293（预印本，未标注投稿会议）
- **作者**: Susav Shrestha（NVIDIA，通讯）+ Brad Settlemyer（NVIDIA）+ Narasimha Reddy（Texas A&M）

### 一句话标题
NVIDIA 提出 TKNP：权重按层块分散、注意力按请求归属，解耦 decode 池的容量与带宽

### 主要观点
- 稠密层 batch 摊薄权重读取、单 NVLink 域内即高效；attention 随每个活跃请求 KV 增长，两类算子必须用不同并行方式。
- DP 复制权重、TP 受 KV-head 封顶、DCP 要归并部分结果、PP 不并行层内注意力且重复读权重——容量与带宽总在二选一。
- TKNP 用一份均衡分散的权重：持块节点做全 batch 稠密，所有节点按请求算本地注意力，跨节点只传当前 token 激活。
- [洞察] 见 §9。

### AS-IS（背景、问题、现有方案）
- 问题域：prefill-decode 分离后的 decode 池（N 节点 × T GPU，节点内 NVLink、节点间以太网/IB）。
- 三类张力：① 延迟构成（Fig.1：405B/TP8/32K、batch128 时 attention 近单层 70%）；② 并行度上限（Fig.3：TP1→TP8 attention 7.6×，TP8→TP64 零收益；Fig.4：TP64 单次 all-reduce 是 TP8 的 6.5×，MLP 端到端 +55%）；③ 容量（§3.2：TP8 单节点 454 GiB 权重占用、只剩 106 GiB 给 KV；batch128+32K 需 2,016 GiB = 19× 单节点、2.4× 八个 DP 副本）。
- 现有方案 gap：DP 复制权重；TP 超过 KV-head 数后复制 KV 并跨节点 all-reduce；DCP 需 all-gather LSE + reduce-scatter 部分输出；PP 层内不并行 attention，microbatch 使 MLP 调用 4 次 = 3.17× 代价；算子级解耦（Lamina/Hetis/MegaScale-Infer/KernelFlume）让持权重设备不贡献 KV；data-parallel attention（SGLang）复制注意力权重、稠密层必须覆盖整个池。

### TO-BE（方案、效果、不足）
- 方案：单份权重切成连续层块（≈1/N 参数/节点）；每层由持块节点当 active root 用本地 TP 跑 QKV 投影 → scatter 当前 token 激活 → 各节点应用 RoPE、追加 KV、按请求算注意力 → root gather 回输出投影/残差/LN/MLP；层块边界交 hidden+residual。调度按「容量可行 + KV 负载最低」分配请求，归属固定不迁移。可选 dual-active-root：块 b 复制到 b 与 (b+N/2) mod N（2/N 权重），两个 microbatch 交替。
- 效果：completion throughput 相对 DP 最高 2.06×、相对 DCP 最高 1.7×（8 节点需开 microbatch；单拷贝为 1.53×）；KV 容量在 8 节点上约 DP 的 5.0×；4→8 节点扩展效率 90.5%（DCP 1.37×）；microbatch 上限 +11.1%；Nemotron-4 340B 上 1.54×/1.32×；混合长度下各到达率吞吐最高、100 ms/输出 token SLO 下 1 req/s 全达标（DP/DCP <90%）。
- 不足：仅稠密模型、高并发长上下文；小 batch/短上下文通信可能不划算；依赖「节点内 TP 装得下」；只在 H100 + IB 评测（更大 NVLink 域会改变平衡）；无 KV 超单节点容量的请求（列为 future work）；无同实验室最近工作（Helix/KernelFlume）的定量对照。
- 高价值研究点：层块均衡放置与 DCP 的结构性结合（把 dense collective 留在节点内、用序列切分支持超单节点 KV）。

---

## 0. 摘要

TKNP 主张 decode 阶段「稠密层与注意力的扩展规律不同」，因此把「权重放置」与「注意力归属」这两件事拆开：一份模型权重按均衡层块分布在 N 个节点上（每节点约 1/N 参数），某层执行时其持块节点为 active root，在自身 NVLink 域内用节点内 TP 为全 batch 做投影与 MLP；所有节点对自己请求的 KV cache 做注意力（head 在 TP rank 内切分），跨节点只交换当前 token 的投影激活（scatter/gather），稠密 all-reduce 不出节点，注意力也无需归并部分结果。可选 dual-active-root microbatching 再复制一份权重（2/N）以重叠稠密与注意力。在 vLLM 上实现，用 2 个 prefill 节点 + 4/8 个 decode 节点、8×80GB H100、FP8（部分 BF16）；相对 DP 最高 2.06×、相对 DCP 最高 1.7× completion throughput，8 节点 KV 容量约 DP 的 5.0×。

---

## 1. 引言（§1）

- 张力：连续 batching 想加 batch，但千亿参数模型的权重已占满显存，KV cache 装不下更多请求。
- 根因（Fig.1）：decode 单层里 attention 随 batch 增长（batch128/32K 近 70%），MLP/投影基本平坦。
- 现有取舍：DP 复制权重｜TP 在 KV-head 数封顶并把 all-reduce 推到跨节点｜DCP 切序列但要跨节点合并部分注意力｜PP 不复制但把 attention 锁在单 stage、且 microbatch 重复读权重｜MoE 的 data-parallel attention 复制注意力权重｜attention-FFN 解耦让权重池显存闲置。
- 贡献四条：① 注意力归属与权重放置分离；② 均衡权重放置使各节点贡献相近 KV 容量（64 GPU 上相对 DP 5.0×）；③ dual-active-root microbatching（吞吐 +11.1%）；④ 相同 GPU 数下 2.06×（vs DP）/1.7×（vs DCP）。

> 精炼：全文论点的最小形式 = 「稠密算子只需要一个 NVLink 域的算力，注意力才需要全池的带宽」+「所以权重只需一份、且可分散」。

## 2. 背景（§2）

- KV cache 容量 ∝ batch × 序列长 × 层数 × KV-head 数；压缩技术（MQA/GQA）缓解但不消除压力。
- §2.1 服务层优化（迭代级调度、分页 KV、推测解码）都在既有配置内；prefill-decode 分离把两阶段拆成独立池，TKNP 只负责 decode 池内部，prefill 直接按 TKNP 的 head 布局投递初始 KV。
- §2.1 算子级解耦（Lamina 卸载到内存设备、Hetis 异构 GPU、MegaScale-Infer 拆 attention/expert FFN、KernelFlume 扩 attention 节点）：权重与注意力分属不同设备 → 持权重设备不贡献或只贡献更小 KV 预算。
- §2.2 TP 超过 KV-head 数即复制 KV；DCP 依赖更大 TP 组（vLLM 中 DCP 复用 TP 组），TP 跨节点则稠密 collective 出 NVLink。data-parallel attention（SGLang）与 TKNP 的请求级归属最近，但每 rank 复制注意力权重、稠密层必须覆盖全池（Helix 用跨节点 TP，否则退化成 DP）。
- TKNP 的对照量：跨节点流量是「按请求与 head 切的点对点激活」，约 1/(NT) 的跨节点 TP all-reduce 操作数。

## 3. 动机（§3）

- §3.1 三条实测（Llama 3.1 405B / H100）：
  - Fig.3：TP8+32K，batch 1→128 时 MLP 仅 1.24×、attention 22×；TP1→TP8 attention 7.6×（5.38→0.71 ms），TP8→TP64 无收益（KV head 只有 8 个）。
  - Fig.4：batch128，TP64 单次 all-reduce 是 TP8 的 6.5×；本地计算少 8× 但端到端 MLP 延迟 +55% → DCP 因跨节点 TP 继承此成本。
  - PP：batch128 拆四个 batch32 调 MLP 四次，因 MLP 延迟近乎平坦，代价 3.17× 单次；流水线重叠只能掩盖不能消除。
- §3.2 容量（Fig.5）：FP8（部分 BF16）下 TP8 单节点模型占 454 GiB、剩 106 GiB；batch128+32K 需 2,016 GiB = 单节点预算 19×、八个 DP 副本 2.4×。PP/DCP/TKNP 在 8 节点可用 KV ≈ DP 的 5.0×；标准 TP 把容量花在复制的 KV head 上。
- 结论：需要「节点内稠密 TP + 请求维度并行注意力 + 均衡权重放置」三件套。

## 4. Token Parallelism（§4）

- §4.1 归属与角色：层块权重固定在 1 个节点（≈1/N），该块执行时它当 active root，用本地 TP 对全 batch 算 QKV/输出投影与 MLP；每层所有节点都持有自己请求的 KV（head 在 TP rank 内切分）并算完整注意力。能分离是因为「对 KV cache 的注意力无参数」，归属者只需当前 token 的 Q/K/V。
- §4.2 均衡放置：连续层块分给不同节点（端点参数与量化差异都计入均衡预算）；调度器选「容量可行且 KV 负载最低」的节点，归属固定到请求结束（不迁移 KV）；因注意力耗时 ∝ 常驻 KV 长度，KV 负载均衡 ⟹ 注意力负载均衡。
- §4.3 逐层数据流：root QKV 投影（本地 TP）→ scatter → 所有节点 RoPE + 追加 KV + 注意力 → root 按 batch 序 gather → 输出投影/残差/LN/MLP；层块边界交 hidden+residual 给下一个持权重节点。
- §4.4 通信量级（式 1–5）：每次 scatter/gather 在 batch 与 head 两维切分，体积与上下文长度无关；C_ℓ = 2s(Hq+Hkv)dh/T · Σ_{g≠b(ℓ)} Bg。4×TP8、batch128、405B：DCP 每 rank 部分输出 512 KiB vs TKNP 每远程归属者 128 KiB（−75%）；DCP 另需 8 KiB LSE/rank，TKNP 需派 144 KiB QKV/远程归属者。相对稠密 TP all-reduce 的操作数 [B,D]，TKNP gather 为 1/(NT)（128 KiB vs 4 MiB）。论文自陈：N 倍缩小只指单个输出张量，不是总流量。
- §4.5 dual-active-root：块 b 存于 b 与 (b+N/2) mod N（每节点 2/N 权重），两个 microbatch 由两个 root 服务、共享 worker 交替做注意力；请求仍单一归属、KV 不迁移不复制；代价是 KV 容量。

> 精炼：机制层唯一真新增物是「层块均衡放置 + 单 root 做稠密」这条摆放规则；注意力算法本身沿用现有 kernel（FlashAttention-3），跨节点通信退化为与上下文长度无关的当前 token 激活交换。

## 5. 评估（§5）

- 实现：vLLM 上改模型构建/权重加载（稠密参数只在归属节点实例化）、调度器记账归属与 KV 预算、model runner 按归属映射槽位、专用通信组做 scatter/gather 与层块交接、CUDA graph replay 用捕获的归属布局覆盖分布式路径。
- 配置：2 个 prefill 节点（TP8×DP2）固定；decode 4 或 8 节点，8×80GB H100（4th NVLink）+ 8×400 Gb/s IB；FP8（部分 BF16）+ BF16 KV + CUDA graph；PyTorch 2.9.1 / CUDA 12.9 / NCCL 2.27.5 / vLLM 0.19.0 / FA-3 / kernel 5.15.0-88。基线：DP=N×TP8、TP=TP(8N)、DCP=TP8N×DCPN、PP=N stage 各 TP8 且把常驻 batch 切成 ~N 份。计量含接纳等待与 drain；贪心解码下 token 与 DP 一致。
- 负载：RULER 合成固定长度（ISL/OSL 可控，关闭前缀共享）；L-Eval + LongBench v1/v2 混合长度（8,223–126,848 token，均值 32,898；12.5% 请求 >64K 但占 36.1% 输入 token，最长 25% 占 57.2%）；在线服务为泊松到达 + 同步突发。
- §5.2（Fig.8/9/10）：小负载下 DP 赢（无 scatter/gather 开销、batch 小无可并行）；容量吃紧后 DP 把请求推入后续接纳波次。与 DCP 容量对齐，故 8 节点 1.53×（单拷贝）→ 1.7×（microbatch）可归因于执行效率。Nemotron-4 340B（权重小、KV 多）上 1.54× vs DP、1.32× vs DCP。Fig.9 指出 active-request ITL 偏向小常驻 batch 的方案，需看含排队的 mean completion time。
- §5.3（Fig.11）：128 请求/32K，4→8 节点 TKNP 1.81×（90.5% 效率）vs DCP 1.37×；DP 因容量翻倍几乎线性增长。microbatch 上限 +11.1%，前提是「额外权重不卡接纳」。
- §5.4（Fig.12）：混合长度下每个到达率吞吐最高；SLO = 到达→完成延迟 ÷ 输出 token 数（含排队），100 ms 阈值下 1 req/s 时 TKNP 全达标、DP/DCP <90%。

## 6. 局限与未来工作（§6）

- 三条边界：只针对稠密模型的高并发长上下文（小 batch/短上下文通信可能反噬）；依赖节点内 TP 足以承担投影与 MLP；评测绑在 H100+InfiniBand（更大 NVLink 域会改变平衡）。
- 方向：把层块均衡放置用到 DCP（dense collective 留在节点内、支持 KV 超单节点的请求）；结合专家并行压低 MoE 中 data-parallel attention 的权重复制；用自适应调度替代「复制权重」获得重叠。

## 7. 结论（§7）

- 一句话：解耦「注意力扩展」与「权重放置」→ 单份均衡权重 + 节点内稠密 + 请求级注意力 → 内存高效且高吞吐的长上下文 decode（1.7× vs DCP、2.06× vs DP、+11.1% microbatch）。数据上限 64 GPU。

---

## 9. 深度分析（我的判断，非原文）

1. **机制层的真实贡献是「摆放规则」而非算法**：注意力仍用现成 kernel，增量在于把层块权重均衡摊到「同时拥有请求 KV 的节点」上，并让每层只有一个 root 做稠密——于是跨节点通信从 all-reduce/部分结果归并退化为与上下文长度无关的当前 token 激活交换（§4.2/§4.4）。【推论/我的判断】与 SGLang data-parallel attention 的唯一实质差别，是稠密层不必覆盖全池。
2. **最该打折扣的是基线的公平性**：DCP 被迫用 TP8N×DCPN（vLLM 复用 TP 组，§5.1），其稠密 collective 天然跨节点；PP 用 stage 级 microbatch 切分；而 Helix、KernelFlume、Polar Sparsity 等最近工作没有定量对照，只在 §2 口头区隔。且只到 64 GPU、无 KV 超单节点容量的请求、关闭前缀共享、无抢占/迁移场景。
3. **最该追问的失效点是归属固定 + root 接力**：每个 token 要穿全部 N 个节点完成一次逐层 root 交接，任何节点的带宽抖动或长 KV 请求造成的注意力不均都会沿层放大；§4.2 的调度只按 KV 长度（≈注意力耗时）均衡，不按带宽/队列深度均衡，且 §6 承认小 batch 时通信可能吃掉全部收益——可用区间被限定在「高并发、长上下文、大池」。【推论/我的判断】

---

*未生成 `疑问.md`（按约定由用户自建）。*
