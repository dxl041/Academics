发明专利"排序能力感知 + 源端速率/沿途缓冲联合控制"
——高价值特性论证材料包（2026-11-29，v3）

==============================
零、先评价你的论证思路：三条里一条能用、一条要改、一条缺
==============================
你的原逻辑：
(1) 客户标书有"交换机重排"明确需求 + 标书金额 → 市场空间
(2) 重要性/紧迫性（引 IEEE 802.1 PSR 问答）+ 1–2 年窗口 + 难绕过 + 友商发力
(3) 华为产品销售项目标书里有类似特性

逐条评：
· (1) **最弱，而且目前不成立**。我查过的公开标书（电信天翼云 400G、移动 RoCE 两批、
  移动 2024-2025 智算、河南政采）没有一份出现"重排序/保序/排序能力"。最接近的只有
  电信 400G 标书的"支持逐包、逐流、flowlet"[67]——那是"病因"，不是"防护"。
  另外"标书金额"不能直接当"特性市场空间"：一台交换机的中标价里，这个特性最多是
  个位数百分比的溢价，必须用"溢价率"或"JCT 收益"折算，否则评审一问就穿。
· (2) 方向对，但**把三件事混在一起**了：重要性（可证）、紧迫性/窗口（可推）、
  不可规避（不成立）。IEEE 802.1 的问答恰好证明"这个问题是真的"，但它同时证明
  "backpressure 让源端降速"已经是标准里的常规答案——这对"新颖性"是负面证据。
  而且"难绕过"这条，我至少能给出 5 条替代路线（见第四节），说"不可规避"必被打。
· (3) 只能靠内部材料，我无法证实；但可以给你取证清单和写法。

你漏掉的、而且是最强的一条：
· **"新产业方向 + 企业标准"**。你的原始要求第 2 条明确允许"含企业标准（有标书证明）"，
  第 3 条允许"新产业方向"。GSE 是中国移动主导的新产业方向，GSE-N2N 明确要求 GSP 做
  "数据排序"[74]；YD/T 6991-2026 是它的行业标准载体[19]；IEEE 802.1 PSR 是中国移动+
  中兴在推的新标准项目[61]。这条不需要客户标书，今天就能举证。
· **"友商使用线索"**。中兴 GSE N2N 的部署文已经写出"GSP 做数据排序"+"缓存阈值到阈值
  就 PFC 反压、实现源端速率调控"[74]——这是"机制类"的友商使用线索，比"友商也在做重排"
  精确得多。

结论：建议把论证顺序改成
  ① 企业标准/新产业方向（最硬，无需标书）
  ② 友商使用线索（机制类，ZTE 最接近）
  ③ 客户标书 + 市场规模（把"逐包"当病因，金额当 TAM 分母）
  ④ 华为内部标书（你补）
  ⑤ "不可规避"改成"约束交集下不可规避"

==============================
一、一页纸主张（可直接放首页）
==============================
"客户已经把'逐包/包喷洒'写进标书和自研协议（电信 400G 集采[67]、移动 FARE[68]），
GSE-N2N 标准进一步要求交换机侧完成'数据排序'[74]；但交换机重排窗口有限（每端口
MB 级、几十 µs），现有标准只给出'缓存压力→反压降速'的粗粒度答案[39]。
本发明把'目的交换机排序能力（窗口/表项/超时）'作为端到端速率与沿途缓冲的约束变量，
给出可证明不溢出的准入条件。它落在 GSE-N2N 的'端侧零改造、多厂商互通'叙事上，
是华为在智算网络对 NVIDIA（要求 SuperNIC DDP[37]）做差异化的抓手。"

==============================
二、材料 A：客户需求与市场空间
==============================
A1 客户标准（最强，属"含企业标准"）
· GSE-N2N：中兴 2026-03 部署文原文："部署 GSE N2N 功能，GSP 设备作为进入/退出 GSE 域的
  接入点，部署基于容器的转发策略、GSE 头信息的封装与解封装、授权请求与响应处理及
  **数据排序**等功能"[74]。
  → "数据排序"落在 GSP（交换机）上，这是"交换机侧重排"的客户标准级要求。
· GSE 样机（2023-09，中国移动+锐捷）："支持基于报文容器的全路径'喷洒'转发，端到端
  DGSQ 请求及授权调度机制，以及**报文乱序重排**等"，JCT 缩短 30%+[77]。
