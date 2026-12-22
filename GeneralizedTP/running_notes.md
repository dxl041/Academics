# Generalized Tensor Parallelism 论文分析笔记

> 逐段中英对照译文见 `.pages/译文_中英对照.md`；本文只保留要点与深度分析。
> 论文：Generalized Tensor Parallelism: Powering Trillion-Parameter LLM Training at 10+ EFLOP/s
> 来源：arXiv:2611.32057v2 [cs.DC]，2026-12-01｜© 2026 NVIDIA｜PDF 内未标注投稿会议；arXiv API 被限速（429）未能复核 comment/journal_ref，按 PDF 首页判定为预印本
> 原文：`D:/Academics/GeneralizedTP/GeneralizedTP.pdf`（40 页：正文 §1–§8 至第 34 页，致谢与参考文献在第 34–40 页）
> 作者：15 人，单位全部为 NVIDIA

---

## 论文基本信息分析

### 论文来源

- **状态**: arXiv 预印本 (arXiv:2611.32057v2, cs.DC)，暂未标注投稿会议
- **日期**: 2026-12-01（v2）；PDF 首页另印 "2026-12-2"

### 论文标题

**Generalized Tensor Parallelism: Powering Trillion-Parameter LLM Training at 10+ EFLOP/s**

### 作者与单位

| 作者 | 单位 | 备注 |
|------|------|------|
| Shiqing Fan | NVIDIA | †通讯 |
| Deepak Narayanan | NVIDIA | †通讯 |
| Jimmy Zhang | NVIDIA | |
| Jiangfei Duan | NVIDIA | |
| Prajwal Singhania | NVIDIA | |
| Haoran Zhang | NVIDIA | |
| Wanying Wang | NVIDIA | |
| Philip Monk | NVIDIA | |
| Xuwen Chen | NVIDIA | |
| Liangyu Zhao | NVIDIA | |
| Jared Casper | NVIDIA | |
| Jun Yang | NVIDIA | |
| Mohammad Shoeybi | NVIDIA | |
| Bryan Catanzaro | NVIDIA | |
| Vijay Anand Korthikanti | NVIDIA | ∗ 主导（Leads the effort）+ †通讯 |

### 通讯作者与课题组

- 通讯作者：Shiqing Fan <shiqingf@nvidia.com>、Deepak Narayanan <dnarayanan@nvidia.com>、Vijay Anand Korthikanti <vkorthikanti@nvidia.com>；∗ 标注为 "Leads the effort"（Korthikanti）。
- 纯工业界论文（单一公司 NVIDIA），无学术课题组；工作即 Megatron-LM / Megatron-Core 团队的主线。

### 四要素提取

1. **研究背景**: 万亿参数 LLM 预训练需在数千 GPU 上同时压低单卡内存并保持高吞吐。
2. **要解决的问题**: 现有并行各让一头：DP 复制参数、TP 每层通信激活、FSDP 每块 all-gather 参数、PP 有填充排空气泡。
3. **现有方案不足**: FSDP 以 Transformer block 为调度单元，block 首个 GEMM 要等整块参数 all-gather，融合 MoE 层里 GFC1 被 GFC2 权重拖慢。
4. **本文解决思路**: 把 DP/TP/SP/CP/FSDP 统一为"参数与激活双轴切分 + 可选输入重新物化"，按 GEMM 调度参数 all-gather（C1/C2/C3）。

### 致谢与资助

- **Shepherd**: 无（预印本）
- **致谢**: 具名感谢 Xiaowei Ren、Yashaswi Karnati、Peter Dykas、Zhongbo Zhu、Zhengyang Wang、Hongxiao Bai、Yuzhong Wang、Sangkug Lym、Michael Andersch，以及未逐一点名的同事与开源社区。
- **资助项目**: 论文未写资助编号；无算力来源声明；无 AI 使用声明。

### 章节结构（arXiv 模板，阿拉伯数字编号，非 IEEE 罗马数字）

| 编号 | 标题 |
|---|---|
| §1 | Introduction |
| §2 | Generalized Tensor Parallelism（2.1 One Linear Layer, Two Inputs；2.2 Communication；2.3 Memory） |
| §3 | Per-GEMM Scheduling of Parameter Re-materialization（3.1 Scheduling Problem；3.2 Consumer Interface；3.3 Scheduling Policies） |
| §4 | Implementation（4.1 GPU Groups and Placement：4.1.1/4.1.2/4.1.3；4.2 Weight Storage and Communication Buffers：4.2.1/4.2.2/4.2.3；4.3 Prefetch-Chain Registration and Initialization；4.4 Full-Iteration CUDA Graphs；4.5 AdamW and Muon on Sharded Weights：4.5.1/4.5.2；4.6 Checkpointing） |
| §5 | Evaluation（5.1 Experimental Setup；5.2 Loss Curves；5.3 Throughput at Scale；5.4 Comparison with FSDP Implementations：5.4.1/5.4.2；5.5 Comparison with 3D Parallelism；5.6 Long-Context Training；5.7 Per-GEMM Scheduling Ablations；5.8 Muon on Sharded Weights；5.9 Symmetric User Buffers；5.10 Sharding Granularity and Padding Tradeoffs） |
| §6 | Lessons for Configuring GTP（6.1 Hiding Parameter All-Gathers；6.2 Choosing Parallelism Degrees and Placement；6.3 Tradeoffs with Pipeline Parallelism） |
| §7 | Related Work |
| §8 | Conclusion |
| — | Acknowledgments、References（[1]–[76]） |

---

## 论文一页版总结

### 基本信息

- **标题**: Generalized Tensor Parallelism: Powering Trillion-Parameter LLM Training at 10+ EFLOP/s
- **会议**: arXiv 预印本 2611.32057v2（2026-12-01），暂未标注投稿会议
- **作者**: 通讯 Shiqing Fan、Deepak Narayanan、Vijay Anand Korthikanti；全部 NVIDIA（Megatron-LM / Megatron-Core 团队），共 15 人

### 一句话标题

NVIDIA 把 FSDP 的 all-gather 细到 GEMM 粒度，2T 模型跑到 13 EFLOP/s。

### 主要观点（3 行）

- 各并行方案都在"内存 / 吞吐"上二选一：DP 复制参数、TP 逐层通信激活、FSDP 逐块 all-gather 参数、PP 有填充排空气泡。
- 证明 DP/TP/SP/CP/FSDP 都是"参数+激活双轴切分 + 可选重新物化"的特例（GTP），重新物化只是 GEMM 一个输入上的预处理。
- 据此把参数 all-gather 从 block 粒度降到 GEMM 粒度，用预取链/按消费者等待/合并专家三类策略换回吞吐。

### [洞察]

论文的真正贡献不在"又一种并行"，而是**把参数 all-gather 从"模块钩子驱动的动作"重写为"GEMM 输入的惰性视图"**：一旦 all-gather 被看成 GEMM 的输入准备，它的发射时机、等待对象、合并边界就都可以独立设计（C1/C2/C3），FSDP 的 block 级单元只是这种视图在 `r = c、t = 1` 下的一个特例。这个"视图 / 物化点"抽象把"并行划分"与"通信调度"解耦，理论上可以继续下沉——把物化点交给编译器在 dataflow 图上求最优发射位置，而不是靠三条手工策略。同时要注意这条路的隐形前提：**收益来自"每 expert token 足够多"（式 4）与"all-gather 不依赖前序计算"两条**；一旦序列变长（CP 通信 99.8% 暴露）或 batch 变大（PP 气泡被摊薄），优势面就收窄。

### AS-IS（背景 / 问题 / 现有方案）

