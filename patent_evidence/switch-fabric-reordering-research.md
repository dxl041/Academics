交换机侧报文重组 / 乱序接收 / Fabric 负载均衡 资料汇编
（检索与逐条确认记录，2026-11-25）

==============================
零、结论先行
==============================
1. 你问的四件事（交换机侧数据包重组、乱序接收、fabric 负载均衡、packet reordering），
   2023 年以后已经收敛成两条工程路线：
   A. 信元（cell）交换 + 出口重组：入口把帧切成等长 cell，跨所有 fabric 链路喷洒，
      出口线卡/出口芯片按序号重组。对端侧完全透明。
      代表：Broadcom DDC / Jericho3-AI + Ramon3、Cisco Silicon One 的 Fully Scheduled
      Fabric（DSF）、Arista 7800R4、新华三 DDC、锐捷 DDC、华为 NGSF。
   B. 逐包喷洒 + 端侧乱序重排：网络只负责逐包分散，接收侧网卡/DPU 做乱序接收和保序交付。
      代表：NVIDIA Spectrum-X + SuperNIC DDP、UEC/UET、中国移动 GSE-E2E、华为 NPLB-ER。
   两条路线的分界线是"谁来重组"，这也决定了设备复杂度、缓存代价和端侧兼容性。
2. 讲原理的公开材料，信息密度排序：厂商技术白皮书 > 产品彩页/数据手册 > 招标公告。
   公开招标公告层面几乎不写"乱序重排"，这类要求藏在技术规范书、企标和测试用例里。
3. 建议先读这三份（都在下文有出处）：
   - ODCC《以太网端侧无拥塞乱序传输网络技术报告》——把两条路线、代价、演进讲得最完整；
   - 中国移动《全调度以太网技术架构白皮书》——PKTC / DGSQ / "解乱序队列" 的定义源头；
   - IEEE 802.1 Nendica 2026 文稿——在网重排的标准化需求（序号、流标识、重排缓冲、
     超时、管理对象）。

==============================
一、先把三个"重组"分开
==============================
检索时最容易混淆的是三个不同层面的"重组"，资料要按层找：

1) 设备内部信元重组（框式机箱 / DDC 解耦机框）
   入口业务板切片 -> 交换网多平面喷洒 -> 出口业务板按序号重组，对外仍是以太网帧。
   这是"交换机做重组"最典型的含义，也是 Broadcom DDC、Cisco DSF、Arista 7800R4、
   新华三/锐捷 DDC 的做法。

2) 端到端多路径喷洒后的乱序
   出口 Leaf 重组（网络侧保序）或 网卡/DPU 重组（端侧保序）。GSE、UEC、Spectrum-X
   都属于这一层，区别只在重组点放在网络还是端侧。

3) IP 分片重组 / 乱序分片转发
   网络处理器把乱序到达的 IP 分片先虚拟重组、提取首片 hash，保证同组分片同路径转发，
   再剥离自定义头。这是"分片一致性"问题，和 1)、2) 不是一回事，但在交换机实现里常
   被放在同一个转发流水线里讨论（相关专利：CN119484452A《一种交换机乱序分片报文转发
   跟随方法及系统》，本次仅见检索摘要，未取到全文）。

另外：公开资料中没有任何交换机产品宣称做 TCP 层重组；逐包乱序对 TCP/RDMA 的影响
由主机协议栈或网卡处理。这一点是业界通行做法，但没有哪份文档正面否认，属推断。

==============================
二、芯片与设备供应商（逐条已确认）
==============================

【Broadcom】—— 两条产品线的态度完全不同，这是最值得注意的一点
· 《Unleashing the Power of AI/ML》白皮书（官方 PDF，已通读）
  原文："Packets are split into cells; cells are sprayed across all the available
  paths and reassembled at the destination switch."（Jericho 系列，完美负载均衡）
  同一文档对 Tomahawk 系列则写："The packet order is still maintained."
  含义：Jericho（DNX）走信元喷洒+目的端重组；Tomahawk（StrataXGS）的 DLB/GLB 是
  flowlet 级动态选路，不破坏包序。选型时这是硬差别，不是营销话术。
  [28]
· Jericho2 / BCM88690 数据手册（98 页，已下载并解析）
  确认器件是 "Integrated Packet Processor, Traffic Manager, and Fabric Interface"，
  与 StrataDNX Fabric Element（Ramon）互操作，支持单级 fabric 的 DCI 交换机。[29]