· YD/T 6991-2026《全调度以太网总体技术要求》：2026-06-01 发布、2026-09-01 实施，
  范围含"系统架构、负载均衡、全局动态调度机制、控制面系统、网络健壮性"[19]。
· TTAF 387-2026《智算网络 总体》："逐包负载均衡、多路径负载均衡，与智算网络、集合通信等
  技术深度协同"[72]。
用法：把 A1 写成"客户企业标准要求交换机侧数据排序"，这是原始要求第 2 条的唯一硬证据。

A2 客户标书（只能证"病因已采购"，不能证"防护"）
· 中国电信天翼云 2025 年 400G 交换机集中招标（2025-06-27）关键技术指标：
  "动态负载均衡功能：支持逐包、逐流、flowlet 模式转发"；同栏还要求"避免哈希极化"、
  "支持 PFC 以及 PFC 死锁检测和死锁恢复；支持 ECN"[67]。
  → 逐包是产生乱序的机制；客户已为逐包的副作用（哈希极化）提约束，但没提排序保护。
· 中国移动 FARE 白皮书（2025-08）："自主创新提出 FARE（全自适应路由以太网）协议……
  支持多路径动态包喷洒（packet spraying）……实测带宽利用率 95% 以上"，并列了 IETF
  草案 draft-xu-lsr-fare、draft-xu-rtgwg-fare-in-sun 与 RFC9793[68]。
  → 客户自己发明包喷洒协议并推到 IETF，乱序是必答题。
用法：这两条放"需求背景"，不要放"标书直证"。措辞："客户已采购病因，防护条款尚未定义。"

A3 市场规模（用公开金额做 TAM 分母，不直接当特性收入）
· 中国移动 2026-2027（一年期）RoCE 集采：1790 台、6 标包、最高限价 9.97 亿元（不含税）[79]。
· 中国移动 2026-2027 RoCE（大规模集群）：2450 台、限价超 40 亿元、自主可控 80%[65]。
· 中国移动 20480 卡超节点集采：配套 RoCE 交换机 448 台[81]。
· 中国电信智算超节点集采：257.9 亿元，配套 RoCE 交换机 374 台[80]。
· GSE 首标（2024-10）：GSE 盒式 4 台、440.8 万元（不含税），锐捷独中[16]。

A4 折算模板（两个口径，假设写清楚，别拍脑袋）
口径 1（价格法）：特性溢价 = 交换机单价 × 溢价率。
  1790 台 / 9.97 亿 → 均价约 55.7 万元/台；若溢价 1%–3% → 0.56–1.67 万元/台 →
  特性收入池约 1000–3000 万元/年（单这一批）。
  2450 台 / 40.8 亿 → 均价约 166 万元/台；1%–3% → 1.7–5.0 万元/台 →
  约 4000 万–1.2 亿元（单这一批）。
  （均价是我按"限价总额÷台数"粗算，实际单价按标包差异很大，引用时必须标注。）
口径 2（价值法）：特性收益 = 集群投资 × JCT 改善率。
  一个 2 万卡超节点项目投资按百亿元级估；JCT 改善 1% 即亿元级收益。
  这个方法更能说明"客户愿意付钱"，但要注明：JCT 改善率必须由你的实验或现网数据支撑，
  不能引用厂商宣传值。
建议：答辩用口径 1 讲"可寻址收入"，用口径 2 讲"客户价值"，两者分开，别混成一个数。

==============================
三、材料 B：问题重要性与紧迫性（IEEE 802.1 PSR 问答）
==============================
B1 可直接引用的四段问答（来自 1-26-0048，2026）
· "Reorder buffer size determines the tolerable out-of-order depth. In CLOS topologies,
  path delay & differences are small (microsecond level), keeping disorder depth
  manageable."[39]
  → 标准自己承认"缓冲大小决定可容忍乱序深度"；但注意它也说了 CLOS 内是 µs 级，
    这句话对"百 µs"是反证。引用时必须补限定：拥塞排队、光电异构、跨域长距时才到百 µs
    （联通白皮书原文："光路与电路在传输延迟上的差异……引发乱序"[69]）。
