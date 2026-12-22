# ScaleWeave 阅读笔记

## 论文一页版总结

### 基本信息
- **标题**: ScaleWeave: Unified 2D Scaling for Large Model Training in Scale-up Domains
- **来源**: arXiv 预印本（arXiv:2612.04762v1，2026-12-03，cs.DC，cross-list cs.NI，arXiv 备注 "14 pages"，未标注投稿会议/期刊）
- **作者**: Zhiyi Yao、Leyi Ye（复旦大学未来信息技术学院）、Yuedong Xu（复旦大学计算机科学技术学院，ydxu@fudan.edu.cn）、Zizhong Chen（UC Riverside）
- **一句话**: 一篇"把 2D 并行做成可用系统"的工作：以 2D ETP 把 2D 扩展推到 MoE，用三原语抽象 + 通信代价 Top-k 约简让 Alpa 能搜 2D 配置，再补运行时重叠与跨行再均衡。

### 一句话标题
ScaleWeave：复旦提出 2D 扩展框架解决 scale-up 域并行不可扩展

### 主要观点
- scale-up 域扩到百卡后 1D TP 通信量不随 n 下降、1D EP 不均衡达 6.73×，加卡收益趋零
- 2D 扩展把通信限制在行/列，单卡流量 O(1/√n)；新增 2D ETP 将之推广到 MoE，含 IAS/NAS/ES 三 dataflow
- 三原语（MeshLayout/Dataflow/ParallelGroup）+ 通信代价 Top-k 约简接入现有规划器；运行时权重预取重叠 + 跨行热点专家再平衡
- [洞察] **它卖的是"配置空间"不是"通信算法"**：所有机制都是已知集合通信的重排，论文自己也承认创新不在新规划器；真正可迁移的是"用解析通信代价把 2D 配置剪枝到规划器能吃下的子空间"这套接法。

### AS-IS（研究背景、问题、现有方案的详细分析）
- 背景：scale-up domain（NVLink 72 卡 @1.8 TBps 双向、CloudMatrix 384 卡 @392 GBps/卡）把百卡级 GPU 放在一个高带宽域内，只有 TP / EP 这种吃带宽的并行才配得上它（§II）。
- 问题一（TP 的通信不省）：`T_TP = 2sbh·(n−1)/n`，单卡流量关于 n 是 O(1)——加卡只增轮次与启动开销；64 GPU 弱扩展扩展效率 15.2%、通信占比 52.1%（§III-A）。
- 问题二（EP 的不均衡）：`T_EP = 2sbhk·φ(n)·(n−1)/n`，φ(64)=6.73（30B Qwen3，128 专家），straggler 决定端到端时间，且大量 GPU 几乎收不到数据（§III-B）。
- 现有方案不足：2D TP（Optimus/SUMMA、MeshSlice、PrimePar）通信复杂度 O(1/√n) 但常数项 `5sbh` 大于 1D TP 的 `2sbh`，传统 8 卡域不足以抵消，故主流框架（Megatron、DeepSpeed）不支持或不做标准功能（§III-C）；**没有任何 2D 形式的 EP**；自动并行框架（Alpa、Unity）建在一维抽象上，表达不了 mesh+dataflow+嵌套组合；MoE 路由不均衡 + 变长训练让静态重叠流水线失效（§IV-A）。