· Jericho3-AI / BCM88890 + Ramon3 / BCM88920（产品页为 JS 渲染，正文未取到，仅检索
  摘要可见；用三方资料交叉验证）
  Packet Pushers 的架构解读确认：scheduled fabric，leaf 是 Jericho3-AI、spine 是
  Ramon，入口/出口交换机之间用 credit 授权，PLB 把流量"spray"到 fabric 所有链路。[32]
  DriveNets DN-9300F 数据手册（双 Ramon3）确认：Fabric-Scheduled Ethernet、
  102.4Tbps 信元交换、21.6B cells/s、self-routing fabric with dynamic load balancing、
  单系统可扩到 2K NCP。[33]
· 官方产品页 https://www.broadcom.com/products/.../bcm88890 与 2023-04-18 新闻稿
  https://www.broadcom.com/company/news/product-releases/61156 均为前端渲染，本次只读到
  检索摘要（"self-routing cell-based switching element" 等），标注为未全文确认。[30][31]

【Cisco】—— 公开文档里把"喷洒+重排"写成了架构对比表
· cisco.com《Evolve your AI/ML Network with Cisco Silicon One》（已通读）
  原文："Scheduled Ethernet sprays packets across all available links and re-orders
  the packets within a flow at the egress of the network."
  同一页把 ECMP / Enhanced Ethernet / Scheduled Ethernet 三种负载均衡并列比较。[23]
· Cisco Live BRKARC-1011（2024，PDF 已解析）：表格里 "Load Balance" 一栏列出
  Stateless ECMP / Stateful Flow-Flowlet / Spray & re-order (optionally) in smartNIC；
  并写明 DSF "sprays packets on all links to go through all paths"、"re-orders packets
  on the egress switch"。[24]
· Cisco Live BRKMSI-2001（2025，PDF 已解析）：原文 "Packets are sprayed across fabric
  elements when sent from ingress to egress via Fabric cards and reordered at egress"；
  并给出 "Per Packet Load Balancing at Fabric" 的 VOQ/IFG/Fabric Card 数据路径图。[25]
  这三份合起来足以还原 Cisco 的 DSF：ingress VOQ + 授权 + 跨 fabric 卡喷洒 + egress 重排。

【Arista】—— 一句话把 cell 喷洒+重组讲清楚
· 《7800R4 Platform Architecture》白皮书（已解析）
  原文："Packets crossing the fabric are split into cells before being sprayed across
  all possible fabric paths before being reassembled by the receiving packet
  processor." 并说明 7800R 用 cell 化内部 fabric + 分布式调度消除队头阻塞。[26]
· Etherlink 方案简介：R4-AI 一代 "fully-scheduled, 100% fair internal architecture"、
  "congestion free traffic spraying fabric"。[27]
· 注：AI-Network-WP.pdf 下载不完整（4.9MB/5.4MB，解析 0 页），未采用其内容。

【NVIDIA】（不在你列的名单里，但它是"交换机喷洒 + 网卡重排"最典型的商用样本）
· 官方技术博客，已通读。原文："Spectrum-4 Ethernet switch ... evenly sprays packets
  across multiple paths ... However, with packet spraying, the challenge of out-of-order
  packet delivery arises. NVIDIA SuperNICs resolve this by placing packets directly in
  order into the buffer as they arrive."（DDP 直接按序落位）[37]

【新华三 H3C】—— DDC 讲得最细，且明确对比 IB
· DDC 技术白皮书（2025-07，PDF 已解析）+ 两篇技术文章（已通读）：
  NCP 按 SystemPort 入 VoQ，有令牌则切片并加 Cell 封装（头含 ModID、PortID 等），
  向 NCF 喷射；NCP4 收到 Cell 后 "根据序号进行重组"，再用 Cell 头里的封装索引补齐
  二层头发出。[7][8]
· 关键定位原话："与 IB（InfiniBand）相比，DDC 技术在网络侧重组数据报文，无需网卡
  支持硬件报文重组功能，实现了多品牌网卡的兼容。"[9]
· 《数据中心交换机 HASH 负载分担专题》6W101（官方手册，已通读）把代价写得很直白：
  逐包模式下 "同一个数据流的多个数据包的转发路径可能不同，因此接收端可能会出现报文
  乱序的问题，在该模式下需确保接收端支持报文乱序重组的功能"。[10]
  这份手册适合作为"逐包 vs 逐流"的权威入门材料。

