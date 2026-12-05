交换机侧排序能力受限下的"防乱序溢出"研究
——问题价值、已有工作、创新性与客户/友商价值评估（2026-11-29）

==============================
零、结论摘要
==============================
1. 问题真实，且切中"网络侧重排"路线的真实软肋。但你现在的表述有三处会被评审或客户当场
   质疑：缓存口径（整机 vs 每流）、时延差条件（空闲 CLOS 是 µs 级）、溢出后果（不是丢包，
   而是强制弹出退化为乱序）。修正后论证更硬，见第一节。
2. 已有工作比预想的近，且不是"边缘相关"：
   · 2004 年 Alcatel-Lucent 的专利 US7633861B2 就是"重排缓冲超过深度门限 → 向源端回压"，
     回压信息放在 cell 保留字段里；[52]
   · 还有一件美国专利标题直接是"在多路径单级交换拓扑中向重排节点分发并限速"，摘要明说
     目的是"减少重排所需缓冲容量"；[53]
   · 2026 年 11 月的 Rondo 已经在做"多路径控制器 + 包调度器联合控制乱序"，并明确指出
     "限制发送会浪费可用路径容量"。[59]
3. 因此创新性不能写成"首次提出"。可辩护的写法是"在 X 约束下，首次给出可保证的准入条件
   与跨厂商能力建模"。三个候选创新点与两个致命问号见第五节。
4. 客户价值真实，但目前是隐性需求。我下载并全文检索过的 3 份运营商/政府采购公告里，
   没有一份出现"乱序/排序能力/重排缓存"字样。运营商的需求走的是标准（中国移动 + 中兴
   在 IEEE 802.1 联合署名推进 switch-controlled PSR[61]）与企业标准，不走公开标书。
5. 商业价值排序：华为/中兴（要跟 NVIDIA 做差异化、又必须喊多厂商互通）> 白盒 NOS 与
   二线整机厂 > Cisco/Broadcom（他们已用 credit 结构性解决，采用动机最弱）。

==============================
一、先修正四个前提（这决定评审怎么看你）
==============================
前提 1：缓存到底多大？——"几十 MB"是整机口径，"几十 µs"是每流口径，两者不能混着说
· Tomahawk 5 的共享缓存公开口径有两个：渠道资料写 165MB[63]；开源整理认为约 83MB 且
  "未获 Broadcom 官方数据手册确认"[62]。Broadcom 未公开确认，引用时必须标注。
· 换算（我已逐项算过）：800G 端口 = 100GB/s，1MB ≈ 10µs，10MB ≈ 100µs，40MB ≈ 400µs。
  165MB 按 64×800G 均摊 = 2.58MB/端口 ≈ 26µs；83MB 均摊 = 1.3MB/端口 ≈ 13µs。
· 所以你的"几十 µs"在"整机缓存按端口均摊、且再按流细分"的口径下成立；但如果按"整机
  165MB 全给一条流"算，就是 1.65ms。评审一定会问"你说的是哪个口径"。
  → 建议统一表述为"每流可用重排窗口 W（字节）"，并给出 W = 每端口配额 ÷ 并发乱序流数。
前提 2：多路径时延差"轻易百 µs"——只在有排队或路径异构时成立
· IEEE 802.1 文稿的原话是：重排缓冲大小决定可容忍乱序深度；"在 CLOS 拓扑中，路径时延
  及其差异很小（微秒级），乱序深度可控"。[39]
· 也就是说：空闲、同构、等长链路的 CLOS，Δ 是 µs 级；只有拥塞排队、跨域长距、光电混合、
  多跳异构时才到百 µs–ms。
· 这不是坏消息，反而是你论证的支点：Δ 本身由排队产生，而降速会同时降低排队 → Δ 变小，
  于是"降速"对 W 的需求是超线性的（W ≈ λ·Δ(λ)）。这条耦合关系如果量化出来，就是你的
  理论贡献（见第五节 B）。
前提 3：溢出之后不是丢包，而是"强制弹出、退化为乱序"
· 802.1 文稿写的释放策略是：缓冲满或超时，就弹出最老的包交付给主机，并把期望序号前移。[39]
· 所以你的收益表述不能写"避免丢包"，要写"避免退化为乱序交付 / 避免触发端侧 NACK 与重传"。
  这个区别在答辩时很致命：说错一次，后面全被怀疑。