· "Q: Switch capabilities also vary — why reorder at the switch?"
  A: 同构网卡环境端侧重排最优；异构环境交换机重排更划算——"in a 100K XPUs cluster,
  1~5K switches, compared with 100K NICs."[39]
  → 这是"为什么要在交换机做"的标准答案，可直接支撑你的方案定位。
· "Q: If the first packet is lost, will the reordering engine wait? How is HOL blocking
  resolved?" A: "The reordering engine never waits indefinitely — each packet has an
  independent reordering timer"; "Buffer full / timeout: pop the oldest packet ... and
  deliver it to the host."[39]
  → 证明"溢出后不是丢包，而是退化为乱序"，也证明"定时器/窗口"是可调参数。
· "Q: Will the reordering buffer in the switch cause bursty traffic to the host ...?"
  A: "Link bandwidth is a hard upper bound... Buffer pressure stays on the switch side;
  instead, backpressure mechanisms (e.g., PFC, ECN, or credit-based flow control) are
  used to notify the source to slow down."[39]
  → **这句话是你最想要的"重要性"证据，也是你最大的现有技术风险**：标准已经写了
    "缓冲压力→让源端降速"。你的差异化只能在"控制变量"和"保证性"上。

B2 窗口期 1–2 年（推断，需标注）
时间线：2024 年 Nendica 立项讨论（1-24-0007）[38] → 2025-11 全会 solution discussion
（1-25-0020，中国移动+中兴）[61] → 2026 年文稿细化管理对象（1-26-0048）[39]。
按 802.1 通常节奏，PAR/标准成文大致在 2027–2028；也就是说"标准未定、厂商未固化"的
窗口大约还有 1–2 年。这是**推断**，答辩时要说"按 802.1 惯例估计"，不要说"确定"。
窗口期的真正含义：现在提交专利/提案，能进标准与产品定义；晚了就变成"实现别人的标准"。

B3 紧迫性的另一面（必须主动说，否则被问死）
Broadcom 2026-03 公开文章已经把"包喷洒的部署挑战"当理由，转做 CAST（RTT 感知、
非逐包）[71]。这意味着：如果业界选择"绕开逐包"，你的方案的市场会被压缩。
应对：把方案定位成"逐包路线一旦被采用，就必须解决的配套问题"，而不是"逐包是唯一路线"。
这也解释了为什么客户价值高但商业不确定性也高——评审喜欢听这种诚实的判断。

==============================
四、材料 C：可规避性（"很难绕过"能不能成立）
==============================
C1 先给结论
· 概念层（"按排序能力调源端速率"）：**不可主张"不可规避"**。
· 机制层（"以出口重排窗口占用率为反馈量 + 每流在途字节上限 + 沿途 buffer 预留 +
  可证明准入条件"）：可以主张"较难绕"，但也只是"较难"，不是"不可"。

C2 五条替代路线（评审一定会拿来问你）
1) Credit 私有 fabric：Broadcom DDC / Cisco DSF，用 credit 准入从结构上避免溢出
   （入口 VOQ 向出口申请，出口按缓冲可用量授权）[45][34][28][33]。
2) 端侧重排：UEC/UET、NVIDIA DDP、华为 NPLB-ER——把重排从交换机挪到网卡[40][37][11]。
3) 路径选择而非降速：QDAPS / CN116708280B（按排队时延选路）[54]、ConWeave（ToR 在网重排）[35]。
4) 加缓冲：换更大缓存的芯片/外挂 DRAM——工程解，不需要控制闭环。
5) 超时释放：802.1 的"弹出最老包"，接受退化[39]。
→ 所以"唯一实现方法"不能写。能写的是："在'不改网卡、不改芯片、多厂商混插、存量设备'
  四条约束同时成立时，上述 1)、2)、4) 都不可行，3) 无法给出保证，只剩本方案。"

C3 逐要素比对（你的专利要素 vs 现有技术）
要素                               | 已有覆盖                         | 你的空间
① 感知出口重排能力（窗口/表项/超时） | US7633861 感知"深度门限"[52]     | 三维能力模型 + 跨设备通告（无先例）
② 以能力为约束调源端速率             | US10367751 标题即"限速"[53]      | 以"重排窗口占用率"为反馈量（窄）
③ 调沿途交换机可用 buffer            | 动态 buffer 分配成熟；CN119155000A 逐跳缓存[58] | 与①联合优化（无先例）
④ 可证明不溢出（准入条件）           | 无（credit 是工程保证，非证明）  | 有空间
⑤ 跨厂商/端到端                      | 无（credit 单域、DDP 端侧）      | 有空间