【华为】—— 两条线都有，且 NPLB-ER 的颗粒度可配
· Info-Finder 词条 "什么是 NPLB-ER"（已通读）：
  NPLB-ER = Network Packet Load Balancing Endpoint-Reorder Packet Spray，
  "由网络设备进行流量的逐包负载分担，服务器侧进行报文乱序接收和重排"。
  CloudEngine 系列上分 4 种 mode：mode1 对 BTH 头 Reserved 最高位为 1 的 RoCEv2 报文
  逐包分担；mode2 只对 RDMA Write Only；mode3 对 UBoE；mode4 对 Hyper RoCE；
  其余报文仍逐流。[11]
· CloudEngine S12700E 的 NGSF 信元交换（官方博客，已通读）：
  "将数据包进行信元切片，然后基于交换网的负载情况动态选择并将信元送至最佳的交换网，
  交换网将信元转发至对应的出线卡，由出线卡进行信元重组后完成到最终用户的交付"。[12]
· 专利 WO2012162949A1《报文重组重排序方法、装置和系统》（Google Patents，已通读摘要
  与权利要求要点）：用"源标识 + 报文序列号 + 信元序列号"三级排序完成重组，明确针对
  "不同信元可能经过交换网不同路径、到达目的端口时乱序"的问题。技术积累可追到 2012 年。[13]

【锐捷 Ruijie】—— DDC + GSE 双线，且是 GSE 首个标的独家中标方
· RG-S6900AI / S6940 产品页（已通读）：DDC 架构由 NCP（业务单元）+ NCF（交换单元）
  组成；"通过把报文切分成大小一致的 Cell 单元，并将它们逐一转发，实现跨 NCP 流量的
  高效均衡转发"；VOQ + Credit 做路径感知；"与端侧设备（如网卡、GPU 等）解耦"。[14]
· GSE 标准发布稿（已通读）：GSE 在标准以太网帧上新增 GSE 帧头；2024-08 在中国移动
  完成首个 GSE 商用网络试点，"通过动态负载均衡、路径切换、流量排序等均衡调优手段，
  网络利用率超过 95%"。[15]

【中兴 ZTE】—— 把 PKTC 与 CELL 的取舍讲清楚了
· 《面向新型智能计算中心的全调度以太网技术》（ZTE Technologies，PDF 已解析）：
  GSF 若按信元切分，"将属于同一个数据包的信元调度到不同路径进行传输，在网络出口侧
  对信元进行排序及重组"，但信元头开销大、带宽损耗多，故 GSE 选 PKTC。[3]
· 《GSE 关键技术及产品实现》（已通读）：同一报文容器的数据包标相同容器标识、走同一
  路径，"以保证同属于一个报文容器的数据包保序传输"。[4]
· 51.2Tbps GSE 盒式交换机发布（2026-11-12，已通读）：原生支持 GSE + RoCEv2 + MRC；
  "可配置的等长报文容器（PKTC）机制，实现流量均匀喷洒，整网吞吐率超 95%"；
  两层单平面可承载 16K 400GE GPU 集群。[6]
· 《面向智算场景的高性能网络白皮书》（联合编制单位含中国联通研究院，PDF 已解析）：
  "逐包喷洒均匀度最好，但端侧乱序重排需要较大的缓存，同时还要兼顾时延和实现成本"。[5]

【白盒 / 第三方整机】
· DriveNets DN-9300F（双 Broadcom Ramon3）数据手册：见上，是"信元交换 DDC 已商品化"
  的第三方证据。[33]
· UfiSpace S9725-64E（Ramon3 DDC fabric switch，21.6B cell switches/s）数据手册本次
  下载失败，仅见检索摘要，未采用。

==============================
三、标准与行业组织（这是"要求"层面的权威来源）
==============================
· YD/T 6991-2026《全调度以太网总体技术要求》
  全国标准信息公共服务平台可查：2026-06-01 发布、2026-09-01 实施，CCSA 归口，
  工信部批准。范围原文："规定了全调度以太网总体技术要求，包括系统架构、负载均衡、
  全局动态调度机制、控制面系统、网络健壮性等要求。"[19]
  这是国内把"全局调度+负载均衡"写进行业标准的第一份，做合规/投标引用时优先用它。
