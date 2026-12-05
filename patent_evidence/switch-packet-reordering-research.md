# 交换机侧「报文重组 / 乱序接收 / Fabric 负载均衡 / 报文重排」资料汇编

检索时间：2026-11-25　范围：标准规范、芯片与整机厂商文档、运营商与政企招标、专利与论文
证据分级：**A** = 规范/原厂文档原文（已抽取正文）；**B** = 厂商白皮书或技术文章（已抽取正文）；**C** = 媒体/二手报道（已抽取正文，但非一手公告）；**D** = 仅检索摘要，未取得全文（文中已标注）

---

## 0. 五条结论（先看这里）

1. **这件事在业内不叫"报文重组"，主流叫法是 packet spraying / packet-level load balancing + out-of-order delivery + reordering（重排/重组）**。学术与标准语境用 OOO（out-of-order），国内厂商用"逐包负载分担 + 乱序重排/乱序接收"，中国移动 GSE 用"报文容器（PKTC）+ 解乱序"。
2. **两条互斥的技术路线已经成型**：
   - **端侧重排**：交换机逐包喷洒，网卡（SuperNIC/DPU）做乱序接收与重排。代表：NVIDIA Spectrum-X + DDP、华为 NPLB-ER、H3C SprayLink、Cisco per-packet DLB、Juniper DLB packet mode、UEC/MRC/Falcon。
   - **网络侧重组**：入口切片（cell/信元），出口按序号重组，网卡无感知。代表：H3C DDC、Juniper 描述的 DFS（分布式调度 Fabric）、Cisco Silicon One "Spray and re-order" 全调度 Fabric、Broadcom Jericho3-AI、中国移动 GSE（GSP 出口排序）。
   选型的实质是：**把重排的复杂度放在网卡，还是放在出口芯片的缓存里**。
3. **国内已从"厂商自研特性"上升为"运营商标准 + 集采"**：中国移动 GSE 从 2023 白皮书走到 GSE 2.5（2025-10），明确写"RDMA 全操作类型乱序接收机制（覆盖 Write/Read/Atomic/Send）"，并已在哈尔滨 1.8 万卡集群商用；2024-10 完成 GSE 首次招标（锐捷独中两包）。
4. **国际标准已收敛到 UEC**：UEC 1.0（2025-06-11，562 页）在 PDS 层把"部分报文必须保序、批量载荷允许乱序"写成了规范，目的就是"enable packet spraying"；MRC 1.0（OCP）把乱序数据放置写进传输层；Falcon、AWS SRD 同理。
5. **政企招标目前基本没写到这一层**：抽查的上海政府采购智算项目只要求 RoCEv2 无损、PFC/ECN/ECMP、IPCC、VIQ，未出现"逐包/乱序重排"条款。真正的需求侧抓手是运营商集采（GSE/RoCE 交换机）和互联网/云厂商自研白盒。

---

## 1. 先把四个概念拆开（很多资料混着说）

| 说法 | 实际指什么 | 发生在哪 | 典型实现 |
|---|---|---|---|
| 报文重组 / reassembly | 把被切片（cell）或被分片的报文重新拼回原报文 | 出口线卡或网卡 | H3C DDC 的 Cell 重组、IP 分片虚拟重组（专利 CN119484452A） |
| 乱序接收 / OOO delivery | 传输层接受"包不按序到达"，不因此重传或降速 | 网卡/DPU 或出口芯片 | UEC PDS、MRC、AWS SRD、NVIDIA DDP、华为 NPLB-ER |
| Fabric 负载均衡 | 在 spine/leaf 多路径上分摊流量 | 交换机 | ECMP→DLB→flowlet→逐包喷洒→全局调度（GSE DGSQ） |
| 报文重排 / reordering | 把乱序到达的包按序号恢复顺序再交给上层 | 接收侧 | 重排缓冲（REO/reorder buffer）、GSE 出口排序、网卡 DDP |

