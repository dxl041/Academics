# UnifiedSparse（文件/项目名 UnifiedKV）— 精读笔记

> 论文：*UnifiedSparse: Cross-Phase KV Pooling for Disaggregated Sparse LLM Serving*，arXiv:2612.15197v2 [cs.DC]，2026-12-14。
> 逐章中英对照见 `.pages/译文_中英对照.md`；全文与逐页文本见 `.pages/fulltext.txt`、`.pages/page_NN.txt`（15 页）。
> 口径：`【论文明确陈述】`= 原文/图表可读出；`【推论/我的判断】`= 我的机制推理。

---

## 论文一页版总结

### 基本信息
- **标题**：UnifiedSparse: Cross-Phase KV Pooling for Disaggregated Sparse LLM Serving（PDF 内标题为 UnifiedSparse，目录与 PDF 文件名为 UnifiedKV）
- **来源**：arXiv 预印本 (arXiv:2612.15197v2)，暂未标注投稿会议
- **作者**：Jiazhi Mi、Jian Lin、Jiawei You、Haodong Wang、Qianli Liu、Yangjia Hu、Song Guo（通讯）@ HKUST；Zicong Hong @ EPFL；Ye Yang @ Universiti Sains Malaysia；Yi Xiong @ USTC；Bochao Wang @ Tencent
- **一句话**：把 prefill GPU 闲置的 HBM 当作 decode 的"第二 HBM 层"，用节点内 NVLink 取回冷 KV，在计算仍 PD 分离的前提下扩大 decode 并发。

### 一句话标题
- **UnifiedSparse：HKUST 用 prefill 闲置 HBM 池化解码 KV 容量**

### 主要观点
- 稀疏注意力只减 KV 访问、不减驻留，decode HBM 先于算力写满；DP 慢、主机卸载撞 PCIe，距"理想 HBM 的 TP8"还差 1.9×。
- 把配对 prefill GPU 的 HBM 当作 decode 的第二层：热页留 D、冷页留 P，缺失经 NVLink 取回，两阶段计算仍分离。
- 三机制支撑：逐层 KV 块管理、容量感知调度、双粒度缓存 + 可重叠取回内核（Switch 组播 / token 合并 / 多缓冲流水）。

### 洞察
- 【推论/我的判断】这篇的方向选择是"把 KV 层级沿 PD 拓扑**横向**扩展（对等 GPU 的 HBM + NVLink），而不是沿 PCIe / SSD **纵向**下沉"。这条取舍成立与否几乎只取决于一个物理前提：配对 prefill/decode 是否在同一 NVLink 域内。它决定了这篇论文能推广到 NVL72 类大域集群，而在 8 卡节点、纯 TP8 的传统部署上必须靠改并行方式（PP2×TP4）自造前提。

### AS-IS（背景、问题、现有方案）
- **背景**：PD 分离（DistServe、Splitwise）把 prefill 与 decode 分到不同 GPU，但 prompt KV 传给 decode 后全部常驻 decode HBM，KV 容量因此被 decode 侧 HBM 锁死。前沿稀疏注意力模型（DeepSeek-V3.2、GLM-5.1、Mistral-Large-4）都是 MLA + DSA + MoE：DSA 的 indexer 每步只选 top-k（如 2048）历史位置，但**未被选中的 KV 仍须常驻**，所以 KV 占用随上下文线性增长；MLA 的 latent KV 在 TP rank 上还要各物化一份，PD 分离下 TP 度越高，复制越严重。
- **问题**：容量墙与延迟墙同时存在。decode HBM 被 KV 写满 → 只能降低并发或加大 TP 度（复制更多）→ SLO 违约；等价表述是"KV 容量与 decode 并行度被绑死"。
- **现有方案不足**：
  - **换并行方式**（DeepInfer 等把 TP 换成 DP 注意力 / vLLM DP8×EP8）：不复制 latent KV，但取消 TP 后稠密 GEMM 不切分、EP 集合通信多，单步 decode 从 20.2 ms 涨到 31.5 ms（图 3），且仍受 decode HBM 限制。
  - **卸载到主机 DRAM**（HiSparse、OasisKV）：容量解了，但 PCIe 取回落在 decode 关键路径；bs=96 时一次 PCIe 取回 102.5 µs > 本地 FlashMLA 注意力 75.7 µs（图 5(b)），即取回比算还慢，再叠加跨 rank 长尾，单步涨到 34.5 ms。
  - **共同缺陷**：两者都没有触碰"prefill 侧 HBM 大量闲置"这块资源——实测 pause：prefill 活跃只占 5.2%-8.2%，另有 57.3%-73.7% 是空闲 / 可驱逐前缀缓存 / 等待 decode 接收的背压。

### TO-BE（方案、效果、不足、研究点）
- **方案**：UnifiedSparse = 部署形态 + 三项机制。
  1. **部署**：P 与 D 配对且在同一 NVLink 域（8 卡节点用 PP2×TP4 共置对应 stage），对称（NP=ND）或非对称（NP>ND，含只算不留的 Pstd）。
  2. **逐层 KV 块管理**（§4.2）：用逐层页表替掉 vLLM 的共享跨层块表，让各层独立分配/回收块；冷页聚到块 m、热页聚到块 n，迁移后两侧都不留空置；支持原位换页（被提升页腾出的位置写回被驱逐页，不分配新块）；用"异步决策 + 逐个表项增量 PCIe 同步"压住元数据 ×层数 的代价。
  3. **容量感知调度**（§4.3）：按"有效 KV 占用 = 实时遥测 + 在途承诺"做余量门控；非对称时按"前缀 / tail"比对高复用请求做倾斜（冷 prompt 大 T 占算力 → 留 P；长前缀多轮占内存 → 送 Pstd）。
  4. **双粒度缓存 + 重叠取回**（§4.4）：块级按指数衰减热度 h_t = λh_{t-1} + c_t（λ=0.7）与 h_in ≥ 1.5·h_out、每层每步 ≤4 次换页来决定是否整页提升，其余缺失只按 token 取并存入 1K 槽有界 token 缓冲；主计算流算本地部分注意力、侧流 pull 内核经 NVLink Switch 组播 + 8 token/warp 合并 + 3 缓冲流水取远端，最后用 softmax 统计量合并两份结果（T_attn ≈ T_sel + max(T_loc,T_ret) + T_rem + T_merge）。