前提 4：真正的约束可能不是字节，而是表项数与超时
· 802.1 文稿明确：如果 egress 按源 IP/MAC 建流表，单个 ingress leaf 下 N 个 GPU 就要 N 条
  重排表项；改用 ingress switch ID 聚合后只要 1 条。[39]
· 也就是说，交换机侧排序能力是三维的：字节窗口、表项数（并发乱序流数）、超时窗口。
  你现在只建模了字节。多租户/多流场景下，表项往往先于字节耗尽。
  → 建议把"排序能力"定义成四元组：{W_bytes, N_entries, T_timeout, release_policy}，
    这也是你最自然的创新点（见第五节 A）。

==============================
二、（1）问题有没有价值？对客户（尤其运营商）
==============================
价值链路（这条要说清楚，否则客户听不懂）：
多路径喷洒 → 路径时延差 → 出口重排队列积压 → 超窗口 → 强制弹出 → 端侧看到乱序 →
RoCE NAK / Go-Back-N 重传 / 降速 → JCT 变长 → 有效算力（token/s、卡时）下降。

规模证据（说明这条链路值多少钱）：
· 中国移动 2026-2027（一年期）RoCE 交换机集采：1790 台，6 个标包，华为/中兴/新华三/锐捷/
  云尖五家中标；这是运营商第一次在集团层面单独为 RoCE 交换机开集采，覆盖 12.8T/400G/51.2T。[64]
· 同期"RoCE 交换机（大规模集群）"集采：2450 台，限价超 40 亿元，自主可控占 80%。[65]
· GSE 路线：2023 白皮书 → 2024-09 全套标准 → 2024-10 首标 → 2025-10 GSE 2.5（RDMA 全操作
  类型乱序接收）→ 2026-11 中兴 51.2T GSE 盒式。[1][17][18][6]

标准证据（比标书更能说明"客户认这个方向"）：
· IEEE 802.1 Nendica 的 PSR（Packet-level Spraying and Reordering）提案，署名是
  Jieyu Li（中国移动）与 Yao Liu（中兴），2025-11 全会材料，明确三种形态里
  "Switch-controlled：simple endpoint + advanced switch" 是他们要推的方向。[61]
· 同一系列 2026 文稿进一步给出重排缓冲、超时、overflow-action、计数器等管理对象。[39]
→ 运营商研究院不是"被动买方"，而是这个方向的标准化推手。这对你的选题是强背书。

招标证据（必须如实说）：
· 我下载并全文检索过的 3 份采购文件：河南政采数据中心核心交换机技术要求[22]、
  中国移动 2024-2025 新型智算中心采购公告[21]、中国移动 2026-2027 RoCE 集采公告[20]——
  均无"乱序/重排/排序能力"字样；技术条款集中在国产芯片、正交 CLOS、槽位、容量、
  M-LAG/VxLAN、无损。
· 结论：需求存在但未显性化。短期不要指望"标书里有一条乱序条款"，可行路径是
  ①进 GSE-N2N 的"网络健壮性"章节（YD/T 6991-2026 的范围里明确含"网络健壮性"[19]）；
  ②进运营商企业标准/技术规范书；③进互通测试用例。
· 另一个信号：GSE 首标（2024-10）两个标包由锐捷一家独中，说明现阶段"能交付 GSE"的
  厂商极少——运营商对"多厂商可选"的诉求是真实且迫切的。[16]

判定：
· 学术价值：中高（真问题、可量化、有标准轨道）。
· 客户价值：中高，但属于"性能与 TCO 的隐性需求"，不是合规性需求。
· 变现路径：不是卖盒子，而是卖"有效算力可用率"和"多厂商混插能力"。

==============================
三、（2）有没有人研究过？按"与你的距离"排序
==============================
最近的三件（必须正面处理，不能回避）：

1) US7633861B2，Alcatel-Lucent USA，2004-04-23 申请、2009-12-15 授权
   《Fabric access integrated circuit configured to bound cell reorder depth》
   原文摘要："It is determined whether a reorder buffer that is associated with a switch
   fabric exceeds a depth limit. In the event that the reorder buffer exceeds the depth
   limit, backpressure with respect to a source associated with the reorder buffer is
   sent. In such cases source based back pressure information is included in a reserved
   field in a cell that is being sent into the switch fabric."
   还有一条：按分类（classification）决定是否创建重排缓冲。[52]
   → 与你的"感知排序能力 → 调源端"几乎同构。差异：作用域是设备内（fabric access IC），
     手段是回压（backpressure）而非端到端速率控制，没有网络级能力建模。

