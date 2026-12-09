# MRC 与 REPS 机制问答与对比

> 来源：`D:/Academics/MRC_SRv6/running_notes.md` §2.5；`D:/Academics/REPS/running_notes.md` §3.5（含 §3.5.5 对照表）。
> 论文：MRC — *Resilient AI Supercomputer Networking using MRC and SRv6*（arXiv:2605.04333）；REPS — *Recycled Entropy Packet Spraying for Adaptive Load Balancing and Failure Mitigation*（EuroSys'26）。
> 说明：文中 §x.y 指各自论文的章节；MRC 提到的「规范」指 OCP MRC Specification v1.0。整理时间：2026-12。

阅读顺序：先 MRC（源路由 + per-EV 状态），再 REPS（ECMP + 熵值缓存），最后逐条对照。

---

## 一、MRC：源路由与 EV 机制

### 机制总览（原 §2.5）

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

---

## 二、REPS：熵值缓存与故障处理

### 机制梳理（原 §3.5）

#### 为什么在端侧逐包喷洒，而不是交换机侧动态路由

**核心动机（唯一能直接回答这个问题的）：故障反应的时间尺度**

- 交换机侧要改变转发行为，只能靠控制面收敛：摘除故障链路「ranging from several milliseconds to update the ECMP routing group to several seconds if a reboot is needed」（§3.2）。按 4 KiB MTU + 400 Gbps 估算，10 ms 收敛窗口内就是 12 万+ 包（≈0.5 GB）。
- 端侧不依赖任何路由下发：一个 RTO 就能判定并停用坏路径，评测 RTO=70 µs（§4.1），即摘要「<100 µs」的量级。论文把「within a few round-trip times (RTTs)」写成对传输层的硬要求（§1）。
- 因此结论不是「交换机方案性能差」，而是「交换机方案的恢复时延由控制面决定，而 REPS 要的是 RTT 级」。这也是它与 Hedera/MicroTE 这类集中式方案的分界线。

**论文同时陈述的设计目标与背景（属于"为什么选端侧作为实现位置"，不是"为什么不在交换机上做"）**

- 零交换机改造：只用 ECMP 哈希 + ECN（§1）；commodity Ethernet + RoCEv2 是部署前提（§1）。
- 端到端视野 vs 交换机局部视野（§3）。
- 状态随连接而不是随流：25 B/连接（§3.3/Table 1）。
- 与乱序传输配套：端侧逐包喷洒必然引入乱序（§1，SRD/UE/Falcon 同类）。
- 文献对照（§6）：CONGA 需专用交换机、DRILL 需交换机支持、ConWeave 需改 TOR；Hedera/MicroTE 需全局控制器。
- 补充事实：逐包粒度在交换机侧也能做（§2.2，OPS 可由交换机随机选输出端口），交换机侧真正缺的是反馈闭环，不是粒度。

#### 负载均衡设计：EV 初始化与逐包选路

- 没有 EV 初始化这一步：不按 QP 分配集合、不划分平面。EVS 是包头字段的固定值域——UDP 源端口 16 bit，共 65536 个值（§2.2）。
- 热身：新连接/空闲连接的前 1 BDP 数据包全部随机取 EV（§3.1），此时行为等同 OPS。
- 连接记忆：8 元素环形缓冲，193 bit ≈ 25 字节（Table 1；每元素 16 bit EV + 1 bit valid）。
- 数量口径：65536 是可选值域，8 是同时记住的好样本数——不是"路径集合"，而是"滚动收据"。
- 逐包选路（Algorithm 2）：
  1) exploreCounter > 0（刚退出 freezing 的再探索窗口）→ 每 8 个包随机一次；
  2) 缓冲区空，或没有 valid 且不在 freezing → 随机 EV；
  3) 否则取最旧的 valid EV（offset = head − numberOfValidEVs），清零 valid 后使用。
- 回填（§3.1 + Algorithm 1）：接收端把数据包的 EV 抄进 ACK 头（不新增字段）；发送端收到不带 ECN 的 ACK 就写入缓存并置 valid，带 ECN 就丢弃该样本。
- valid 位语义：「加入缓存后还没被用过」，消费一次即清零；条目保留，供 freezing 复用。

#### 状态与反馈