### TO-BE（解决方案、效果、不足的详细分析 + 高价值研究点）
- 机制 1｜2D ETP（§IV-B）：(r,c) mesh，专家分布 r 行、每个专家在行内 c 卡上切分；四步 = 按列 All-to-All 分发 token → 按行 All-Gather 收专家权重 → 本地算 → 按列 All-to-All 送回；与 2D TP 之间插一次按列 All-to-All 的布局变换（流量 `sbh(√n−1)/√n`）。收益来源是把 token 分发的组从 n 缩到 √n，即 φ(n)→φ(√n)。
- 机制 2｜统一抽象与搜索（§IV-C）：MeshLayout `L(O,r,c,s_d,s_w)`、Dataflow `D(O,f)`（TP 的 LS/RS/OS + ETP 的 IAS/NAS/ES 同一接口）、ParallelGroup `G(O,L,D)`（嵌套）；评分 `T = T_comm + T_reshard`，每组只保留 Top-k 元组，物化为约束后交 Alpa 补全局决策（算法 1）。
- 机制 3｜运行时（§IV-D）：权重通信与上一层计算重叠、计算显式等待激活（依赖解耦，不依赖固定时间线）；跨行再平衡把最热 R（1~2）个专家的 token 在同列 GPU 间重分布。
- 效果：64 卡 CloudMatrix（Ascend 910）上弱扩展至多 1.53×、强扩展步时间至多 −40.6%（对 EP）/−70.6%（对 TP）、稠密 GPT 对 1D TP 至多 2.39×；通信占比 16.7% vs 52.5%/24.8%；搜索开销 −32.5%、前向时间 −24.4%；重叠 −6.5%/−7.3%；按行均衡 h=4096 时 −10.6%。
- 不足：基线只有 1D TP 与 1D EP，**没有 1D ETP**；单一 Ascend/UB 硬件；摘要数字取自不同实验；ES/NAS 的细节留给"补充材料"；未给 crossover n、未测显存峰值、未验证解析代价模型精度。
- 高价值研究点：① 把"解析通信代价剪枝 → 交通用规划器"做成可复用的 planner 前置层（推广到 3D/4D、异构域）；② 2D 行 = 独立 EP 组的结构还可用在专家摆放、动态复制、故障隔离上，论文自己留在 scope 外（§VI）。

## 论文基本信息（Phase 2 元数据）

### 论文来源
- **状态**: arXiv 预印本 (arXiv:2612.04762v1)，暂未标注投稿会议或期刊（arXiv API 的 `arxiv:comment` 仅 "14 pages"，无 journal_ref）
- **日期**: 2026 年 12 月 3 日提交；页脚写 "Manuscript created in November, 2026"
- **分类**: cs.DC（primary），cs.NI

### 论文标题
**ScaleWeave: Unified 2D Scaling for Large Model Training in Scale-up Domains**

### 作者与单位
| 作者 | 单位 |
|------|------|
| Zhiyi Yao | 复旦大学 未来信息技术学院（College of Future Information Technology） |
| Leyi Ye | 复旦大学 未来信息技术学院 |
| Yuedong Xu | 复旦大学 计算机科学与人工智能学院（College of Computer Science and Artificial Intelligence），ydxu@fudan.edu.cn |
| Zizhong Chen | University of California, Riverside |

**通讯作者 / 课题组**: 首页脚注仅为 Yuedong Xu 标注邮箱（ydxu@fudan.edu.cn），按 arXiv 惯例判定其为通讯作者（【推论/我的判断】：论文正文未出现 "corresponding author" 字样）；课题组为复旦大学计算机科学与人工智能学院 Yuedong Xu 团队，两位学生作者挂在复旦大学未来信息技术学院。Zizhong Chen（UC Riverside）为校外合作者。

### 致谢与资助
- **Shepherd**: 无（预印本）
- **致谢段**: 全文（逐页文本 + fulltext）检索 "acknowledg" 无命中，**本文无致谢段**
- **资助项目 / 计算资源**: 未声明（致谢段缺失，正文未提基金号或算力致谢）
- **AI 使用声明**: 无

### 论文摘要概述
论文先量化 1D TP 的通信瓶颈（单卡流量 O(1)、64 卡时通信占 52.1%）与 1D EP 的路由不均衡（64 卡 6.73×），指出 scale-up 域足够大时 2D 并行的 O(1/√n) 渐近优势会反超其更大的常数项。据此提出统一 2D 扩展框架 ScaleWeave：新机制 2D ETP 把 MoE 专家与权重挂到 mesh 行/列（IAS/NAS/ES 三 dataflow，含与 2D TP 的轻量布局变换）；以 MeshLayout/Dataflow/ParallelGroup 三原语表示 2D 配置，用通信代价 Top-k 约简后交 Alpa 全局规划；运行时做权重预取重叠与跨行热点专家再平衡。在 64 卡 CloudMatrix（Ascend 910）上，稠密与稀疏模型吞吐至多 1.53×、迭代时间至多 −40.6%。

### 四要素提取
1. **研究背景**: scale-up 域把百卡互联成高带宽域，TP/EP 是唯一配得上它的并行，但加卡后效率不升反降
2. **要解决的问题**: 1D TP 通信量不随 n 下降、1D EP 不均衡 6.73×；2D 并行缺 MoE 版本，也不可被自动框架搜索
3. **现有方案不足**: 2D TP 常数项 5sbh > 2sbh，8 卡域不足以抵消且主流框架不支持；无 2D 版 EP；框架只建在一维抽象上
4. **本文解决思路**: 2D ETP + 三原语抽象与通信代价 Top-k 约简（接入 Alpa）+ 依赖解耦重叠与跨行专家再平衡