2) US10367751B2《Distributing and rate limiting packets among multiple paths in a single
   stage switching topology to a reordering node》
   检索摘要原话："One problem with reordering is that unequal congestion in the fabric can
   cause the reordering buffers to become quite large. Disclosed herein are disciplines for
   reducing the amount of reordering buffer necessary to reorder packets..."[53]
   → 与你的"rate-based"最接近：为了减少重排缓冲而做"分发 + 限速"。注意：正文未取到
     （Google Patents 在本网络持续超时），受让人与权利要求范围未确认，这是我这份评估里
     最大的证据缺口。

3) Rondo（arXiv 2611.04594，2026-11-03）
   原文："We identify two fundamental sources of packet reordering: transient inter-path
   queueing differences caused by control dynamics, and persistent path-delay differences
   due to path heterogeneity." 解法是"joint design of a multipath controller and a packet
   scheduler"；并明确批评现有做法："Existing transports either prioritize throughput
   without controlling packet reordering, or mitigate reordering by restricting
   transmissions, which leaves available path capacity unused."[59]
   → 同问题、不同解法，而且是对"rate-based"最有力的反证。你必须回答"降速浪费的容量"
     与"溢出导致的损失"哪个更大。

次近的（说明这个方向已经很拥挤）：
4) QDAPS / CN116708280B：按每条路径的排队时延选路，并按"乱序度容忍"设组间隔。[54]
5) CN113746751B：探测包按发送顺序编号，按探测结果调发送速率以避免乱序。[55]
6) CN118381771B：基于交换机的 RDMA 数据流在网重排序（2024-08 授权）——交换机直接做重排，
   绕过"约束源端"路线。[56]
7) CN111953618B：多级并行交换架构下的解乱序。[57]
8) CN119155000A（北邮）：逐跳缓存 + 序号 + 丢包请求；"调沿途 buffer"的相邻思路，
   但目标是可靠性而不是重排。[58]
9) Themis（APNet'25）：源 ToR 打 PSN 喷洒，目的 ToR 分析 OOO 触发的 NACK，拦掉无效 NACK、
   放行有效 NACK——用交换机侧动作消除"乱序误判为丢包"。[60]
10) ConWeave（SIGCOMM'23）：目的 ToR 在网重排，P4/Tofino2。[35]
11) 经典 resequencing buffer 理论：load-balanced switch 的重排缓冲界、worst-case
    resequencing、finite buffer 下的丢包分析——"缓冲大小 vs 乱序界"早有解析结果。[44]

标准与产品侧：
12) IEEE 802.1 PSR：已定义 switch-controlled 喷洒+重排、flow 聚合（devID）、
    per-packet / packet-group 两种 SN、重排缓冲/超时/overflow-action 管理对象。[61][39]
    但在我读到的文稿里，没有"向对端通告排序能力"的信令——这是空白。
13) DDC/DSF 的 credit：入口 VOQ 向出口申请 credit，出口按缓冲可用量授权[45][34]；
    Broadcom 的表述是"cells are sprayed ... reassembled at the destination switch"[28]。
    → 这等于"用准入控制结构性保证不溢出"，在你的适用域之外已经解决了问题。
14) 华为 AR 系列有 `packet reorder-wait` 命令（报文重组等待时间，默认 100ms，另有抖动
    时间）——厂商已有"重排等待"旋钮，但仅检索摘要可见，页面未取到。[66]

相似性结论（直接回答）：
· "感知重排缓冲余量"：有先例（US7633861，设备内）。
· "按重排能力限速源端"：有先例（US10367751 标题与摘要；CN116708280B/CN113746751B 的
  变体是按探测/排队时延调节）。
· "调整沿途可用 buffer"：没有完全对应的专利，但 CN119155000A 的逐跳缓存、以及各厂商的
  动态 buffer 分配（MMU/alpha）已经很成熟，属于"工程组合"而非新机制。
· "三段组合 + 跨厂商能力建模 + 可证明的准入条件"：我没有检索到完全相同的方案。
  → 这是你的空间，但很窄，必须精确界定。

==============================
四、（3）创新性与价值：三个可辩护点 + 两个致命问号
==============================
可辩护的创新点（按可发表性排序）：