- **背景**：万亿参数 MoE 预训练要在数千到上万 GPU 上同时满足两条：单卡参数/优化器/激活内存大致按 GPU 数成比例缩小；GPU 保持忙碌（通信重叠 + GEMM 高效）。
- **问题**：五类并行各有硬约束——DP 参数内存不缩；TP 每 microbatch 每层通信激活、且只在 NVLink 域内快、大 TP 度还会把 GEMM 切小；PP 通信少但多 microbatch 在飞时激活占用不降，还有填充/排空与 stage 均衡要求；FSDP 保住大 GEMM 但每 microbatch 前向+反向都要 all-gather 全参数（梯度 reduce-scatter 合计 1.5× DP 的每步量）。
- **现有不足**：FSDP 实现（PyTorch FSDP2、MFSDP、veScale-FSDP、FlexShard）都沿用"按单元挂 hook"的调度模型，单元的默认粒度是 Transformer block——block 的第一个 GEMM 要等整块参数的 all-gather；融合 MoE 层内 GFC1/GFC2 是两个 GEMM 却在同一单元里，导致 GFC1 被 GFC2 的权重拖慢（论文 §3.1、表 2）。更细的单元可以缓解，但要逐模型配置。
- **张力**：all-gather 提前太多→内存涨（每个视图持有完整 TP 分片 1/t）；太靠近→暴露通信；合并 collective 省启动开销但会拖慢早到的消费者。

### TO-BE（方案 / 效果 / 不足 + 高价值研究点）

- **方案**：两条切分轴（参数 t 路 TP 切分 × 激活 c 路 token 切分，n = t·c）+ 两级重新物化：激活沿 t-group（SP）、参数在 r 张 GPU 的 weight group 内（GTP 度 p = t·r；r = 1 退化为 TP+DP，t = 1 退化为 FSDP/HSDP）。专家侧独立配置 EGTP（度 re，可跨 NVLink 域）。调度三件套：**C1** 独立预取链（稠密一条链短前瞻；专家 GFC1/GFC2 各一条链、提前一整个 MoE block；反向在 dgrad 前发下一次 all-gather 使其与 dgrad+wgrad 双 GEMM 重叠）；**C2** 每次 all-gather 后记完成事件、GEMM 只等自己的事件；**C3** 同一 grouped GEMM 的本地专家权重合并成一个 collective。配套：MXFP8/NVFP4 shard + 对齐填充（式 5）、对称用户缓冲区（NVLS 交换机内 FP32 累加）、全迭代 CUDA graph、Muon 的三种 NS 方案（复制/分布式/按层切分，稠密+专家混合选择）。
- **效果**：Internal-2T 在 12,288 张 GB300 上 13.0 model EFLOP/s（1,060 TFLOP/s/GPU），4,096→12,288 弱扩展 98.2%；512 张 GPU 上 1M token 序列（283 GB/GPU）；256–1,024 张 GPU 上对 MFSDP 1.05–1.55×（内存低 4–16%），对 FSDP2 1.04×（内存低 16%），对调优 3D 并行 1.27–1.31×（内存多 29–48%）。
- **不足**：FSDP 对比中 GTP 额外开了 EGTP4 而 MFSDP 不切专家权重；3D 对比是 GTP MBS2 vs 3D MBS1，且 3D 基线受 stage 不均衡拖累；规模实验一律随机初始化（收敛只在 31.6B 的 NT3-Nano 上验证）；Internal-2T 不公开；消融"一次运行一个点"、C3 在 C1+C2 之后仅差 0.1%。
- **高价值研究点**：① 把"物化点"交给编译器在 dataflow 图上求解，替代三条手工策略；② 长上下文下 CP 通信几乎全暴露（99.8%）时 GTP 的收益模型失效，需要 CP 与 EGTP 的联合调度；③ 稠密/专家切分度、填充对齐（表 7）与并行度选择目前靠经验规则，可做成自动配置搜索。

---

## 0. 摘要

摘要三段式：先列五种并行的"内存 vs 吞吐"妥协，再给出统一视角与"参数 all-gather 是 GEMM 输入的预处理步骤"这一关键改观，最后报三组数字（13.0 EFLOP/s / 98% 弱扩展 / 1.05–1.55× 与 1.27–1.31×）。

- 收益：13.0 model EFLOP/s（12,288 GB300）｜弱扩展 98%（4096→12288）｜1M token 序列（512 GPU）｜对 MFSDP 1.05–1.55×、对 3D 并行 1.27–1.31×（256–1,024 GPU）。
- 关键限定：1.05–1.55× 覆盖三个 MoE 模型（含两个 proxy）；1.27–1.31× 用 DSV4-Pro proxy；摘要的 98% 与表 4 的 98.2% 是同一数（四舍五入）。

> 精炼：摘要的落点是"视角差异"而非"新算法"——FSDP 把 all-gather 当作 block 之前的一步，GTP 把它当作 GEMM 一个输入的预处理，于是调度可以按 GEMM 做。三组数字分别来自规模（12,288 卡吞吐）、扩展性（弱扩展效率）、横向对比（FSDP/3D），注意横向对比的数字都带代理模型与不同并行度配置的前提，不能与 13.0 EFLOP/s 混着当成"单卡效率提升"。

---

## 1. 引言（§1）

- 两条硬要求：内存按 GPU 数成比例缩；GPU 保持忙碌（通信重叠 + GEMM 高效）。五种现有并行各自违背至少一条（§1 第 2 段逐一列举）。
- 统一命题：对线性层，DP/TP/SP/CP/FSDP 是同一框架的特例——参数沿隐藏维切（TP）、激活沿 token 维切（DP 整序列 / CP 切序列），任一输入可 all-gather 重新物化（SP 是激活、FSDP 是参数）。
- 代价量化：重新物化不是免费——每 microbatch 前向+反向 all-gather 参数、再 reduce-scatter 梯度，通信量是 DP 每步一次梯度同步的 1.5×（§2.2）。
- 关键不对称：参数 all-gather 不依赖前序计算（TP 的激活 all-gather 依赖），所以可以提前发；提前太多→内存涨，太晚→暴露通信（引 [67, 75]）。
- 批评的靶子：现有 FSDP 实现常在 Transformer block 粒度调度（引 [63]），unit 是整块时"首个 GEMM 等整块参数、整块参数同时在内存"。
- 贡献三条：统一框架（§2）｜按 GEMM 调度 C1/C2/C3，256 GPU 两个基准上分别快 4.6–13.9%、2.8–18.7%、3.5–9.0%（§5.7）｜开源实现 + 规模评估（13.0 EFLOP/s、1M 上下文、1.05–1.55×/1.27–1.31×）。

> 精炼：引言的写法值得记：它把"统一框架"摆在第一贡献，但没有把论文包装成"新并行算法"，而是落在一个具体机制差异上——"参数 all-gather 是 GEMM 输入的预处理而不是 block 之前的一步"，由此得到"按 GEMM 调度"这条唯一的主线，C1/C2/C3 三条策略都是同一条主线的推论。另一处值得注意：1.5× 的通信代价被明确写在前头（不是藏到评估里），后文所有收益都要在这个前提下读。

---

## 2. 广义张量并行（§2）

### 2.1 一个线性层，两个输入

