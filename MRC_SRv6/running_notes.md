# MRC_SRv6 论文精读笔记

## 0. 论文概述

## 论文一页版总结

### 基本信息
- **标题**: Resilient AI Supercomputer Networking using MRC and SRv6
- **会议**: arXiv 预印本 (arXiv:2605.04333v1, 2026-05-05)，暂未标注投稿会议
- **作者**: OpenAI + Microsoft + AMD + Broadcom + NVIDIA 五方联合（50 名作者）
- **通讯作者**: Mark Handley (OpenAI, 原UCL)、Jithin Jose (Microsoft)、Rip Sohan (AMD)、Eric Spada (Broadcom)、Sayantan Sur (NVIDIA)
- **课题组**: 纯工业论文，无学术课题组。Handley、Torsten Hoefler (ETH) 以企业身份参与
- **开放规范**: MRC Specification v1.0 已通过 OCP 开放许可发布

### 一句话标题
MRC 多路径传输协议+多平面拓扑+SRv6 静态源路由，构建 10 万+ GPU 高韧性 AI 训练网络

### 主要观点（3行）
- 第1行：同步预训练中通信轮次由最慢传输决定，10万+GPU 下流碰撞与网络故障成为性能/可用性瓶颈
- 第2行：MRC 逐包喷洒+ECN 自适应负载均衡+SACK/NACK/trimming 快速重传，端侧自主绕障
- 第3行：多平面两层 Clos 拓扑降低延迟/成本/故障影响；禁用动态路由改用 SRv6 静态源路由
- 末行：[洞察] 留白，全部章节分析后补

### AS-IS（研究背景、问题、现有方案的详细分析）
- **背景**: 同步预训练每步 lock-step 执行，通信由最慢传输主导 → tail latency 即性能；规模越大通信越 outlier 主导
- **问题**: ①流碰撞导致拥塞；②incast 拥塞产生 outlier；③链路/交换机故障常中断训练任务（GPU 时间昂贵）；④小团队需运维多台超算
- **现有不足**: RoCEv2 单路径 ECMP 流碰撞严重；PFC 造成 HoL blocking 伤 tail latency；动态路由收敛需大量 RTT，且与端侧负载均衡互相干扰；QP scaling 缓解碰撞但 8 QP 后无增益；高层 multipath（NCCL QP scaling 等）缓解但不根治

### TO-BE（解决方案、效果、不足的详细分析 + 高价值研究点）
- **方案三件套**: ①MRC 协议：EV 喷洒 + ECN 负载均衡 + 选择性重传 + packet trimming；②多平面 Clos：800Gb/s NIC 按 lane 拆 8×100Gb/s，两层拓扑容纳 13 万 GPU（2/3 光学器件、3/5 交换机）；③SRv6 uSID 静态源路由：EV 算法映射到 SRv6 地址，交换机静态转发表线速转发
- **效果**: 生产训练 ChatGPT/Codex 前沿模型；50K GPU 任务扛住 transceiver flap（4 链路）仅 25% 吞吐波动且任务不中断；T1 交换机重启对任务无影响；75K GPU 启动 2 分钟内丢包率降至 1/2500 万
- **不足**: ①NIC transceiver 整体 flap 会丢全部端口 → QP 失败（单点故障）；②NIC–T0 链路故障影响可测量（EV remap 需数秒）；③单路径流量混入时受最拥塞平面制约；④高丢包率（未完全断）的 NIC–T0 链路 MRC 无法自行规避，需 Clustermapper denylist
- **研究点**: [待补]

## 0. 摘要（≤350字）

