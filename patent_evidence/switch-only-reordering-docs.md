交换机侧"报文重组 / 乱序重排"资料清单（只保留网络设备侧重排）
2026-11-25 修订：按"重排必须发生在交换机上"重新裁剪，端侧（网卡/DPU）方案全部剔除。

==============================
零、范围与结论
==============================
范围：只收"乱序数据包在交换机（入口/出口线卡、DDC 的 NCP、scheduled fabric 的
egress 芯片）内部完成重组并按序发出"的方案。凡是"交换机喷洒、网卡/DPU 重排"的，
一律列入第七节剔除清单。

结论（三条）：
1. 交换机侧能做重排的商用实现只有三类载体：
   A. 框式/DDC 的信元（cell）交换网 —— 入口切片、跨交换网喷洒、出口线卡按序号重组；
   B. scheduled fabric 的包级喷洒 + egress 重排（Cisco Silicon One DSF、Meta DSF）；
   C. 可编程盒式交换机的在网重排（ConWeave 一类，P4/Tofino）。
   普通固定功能盒式交换机（非可编程、非框式）目前没有公开的交换机侧重排实现。
2. 同一个厂商内部路线可能相反：Cisco 的 Nexus 9500 框式是"信元+出口重组"，Silicon One
   的 DSF 是"整包喷洒+egress 重排"；Broadcom 的 Jericho 是"信元+目的端重组"，Tomahawk
   明确"包序不变"。引用时必须绑定产品线，不能只说"某厂商支持重排"。
3. 对投标/方案最有用的一句话：交换机侧重排的价值就是"端侧零改造"，这也是 H3C/锐捷
   DDC 与 GSE-N2N 相对 UEC 路线的核心卖点（GSE 的端侧版本是 GSE-E2E，不在本清单内）。

==============================
一、逐厂商：交换机侧实现与可引原文
==============================

【Cisco】两条产品线，两种机制，都有可引原文
1) Nexus 9500 R 系列（框式，信元交换 + 出口线卡重组）—— 最直接的"交换机做重组"证据
   文档：《Cisco Nexus 9500 R-Series Line Cards and Fabric Modules》白皮书（15 页，已解析）
   原文："The R-Series uses cell-based fabric to perform traffic forwarding between the
   ingress and egress line cards... frames are segmented into variable length cells on
   the ingress line cards and transferred over the fabric to the egress line card, where
   they are reassembled into frames." 并写明变长信元 64–256 字节、入口 VOQ、按端口+优先级的
   credit 授权。[45]
   要点：重组发生在 egress line card；VOQ+credit 保证重组前不丢包。这是"框内重组"的标准范式。
2) Cisco Silicon One / Fully Scheduled Fabric（DSF，包级喷洒 + egress 重排）
   原文（cisco.com）："Scheduled Ethernet sprays packets across all available links and
   re-orders the packets within a flow at the egress of the network."[23]
   原文（Cisco Live 2025 BRKMSI-2001）："Packets are sprayed across fabric elements when
   sent from ingress to egress via Fabric cards and reordered at egress"，并给出
   "Per Packet Load Balancing at Fabric" 的 VOQ/IFG/Fabric Card 路径图。[25]
   原文（BRKARC-1011 2024）：负载均衡方式对比表里列 "Spray & re-order (optionally) in
   smartNIC"，DSF "re-orders packets on the egress switch"。[24]
   注意：Silicon One 喷洒的是"包"不是"信元"，这是与 Nexus 9500 的机制差别。