- 记号：线性层是 X（每 token 一行）与 W 之间的 GEMM；例子用 MLP block（h→h′ 再 h′→h，稠密模型常 h′ = 4h）。
- TP：参数沿隐藏维切 t 份（h→h′ 按输出列、h′→h 按输入行），区域末尾 all-reduce 汇总部分和；该 all-reduce 依赖前一个 GEMM 输出，要重叠只能拆小 GEMM [65, 66]，进一步降低算术强度。
- DP/CP：激活沿 token 维切 c 份，梯度每优化器步 all-reduce 一次（按桶归约时与反向重叠 [26]）；整序列→DP，切序列→CP（CP 额外要求 attention/state-space 层交换状态）。
- 两条轴独立作用在不同输入上，于是 n = t · c；但仍有**两类复制**：每个 TP 分片在 c 张 GPU 上各一份；t-group 内每张 GPU 持有相同的**边界激活**（如 MLP block 输入 X）。
- 消除复制的手段：边界激活沿 t-group all-gather = SP（把每区域的 all-reduce 换成 AG + RS）；参数沿 c-group all-gather = FSDP/ZeRO-3（前向、反向每个 microbatch 都 AG、用完释放，梯度 RS 回分片）。
- 细化粒度：参数只在 r 张 GPU 的 **weight group** 内切分/物化——每卡持久存 1/(t·r)，组内 AG 出完整 TP 分片（1/t）；c/r 个组各持一份相同副本，按 DP 方式每步同步梯度。t = 1 时 r = c 是 FSDP、r = 1 是 DP、中间是 HSDP [75]。
- **GTP 度** p = t · r（式 1）；例：GTP4 带 TP2（t = 2, r = 2）先把权重切成 2 个 TP 分片、每片再存 2 份 shard。r = 1 退化为 TP+DP，t = 1 退化为 FSDP/HSDP（表 1）。
- MoE：EP 的 dispatch/combine 两次 all-to-all 取代 TP+SP 的 AG/RS，但只传被路由掩码选中的 token；**EGTP** 把参数切分/物化用到专家权重（度 re，每卡存 1/re），稠密 GTP 与 EGTP 独立配置，router 等小参数保持复制。
- 长序列：序列可跨多个 weight group（图 2），权重 all-gather 仍留在各 weight group 内。

> 精炼：§2 的全部内容是**两张表 + 三个公式**：表 1 把五种并行归位到 (t, c, 是否物化激活, 是否物化参数) 四元组；式 1 给出 GTP 度 p = t·r，其中的 r 是这篇论文唯一真正新增的自由度——把"参数切分"与"参数物化"解耦成"切多少份"和"在多少张卡之间物化"。式 3 的 t* = sqrt(1.2·(h′/s)·(Bt/Bc)) 是最实用的决策式：每 GPU token 多推向 FSDP，token 少推向域内大 TP；其中 1.2 来自 γW = 1.5、γX = 1.25 的比值。

### 2.2 通信

- 计量口径：每 GPU 的张量元素数，一个 S token 的 microbatch，参数物化时取 r = c；γW、γX 是相对"不物化的 TP+CP"的倍数。
- 不物化：c-group 上 1 次梯度 all-reduce + t-group 上 2 次激活 all-reduce；参数物化把它换成 2 次参数 all-gather + 1 次梯度 reduce-scatter → γW = 1.5；激活物化用 SP 的 AG/RS 再加一次对 weight-gradient GEMM 输入的 AG → γX = 1.25（式 2）。
- r < c 时 per-microbatch AG/RS 留在 weight group 内，c/r 个副本额外每步 all-reduce 一次梯度；不同精度需按单元素字节加权；梯度累积会让参数 AG 对每个 microbatch 重复（除非以内存为代价跨 microbatch 保留已物化参数 [53]）。
- 只看带宽的通信时间模型：t* = sqrt(1.2 · (h′/s) · (Bt/Bc))（式 3，s = S/n）——每 GPU token 多把 t* 推向 1（FSDP），token 少则偏好 NVLink 域内大 t。
- 固定 s 时 TP 的单 GPU 激活量 ∝ t⁻¹（要吃掉 t-group 内 s·t 个 token 的激活）；MoE 每个 token 至多送到 k 张 GPU，单卡 EP 量 ≤ k × 自身 token 数，与 EP 组大小无关 → EP 组可以远大于 TP 组。
- 式 4 的重叠比：tGEMM/tAG = 2·se·Be_r / (b(1 − 1/re)·F)，权重规模 hh′ 被约掉 → 比值取决于**每专家 token 数** se；实践里 F 也随 GEMM 形状变。作者也承认模型忽略了重叠与 collective 延迟项。

> 精炼：这一节最重要的不是式 2 而是**式 4 的结论形式**：把 hh′ 约掉之后，"能不能隐藏 all-gather"只与每专家 token 数、all-gather 带宽、GEMM 吞吐有关。这条式子后来被反复用来解释所有"为什么某个模型/某个配置收益小"（DSV3 每专家 16,384 token 收益小；Internal-2T 10,240 居中；DSV4-Pro 8,192 收益大；5.7 消融、6.1 配置指南都回指它）。1.5× 的额外通信代价与式 2 的 γW = 1.5 是同一件事的两种说法。

### 2.3 内存

- 不做物化：单卡参数存储 2hh′/t、边界激活 Sh/c（张量元素数，不含中间激活）。
- 物化后：参数降到 2hh′/(t·r)，r = c 时 2hh′/n；激活降到 Sh/n。梯度切分跟随参数切分，分布式优化器把优化器状态切到全部 n 张 GPU。
- 峰值内存还要加上"已物化的参数"与"通信缓冲区"，其大小取决于 all-gather 提前多久发出（→ §3 的调度问题）。

> 精炼：§2.3 只有一段，但它交代了全文的代价结构：切分只决定"持久"部分，**峰值由调度决定**（视图 + 梯度缓冲区）。这句话是 §3 存在的理由，也是"为什么不能只谈切分度"的答案。

---

## 3. 参数重新物化的逐 GEMM 调度（§3）

### 3.1 调度问题

- 三个耦合问题：**P1** 计算—通信重叠（all-gather 要早于消费者、消费者不该等无关通信；融合 MoE 层里 GFC1 会被 GFC2 的权重拖慢；跨域专家参数要更长窗口）；**P2** 内存占用（每个视图持完整 TP 分片 1/t，与 r 无关；完整梯度要在缓冲区等 reduce-scatter）；**P3** collective 效率（小张量时启动开销主导，合并能摊薄但会拖慢早到的消费者）。
- 目标写得明确：**尽可能晚物化、最后一个读者结束即释放**。
- 现有 FSDP（PyTorch FSDP2 / MFSDP）：通过 module hook、默认单元是 Transformer block，block 首个 GEMM 等整块全部 all-gather；hook 伸不进融合算子，专家权重被切分时 GFC1 也要等 GFC2 的权重。更细的单元可行但需逐模型配置。
- 表 2 的对比轴：调度粒度（module / submodule / GEMM）｜何时发（C1）｜GEMM 等什么（C2）｜融合 MoE 层表现。

> 精炼：P1/P2/P3 三条本质上就是"通信重叠""内存峰值""collective 启动开销"的三角，任何 FSDP 调度都在这个三角里，区别只在调度单元的粒度。论文最锋利的一句是"hook 伸不进融合算子"——这不是配置问题而是抽象层次问题：只要调度挂载点是 module，GFC1/GFC2 就必然耦合，只有把挂载点降到 GEMM 才能分开。

### 3.2 消费者接口

- 每个读被切分权重的 GEMM 通过公共消费者接口取视图，不走 module hook（图 4）。
- 前向、激活重计算、dgrad 三类 GEMM 读 W；**wgrad 只读输入激活与输出梯度**，所以视图可在 wgrad 之前释放；随后消费者把权重梯度交回做 reduce-scatter。
- 一步的顺序固定为：**等自己权重的 all-gather 完成 → 发后面某个 GEMM 权重的 all-gather → 开始计算**；预取目标与合并分组由 §3.3 策略决定。
- 工程接口：TE 侧定义为 `DistributedWeight` 协议，MCore 的 `GTPShardedParam` 实现（§4）。