- **效果**：32 卡 H20-3e、2P2D、三个模型、AgentX（Claude Code）长上下文 trace：峰值 SLO 有效吞吐相对 vLLM-DP8 1.49×-1.77×、相对 HiSparse 1.51×-1.70×、相对同拓扑未池化 vLLM-TP4 1.62×-2.22×；严 SLO（0.75×）下对 HiSparse 5.30×（后者已崩）；宽 SLO 下对 HiSparse 仍 1.33×-1.44×。容量侧：decode P99 占用 81.7%→62.0%，P90 交接停顿 15.5 s→0.91 s（-17×）；取回侧：326 GB/s vs PCIe 41.3 GB/s，78 层传输 1.83→1.04 ms。调度侧（40 卡 3P2D）：P90 TTFT 96→51 s，有效吞吐 +15.6%-26.5%。
- **不足（我的判断，详见 §9）**：唯一实验硬件是单节点 NVLink 域内的 H20-3e；负载只有 >94% 前缀复用的长上下文池；且两个主基线（DP8 / HiSparse）与本文拓扑不同，"DP8 慢"与"池化有效"两重因素被混在一个倍数里，只有 vLLM-TP4 这一条（本身已因 HBM 耗尽而 TTFT >1600 s）试图分离。
- **高价值研究点**：① 把"逐层页表 + 原位换页"抽出来，作为一切"按层热度不同"的 KV 迁移/分层的前置机制（不依赖 NVLink 池化也成立）；② "有效 KV 占用 = 遥测 + 在途承诺"这一调度抽象可推广到任何"共享 GPU 内存的多租户池"；③ 本文只做了"P 的 HBM 给 D 用"的**单向**池化，反向（D 的算力/P 的 KV 混用）与其在超大 NVLink 域（NVL72）下的调度策略仍是空白。

---

## 元数据（Phase 2）

- **来源类型**：arXiv 预印本（arXiv:2612.15197v2 [cs.DC]，2026-12-14），PDF 首页仅有 arXiv 水印，无会议/期刊标注、无版权行、无 `arxiv:comment` 信息 → "暂未标注投稿会议"。联网查 arXiv API 超时，元数据取自 PDF 首页。
- **标题（PDF 内）**：UnifiedSparse: Cross-Phase KV Pooling for Disaggregated Sparse LLM Serving（文件名/目录 UnifiedKV 与内标题不同，以 PDF 内标题为准）。

### 作者与单位
| 作者 | 单位 |
|------|------|
| Jiazhi Mi | The Hong Kong University of Science and Technology (HKUST) |
| Zicong Hong | EPFL |
| Jian Lin | HKUST |
| Ye Yang | Universiti Sains Malaysia |
| Jiawei You | HKUST |
| Haodong Wang | HKUST |
| Yi Xiong | University of Science and Technology of China (USTC) |
| Qianli Liu | HKUST |
| Yangjia Hu | HKUST |
| Bochao Wang | Tencent |
| Song Guo（通讯） | HKUST |

- **通讯作者/课题组**：首页脚注 `*Corresponding author.`（PDF 提取未保留作者名上的星号上标），按体例指向末位作者 **Song Guo（郭嵩）@ HKUST**。课题组线索【推论】：参考文献 [11] KVDrive（SIGMOD'26）作者为 Jian Lin、Jiazhi Mi、Zicong Hong、Haodong Wang、Qianli Liu、Haoyue Zhang、Peng Li、Song Guo，与本篇作者高度重合 → 该组连续做"多级 / 跨层级 KV 缓存管理"（KVDrive → UnifiedSparse）。
- **致谢与资助**：**本文无致谢段**（grep `acknowledg|grant|fund|Shepherd` 全文 0 命中；第 12 页 §8 结论后直接 References）。arXiv 预印本，无 Shepherd、无 AI 使用声明。
- **日期**：v2 = 2026-12-14。

### 四要素（每条 ≤50 字）
1. **研究背景**：稀疏注意力成为前沿长上下文模型的标配，PD 分离把 KV 全部压在 decode 侧 HBM 上。
2. **要解决的问题**：稀疏注意力只减 KV 访问、不减驻留，decode HBM 先于算力饱和，卡死解码并发。
3. **现有方案不足**：DP 去复制但单步延迟高；卸载到主机 DRAM 把 PCIe 放进解码关键路径。
4. **本文解决思路**：把 prefill 闲置 HBM 当作 decode 的远端 HBM 层，NVLink 取回冷 KV，计算仍分离。

### 章节结构
| 章节 | 标题 | 起始页 |
|------|------|--------|
| §1 | Introduction | 1 |
| §2 | Background（2.1 PD-Disaggregated LLM Serving / 2.2 Sparse Attention and MLA / 2.3 Prefix Reuse / 2.4 KV Storage Management） | 3 |
| §3 | Bottlenecks and Motivation（3.1 The Capacity-Latency Dilemma / 3.2 Opportunities for HBM Pooling） | 4 |
| §4 | UnifiedSparse Design（4.1 Design Overview / 4.2 Per-Layer KV Block Management / 4.3 Capacity-Aware Scheduling / 4.4 Dual-Granularity Caching and Retrieval：4.4.1 Page and Token Caching、4.4.2 Overlapped NVLink Retrieval） | 5 |
| §5 | Implementation | 8 |
| §6 | Evaluation（6.1 Experimental Setup / 6.2 End-to-End Performance / 6.3 Sensitivity to SLO Constraints / 6.4 Effectiveness Breakdown and Ablations / 6.5 Scheduling in Asymmetric Deployments） | 8 |
| §7 | Related Work（7.1 KV Cache Placement and Retrieval / 7.2 KV Allocation and Memory Sharing / 7.3 Capacity-Aware Scheduling） | 12 |
| §8 | Conclusion | 12 |
| — | References（41 条） | 13 |
| 图表 | 图 1-16、式 (1)-(3)，无表格 | 1-11 |