### 章节结构（罗马数字一级标题 + 字母二级标题，IEEE 模板）
| 编号 | 标题 | 备注 |
|---|---|---|
| I | Introduction | 3 条挑战 + 3 项设计 + 3 条贡献 |
| II | Background | A. Scale-up domain；B. Intra scale-up parallelism |
| III | Motivation | A. Poor scaling of TP；B. Imbalance of EP；C. Opportunities: 2D scaling（含流量公式与 3 条挑战） |
| IV | System Design | A. System overview；B. 2D parallelism for MoE；C. Unified abstraction & policy（1) 三原语 2) 搜索策略 + 算法 1）；D. Runtime communication optimization |
| V | Evaluation | A. Setup；B. End-to-end scalibility；C. Parallelism configurations；D. Modular study（含表 I） |
| VI | Discussion | ETP 对比；静态规划 vs 动态再平衡 |
| VII | Related Work | 2D 并行；scale-up 域 LLM 训练 |
| VIII | Conclusion | 结尾误写 "SYSTEM" |
| — | References | 51 条，13–14 页 |

图 1–16、表 I、算法 1；正文 14 页（含 2 页参考文献）。

## 0. 摘要（中文概述）

scale-up 域把数十到上百块 GPU 用超高带宽网络连成一个通信域，但域内主力并行 TP / EP 的扩展性很差：TP 的通信量不随 GPU 数下降（单卡 O(1)），EP 受路由负载不均衡（64 卡时 6.73×）拖累。作者分析 2D TP 后指出，2D 并行的常数通信开销虽大，但单卡流量为 O(1/√n)，在足够大的 scale-up 域中会成为更可扩展的选择。基于此提出 ScaleWeave：新机制 2D ETP 把 MoE 的专家分发与权重切分放到 2D mesh 的行与列上（IAS/NAS/ES 三种 dataflow，并以轻量布局变换与 2D TP 协同）；统一抽象 MeshLayout/Dataflow/ParallelGroup 表示 2D 配置，通信驱动的 Top-k 约简把扩张空间压成规划器可兼容子空间，从而复用 Alpa；运行时以依赖解耦的权重预取重叠和跨行热点专家再平衡保住吞吐。64 卡 CloudMatrix 实验上吞吐至多 1.53×、迭代时间至多缩短 40.6%。

---

## 1. 引言（§I）

- **立论**: scale-up domain（NVLink / CloudMatrix 等）带来 TBps 级 GPU 间带宽，TP 与 EP 因为吃带宽成为域内主力；但实测两者随 GPU 数增长都不扩展——TP 受通信可扩展性限制，EP 受负载不均衡限制，单纯扩大域换不来成比例收益（§III-A/B）。
- **核心洞见**【论文明确陈述】: "1D 与 2D 并行的取舍在大规模下发生根本变化"——小域里 2D 因常数项吃亏，大域里其通信模式按行/列受限，越来越有利；且这一思路可推广到 TP 之外：可扩展并行应把通信重构到更低维 GPU 子组（§III-C）。
- **三重挑战 → 三项设计**（一一对应）: ① 2D 并行只服务稠密模型 → **2D ETP**（+ 与 2D TP 的轻量布局变换）；② 配置空间爆炸、现有框架表达不了 → **三原语统一抽象 + 通信驱动约简策略**，复用 Alpa 等既有搜索器；③ 静态方案好也可能被阻塞执行与路由不均衡拖累 → **依赖解耦重叠 + 跨行 MoE 再平衡**。
- **贡献**（作者自述 3 条）: 指出大 scale-up 域改变了 1D/2D 取舍；为稀疏模型设计 2D 并行机制（多 dataflow 重构专家/激活通信）；给出可用框架（抽象 + 自动搜索 + 运行时优化）。
- **精炼**: 本文的论证骨架是"用复杂度阶换工程投入"：不发明通信原语，而是把已有的 All-Gather / All-to-All 重新按行/列组织，再把由此产生的配置空间做成能被现成规划器消费的形式。引言里 1.53× / 40.6% 两个数字分别来自弱扩展与强扩展两个不同实验，后面第 §5 章才能看清口径。