> 精炼：把"视图"作为接口而不是返回值，是这套设计能落地 CUDA graph 的关键（§4.4）：视图的生命周期由消费者显式请求/交回，才可以在图里保持固定地址并按读者结束释放。wgrad 不读权重这一点被单独点出，它在 §4.5.2 又出现一次（梯度直写缓冲区）。

### 3.3 调度策略

- **C1（何时发）**：稠密权重一条链、短前瞻——消费 Wi 时前向预取 Wi+1、反向预取 Wi−1；专家权重的 all-gather 更慢（跨域），GFC1、GFC2 **各自一条链**、提前预取下一个 MoE block 的对应权重，从而跨过本 block 剩余部分、中间稠密层与 EP token 交换。反向里先 dgrad 后 wgrad 且 wgrad 不读权重 → 在 dgrad 前发下一次 AG 可同时与两个 GEMM 重叠。
- **C2（等什么）**：每次 all-gather 后、后续预取入队前记一个完成事件，GEMM 只等自己的事件；FSDP2 也记事件但 hook 等整个单元。
- **C3（合并）**：喂同一 grouped GEMM 的本地专家权重合成一个 collective，GFC1 与 GFC2 分组；按专家单独 AG 要多次 collective，把 GFC1/GFC2 合一起又会耦合时机不同的消费者。
- 图 5 的四张示意：prefetch-to-use 窗口 / 反向 AG 与 RS 串行下的重叠 / 逐消费者等待 / 按 GEMM 合并本地专家。

> 精炼：C1/C2/C3 正好对应 P1/P2/P3 三条：C1 解决"发多早"（重叠 vs 内存），C2 解决"等什么"（消除无关等待），C3 解决"和谁一起发"（collective 效率）。三者不是并列的三个优化，而是同一个粒度下沉带来的三个自由度。注意 C2 的实现细节很轻（一个 event per all-gather，且记录在后续预取入队之前），这解释了为什么它单独就能在 DSV4-Pro 上造成 15.7% 的吞吐差异（§5.7）：省掉的是"等别人"的时间，不是省通信量。

---

## 4. 实现（§4）

### 4.1 GPU 分组与布局

- 四种组：TP group（持不同 TP 分片）、weight group（持同一 TP 分片的不同 shard）、replica group（持相同 shard）、CP group（共享序列）。架构见图 6：TE 通过 `DistributedWeight` 消费视图，MCore 管调度（C1/C2/C3）、权重与缓冲区、图重放，底座 PyTorch + NCCL。
- 每 TP 分片沿**行**切（PyTorch/TE 权重布局 `[out, in]` 的输出维）成 r 份；列并行层 TP 与 GTP 切同一维，行并行层 TP 切输入维、GTP 切输出维；梯度在 weight group 内 RS，DDP 跨副本同步，分布式优化器跨副本切状态。
- 小权重不切：KV 投影仅 512 行，MXFP8 下切 64 卡会被填充到 4 倍大 → DSV4-Pro 的运行把 KV 投影保持复制。
- 1M 长序列用 **q × m 布局**：每条序列在 m 个 weight group 内各占 q 张 GPU，等效 CP 度 qm（m 为"外层 CP 度"）；表 6 的 1M 配置取 r = q = 64、m = 2 → CP128 + GTP64，组内不再切 batch（r/q = 1），每卡存 1/64（单 128 卡组时是 1/128，即多用一倍存储换权重 AG 留在 NVLink）。
- 专家：EP group 放在一个 NVLink 域内（72 卡中取 64），EGTP 把专家权重切到跨域的 re 张 GPU 上、存储约缩 re 倍；代价是专家 AG 跨慢网，所以给 GFC1/GFC2 各留一整个 MoE block 的窗口。

> 精炼：4.1 揭示三个"placement 决策"，它们都不是算法而是拓扑约定：① 每步同步的权重 all-gather 必须留在 NVLink 域内（t·r 张 GPU ≤ 域内）；② EP 组也要在域内（dispatch/combine 有依赖）；③ 跨域的只能是"每步一次"的副本同步与"提前一整个 block 预取"的专家 AG。作者还明确把 KV 投影这类小权重留作复制——这是对 §2 公式的工程豁免：切分省的内存抵不上填充与 AG。

### 4.2 权重存储与通信缓冲区

- **低精度**（4.2.1）：MXFP8 / NVFP4 存 shard；优化器每步把更新后的 FP32 master 量化一次，all-gather 直接传量化 shard + scale（不会逐 microbatch 重新量化）；每份 shard 存行向（前向）与列向（dgrad）两种布局，每次 AG 只传所需布局。不降低梯度通信精度、master 与优化器状态（默认 FP32）精度。
- **对齐填充**（4.2.2）：MXFP8 要求行数为 32 的倍数、NVFP4 为 16（BF16 为 1）；式 5：d̃ = a·r·⌈d/(a·r)⌉、Δd = d̃ − d、dlocal = d̃/r。GEMM 只用逻辑行（前向/dgrad/重计算前裁掉填充并调整 scale、不反量化）；wgrad 只算逻辑行、写入零填充缓冲再 RS；checkpoint 只存逻辑行。作者称"填充只增存储与通信，不增计算"。
- 与 FSDP2 的差别：FSDP2 在不能整除时也填充但不对齐到低精度要求；TE 的 FSDP2 集成里不支持的 MXFP8 切分回退高精度，NVFP4 拒绝行数不被 16 整除的 shard。
- **对称用户缓冲区**（4.2.3）：不用 one-shot all-to-all（要每对端一个接收缓冲 + 本地 FP32 累加），而是把缓冲区注册为 NCCL 对称 UB，启用 NVLS reduce-scatter + 交换机内 FP32 累加。三件配套：按 weight group 的内存池注册（模型构建时完成、扩容自动注册）；LIFO 空闲表按（元素数, dtype, group）复用 + 释放时带完成事件、下一分配者等事件（无需设备级同步）；受支持的 wgrad GEMM 直写注册缓冲（省一次拷贝）。
- 两种注册档位：UB RS（只注册梯度 RS 输入）与 UB AG+RS（连存储 shard 与 AG 出的 TP 分片一起注册，AG 可经 NVLS/DMA 直接访问对端内存）。

> 精炼：4.2 是全文工程量最密的一节，也是"为什么别人复现不了 13.0 EFLOP/s"的答案：低精度 shard + 块对齐填充 + 对称 UB + 事件式复用，四件事任一不做，AG 就要么变大、要么变慢、要么内存峰值压不住。逻辑上最值得记的是式 5 的代价结构：填充随切分度 a·r 增长，所以**切分度不是越大越好**——这条在 §5.10 被量化为 14.3%/300%/700% 的表格。

### 4.3 预取链注册与初始化

- 用户用 `register_prefetch_chain(chain_name, weights)` 指定链；其余被切分权重由 MCore 分配到 §3.3 的默认链（稠密一条、GFC1/GFC2 各一条）；被复制权重不进任何链；同链权重必须同 group；grouped-linear 算子连同全部本地专家一起入链；同 group 的链可共享通信流（GFC1/GFC2 共享专家流，图 9(a)）。
- 首次前向记录每个权重的后继/前驱；反向沿前驱走；**激活重计算需要另一套顺序**（层逆序、层内 GEMM 正序，且只对重计算的层；例：Nemotron-3 Super 共享专家 layer 8 → layer 5，层内 FC1 先于 FC2），首次反向单独记录；重计算 AG 把行向布局写入自己的缓冲区（与 dgrad 用的列向布局分开）。

