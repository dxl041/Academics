高价值特性论证：两处纠错与补强（v2）
针对质疑：(1) 标书只要求逐包，没要求交换机侧重排；为何不引 GSE 标书。
          (2) 友商做逐包+重排，但没人按 DToR 排序能力调 SToR 速率，缺直接联系点。

==============================
零、先承认：上一版有两处"延伸推理"
==============================
· 把中国电信标书的"支持逐包"当成了"要求交换机侧重排"——这是我加了推理，标书原文没有。
· 把"友商做逐包重排"当成了"友商在做你的方案"——这也是加了推理，原文没有。
两处都不算造假，但都不够格当评审证据。下面按"证据层级"重写。

==============================
一、（1）逐包 ≠ 交换机侧重排；GSE 为什么没引
==============================
1.1 中国电信那份标书能证什么、不能证什么
能证：客户把"逐包/逐流/flowlet"写成强制技术指标[67]——即"病因"已采购。
不能证：客户要求乱序在交换机上重排。标书没有这句话，也没有"保序/重排/排序能力"字样。
结论：**标准 1 用这份标书，只能算"需求侧强关联"，不能算"标书有对应需求"。**
如果评审要求"标书里有对应功能描述"，这一条按现有材料不成立，不要硬撑。

1.2 为什么没有引用移动 GSE 的标书
因为公开渠道没有"GSE 专项集采技术规范书"这种东西。可查到的只有：
· 2024-10《中国移动研究院 2024 年协同创新基地实验室用智算中心交换机采购》——
  标包二为 GSE 盒式 4 台（100G 汇聚 2、400G 接入 2），锐捷独中 440.8 万元（不含税）[16]。
  这是实验室采购，公告只有台数/报价，技术条款未公开。
· 后续 GSE 需求随 RoCE/智算集采走（2026-2027 RoCE 集采 1790 台[64]、大规模集群 2450 台[65]），
  这些是 RoCE 交换机，不是 GSE 专项；技术规范书同样不公开。
所以不是漏引，是"没有可引的公开条款"。若你手上有 GSE 集采技术规范书，那才是标准 1 的直证；
关键词应查：GSE-N2N、数据排序、解乱序、DGSQ、缓存反压。

1.3 那"交换机侧重排是客户需求"这件事，靠什么证？
靠标准与厂商文件，不靠标书。三条可用：
· GSE N2N 的部署描述（中兴 2026-03）："部署 GSE N2N 功能，GSP 设备作为进入/退出 GSE 域的
  接入点，部署基于容器的转发策略、GSE 头信息的封装与解封装、授权请求与响应处理及
  **数据排序**等功能"——GSP 是交换机，数据排序在交换机上做。[74]
· GSE 样机（2023-09，中国移动+锐捷）："支持基于报文容器的全路径'喷洒'转发，端到端 DGSQ
  请求及授权调度机制，以及**报文乱序重排**等"。[77]
· IEEE 802.1 PSR（中国移动+中兴署名）：明确推"Switch-controlled：simple endpoint +
  advanced switch supporting packets spraying and reordering"。[61]
· 友商侧的说法（新华三，2026-04，仅检索摘要）："动态逐包 Spray……在端侧接收时会产生数据
  乱序，**需要交换机支持乱序重排，或者搭配支持乱序重排的网卡**。这种处理需要耗费硬件资源
  及效率，且能支持的硬件选型范围极度受限。"[78]
→ 这四条的证明力：客户标准（GSE N2N）要求交换机排序；厂商确认逐包需要交换机或网卡重排。
  但它们都不是"客户标书条款"。评审若只认标书，标准 1 仍不成立；若认"客户标准/企标"，
  标准 1 可以用 GSE N2N 过。

1.4 结论（标准 1）
· 认标书：不成立。
· 认客户标准/企标：成立，证据是 GSE N2N 的"数据排序"要求（YD/T 6991-2026 是其行业标准载体[19]）。
· 建议：评审表里把"客户标书"改成"客户标准 + 客户技术文件"，并附 GSE N2N 原文；不要再用
  电信"逐包"条款去顶"交换机重排"。

==============================
二、（2）友商证据要分三层，不能混
==============================
层 1｜方向（成立，且很硬）
六家厂商 + 一个运营商自研协议 + 一个 IEEE 项目 + 三件专利，全部指向"包喷洒后的排序"：
· Cisco N9500R 信元+出口重组[45]、Silicon One DSF 喷洒+egress 重排[23][25]；
· Broadcom Jericho 信元喷洒+目的端重组[28]、DDC credit[33]、CAST 公开另立路线[71]；
· Arista 7800R4[26]；H3C DDC 网络侧重组[75][76]；NVIDIA 喷洒+DDP[37]；ZTE CELL/VOQ[48]。
· 这一层足以满足"友商重点发力的方向"。