· IEEE 802.1 Nendica：PLB 与"在网重排"
  2026 文稿（1-26-0048-00）把产业界的三种部署形态写成了分类：
    - Endpoint-controlled：网卡喷洒、网卡重排（Advanced NIC）
    - Switch+Endpoint hybrid：交换机喷洒、网卡重排（Advanced switch + NIC）
    - Switch-controlled：交换机喷洒并重排（Advanced switch）
  并给出在网重排的实现要求：每包 SN 或每组 SN（packet-group，仅组首包参与排序）、
  流标识（建议显式携带 ingress switch ID，避免每 ingress leaf 维护 N 条重排表）、
  重排缓冲深度、逐包重排定时器、以及 overflow-action / timeout / reorder-granularity
  等管理对象和 ooo/丢序/重复序号计数器。[39]
  2024 版本（1-24-0007-02）则给出结论性判断："Packet-spray-based LB become the trend
  for AI fabric"，并用 512MB 场景的 JCT 数据说明逐包优于逐流。[38]
· UEC（Ultra Ethernet Consortium）Specification v1.0.1（2025-09-05）
  规范本体 15MB，本次只取到前 3.9MB（未完整解析）；结论性内容用官方概览 + IP Infusion
  的逐条解读交叉确认：UET = packet spraying + out-of-order delivery with direct data
  placement at the NIC + selective retransmission，不依赖无损 PFC。[40][41]
· OCP Falcon Transport Protocol（Google 贡献，1.0 介绍 PPT 已解析）
  明确 "Relaxed Ordering Modes" 与 "Orders Transactions due to out-of-order network
  arrivals"——即传输层显式承认乱序到达并在端侧恢复顺序。[42]
· IETF：RFC 4737《Packet Reordering Metrics》（已通读）与 RFC 5236《Improved Packet
  Reordering Metrics》。这是"乱序"的度量标准（RBD、RRD、迟滞、字节偏移等），
  做测试验收、写指标口径时用它，不要自造指标。[43]
· 相关但不同的标准：IEEE 802.1CB FRER（冗余帧消除）也会产生乱序，802.1 Nendica 文稿
  明确把"统一在网重排框架"覆盖 PLB 与 FRER 两类场景。[39]
· 学术源头（想追根溯源时看这篇）：Turner 2003 年就给出信元重排的经典解法——时间戳 +
  时间有序重排缓冲，并指出固定阈值重排器在突发流量下会失效，提出自适应重排器。[44]

==============================
四、云厂商/大客户自研（客户侧最硬的证据）
==============================
· Meta：Disaggregated Scheduled Fabric（2025-10-20 工程博客，已通读）
  原文："packets will be broken into cells, sprayed across the fabric, and
  subsequently reassembled at the hardware before being delivered back to the
  Ethernet domain." 并说明用 credit 授权 + VOQ 保证无损，重排在 fabric 域的接口节点
  硬件完成，"ensuring in-order delivery to end hosts"。[34]
  这篇是"超大规模甲方自研 scheduled fabric"最完整的一手材料。
· 阿里云：
  - Bifrost（NSDI'26，已读摘要）：下一代 VPC 网络，"RTT-aware multipath packet
    spraying"，通过 "in-place guest reordering" 保证按序交付，延迟 bitmap ACK。[36]
  - ConWeave（SIGCOMM 2023，NUS + 阿里，PDF 已通读）：在目的 ToR 做在网重排，
    P4/Tofino2 实现，per-RTT 延迟监测 + 频繁切路径，"keeping out-of-order packets at
    bay"，平均/99 分位 FCT 最多改善 42.3%/66.8%。[35]
· AWS：SRD（Scalable Reliable Datagram）。ODCC 报告把它列为"乱序传输网络技术最早
  的提出者"，本次未单独取 AWS 原论文，标注为二手引用。[2]
· Google：Falcon（OCP 开放规范）见上。[42]

==============================
五、中国移动 GSE：时间线 + 招标实据（重点）
==============================
时间线（每一步都有出处）：
· 2023-05 发布《全调度以太网技术架构白皮书》，联合 10 余家国内企业；提出 PKTC、DGSQ。
  白皮书对"重组"的定义最具体："可将同一个入口 Leaf 节点发往同一个出口 Leaf 节点的
  报文组成一个解乱序队列，即在每个报文容器内的所有数据包添加相同的序列号（容器的
  序列）以及源 GSP ID，下行收到这些报文后，可基于源 GSP ID 和序列号进行解乱序处理。"
  并说明容器内报文走唯一路径，"以降低出口 GSP 节点解乱序压力"。[1]