## 2. 背景（§II）

### 2.1 Scale-up domain（§II-A）
- 定义：直接服务数十至数百 GPU 的超高带宽低延迟互连（脚注：也称 high bandwidth domain [9]），带宽以 TBps 计。
- 实例：NVIDIA NVLink 域至多 72 GPU、每 GPU 1.8 TBps 双向；CloudMatrix 以带光交换的高速内存总线互连，384 GPU、每 GPU 至多 392 GBps；AWS Trainium 2、Ironwood 等 superpod 把规模推到数百/数千 GPU。
- 与传统 DCN 的区别：以 GPU 为中心（图 1），因此原来"通信太密不敢用"的分布式执行机制（依赖大数据交换）变得可行。
- **精炼**: 这一节的用处是给出"域有多大"的量级约束——正是这个量级让 2D 的 O(1/√n) 有机会翻盘；同时也是后文 64 卡 CloudMatrix 实验床的前置说明。

### 2.2 域内并行（§II-B）
- 并行谱系：DP（All-Reduce 同步梯度）、TP、PP 组合成 3D 并行；MoE 加 EP；长上下文用 SP / CP 切序列。
- TP 的通信特征：权重切分，前反向各算部分激活，每层 TP 后一次 All-Reduce 同步输出，位于关键路径、对带宽高度敏感（激活体量大）。
- EP 的通信特征：同时切分权重与输入样本，每层两次 All-to-All 分发与回收激活，性能同样由激活传输主导。
- **精炼**: 作者把 TP/EP 归为"带宽富集型"并行，从而确立全文的问题域：在 TBps 域里谁的通信量能随 n 下降，谁就赢。这一节为 §3 的两个流量公式铺好了符号口径。

## 3. 动机：1D 为何不扩展、2D 为何能翻盘（§III）

### 3.1 TP 扩展性差（§III-A）
- 实验：Qwen-3 弱扩展，基线 Qwen-3 30B @4 GPU，模型随 GPU 数增长；64 GPU 时扩展效率仅 **15.2%**，通信时间占比达 **52.1%**（图 2）。
- 解析：MLP 两层线性层，第一层权重按行切、第二层按列切，只需一次 All-Reduce（MegatronLM）→ `T_TP = 2sbh·(n−1)/n`，单卡流量关于 n 是 **O(1)**：ring All-Reduce 虽带宽最优，但通信量不随参与卡数下降，且轮数随 n 增长带来启动开销。
- **精炼**: TP 的问题是"通信量不降反增轮次"，属于结构性缺陷，不是实现优化能补的；这正好留出"改变通信拓扑"的空间。

### 3.2 EP 负载不均衡（§III-B）
- 机制：EP 切分数据 + 稀疏权重，两次 All-to-All（分发激活 → 回收输出）；理论上 All-to-All 复杂度 O(1/n)，应比 TP 更好。
- 实测：`T_EP = 2sbhk·φ(n)·(n−1)/n`，φ 为最大/平均负载比；30B Qwen3 的 φ 随卡数急升，64 GPU 时 **6.73**（图 3a）；128 专家时意味着部分 GPU 几乎收不到数据，算力闲置。
- **精炼**: 论文把 EP 的失败归因于 φ(n) 而非集合通信本身——这是全文最关键的"可攻击点"论证：只要把 token 分发的组缩小，就能同时降 φ 和降通信范围，2D ETP 的设计动机由此而来。