---

## 0. 摘要（≤350 字）

本文针对 PD 分离服务中的稀疏注意力 LLM：稀疏注意力虽减少每步 KV 读取，但完整 KV 历史必须常驻，decode HBM 因此先于算力饱和。现有两条路都以延迟换容量——DP 注意力避免 TP 复制却抬高单步延迟，主机内存卸载把 PCIe 取回暴露在解码关键路径。作者观察到两阶段内存需求互补：prefill GPU 的活跃 prompt 只占不到 9% 的 KV 区，可把无引用的前缀缓存卸载到主机 DRAM，腾出 HBM 通过节点内 NVLink 存放 decode KV。据此提出 UnifiedSparse：prefill 与 decode GPU 配对在同一 NVLink 域（8 卡节点用 PP2×TP4 共置），decode 保留热页、prefill HBM 存冷页，计算仍分离。三项机制：逐层 KV 块管理（逐层页表解耦跨层分配与回收）、容量感知调度（有效余量门控 + 按"前缀/tail"倾斜）、双粒度缓存（热度门控整块提升 + token 粒度取数入有界缓冲）与重叠取回内核（Switch 组播、多 token 合并、多缓冲流水）。在 32 卡 H20-3e、三个 MLA+DSA MoE 模型、AgentX 长上下文 agentic 负载上，SLO 约束有效吞吐相对纯 HBM vLLM 提升 1.49×-1.77×、相对 HiSparse 提升 1.51×-1.70×，更严 SLO 下对 HiSparse 最高 5.30×。

---

## 1. 引言（§1）

- **核心论断**【论文明确陈述】：PD 分离解耦了"计算"，但没有解耦"KV 容量"——解码可用的 KV 上限就是 decode GPU 的 HBM。稀疏注意力把 decode 的瓶颈从"每请求的 KV 读取"（无法摊销）转移到"MoE 层的权重读取"（可被批处理摊销），代价是**选择性读取 ≠ 选择性驻留**：整套 KV 必须常驻，于是 HBM 先满。
- **量化动机**（图 1，GLM-5.1-FP8，128K，单节点 8×H20-3e）：TP8+理想 HBM 的吞吐上限比 DP8 与 HiSparse 高约 **1.9×**；图中"D 侧容量-交互性"前沿上 DP 与 HiSparse 的实线都明显低于虚线。图 3 的单步分解给出原因：TP8 20.2 ms → DP8×EP8 31.5 ms → HiSparse 34.5 ms（核心计算几乎不变，多出的是未切分稠密 GEMM、EP 集合通信、驻留查表、PCIe 与跨 rank 长尾）。
- **三条支撑观察**：① prefill HBM 利用率低（GLM-5.1：活跃 prefill 占 KV 容量 <9%，57-74% 为空闲/可驱逐前缀/等待接收）；② 稀疏访问强局部性（最热 40% 页占 85% 访问）；③ 节点内 NVLink 带宽 >7× PCIe，可让远端取回与本地注意力重叠。
- **三项贡献**：刻画"稀疏注意力解耦访问与驻留 + prefill HBM 闲置"→ 暴露跨阶段池化机会；跨阶段 KV 池化系统（§4.2/4.3/4.4 三机制）；vLLM 上的实现与 32 卡评估（1.49×-1.77× / 1.51×-1.70×，严 SLO 最高 5.30×）。
- **部署前提**【论文明确陈述】：唯一要求是"配对的 prefill 与 decode GPU 在同一 NVLink 域"。在 8 卡节点上若要一个实例占满整节点，就用 PP2×TP4 把配对 stage 放进同一 NVLink 域（图 2）——代价是 TP 度从 8 降到 4、新增 PP 的激活传输。
- **数字口径提醒**：摘要里的 1.49×-1.77× / 1.51×-1.70× / 5.30× 三个数分别来自：三模型峰值 SLO 有效吞吐（图 10）、严 SLO（0.75×）档下 HiSparse 已近乎归零时的峰值比（图 11(a)）。5.30× 的分母是一个"崩掉"的对照，不宜与前三者并列引用。

## 2. 背景（§2）

### 2.1 PD 分离服务
- 两阶段定义：prefill 并行处理 prompt 生成 KV；decode 自回归复用历史 KV 并追加新 KV。PD 分离让两阶段独立调度与配比（DistServe、Splitwise），但常规部署中 prompt KV 交接给 decode 后与其新生成 KV 一起常驻 decode HBM。
- 指标口径：TTFT（到达→首 token）、ITL（相邻输出 token 间隔）、TPOT（请求内均值）。并行策略：TP（请求内）、DP（请求级）、PP（按层切）、EP（MoE 专家切，可与前三者组合）。这些策略共同决定"计算、权重、KV"三者的分布——本文的切入口正是把"KV 的分布"从"计算的分布"里拆出来。

### 2.2 稀疏注意力与 MLA
- 原生稀疏注意力经模型定义的选择机制减少主注意力处理的历史 KV；DSA 用轻量 indexer 选 top-k 历史位置，选择随层与步变化（这是"访问可减、驻留不减"的根源）。
- MLA 用共享 latent 表示压缩每 token 的 KV；但它在每个 TP rank 上各自物化 → 被复制 → 显存放大。**一句话机制解释**：TP 度越高，MLA 的 KV 复制越重，这就是"容量墙"的直接来源。