同步预训练任务在超大规模（10 万+ GPU）下，tail latency 主导性能。本文提出三管齐下方案：①MRC——新型 RDMA 传输协议，扩展 RoCEv2 RC 语义，借鉴 UET：逐包喷洒到多条路径并主动负载均衡，消除流碰撞；②多平面 Clos 拓扑——把 800Gb/s NIC 拆为 8×100Gb/s，用两层交换机+高基数构建 10 万+ GPU 集群，提升冗余、降低成本；③SRv6 静态源路由——EV 经算法映射为 SRv6 uSID 路径，禁用交换机动态路由，让 MRC 自主绕过故障。MRC 已在 OpenAI/Microsoft 最大训练集群生产部署，训练 ChatGPT/Codex 等前沿模型，使 AI 训练任务能扛过以往会中断训练的网络故障。

## 1. 引言（§1）

[待翻译]

## 2. 多平面拓扑协同设计（§2）

### 2.0 多平面 vs 三层拓扑（§2 引言）
传统三层 Clos（51.2Tb/s 交换机 64×800G 端口）：pod 1024 NIC，T2 连 64 pod → 集群 64K NIC，100K GPU 需四层/超订/多 rail。多平面方案：NIC 按 lane 拆 8×100Gb/s，每平面 512 端口交换机：T0 下连 256 NIC、上连 256 T1，两层即 131,072 GPU。优点：延迟低（最长 3 跳 vs 5-7 跳）、一跳可达节点 256 vs 32、光学器件 2/3 交换机 3/5、故障影响小（T0-T1 链路损失 3% vs 0.4% 容量）、可扛 NIC-T0 链路抖动（损失 12% 带宽）。挑战：需工作负载承受链路/端口故障 + 平面间/平面内均衡负载且无流碰撞 → 正是 MRC 的用武之地。

### 2.1 MRC 协议概述
- 扩展 RoCEv2 RC，仅支持 RDMA Write / Write-with-Immediate
- **EV（熵值）**: 32-bit，分布于 UDP 源端口 + IPv6 flow label。QP 启动生成 128~256 个 EV 集合，逐包轮转 → 多平面全路径喷洒
- **禁用 PFC**：喷洒流经数百路径，PFC 无法工作且造成 HoL blocking → best-effort（有损）模式
- **SACK 选择性重传**：精确指示哪些包已到
- **Packet trimming**：拥塞包裁剪载荷、高优先级转发 → 接收端 NACK 触发快速重传，并区分拥塞丢包 vs 故障丢包
- **ECN 负载均衡**：交换机正常启用 ECN、末跳禁用 → 全二分带宽下 ECN 成为路径负载信号；接收端回传，发送端临时避开拥塞路径
- **故障处理**：未 trim 真丢包 → 假设路径故障 → 立即停用该 EV → 后台 probe 验证 → probe 成功则 EV resurrected
- 效果：几十微秒内检测并绕过路径故障

### 2.2 静态段路由（SRv6）
- 问题：动态路由（BGP）收敛慢；高基数两层拓扑每目的地 ECMP 集合可达 256 条，故障时 T0 无法用默认 ECMP 集合；诊断困难
- 决策：**禁用动态路由**（与 MRC 端侧均衡互相干扰），改用 SRv6 uSID 静态源路由
- 机制：EV 比特直接嵌入每跳路径选择；uN 风格 uSID（16-bit/跳，显式命名每台交换机）；交换机匹配前 48 bits → 左移 16 bits → 查静态转发表（安装时配置，永不更改）→ 线速
- 封装：IPv6-in-IPv6，外层目的地址=SRv6 路径，内层=目的 NIC 地址

### 2.3 EV → SRv6 地址映射
- 动机：SRv6 地址转发中被左移擦除，无法回传；EV 需随身携带供接收端 echo
- 方案：算法映射而非逐路径存储状态。uSID 按网络结构分配 → EV 值=路径间变化比特的压缩表示 + NIC 端口
- 流程：QP 启动查配置得通用 SRv6 模板 → 填入 dst uSID（末跳下行链路号）→ 发包时从 EV 提取 plane 编号填入所有 uSID、T0 上行链路号填入 T1 uSID → 生成最终地址
- 扩展：跨集群转发