层 2｜机制先例（这才是你要的"直接联系点"，但只有三条）
(1) US7633861B2（Alcatel-Lucent，2004 申请/2009 授权）：
    "It is determined whether a reorder buffer that is associated with a switch fabric exceeds
    a depth limit. In the event that the reorder buffer exceeds the depth limit, backpressure
    with respect to a source associated with the reorder buffer is sent."[52]
    → "排序余量 → 向源端回压"的最早专利。与你的触发逻辑同构。
(2) IEEE 802.1 1-26-0048（2026，中国移动+中兴）：
    "Buffer pressure stays on the switch side: ... backpressure mechanisms (e.g., PFC, ECN,
    or credit-based flow control) are used to notify the source to slow down, avoiding packet
    drops on the switch side."[39]
    → 标准文本直接写"重排缓冲压力 → 让源端降速"。这是"机制级"的直证。
(3) 中兴 GSE N2N 部署（2026-03，商用实现）：
    "GSP 设备……部署……**数据排序**等功能"；
    "GSP 设备与服务器相连的端口按需部署 PFC……当源端口+优先级对应的**缓存使用量到达阈值**时，
    可向源服务器发起 PFC 反压，**实现源端速率调控**。"[74]
    → 这是最接近你方案的商用实现：交换机做排序 + 缓存阈值触发反压 + 源端降速。
    但它控制的是"端口缓存水位"，不是"排序窗口"；手段是 PFC 暂停，不是 rate-based；
    范围是单跳/单域，不是端到端多厂商。

层 3｜与你完全相同的方案（没有）
没有一个产品/专利/标准同时具备：
① 控制变量 = 目的交换机（DToR）的重排能力（窗口 W / 表项 N / 超时 T）；
② 控制手段 = 源端速率（rate-based，连续调节，不是 PFC 暂停）；
③ 控制范围 = 端到端、跨多厂商设备；
④ 附加动作 = 调整沿途交换机可用 buffer；
⑤ 目标 = 可证明"不溢出"（而不是尽力而为）。

==============================
三、把差异说清楚（这是你的创新点，也是答辩的护城河）
==============================
维度         | 中兴 GSE N2N（最接近）        | 你的方案
触发变量     | 端口+优先级缓存水位           | DToR 排序能力（W/N/T）
控制量       | PFC 反压（暂停/恢复）         | 源端速率（连续 rate-based）
作用范围     | 单跳、单域（GSP-NCP）         | 端到端、跨厂商
是否调沿途buf| 否                            | 是
优化目标     | 不丢包（无损）                | 不乱序（不溢出）
保证性       | 工程阈值                      | 可证明的准入条件

一句话：**"源端降速"这个动作和"交换机缓冲压力"这个触发条件都有人做过；没人把"目的交换机
的重排能力"当作端到端速率与沿途缓冲的约束变量来建模并给出保证。**

==============================
四、修正后的三条标准判定
==============================
标准 1（客户标书）：
 · 认标书 → 不成立（无"交换机重排"条款；电信"逐包"只是病因）。
 · 认客户标准/企标 → 成立（GSE N2N 要求 GSP 做数据排序[74]；YD/T 6991-2026 为载体[19]）。
标准 2（友商）：
 · 成立，但口径必须是"方向 + 机制先例"，不是"同款实现"。
 · 最强单条：中兴 GSE N2N 已经做到"交换机排序 + 缓存阈值反压 + 源端速率调控"[74]；
   你的增量是"把控制变量从端口缓存换成排序能力，并做成端到端闭环"。
标准 3（华为内部标书）：
 · 仍缺内部材料，无法证实。

==============================
五、评审表述建议（改这三句就行）
==============================
原："客户标书要求逐包，因此需要交换机侧重排。"
改："客户把逐包写进标书[67]，同时 GSE N2N 标准要求 GSP 在交换机侧完成数据排序[74]；
     两者合起来说明'交换机侧重排'已是采购与标准的双重要求。"

原："友商已经在做逐包乱序重排，说明这条路被验证。"
改："友商不仅在做重排，中兴 GSE N2N 已实现'交换机排序 + 缓存阈值反压 + 源端速率调控'[74]；
     但控制变量是端口缓存，不是排序能力。本方案把控制变量换成 DToR 排序能力，做端到端闭环。"

原："本方案是唯一实现方法。"
改："在'不改网卡、不改芯片、多厂商混插、存量设备'四条约束同时成立时，credit 私有 fabric
     与端侧 DDP 都不可用，本方案是可行域内的解。"（"唯一"仍不建议用）

==============================
六、未证实
==============================
1. 新华三 2026-04"逐包需要交换机支持乱序重排"一句，仅检索摘要，页面反爬未取正文[78]。
2. GSE 专项集采技术规范书：公开渠道不存在，未取到。
3. 中兴 GSE N2N 的"数据排序"是否就是"按序号重组"（而非简单排序转发），文中未展开，
   建议向中兴/移动研究院确认。