A. "排序能力"的可观测化与信令化（最像新问题）
   把能力定义成四元组 {W_bytes, N_entries, T_timeout, release_policy}，并设计一种
   "能力通告/遥测"（例如随路带在 INT 或 PSR-TAG 里，或走带外 telemetry），让源端/控制器
   知道沿途最弱的那台设备的窗口。
   证据支撑：802.1 只定义了本地管理对象与计数器，没有对端通告机制[39][61]；
   表项聚合问题（devID）也说明"能力"不只是字节[39]。
   风险：需要改交换机实现，落地门槛高；但作为"测量+建模"的学术工作完全成立。

B. 速率与路径时延差的耦合：W ≈ λ·Δ(λ)（最有理论味）
   降速同时降低注入量和排队时延差，所以所需窗口对 λ 是超线性的（若 Δ 与利用率相关，
   指数可能接近 2）。如果给出解析式或实测曲面，就是与 Rondo 的分水岭：
   Rondo 说"限速浪费容量"，你可以说"在 W 受限的可行域内，限速是唯一不溢出的解，
   且边际代价远小于溢出后的重传代价"。这句话能不能站住，取决于你的实验。
   注意：这是"判断+待验证"，不能当结论写。

C. 三变量联合优化（rate + buffer + path）
   现有工作多是两两组合（Rondo：rate+path；QDAPS：path；credit：rate+buffer 但私有）。
   把三者放进一个约束优化，给出可行域边界，是工程上最有用的贡献。

两个致命问号（评审一定会问）：
Q1. "为什么不直接用 credit？"（DDC/DSF 已结构性解决）
   → 你必须把适用域写死：不改网卡、不改芯片、多厂商混插、存量 51.2T 设备、
     跨域（DCI/多 DC）。这五个条件同时成立时，credit 不可用。
Q2. "降速损失 vs 溢出损失，谁大？"
   → 必须有对照实验：ECMP、flowlet、packet spray + 无保护、ConWeave、Rondo（仿真）、
     你的方案。指标：JCT、有效吞吐、溢出率、重传率。没有这组数据，"保证不溢出"会被
     认为是"用吞吐换指标"。

建议的主张措辞（避免被拒）：
"现有工作分别在设备内（US7633861）、传输层（Rondo）、交换机在网重排（ConWeave/
CN118381771B）三个层面处理乱序，但缺少在'异构、多厂商、端侧不可改造'约束下，
对交换机排序能力进行建模并给出可证明准入条件的方法。本文首次给出 W(λ,Δ,N) 的…
与保证不溢出的速率/缓冲联合控制。"
——把"首次"限定在"约束+对象"，不要限定在"机制"。

==============================
五、（3.1）对主流运营商的价值：唯一性不成立，但"约束交集"成立
==============================
· 不是唯一方法。至少五条替代路线：credit 私有 fabric、NIC/DPU 重排（UEC/DDP）、
  按排队时延选路（QDAPS）、加大重排缓冲（换芯片）、超时释放（802.1 的 graceful
  degradation）。任何"唯一实现"的说法都会被现场打掉。
· 可以说"在约束交集下不可规避"：不改网卡 + 不改芯片 + 多厂商混插 + 存量设备 +
  跨域。这五条同时成立时，其余四条都不可行，只剩"约束源端 + 调缓冲"。
  这个论证比"唯一"稳得多，也更符合运营商的真实处境（GSE 明确要"多厂商互通"，
  首标就是锐捷独中，说明他们最怕被单一厂商锁定）。
· 利润角度：运营商卖的是有效算力（卡时/token）。重排溢出 → 重传与降速 → 有效算力下降。
  把"乱序溢出率"做成可承诺的 SLA 指标（例如 <1e-6）确实能支撑溢价，但这是"提升可用率"，
  不是"利润最大化"的直接证明。别过度包装，否则会被财务口径问穿。
· 标书需求：无显性条款（已逐份查）。可行路径：GSE-N2N 的"网络健壮性"章节 →
  企业标准 → 互通测试用例 → 集采技术规范书。这条路径通常要 12–18 个月。

==============================
六、（3.2）对 Cisco/Broadcom 等友商的价值：采用概率低，别把商业假设建在他们身上
==============================
· Cisco：Nexus 9500 R 系列是 cell fabric + 出口线卡重组[45]；Silicon One 的 DSF 是整包
  喷洒 + egress 重排[23][25]。两者都靠 VOQ + credit 保证不溢出。你的方案对他们是"重复
  实现"，而且会削弱"只有私有 fabric 才做得到"的叙事。