### 2.4 选择工作路径
- 静态源路由网络：资源管理与故障处理全部收归 MRC
- QP 启动：EV 等量分到各平面，平面内随机选子集；同 T0 组发送方不协调
- **Clustermapper**：每节点 agent 探测，SRv6 使探测路径确定（ground truth）；支持 denylist
- 实践发现：预训练无需 Clustermapper denylist，QP 长寿命 + 100+ EV + 备用 EV 集自动排除坏路径；75K GPU 启动首分钟每 QP 丢包 <5 个，2 分钟内丢包率降至 1/2500 万
- **反向路径**：控制包用小反向 EV 集（每平面 ≥1）；无出站流量时每 RTT 发 EV probe 确认后更新反向 EV；有数据流量时从 SACK 更新 → 反向 EV 集始终为已知工作正常 EV

### Q&A 记录
- **EV 本质**：32-bit 路径编号。ECMP 模式下作哈希熵源；SRv6 模式下 bit 位编码 plane/uplink 选择，经算法映射生成 SRv6 地址。两种模式都靠 SACK/NACK 回传 EV 关联路径状态
- **EV→SRv6 映射**：EV 的 plane 编号→填入所有 uSID 对应位；T0 上行链路编号→填入 T1 uSID（T1 交换机在该平面内的编号）。uSID 按拓扑结构分配故可计算
- **SRv6/uSID 原理**：128-bit 目的地址复用为 locator(32b)+多个 16-bit uSID；每跳左移 16 bits 暴露下一跳（零开销指针）；uN 模式显式命名每跳
- **路径负载感知**：ECN 为唯一拥塞信号（末跳禁用 ECN → 变负载均衡信号）；接收端 SACK M 字段（SKIP_ONCE）或 TRIMMED NACK 回传；未 trim 真丢包=故障信号
- **换路机制**：拥塞→SKIP（临时跳过自动恢复）；故障→ASSUMED_BAD（立即停用+备用 EV 替换，须同平面）；后台 probe 验证，成功则 resurrected
- **EV 状态机**：GOOD ↔ SKIP（拥塞）→ ASSUMED_BAD（故障+探测恢复）；DENIED 为控制面显式禁用；EV 更新后 SRv6 地址算法重算，无需路由操作
- **丢包识别**：SACK bitmap 空洞=疑似（可能乱序在途）→ local ACK timeout 到期=确认丢失→重传（带 rtx 标志）；TRIMMED NACK=免等待快速重传。超时重传 ≠ 故障丢包（还可能是拥塞无 trim、bit error、反向 SACK 丢失、接收端资源不足），故障判定靠 probe 验证的"假设-验证-恢复"循环
- **为何必须源路由（§2.2）**：①动态路由收敛需大量 RTT，且高基数两层拓扑下每目的地 ECMP 集合达 256 条、多数 T1 至少一条坏下行 → T0 无法用默认均衡集合，所需大 ECMP 集合数接近 T0 总数，路由与 FIB 都难支撑；②端侧均衡与动态路由互相打架——MRC 先绕开故障，动态路由再重哈希 ECMP，把负载均衡打乱，行为比任一单独运行更难理解；③静态 ECMP 仍无 EV→物理路径的简单映射，无法把 EV 级坏路径对应到具体链路去报修 → 改源路由。附带收益：路径确定使 Clustermapper 探测即 ground truth 且走数据面可毫秒级高频；交换机控制面状态与转发解耦，T1 可直接重启。
- **源路由下的负载均衡设计（§2.1/§2.3/§2.4）**：①EV 即路径令牌，QP 启动生成 128~256 个 EV，逐包轮转 → 一个 QP 喷洒到全部平面多条路径；②EV 与 SRv6 地址算法映射（等量分平面 + 平面内随机子集；模板填末跳下行号，发包时把 EV 的平面号填进所有 uSID、T0 上行链路号填进 T1 uSID）→ 不存 per-path 地址状态；③平面间靠"各平面活跃 EV 数恒等"的不变量，平面内靠 ECN（末跳禁用，ECN=负载信号）+ SACK/NACK 回传做 per-EV 跳过；④故障 → 假设坏 → 同平面换备用 EV → probe 复活，几十微秒级。规范对应：§9.3（喷洒=逐包变 EV）、§9.3.1（EV Profile/Universe、Active/Inactive、GOOD/DENIED/SKIP/ASSUMED_BAD 四态、ECN 阈值 SHOULD）、§9.3.5（uN 弹出左移、LID 共用、最多 6 个 uSID、T0/T1 捷径）、§7.4.3 表 7-2。
- **EV 初始化与逐包选择（规范 §9.3.1/§9.3.2/§9.4）**：EV 由 EV Profile 提供，QP 绑定一个 Profile，EV Universe 在 Profile 生命周期内固定。生成三选一：AUTO（厂商定义，可退化为 ECMP 哈希）、Explicit（控制器已知全部可用路径，直接编程 32b EV）、Generated（控制器给每跳字段 width/min/max，NIC 按拓扑生成；字段总宽上限 16b ECMP / 32b Structured EV / 128b Srv6 uSID / 256b uSID+SRH）。多平面下 EV 空间按平面切分，每个 EV 唯一对应一个持久平面（§9.3.2）。发包时 QPCC 扫描 EV 集合，跳过 SKIP/ASSUMED_BAD 及 free_ports 位图中不可用的端口，GetSendParams() 返回 EV+端口；扫描顺序实现定义，建议定期随机化以免与端口可用性混叠。
- **EV 反馈是采样，不是逐包（规范 §7.1/§7.5.2）**：SACK 只在事件触发时生成（sack_trigger_cnt 超阈值、AR=1、ECN 标记、rtx 重传包、可靠性探针），一次带累积 ACK + bitmap 覆盖一批包，回映的是"触发它的那个包"的 EV（ack_psn 即触发包）；NACK 针对单包（TRIMMED 等）。因此 EV↔PSN 关联必须发送端本地维护（§9.3.2 MUST 能识别每个请求所用平面：EV 按平面唯一，或 outstanding 元数据记录 transmit plane），反馈只用来更新该 EV 的状态。
- **EV 四态机（规范表 9-3）**：GOOD(Active) → SKIP（SACK M=SKIP_ONCE 或 NACK TRIMMED）→ 超时回 GOOD；GOOD → ASSUMED_BAD（ACK 超时/探测失败，或响应端 M=ALWAYS_SKIP）→ 探测成功回 GOOD 或 SKIP；DENIED 由控制面/denylist 配置；QP 启动默认 GOOD。EV Universe 固定，Active/Inactive 只改成员资格、不新增 EV；论文的 backup EV set 即预留的 Inactive 池，替换须同平面（§4）。
- **两种探针（规范 §6.5/§7.4.6/§7.4.7/§7.4.8）**：Reliability Probe 属 QP 控制流、不带 PSN，靠设置请求 EV 定向探测某条路径，响应端 MUST 回 SACK(pr=1)；EV Probe 是无连接端点操作，响应固定走 Control TC，测可达性+往返时延；Port Status Update 用 port_status_mask 位图通知对端端口状态（对应 link down 事件）。
- **丢包→停用哪个 EV（PSN→EV 关联）**：论文只写了结论"stops using the corresponding EV"，未写实现细节。规范依据分散三处：①§9.3.2 发送端 MUST 能将控制响应关联到所用平面，常见做法=**在 outstanding packet 元数据中记录 transmit plane**（implementation-defined）；②§7.4.1/§7.4.7 发送端维护 per-PSN outstanding 跟踪（Local ACK Timeout、PSN[15:0] 标记请求）→ 附记 EV 只是多几个 bit；③§7.1/§9.3.1 SACK/NACK 回传触发包 EV 的目的就是让发送端按路径（EV）感知拥塞/故障（"detect paths that have failed"）。"PSN→EV 映射表"是协议必然性推论而非论文陈述，具体数据结构由厂商 NIC 实现决定