### 2.3 前缀复用
- 前缀缓存让共享 prompt 前缀的请求复用 KV；未匹配后缀称 tail，只有 tail 需要新算 KV，但复用的前缀 KV 仍须对注意力可用。
- 多个请求可引用同一份物理 KV；被活跃引用的存储不能回收，除非引用释放或改指他处；无引用的 KV 可留、可驱逐、可卸载。这条引出后面的"backpressure"（已完成等待接收的 prompt KV 钉在 prefill HBM）以及"Aggressive Offload 只是把排队搬走"。

### 2.4 KV 存储管理
- 以块管理为主：PagedAttention 把逻辑 token 块映射到物理 KV 块（支持非连续分配/回收）；"耦合的跨层分配"下，一张共享块表把逻辑块映射到所有层共用的物理块索引。可用 KV 容量 = HBM 减去权重、激活、执行工作区。
- KV 的三处居所：本地 GPU HBM、主机 DRAM、对等 GPU HBM。主机卸载维持有界的 GPU 常驻工作集；预取只能掩盖部分延迟，动态选择的条目仍会缺失。NVLink 支持不经主机的直接 GPU 间传输。**关键差异**（原文）：与一次性的 prompt-KV 交接不同，解码期远端取回会跨步跨层反复发生，且必须在被注意力消费前完成——这决定了本文必须做"可重叠取回"而不是简单预取。

## 3. 瓶颈与动机（§3）

### 3.1 容量-延迟两难
- 常规 PD 分离把"KV 容量"与"decode 并行度"绑死；为不在 TP 间复制 latent KV，现有系统只能改用 DP 注意力（vLLM）或卸载到主机 DRAM（HiSparse、OasisKV）；两者都抬高 ITL，留下最高 1.9× 的吞吐缺口（图 1）。
- 图 3 单步分解（128K，bs=4，GLM-5.1-FP8，归一化到 HiSparse DP8×EP8 = 1.0）：vLLM TP8 20.2 ms（0.59×）、vLLM DP8×EP8 31.5 ms（0.91×）、HiSparse DP8×EP8 34.5 ms（1.00×）。**读法**：TP8→DP8 的 11.3 ms 差是"并行方式"的代价（未切分稠密 GEMM + EP 集合通信 + 同步气泡），DP8→HiSparse 的 3 ms 是"卸载"的代价（驻留查表 + PCIe + 跨 rank 长尾）。本文要的是"TP 的单步延迟 + 超过 decode HBM 的容量"。

### 3.2 HBM 池化的三条机会
- **观察 1（容量）**：32 卡 2P2D、GLM-5.1 DP8+EP8、149K AgentX：并发 32-64 时 decode KV 占用 94.3%-95.2%，而运行中的 prefill 仅占 prefill KV 的 5.2%-8.2%；prefill KV 的 57.3%-73.7% 是空闲 / 可驱逐前缀 / backpressure（图 4）。缓解 decode 压力还能把"卡在等待"的内存转回活跃解码。
- **观察 2（可转移性）**：prefill 前缀 KV 每请求只加载一次——8-NIC RDMA 读 1.5M 前缀 0.58-0.63 s，而单个 8K token prefill 步 3.31 s（图 5(a)）；decode 侧缺失反复发生——bs=96 时 PCIe 取回 102.5 µs > 本地 FlashMLA 注意力 75.7 µs，而 NVLink 取回仅 19.3 µs（图 5(b)，MTP k=1、topk=2048、10% miss）。**这组数就是"分层选择"的全部依据**：prefill 对主机 DRAM 不敏感，decode 对 PCIe 敏感、对 NVLink 可接受。
- **观察 3（局部性）**：页级高度偏斜（最热 40% 页 = 85% 被选 token 访问）+ token 级时间局部性（相邻 decode 步 Jaccard 0.65）→ 支撑"热页留本地 + 冷页里被频繁选中的 token 进缓冲"的双粒度思路。
- **核心结论句**【论文明确陈述】：prefill GPU 提供额外 KV 容量；稀疏访问局部性 + NVLink 提供降低远端访问开销的手段；两者合起来支撑"计算分离、HBM 池化"。
- **数字口径待核对**：图 4 柱标可见 94.3 与 94.7 两点，正文写"94.3-95.2%"；上界 95.2 在图 4 中未直接标出（可能来自未标柱值）。另 §3.2 引用的"5.2-8.2%"与图 4 中 P 侧小柱（16.0/4.8、8.2/34.4 等标注）的对应关系不易一一对上，读图时需注意图内数字本身被提取成片状伪影。

---

## 4. UnifiedSparse 设计（§4）

### 4.1 设计总览
- **一句话**：P 与 D 配对且在同一 NVLink 域；P 处理新 prompt 并替 D 保留冷 prompt KV，D 在本地 HBM 留热页、indexer 与滑窗状态、decode 新生成 KV。对称（NP=ND）时每个 P 配一个 D；非对称（NP>ND）多出 Pstd——只提供 prompt 处理算力、不为解码留冷 KV。
- **一条请求的生命周期**：容量感知调度选 P（看实时 HBM 余量 + 请求算力-内存强度，§4.3）→ prefill → 按 **prefill 阶段的访问统计**逐层识别热页 → 热页迁 D、冷页留 P（PS 上处理的）或由 Pstd 转到 P（Pstd 处理的）→ 解码时 D 先查本地页缓存 + token 缓冲，缺失用 pull 内核经 NVLink 从 P 取，同时本地先算注意力，取回后算远端部分并合并（§4.4）。
- **机制与挑战的对应**：粒度失配 → §4.2 逐层页表；共享 HBM 争用 → §4.3 容量感知调度；传输放大 vs 元数据膨胀 → §4.4 双粒度缓存 + 重叠取回。**读这篇的顺序建议**：先把 §1 的"三挑战"记成三个槽位，§4 的每一节就是往一个槽里填一个机制。