### 3.3 机会：二维扩展（§III-C）
- **2D TP 机制**（图 4）：GPU 组织成 (r,c)、rc=n 的 mesh，权重/激活切成 W_{i,j}、A_{*,j}；每卡先按列 All-Gather 收 W_{i,*}、按行 All-Gather 收 A_{*,j}，再本地 GEMM 得 O_{i,j}。经典用 Cannon/SUMMA，新近用集合通信版矩阵乘避免频繁启动开销。
- **优势**：单卡计算量不变，但每次集合通信只涉及 r 或 c 卡；r=c=√n 时单卡流量 **O(1/√n)** vs 1D 的 O(1)。【论文明确陈述】"该优势来自重构分布式计算本身，而非提升 All-Reduce 的效率"。
- **为何以前没人用**：常数项更大——`T_2DTP = (5sbh + 8h²)·(√n−1)/√n`，激活项 5sbh 远大于 1D 的 2sbh；传统 DCN 的域通常只有 8 卡，抵不过这一劣势（图 5 给出 h=2048、immediate=768 的理想通信对照曲线）。
- **两条洞见 + 三项挑战**：大域改变了 1D/2D 取舍；"行/列受限通信"可推广到 TP 之外。挑战 = 缺 MoE 版 2D 并行 / 配置空间次优（dataflow × 拓扑 × 粒度耦合）/ 执行被阻塞（未调度传输与不均衡破坏重叠）。
- **精炼**: 全章的逻辑是二段论：1D 的通信复杂度不可救（TP=O(1)、EP=O(1)×φ），2D 的 O(1/√n) 只在 n 足够大时才净赢；论文用"8 卡域→百卡域"的硬件趋势把这个不等式翻转，这是本文最容易被审稿人追问（crossover 在哪）也最有说服力的一步。

## 4. 系统设计（§IV）

### 4.1 总览（§IV-A）
- 流程（图 6）：模型 + 目标域 → 构造 2D 执行空间（MoE 层 2D ETP、其他层 2D TP）→ 三原语表示 → 通信驱动搜索策略约简 → 交 Alpa 等现有规划器出静态方案 → 运行时重叠 + 跨行再平衡。
- **精炼**: "统一"体现在两处：机制层把稠密/稀疏放到同一 2D 执行模型，系统层把 2D 配置塞进既有规划器而不是另造一个。作者刻意把工程重心放在"兼容现有栈"上。

### 4.2 面向 MoE 的 2D 并行：2D ETP（§IV-B）
- 布局：mesh (r,c)，n=rc；M 个专家分布在 r 行，每行 M/r 个，每个专家在行内 c 卡上切分，GPU (i,j) 持有第 j 个分片；**激活只沿 batch 维切分**（与 2D TP 沿 b 与 h 切不同）。
- 四步（图 7，IAS 形式）：① 按列 All-to-All 把激活送到目标专家所在行 → ② 按行 All-Gather 收专家权重分片 → ③ 本地计算 → ④ 按列 All-to-All 把输出送回原 token 所有者。即 **token 分发/回收限列，专家权重通信限行**。
- 流量：`T_2DETP = 2sbhk·φ(√n)·(√n−1)/√n + 2M·h·h_e·(n−1)/n`，第一项是两次按列 All-to-All，第二项是按行 All-Gather 的专家权重；k 为每 token 激活专家数。
- **为何更均衡**【论文明确陈述】：EP 在全部设备上交换 token，2D ETP 把分发限制在 √n 的组内，参与者更少，且当组内分布更均衡时 φ(√n) 小于 φ(n)。
- **与 2D TP 协同**：注意力输出投影后 GPU (i,j) 只有沿 b、h 切分的激活，而 2D ETP 要 b-only 布局 → 插一次按列 All-to-All 的布局变换，使每卡持有 b/n 个 batch 的完整激活；变换流量 `sbh·(√n−1)/√n`；实现为异步集合通信，profiling 显示无明显额外同步开销，且只涉及组内部分 GPU。
- **显存**：单卡静态占用 (M_data+M_model)/n，与 1D EP / 1D ETP 相同；额外开销仅为布局变换缓冲区，可跨 transformer block 复用。
- 其他 dataflow：IAS 为基本形式，ES / NAS 细节"放在补充材料"（图 8 给示意）。
- **精炼**: 机制层的新意不在通信原语（都是 All-to-All / All-Gather），而在"把 EP 的两轮 All-to-All 拆成 列内分发 + 行内收权重"，从而在保留专家分片显存优势的同时把 φ 的粒度降到 √n。代价被移到两处：每层一次行内专家权重 All-Gather，以及一次跨层布局变换——本文对这两个代价只给了公式，没有单独的实测字节数/带宽占用对照。