4. 华为内部标书类证据：全部缺失。

Sources：见文末（74–78 为本次新增）。

Sources:
[16] https://finance.sina.com.cn/tech/roll/2024-10-18/doc-incsxqvm2062408.shtml — C114/新浪：中国移动GSE首标花落锐捷网络（2024-10-18）
[19] https://hbba.sacinfo.org.cn/stdDetail/bf40ed9df854764ecac2d61274b3351401d40a2fbf2e5d737a25cbc4e4fdbbd4 — 全国标准信息公共服务平台：YD/T 6991-2026《全调度以太网总体技术要求》
[23] https://www.cisco.com/c/en/us/solutions/collateral/silicon-one/evolve-ai-ml-network-silicon-one.html — Cisco：Evolve your AI/ML Network with Cisco Silicon One
[25] https://www.ciscolive.com/c/dam/r/ciscolive/global-event/docs/2025/pdf/BRKMSI-2001.pdf — Cisco Live BRKMSI-2001：Silicon One 架构（2025）
[26] https://www.arista.com/assets/data/pdf/Whitepapers/7800R4-Platform-Architecture-WP.pdf — Arista《7800R4 Platform Architecture》白皮书
[28] https://docs.broadcom.com/doc/Unleashing-the-Power-of-AI-ML — Broadcom《Unleashing the Power of AI/ML》白皮书
[33] https://drivenets.com/wp-content/uploads/DriveNets_9300F_Datasheet_Sep2026.pdf — DriveNets DN-9300F 数据手册（双 Ramon3、信元交换）
[37] https://developer.nvidia.com/blog/powering-next-generation-ai-networking-with-nvidia-supernics — NVIDIA：Spectrum-X 自适应路由与 SuperNIC DDP
[39] https://mentor.ieee.org/802.1/dcn/26/1-26-0048-00-ICne-follow-up-discussion-of-switch-controlled-packet-level-load-balancing-plb-from-in-network-reordering-perspective.pdf — IEEE 802.1 Nendica：交换机控制PLB与在网重排（1-26-0048-00）
[45] https://people.ucsc.edu/~warner/Bufs/white-paper-c11-738392.pdf — Cisco《Nexus 9500 R-Series Line Cards and Fabric Modules》白皮书（变长信元+出口重组）
[48] https://zte.com.cn/content/dam/zte-site/res-www-zte-com-cn/mediares/magazine/publication/tech_cn/pdf/202504.pdf — 中兴通讯技术简讯 2025-04（ZXR10 9900X 的 CELL/VOQ 架构）
[52] https://patentimages.storage.googleapis.com/1d/76/63/f905526bb905c0/US7633861.pdf — US7633861B2《Fabric access integrated circuit configured to bound cell reorder depth》（Alcatel-Lucent，2004申请/2009授权）
[61] https://mentor.ieee.org/802.1/dcn/25/1-25-0020-02-ICne-solution-discussion-of-switch-controlled-packet-level-spraying-and-reordering.pdf — IEEE 802.1 Nendica 1-25-0020-02：Solution Discussion of Switch-controlled PSR（中国移动+中兴）
[64] https://m.c114.com.cn/w118-1311546.html — C114：中国移动2026-2027 RoCE交换机集采中标（1790台，五家中标）
[65] https://m.c114.com.cn/w118-1318819.html — C114：中国移动RoCE交换机（大规模集群）集采 2450台/限价超40亿
[67] http://www.zbycg.com/agent_5667785.html — 中国电信天翼云2025年400G交换机集中招标（关键技术指标含逐包/逐流/flowlet）
[71] https://www.broadcom.com/company/news/articles/innovation/solving-ai-workload-bottlenecks-with-congestion-aware-sprayed-traffic-cast — Broadcom CAST：Congestion-Aware Sprayed Traffic（2026-03-18，明确替代包喷洒）
[74] https://zte.com.cn/content/zte-site/www-zte-com-cn/china/about/magazine/zte-technologies/2026/3/3/9.html — 中兴《基于GSE技术的十万卡级组网》2026-03（GSP做数据排序；缓存阈值→PFC→源端速率调控）
[75] https://wwwsg.h3c.com/cn/d_202509/2644082_30008_0.htm — 新华三 ODCC 2025 文章（网络侧重组、无需网卡乱序重排、Tolly 107%）
[76] https://wwwsg.h3c.com/cn/d_202508/2624246_30008_0.htm — 新华三 未来网络大会 2025-08（512字节切片、边缘侧重组、网卡无需乱序重排）
[77] https://ruijie.com.cn/fa/xw-hlw/92879 — 锐捷：GSE样机支持报文乱序重排（2023-09，JCT缩短30%+）
[78] https://h3c.com/cn/d_202604/2824875_233453_0.htm — 新华三《数字化领航》2026-04：逐包Spray需交换机支持乱序重排（仅检索摘要，页面反爬）