C4 权利要求布局建议（只给方向，具体请专利代理人做）
· 宽档（外围）：一种根据目的交换设备重排序能力调整源端发送速率的方法。
  → 风险：US7633861 + 802.1 反压 + US10367751 组合，容易被无效。
· 中档（主力）：以"重排窗口剩余深度/占用率"为反馈量，计算每流在途字节上限，
  闭环调整速率；含"窗口不足时优先降速而非丢包"的判定。
· 窄档（护城河）：具体信令（随路 INT / PSR-TAG 字段）+ 沿途 buffer 预留 +
  准入判据 λ·(Δ+ε) ≤ W_eff + 超时/溢出回退策略。
建议：中档做主力，窄档做实施例，宽档只做外围，不要指望宽档撑价值。

==============================
五、材料 D：友商线索（按"接近你的方案"排序）
==============================
D1 中兴 GSE N2N（最强，机制类线索）
原文两句（2026-03）：
· "GSP 设备……部署……**数据排序**等功能"[74]
· "当源端口+优先级对应的**缓存使用量到达阈值**时，可向源服务器发起 PFC 反压，
  **实现源端速率调控**"[74]
→ 已有"交换机排序 + 缓冲阈值触发 + 源端降速"的商用实现；差在控制变量（端口缓存 vs
  排序窗口）、手段（PFC 暂停 vs rate-based）、范围（单跳 vs 端到端）。

D2 新华三（产品/技术文章）
· "动态逐包 Spray……在端侧接收时会产生数据乱序，**需要交换机支持乱序重排，或者搭配
  支持乱序重排的网卡**。这种处理需要耗费硬件资源及效率，且能支持的硬件选型范围极度
  受限。"（2026-04，仅检索摘要，页面反爬）[78]
· DDC："在网络侧完成重组，无需网卡支持乱序重排"；Tolly 验证有效带宽较 ECMP 最高 +107%[75]。
· S12500R 负载均衡能力："支持 FGLB、LBN/LBN 增强、路径导航、支持逐包自适应调优 Spray*、
  支持 Spraylink*"[70]。
→ 说明友商把"交换机重排"当成产品卖点，并且已经量化收益（107%）。

D3 Cisco / Broadcom / Arista / NVIDIA（方向级）
· Cisco N9500R 变长信元+出口重组[45]；Silicon One DSF 喷洒+egress 重排[23][25]。
· Broadcom Jericho 信元喷洒+目的端重组[28]；DDC credit[33]；CAST 明确"替代包喷洒"[71]。
· Arista 7800R4[26]；NVIDIA 喷洒+DDP[37]。

D4 专利线索
· US7633861B2（Alcatel-Lucent，2004/2009）：重排缓冲超门限→向源回压[52]。
· US10367751B2：向重排节点分发并限速[53]。
· CN118381771B：交换机侧 RDMA 在网重排（2024 授权）[56]。
· US11178262/US12231353（Fungible→Microsoft）：FCP，目的节点按 PSN 重排、reorder timeout
  （仅检索可见，未取正文）。

D5 标准线索
IEEE 802.1 PSR：中国移动+中兴署名，switch-controlled 模式[61][39]。
→ 这条同时满足"新产业方向"和"友商在争标准定义权"。

==============================
六、材料 E：华为产品落点与标书取证
==============================
E1 产品落点（可写进"我司产品价值"）
· CE16800："变长信元交换 + 动态选路 + VoQ"[47]；S12700E NGSF"出线卡信元重组"[12]。
· NPLB-ER："网络设备逐包分担、服务器侧乱序接收和重排"[11]——说明华为两条路线都在做，
  你的方案补"网络侧 + 端侧不改 + 多厂商"这一段。
· GSE 联盟 + GSE 2.0 多厂家互通；CloudEngine XH9330-128EO 100T 获 Interop 2026 最佳
  AI 基础设施奖（检索可见）[73]。
· 解决方案叙事：GSE-N2N 的"端侧零改造"正是对 NVIDIA（要 SuperNIC DDP[37]）的差异化。