关键因果链：**逐包喷洒 → 同流报文走不同路径 → 到达乱序 → 必须有人重排**。谁重排，决定了方案是"端网协同"还是"网络自闭环"。

---

## 2. 国际标准与开放规范

### 2.1 UEC（Ultra Ethernet Consortium）——目前最权威的公开文本

UEC 1.0 规范 2025-06-11 公开发布，562 页；官网已在提供 1.1 版本下载 [3][4]。PDS（Packet Delivery Sublayer）章节把设计意图写得非常直白：

> "The reliability layer is designed to cover three key requirements: 1. Extreme scalability 2. Ordered delivery of some packets 3. Unordered delivery of some packets – particularly of bulk payload. Those requirements enable efficient support for packet spraying." [3]

拥塞管理章节：**"Multipath path selection — modifying the path packets take to minimize congestion using adaptive packet spraying, with a granularity of spraying at the packet level."** [3]

且 UEC 不规定具体选路算法（留给厂商差异化），只用 UDP 源端口做 entropy，要求交换机对相同 entropy 走相同路径 [3]。**含义：标准只保证"允许乱序"，重排责任落在端点。**

### 2.2 OCP MRC（Multipath Reliable Connection）

MRC 1.0 规范由 OCP 发布，目录即结构：§6.2.1 Work Request Spraying、§7.1 Multipath Spraying、§9.3.1 Path-aware multipath EV selection (spraying) [5]。Broadcom 的解释最清楚：

> "MRC removes the need for in-order delivery through the network by supporting out-of-order data placement at the destination. Each packet carries with it a virtual memory address and remote key. By extension, this removes the requirement to use a single path to maintain order within a connection, and packets of a flow can be sprayed on different paths." [6]

Broadcom Thor Ultra NIC：单连接可在 2/4/8 plane 上分散到 128 条路径（EV），支持乱序放置、选择性 ACK、trimmed packet 的 NACK [6]。

### 2.3 IEEE 802.1 的标准化动作（含中国移动、腾讯署名）

IEEE 802.1 文稿 24-0007《Load balancing challenges in AI fabric》，作者为中国移动程伟强等 + 腾讯 Yadong Liu，11 页，是本主题**最凝练的一手材料** [7]：

- 结论："Packet-spray-based LB become the trend for AI fabric"；512MB 场景下逐包喷洒的 JCT 约为逐流的三分之一 [7]。
- 问题："processing out-of-order packets exclusively on the receiver NIC can hardly achieve optimal performance"；主流 RNIC 用 Go-Back-N，20μs 抖动即开始掉吞吐，100μs 掉到 40%、500μs 掉到 10% [7]。
- 提出的解法：交换机在报文头插入 Path ID，接收端按每条路径的 maxRcvPSN 判断是丢包还是乱序，从而快速重传 [7]。
- 产业现状点名：Cisco Silicon One、Broadcom Tomahawk 5、Juniper Junos OS 都已支持逐包喷洒，但方案互不相同，"standardization of packet-spray-based load balancing on ethernet is needed" [7]。

### 2.4 云厂商自研传输

- **AWS SRD**：驱动文档明确 SRD QP 提供 out-of-order delivery、无 HoL 阻塞，且"out-of-order delivery is beneficial even on a single application flow" [8]。
- **Google Falcon**：OCP 已公开 Falcon Transport Protocol 规范，开篇即"datacenter fabrics do not guarantee packet ordering, packets may arrive at the receiver out of order"（检索摘要级证据，规范 PDF 未逐页抽取，标 D）[37]。

---

## 3. 芯片与整机厂商（按"重排发生在哪"归类）

### 3.1 Cisco —— 两条路线都卖，文档最完整