【Broadcom】信元 + 目的端重组，且已被 OCP 标准化成 DDC 整机规范
   原文（官方白皮书）："Packets are split into cells; cells are sprayed across all the
   available paths and reassembled at the destination switch."（Jericho 系列）
   同一文档对 Tomahawk 写明 "The packet order is still maintained."（不产生乱序，也就
   不需要重排）[28]
   佐证：Packet Pushers 对 Jericho3-AI 的解读——scheduled fabric，leaf=Jericho3-AI、
   spine=Ramon，credit 授权，PLB spray 到全部 fabric 链路[32]。
   佐证：DriveNets DN-9300F（双 Ramon3）数据手册——Fabric-Scheduled Ethernet、102.4T
   信元交换、21.6B cells/s、self-routing fabric with dynamic load balancing[33]。
   硬件底稿：Jericho2/BCM88690 数据手册（98 页已解析）确认器件自带 Fabric Interface，
   与 StrataDNX Fabric Element（Ramon）互操作，可做单级 fabric 的 DCI 交换机[29]。
   标准化：OCP 已把 DDC 做成公开硬件规范——《DDC V3 Base Specification Rev 5.0》
   （2023-10-06，66 页）[49] 与《J2 DDC Routing System 硬件规格与用例》（28 页）[50]。
   这两份是"DDC 不是某家私有方案"的最硬证据，但注意它们定义的是机框/板卡/管理面，
   不含重排算法细节（我在 10 万字正文里 grep 过 reorder/resequence，无相关条款）。

【Arista】7800R4：cell 切片→全路径喷洒→接收侧 PP 重组
   原文："Packets crossing the fabric are split into cells before being sprayed across
   all possible fabric paths before being reassembled by the receiving packet
   processor."[26]
   同系列方案简介：R4-AI 一代为 "fully-scheduled, 100% fair internal architecture" +
   "congestion free traffic spraying fabric"[27]。

【新华三 H3C】文档最完整：中文白皮书 + 英文 6W100，都有"重组"专节
   中文原文：NCP 按 SystemPort 入 VoQ，有令牌则切片并加 Cell 封装（头含 ModID、PortID），
   喷给 NCF；"NCP4 收到 Cell 报文后，根据序号进行重组"，再用 Cell 头里的封装索引补齐
   二层头发出。[7][8]
   英文 6W100 有独立小节 "Cell reassembly"，并说明每信元独立哈希：
   "Each cell is hashed independently based on its header information. After hashing,
   cells are distributed across multiple equal-cost paths"；"the related cells are
   reassembled into the original data flow at the destination"。[46]
   定位原文："与 IB 相比，DDC 技术在网络侧重组数据报文，无需网卡支持硬件报文重组功能，
   实现了多品牌网卡的兼容。"[9]
   代价（同厂官方手册）：逐包/逐信元模式下"接收端可能会出现报文乱序的问题，在该模式下
   需确保接收端支持报文乱序重组的功能"——注意这句是讲"端侧也要能收乱序"，与 DDC 的
   "网络侧重组"是两个层次，写方案时别混。[10]

【锐捷 Ruijie】DDC：Cell 切片 + VOQ/Credit + 与端侧解耦
   原文："通过把报文切分成大小一致的 Cell 单元，并将它们逐一转发，实现跨 NCP 流量的
   高效均衡转发"；VOQ+Credit 做路径感知，"只在所有可用的路径上进行负载均衡"；
   "与端侧设备（如网卡、GPU 等）解耦，不同类型端侧设备混组网下也能保持高效吞吐"。[14]
   落地佐证：GSE 试点"通过动态负载均衡、路径切换、流量排序等均衡调优手段，网络利用率
   超过 95%"[15]；GSE 首标两包均由锐捷独中（标包二 GSE 盒式 4 台、440.8 万元不含税）[16]。

【华为】CE16800 变长信元 + 动态选路；S12700E NGSF 出线卡重组
   CE16800 详版彩页原文："（25GE、40GE、100GE、400GE）均支持信元交换，高效率的变长
   信元交换，具备动态选路能力，流量均衡分担到多个交换网"，并有 VoQ 与正交 Clos。[47]
   注意：该彩页只写"信元交换+动态选路"，没有明写"出口重组"；重组表述见 NGSF 那篇：
   "将数据包进行信元切片……送至最佳的交换网……由出线卡进行信元重组后完成到最终用户的
   交付"（CloudEngine S12700E）。[12]
   专利：WO2012162949A1 用"源标识+报文序列号+信元序列号"三级排序完成重组，明确针对
   "不同信元经过交换网不同路径、到达目的端口时乱序"。[13]