E2 标书取证清单（需要你补）
1) 运营商集采投标文件"技术应答表/偏离表"，grep：乱序、重排、保序、逐包、排序、缓存、
   时延抖动。
2) 客户技术规范书/企标（移动、电信、联通、GSE 联盟），重点三章："网络健壮性""负载均衡"
   "无损"。
3) 解决方案 PPT 的"客户痛点/差异化"页是否已写"排序能力"。
4) 产品需求单（Charter/RAT）里的特性条目与目标客户。
5) GSE 互通测试、RoCE 入网测试是否有乱序相关用例。

==============================
七、答辩 10 问（附答法）
==============================
Q1 客户标书哪一条要求交换机重排？
A：公开标书没有；但客户企业标准 GSE-N2N 要求 GSP"数据排序"[74]，电信标书要求逐包[67]。
   两者合起来构成"需求已发生、防护未定义"。
Q2 为什么不用 credit？（Broadcom/Cisco 已有）
A：credit 是单厂商私有 fabric 的闭式解；GSE 要多厂商互通、现网有存量 51.2T、端侧不能换卡。
Q3 为什么不用网卡重排？（UEC/NPLB-ER）
A：要换卡/改端侧；十万卡规模下 CAPEX 与兼容性不可接受；GSE-N2N 的卖点就是端侧零改造。
Q4 降速会损失吞吐，凭什么说划算？
A：溢出后退化为乱序→NAK/重传，代价更大；且降速同时降低排队时延差，所需窗口超线性下降。
   这需要你的实验数据，不能只讲逻辑。
Q5 与 US7633861（2004）有什么区别？
A：它是设备内、回压、单点；本发明是跨设备能力建模、端到端速率、含沿途 buffer 与准入判据。
Q6 与中兴 GSE N2N 已实现的"缓存阈值→PFC→源端降速"有什么区别？
A：控制变量不同（排序窗口 vs 端口缓存）、手段不同（rate vs pause）、范围不同（端到端 vs 单跳）。
Q7 标准里 802.1 说 CLOS 内只有 µs 级时延差，你的"百 µs"是不是伪命题？
A：空闲同构 CLOS 是 µs；拥塞排队、光电异构、跨域才到百 µs（联通白皮书[69]）。方案的
   适用域正是后者。
Q8 溢出后不是丢包，你的收益怎么算？
A：收益是"避免退化为乱序/避免 NAK 与重传"，不是"避免丢包"；指标应定义溢出率与强制弹出率。
Q9 窗口期为什么是 1–2 年？
A：802.1 PSR 2024 立项讨论、2025-11 solution discussion、2026 细化管理对象；按惯例
   2027–2028 成文。属推断。
Q10 华为为什么要做，而不是等标准？
A：标准定的是"接口与对象"，不定义"控制算法"；算法与准入判据是产品差异化空间。

==============================
八、证据强度表
==============================
项目                               | 等级 | 说明
客户企业标准要求交换机排序（GSE-N2N）| A    | 原文直证[74]，另有样机[77]
客户标书要求"逐包"（电信 400G）      | A    | 原文直证[67]，但只是"病因"
客户标书要求"交换机重排"             | 无   | 公开渠道未找到
市场规模（1790 台/9.97 亿等）        | A    | 公开公告[79][65][80][81]
802.1 已讨论"缓冲深度/反压降速"      | A    | 原文[39]，对新颖性是负面
友商机制类实现（ZTE GSE N2N）        | A-   | 原文[74]，但"数据排序"细节未展开
友商产品级重排（Cisco/Broadcom/Arista/H3C/NVIDIA）| A | 多份原文
"不可规避"                          | 不成立 | 至少 5 条替代路线
华为已进销售标书                     | 待补 | 无公开证据

==============================
九、缺口（必须由你补的）
==============================
1. GSE 集采/运营商集采技术规范书里是否有"数据排序/保序/重排"条款——有，则标准 1 直接成立。
2. 你的专利权利要求书——决定"可规避性"论证能写到什么程度。
3. 你的实验/仿真数据（溢出率、JCT、降速代价）——决定"价值性"能不能量化。
4. 华为内部标书/需求单——决定标准 3。
5. 中兴 GSE N2N 的"数据排序"是否等于"按序号重组"，建议向移动研究院/中兴确认。