**交换机侧（Nexus 9000 / NX-OS DLB）**：NX-OS 10.5(x) 起提供 L3 ECMP Dynamic Load Balancing，CloudScale（9300-FX3/GX/GX2/H1/H2R）与 Silicon One（N93C64E-SG2-Q、N9364E-SG2-O，10.5(3)F 起）实现不同；同一接口上"static pinning 与 PLB 模式二选一，不能同时启用" [9]。官方博客把代价说得很清楚：

> "The Nexus 9000 Series can spray packets across the fabric using per-packet load balancing, sending each packet over a different path... However, it's important to note that packets may arrive out of order at the destination host." [10]

Cisco 社区文章则给出工程折中：flowlet 型 DLB"reduces the risk of packet reordering compared to per-packet spraying" [11]。

**芯片侧（Silicon One 全调度 Fabric）**：产品族白皮书直接列表对比两种组网：

| 特性 | 非调度以太网 Fabric | 全调度 Fabric |
|---|---|---|
| 分发方式 | ECMP hash | **Spray and re-order** |
| 链路利用率 | 低 | 高 |
| 队列 | 每元素队列 | 入口 VOQ |

并说明"a simple software configuration change"即可从 ECMP 切换为带入口 VOQ 的全调度 Fabric [12]。这是"网络侧重组"路线在 Cisco 的正式表述。

### 3.2 Broadcom —— 芯片层能力，文档以新闻稿/白皮书为主（编程手册需 NDA）

- **Jericho3-AI**（2023-04）：面向 32,000 GPU，"Perfect load balancing equally sprays traffic over all links of the fabric"；"Congestion-free operation with end-to-end traffic scheduling ensures no flow collisions and no jitter" [13]。
- **Tomahawk 5**：Cognitive Routing，含 Global Load Balancing（交换机间分布式拥塞信息交换选全局最优路径）、<500ns 链路故障重定向 [14]。
- **Tomahawk 6**（102.4T）：Cognitive Routing 2.0 = 高级遥测 + 动态拥塞控制 + 快速故障检测 + **packet trimming**，"enabling global load balancing and adaptive flow control" [15]。
- **MRC**：见 2.2，Broadcom 是主要推动者之一 [6]。

> 说明：Broadcom 的 switch programming guide / datasheet 需签 NDA，公开侧能拿到的是 product brief 与新闻稿；这一点本身就是"资料可得性"的边界。

### 3.3 NVIDIA —— 端侧重排的教科书式描述

Spectrum-X 架构白皮书（2025-12 版）把整条链路拆成 5 步，可直接引用 [16]：

> "Spectrum-X Ethernet switches are responsible for selecting the least congested port for data transmission on a per-packet basis. As different packets of the same flow travel through different paths of the network, they may arrive out-of-order to their destination. The Spectrum-X Ethernet SuperNIC transforms any out-of-order data at the RoCE transport layer, transparently delivering in-order data to the application."

> "Step 4: Some of the packets may arrive out of order... Step 5: The Spectrum-X Ethernet SuperNICs on the right-side use NVIDIA Direct Data Placement (DDP) Technology to place the data in the correct order in the host/GPU memory."

效果数据：有效带宽从通用以太网的 60% 提升到 95% [16]。**注意：这套是"交换机逐包 + 网卡 DDP 重排"，交换机不做重排。**

### 3.4 Arista —— 明确押注 UEC 的"原生乱序"

Arista 官方博客对比表：传统 RDMA "Requires in order delivery / Multi-pathing at flow level"；UET "Native support for out-of-order packet delivery / Per-packet multipathing (spraying)"，并称 UET 从设计上就是为所有消息类型做 packet spraying，配 packet trimming + 选择性重传 [17]。Arista 的 Etherlink 产品线即对应此路线（产品页被 CDN 拦截，未取到原文，标 D）。

### 3.5 Juniper —— 唯一把"逐包会乱序"写进配置手册的

Junos OS Evolved《Selective DLB》文档：