【中兴 ZTE】ZXR10 9900X：CELL/VOQ 架构
   原文（中兴技术简讯 2025-04）："ZXR10 9900X 采用业界领先的 CELL/VOQ 交换架构"，
   核心器件为中兴微电子自研。[48]
   另一条线是 GSE 的 PKTC（网络侧保序版本，见第四节），两者不要混：9900X 是信元交换，
   GSE 是报文容器级喷洒。

【白盒/第三方】DriveNets DN-9300F（双 Ramon3）见上[33]；OCP DDC 规范见上[49][50]。

==============================
二、标准：只挑与"交换机侧重排"直接相关的
==============================
1. IEEE 802.1 Nendica（1-26-0048-00，2026）——唯一把"交换机重排"当标准议题推进的文档
   · 三种部署形态：Endpoint-controlled（网卡喷洒+网卡重排）/ Switch+Endpoint hybrid
     （交换机喷洒+网卡重排）/ Switch-controlled（交换机喷洒+交换机重排）。你要的是第三种。
   · 交换机重排的实现要求：每包 SN 或每组 SN（packet-group，组内不重排、仅组首包参与
     排序，"reduces reordering complexity and saves switch resources"）；流标识建议显式
     携带 ingress switch ID（否则每 ingress leaf 要在 egress 维护 N 条重排表）；重排
     缓冲深度、逐包重排定时器、overflow-action / timeout / reorder-granularity 等管理
     对象，以及 ooo/丢序/重复序号计数器。
   · 适用性判断："End-host reordering is optimal"只在同构网卡环境成立；异构环境交换机
     重排更划算——10 万 XPU 集群只有 1~5K 台交换机，对比 10 万块网卡。[39]
   · 2024 版（1-24-0007-02）给出"packet-spray 是 AI fabric 趋势"的实验数据。[38]
2. YD/T 6991-2026《全调度以太网总体技术要求》
   2026-06-01 发布、2026-09-01 实施，CCSA 归口。范围："系统架构、负载均衡、全局动态
   调度机制、控制面系统、网络健壮性"。[19]（GSE-N2N 的行业标准载体，投标引用优先）
3. RFC 4737 / RFC 5236：乱序度量（RBD、RRD、迟滞、字节偏移）。做验收指标时用，别自造。[43]
4. 理论底稿：Turner 2003《Resilient Cell Resequencing in Terabit Routers》——时间戳 +
   时间有序重排缓冲；指出固定阈值重排器在突发流量下失效，提出自适应重排器。[44]

==============================
三、云厂商/大客户：交换机侧重排的工程实践
==============================
· Meta DSF（2025-10-20）："packets will be broken into cells, sprayed across the fabric,
  and subsequently reassembled at the hardware before being delivered back to the
  Ethernet domain"，由 fabric 域接口节点的硬件重组，"ensuring in-order delivery to end
  hosts"；配合 credit 授权 + VOQ 做无损。[34]
  —— 这是"甲方自研、重排在网络里做、端侧不动"的最完整公开材料。
· 阿里 ConWeave（SIGCOMM 2023，NUS+阿里）：在目的 ToR 做在网重排，P4/Tofino2 实现，
  per-RTT 时延监测 + 频繁切路径，"keeping out-of-order packets at bay"，平均/99 分位
  FCT 最多改善 42.3%/66.8%。[35]
  —— 这是"商品可编程交换机做重排"的可行性证明；注意它需要可编程芯片和逐流状态。
· 中国移动 GSE-N2N（网络侧保序版本）：
  白皮书原文："可将同一个入口 Leaf 节点发往同一个出口 Leaf 节点的报文组成一个解乱序
  队列，即在每个报文容器内的所有数据包添加相同的序列号（容器的序列）以及源 GSP ID，
  下行收到这些报文后，可基于源 GSP ID 和序列号进行解乱序处理"；容器内报文"将被负载
  均衡到唯一路径进行转发……以降低出口 GSP 节点解乱序压力"。[1]
  —— 关键设计取舍：不做逐包喷洒，而是"容器级喷洒"，把重排压力控制在容器粒度，
  这是交换机侧重排能落地的一个务实解。
  为什么不用信元：中兴的对比是——若按信元切分并在出口"对信元进行排序及重组"，信元头
  开销大、带宽损耗多；同一报文容器标相同标识、走同一路径，可"保证同属于一个报文容器的
  数据包保序传输"，代价是容器内的负载均衡粒度变粗。[3][4]
  行业侧的同一结论："逐包喷洒均匀度最好，但端侧乱序重排需要较大的缓存，同时还要兼顾
  时延和实现成本"（中兴牵头、中国联通研究院参与编制的白皮书）[5]。