### 2.5 源路由与 EV 机制总览（问答整理）

**A. 为什么用源路由（§2.2）**

1) 动态路由收敛需大量 RTT，与 MRC"几十微秒绕障"不在同一尺度。
2) 高基数两层拓扑每目的地 ECMP 集合达 256 条；多数 T1 至少一条坏下行 → 目的地在部分 T1 不可达 → T0 无法用对称 ECMP；此类集合数接近 T0 总数，路由与 FIB 都难支撑。
3) 端侧均衡与动态路由互扰：MRC 先绕障，路由再重哈希，打乱均衡，行为比任一单独运行更难理解。
4) 静态 ECMP 缺"EV→物理路径"可解释性，坏 EV 无法对到具体链路报修。
附带收益：路径确定 → Clustermapper 探测即 ground truth、走数据面可高频；控制面与转发解耦，T1 可直接重启。

**B. 负载均衡设计**

B1 EV 初始化
- 容器：EV Profile；QP 绑定一个 Profile；EV Universe 在 Profile 生命周期内固定；Active/Inactive 只是成员资格（§9.3.1）。
- 生成三选一（§9.4）：AUTO（厂商定义，可退化为 ECMP 哈希）／Explicit（控制器按已知路径算好 32b EV 直接编程）／Generated（控制器给逐跳 width/min/max，NIC 生成；总宽上限 16b ECMP、32b Structured EV、128b SRv6 uSID、256b uSID+SRH）。
- 数量：论文实现 QP 启动 128~256 个（§2.1）；"over 100 个 + backup 集"（§2.4）；性能实验 256 路径（§5.2.7）；注错实验缩至 16 个（每平面 2 个，§5.2.4）。
- 分布：等量分平面 + 平面内随机子集；发送方之间不协调（§2.4）；规范建议伪随机防同步（§9.3.1）；多平面下 EV 空间按平面切分，每 EV 唯一持久平面（§9.3.2）。
- 地址模板：QP 启动按目的前缀查节点配置取模板，dst uSID 填末跳下行号（§2.3）。