### 4.3 统一抽象与搜索策略（§IV-C）
- 三原语：`MeshLayout L(O,r,c,s_d,s_w)`（设备 mesh 形状 + 激活/权重切分维度，例 `s_d=(0,rc,0)`、`s_w=(r,c,0)`）、`Dataflow D(O,f)`（哪些张量驻留、哪些通信）、`ParallelGroup G(O,L,D)`（嵌套组合的可组合单元）。
- mesh 形状决定行/列两个方向上的流量分配：例 2D TP 与 2D ETP 的按列流量分别为 `8h²/n²·(c−1)` 与 `2M·h·h_e/n·(c−1)`（【论文明确陈述】"mesh 形状直接决定两维通信均衡"）。
- dataflow 统一接口：TP 的 LS/RS/OS 与 ETP 的 IAS/NAS/ES 同一维度——ES 不传专家参数（权重主导流量时优），IAS 少搬激活（激活成为瓶颈时优），NAS 重新按列切分激活、计算前收部分专家、再用按列 All-Reduce 归并立即激活。
- 搜索（算法 1）：EXTRACTGROUPS 按共享 2D 配置分组 → 枚举 (L,D,G) 算 `T = T_comm(g,L,D) + T_reshard(g,G,L,D)` → 仅留 Top-k 进约简集 Ĉ → APPLYPRIMITIVECONSTRAINTS 物化为原图约束 → EXISTINGPLANNER（Alpa）定其余全局决策 → ASSEMBLE 合并。
- 作者对创新的自我定位【论文明确陈述】: "不是新的端到端规划器，而是统一的 2D 表示 + 让现有规划器兼容 2D 的约简策略"；收益来自把 2D 特有选择显式成原语，再在全局规划前用通信感知评分过滤。
- **精炼**: 这一节是全文最"系统"的部分：把 2D 并行写成 (layout, dataflow, composition) 三维配置项，用解析通信代价做剪枝，从而在不动 Alpa 的前提下扩大可搜索族。方法论上它是"代价模型作先验的搜索空间裁剪"，代价是剪枝质量完全取决于 `T_comm`/`T_reshard` 的解析模型精度——而论文没有单独评测该模型的误差（表 I 只给了端到端前向时间与搜索时长）。

### 4.4 运行时通信优化（§IV-D）
- **依赖解耦重叠**：观察是"相邻 2D 算子的关键依赖由激活承载，权重通信常与前序计算无关"（图 9，OS 2D TP 与 NAS 2D ETP 的连续两个线性层）。因此把第二层权重通信与第一层计算重叠，并显式把第二层计算推迟到通信完成。只依赖数据依赖、不依赖固定时间线 → 保守但鲁棒，可推广到 IAS/LS 等 dataflow 与变长训练/推理。
- **跨行再平衡**：每行是一个独立 EP 组、持有不同 token batch，故专家热度在各行之间差别大（图 10）；在标准 2D ETP All-to-All 之前，于**同列 GPU 间**插一次额外集合通信，把最热 R 个专家对应的 token 在行间更均匀地重分布；straggler 行大多至少含一个最热专家，故 R=1~2 即可。
- **精炼**: 两个机制都把"2D 执行的结构"当作免费信息用：行 = 独立 EP 组 ⇒ 可以跨行搬热点；列内 peer ⇒ 可以当再平衡的通信面。这比"重置规划器"便宜，也解释了为什么论文坚持静态规划 + 轻量运行时调整的分工（§VI 再次强调）。

## 5. 评估（§V）

### 5.1 测试床（§V-A）
- 硬件：64 GPU（**HiSilicon Ascend 910 NPU**），CloudMatrix [8] 提供；128 GB HBM/卡；UB 链路 7 端口 × 56 GBps/lane = 392 GBps 单向聚合带宽；UB 经 UB 交换机组两级 Clos；每 8 GPU + 4 Kunpeng CPU 一板（CPU-GPU 196 GB 带宽）。脚注：全文把所有 AI 加速器（含 NPU）统称 GPU。
- 软件：Megatron [11] + MindSpeed-LLM [43] + torch-npu [44]；npudriver 25.3.rc1.2、CANN 8.3.RC1。
- 模型：Qwen3（128 小专家）、Llama-MoE（8 大专家）、GPT（稠密），7B–32B。基线：1D TP、1D EP（正文口径为"主流并行策略及其组合"）。指标：吞吐（batch/s）与迭代时间，强/弱扩展。
- **精炼**: 评估平台是单一国产 NPU 域，且需要 MindSpeed/torch-npu 适配层才能跑——这决定了复现门槛与后文"通用 scale-up domain"主张之间的张力。