· Broadcom：Jericho 的 DDC 用 credit[28][33]；Tomahawk 明确"包序不变"[28]——不需要重排。
  你的方案对 TH 系列无价值；对 Jericho 系列是把其私有 credit 机制"标准化"，商业上不利。
· 真正可能采用的人：
  ① 白盒 NOS / 开放网络厂商（DriveNets、IP Infusion 这类），他们没有私有 fabric，
     需要"标准以太网也能安全喷洒"的卖点；
  ② 二线整机厂（用 TH5/Jericho 但缺 DDC 能力）；
  ③ 做 telemetry/调度的芯片或网卡厂（把"排序能力"做成可观测特性）。
· 如果一定要挂到友商功能上：把它做成"spraying 功能的窗口自适应子特性"（增量特性），
  采用门槛低，但价值也小，且容易被厂商自己下一代芯片"顺手做掉"。

==============================
七、（3.3）对华为的价值：最匹配，但只能作为 GSE-N2N 叙事 + 运维特性
==============================
· 匹配点：
  - 华为同时有 CE16800 的变长信元交换 + 动态选路 + VoQ[47]、NGSF 的出线卡信元重组[12]、
    NPLB-ER 的端侧重排[11]，以及 GSE 产业联盟身份。
  - 你的"网络侧重排 + 端侧零改造"正好落在 GSE-N2N 的叙事上（GSE 的端侧版本是 E2E，
    要换/改网卡；N2N 不改端侧）。这也是对 NVIDIA（Spectrum-X 要求 SuperNIC DDP[37]）
    最直接的差异化点。
· 边界：
  - 华为自家 fabric 已用 credit 保证不溢出，不需要"防溢出"。能打动它的是
    ①多厂商互通（GSE 2.0 已完成多厂家互通测试）；②存量网络；③"排序能力可观测"的运维特性。
  - 华为在该领域专利活跃（例如 RDMA 数据传输方向的在审专利 US20240275740A1，仅检索可见），
    进入时要评估其专利组合与规避设计。
· 是否已写入解决方案材料：无法证实。可行路径是"互通测试用例 → 企标 → 解决方案"，
  不宜假设它会作为主推卖点。

==============================
八、如果我是评审，会问你的 6 个问题（建议提前做成实验）
==============================
1. "排序能力"怎么在线测量？测量本身要不要打断业务？误差多大？
2. 字节/表项/超时三个维度怎么归一成一个可比较的 W？
3. 降速的代价曲线是什么？与 credit 方案相比 JCT 差多少？
4. 多厂商能力不对等时，按最弱设备（weakest link）约束会不会过度保守？
5. 溢出后的"强制弹出"你算不算失败？你的成功率指标怎么定义？
6. 与 ConWeave / Rondo / Themis 的 head-to-head 数据在哪？

==============================
九、建议的最小可行研究（3 个月能出第一组数据）
==============================
· 平台：1 台可编程 ToR（Tofino/Trident）+ 2 台支持 PFC/ECN 的交换机 + 4–8 张 RDMA 网卡；
  或直接在 DDC 测试床（若有）上做"注入速率可调"的实验。
· 自变量：注入速率 λ、路径时延差 Δ（用不同长度/不同队列深度构造）、并发流数 N。
· 观测量：所需窗口 W_required(λ,Δ,N)、溢出率、强制弹出率、JCT、重传率。
· 产出：一张 W–λ–Δ 曲面 + 一个准入条件（形如 λ·(Δ+ε) ≤ W_eff），并给出保守系数。
· 对照：ECMP、flowlet、packet spray、ConWeave、Rondo（仿真）。
· 论文主张：不是"又一个负载均衡"，而是"重排窗口受限下的可行域与准入控制"。
  这个定位比"我优化了 spraying"高一个层次，也不容易被 Rondo 覆盖。

==============================
十、未证实清单（这份评估的证据边界）
==============================
1. US10367751B2：正文未取到（Google Patents 在本网络连续超时），只有标题与摘要片段；
   受让人、申请年、权利要求范围均未确认。这是最大缺口，建议你用学校/公司网络或
   Patentics/Incopat 补齐。
2. CN118381771B：申请人未确认（Google Patents 超时）。
3. CN113746751B / CN116708280B / CN111953618B：仅读到 Google Patents 摘要字段，
   未读全文权利要求。