B2 逐包选 EV
- 候选 = GOOD 且端口 free：GetSendParams 传 free_ports 位图，跳过 SKIP/ASSUMED_BAD 及不可用端口，返回 EV+端口；扫描顺序实现定义，建议定期随机化（§9.3.2）。
- 轮转：MUST rotate、顺序实现定义、MUST 从 Active 集合选（§9.3.1）；论文即"每包换一个 EV"（§2.1）。
- EV 位置：UDP sport + IPv6 flow label（§2.1）；SRv6 下交换机不哈希，但仍随包携带供回映（§2.3）。
- 地址每包重算（平面号→所有 uSID；T0 上行号→T1 uSID），故同 EV = 同物理路径（§2.2/§2.3）。

**C. 四态、状态更新与反馈**

- 四态：GOOD（Active）／DENIED／SKIP／ASSUMED_BAD（后三为 Inactive）（表 9-3）；QP 启动默认 GOOD，控制面可预置 DENIED；端口不可用不是状态，而是选包时的 free_ports 过滤（§9.3.2）。
- 迁移与触发：GOOD→SKIP（SACK M=SKIP_ONCE 或 NACK TRIMMED）；SKIP→GOOD（冷却时间实现定义，说明 ECN 只是弱证据）；GOOD→ASSUMED_BAD（本地 ACK 超时/探测失败，或响应端 M=ALWAYS_SKIP）；ASSUMED_BAD→GOOD/SKIP（探测回来 M=NONE/SKIP_ONCE）；→DENIED 仅控制面。
- 更新是 per-EV、事件驱动，无全局重估：规范所有迁移句的主语都是单个 EV（"the EV transitions to the SKIP state"、"the EV is placed into the ASSUMED_BAD state"，§9.3.1）；一条 SACK 只携带触发包那个 EV，其余 EV 保持原状，不会被重置成 GOOD。
- GOOD 的语义是"没有坏消息"，不是"已验证可用"：启动时网络可能已有断链，EV 仍全为 GOOD（§2.4 图 4 启动丢包即此后果——先喷到坏路径，靠丢包逐个换掉，约一两分钟收敛到每 2500 万包丢 1 个）；周期性探针只针对 ASSUMED_BAD；唯一主动探 GOOD 的是反向 EV 集合（无出向流量时每 RTT 一个，用途是保控制报文回程，§2.4）。
- 反馈采样而非逐包：SACK 事件触发（sack_trigger_cnt 超阈值、AR=1、ECN 标记、rtx 包、可靠性探针），带累积 ACK+bitmap 覆盖一批包，只回映触发包 EV（ack_psn）；NACK 为单包；传输层 ACK 与可靠性 SACK 独立（§7.5.2/§7.1/§6.3.4）。
- 判坏时延分三档：Port Status Update（端口 down，事件驱动，最快，§7.4.8）＜ 对端 M=ALWAYS_SKIP（一个 RTT）＜ 本地 Local ACK Timeout（按表 7-1 随重试指数增长，§7.4.1）。拥塞也不等于真实时：ECN 需经"到接收端→生成 SACK→回发送端"，量级一个 RTT。
- 推论：坏消息逐条到达，一次交换机故障影响的多条 EV 被逐条发现（各自超时/判决），这是启动与故障后需数十秒收敛的原因；"QP 长寿命 + 大 EV 集合 + 备用集合"的用意是把发现过程摊薄，单条坏路径的曝光代价只有几个包。