### 5.2 端到端可扩展性（§V-B）
- 弱扩展（每 GPU 参数量固定：专家的 immediate hidden size 与 attention head 数随 GPU 数等比例放大，图 11）: 全模型均胜基线；Qwen3 上 2D ETP 相比 1D EP 至多 **1.43×**；两个稀疏模型（Qwen3、Llama）相比 EP 与 TP 至多 **1.53×**；稠密 GPT 用 2D TP + 调 dataflow/重叠至多 **1.34×**；非方形 mesh 上优化 2D 配置再加至多 **1.15×**（图 12）。
- 强扩展（模型与数据固定，取能塞进 4 GPU 显存的配置，图 13）: 稀疏模型上 TP 与 EP 在大卡数下都退化（太多 GPU 参与通信、累积延迟不可接受），ScaleWeave 随卡数继续降时，相比 TP 至多 **−70.6%**、相比 EP 至多 **−40.6%**；稠密 GPT 相比 1D TP 至多 **2.39×**。
- 时间拆解（64 GPU Qwen3，图 14）: 通信占比 **16.7%**，1D TP **52.5%**、1D EP **24.8%**；按列通信耗时 > 按行（按行权重通信被重叠掉大部分）。
- **精炼**: 三个"胜"的口径需要分开看：1.43×/1.53× 是弱扩展吞吐（对上 EP），1.34× 是稠密模型（对上 TP），40.6%/70.6%/2.39× 是强扩展步时间。摘要的 1.53× 与 40.6% 就是取自其中两个不同实验，属"各取峰值"式报告。

### 5.3 并行配置的影响（§V-C）
- mesh 形状（48 GPU，IAS 2D ETP，图 15a）: batch 小时激活 < 权重，列数大的 mesh 更省时；batch=64 时激活可能大于权重，**(24×2) 相比 (1×48) 步时间 −20.9%**。结论：mesh 形状应按"激活 vs 权重谁更贵"来选（ScaleWeave 直接算通信负载选 mesh）。
- dataflow（保持 MoE 立即激活尺寸、增大 hidden，图 15b）: hidden 小时 IAS 更好（非 MoE 激活 < 权重与立即激活）；hidden 增大后 NAS 更好（只传立即激活与权重）。
- **精炼**: 这一节的真正作用是证明"配置维度是真实存在的、不该手写死"：同一机制在 batch 与 hidden 变化下最优 mesh / dataflow 会翻转，这正是 §IV-C 搜索空间的合法性来源。

### 5.4 模块化研究（§V-D）
- 搜索质量（表 I，16 GPU，以 Alpa 为底层规划器）: 与穷举候选搜索相比前向时间相当（MLP-L24：267.1 vs 261.1 ms；Transformer-L12：442.5 vs 434.9 ms），搜索开销低（428.1 vs 634.3 s；738.9 vs 1086.1 s → 至多 −32.5%/ −32.0%）；相比不做搜索，前向时间至多 −24.4%/ −16.6%。
- 通信重叠（图 16a）: IAS −**6.5%**、NAS −**7.3%** 步时间；削减幅度由权重传输占比决定；暴露出的按行传输显著小于按列。
- 按行负载均衡（图 16b）: hidden=4096 时步时间 −**10.6%**；hidden 较小时反而无效（额外按行 All-to-All 带来高延迟）。
- **精炼**: 三个模块的增益量级分别是 6–11%，远小于 2D 本身带来的倍数级差异——合理，因为它们是"锦上添花"；但表 I 只在 16 GPU、两种小模型形状上做，且与穷举的差距（267.1 vs 261.1 ms）说明 Top-k 剪枝确实丢了一点最优性，作者未讨论 k 的取值与敏感度。

## 6. 讨论（§VI）

- **与现有 ETP 的对比**（DeepSpeed-MoE、MegatronLM 的 EP+TP 组合）: 那些策略能降显存、支持分布式专家计算，但通信效率取决于数据摆放与执行模式；ScaleWeave 不引入"又一种固定组合"，而是把 mesh 布局与 dataflow 变成可搜索项，按通信代价选（原文此处有坏引用 "[?]"）。
- **静态规划 vs 动态再平衡**: 静态规划器定 mesh / 切分 / 专家摆放，运行时只调 token 分布、不改并行配置 → 不必反复调用规划器。**当前设计不做动态专家复制或迁移**（需要额外协调保证参数与布局一致），明确划在 scope 之外。
- **精炼**: §VI 是全文最像"限制声明"的地方，但只声明了"不做专家迁移"这一条；对评估维度（硬件单一、无 1D ETP 基线、无 crossover 分析）并未设 limitation 小节，属于本稿最明显的结构性缺口。