· 2023-08 启动"GSE 推进计划"；2024-09-27 中国算力大会发布 GSE 全套标准 + 首套商用设备。
  标准分三块：GSE1.0（网络侧优化，即 GSE-N2N）、GSE2.0（全面革新转发机制与协议栈）、
  GSE-E2E（端网协同，"端侧乱序重排及快速丢包重传"，商用网卡芯片已完成开发）。[17]
· 2024-10 首个 GSE 招标落地：中国移动研究院 2024 年协同创新基地实验室用智算中心交换机
  采购，两个标包均由锐捷独家中标——标包一 RoCE 交换机 10 台（64×400G 汇聚 8 台、
  128×400G 接入 2 台）报价 233.7 万元（不含税）；标包二 GSE 盒式 4 台（100G 汇聚 2 台、
  400G 接入 2 台）报价 440.8 万元（不含税）。[16]
  这条很重要：它是"GSE 从标准走到采购"的第一个可查证据，规模小但性质是首标。
· 2025-10-12 发布 GSE 2.5 版本协议标准 + "国芯国连"生态攻坚计划：
  全面支持"RDMA 全操作类型乱序接收机制（覆盖 Write/Read/Atomic/Send）"、基于状态感知
  的多路径负载均衡；规划 51.2T 国产 GSE 芯片及交换机，2027 年上半年具备十万卡级交付能力。[18]
· 2026-11-12 中兴发布业界首款全面支持 GSE 的 51.2Tbps 盒式交换机（见上）。[6]

集采层面（可查的公开招标公告）：
· 2024-2025 年新型智算中心采购（CMCC20240500088）：AI 服务器 7994 台 + 白盒交换机 60 台，
  分 2 标包，标包 2 由 1 家中标 100%。技术规范书未随公告公开，公告正文只到"具体详见
  技术规范书"。[21]
· 2026-2027 年（一年期）RoCE 交换机集采（CMCC20260500027）：约 1790 台，6 个标包，
  含 51.2T 盒式 380 台、自主可控 400G 框式 360 台、自主可控 12.8T 盒式 210 台、
  12.8T+25G 盒式 360 台、51.2T 白盒 100 台、自主可控 51.2T 盒式等；并附《RoCE 交换机
  同质化判定准则及处理原则》。[20]

判断（明确标注为判断，不是原文）：GSE 的"乱序重排"要求写在技术规范书和企标里，
公开公告只体现整机形态、国产化比例、容量档位。要把"是否要求支持乱序重排"作为
废标/加分项，必须买标书或向移动研究院要企业标准文本，光看公告查不到。

==============================
六、政企/政府采购：目前查到什么、没查到什么
==============================
· 已核实的一份真实标书（河南，2026-07，数据中心核心交换机 2 套）：
  技术要求写的是"★国产化芯片交换机，正交 CLOS 架构，≥2 主控槽位、≥6 个独立交换网板、
  ≥8 业务槽位"，以及交换容量/包转发率、M-LAG、VxLAN、Telemetry、流量无损；
  全文没有出现"信元""乱序""重排"字样。（原文写"交换容量≥1800Tbps"，量纲疑有笔误，
  引用时建议只引架构与槽位条款。）[22]
· 紫金山实验室"国产高性能智算交换互联设备"公开招标（2025-10-31 发布，预算与参数
  未取到：页面反爬，curl 返回 0 字节），仅见检索摘要，未确认，不建议直接引用。
· 结论：政企标书目前主要约束"国产芯片 + 正交 CLOS + 槽位/容量 + 无损"，重组与乱序
  能力通常体现在厂商技术偏离表、第三方测试报告或POC用例里，而不是公告正文。

==============================
七、可直接引用的"一句话"清单（写材料时最省事）
==============================
· 交换机做重组的本质（Broadcom）："Packets are split into cells; cells are sprayed
  across all the available paths and reassembled at the destination switch."[28]
· 交换机做重组的本质（Arista）："split into cells ... sprayed across all possible
  fabric paths ... reassembled by the receiving packet processor."[26]