**D. 故障检测与应对**

- 三步：超时或 bitmap 空洞确认丢失 → 查该 PSN 的 EV 记录（§9.3.2 MUST 能识别所用平面；两种实现：EV 按平面唯一／outstanding 元数据记 transmit plane）→ 进 ASSUMED_BAD 并探针证伪（Reliability Probe 定向某 EV，§7.4.6；EV Probe 测可达性与时延，§7.4.7）。
- 应对按位置：T0–T1 flap（每 QP 约丢 1 包，EV 移除 + 选择性重传，链路留用不修）；NIC–T0 down（本地 remap + SACK 端口位图通知远端，CX8 上非瞬时 → 吞吐 glitch，数秒后少一平面运行）；T0/T1 故障（EV 集合随容量收缩；T1 重启无需收敛，恢复后 EV 复活）；NIC 光模块整体 flap（全端口掉 → QP 失败，残留单点，§5.1）；灰故障（Clustermapper 判定 + denylist → DENIED，唯一控制面介入路径，§4）。
- 与 EV 关系：一切只改 EV 状态并重算地址；替换必须同平面（§4）以维持平面均衡；Universe 固定、补位靠预留 Inactive 池，原 EV 探针复活后复用；论文自认"permanently retiring an EV… may leave us short of working EVs"（§2.1）。

## 3. 运维实践（§3）

- 目标：超大规模网络由小团队运维，多数故障无需快速人工响应
- **T0-T1 抖动链路留用不修**（低优先级维修）：MRC 将流量喷洒到足够多路径，单链路 flap 每 QP 仅丢 1 包左右 → EV 移除 + 选择性重传 → 影响可忽略；链路维修期间保持服务（MRC 自动 map out/恢复），对维修扰动相邻链路的场景健壮
- **交换机软件 bug**：17% 交换机故障源于软件 bug（18 万交换机 3 个月研究）；控制平面与数据平面不一致（CP 正常但停止转发）最恶劣。静态 SRv6 下 MRC 不关心 CP 状态：不转发就移除路径；T1 交换机异常直接重启，无需收敛协调
- **NIC-T0 链路 / T0 交换机需谨慎**：链路断开→NIC 检测→EV remap（CX8 上非瞬时→吞吐 glitch）→SACK 端口状态位图通知远端 remap（需数秒，之后少用一平面但功能完整）
- 部署形态：四平面（4×200G）与八平面（8×100G）；端口故障可降性能继续训练，持续故障则禁用节点报修
- **Clustermapper 遥测**：全节点 agent 每毫秒探测全网每条链路；源路由探测 T0/T1 并返回 → 精确定位问题（T0 正常但 T1 异常= T0-T1 链路问题）；SRv6 使探测走数据平面、路径无歧义（优于 pingmesh 的远端节点依赖与 ICMP 控制平面处理）；持续探测成本低，空闲时也运行