> "Per packet mode: In this mode, DLB is initiated for each packet in the flow... However, in this mode, DLB might experience packet reordering problems that can arise due to latency skews."
> "Flowlet mode: assigns links based on flowlets... " [18]

Juniper 博客又补了产业视角：DFS（分布式调度 Fabric）方案"在入口 leaf 把 RoCEv2 报文切成 cell、加序列号、喷洒到 spine、在出口 leaf 重组"，代价是"依赖深缓存 leaf，显著抬高成本"；其自测中 flowlet 模式 JCT 只比逐包差 0.08%，且"without the need for special NICs"；RLB 则"completely eliminates out-of-order delivery" [19]。**这是对"逐包一定更好"最有力的反证材料。**

### 3.6 新华三（H3C）—— 端侧、网络侧两条产品线都有

- **SprayLink**（端网融合逐包）：网络侧对业务报文 Spray 逐包分担、协议报文仍逐流；"在主机侧进行报文乱序调整，保证数据包的正确性和完整性" [20]。
- **DDC（分布式解耦机框）**（网络侧重组）：报文经 NCP 做**信元等长分片**，以喷洒方式多路径转发；出口 NCP"根据序号进行重组"，再重新封装二层转发 [21]。原文点破了取舍：

> "当网络采用逐包负载方案时，需要依赖网卡的乱序重排能力。DDC ... 利用信元切片和重组能力，将乱序重排功能集成到网络侧，无需依赖网卡能力。" [21]

- **智算网络技术白皮书**：智能流量调度体系含 SprayLink、LBN、DLB、FGLB 四级 [22]。

### 3.7 华为 —— NPLB-ER 是"逐包 + 端侧重排"的正式产品名

华为 IP 百科词条（2026-08-19 更新）：

> "NPLB-ER（Network Packet Load Balancing Endpoint-Reorder Packet Spray）是一种由网络设备进行流量的逐包负载分担，服务器侧进行报文乱序接收和重排的技术。" [23]

CloudEngine 系列已有 4 种模式：mode1 按 BTH Reserved 最高位识别 RoCEv2、mode2 仅 RDMA Write Only、mode3 UBoE、mode4 Hyper RoCE，其余报文回落逐流 [23]。

另一条路线在《华为研究》DCP 文章里：承认"业界当前代际端侧逐包乱序接收能力较弱"，因此先做逐流/子流 Re-path 均衡，未来再上基于 DCP 可靠保序机制的逐包 ACK-Clocking 均衡 [24]。**这是厂商自己对"端侧能力不足"的公开承认。**

### 3.8 中兴 —— GSE 的"有状态转发"实现细节

ZTE 技术文章给出 GSF 的硬件代价：转发引擎从无状态改为有状态（同一 PKTC 内后序报文须跟随前序选路），多转发核需状态同步，"通过设计多端口 RAM 来实现状态的更新和同步" [25]。
2026-11 发布首款全面支持 GSE 的 51.2Tbps 盒式交换机：两层单平面支持 16K×400GE，两层多平面最大 128K GPU；PKTC 等长容器实现均匀喷洒、整网吞吐 >95% [26]。

### 3.9 锐捷 —— GSE 首款样机与首个中标者

GSE 样机 1U、32×100GE，可同时做 GSP/GSF；"支持基于报文容器的全路径'喷洒'转发，端到端 DGSQ 请求及授权调度机制，以及**报文乱序重排**"；AllReduce/alltoall 场景 JCT 较 RoCE 缩短 30% 以上；同时是 UEC 成员 [27]。

---

## 4. 国内产业标准：GSE 是主线

