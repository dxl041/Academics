# 数据中心网络与传输

RDMA、拥塞控制、流控与网内辅助；关注的是集群内/跨集群数据传输的效率与故障恢复。

> 本文件由 `_tools/11_directions.py` 维护，每周追加一节；同一篇论文只记录一次。

## 2026-12-05（新增 11 篇）

### Design Rules for Low-Latency Multipath Congestion Control
- 出处：arXiv:2611.20766，提交 2026-11-16
- 你的标注：非常相关
- 关键字：多路径拥塞控制、低时延、AccECN、效用优化、IETF 标准
- 链接：https://arxiv.org/pdf/2611.20766

交互式应用的体验由排队时延决定，而拥塞控制倾向于把缓冲填满，形成并不需要的常驻队列，即 bufferbloat；常见缓解手段是依据往返时延的演化监控拥塞程度，或在交换机上部署主动队列管理。当一条流可以同时走多条路径时，如何既压低时延又合理分摊带宽，业界缺少可依据的原则。

### Inference-Aware Congestion Control for Distributed MoE Inference
- 出处：arXiv:2611.32083，提交 2026-11-24
- 你的标注：非常相关
- 关键字：拥塞控制、MoE 分布式推理、消费者进度、QP 速率分配、加权 max-min
- 链接：https://arxiv.org/pdf/2611.32083

拥塞控制是低延迟数据中心通信的核心，但链路利用率与队列状态无法说明已交付的字节是否推进了应用。这在分布式 MoE 推理中尤为关键：集合通信共同满足多个 GPU 的依赖，计算可与通信重叠，卡住消费者的传输会随时间变化，消费者仍在计算时多给的带宽几乎无用。交换机看不到消费端进度，按链路拥塞分配速率就会把预算投向暂时无用的传输。

### LinkPass: Transparent RDMA Link Failover and Recovery for Collective Communication
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：非常相关
- 关键字：RDMA、链路故障、故障切换、集合通信、AI 集群
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100d416/2lkuHyBLjKU

高带宽 AI 集群里的光链路容易因温度、振动、灰尘等因素失效：有的链路会短暂断开后恢复，有的直接坏掉，还有一类“灰度故障”——表现为间歇性丢包，最容易被误判成拥塞。对集合通信而言，一条链路出问题就会让整个集合操作卡住或反复重传，训练任务随之停摆。

### MTRDMA: Lightweight User-Space Control-Plane Isolation for Multi-Tenant RDMA
- 出处：arXiv:2611.11991，提交 2026-11-09
- 你的标注：非常相关
- 关键字：RDMA、多租户隔离、控制面、配额管理、网卡缓存
- 链接：https://arxiv.org/pdf/2611.11991

RDMA 的内核旁路设计把网卡分成两条路径：数据路径完全绕过内核，应用直接提交工作请求并敲响门铃寄存器；控制路径诸如队列对创建与内存区域注册则经由 uverbs 进入内核，而内核把这些命令当作不透明的直通，只记录某进程创建了一个队列对，却不知道它占用了多少网卡微架构资源。

### SAIL: Scalable In-Network-Assisted Loss Recovery for Cross-Datacenter RDMA
- 出处：Proceedings of the 2026 ACM SIGOPS Annual …，2026
- 你的标注：非常相关
- 关键字：跨数据中心 RDMA、丢包恢复、网内辅助、可编程交换机、选择性重传
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857022

跨数据中心传输对许多新兴互联网应用至关重要，RDMA 是有前景的承载技术，但长距链路本身有丢包，必须配套丢包恢复。多数已有方案卡在可扩展性上：交换机与主机的资源有限，难以支撑链路更长、带宽更高、并发流更多的网络所需的恢复状态。

### An Experimental Testbed for Joint CCL Re-optimization and WAN Re-routing in Cross-Datacenter Training
- 出处：Proceedings of the 2nd …，2026
- 你的标注：一般相关
- 关键字：跨数据中心训练、集合通信、广域网重路由、测试床、带宽波动
- 链接：https://re.public.polimi.it/handle/11311/1333956

跨数据中心训练依赖广域网上的集合通信，而广域链路的可用容量随时间波动，固定不变的通信方案难以持续高效。理想的做法是让集合通信库重新优化通信算法与拓扑，同时让广域网重新选路，两者协同动作，但这需要可复现的实验环境来验证。

### Slingshot as a First-Class Kubernetes Resource: Bare-Metal RDMA for Multi-Tenant AI
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：一般相关
- 关键字：Slingshot、Kubernetes、RDMA、多租户、裸金属
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100d366/2lkuHv2mciA

AI 与 HPC 对互联的要求越来越矛盾：既要高性能，又要开放、云原生。HPE 基于以太网的 Slingshot 织物在很大程度上塑造了 Ultra Ethernet Consortium 1.0 传输规范，使它成为有希望同时满足两者的一方。

### Everything you always wanted to know about RDMA-based distributed Key-Value Stores
- 出处：Proceedings of the 2026 ACM SIGOPS Annual …，2026
- 你的标注：相关性弱
- 关键字：RDMA、键值存储、单边操作、资源开销、统一评测
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857098

围绕 RDMA 的键值存储已出现多类设计：以服务器为中心的模型由客户端发 RPC、服务器处理全部操作；分离式设计中客户端用单边 RDMA 直接操作服务器内存；混合式则把易卸载的操作下放给客户端，把复杂任务留在服务器。

### Enabling Device-Initiated RDMA Communications in PTO-ISA on Ascend NPUs
- 出处：VISA Workshop 2026 (SC26 workshop)，2026
- 关键字：RDMA、昇腾 NPU、设备发起通信、KV Cache、分布式推理
- 链接：https://visaworkshop.github.io/2026/papers/VISA2026-05-P055-Yang.pdf

随着模型规模增大、推理流程变复杂，分布式推理需要频繁在加速器之间搬运 KV cache、激活值和 MoE token，跨节点通信的低时延直接决定端到端性能。传统方式由主机侧发起 RDMA，NPU 需要等待 CPU 介入并承担额外的同步开销，难以满足细粒度传输的需求。

### InFlow-Bringing Information Flow Control to the Data Plane: Design and Enforcement with P4
- 出处：未标注
- 关键字：信息流控制、可编程数据平面、P4、运行时策略、安全边界
- 链接：https://opendl.ifip-tc6.org/db/conf/cnsm/cnsm2026/1571309178.pdf

可编程数据平面可以在流量跨越网络或服务边界之前执行安全决策，但现有机制大多只做基于报文头的过滤与匹配，并不具备运行时的信息流控制语义，难以表达数据从哪来、允许流向何处这类约束。

### VEDRFOLNIR: Diagnosing RDMA Network Performance Anomalies in Collective Communications
- 出处：未标注
- 关键字：RDMA、集合通信、性能异常诊断、大模型训练、网络可观测性
- 链接：https://zhangmenghao.github.io/papers/TON2026-Vedrfolnir.pdf

大语言模型的训练依赖集合通信，节点之间通过 RDMA 网络互联以获得高吞吐与低时延；一次 all-reduce 或 all-to-all 的性能直接决定整个训练任务的效率。RDMA 网络难免出现性能异常，而这类异常发生在集合通信路径上时会同时拖慢所有参与节点，端到端指标只能看到整体变慢，很难判断问题出在网络、网卡还是通信库。