4. 华为 AR `packet reorder-wait`：仅检索摘要，页面 0 字节。
5. Tomahawk 5 缓存：83MB（开源整理，标注未获官方确认）vs 165MB（渠道资料），
   Broadcom 未公开确认。
6. 招标文件：河南[22]、移动 2024-2025[21]、移动 2026-2027 RoCE[20] 三份已全文检索；
   超节点公告、紫金山实验室公告未取到全文，未计入"已查"。
7. "802.1 没有能力通告信令"是基于我读到的 3 份文稿（1-24-0007、1-25-0020、1-26-0048），
   不代表 802.1 全部文档。
8. 华为 US20240275740A1 仅检索可见，未读正文。

==============================

Sources:
[1] http://221.179.172.81/images/20230509/69801683620773612.pdf — 中国移动研究院《全调度以太网技术架构白皮书》（2023）
[6] https://zte.com.cn/content/zte-site/www-zte-com-cn/china/about/news/20261112C1.html — 中兴通讯：业界首款全面支持GSE的51.2Tbps盒式交换机（2026-11-12）
[11] https://info.support.huawei.com/info-finder/encyclopedia/zh/detail?action=queryEntityDetail&keyword=NPLB-ER — 华为 Info-Finder：什么是 NPLB-ER
[12] https://e.huawei.com/cn/blogs/enterprise-networking/campus/brand-new-campus-network-engine — 华为：CloudEngine S12700E 的 NGSF 信元交换架构
[16] https://finance.sina.com.cn/tech/roll/2024-10-18/doc-incsxqvm2062408.shtml — C114/新浪：中国移动GSE首标花落锐捷网络（2024-10-18）
[17] https://m.c114.com.cn/w118-1274916.html — C114：中国移动发布GSE全套标准及首套商用设备（2024-09）
[18] https://finance.sina.com.cn/roll/2025-10-13/doc-inftucqf2788423.shtml — 新浪：中国移动发布GSE 2.5版本标准（2025-10-12）
[19] https://hbba.sacinfo.org.cn/stdDetail/bf40ed9df854764ecac2d61274b3351401d40a2fbf2e5d737a25cbc4e4fdbbd4 — 全国标准信息公共服务平台：YD/T 6991-2026《全调度以太网总体技术要求》
[20] https://www.ggzy.gov.cn/information/deal/html/b/0067/0101/20260227/0067eb23087856b84e09bc543d437631c7a5.html — 全国公共资源交易平台：中国移动2026-2027年RoCE交换机集采招标公告
[21] https://zhengxin-pub.cdn.bcebos.com/tender/2398372a308872b5a61b04bc0faec4c2/%E4%B8%AD%E5%9B%BD%E7%A7%BB%E5%8A%A82024%E5%B9%B4%E8%87%B32025%E5%B9%B4%E6%96%B0%E5%9E%8B%E6%99%BA%E7%AE%97%E4%B8%AD%E5%BF%83%E9%87%87%E8%B4%AD_%E6%8B%9B%E6%A0%87%E5%85%AC%E5%91%8A.pdf — 中国移动2024-2025年新型智算中心采购招标公告（白盒交换机60台）
[22] https://zfcg.henan.gov.cn/cmsweb35rc67w/henan/rootfiles/2026/07/02/f3b435e426cf4691aed860952eaa971f.pdf — 河南政府采购：数据中心核心交换机技术要求（国产芯片/正交CLOS）
[23] https://www.cisco.com/c/en/us/solutions/collateral/silicon-one/evolve-ai-ml-network-silicon-one.html — Cisco：Evolve your AI/ML Network with Cisco Silicon One
[25] https://www.ciscolive.com/c/dam/r/ciscolive/global-event/docs/2025/pdf/BRKMSI-2001.pdf — Cisco Live BRKMSI-2001：Silicon One 架构（2025）
[28] https://docs.broadcom.com/doc/Unleashing-the-Power-of-AI-ML — Broadcom《Unleashing the Power of AI/ML》白皮书
[33] https://drivenets.com/wp-content/uploads/DriveNets_9300F_Datasheet_Sep2026.pdf — DriveNets DN-9300F 数据手册（双 Ramon3、信元交换）
[34] https://engineering.fb.com/2025/10/20/data-center-engineering/disaggregated-scheduled-fabric-scaling-metas-ai-journey — Meta Engineering：Disaggregated Scheduled Fabric（2025-10-20）
[35] https://www.comp.nus.edu.sg/~lijl/papers/conweave-sigcomm23.pdf — ConWeave（SIGCOMM 2023）论文PDF
[37] https://developer.nvidia.com/blog/powering-next-generation-ai-networking-with-nvidia-supernics — NVIDIA：Spectrum-X 自适应路由与 SuperNIC DDP
[39] https://mentor.ieee.org/802.1/dcn/26/1-26-0048-00-ICne-follow-up-discussion-of-switch-controlled-packet-level-load-balancing-plb-from-in-network-reordering-perspective.pdf — IEEE 802.1 Nendica：交换机控制PLB与在网重排（1-26-0048-00）
[44] https://www.arl.wustl.edu/~jon.turner/pubs/2003/allerton03rsq.pdf — Turner：Resilient Cell Resequencing in Terabit Routers（2003）
[45] https://people.ucsc.edu/~warner/Bufs/white-paper-c11-738392.pdf — Cisco《Nexus 9500 R-Series Line Cards and Fabric Modules》白皮书（变长信元+出口重组）
[47] https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/0c8c0e3089fb4253aad46101d42cbc2c/M1T1A669N745955333317652680/%E5%8D%8E%E4%B8%BACloudEngine%2016800%E6%95%B0%E6%8D%AE%E4%B8%AD%E5%BF%83%E4%BA%A4%E6%8D%A2%E6%9C%BA%E8%AF%A6%E7%89%88%E5%BD%A9%E9%A1%B5-%E4%BF%A1%E5%88%9B_1_.pdf — 华为 CloudEngine 16800 详版彩页（变长信元交换+动态选路+VoQ）
[52] https://patentimages.storage.googleapis.com/1d/76/63/f905526bb905c0/US7633861.pdf — US7633861B2《Fabric access integrated circuit configured to bound cell reorder depth》（Alcatel-Lucent，2004申请/2009授权）
[53] https://patents.google.com/patent/US10367751B2/en — US10367751B2《Distributing and rate limiting packets among multiple paths ... to a reordering node》
[54] https://patents.google.com/patent/CN116708280B/zh — CN116708280B《一种基于乱序度容忍的数据中心网络多路径传输方法》
[55] https://patents.google.com/patent/CN113746751B/zh — CN113746751B《一种通信方法及装置》（探测包+速率+避免乱序）
[56] https://patents.google.com/patent/CN118381771B/zh — CN118381771B《一种基于交换机的RDMA数据流在网重排序方法》
[57] https://patents.google.com/patent/CN111953618B/zh — CN111953618B《一种多级并行交换架构下的解乱序方法、装置及系统》
[58] https://patentimages.storage.googleapis.com/ce/74/76/e82dfb42b55ec2/CN119155000A.pdf — CN119155000A《基于自适应逐跳缓存的网络可靠性保障方法以及装置》（北邮）
[59] https://arxiv.org/html/2611.04594v1 — Rondo: Controlling Reordering in High-Throughput Packet Spraying（arXiv 2611.04594）
[60] https://home.cse.ust.hk/~kaichen/papers/themis-apnet25.pdf — Themis: Enabling Packet Spraying over Commodity RNICs with In-Network Support（APNet'25）
[61] https://mentor.ieee.org/802.1/dcn/25/1-25-0020-02-ICne-solution-discussion-of-switch-controlled-packet-level-spraying-and-reordering.pdf — IEEE 802.1 Nendica 1-25-0020-02：Solution Discussion of Switch-controlled PSR（中国移动+中兴）
[62] https://github.com/buraglio/port-buffers/blob/main/content/concepts/broadcom-tomahawk5.md — port-buffers：Broadcom Tomahawk 5 缓存资料（83MB 推断，未获官方确认）
[63] https://www.fs.com/eu-en/blog/overcoming-the-4-critical-networking-challenges-in-ai-clusters-b46755.html — FS：Tomahawk 5 平台 165MB 共享缓存（渠道口径）
[64] https://m.c114.com.cn/w118-1311546.html — C114：中国移动2026-2027 RoCE交换机集采中标（1790台，五家中标）
[65] https://m.c114.com.cn/w118-1318819.html — C114：中国移动RoCE交换机（大规模集群）集采 2450台/限价超40亿
[66] https://support.huawei.com/enterprise/zh/doc/EDOC1100411200/21881543 — 华为 AR300/AR700 命令参考 packet reorder-wait（仅检索摘要，页面未取到）