==============================
四、工程参数清单（写方案/答标时会被追问的点）
==============================
按上面文档能对上的参数，逐项给依据：
1. 重组点：egress line card（Cisco N9500R）[45] / NCP（H3C、锐捷）[8][14] / 接收侧 PP
   （Arista）[26] / fabric 域接口节点（Meta）[34]。
2. 切分颗粒度：变长信元 64–256B（Cisco）[45]；等长 Cell（H3C/锐捷）[7][14]；整包（Cisco
   Silicon One）[25]；报文容器 PKTC（GSE）[1]。
3. 序号与流标识：每包 SN 或每组 SN；建议带 ingress switch ID 做聚合[39]；GSE 用
   源 GSP ID + 容器序号[1]；华为 Tight 用源标识+报文序列号+信元序列号[13]。
4. 重排窗口/缓冲深度：直接决定可容忍乱序深度；缓冲满或超时的处理策略（overflow-action、
   timeout、逐包定时器）[39]；理论侧的自适应阈值思路[44]。
5. 队头阻塞与丢包：重排引擎不能无限等待，每包独立定时器、超时弹出[39]；无损靠
   VOQ+credit（Cisco/H3C/锐捷）[45][7][14] 或 PFC/ECN。
6. 对时延的影响：网络侧重组要付"缓存+复杂度"代价，这是 ODCC 报告给出的定性结论[2]。
7. 端侧是否需改造：交换机侧重排 = 端侧零改造（H3C 对 IB 的核心差异点）[9]。

==============================
五、招标/采购侧（只保留与交换机侧能力相关的）
==============================
· 中国移动 GSE：2023-05 白皮书[1] → 2023-08 推进计划 → 2024-09-27 全套标准（GSE1.0/N2N、
  GSE2.0、GSE-E2E）[17] → 2024-10 首标（锐捷独中，GSE 盒式 4 台/440.8 万元）[16] →
  2025-10-12 GSE 2.5[18] → 2026-11 中兴 51.2T GSE 盒式[6]。
  其中与"交换机侧重排"直接相关的是 GSE-N2N：重排在出口 GSP（交换机）完成；GSE-E2E 才是
  把重排下沉到网卡，不在本清单。
· 中国移动 2026-2027（一年期）RoCE 交换机集采：约 1790 台、6 标包，含 51.2T 盒式 380 台、
  自主可控 400G 框式 360 台、51.2T 白盒 100 台等[20]。
· 2024-2025 新型智算中心采购：AI 服务器 7994 台 + 白盒交换机 60 台，技术规范书未公开[21]。
· 政企（河南，2026-07）：只写"国产化芯片、正交 CLOS、≥6 独立交换网板、M-LAG、VxLAN、
  流量无损"，全文无"信元/乱序/重排"[22]。
· 判断：公开公告层面不写重排要求；GSE-N2N 与 DDC 类项目的"网络侧保序"条款在技术规范书/
  企标里，要买标书或向研究院索取。

==============================
六、剔除清单（这些是端侧重排，别再用）
==============================
· NVIDIA Spectrum-X：交换机喷包、SuperNIC 用 DDP 按序落位——重排在网卡。[37]
· UEC/UET 1.0.1：packet spraying + out-of-order delivery with DDP at the NIC。[40][41]
· OCP Falcon（Google）：relaxed/flexible ordering，在端侧恢复顺序。[42]
· 阿里 Bifrost：in-place guest reordering（端侧）。[36]
· 华为 NPLB-ER：明确"网络设备逐包分担、服务器侧乱序接收和重排"，重排不在交换机。[11]
· GSE-E2E：端侧乱序重排（GSE 的端网协同版本）。[17]
· Eunomia（arXiv 2412.08540）：给 RDMA 网卡加排序层，FPGA 实现；顺带给出"ConWeave 比
  ECMP 好 52%/85%"的对比数据，可当背景，但不是交换机方案。[51]