· 网络侧 vs 端侧重组的取舍（ODCC）："由网络设备来做数据流保序后再发送给网卡……
  实现复杂度高……需要较大的缓存空间，进而加大了数据包转发时延。"[2]
· 为什么需要它（华为）："逐流负载分担可以保证同一条流内报文不会出现乱序，但是容易
  出现 HASH 极化……逐包负载分担虽然可能导致报文乱序，但……负载分担更加均匀。"[11]
· 逐包的代价（新华三官方手册）："同一个数据流的多个数据包的转发路径可能不同，
  因此接收端可能会出现报文乱序的问题。"[10]
· 标准化现状（IEEE 802.1）：三种部署形态 + "End-host reordering is optimal" 仅在
  同构网卡环境成立；异构环境交换机重排更划算（10 万 XPU 集群只有 1~5K 台交换机，
  对比 10 万块网卡）。[39]

==============================
八、检索覆盖与未证实清单（如实交代）
==============================
未拿到全文/未确认的：
1. Broadcom BCM88890 产品页、2023-04-18 新闻稿：前端渲染，只读到检索摘要。
2. Arista AI-Network-WP.pdf：下载不完整（4.9/5.4MB），解析 0 页。
3. UEC Specification v1.0.1：15MB 只取到 3.9MB，未做全文核对。
4. 锐捷 RG-S6900AI 产品彩页 PDF（zlkfile 两个链接）：返回 394 字节/XML 错误页。
5. 紫金山实验室招标详情页：反爬，未取到参数。
6. 中国移动 GSE 技术规范书、RoCE 集采技术规范书：未公开。
7. 华为 Eth-Trunk & M-LAG 白皮书（讲聚合链路乱序）：PDF 链接返回 HTML，未取到。
8. UfiSpace S9725-64E 数据手册：下载失败。
9. 中国联通 2024 年数据中心交换机集采（12045 台）只在他方研报摘要中出现，未核实原始公告。
10. AWS SRD 原始论文未取，仅通过 ODCC 报告二手引用。

方法论说明：以上每条"已通读/已解析"的，都是本次用 curl 直接下载 + PDF 文本抽取
（PyMuPDF）后读到的正文；标注"仅检索摘要"的，没有当作事实使用。

==============================
九、建议的下一步（要更深材料时的路径）
==============================
1. 供应商：向 Broadcom / Arista / Cisco 索取 NDA 版 architecture guide（公开白皮书
   通常省略重排缓冲深度、超时策略、乱序深度上限）；向华为/新华三/锐捷要"信元交换/
   DDC 技术白皮书"完整版 + 第三方测试报告。
2. 招标：中国移动采购与招标网 b2b.10086.cn（需注册购买标书）；重点看"技术规范书"
   附件里的"多路径/保序/乱序"条款。
3. 标准：CCSA 下载 YD/T 6991-2026 全文；跟踪 IEEE 802.1 Nendica（PLB 议题）；
   UEC 成员可拿完整规范。
4. 学术：SIGCOMM/NSDI 近三年 packet spraying / reordering 方向（ConWeave、Bifrost
   已列；另有 Rondo、Ordered Chaos、Ofan 等 2026 年新稿，本次仅见摘要）。

==============================
十、可复用的检索词
==============================
中文：信元交换、信元喷洒、报文重组、乱序重排、保序、解乱序队列、逐包负载分担、
      全调度以太网、PKTC、DGSQ、DDC、NCP、NCF、正交 CLOS
英文：cell spraying、packet spraying、scheduled fabric、in-network reordering、
      out-of-order delivery、reorder buffer、packet-level load balancing (PLB)、
      direct data placement (DDP)、fully scheduled fabric、disaggregated chassis