- REPS 没有 per-EV 状态机，状态只有三处：缓存条目 isValid（1 bit × 8）、连接级 isFreezingMode、连接级 exploreCounter。
- 迁移：
  ACK 不带 ECN → 写入缓存、valid=1；ACK 带 ECN → 丢弃样本（不失效同值旧条目）；发包取用 valid 条目 → valid=0；缓冲区空/无 valid → 随机探索；判定故障 → freezing=1、exitFreezingMode=now+超时；超时后收到 ACK → freezing=0、exploreCounter=NUM_PKTS_CWND；再探索窗口 → 每 8 包一次随机、窗口内不再触发 freezing。
- 回执：REPS 里没有 SACK/NACK，只有 ACK（带 ECN 位与 EV）；丢包没有任何回执，只能靠超时。
- 是否逐包 ACK：论文偏好逐包（「REPS works best with per-packet ACKs」，§3.3），但不强制——2:1/4:1/8:1 合并无故障仍显著优于 OPS，16:1 开始失去优势（有故障时 16:1 仍优，§4.5.1）；变体为 ACK+Carry EVs / ACK+Reuse EVs；多发 ACK 的流量代价约 1%。
- 因此「发端状态怎么更新」在 REPS 里等价于：更新率 = ACK 采样率。没有 per-EV 状态要维持，只有缓存插入与 valid 消费两种动作；采样越稀，缓存越容易空，退化越接近 OPS。
- 两处易漏细节：①带 ECN 的 ACK 不清除缓存中同值条目的 valid，持续拥塞的路径可能在被消费前一直被当样本重用；②freezing 的退出检查写在 onAck 里（Algorithm 1 第 15–18 行），必须等 ACK 到达才推进（详见后文「原文细节补遗」）。

#### 故障检测与应对

- 检测（Appendix A）：有 trimming 时 TRIMMED 判拥塞、非 TRIMMED 的丢失判故障（§2.1）；无 trimming 时用超时 + RTT 启发式——超时前最大 RTT 偏高判拥塞，偏低判故障。粒度是连接级，不定位 EV 或链路；时延一个 RTO（评测 70 µs，§4.1）。
- 应对（§3.2）：进入 freezing 后 ①不随机探索（避免哈希再选中坏路径）；②复用缓存元素，即使 valid 已清。退出靠 probe（论文明确未集成）或固定超时；退出后进入再探索窗口，每 8 包随机一次。
- 效果：10 ms 收敛窗口内 12 万+ 丢包（≈0.5 GB）→ 约 1 K；两次短故障（100+200 µs）比 OPS 快 35%+、丢包减 2.5×（§4.3.3）；无 freezing 时 1% 链路故障场景差约 25%，仍可与 SOTA 竞争（Appendix C.4）；3/4 上行永久失效时 OPS 比 REPS 差 40×（Appendix C.3）。
- 端侧记账：不需要，论文明确否掉「tracking bad EVs would need to keep records of all the EVs that map to that path for a given flow… resulting in excessive NIC's memory usage」（§3.3）。REPS 不知道也不需要知道「丢失的包用了哪条 EV」，用「全局冻结 + 复用已知好 EV」代替归因。

#### 追问：能否识别故障 EV 并反推链路去报修？

- REPS 本身不识别：ACK 只回映"到达包"的 EV，丢失包没有回执；freezing 是连接级动作，不知道是哪条 EV 也能工作（§2.2/§3.2）。
- 若要识别，必须发端按 PSN 记录发送时用的 EV（MRC 规范 §9.3.2 就是这么规定的 MUST），状态从 25 B 变成 O(BDP)；论文明确拒绝追踪坏 EV：「would need to keep records of all the EVs that map to that path for a given flow… resulting in excessive NIC's memory usage」（§3.3）。
- 从 EV 反推链路还需三样外部知识：每跳哈希函数与种子（厂商不公开、常随机化防极化）、每跳 ECMP 组成员（故障即变，映射随之失效）、拓扑端口映射；且超时归因不唯一（收端资源丢包、ACK 反向丢失、bit error 都表现为超时）。可行做法是"候选集前向计算 + 定向 probe 验证 + epoch 标记"，本质是外部 hash oracle。
- 结论：REPS 的定位是"避免"而非"定位/修复"；链路修复实际由网络遥测（交换机计数器、Clustermapper 类探测）驱动，传输层不承担归因。要内置可解释性应选 MRC 式源路由，或按 §3.3 在源路由网络里存 path ID。

#### 原文细节补遗（复核时易漏）