> 精炼：4.3 体现一个不那么显眼但很容易踩的坑：**前向顺序、普通反向顺序、重计算顺序是三条不同的访问顺序**，链的 next/prev 必须分别记录，否则 CUDA graph 重放时预取会指向错的权重。这也解释了为什么 §3.3 的"链"是一个一等抽象而不是一个 prefetch 参数。

### 4.4 全迭代 CUDA Graph

- 流程：warmup 建立预取顺序并预备可复用缓冲 → capture 把 GEMM、权重 AG、梯度 RS、累加连同 stream/event 依赖一起录下 → replay 保持逐 GEMM 等待与重叠；缓冲区跨 replay 地址不变、读者结束才复用；使用 UB 时缓冲来自 NCCL 注册池；DDP 的跨副本通信也入图（权重 AG 与前向重叠、梯度 RS 与反向重叠）；优化器 eager 或自己的图。
- 动态 MoE 路由：HybridEP [17] 与融合 grouped-expert kernel 预分配"每 GPU 共享给本地专家的 token 容量"，保存的激活放在同一预算的分页存储里 [71]；路由与 token 数仍动态，但 dispatch/专家计算/激活存储都用这份容量，无需主机侧调缓冲。
- 失败路径：路由超出容量或分页存储 → 丢弃本次、删除 graph、以 eager 重跑同一 batch（dropless dispatch、无分页），下一步重新捕获。

> 精炼：这一节的定位是"把调度成果保住"：没有全迭代 CUDA graph，逐 GEMM 的等待/预取依赖会被主机下发开销吃掉（本文模型里模型规模大、step 长，所以 launch 开销相对小，但在 S 小/P 多时它会变成主项）。值得学的取舍是失败路径的处理：**graph 不可用就退回 eager 并立刻重捕获**，把"动态路由的不确定性"限制在一步之内，而不是让整个训练步失败。

### 4.5 在切分权重上运行 AdamW 与 Muon

- AdamW：把每份存储 shard 当普通参数，优化器状态切到 c/r 个副本上 → 每卡持每权重 1/(t·r) · r/c = 1/n（即使 r < c）；被复制的权重其状态分布 GPU 数少 r 倍；裁剪用的全局梯度范数对每元素只计一次（去重、去填充行）；更新后再量化。
- Muon：每个矩阵的更新指派给一个"指派副本"（其 p 张 GPU 各持动量 1/p）；先用 padded 布局（按副本分组、填充等长→可用 reduce-scatter）或 compact 布局（省填充→用 all-reduce，DSV4-Pro 的 Muon 评估用 compact）；更新后权重 shard 每步跨副本 AG 一次。
- 三种 NS 执行方式：**复制式**（AG 动量、p 张 GPU 各算一遍，精确重现、p 不减少单卡 NS 量）｜**分布式**（每次 NS 迭代 all-reduce 一个 Gram 矩阵，方阵维小时通信最小）｜**按层切分**（贪心指派 NS home，打包 A2Av 送动量，类似 TorchTitan [62]、FlexShard [10] 的 owner 更新）。
- 数值：复制式为基准；分布式仅差浮点舍入；按层切分在默认 kernel 下**逐位一致**。
- 混合策略（图 13）：稠密矩阵少而大、层切分难均衡 → 每个矩阵用 cost model（形状、峰值算力、NVLink 带宽）在复制/分布式之间选；专家矩阵多且同形、易均衡 → 用按层切分（几次打包 A2Av 替代每次 NS 迭代的 Gram all-reduce）。

> 精炼：4.5.2 是本文唯一碰"优化器"的地方，它给出的判断很实用：**矩阵的"切分"与优化器的"整矩阵操作"冲突时，冲突解在"把更新指派给一个副本"**，代价是两次跨副本通信（梯度归约 + 权重 AG）。三种 NS 的排序也清楚：复制式最准最贵、分布式省内存但每次迭代通信、按层切分省算力但吃临时内存与负载均衡——这三个正好与 §2 的 P1/P2/P3 同构。

### 4.6 Checkpointing

- 走 MCore 分布式 checkpoint（基于 PyTorch DCP [50]）；每份 shard 记录自己在完整权重中的偏移 → 可用不同 TP/GTP/EGTP/DP 度加载；低精度权重以 BF16 保存；加载时为新区配置重新填充逻辑行，完全落在填充区的 GPU 只收到零。

> 精炼：这一节只有一段，但它是"把研究原型变成可用系统"的门槛项：**并行度可换**（offset 记录）与**填充可重算**（不把对齐 padding 写进 checkpoint）两件事必须同时成立，否则每次改配置都要重训或手工搬运。可在 §9 的"评估未覆盖项"里回看：论文没有报告换度加载的实测开销。

---

## 5. 评估（§5）

### 5.1 实验设置

- 硬件：GB300，4 卡/节点，每卡约 298 GB HBM；72 卡 NVLink 域，单卡 NVLink 900 GB/s；域间名义 100 GB/s/GPU。
- 软件：PyTorch 2.13、TE 2.19 开发版、CUDA 13.3、NCCL 2.31.2、Emerging Optimizers 0.3.1（Muon）。
- 基线：MFSDP [43]（MCore 0.20.0 开发基线的 commit 与模型特化补丁）、TorchTitan 中的 PyTorch FSDP2 [51, 54]、3D 并行（配方改编自 Megatron Bridge [40]，VPP 为虚拟流水线）；每次吞吐对比都匹配模型配置、GPU 数、序列长度、GBS、精度、激活 offload 与重计算策略。
- 默认口径：**随机初始化**、AdamW、MXFP8、**强制 MoE 负载均衡**（除非另说）；指标为 tokens/s/GPU 与 model TFLOP/s/GPU（不计重计算）；跨 Megatron/TorchTitan 用 tokens/s 因 FLOP 估算器不同；内存含 caching allocator 已保留部分，取采样 GPU 的最大值；exposed communication = 有通信 kernel 且无计算 kernel 的时间占比（反向 AG 另按"任一反向 AG 运行时间"为分母）。
- 模型：NT3-Nano（31.6B，正确性）、DSV3（671B，完整）、DSV4-Pro（1.6T，多用途代理）、Internal-2T（2T，内部模型，代理 55 层 / 完整 164 层）。

> 精炼：设置里有两处决定了后面所有数字的读法：**"随机初始化"**意味着所有规模实验测的是吞吐而不是收敛（收敛只在 31.6B 上验证）；**"强制负载均衡"**意味着专家路由是最理想的均匀情形，真实路由下每专家 token 数波动会让式 4 的重叠比变差。另外"内存含 caching allocator 保留、取采样 GPU 最大值"会让内存数字偏保守。

### 5.2 Loss 曲线

- NT3-Nano 训 158,900 步（约 1T token），158 个配对验证 checkpoint：GTP 与基线的验证 loss 平均绝对差 0.0022 nats、平均绝对相对差 0.16%。
- 两次 AdamW 运行都用 MXFP8；基线 = TP2 + EP32 @ 768 GPU，GTP = GTP8 + EP8 @ 256 GPU（同 GBS768）；GTP–Muon 曲线**没有匹配基线**，其更低 loss 不得归因于 GTP。
- 另有 EGTP 在 100B 与 500B 内部模型上得到匹配曲线（未给数字）。

> 精炼：这一节的结论只能读到"数值等价"这一层：0.0022 nats / 0.16% 说明 MXFP8 shard + 分片 AdamW 没有引入偏差，但它**不能**说明大规模收敛（Internal-2T 的运行是随机初始化的）。另外注意基线是 768 卡 3D、GTP 是 256 卡，两者并行度完全不同——loss 匹配是应然（数学等价），论文此处验证的是实现正确性而非效率。