Sources:
[1] http://221.179.172.81/images/20230509/69801683620773612.pdf — 中国移动研究院《全调度以太网技术架构白皮书》（2023）
[2] https://www.odcc.org.cn/download/p-1834160815270092801.html — ODCC《以太网端侧无拥塞乱序传输网络技术报告》
[3] https://www.zte.com.cn/content/dam/zte-site/res-www-zte-com-cn/mediares/magazine/publication/com_cn/article/202304/11.pdf — 中兴通讯《面向新型智能计算中心的全调度以太网技术》
[4] https://www.zte.com.cn/china/about/magazine/zte-technologies/2025/4/3/8.html — 中兴通讯《GSE关键技术及产品实现》
[5] https://www.zte.com.cn/content/dam/zte-site/res-www-zte-com-cn/mediares/zte/bn-files/%E9%9D%A2%E5%90%91%E6%99%BA%E7%AE%97%E5%9C%BA%E6%99%AF%E7%9A%84%E9%AB%98%E6%80%A7%E8%83%BD%E7%BD%91%E7%BB%9C%E7%99%BD%E7%9A%AE%E4%B9%A6_20250224.pdf — 中兴通讯《面向智算场景的高性能网络白皮书》
[6] https://zte.com.cn/content/zte-site/www-zte-com-cn/china/about/news/20261112C1.html — 中兴通讯：业界首款全面支持GSE的51.2Tbps盒式交换机（2026-11-12）
[7] https://www.h3c.com/cn/d_202505/2457259_233453_0.htm — 新华三 DDC 架构介绍（信元交换/VOQ）
[8] https://www.h3c.com/cn/dres/202507/02/20250702_88207_%E6%96%B0%E5%8D%8E%E4%B8%89DDC%E6%8A%80%E6%9C%AF%E7%99%BD%E7%9A%AE%E4%B9%A6_0_30005_0.pdf — 新华三《DDC技术白皮书》（2025-07）
[9] https://www.h3c.com/cn/d_202508/2610534_30005_0.htm — 新华三：DDC“信元魔法”（网络侧重组与IB对比）
[10] https://www.h3c.com/cn/Service/Document_Software/Document_Center/Home/Switches/00-Public/Learn_Technologies/Technical_Topics/H3C_HASH-12019-Long/?CHID=872710 — 新华三《数据中心交换机HASH负载分担专题》6W101
[11] https://info.support.huawei.com/info-finder/encyclopedia/zh/detail?action=queryEntityDetail&keyword=NPLB-ER — 华为 Info-Finder：什么是 NPLB-ER
[12] https://e.huawei.com/cn/blogs/enterprise-networking/campus/brand-new-campus-network-engine — 华为：CloudEngine S12700E 的 NGSF 信元交换架构
[13] https://patents.google.com/patent/WO2012162949A1 — 华为专利 WO2012162949A1 报文重组重排序方法、装置和系统
[14] https://ruijie.com.cn/cp/jh-shjzhx-sjzxhx/rgs694018oc20f4 — 锐捷 RG-S6900AI/S6940 DDC 产品页（信元交换）
[15] https://ruijie.com.cn/gy/xw-gs/94069 — 锐捷：GSE—中国首个商用智算中心网络标准发布
[16] https://finance.sina.com.cn/tech/roll/2024-10-18/doc-incsxqvm2062408.shtml — C114/新浪：中国移动GSE首标花落锐捷网络（2024-10-18）
[17] https://m.c114.com.cn/w118-1274916.html — C114：中国移动发布GSE全套标准及首套商用设备（2024-09）
[18] https://finance.sina.com.cn/roll/2025-10-13/doc-inftucqf2788423.shtml — 新浪：中国移动发布GSE 2.5版本标准（2025-10-12）
[19] https://hbba.sacinfo.org.cn/stdDetail/bf40ed9df854764ecac2d61274b3351401d40a2fbf2e5d737a25cbc4e4fdbbd4 — 全国标准信息公共服务平台：YD/T 6991-2026《全调度以太网总体技术要求》
[20] https://www.ggzy.gov.cn/information/deal/html/b/0067/0101/20260227/0067eb23087856b84e09bc543d437631c7a5.html — 全国公共资源交易平台：中国移动2026-2027年RoCE交换机集采招标公告
[21] https://zhengxin-pub.cdn.bcebos.com/tender/2398372a308872b5a61b04bc0faec4c2/%E4%B8%AD%E5%9B%BD%E7%A7%BB%E5%8A%A82024%E5%B9%B4%E8%87%B32025%E5%B9%B4%E6%96%B0%E5%9E%8B%E6%99%BA%E7%AE%97%E4%B8%AD%E5%BF%83%E9%87%87%E8%B4%AD_%E6%8B%9B%E6%A0%87%E5%85%AC%E5%91%8A.pdf — 中国移动2024-2025年新型智算中心采购招标公告（白盒交换机60台）
[22] https://zfcg.henan.gov.cn/cmsweb35rc67w/henan/rootfiles/2026/07/02/f3b435e426cf4691aed860952eaa971f.pdf — 河南政府采购：数据中心核心交换机技术要求（国产芯片/正交CLOS）
[23] https://www.cisco.com/c/en/us/solutions/collateral/silicon-one/evolve-ai-ml-network-silicon-one.html — Cisco：Evolve your AI/ML Network with Cisco Silicon One
[24] https://www.ciscolive.com/c/dam/r/ciscolive/global-event/docs/2024/pdf/BRKARC-1011.pdf — Cisco Live BRKARC-1011：Cisco Silicon One（2024）
[25] https://www.ciscolive.com/c/dam/r/ciscolive/global-event/docs/2025/pdf/BRKMSI-2001.pdf — Cisco Live BRKMSI-2001：Silicon One 架构（2025）
[26] https://www.arista.com/assets/data/pdf/Whitepapers/7800R4-Platform-Architecture-WP.pdf — Arista《7800R4 Platform Architecture》白皮书
[27] https://www.arista.com/assets/data/pdf/Arista-Etherlink-Smart-Networking-Portfolio-Solution-Brief.pdf — Arista Etherlink 智能网络方案简介
[28] https://docs.broadcom.com/doc/Unleashing-the-Power-of-AI-ML — Broadcom《Unleashing the Power of AI/ML》白皮书
[29] https://docs.broadcom.com/doc/BCM88690-9-6-Tb/s-Integrated-Packet-Processor-Traffic-Manager-and-Fabric-Interface-Single-Chip-Device-DS — Broadcom BCM88690 (Jericho2) 数据手册
[30] https://www.broadcom.com/products/ethernet-connectivity/switching/stratadnx/bcm88890 — Broadcom Jericho3-AI (BCM88890) 产品页
[31] https://www.broadcom.com/company/news/product-releases/61156 — Broadcom：Jericho3-AI 发布新闻稿（2023-04-18）
[32] https://packetpushers.net/blog/a-look-at-broadcoms-jericho3-ai-ethernet-fabric-schedules-credits-and-cells — Packet Pushers：A Look At Broadcom's Jericho3-AI Fabric
[33] https://drivenets.com/wp-content/uploads/DriveNets_9300F_Datasheet_Sep2026.pdf — DriveNets DN-9300F 数据手册（双 Ramon3、信元交换）
[34] https://engineering.fb.com/2025/10/20/data-center-engineering/disaggregated-scheduled-fabric-scaling-metas-ai-journey — Meta Engineering：Disaggregated Scheduled Fabric（2025-10-20）
[35] https://www.comp.nus.edu.sg/~lijl/papers/conweave-sigcomm23.pdf — ConWeave（SIGCOMM 2023）论文PDF
[36] https://www.usenix.org/conference/nsdi26/presentation/fan — Bifrost（NSDI'26，阿里云VPC多路径传输）
[37] https://developer.nvidia.com/blog/powering-next-generation-ai-networking-with-nvidia-supernics — NVIDIA：Spectrum-X 自适应路由与 SuperNIC DDP
[38] https://mentor.ieee.org/802.1/dcn/24/1-24-0007-02-ICne-load-balancing-challenges-in-ai-fabric.pdf — IEEE 802.1 Nendica：AI Fabric 负载均衡挑战（1-24-0007-02）
[39] https://mentor.ieee.org/802.1/dcn/26/1-26-0048-00-ICne-follow-up-discussion-of-switch-controlled-packet-level-load-balancing-plb-from-in-network-reordering-perspective.pdf — IEEE 802.1 Nendica：交换机控制PLB与在网重排（1-26-0048-00）
[40] https://ultraethernet.org/wp-content/uploads/sites/20/2025/10/UE-Specification-1.0.1.pdf — UEC Specification v1.0.1（2025-09-05）
[41] https://www.ipinfusion.com/technology/ultra-ethernet — IP Infusion：Ultra Ethernet 技术解读（UET/乱序/喷洒）
[42] https://opencompute.org/documents/ocp-specification_-falcon-transport-protocol-1-0-presentation — OCP：Falcon Transport Protocol 1.0 介绍（relaxed ordering）
[43] https://www.rfc-editor.org/rfc/rfc4737.txt — RFC 4737 Packet Reordering Metrics
[44] https://www.arl.wustl.edu/~jon.turner/pubs/2003/allerton03rsq.pdf — Turner：Resilient Cell Resequencing in Terabit Routers（2003）