## 7. 相关工作（§VII）

- 2D 并行谱系: Optimus [17]（SUMMA 把 1D TP 变 2D）、MeshSlice [34]（2D GeMM 重设计以更好重叠，TPU）、Tesseract/PrimePar [48]/[49]、2D 专用 kernel 重叠 [50]；特定计算的 2D 算法如 Mesh-Attention [51]（2D tile 降通信计算比）。
- scale-up 域训练: Aqua [20]、NTP（非均匀 TP 缓解 GPU 故障放大）、InfiniteHBD [9]（OCSTrx 上编排 scale-up/scale-out 通信）、[52]。
- 定位差异: 前人做 kernel 级 2D 或特定硬件优化，本文做"通用 scale-up 域 + 演进模型（MoE）上的 2D 扩展并行及其可搜索化"。
- **精炼**: 相关工作把"2D TP 已被研究透"这一定位摆明——本文的差异化必须落在 MoE 与系统化上，这也解释了为什么贡献表述偏系统（抽象/搜索/运行时）而非算法。审稿视角看，与 MeshSlice/Optimus 的定量对比缺失（哪怕在同硬件、同模型下）是个空档。

## 8. 结论（§VIII）

- 结论: 大型 scale-up domain 从根本上更青睐 2D 扩展；ScaleWeave 通过把 2D 执行推广到 MoE、让配置搜索可用、提升运行时通信效率，使 2D 扩展成为实用的设计点。
- 原文瑕疵: 结尾主语写成 "**SYSTEM**"（疑似模板占位未替换）；图 16 的题注写成 "Poor scaling of TP communication"（与图 2 题注重复，明显复制错）；§VI 出现坏引用 "[?]"；多处拼写 `scalibility`/`wihtout`/`balacning`/`compuataions`/`consistsof`/`decreaseas`。
- **精炼**: 结论本身没有超出正文的新主张；这些编辑层面的瑕疵（占位名、错题注、坏引用、拼写）说明本稿是较早期的 arXiv 版本，引用其数字时应以正文表格为准。

---

## 9. 深度分析（我的判断，非原文）

**① 贡献在机制层到底是什么**
增量在"封装"不在"算法"。2D TP 是 Optimus/SUMMA/MeshSlice 的旧知识，LS/RS/OS dataflow 亦同；新点只有两处：把 EP 的两轮 All-to-All 拆成"按列分发 token + 按行收专家权重"（2D ETP，含 IAS/NAS/ES），以及把 2D 配置写成三原语后用解析代价 Top-k 剪枝、交回 Alpa。作者在 §IV-C 自认"核心创新不是新的端到端规划器"【论文明确陈述】。故贡献是把 2D 并行变成可被自动规划器搜索的配置族；收益机理仍是 φ(n)→φ(√n) 与 O(1/√n) 两个已有阶【推论/我的判断】。

**② 最该打折扣的地方**
评估面最薄。只在 64 卡 CloudMatrix（Ascend 910 + UB 两级 Clos）上测，未涉 NVLink 类域，通用性未验证；基线只有 1D TP 与 1D EP，缺 Megatron/DeepSpeed 的 1D ETP（EP+TP 组合）——而这恰是 §VI 花整段对比的对手，也无 3D 并行基线。数字口径上，1.53×（弱扩展吞吐）与 40.6%（强扩展对 EP）取自不同实验，正文另有 70.6% 与 2.39× 未进摘要；表 I 的 32.5% 与 24.4% 分别来自 MLP-L24 与 Transformer-L12 两行。

**③ 最该追问的失效点**
交叉点没交代。2D TP 的常数项 5sbh 是 1D 的 2sbh 的两倍半，论文只用图 5（h=2048、immediate=768）一条理想曲线说明"大 n 翻盘"，未给 crossover n，也未做同规模 1D/2D 对照。弱扩展还把 hidden 与 head 数随 GPU 数放大，等于同步放大激活量，为"2D 更省"造了有利条件。另外 2D ETP 每层多一次行内专家权重 All-Gather，只给 T 公式、未单测这笔流量；All-Gather 后全量专家权重的显存峰值也仅以"buffer 可复用"带过【推论/我的判断】。