### 5.3 规模上的吞吐

- Internal-2T 完整模型 @ 12,288 GB300：13.03 model EFLOP/s（1,060 TFLOP/s/GPU），PP1、MBS1、8K 序列、无强制负载均衡、Muon（动量 0.9、16 次 NS、Polar Express 系数）+ eager。
- 弱扩展（每 GPU 一条序列，GA1）：4,096 → 8,192 → 12,288 卡，单卡 1,079 / 1,084 / 1,060 TFLOP/s，效率 100.5% / 98.2%（摘要写 98%，同一数）。
- 强扩展（固定 GBS 12,288）：12,288 → 6,144 卡（GA 加倍）单卡吞吐 +9%，效率 91.7%。
- 扩展方式：只增加 DP 副本数，GTP64 / EGTP8 / EP64 固定。

> 精炼：13.0 EFLOP/s 是本文的旗标数字，成立条件要记牢：**PP1 + MBS1 + 8K + Muon + eager + 无强制负载均衡**，且是"内部 2T 模型"的 164 层完整版（此配置下论文称用 Muon 而非 AdamW，与 §5.1 默认口径不同）。一处口径待核对：文中称 NVLink 域为 72 卡、节点 4 卡，而 12,288 = 64 × 192，不是 72 的整数倍（12,288/72 = 170.67）【推论/我的判断，待向作者确认】，可能是实际按每域 64 卡使用（与 EP64/GTP64 一致）。

### 5.4 与 FSDP 实现的对比

- 对 MFSDP（256–1,024 卡，GA1，均 EP64）：256 卡时 1.05×（完整 DSV3）/ 1.25×（DSV4-Pro 代理）/ 1.21×（I-2T 代理）；全区间 1.05–1.55×；单卡内存低 4–13% / 13–16% / 7–11%。
- 弱扩展效率：GTP 98.0% / 98.2% / 98.7%；MFSDP 在 DSV4-Pro 仅 79.3%、I-2T 86.7% → 1,024 卡时 1.55× / 1.38×。
- 原因：MFSDP 的反向 hook 等整块（或连续两层）参数 AG；profile 显示 DSV4-Pro @256 卡时 GTP 反向 AG 暴露 20% vs MFSDP 80%，GTP 反向短 18.3%；MFSDP 暴露反向 AG 时间 0.34 s（256 卡）→ 1.26 s（1,024 卡），512 卡时跨步 390–932 ms 抖动，几乎全是等组内最慢 GPU。
- DSV3 收益小，因均衡路由下每专家 token 最多（16,384 vs 8,192 / 10,240）。
- 与 FSDP2 的匹配对比（DSV3 代理 @256 卡，MBS2/GBS512/GA1/EP64/64 路稠密切分、EGTP4）：GTP 8,862 vs 8,503 tokens/s（1.04×），183 vs 219 GB（低 16%）；量化 48 vs 22 ms（融合边界差异：TorchTitan Dist-MoE 把 EP 交换与量化含在专家 GEMM 内）、norm 15 vs 10 ms、elementwise 均约 71 ms。
- 配置不对等（原文自陈）：GTP 用 EGTP4，MFSDP 在 EP 之外不切专家权重（因此从不为专家 AG，GFC1 不等 GFC2）；TorchTitan 对未对齐稠密 shard 回退 BF16 AG。

> 精炼：这一节的说服力集中在一个 profile 数字上——DSV4-Pro 反向 AG 暴露 20% vs 80%，反向短 18.3%：这是 C2 机制的直接证据，不是间接推断。需要打折扣的两点：① 对 MFSDP 的对比里 GTP 多开 EGTP4，收益里混着"专家权重的收益"（MFSDP 既不切专家也不 AG 专家，因此其内存更高、但它的专家路径也少了一笔 AG 开销），纯调度收益应看 5.7 的消融；② MFSDP 的 1,024 卡抖动被归因于"等组内最慢 GPU"，这与 §5.4.1 的 hook 粒度是两个机制，论文未把它们分开量化。

### 5.5 与 3D 并行的对比

- 设置：DSV4-Pro 代理 @256–1,024 GB300；弱扩展每卡固定 4 条 4K 序列（256 卡时 GBS1K）；3D = TP1/PP4/VPP4/EP64（层数 8/8/7/7），GTP = GTP64/EGTP4/EP64；两者都全迭代 CUDA graph、核心注意力激活 offload、选择性重计算 MLA 上投影与 mHC [69]。
- 同 MBS 下 GTP 内存更低：MBS1 169 vs 191、MBS2 247 vs 285 GB（低 11% / 13%）；但 GTP 用 MBS2、3D 用 MBS1 做扩展对比（GTP 每步 2 个 microbatch、3D 每条流水线 16 个）时：1.27–1.31× 吞吐，**但内存多 29–48%**。
- 调 MBS 的方向相反：GTP 1→2 吞吐 601→944 TFLOP/s、内存 169→247 GB；3D 1→2 吞吐 743→**698**、内存 191→285 GB。
- 归因：单卡计算时间相近（GTP 2.3 s/步 vs 3D 各 stage 均值 2.1 s），但**末 stage 计算超均值 20%**，stage 0 有 29% 的步时间花在 PP 传输与对端等待（理想 bubble 仅 4.5% [35]）；GTP 无 stage 可失衡，step 短 20%（其 AG/RS 暴露 8% / 5%）。
- GBS 1K→8K（4K 序列，256 卡）：3D 最佳吞吐 +13%，GTP +3% → 优势从 26% 收到 16%，但每个 GBS 上仍更快；3D 改 MBS2 相对 MBS1 在 −5%~+1% 之间、多约 90 GB。

> 精炼：这一节的对比是"公平"的也是最容易被质疑的：作者按"同内存约束下各自调参"的口径把 GTP 的 MBS 提到 2、3D 留在 1，并明确承认 GTP 多用 29–48% 内存；而 3D 的劣势有相当部分来自**配方决定的 stage 不均衡**（8/8/7/7 层，末 stage 重 20%），不是 3D 并行的固有极限——若换成均衡切分，29% 的 PP 等待能掉到接近 4.5% 的理想 bubble，1.27–1.31× 会明显收窄【推论/我的判断】。作者也只说"stage imbalance kept 3D slower"，没有给出均衡切分的对照实验。

### 5.6 长上下文训练

- 设置：完整 Internal-2T @512 GPU，序列 8K→1M、CP 1→128，固定每步 4M token、每卡仍 8K；AdamW、GTP64/EGTP8/EP64/MBS1，强制均衡路由、eager。
- 结果：8K→1M，吞吐 1,258 → 883 TFLOP/s/GPU（−30%），step 5.1 → 35.8 s，1M 时 283 GB/GPU。
- 计算变重的来源：softmax 注意力 O(TL)，64K→1M 时长增 15.3×（长度增 16×），占 GPU 活动从 3% 涨到 64%（BF16），GEMM 时长变化 <5%。
- CP：64K(CP8)→1M(CP128) 总时长增 12.5×；1M 时 **99.8% 的 CP 时间无并发计算**（47.6% 与其他通信重叠）；外层 CP 使 KV/循环态交换跨 IB。
- 权重 AG：1M 时稠密 GTP 与 EGTP 总时长分别是 8K 的 1.3× / 1.7×（负载与 collective 次数不变）；原因是每个 EGTP8 组跨全部 8 个域、即跨 4 个 CP128 组，要等其中最慢的并共享 IB；增量暴露约 1 s / 35.8 s。