==============================

Sources:
[11] https://info.support.huawei.com/info-finder/encyclopedia/zh/detail?action=queryEntityDetail&keyword=NPLB-ER — 华为 Info-Finder：什么是 NPLB-ER
[12] https://e.huawei.com/cn/blogs/enterprise-networking/campus/brand-new-campus-network-engine — 华为：CloudEngine S12700E 的 NGSF 信元交换架构
[16] https://finance.sina.com.cn/tech/roll/2024-10-18/doc-incsxqvm2062408.shtml — C114/新浪：中国移动GSE首标花落锐捷网络（2024-10-18）
[19] https://hbba.sacinfo.org.cn/stdDetail/bf40ed9df854764ecac2d61274b3351401d40a2fbf2e5d737a25cbc4e4fdbbd4 — 全国标准信息公共服务平台：YD/T 6991-2026《全调度以太网总体技术要求》
[23] https://www.cisco.com/c/en/us/solutions/collateral/silicon-one/evolve-ai-ml-network-silicon-one.html — Cisco：Evolve your AI/ML Network with Cisco Silicon One
[25] https://www.ciscolive.com/c/dam/r/ciscolive/global-event/docs/2025/pdf/BRKMSI-2001.pdf — Cisco Live BRKMSI-2001：Silicon One 架构（2025）
[26] https://www.arista.com/assets/data/pdf/Whitepapers/7800R4-Platform-Architecture-WP.pdf — Arista《7800R4 Platform Architecture》白皮书
[28] https://docs.broadcom.com/doc/Unleashing-the-Power-of-AI-ML — Broadcom《Unleashing the Power of AI/ML》白皮书
[33] https://drivenets.com/wp-content/uploads/DriveNets_9300F_Datasheet_Sep2026.pdf — DriveNets DN-9300F 数据手册（双 Ramon3、信元交换）
[34] https://engineering.fb.com/2025/10/20/data-center-engineering/disaggregated-scheduled-fabric-scaling-metas-ai-journey — Meta Engineering：Disaggregated Scheduled Fabric（2025-10-20）
[35] https://www.comp.nus.edu.sg/~lijl/papers/conweave-sigcomm23.pdf — ConWeave（SIGCOMM 2023）论文PDF
[37] https://developer.nvidia.com/blog/powering-next-generation-ai-networking-with-nvidia-supernics — NVIDIA：Spectrum-X 自适应路由与 SuperNIC DDP
[38] https://mentor.ieee.org/802.1/dcn/24/1-24-0007-02-ICne-load-balancing-challenges-in-ai-fabric.pdf — IEEE 802.1 Nendica：AI Fabric 负载均衡挑战（1-24-0007-02）
[39] https://mentor.ieee.org/802.1/dcn/26/1-26-0048-00-ICne-follow-up-discussion-of-switch-controlled-packet-level-load-balancing-plb-from-in-network-reordering-perspective.pdf — IEEE 802.1 Nendica：交换机控制PLB与在网重排（1-26-0048-00）
[40] https://ultraethernet.org/wp-content/uploads/sites/20/2025/10/UE-Specification-1.0.1.pdf — UEC Specification v1.0.1（2025-09-05）
[45] https://people.ucsc.edu/~warner/Bufs/white-paper-c11-738392.pdf — Cisco《Nexus 9500 R-Series Line Cards and Fabric Modules》白皮书（变长信元+出口重组）
[47] https://e.huawei.com/marketingcloud/pep/asset/20000001/Material/0c8c0e3089fb4253aad46101d42cbc2c/M1T1A669N745955333317652680/%E5%8D%8E%E4%B8%BACloudEngine%2016800%E6%95%B0%E6%8D%AE%E4%B8%AD%E5%BF%83%E4%BA%A4%E6%8D%A2%E6%9C%BA%E8%AF%A6%E7%89%88%E5%BD%A9%E9%A1%B5-%E4%BF%A1%E5%88%9B_1_.pdf — 华为 CloudEngine 16800 详版彩页（变长信元交换+动态选路+VoQ）
[52] https://patentimages.storage.googleapis.com/1d/76/63/f905526bb905c0/US7633861.pdf — US7633861B2《Fabric access integrated circuit configured to bound cell reorder depth》（Alcatel-Lucent，2004申请/2009授权）
[53] https://patents.google.com/patent/US10367751B2/en — US10367751B2《Distributing and rate limiting packets among multiple paths ... to a reordering node》
[54] https://patents.google.com/patent/CN116708280B/zh — CN116708280B《一种基于乱序度容忍的数据中心网络多路径传输方法》
[56] https://patents.google.com/patent/CN118381771B/zh — CN118381771B《一种基于交换机的RDMA数据流在网重排序方法》
[58] https://patentimages.storage.googleapis.com/ce/74/76/e82dfb42b55ec2/CN119155000A.pdf — CN119155000A《基于自适应逐跳缓存的网络可靠性保障方法以及装置》（北邮）
[61] https://mentor.ieee.org/802.1/dcn/25/1-25-0020-02-ICne-solution-discussion-of-switch-controlled-packet-level-spraying-and-reordering.pdf — IEEE 802.1 Nendica 1-25-0020-02：Solution Discussion of Switch-controlled PSR（中国移动+中兴）
[65] https://m.c114.com.cn/w118-1318819.html — C114：中国移动RoCE交换机（大规模集群）集采 2450台/限价超40亿
[67] http://www.zbycg.com/agent_5667785.html — 中国电信天翼云2025年400G交换机集中招标（关键技术指标含逐包/逐流/flowlet）
[68] https://www.gfnds.com/uploads/20250820/471791f3e3fa89caae9e1794ffbbbcd6.pdf — 中国移动《云智算新一代网络基础设施白皮书》2025-08（FARE/包喷洒/95%利用率）
[69] http://221.179.172.81/images/20250821/96881755767563765.pdf — 中国联通研究院等《智算中心光电协同交换网络全栈技术白皮书》2025-08（乱序与两条解法）
[70] https://www.h3c.com/cn/Products_And_Solution/InterConnect/Products/Switches/Products/Data_Center_Switch/Core_Switch/S12500/S12500R — H3C S12500R 产品页（逐包自适应调优Spray/Spraylink/FGLB/路径导航）
[71] https://www.broadcom.com/company/news/articles/innovation/solving-ai-workload-bottlenecks-with-congestion-aware-sprayed-traffic-cast — Broadcom CAST：Congestion-Aware Sprayed Traffic（2026-03-18，明确替代包喷洒）
[72] http://taf.net.cn/upload/AssociationStandard/TTAF%20387%E2%80%942026%20%E6%99%BA%E7%AE%97%E7%BD%91%E7%BB%9C%20%E6%80%BB%E4%BD%93.pdf — TTAF 387-2026《智算网络 总体》（含逐包/多路径负载均衡表述）
[73] https://e.huawei.com/cn/news/2026/solutions/enterprise-network/100t-intelligent-computing-switch — 华为 CloudEngine XH9330-128EO 100T 智算交换机（Interop 2026 最佳AI基础设施奖）
[74] https://zte.com.cn/content/zte-site/www-zte-com-cn/china/about/magazine/zte-technologies/2026/3/3/9.html — 中兴《基于GSE技术的十万卡级组网》2026-03（GSP做数据排序；缓存阈值→PFC→源端速率调控）
[75] https://wwwsg.h3c.com/cn/d_202509/2644082_30008_0.htm — 新华三 ODCC 2025 文章（网络侧重组、无需网卡乱序重排、Tolly 107%）
[77] https://ruijie.com.cn/fa/xw-hlw/92879 — 锐捷：GSE样机支持报文乱序重排（2023-09，JCT缩短30%+）
[78] https://h3c.com/cn/d_202604/2824875_233453_0.htm — 新华三《数字化领航》2026-04：逐包Spray需交换机支持乱序重排（仅检索摘要，页面反爬）
[79] https://m.c114.com.cn/w3542-1305872.html — C114：中国移动RoCE交换机集采1790台/最高限价9.97亿元（2026-02-28）
[80] https://www.cww.net.cn/article?id=5BAE07487CAB46808D0B7A1CBF9B4703 — 通信世界：中国电信智算超节点集采257.9亿元，配套RoCE交换机374台
[81] https://news.qq.com/rain/a/20261001A02FEB00 — 腾讯新闻：中国移动20480卡AI超节点集采，配套RoCE交换机448台（2026-09-29）