| 时间 | 事件 | 与本主题的关系 |
|---|---|---|
| 2023-05 | 中国移动联合十余家发布《全调度以太网技术架构白皮书》 | 提出 PKTC、DGSQ；明确"同容器内报文走唯一路径，保证容器内不乱序，以降低出口 GSP 解乱序压力" [1] |
| 2023-09 | 首台 GSE 样机（锐捷） | 支持报文乱序重排 [27] |
| 2024-09 | GSE 全套标准 + 首套商用产品发布 | GSE 1.0/2.0 两阶段商用 |
| 2024-10 | GSE 首次招标：锐捷独中两包（GSE 盒式 4 台，440.8 万元） | 首个真实采购 [28] |
| 2025-10 | GSE 2.5 标准 + "国芯国连"计划 | **"RDMA 全操作类型乱序接收机制（覆盖 Write/Read/Atomic/Send）"**、状态感知多路径负载均衡、端到端丢包快速恢复 [2] |
| 2026-11 | 中兴 51.2T GSE 交换机 | 商用芯片/整机落地 [26] |

白皮书里对"重组"的定位值得单独抄下来：

> "报文容器可以容纳报文数量的设定...总长度在芯片转发能力和**解乱序能力**允许的情况下尽可能短" [1]
> "GSP：网络边缘处理节点...流量下行时具备流量排序能力" [1]

即 GSE 的设计前提是：**出口设备（GSP）必须能解乱序，容器长度受这个能力约束**。这与 H3C DDC、Cisco 全调度 Fabric 是同一类思路。

---

## 5. 客户需求与招标（已核实到公告/报道层）

### 5.1 中国移动（最明确）

- **GSE 首标（2024-10）**：标包一 RoCE 交换机 10 台（64×400G 汇聚 8 台 + 128×400G 接入 2 台），锐捷 233.7 万元；标包二 GSE 盒式 4 台（100G 汇聚 2 + 400G 接入 2），锐捷 440.8 万元；两包均由锐捷独中 [28]。
- **GSE 商用规模**：GSE 1.0 已在哈尔滨智算中心 1.8 万卡集群规模商用，训练通信时间占比缩短 20% 以上 [28]。
- **数据中心交换机集采（2025-2027 新建部分）**：约 3.33 万台、总预算 20 亿元、6 个标包、需求期 2 年 [30]；中标为华为、中兴、新华三等五家 [29]。
- **RoCE 交换机集采（2026-2027 一年期）**：1790 台、约 8.8 亿元、12.8T/400G/51.2T 三档；华为 4.23 亿、中兴 1.46 亿、新华三 1.42 亿、锐捷 1.47 亿、云尖 0.26 亿；51.2T 高端（标包 1+6 合计 760 台）[31]。
- **注意**：3.33 万台那次是"数据中心交换机"通用集采，公告层面未见"逐包/乱序"字样；GSE 能力要求体现在 GSE 专项标包与技术规范书中（规范书未公开，标 D）。

### 5.2 中国电信

2026 年智算超节点（N 系列）集群设备集采：最高限价 257.88 亿元（含税），智算服务器 5248 台、高性能存储 110 台、**RoCE 交换机 374 台**；要求 800G RoCE 高速网络能力，中标产品须通过集团组织的集群联调性能测试，不达标不予供货 [32]。

### 5.3 中国联通

以省分/专业公司为单位采购 RoCE 交换机，例如"2025 年中国联通河南智算中心资源池新建工程"采购 64 台 GPU 服务器 + 26 台 RoCE 交换机、预算 7426 万元（不含税）[39]（二手报道，未取原公告）。集团级统一集采的公开公告未检索到（可能未公开或未发生）。

### 5.4 政企/行业客户（反面证据，同样重要）

抽查上海市政府采购"高性能智算系统"采购需求（6 页）：RoCE 智算交换机 1 台，技术条款为 RoCEv2 无损、PFC/ECN/ECMP、全端口线速、VIQ 一键 PFC、IPCC 主动拥塞控制、Deadlock 检测恢复、DPSH 数据平面自修复等，**未出现逐包喷洒、乱序接收或重排条款** [33]。

结论：**"乱序"目前是运营商级/超大规模集群的议题，普通政企智算标书还停留在"RoCE 无损"层。** 若做产品规划，政企市场短期卖点是无损与运维，不是喷洒。