### 4.2 逐层 KV 块管理
- **痛点量化**【论文明确陈述】：热页在各层位置不同（Layer 0 热的逻辑块在 Layer 1-n 是冷的，反之亦然）；vLLM 的共享跨层块表把同一逻辑块的所有层绑在一个物理块上 → 迁移 Layer 0 热 KV 时：P 侧物理块被冷页钉住（空出的空间不能用）、D 侧为单层分配整尺寸块（其余层空间空置）。跨几十个稀疏层，**"每层都热"的逻辑块极少**，于是"每层迁 40% 只释放 7.6% 物理块"。
- **解法**：逐层页表（每层独立分配/回收/映射物理块）。效果是"打包"——各层冷页聚进物理块 m、热页聚进物理块 n，迁移时 n 整块搬到 D、m 留 P，P 上空出的源块立刻能被该层后续 prefill 回收（不必等别的层释放冷页）。
- **原位换页（in-place swap）**：解码时 D 要把冷页提升、驱逐常驻热页 → 把被驱逐页写到"被提升页在 P 上腾出的位置"，再交换两页的逐层页表项，**不分配新块**。这是 §4.2 里最巧的一步：它让替换不改变请求的块数，从而让元数据更新可以完全异步。
- **元数据代价与控制面**：逐层页表使每请求元数据 ×层数。对策两条：① 换页不改变块数 → 替换决策与页表更新在 decode worker 上异步执行、与 GPU 计算重叠（不跨步串行）；② 在 GPU HBM 常驻一份页表副本，每步只经 PCIe 增量传"新增/变更的表项"（避免整表上传）。
- **【推论/我的判断】**：这套机制其实可以脱离"跨阶段池化"独立成立——任何"按层热度做 KV 分层/迁移"的系统（甚至单机 HBM+DRAM 卸载）都需要它，因为 PagedAttention 的跨层耦合是所有层粒度策略的硬约束。这也是本文最容易被后续工作复用、也最容易被绕开（若未来 KV 分配器改为逐层）的一节。

### 4.3 容量感知调度
- **问题**：P 的 HBM 同时装"常驻的 decode 冷 KV"与"突发的本地 prefill"。图 8：本地 prefill 占用均值仅 18.2%（3.67 GiB），但运行中请求 + 预取/排队前缀造成的瞬时突发反复冲过 40%（>2× 均值）。HBM 占用不再由算力负载反映 → 只看队列深度的调度会把突发派到已满的 P 上，超卖、硬性接收阻塞。
- **对称部署规则**：跟踪每个实例的**有效 KV 占用 = 引擎实时内存遥测 + 在途承诺（in-flight commitments）**；把新 prompt 从高占用 P 引向有效余量充足的 P，同时平衡算力、瞬态 KV 与常驻 KV。
- **非对称部署规则**：利用请求的算力-内存不对称——冷 prompt（大 tail T）主导 prefill FLOPs 但钉住的预载前缀 KV 少；长前缀多轮（大前缀、短 T）一被接收就钉住大量前缀 KV 却只占少量算力。策略：P 余量够 → 直接在 P 执行（用其算力、免跨节点导冷 KV）；P 越过安全阈值或繁忙 → 把高复用（前缀/T 大）请求溢到 Pstd（消掉 P 上大部分瞬态 KV 尖峰）；prefill 完成后其冷 KV 动态落到"最轻且余量足够"的 P 上。
- **缺失**：文中未给"安全阈值"的取值、"有效余量"的具体折算公式、"在途承诺"如何记账（预留多少、何时释放）——这是复现这套调度最难的部分。**我判断**：调度部分对实现的敏感度最高（阈值/承诺口径一变，行为可能显著不同），而论文只在 §6.5 的一个拓扑、一个模型、一个并发点上给了结果。

### 4.4 双粒度缓存与取回

#### 4.4.1 页与 token 缓存
- **两端的失效方式**：纯块粒度 + LRU → 只选几 token 也要整块取回 + 整块写回（带宽浪费 + 用未访问 token 污染 decode HBM）；纯 token 粒度 → 逐层页表退化成 token 表，元数据与更新开销 ×16-256。
- **块级判据（热度门控）**：每页记指数衰减热度 `h_t(p) = λ·h_{t-1}(p) + c_t(p)`（c_t = 第 t 步该页被选中的条目数）；`h_t(p_in) ≥ r·h_t(p_out)` 才允许原位换页提升；每请求、每层、每步最多 4 次换页（λ=0.7，r=1.5）。含义：只有"持续多 token 热"的页才值得整页搬，从而给整页取回/写回封顶。
- **token 级取数 + 有界缓冲**：未达标的缺失 token 只按 token 取回，并缓存在每请求、每层、约 1K 条目的 token 缓冲里（注意力用完不丢，避免后续步重复远端取数）。查找顺序：本地页缓存 → token 缓冲 → 才远端取。图 9(a) 展示搬动路径与 token buffer（LRFU）。
- **【推论/我的判断】**：把"是否整块搬"从 LRU 换成"热度比值 ≥ r 且频次 > 单步阈值"，本质是把替换策略从"最近最少用"改成"最近是否持续多 token 被选"——这是贴合 DSA 选择模式的合理改动；λ、r、4 次上限、1K 槽四个超参数的敏感性论文**完全没有给**（只在图 13(b)(c) 扫了缓冲槽数与常驻比例），属可复现性缺口。