### Q&A 记录
- **Link flap（链路抖动）**：物理链路 up/down 反复切换；原因=光收发器老化、光纤松动、温度漂移、共享 OSFP 端口故障、PHY 问题。传统网络每次 flap 触发路由收敛/黑洞/ECMP 重哈希；MRC 下每次 flap 仅丢 1 包左右、换路无感
- **图 5 坐标**：横轴=时间（分钟，0~14）；纵轴=每分钟 T0-T1 链路抖动总次数（0~250，交换机上报）。展示大型同步预训练期间持续抖动但无需处理

## 4. 平面间负载均衡（§4）

- **决策一**：EV 替换必须来自同一平面 → 各平面活跃 EV 集合恒等 → 平面间负载绝对均衡。动机：避免目的端"虚假 incast"（不同流 T0 上行链路轻微拥塞导致平面加载不均，汇聚时部分平面更拥塞）
- **后果一（单路径流量）**：后端网络混入单路径流量时受最拥塞平面制约、损失容量；单平面损失过多 T0-T1 链路会成为瓶颈（生产未见）
- **后果二（灰故障链路）**：NIC-T0 链路未完全断但丢包率过高时，MRC 无法区分故障在本地还是远端 → 无法自行重均衡 → 委托 Clustermapper 探测（本地 T0 往返）判定 + denylist 规避
- **不变量价值**：平面均匀加载是很有用的诊断不变量——各平面网络统计应一致，某平面明显差 → 指向网络问题

## Phase 4：深度分析（我的判断，非原文）

1. **贡献在组合而非机制**：逐包喷洒 RPS/NDP/REPS/UET 已有；真正的新意是 EV 算法映射成 SRv6 uSID + 交换机静态表，故障规避全归端侧、路由控制面整体退出（§2.3、§4）。论文未做 SRv6 与 MRC 的消融，无法分离两者收益。
2. **评估最该打折处**：§5.2.7 自认无大规模 MRC/RoCE 直接对照，对比只在 64-GPU 的 Cluster C/D，且 MRC 四平面 vs RoCE 单平面、参数各取其优；生产证据是单次事件（50K 任务掉速 25%、4 次 T1 重启），无故障率/MTTR 总体统计。§5.2.1 只给 MRC 时延（5.09/6.54 µs），未给同台 RoCE 时延，SRv6 封装代价未量化。
3. **最该追问的失效点**：同平面替换 EV 使 NIC–T0 灰故障（高丢包未断）只能靠 Clustermapper denylist 被动规避——正是论文声称已消除的控制面动作（§4 自认）；且 1% 全域丢包时 MRC 仅剩约 1/3 吞吐（§5.2.7），韧性有硬下限。

## 待确认/待研究

- [ ] §1 Introduction 翻译
- [ ] §5 Experiments 翻译（5.1 Training Results + 5.2.1-5.2.8 Testbed Results）
- [ ] §6 Related Work、§7 Conclusions 翻译
- [ ] MRC Specification 第 8 章 NSCC 拥塞控制细节
- [ ] 疑问.md 中问题逐条核对（SACK/NACK 共存、trimming 协作等）
- [ ] 规范内部冲突待核：表 7-2 写 SRv6 模式熵字段为「外层 dstip + SRH」，而 §7.5.2.1 要求 SACK/NACK 回映 flow label 与 UDP source port 且「所有路由模式一律适用」；论文 §2.3 也说 EV 由 UDP sport+flow label 承载并回传 → SRv6 下 EV 实际写在哪几个字段需向规范维护者确认