### 5.5 标准侧可引用的技术依据

- 通信行业标准：CCSA 已立项 GSE 相关行标（GSE 白皮书与锐捷文章均提及）[1][27]。
- 团体标准：T/TAF 370—2026《数据中心以太无损交换机技术要求》（2026-08 发布）[38]（仅检索摘要，未取全文）。
- ODCC《以太网端侧无拥塞乱序传输网络技术报告》提到"流量基于容器经过动态负载均衡后，到达出口设备时存在容器间乱序的可能，所以在出口设备需要做一次容器间的重排序"[36]（页面无法抽取正文，仅得摘要）。

---

## 6. 专利与学术（做侵权分析/FTO 时用得上）

| 编号 | 名称 | 要点 |
|---|---|---|
| CN119484452A | 一种交换机乱序分片报文转发跟随方法及系统 | 交换机滤出 IP 分片 → 加自定义头交 NP → NP 以 SIP/DIP/ID 为索引对乱序分片做**虚拟重组** → 用首片 hash 值替换各分片 hash → 回交换机转发。解决分片只有首片带四层信息、导致 LAG/ECMP 选路不一致 [34] |
| CN114422445B | 一种负载均衡和乱序重组的实现方法 | 入口分配递增全局序列号 Gseq + snap flag，出口按 Gseq 与 Next Gseq 重组并按 snap_flag 恢复。面向"全包过滤/加解密"多设备并联场景 [35] |

学术侧：ConWeave（SIGCOMM'23）"Network Load Balancing with In-network Reordering Support for RDMA"提出在网重排以解耦拥塞控制与负载均衡，并给出 P4 实现 [37]（仅检索摘要，未取全文）；其动机正是"RNIC 对单个乱序包就敏感"。

---

## 7. 证据强度与未确认项（务必看）

| 事项 | 状态 |
|---|---|
| GSE 白皮书 PKTC/解乱序/GSP 排序 | 已核对原文（A） |
| GSE 2.5"全操作类型乱序接收" | 已核对新闻原文，属中国移动研究院发布口径（B+） |
| UEC 1.0 PDS 允许乱序以支持喷洒 | 已核对规范原文（A） |
| MRC 乱序放置/喷洒 | 已核对 OCP 规范目录 + Broadcom 原文（A/B） |
| Cisco/NVIDIA/Juniper/H3C/华为/中兴/锐捷 各家机制 | 均已核对厂商原文（A/B） |
| 中国移动 GSE 首标金额/台数 | 媒体引述移动官网公示（C+，未直接抓取 b2b.10086.cn 原公告） |
| 3.33 万台/20 亿元 | 媒体引述招标公告（C+） |
| 电信 257.9 亿/374 台 RoCE | 通信世界网报道（C+） |
| 政企标书是否要求乱序重排 | 上海政采样本为"否"（A）；全国范围未穷举 |
| T/TAF 370—2026 具体条款 | **未取得全文**（D），需向 TAF 或标准起草单位索取 |
| ODCC 乱序传输报告全文 | **未取得全文**（D），页面为下载页 |
| Broadcom 编程手册/寄存器级文档 | 需 NDA，公开侧无（边界说明） |
| 华为 NPLB-RE / Cisco 具体版本支持矩阵 | 仅有百科与配置指南，未逐版本核对 |

---

## 8. 建议的下一步检索（如果要继续深挖）