#### 4.4.2 重叠的 NVLink 取回
- **关键路径**：`T_attn ≈ T_sel + max(T_loc, T_ret) + T_rem + T_merge`；设计目标是把 T_ret 压进 T_loc 之内，且不干扰 P 的 prefill。做法：把被选条目分成"本地命中 / 远端缺失"，主计算流上算本地部分注意力、侧流同时取缺失，取回后算远端部分注意力，再用 softmax 归一化统计量合并两份部分输出（FlashAttention、FlashInfer 的 split 技巧）。
- **为什么在 D 侧拉**：prefill 是算力受限、decode 注意力是访存带宽受限 → 把轻量 pull 内核放 D 的侧流，避免与 prefill 争 SM，且几乎不影响 D 的本地注意力。
- **硬件组播**：TP 解码时四个 TP rank 需要**同一份**缺失 latent KV；逐 rank 单播会把投递卡在单个 prefill GPU 的 NVLink 出口（H20 上 450 GB/s），等于除以 TP 度。NVLink Switch 硬件组播：每个共享缺失从 P 只读一次、硬件复制到所有参与 rank，聚合带宽最高可 ×TP（450 × TP GB/s）。
- **打满 NVLink**：双粒度缓存把"连续整块"变成"分散 token 读" → 朴素逐 token 拉取会因非对齐尾部的 warp lane 闲置、以及远端读往返延迟而停顿。对策：多 token 合并进一个 warp（图 9(b)：朴素 1 token/warp 时 32 lane 里 body 占满、tail 28/32 闲置；批量 8 token 后 8 body + 8 tail 恰好 1 次合并加载，100% 满）+ 多缓冲软件流水（3 缓冲，2 个读可与写回重叠）保持足够多未完成的远端 load。
- **【推论/我的判断】**：这一节的两个"位置/机制"决定很关键，也把论文的可推广性限死了：组播只在"多 rank 要同一份 latent KV"（MLA+TP）时成立；放 D 侧拉取的前提是 D 侧有富余 SM/带宽。若是 GQA 模型、或 TP rank 各自持有不同 shard（KV head 切分），单播/组播的 4× 放大就不存在，这一节的收益会明显缩水。

## 5. 实现（§5）

- 基于 **vLLM v0.25.0**，分布式 PD 分离服务系统；自研四块：逐层 KV 池管理器、容量感知请求调度器、双粒度缓存控制器、自定义 NVLink 取回内核。
- 代码量 >55,000 行（37K Python + 18.5K CUDA/C++）。全文仅此一段，无更多实现细节。
- **空白（影响复现）**：NVLink Switch 组播用什么接口（CUDA multicast / NVSHMEM / cuMem 组播映射）未说明；张量排布与页表在 HBM 的副本布局未给；是否开源未提；"异步 decode worker + 增量 PCIe 表项同步"的同步原语未描述；没有实现层的消融（如去掉增量同步后的控制面开销）。

## 6. 评估（§6）

### 6.1 实验设置
- **平台**：4 节点 32×H20-3e（141 GiB HBM3e/卡），2P2D（16+16），每节点 8 卡 NVLink 互联、2.2 TiB 主机 DRAM、8×RoCE RDMA。
- **模型**（均 MLA+DSA MoE，FP8 KV）：DeepSeek-V3.2（671B/37B 激活，MTP k=1）、GLM-5.1（744B/40B 激活，MTP k=1）、Mistral-Large-4（1T/52B 激活，NVFP4，DSpark k=3）——内存压力递增。
- **负载**：AgentX（SemiAnalysis InferenceX v3）匿名化生产 Claude Code trace，最长 1M token，**>94% 前缀复用**；闭环多轮 AIPerf，每并发点跑 30 分钟；过滤短请求与 sub-agent 调用，轮次截断到模型窗口；子集均值 135K/1.2K、149K/1.2K、512K/2.3K 输入/输出 token。
- **指标/SLO**：SLO 约束有效吞吐（同时满足 TTFT 与 ITL 的请求的聚合输出 tok/s）；默认 ITL 25 ms（40 tok/s/user）、TTFT 15 s（DS-V3.2、GLM-5.1）/ 30 s（Mistral-Large-4，prompt 长 3×）。
- **基线**：均跑 vLLM v0.25.0，共享 2.4 TB（600 GB/节点）RDMA MooncakeStore 前缀缓存；UnifiedSparse 侧留 12% 热页在 decode HBM、88% 池化到配对 prefill HBM。三条基线：vLLM-TP4（PP2×TP4，**同拓扑不池化**，隔离"池化"收益）、vLLM-DP8（DP8×EP8 双侧，纯 HBM 主流 MLA 基线）、HiSparse（在 vLLM-DP8 上加 64 GiB/rank、512 GiB/节点 PCIe 主机 DRAM 稀疏 KV 池）。
- **【推论/我的判断】基线设计的公平性**：vLLM-DP8 与 HiSparse 都跑 DP8×EP8（并行方式 + 序列化方式都变了），只有 vLLM-TP4 与本文同拓扑。因此"1.49×-1.77×"里同时含"换回 TP 的低延迟"与"池化扩容量"两重因素；能与"池化"一一对应的只有相对 vLLM-TP4 的 1.62×-2.22×——而 vLLM-TP4 因 HBM 复制耗尽、P90 TTFT >1600 s、有效吞吐近零，本质是一个"已崩"的对照。**没有"同拓扑、同并行度、仅池化开/关"的干净消融**（这需要把 UnifiedSparse 的池化关掉但仍保留 PP2×TP4 的配置，论文未给）。

### 6.2 端到端性能
- **主结果（图 10）**：峰值 SLO 有效吞吐相对 vLLM-DP8 1.49×-1.77×、HiSparse 1.51×-1.70×、未池化 vLLM-TP4 1.62×-2.22×；过载区间（DS-V3.2、Mistral）最大并发下仍高于所有基线峰值。
- **两种瓶颈解释基线排序**：HBM 容量墙（TP4 每模型最早耗尽；DP8 在 DS-V3.2 135K 权重最小处先撞算力墙胜 HiSparse，在 GLM-5.1/Mistral 上各 rank 孤立 HBM 仍饱和，P90 TTFT 90-115 s）；PCIe 延迟墙（HiSparse 在 GLM/Mistral 靠容量反超 DP8，但 PCIe 缺失 + 跨 rank 长尾把 ITL 推过 25 ms；在 DS-V3.2 上反而低于 DP8）。
- **分模型倍数**（相对 DP8 / HiSparse）：DS-V3.2 1.49× /（未列，因 HiSparse 在 DS-V3.2 上比 DP8 还低）；GLM-5.1 1.59× / 1.51×；Mistral-Large-4 1.77× / 1.70×。**收益随内存压力递增**是本文的核心叙事。
- **读法提醒**：这 1.49×-1.77× 是"峰值 goodput"之比（虚线峰值），而非同一并发下之比；图 10 各子图并发范围不同（32-96 / 8-64 / 4-32），跨模型比较倍数时要用峰值而非曲线形状。