> 精炼：这节是全文最诚实也最有信息量的一节：GTP 让 1M 上下文"能跑"，但它自己的评估显示 **1M 时瓶颈已经不在权重 AG（~1 s）而在 CP（99.8% 暴露）与 softmax 注意力（64% 的 GPU 活动）**。这也意味着 §2.2 的式 4 那把尺子在长上下文里量不到痛处：CP 通信是依赖前序计算的（KV 交换），不能像参数 AG 那样提前发。若要继续做，方向是把 CP 自身的通信（KV、循环态）做成可分块预取的结构，而不是继续优化权重 AG【推论/我的判断】。

### 5.7 逐 GEMM 调度消融

- 设置：256 卡，GTP64/EGTP4/EP64/GA1；DSV4-Pro 代理（MBS2、GBS512、CUDA graph）与 Internal-2T 代理（MBS1、GBS256、eager）。
- 单去 C1 / C2 / C3：DSV4-Pro −12.2% / −15.7% / −8.3%；I-2T −4.4% / −2.7% / −3.4%。
- 全去：−19.8% / −5.9%；单项之和 36.2% / 10.5% → **收益不可相加**。
- C1+C2 去掉后再去 C3：DSV4-Pro 80.3% → 80.2%（"差异小到不重复运行无法分辨"）；I-2T 95.7% → 94.1%。
- 模型间差异的解释：I-2T 每专家 token 多 25%（10,240 vs 8,192），计算更容易覆盖通信（式 4）；作者也提示两模型与执行模式都不同。
- 定义澄清：无 C1 = GFC1/GFC2 共用一条专家链；无 C2 = 消费预取权重的 GEMM 还等该 AG 流上已排队的全部工作；无 C3 = 每专家单独 AG。

> 精炼：这节的数字要与 §1 的贡献表述对齐：引言写"分别快 4.6–13.9%、2.8–18.7%、3.5–9.0%"，本节给的区间正是两模型单去结果的上下界（4.4 与 4.6 相差 0.2 个百分点，属两模型区间的取整差）。最有信息量的一行是"不可相加"：C3 单独 8.3% 但在 C1+C2 之后几乎为 0（【推论/我的判断】C1 与 C2 摊薄的是同一笔"暴露 AG"，C3 只在粗粒度等待下才值钱），一处机制只该记一次。

### 5.8 在切分权重上的 Muon

- 256 / 512 / 1,024 卡，DSV4-Pro 代理，8K、GTP64/EGTP4/EP64/MBS1/GA1（GBS = GPU 数），动量 0.95、10 次 NS（DeepSeek-V4 系数），**CUDA graph 关闭**；每点一次运行。
- 混合 Muon 相对复制式 NS：token 吞吐 1.55× / 1.34× / 1.15×（随 GPU 数与 GBS 一起放大，优势递减）。
- 内存：256 卡时混合多约 23 GB；512/1,024 时两者相当（因为每 4 卡 weight group 分到的专家矩阵从 372 → 186 → 93，NS home 的临时缓冲缩小）。
- 机制解释：GPU 越多、副本越多（稠密 4/8/16、专家 1/2/4）→ 每副本更新的矩阵份额更小 → 每卡 NS 更新更少 → step 变短；也正因此混合方案相对优势收窄。

> 精炼：这节的数字要配两个限定读：① 只测组合配置，**未分离稠密（cost model）与专家（层切分）各自的贡献**；② 关掉了 CUDA graph、GBS 随 GPU 数放大，所以 1.55×→1.15× 的递减既是"副本多了 NS 总量摊薄"，也混着"GBS 变大使单卡计算更重"的因素。数学上的强证据是另一处：按层切分与复制式在默认 kernel 下**逐位一致**（§4.5.2），保证了这条优化不改变训练语义。

### 5.9 对称用户缓冲区

- Internal-2T 代理 @256 / 512 卡，eager；专家权重 RS 仍走 all-to-all、DDP 梯度不用 UB。
- 256 卡：UB RS / UB AG+RS 相对 off 吞吐 +4.0% / +4.4%，内存 243 → 193 / 192 GB（−20% / −21%）。
- 512 卡：两者均约 +5% 吞吐、−24% 内存（221 → 168 GB）。
- UB RS 拿到大部分收益，注册 AG 缓冲的额外收益很小；内存节省来自省掉 all-to-all 的接收缓冲。

> 精炼：这一节的价值是"给出一个便宜的大内存收益"：免费拿 20–24% 的显存（243→193 GB）几乎不改变任何调度逻辑，只改集合通信实现（NVLS + 交换机内累加）。同时它暴露了一个设计倾向——**内存数字的可比性高度依赖"是否用 UB"**，所以 5.4/5.5 的内存对比实际上是"GTP 用 UB，基线不用"。

### 5.10 切分粒度与填充权衡

- 表 7（TP1，MXFP8，仅算权重元素，不含 scale/优化器/缓冲）：GTP64 下 attention 输出投影与共享专家 FC2 均为 14.3%；DSV3 的 Q 下投影 33.3%（GTP128 时 166.7%）；DSV4-Pro 的 KV 投影（若切分）GTP64 为 300%、GTP128 为 700%。
- 计算：attention 输出投影 GTP32→GTP64 单卡存储元素 −43%，但填充负载 +14.3%；DSV3 的 Q 下投影若切分，GTP64 与 GTP128 每卡都只存 32 个对齐行 → 填充 33.3%→166.7%、collective 负载翻倍而存储不再降。
- NVFP4 在 GTP64 下可消除 attention 输出投影的填充，Q 下投影仍 33.3%。
- 专家侧：DSV3/DSV4-Pro 的被路由 FC1/FC2 在 EGTP2/4/8 下**零填充**（输出维可被 32×8 = 256 整除）——独立配置稠密 GTP 与 EGTP 的实际好处。
- 作者明确未运行 GTP128 与 NVFP4，表中带"if sharded"的行是反事实。

> 精炼：表 7 是全文唯一一张"负面结果"表，也是最有工程价值的一张：它把"切分度 ↑ = 省内存"这条直觉打破了——填充随 a·r 线性增长，KV 投影这种 512 行的小权重在 GTP64 下会膨胀 4 倍。由此得到的规则很具体：**先看形状再决定切不切，且稠密与专家要分开配度**（专家 EGTP≤8 天然对齐，稠密才需要宽切）。注意 14.3% 这类数字是**计算值**（原文表题即 "Calculated padding overhead"），论文未对其做端到端吞吐测量。

---

## 6. 配置 GTP 的经验（§6）

### 6.1 隐藏参数 all-gather

- 重叠预算由**每专家 token 数**定（式 4）：更大 microbatch、更长本地序列、更大 EP 度能提高 se；**梯度累积不能**（同时重复计算与 AG）；提高 EGTP 度 re 只让 1 − 1/re 缓慢趋近 1，re 的主要代价是跨域时 Be_r 低得多。
- 调度限制重叠：式 4 的高比值只是机会；关掉 C2 后 DSV4-Pro 降到完整 GTP 的 84.3%（token 数与 AG 量都不变，§5.7）。
- 内存限制 s 的增长：增大 s 抬高激活；增大 EP 可提高每专家 token 而不增输入 token，但改变 dispatch 缓冲与本地专家数，且 EP 在域内封顶（域大小）；预取权重也占内存、限制前瞻；重计算/offload 以计算或传输换内存。

> 精炼：这一节把 §2.2 的式子翻译成三条可执行规则：**（a）调大 s 或 EP 而不是调大 GA；（b）别把 EGTP re 当免费旋钮（跨域带宽掉一个量级）；（c）先确认调度能跟上（C2），否则式 4 的比值再高也白搭**。第（c）条被 84.3% 这个数字钉死，是这一节最有说服力的证据。

### 6.2 选择并行度与布局