- freezing 的退出检查写在 onAck 里（Algorithm 1 第 15–18 行），不是独立定时器：只有 ACK 到达且 now()>exitFreezingMode 才退出。若缓存中的 EV 也全部失效、没有任何 ACK 返回，理论上会一直停在 freezing（推论，论文未讨论）。
- Algorithm 2 在 exploreCounter>0 的分支只给"每第 8 个包"赋随机 EV，其余包的 EV 伪代码未写；正文说"occasionally use random EVs"，可推断其余仍走缓存，但伪代码不完整。
- 无 freezing 的代价：1% 链路故障场景下 freezing 带来约 25% 收益，但无 freezing 仍可与 SOTA 竞争（Appendix C.4）。
- 持续故障下 REPS 会周期性短暂退出 freezing 验证是否恢复，表现为故障链路上的短时利用率尖峰，随即重新进入（Appendix C.3 / Fig 22）；3/4 上行永久失效时 OPS 比 REPS 差 40×。
- 10 ms 收敛 → 12 万包（≈0.5 GB）的前提是 4 KiB MTU + 400 Gbps（§3.2），换 MTU/速率时该数字线性变化。
- 回执开销：更多 ACK 的流量代价约 1%（§4.5.1 末），前提是硬件能承受该 ACK 速率。
- 数字口径：摘要"<100 µs"对应一个 RTO，评测 RTO=70 µs（§4.1）；"35% faster / 丢包 2.5×"是两次短故障（100 µs + 200 µs）场景（§4.3.3）。

---

## 三、MRC 与 REPS 逐条对照

### 对照表

| 对比项 | MRC（SRv6） | REPS（ECMP） |
|--------|-------------|--------------|
| 为什么端侧 / 不用交换机动态路由 | 四条理由：收敛需大量 RTT；高基数拓扑 ECMP 集合爆炸、T0 无法用对称集合；端侧均衡与动态路由互扰；静态 ECMP 无法把 EV 映射到物理路径、故障无法报修 | 一条理由：恢复时延由控制面决定（ms～s）vs 端侧一个 RTO（几十 µs）；外加零改造约束 |
| EV 初始化与数量 | QP 启动生成 128~256 个，等量分平面、平面内随机子集，另留备用集，并取 SRv6 地址模板 | 无初始化；EVS 65536 值域；热身 1 BDP 随机；缓存 8 条 |
| 逐包选 EV | 从 GOOD 且端口可用的 EV 中轮转；平面号/T0 上行号编码进 SRv6 地址，路径确定 | 优先取最旧 valid 样本，缓存空才随机；EV 交给哈希，路径不可知 |
| 状态与反馈 | per-EV 四态（GOOD/SKIP/ASSUMED_BAD/DENIED）+ 平面均衡不变量；SACK/NACK 事件触发、回映触发包 EV、带 bitmap；传输 ACK 独立 | 无 per-EV 状态（valid 位 + 全局 freezing）；只有 ACK（带 ECN），丢了没回执，靠超时 |
| 拥塞反应 | 该 EV 进 SKIP，冷却后回 GOOD，只影响一条路径 | 该 EV 样本被丢弃、不入缓存；同值旧条目不失效，可能继续被用 |
| 故障检测 | 超时 + 定向 probe（Reliability Probe 按 EV 探、EV Probe 测可达/时延）+ 端口状态位图 + 对端 ALWAYS_SKIP | 超时 + RTT 启发式（或 trimming），连接级，probe 未集成 |
| 故障应对 | 单 EV 进 ASSUMED_BAD → 同平面备用 EV 顶替 → probe 复活；不改变平面均衡 | 全局 freezing（停止探索、复用缓存）→ 固定超时 → 再探索；无 freezing 也能工作，故障场景差约 25% |
| 端侧记账 | MUST：必须能识别每个请求所用平面（EV 按平面唯一，或 outstanding 元数据记 transmit plane），代价 O(BDP) | 明确拒绝；25 字节封顶 |
| 可定位性与报修 | EV 即路径，可定位到物理链路、可报修、探测与数据同路径 | 哈希多对一且不可逆，不能定位/报修；修复依赖外部遥测 |
| 状态量级 | per-EV 状态 + per-PSN 记账 + 地址模板，与 EV 数和在途包数相关 | 常数 25 B/连接（8 条样本） |

收束：MRC 是「每条路径有账本、路径可解释」，REPS 是「只留最近的收据、路径交给哈希」；两者都在绕开控制面收敛，MRC 绕得彻底（连动态路由都禁），REPS 绕得廉价（交换机一根手指都不动）。