### 6.3 SLO 敏感性
- 图 11（仅 GLM-5.1 149K）：把 ITL/TTFT 同时按 0.75×-1.5× 缩放，UnifiedSparse 每个档位都是最强基线的 1.24×-1.51×。
- **严 SLO（0.75×：18.75 ms/11.25 s）**：单步延迟成为瓶颈；HiSparse 在低负载就破 ITL、并发 24 时有效吞吐近零；未池化 vLLM-TP4 都能胜 DP8；UnifiedSparse 对 TP4/DP8/HiSparse 分别 1.24×/1.45×/**5.30×**。
- **宽 SLO（1.25×、1.5×）**：纯 HBM 基线从 1.0× 到 1.5× 只涨 6%-12%（瓶颈变成百秒级 TTFT 排队）；HiSparse 因更松 ITL 掩盖 PCIe 而回升；UnifiedSparse 对 HiSparse 仍 1.33×-1.44×、对两个 vLLM 基线 1.63×-1.76×。
- **【推论/我的判断】**：这一节反向暴露了本文优势的边界——**只要 ITL 一放宽，HiSparse 的差距就从 5.30× 缩到 1.33×**，即"UnifiedSparse 相对主机卸载的真正护城河是 ITL 那一项，而非总容量"。此外图 11 只做了 GLM-5.1 一个模型，另两个模型的 SLO 敏感性是空白。

### 6.4 效果分解与消融
- **容量缓解（图 12，GLM-5.1 149K，并发 40）**：vLLM-DP8 的 decode rank 饱和（P99 81.7%，wait=3.0）→ PD 交接停顿、已完成 prompt 钉在 prefill HBM：backpressure 平均占 prefill HBM 14.3%（占已用 KV 56%）、P99 达 43.4%。借出 HBM 作 Pooled Cold KV（均值 25.6%、P99 36.2%）后：decode P99 占用降到 62.0%、几乎零等待、P90 交接停顿 -17.0×（15.5 s→0.91 s）；UnifiedSparse 的 prefill HBM P99 占用 87.8% **低于** vLLM-DP8 的 93.4%——即"池化不是多占内存，而是把卡住的内存用起来"。
- **双粒度缓存（图 13）**：静态放置 + 1K 槽缓冲之上再加有界热页提升（K=4）→ 端到端缺失减半到 6.0%（HiSparse 4K 槽为 6.2%）、关键路径取回流量 -35.3%、只多 2.9 MB/步非关键路径写回；token 缓冲 0→1024 槽使缺失 12.1%→6.0%；热页常驻 12%→40% 使缺失 6.0%→1.2% 但最大并发 23.6→13.6 请求 → **取 12% 是"并发最优"而非"缺失最优"**。
- **NVLink Switch 取回与干扰（图 14）**：78 层传输时间相对 HiSparse 在 prefill 空闲时 -43%、有并发 prefill 时 -34%；边际带宽 326 GB/s vs PCIe 41.3 GB/s（7.9×）；并发 40、每 GPU 负载大于 DP8 的前提下，78 层延迟 1.83 ms→1.04 ms（空闲）/1.21 ms（有活跃 prefill 内核）。
- **⚠ 数字口径待核对**：① 图 14(a) 标注 "4.0×/2.8×"，而星标两点读数为 23.5 µs 与 13.4 µs（1.75×），口径不一致，需向作者确认（可能是带宽比或某点截距比）。② 图 13(a) "HiSparse 4K 槽 6.2%" vs "本文 Hot+TokBuf 6.0%"仅差 0.2 个百分点，正文用 "matching" 表述，读起来容易高估双粒度的优势——优势实际体现在"同级缺失下只用 1K 槽 + 多 2.9 MB 写回"，而非缺失率。

### 6.5 非对称部署下的调度
- 场景：40 卡 3P2D（两组 8 prefill DP rank + 2 TP4 decode 实例 = 32 卡，加一个 4 DP rank 独立 prefill = 8 卡），Mistral-Large-4 512K、并发 32，共享 RDMA 前缀缓存。
- 三策略：vLLM Default（最少负载 + 会话粘性、无 KV 余量门控）/ Aggressive Offload（无条件把高复用轮次送到 Pstd，86.6% 请求打在 1/3 的 prefill 卡上）/ KV-Balanced（本文）。
- 结果（图 15）：KV-Balanced 在四档 SLO 下联合 (ITL,TTFT) 有效吞吐 +15.6%-26.5%；P90 TTFT -47%（96→51 s）；decode 并发 12.3→13.4、零抢占。Aggressive Offload 稳态吞吐 -5.1%、紧档位比默认低 0.6%-2.3%，"只是把排队搬到 Pstd"（总等待 10.4 vs 10.5 请求）。
- 根因（图 16）：vLLM Default 反复把长 prompt 派到持冷 KV 的共享 rank → 8 个共享 rank 在 35.4% 时间窗超卖、26.3% 时间窗接收停顿；按实时余量门控后超卖 -3.3×、硬停顿 -61%、集群总等待 -34%，且共享 rank 仍承担相当的直接长上下文负载。
- **【推论/我的判断】**：这是全文**最有独立价值**的一节（"调度要同时看算力与 KV 余量，但倾斜方向要按请求的前缀/tail 比来定"），但验证面极窄：一个拓扑、一个模型、一个并发点、一个"安全阈值"（未给取值）；且 40 卡 3P2D 的结果不能直接外推到 32 卡 2P2D 主结果。

---

## 7. 相关工作（§7）

### 7.1 KV 缓存放置与取回
- **划界一（驱逐/近似类）**：FlexGen（GPU/主机/磁盘分层）、H2O、SnapKV、StreamingLLM（选择性保留 token）、Quest、ShadowKV、InfiniGen（查询相关选择、压缩、访问预测）都靠"少留或少读"降内存或降访问；本文强调原生稀疏注意力要求对完整 KV 做**精确**访问，这些近似不适用。
- **划界二（同为原生稀疏注意力的同期工作）**：HiSparse（完整 KV 放主机内存 + 分层缓存）、LeanSparse（逐层流式 + 粗到细索引）、KVDrive（GPU/DRAM/SSD 跨层协同 + 流水调度，同组前作）、OasisKV（PD 分离下把 prompt KV 留在 **prefill 侧主机内存**，用投机解码前瞻预取块）。本文的差异：冷 KV 留 **prefill HBM**、缺失走 **NVLink**，并把双粒度缓存与"层内取回-注意力重叠"合在一起。
- **划界三（KV 复用/上下文加载类）**：CachedAttention、LMCache（跨请求跨层级复用）、Strata（GPU 辅助 I/O + 缓存感知调度加速上下文加载）、Janus（append prefill 期间从 SSD 取稀疏 KV）。它们优化"复用与加载"，本文聚焦"decode 期反复取回"，互补。
- **缺口（我的判断）**：OasisKV 与 LeanSparse 只在相关工作里出现、**未进实验对比**；HiSparse 是唯一被实测的外部系统。考虑到 OasisKV 也做 PD 分离 + 稀疏 KV 预取，缺这条对比使"为什么必须用 prefill HBM 而非 prefill 主机内存"的论证只停留在观察 2 的延迟测量上。

### 7.2 KV 分配与内存共享
- PagedAttention（增量分配/共享，非连续物理块）与 vAttention（虚拟内存保持连续虚拟地址）都**跨所有层一起回收物理块**——正是 §4.2 要绕开的约束（本文未与 vAttention 做实验对比）。
- semi-PD：GPU 内 SM 级划分实现"计算分离、存储统一"；论文的批评是同一 GPU 上两阶段共置会引发 SM 划分无法隔离的 HBM 带宽争用，并把两阶段并行度绑死。本文只在 NVLink 域内池化 HBM、计算仍在不同 GPU 上。

### 7.3 容量感知调度
- DistServe/Splitwise（阶段资源配比）、Orca/SarathiServe（迭代级批处理、分块 prefill）、Llumnix（在线迁移做负载均衡）、SGLang/MemServe/Preble/Mooncake（把 KV 局部性纳入调度与放置）、DualPath（双路径 KV 加载平衡 prefill/decode 存储流量）。
- **定位**：本文调度器的差别在"把 **live KV 余量**（而非队列深度或 KV 局部性）作为派发约束，并按请求的**算力-内存强度**决定倾斜方向"。与 DualPath 最接近（都关心存储流量在两侧的平衡），但 DualPath 是存储带宽视角、本文是 HBM 容量 + 突发视角。

## 8. 结论（§8）

- 一句话主张：把 KV 存储位置与计算并行度解耦——在同 NVLink 域内配对 prefill/decode、经 NVLink 服务远端缺失，就能在不放弃 TP 低延迟的前提下扩大 decode 并发。
- 收束句（可引用）："compute disaggregation need not require memory isolation"（计算分离不必内存隔离）；"stranded prefill HBM" 变成可用 decode 容量。
- 复述结果：同 GPU 预算下峰值 SLO 有效吞吐为 vLLM-DP8 的 1.49×-1.77×、HiSparse 的 1.51×-1.70×。
- **【推论/我的判断】**：这句口号是最该被审的地方——它成立的前提（同 NVLink 域 + 并行度可切到 PP2×TP4）本身需要改造部署；论文未量化"为创造该前提而改 PP"的代价（TP 度减半、跨节点激活传输、PP 气泡）。严格说：本文证明的是"在已成对且同 NVLink 域的部署里，内存隔离不必要"，而不是"内存隔离总是不必要"。

---

## 9. 深度分析（我的判断，非原文）

1. **机制层的真实贡献不是"池化"，而是"让按层迁移成立"**。逐层页表 + 原位换页把 vLLM 共享跨层块表的耦合（每层迁 40% 只释放 7.6% 物理块）打开，这是任何按层热度的 KV 分层都绕不过的前置条件【论文明确陈述，§4.2】；相比之下"prefill HBM 借给 decode"是一句部署口号【推论】。
2. **最该打折扣的是倍数与对照**。1.49×-1.77× 的两个分母（DP8、HiSparse）并行方式都与本文不同，混入了"换回 TP"与"池化"两重因素，唯一同拓扑的 vLLM-TP4 已因 HBM 复制把 P90 TTFT 推到 1600 s 以上、有效吞吐近零【论文明确陈述，§6.2】；5.30× 的分母 HiSparse 在严 SLO 下并发 24 就归零，且 ITL 一放宽差距即缩到 1.33×-1.44×【论文明确陈述，§6.3】。
3. **最该追问的失效点：配对共享使 P 的余量成为全局瓶颈**。实验固定在 12% 热页、32 卡 2P2D、>94% 前缀复用的长上下文池，一旦上下文更长或热页比被迫提高（图 13(c) 显示 40% 常驻时并发从 23.6 掉到 13.6）【论文明确陈述】，P 的 HBM 与 NVLink 出口是否还够、T_ret 是否仍在 T_loc 内，论文没有给；且 12%、λ=0.7、r=1.5、4 次/步上限四个超参数均无敏感性分析【推论】。