- TP 度：式 3 给只看带宽时的最优；MoE 中 h′ 是**每个专家**的中间维而非专家数（这是很容易误用的地方）。
- 重新物化度：共同持有一个稠密权重副本的 t · r 张 GPU 应留在 NVLink 域内；专家可用跨域的大 re（有独立链 C1 预取，且不随 token 增长）；小权重按形状决定是否保留复制。
- CP 度：固定序列长度与 MBS 时增 CP 会减少每卡 token 与激活，但也减少独立 batch 划分 → 保持 GBS 需要更多 GA microbatch（重复权重 AG）；每个 GEMM 的 token 变少也会降计算效率；attention 后端要在更大 CP 组上通信。长序列时应按序列长度成比例增 CP（使每卡 token 与 microbatch 数不变）。
- EP/CP 布局：EP 留域内（72 卡域里 EP64）；CP 尽量留域内；CP 必须跨域时，稠密 weight group 仍留域内，此时 CP 与 EGTP 共享域间网络（§5.6 观测到 EGTP 等待）。

> 精炼：6.2 是"选型清单"，其结构完全由两条约束支撑：**每步同步的东西留在 NVLink，跨域只放能提前预取的（专家 AG）与每步一次的副本同步**；**CP 是有代价的旋钮（GA 增多 → AG 重复）**，只有序列长度真的变了才该按比例加。这两条如果被拿来审稿，会直接指向 §5.6 里 CP 与 EGTP 争域间网络的现象。

### 6.3 与流水线并行的权衡

- 内存：PP 与 GTP 都按各自度数减少参数与优化器状态；MoE 里大部分参数是专家权重，所以相关比较是 **PP 度 vs EGTP 度**；GTP 还按跨越 GPU 数缩激活，但多一份重新物化权重与梯度的固定缓冲；PP 有内存不对称（首 stage 要为"与 stage 数同样多的在飞 microbatch"保留激活，激活内存不缩）。
- 吞吐：PP 的主要开销是填充排空（被 microbatch 数摊薄，虚拟流水线用更小 chunk 缩短但增加点对点通信），还要求 stage 均衡（异构层模型更难，虚拟流水线更难）；GTP 的主要开销是权重 AG（贵，但可隐藏，取决于式 4）。
- 选择：激活内存主导、或每个 microbatch 有足够计算隐藏 AG → 单用 GTP；GBS 大到能摊薄填充排空且 stage 可均衡、或 AG 隐藏不掉 → 加 PP。
- 与 §5.5 呼应：GBS 增大时 GTP 相对 3D 的优势从 26% 收到 16%，但 stage 不均衡使 3D 在每个测过的 batch 下都更慢。

> 精炼：这一节把 PP 与 GTP 摆成"两个都有固定开销的旋钮"：PP 的开销 = 填充排空 + stage 均衡要求，GTP 的开销 = 权重 AG。结论其实很实用——**MoE 模型上 PP 度与 EGTP 度是同一份参数的两种切法，该比的是这两者而不是 GTP 与 PP 整体**。这也是全文唯一一处把"比较对象应该换成谁"讲清楚的地方。

## 7. 相关工作（§7）

- 统一切分抽象：GSPMD [70]、Mesh-TensorFlow [59] 用 sharding annotation + 编译器传播；Alpa [76] 联合搜索算子内计划与流水线 stage。GTP 与之同源，但聚焦"这个视角对**通信调度**意味着什么"，且把参数重新物化视作 GEMM 输入上的预处理（含融合算子内的 GEMM）、在 eager 框架里做高效。
- FSDP 实现：ZeRO-3 [57]、PyTorch FSDP [75] 按模块重新物化；MFSDP [43]、FSDP2 [53]、veScale-FSDP [67]、FlexShard [10] 暴露预取/分桶/分组控制；DeepSpeed ZeRO-3 按 traced 顺序预取 [8]。它们**共享按单元调度**，单元更细可缓解但要逐模型配置。
- 存储对齐与分组：veScale-FSDP（RaggedShard 布局 + DBuffer 视图）、FlexShard（存储对齐优化器归属、块对齐 FP8、owner 按参数个数均衡；GTP 按 Layer-sharded NS 的 NS 代价均衡）；MiCS [74]、ZeRO++ [64]、HSDP [75] 把 AG 限制在快链路子组。
- 3D 并行：其 PP 三个弱点（填充排空、stage 需均衡、每 stage 存多个在飞 microbatch 的激活）；PipeDream 用 profile 指导划分、Alpa 联合搜索、VPP 交错 chunk。
- 重叠 TP 通信：Wang et al. 分解 collective 与依赖计算、T3 硬件触发、FLUX kernel 融合、Domino 切片——都因为 TP 的激活通信依赖前序计算；GTP 的参数 AG 不依赖前序计算，无需拆计算即可提前发（这些技术仍适用于 t > 1 的激活通信）。
- MoE 并行：GShard/DeepSpeed-MoE/Tutel/MegaBlocks；本文实现基于 MCore 的 MoE Parallel Folding [28]（解耦 attention 与 MoE 层的并行映射），GTP 扩展为稠密/专家不同 re；MegaScale-MoE、COMET 的 EP 重叠与 GTP 可组合。

> 精炼：相关工作的定位有一句关键的自陈：GSPMD/Alpa 那条线做的是"标注 + 编译器"，GTP 做的是"**调度**"，并把参数物化当 GEMM 输入预处理。这解释了全文没有编译器、没有自动搜索、也没有 cost model 论文（只在 Muon 稠密 NS 上用了 cost model）——它的新颖性被明确放在"实例化到 eager 框架 + 融合算子内部"这一层，而不是抽象层。审稿时该追问的反而是：既然抽象层早已有 GSPMD，为什么不直接用编译器把这个调度求出来。

## 8. 结论（§8）

- 重申：五种并行 = GTP 特例（参数与激活都被切分、任一可重新物化）；把参数重新物化当 GEMM 一个输入的预处理（而非整个 block 之前的一步）→ 可按 GEMM 调度。
- 数字：Internal-2T 13.0 model EFLOP/s @12,288 GB300；256–1,024 卡上对 MFSDP 1.05–1.55×（三个 MoE 模型）、对调优 3D 配方 1.27–1.31×（DSV4-Pro 代理）。
- 结论未提"19.8% 消融""1M 上下文""Muon 1.55×"，也未提任何局限（局限散在 §5.4.1 的配置说明与 §6.3 的权衡里）。

> 精炼：结论的措辞与摘要几乎一致，唯一增量是把"按 GEMM 调度"这个因果链讲完整了（统一视角 → 预处理步骤 → 逐 GEMM 调度）。值得记的是它**没有写任何遗留限制**——而限制其实都在正文：MBS1/PP1/8K/eager 的 13.0 EFLOP/s、随机初始化的规模运行、对 MFSDP 的 EGTP 不对等、3D 基线的 stage 不均衡。

---

## 9. 深度分析（我的判断，非原文）

- **贡献**：不是新并行划分，是把参数 all-gather 重写成 GEMM 输入的惰性视图，调度单元由 block 降到 GEMM。依据：§3.1 表 2、§5.7 单去 C2 降 15.7%。【推论/我的判断】
- **打折扣**：对 MFSDP 的对比 GTP 多开 EGTP4、基线不切专家权重；对 3D 是 MBS2 vs MBS1，且 3D 受 8/8/7/7 层 stage 不均衡拖累；规模运行随机初始化、Internal-2T 未公开。依据：§5.1/§5.4.1/§5.5。
- **追问**：收益前提是每专家 token 多（式 4）且 AG 不依赖前序计算；1M 时 CP 通信 99.8% 暴露、softmax 占 64%，式 4 已量不到痛处。依据：§5.6。