用途说明：这些文档里"switch sprays"的部分仍可参考（喷洒机制相同），但重排机制不适用。

==============================
七、未证实/本次没拿到的
==============================
1. Cisco Nexus 9500 Cloud Scale 版白皮书（white-paper-c11-737199.pdf）：官网返回 513 字节
   拦截页，只确认到 R 系列（已解析 15 页）。Cloud Scale 是否同样出口重组未确认。
2. Cisco Live BRKDCN-3939（Nexus 9000 架构，104 页）已下载，但全文无 "cell" 关键词，
   对重组无增量信息。
3. OCP DDC V3 / J2 规范：重排算法不在规范范围内（grep reorder/resequence 无结果）。
4. Broadcom BCM88890 产品页[30]与 2023-04-18 新闻稿[31]：前端渲染，仅检索摘要；已用
   Packet Pushers + DriveNets 交叉印证。
5. Arista AI-Network-WP.pdf 下载不完整（4.9/5.4MB，0 页），未采用。
6. 紫金山实验室招标页反爬；中国移动 GSE/RoCE 技术规范书未公开。

==============================
八、下一步（按性价比排序）
==============================
1. 先读三份：Cisco N9500 R 白皮书[45]（框内重组范式）→ H3C 英文 6W100[46]（cell 级
   哈希+重组，写得最清楚）→ IEEE 802.1 1-26-0048[39]（重排窗口/超时/管理对象）。
2. 若要评估"能不能在普通盒式机上做"：看 ConWeave[35]（P4 实现）与 802.1 的
   switch-controlled 模式，评估逐流状态与缓冲是否可承受。
3. 若要投 GSE 类标：拿 YD/T 6991-2026[19] + GSE 白皮书[1] 的 N2N 章节，把"解乱序队列"
   "源 GSP ID + 容器序号"写成技术响应条款。
4. 若要对比厂商：按"颗粒度（cell/包/PKTC）+ 重组点 + 是否需网卡配合 + 有无公开原文"
   四列做表，我这份清单可以直接当表格的行。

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
[45] https://people.ucsc.edu/~warner/Bufs/white-paper-c11-738392.pdf — Cisco《Nexus 9500 R-Series Line Cards and Fabric Modules》白皮书（变长信元+出口重组）
[46] https://www.h3c.com/en/Support/Resource_Center/EN/Switches/Catalog/S12500AI/S12500AI/Technical_Documents/Technology_Literature/Technology_White_Papers/DDC_WP — H3C《DDC Technology White Paper》6W100（英文版，含 Cell reassembly 章节）
[47] https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/0c8c0e3089fb4253aad46101d42cbc2c/M1T1A669N745955333317652680/%E5%8D%8E%E4%B8%BACloudEngine%2016800%E6%95%B0%E6%8D%AE%E4%B8%AD%E5%BF%83%E4%BA%A4%E6%8D%A2%E6%9C%BA%E8%AF%A6%E7%89%88%E5%BD%A9%E9%A1%B5-%E4%BF%A1%E5%88%9B_1_.pdf — 华为 CloudEngine 16800 详版彩页（变长信元交换+动态选路+VoQ）
[48] https://zte.com.cn/content/dam/zte-site/res-www-zte-com-cn/mediares/magazine/publication/tech_cn/pdf/202504.pdf — 中兴通讯技术简讯 2025-04（ZXR10 9900X 的 CELL/VOQ 架构）
[49] https://www.opencompute.org/documents/ddc-v3-ocp-base-specification-revision-5-0-pdf — OCP《DDC V3 Base Specification Rev 5.0》（2023-10-06）
[50] https://www.opencompute.org/documents/ocp-hardware-specifications-and-use-case-description-for-j2-ddc-routing-system-pdf — OCP《J2 DDC Routing System 硬件规格与用例》
[51] https://arxiv.org/abs/2412.08540 — Eunomia（arXiv 2412.08540，网卡侧重排，作为排除对照）