1. **b2b.10086.cn** 用"全调度""GSE""智算交换机"三个关键词拉 2024-10 至今的公告与候选人公示，拿一手金额与标包。
2. 向 **TAF / CCSA** 索取 T/TAF 370—2026 与 GSE 行标送审稿，重点看"乱序重排""容器"相关条款编号。
3. **ODCC** 白皮书下载页（需注册）取《以太网端侧无拥塞乱序传输网络技术报告》。
4. **UEC 1.1** 与 **MRC 1.1** 的变更点（1.1 主要压缩包间距、提升小包效率）。
5. 专利扩展：以 CN119484452A 的引证/被引证做一圈，重点看华为、中兴、新华三、锐捷 2023 年后的"乱序/重排/容器"申请。
6. 若做竞品对标：把"重排发生位置（NIC / 出口芯片 / 独立重组卡）+ 缓存代价 + 是否要求特定网卡"做成三维矩阵，比单看吞吐数字更有决策价值。

---

## Sources

[1] 中国移动研究院《全调度以太网技术架构白皮书（2023年）》 https://13115299.s21i.faiusr.com/61/1/ABUIABA9GAAgrc_LowYoyoXJtQU.pdf
[2] 中国移动发布 GSE 2.5 版本标准（2025-10-13） https://finance.sina.com.cn/roll/2025-10-13/doc-inftucqf2788423.shtml
[3] Ultra Ethernet Specification v1.0（2025-06-11） https://ultraethernet.org/wp-content/uploads/sites/20/2025/06/UE-Specification-6.11.25.pdf
[4] UEC Specification History（含 1.1 下载） https://ultraethernet.org/specification-history/
[5] OCP Multipath Reliable Connection (MRC) 1.0 https://www.opencompute.org/documents/ocp-mrc-1-0-pdf/
[6] Broadcom: Enabling AI Networking @ Scale with MRC https://www.broadcom.com/blog/enabling-ai-networking-scale-with-multi-path-reliable-connections-mrc
[7] IEEE 802.1 24-0007-01: Load balancing challenges in AI fabric https://mentor.ieee.org/802.1/dcn/24/1-24-0007-01-ICne-load-balancing-challenges-in-ai-fabric.pdf
[8] AWS EFA SRD 驱动文档 https://github.com/amzn/amzn-drivers/blob/master/kernel/linux/efa/SRD.txt
[9] Cisco Nexus 9000 NX-OS 10.5(x) Unicast Routing Guide — Configure Dynamic Load Balancing https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-configure-dynamic-load-balancing.html
[10] Cisco Blog: Nexus Improves Load Balancing and Brings UEC Closer to Adoption https://blogs.cisco.com/datacenter/nexus-improves-load-balancing-and-brings-uec-closer-to-adoption
[11] Cisco Community: Optimize AI Data Center Traffic with Cisco Intelligent Packet Flow https://community.cisco.com/t5/data-center-and-cloud-knowledge-base/optimize-ai-data-center-traffic-with-cisco-intelligent-packet/ta-p/5574543
[12] Cisco Silicon One Product Family White Paper https://www.cisco.com/c/en/us/solutions/collateral/silicon-one/silicon-one-wp.html
[13] Broadcom: Jericho3-AI 发布新闻稿 https://investors.broadcom.com/news-releases/news-release-details/broadcom-unveils-industrys-highest-performance-fabric-ai
[14] Broadcom: Tomahawk 5 量产出货（Cognitive Routing） https://www.broadcom.com/company/news/product-releases/61036
[15] Broadcom: Tomahawk 6（102.4T）发布 https://investors.broadcom.com/news-releases/news-release-details/broadcom-ships-tomahawk-6-worlds-first-1024-tbps-switch
[16] NVIDIA Spectrum-X Ethernet Network Platform Architecture White Paper https://dam-cdn.nvd.orangelogic.com/AssetLink/jn21g8yhblq25q4ilft68yhrb5ub4001.pdf
[17] Arista Blog: Demystifying Ultra Ethernet https://blogs.arista.com/blog/demystifying-ultra-ethernet
[18] Juniper Junos OS Evolved: Selective Dynamic Load Balancing (DLB) https://juniper.net/documentation/us/en/software/junos/ai-ml-evo/topics/topic-map/dlb-selective.html
[19] Juniper Blog: Ditch the proprietary tax — AI load balancing https://blogs.juniper.net/en-us/industry-solutions-and-trends/ditch-the-proprietary-tax-scale-smarter-with-juniper-ai-load-balancing
[20] H3C SprayLink 技术白皮书 https://www.h3c.com/cn/Service/Document_Software/Document_Center/Home/Public/00-Public/Learn_Technologies/White_Paper/SprayLink_WP-20009/
[21] H3C: DDC，以创新架构树立智算网络性能标杆 https://www.h3c.com/cn/d_202505/2457259_233453_0.htm
[22] H3C 智算网络技术白皮书 https://www.h3c.com/cn/Service/Document_Software/Document_Center/Home/Public/00-Public/Learn_Technologies/White_Paper/WP-30960-Long/
[23] 华为 IP 百科：什么是 NPLB-ER https://info.support.huawei.com/info-finder/encyclopedia/zh/NPLB-ER.html
[24] 《华为研究》总第 9 期（DCP 负载均衡机制） https://www-file.huawei.com/dam/asset/view/e247fecdbbc9429e842087a0295ea645.pdf
[25] ZTE: GSE 关键技术及产品实现 https://www.zte.com.cn/content/zte-site/www-zte-com-cn/china/about/magazine/zte-technologies/2025/4/3/8.html
[26] C114: 中兴发布首款全面支持 GSE 的 51.2Tbps 交换机 https://www.c114.com.cn/news/127/a1320899.html
[27] 锐捷：助力中国移动全调度以太网（GSE） https://www.ruijie.com.cn/fa/xw-hlw/92879/
[28] C114: 中国移动 GSE 首标花落锐捷网络 https://www.c114.com.cn/news/118/a1275847.html
[29] C114: 中国移动数据中心交换机产品集采五家中标 https://www.c114.com.cn/news/118/a1290933.html
[30] C114（腾讯转载）: 中国移动数据中心交换机集采 3.33 万台、20 亿元 https://view.inews.qq.com/k/20250512A028D000
[31] C114: 中国移动 8.8 亿元 RoCE 交换机集采五家中标 https://www.c114.com.cn/news/118/a1311546.html
[32] 通信世界网: 257.9 亿！中国电信集采智算超节点 https://www.cww.net.cn/article?id=5BAE07487CAB46808D0B7A1CBF9B4703
[33] 上海市政府采购：高性能智算系统采购需求 https://jpg.zfcg.sh.gov.cn/sh-gov-open-doc/1024FPA/open/8c94bede-2cf0-4c3f-abae-b2dc13827e79.pdf
[34] CN119484452A 一种交换机乱序分片报文转发跟随方法及系统 https://patents.google.com/patent/CN119484452A/zh
[35] CN114422445B 一种负载均衡和乱序重组的实现方法 https://patents.google.com/patent/CN114422445B/zh
[36] ODCC: 以太网端侧无拥塞乱序传输网络技术报告（下载页，未取全文） https://www.odcc.org.cn/download/p-1834160815270092801.html
[37] ConWeave: Network Load Balancing with In-network Reordering Support for RDMA（SIGCOMM'23） https://www.comp.nus.edu.sg/~chanmc/papers-by-year/2023-conwave.pdf
[38] T/TAF 370—2026 数据中心以太无损交换机技术要求（未取全文） https://www.taf.org.cn/upload/AssociationStandard/TTAF%20370%E2%80%942026%20%E6%95%B0%E6%8D%AE%E4%B8%AD%E5%BF%83%E4%BB%A5%E5%A4%AA%E6%97%A0%E6%8D%9F%E4%BA%A4%E6%8D%A2%E6%9C%BA%E6%8A%80%E6%9C%AF%E8%A6%81%E6%B1%82.pdf
[39] DTDATA: 2025 年中国联通河南智算中心资源池设备采购（二手） https://www.dtdata.cn/news/show/3768.html
