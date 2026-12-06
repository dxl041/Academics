# LLM 推理服务系统

KV Cache 管理、prefill/decode 分离、批处理与调度、SLO/goodput、自动扩缩容、无服务器冷启动。

> 本文件由 `_tools/11_directions.py` 维护，每周追加一节；同一篇论文只记录一次。

## 2026-12-05（新增 35 篇）

### Learning Cost-Efficient Autoscaling for Latency-Constrained Disaggregated LLM Serving
- 出处：NeurIPS 2026 (OpenReview)，2026
- 你的标注：非常相关
- 关键字：PD 分离、自动扩缩容、成本优化、时延约束、强化学习
- 链接：https://openreview.net/pdf?id=xlRlrGTfwT

PD 分离把计算密集的 prefill 和访存密集的 decode 放到不同的 GPU 池，能显著提升 LLM 服务的资源效率，但两个池的比例并不是静态最优：请求到达率、prompt 与生成长度分布随时变化，池子划分不当就会出现一边排队一边空闲。难点在于重配池子本身有代价（迁移、重启、缓存失效），而现有策略要么反应滞后、要么频繁抖动。

### MTRDMA: Lightweight User-Space Control-Plane Isolation for Multi-Tenant RDMA
- 出处：arXiv:2611.11991，提交 2026-11-09
- 你的标注：非常相关
- 关键字：RDMA、多租户隔离、控制面、配额管理、网卡缓存
- 链接：https://arxiv.org/pdf/2611.11991

RDMA 的内核旁路设计把网卡分成两条路径：数据路径完全绕过内核，应用直接提交工作请求并敲响门铃寄存器；控制路径诸如队列对创建与内存区域注册则经由 uverbs 进入内核，而内核把这些命令当作不透明的直通，只记录某进程创建了一个队列对，却不知道它占用了多少网卡微架构资源。

### A Controlled Experimental Evaluation of Configuration and Cache Architecture in LLM Serving Engines
- 出处：arXiv:2611.05991，提交 2026-11-04
- 你的标注：一般相关
- 关键字：LLM 服务引擎、前缀缓存、分块 prefill、受控实验、尾延迟
- 链接：https://arxiv.org/pdf/2611.05991

多智能体 LLM 应用在请求间重复大量 prompt token，服务引擎复用共享前缀的缓存状态：vLLM 以固定块存 KV 缓存、内容匹配即复用，SGLang 用基数树保留任意长度前缀。

### ATP: Workload-Adaptive Scheduling for Goodput-Optimized Tensor-Parallel LLM Serving with PD Disaggregation
- 出处：Proceedings of the 2026 …，2026
- 你的标注：一般相关
- 关键字：LLM 服务、goodput 优化、张量并行、P/D 分离、双时间尺度调度
- 链接：https://dl.acm.org/doi/full/10.1145/3828523.3857038

在线大模型服务要同时满足首 token 时延与 token 间隔两个目标，在此约束下提高利用率，就是优化同时满足两者的请求完成率，即 goodput。麻烦在于，交互式、智能体与长文档负载高度偏斜且随时间变化，静态的并行度配置与固定的 P/D GPU 划分都会在负载漂移时失效。

### Analytical Modeling and Optimal GPU Provisioning for Disaggregated LLM Inference
- 出处：arXiv:2611.28760，提交 2026-11-21
- 你的标注：一般相关
- 关键字：分离式推理、prefill 与 decode 划分、容量模型、GPU 配置、vLLM
- 链接：https://arxiv.org/pdf/2611.28760

分离式推理把 prefill 与 decode 放在不同 worker 上，难点是给两个池分配合适的 GPU、实例与并行组：张量、数据与 MoE 专家并行都影响算力、权重存储、通信与可承受的请求并发。

### Axon: Asynchronous Global KV-Aware Scheduling Across Distributed Instances for Agentic Workloads
- 出处：Proceedings of the 2026 …，2026
- 你的标注：一般相关
- 关键字：智能体负载、KV Cache 复用、上下文并行、异步调度、分布式服务
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857095

大模型应用正转向智能体工作流，模型要跨数十轮与用户和工具交互，上下文长度逐渐主导序列构成，并在轮次之间不断累积。现有服务系统对此准备不足，通常忽略集群内分布式实例之间 KV 缓存的复用，每到一个新实例就要重新计算前缀。

### CoreFlow: Context-Centric Resource Management for LLM-Based Agentic Workflows
- 出处：SC26 (International Conference for High Performance Computing, Networking, Storage and Analysis)，2026
- 你的标注：一般相关
- 关键字：智能体工作流、上下文管理、资源调度、LLM 服务
- 链接：https://www.computer.org/csdl/proceedings-article/sc/2026/478900b013/2lkuA6t5XWw

智能体工作流把多个 LLM 调用组织起来解决复杂任务，使 LLM 服务从“单次请求”转向多步、上下文驱动的执行范式。这一转变带来新的资源管理难题：不同会话的上下文长度分布极度偏斜，agent 之间的调用存在依赖与等待，缓存与显存在长会话中被反复占用又释放，传统的按请求调度难以兼顾吞吐与时延。

### Fairway: Load-Aware KV Cache Reuse for LLM Prefill Scheduling
- 出处：arXiv:2611.02082，提交 2026-11-01
- 你的标注：一般相关
- 关键字：KV 缓存复用、prefill 调度、TTFT 尾部、公平性、过载
- 链接：https://arxiv.org/pdf/2611.02082

智能体工作流与 RAG 用共享上下文拼出长 prompt，前缀相同时服务引擎复用 KV 缓存。复用是分级的，队列中各请求未缓存工作量可相差 100 倍，调度顺序因此决定排队请求的首 token 时间：优先 KV 命中最长者的调度中位 TTFT 最低，却在负载尖峰时饿死昂贵请求；先来先服务能压住尾部，却抬高中位数。

### Fast Serverless LLM Cold Starts by Sharing and Prewarming Startup Work
- 出处：arXiv:2611.16180，提交 2026-11-12
- 你的标注：一般相关
- 关键字：无服务器推理、冷启动、CXL 共享内存池、启动产物复用、预暖
- 链接：https://arxiv.org/pdf/2611.16180

无服务器平台按需拉起 worker 时冷启动约一分钟，其中只有 5-11% 用于加载权重，其余花在编译、内存剖析与运行时设置上，这些步骤在各服务器上重复。已有做法把可复用状态留在单台服务器或为特定模型提前准备，无法跨集群复用。

### MORTIS: Compiler-Guided KV-Cache Management for LLM Agent Programs
- 出处：arXiv:2611.08638，提交 2026-11-05
- 你的标注：一般相关
- 关键字：KV 缓存、编译器分析、LLM 智能体程序、前缀复用、缓存淘汰
- 链接：https://arxiv.org/pdf/2611.08638

现有智能体服务系统把每个 prompt 切成可复用的前缀和一块不透明的后缀，KV 缓存只在这个粗粒度上管理，前缀内部与后缀内部各成分被一视同仁。观察发现，prompt 的各个成分在两点上差别很大：哪些 LLM 调用会共享它的取值，以及这些取值能保持可复用多久，文章称之为 prompt 内部异构性。

### Making Preemption Productive in Long-Output LLM Serving
- 出处：arXiv:2611.20106，提交 2026-11-15
- 你的标注：一般相关
- 关键字：抢占、KV 抖动、快照恢复、长输出服务、尾延迟
- 链接：https://arxiv.org/pdf/2611.20106

推理模型生成长输出，其 KV 缓存在显存中占据数分钟；内存填满时服务器抢占请求，而被抢占的请求可能反复丢失与恢复状态，被称为 KV 抖动，某些情况下现有系统让超过五分之一的请求停滞一分钟以上。准入控制虽能避免抢占，却把等待移到首 token 之前，于是问题变成如何让抢占变得有产出。

### MosaicKV: SLO-Aware KV-Cache Virtualization for Multi-Tenant LLM Serving in the Cloud
- 出处：Proceedings of the 2026 ACM Symposium on Cloud …，2026
- 你的标注：一般相关
- 关键字：KV Cache、多租户、虚拟化、SLO、GPU 显存管理
- 链接：https://dl.acm.org/doi/pdf/10.1145/3815789#page=207

LLM 服务已是云上的一等负载，主要成本不再只是算力：KV cache 每个副本要吃掉几十 GB，服务商要么超额配置显存，要么拒掉长上下文请求。

### NUMA-Torch: Compiler-Driven NUMA-Aware LLM Prefill on Multi-Socket CPUs
- 出处：arXiv:2611.07105，提交 2026-11-04
- 你的标注：一般相关
- 关键字：NUMA 感知、TorchInductor、张量并行、prefill、多路 CPU
- 链接：https://arxiv.org/pdf/2611.07105

大模型参数无法留在片上缓存时，多路 CPU 的 prefill 吞吐受可持续 DRAM 带宽而非峰值浮点性能限制。标准 PyTorch 编译路径 TorchInductor 分配权重时不看 NUMA 拓扑，内存 bank 与计算核的亲和性被忽略，相当比例权重访问穿越插槽间互连，削减每个插槽带宽。

### NanoCP: Taming Load Imbalance in Data-Expert Parallel Decoding under Variable-Length Workloads
- 出处：Proceedings of the 32nd …，2027
- 你的标注：一般相关
- 关键字：专家并行、动态上下文并行、KV Cache、负载均衡、MoE 推理
- 链接：https://dl.acm.org/doi/abs/10.1145/3845814.3850079

混合专家模型的服务系统普遍采用混合的数据-专家并行：专家并行把专家切分到多块 GPU 上扩容，数据并行在实例间复制注意力层以处理独立请求。

### Rethinking KV Cache Eviction for Agentic LLM Serving
- 出处：arXiv:2611.00391，提交 2026-10-30
- 你的标注：一般相关
- 关键字：KV 缓存驱逐、智能体负载、后缀保留、KV 重算、两级缓存
- 链接：https://arxiv.org/pdf/2611.00391

KV 缓存给服务系统带来很大显存压力，容量不足时需驱逐。现有机制通常从缓存序列两端驱逐以保住跨请求的前缀共享，但智能体负载会在连续多轮中反复复用很长的历史；而重算序列末尾附近 token 的 KV 比靠前的贵得多，其注意力计算涉及更长历史。

### Slingshot as a First-Class Kubernetes Resource: Bare-Metal RDMA for Multi-Tenant AI
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：一般相关
- 关键字：Slingshot、Kubernetes、RDMA、多租户、裸金属
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100d366/2lkuHv2mciA

AI 与 HPC 对互联的要求越来越矛盾：既要高性能，又要开放、云原生。HPE 基于以太网的 Slingshot 织物在很大程度上塑造了 Ultra Ethernet Consortium 1.0 传输规范，使它成为有希望同时满足两者的一方。

### TENURE: Residency Leases for Tiered LLM KV Caches
- 出处：ACM SoCC 2026 (Symposium on Cloud Computing)，2026
- 你的标注：一般相关
- 关键字：KV Cache、分层存储、驻留租约、CXL、淘汰策略
- 链接：https://noohi.org/publications/TENURE/tenure-paper.pdf

长上下文 LLM 服务中，KV cache 会迅速超出 GPU 显存，Mooncake、LMCache 这类生产系统把它下放到 DRAM 和 NVMe SSD，CXL 又在两者之间加了一层。于是核心问题变成一个分层策略问题：哪些 KV 块放在哪一层、放多久、什么时候淘汰。

### The Storage View Of KV Cache: Characterizing Cache Behavior Across LLM Workloads
- 出处：arXiv:2611.10178，提交 2026-11-06
- 你的标注：一般相关
- 关键字：KV 缓存、存储层级、负载刻画、重用寿命、会话标识
- 链接：https://arxiv.org/pdf/2611.10178

LLM 服务正把 KV 缓存从显存扩展到主机 DRAM、SSD 与远端存储，但这些存储仍主要由 LRU、固定 TTL 之类与负载无关的策略管理。作者问：存储要在异构负载间做保留、回收与放置决策，需要怎样的执行上下文。

### Towards Fair Resource Sharing in Agentic LLM Serving
- 出处：arXiv:2611.23558，提交 2026-11-17
- 你的标注：一般相关
- 关键字：LLM 智能体服务、公平性、资源竞争、路由与调度、SLO
- 链接：https://arxiv.org/pdf/2611.23558

LLM 智能体把模型放进循环，反复调用模型并通过工具与环境交互，多个智能体又共享同一推理基础设施。这种共享带来跨层资源争用，使不同智能体严重且不均衡地变慢。

### When Cache Pressure Becomes a Trap: Metastability in Agent Serving
- 出处：arXiv:2611.02543，提交 2026-11-02
- 你的标注：一般相关
- 关键字：PD 分离、前缀复用、亚稳态失效、缓存反馈、准入控制
- 链接：https://arxiv.org/pdf/2611.02543

LLM 智能体反复把不断增长的对话发给模型，前缀复用因此成为高效服务的核心。文章表明，一次短暂的流量高峰就足以破坏这种复用，在 prefill 与 decode 分离的引擎中触发亚稳态失效：即使请求到达率回落到引擎此前能承受的水平，服务质量依然退化。

### AAFLOW+: Stateful Operator Abstraction with Distributed KV Cache Orchestration for Multi-Agent Workflows
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：相关性弱
- 关键字：多智能体、KV Cache 编排、工作流算子、有状态计算、上下文复用
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100d398/2lkuHxe2stq

多智能体 LLM 系统把检索、规划、推理串成流程，但整体仍是“文本中心”的：agent 之间通过文本传递上下文，每次都要重新 prefill 共享的那部分内容，代价随轮次线性增长。KV cache 管理能加速单请求推理，却基本被限制在单个服务实例范围内。

### Characterizing Serverless Workloads: A Large-Scale Analysis of Function-as-a-Service Platforms
- 出处：arXiv:2611.05081，提交 2026-11-03
- 你的标注：相关性弱
- 关键字：无服务器计算、FaaS、负载刻画、冷启动、跨平台分析
- 链接：https://arxiv.org/pdf/2611.05081

无服务器计算让应用部署不必再管理底层基础设施，其最常见形态是函数即服务，应用被拆成细粒度的函数。平台提供商要处理冷启动、自动扩缩容和调度等并不轻松的问题，而设计更优的平台，前提是准确把握真实的负载形态；现有研究与平台却往往依赖单个数据集，不少已经过时，据此得出的结论未必仍成立。

### HiPerfCC-KVCache: Accelerating Confidential LLM Serving with Hierarchical KV Caching
- 出处：arXiv:2611.28702，提交 2026-11-21
- 你的标注：相关性弱
- 关键字：机密计算、分层 KV 缓存、驱动锁、受保护传输、SGLang
- 链接：https://arxiv.org/pdf/2611.28702

分层 KV 缓存把可复用状态留在 GPU 显存之外，以减少重复的 prefill 计算；但在 GPU 机密计算下，受保护传输可能把这份收益抹掉：批量 KV 拷贝会在漫长的 CPU 侧处理中持有驱动锁，即使线程与流独立，也阻塞其他服务操作。

### HiState: Hierarchical Prefix Cache Management for Hybrid LLM Serving in Agentic Workloads
- 出处：arXiv:2610.41508，提交 2026-10-30
- 你的标注：相关性弱
- 关键字：混合模型、前缀缓存、循环检查点、分层存储、智能体负载
- 链接：https://arxiv.org/pdf/2610.41508

混合大模型把全注意力层与循环线性层组合起来以降低推理成本，前缀缓存能进一步消除请求间的重复计算，但循环结构的状态无法从检查点回退到某个更短前缀所对应的早期状态。现有系统只在选定边界保留检查点，以覆盖常规对话的复用模式；智能体负载却会修改并重新访问此前的上下文，由此暴露出的可复用前缀，其检查点要么从未保存，要么已经被驱逐。

### HybridFaaS: Efficient GPU Serverless via Hybrid Autoscaling
- 出处：Proceedings of the 2026 ACM SIGOPS …，2026
- 你的标注：相关性弱
- 关键字：GPU 无服务器、自动扩缩容、模型换入换出、张量并行、尾延迟
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857036

无服务器计算因简单、自动扩缩与细粒度计费而被广泛采用，但基于 GPU 的无服务器框架往往直接沿用面向 CPU 的设计，在机器学习推理上暴露出低效。具体而言，在 CPU 上颇为有效的保活策略，到了 GPU 上因硬件被刚性绑定而不再合适；基于副本的扩缩容虽然灵活，却带来可观的显存开销与频繁的模型换入换出，模型越大问题越被放大。

### LoopKV: Loop-Aware KV Cache Compression for Serving Looped Transformers
- 出处：arXiv:2611.04137，提交 2026-11-03
- 你的标注：相关性弱
- 关键字：循环 Transformer、KV 缓存压缩、混合精度量化、循环感知、服务吞吐
- 链接：https://arxiv.org/pdf/2611.04137

循环 Transformer 对每个 token 把同一个共享块重复应用若干次，在不增加参数的前提下提升精度。Ouro 这类模型为每个循环保留一份 KV 缓存，缓存显存因此限制批大小，而批大小正是摊销重复权重读取的关键。统一比特量化与按循环固定的规则，无法依据各层在各循环中的敏感度分配精度。

### Mind the Gap: Minimizing Bubbles in Pipeline-Parallel LLM Serving
- 出处：arXiv:2611.36722，提交 2026-11-26
- 你的标注：相关性弱
- 关键字：流水并行、LLM 服务、流水气泡、投机解码、P/D 分离
- 链接：https://arxiv.org/pdf/2611.36722

当模型规模超出紧耦合加速器组时，无论 PCIe 还是 NVLink 互联，都只能靠流水并行切分模型，但气泡会吃掉并行的通信优势，使吞吐停在原地。

### Pacemaker: Keeping Training Fed in Long-Horizon Agentic RL via Progress-Driven Training-Rollout Co-Orchestration
- 出处：arXiv:2611.37166，提交 2026-11-27
- 你的标注：相关性弱
- 关键字：智能体强化学习、GRPO、训练-推演协同、长尾、资源编排
- 链接：https://arxiv.org/pdf/2611.37166

长程智能体强化学习在真实软件工程与多步工具使用上训练模型，按 GRPO 这类组相对算法，每次策略更新都要消费完整的采样组。交互深度与工具时延差异巨大，于是出现两级长尾：单个拖后腿的轨迹会卡住整组，各组完成时间又参差不齐，使训练间歇性断粮。

### Past the FLOPS Era: Memory-Bandwidth Disaggregation as a Design-Space Coordinate for LLM Accelerators
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：相关性弱
- 关键字：LLM 加速器、内存带宽、带宽拆分、KV Cache、设计空间
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100a739/2lkuErpsvOo

LLM 加速器的设计沿用了 FLOPS 时代 HPC 的假设，最典型的是“一个按权重规模配置的高带宽内存池”。但今天的生产推理并不满足这个假设：在部署时的 batch 规模下，KV cache 的带宽需求会超过权重本身，而且随上下文长度和并发数持续增长，单池设计要么在高并发下成为瓶颈，要么为峰值过度配置。

### PipeAxes: Decoupling Compute and Communication Granularities for Pipeline-Parallel LLM Serving
- 出处：arXiv:2611.34615，提交 2026-11-25
- 你的标注：相关性弱
- 关键字：流水并行、prefill 分块、激活压缩、传输粒度、延迟余量调度
- 链接：https://arxiv.org/pdf/2611.34615

流水并行可在 PCIe 服务器与异构 GPU 集群上服务长上下文模型。现有引擎把 prefill 切成 token 块以限制解码停顿，块大小同时决定 GPU 批宽与阶段间激活传输量：块太小会频繁重载权重，太大又让 GPU 与链路忙太久、拖慢交互请求。

### Rimuru: Unified Memory Management for Modern LLM Serving via Elastic Expert Offloading
- 出处：arXiv:2610.40305，提交 2026-10-29
- 你的标注：相关性弱
- 关键字：统一内存管理、专家卸载、页表视图、MoE 服务、vLLM
- 链接：https://arxiv.org/pdf/2610.40305

现代 LLM 用庞大的模型权重与注意力状态挤压设备内存，在资源受限场景尤甚。现有系统为权重与状态分别预置内存，划定固定边界，无法跟随负载变化的需求：重载时状态容量不足会限制并发、压低吞吐，轻载时一块区域的空闲内存又无法挪给另一块；现代架构还引入布局与生命周期各异的异构张量，进一步增加管理难度。

### ServeCast: Predicting LLM Serving Throughput and Latency Across Models from Microbenchmarks
- 出处：arXiv:2611.37708，提交 2026-11-27
- 你的标注：相关性弱
- 关键字：LLM 服务、性能建模、微基准标定、跨模型迁移、吞吐预测
- 链接：https://arxiv.org/pdf/2611.37708

部署一个大模型，前提是预测它在给定硬件与负载下的吞吐与时延；逐个模型在每块 GPU 上实测代价高昂，而连续批处理与随对话演进的请求上下文又让解析式预测变得困难。ServeCast 让请求带着可变的 prompt 与输出长度经过准入、prefill 与 decode，并在有限显存下排队。

### SwarmLoRA: Serverless Shared-Computation Disaggregation for Isolated, High-Throughput Multi-LoRA Serving
- 出处：SC26 (International Conference for High Performance Computing, Networking, Storage and Analysis)，2026
- 你的标注：相关性弱
- 关键字：LoRA、多租户、Serverless、计算解耦、隔离
- 链接：https://www.computer.org/csdl/proceedings-article/sc/2026/478900a176/2lkuzmzKS5O

公开的 LoRA 适配器已超过十万个，却共享少数几个基座模型，云厂商越来越多地为相互独立的租户提供这类服务，而租户的私有数据必须隔离。有状态的系统为了效率把所有适配器放进同一进程共置运行，隔离性难以保证；serverless 方式虽然天然隔离，却要为每个租户重复加载基座模型、重复计算共享部分，成本高、吞吐低。

### eFAIR: Fair LLM Serving under Hourly Electricity Commitments
- 出处：arXiv:2611.24119，提交 2026-11-18
- 你的标注：相关性弱
- 关键字：公平服务、小时级电力承诺、leximin 优化、GPU 频率调节、在线调度
- 链接：https://arxiv.org/pdf/2611.24119

数据中心可以在日前市场按小时承诺购电量，在这一小时预算内运行的 LLM 服务，若只追求总吞吐最大，仍会有请求长时间等待，或得到远低于期望的服务速度。公平服务既要改善服务状况差的请求，又要为到达时间和需求量都未知的后续请求留出电力。

### Enabling Device-Initiated RDMA Communications in PTO-ISA on Ascend NPUs
- 出处：VISA Workshop 2026 (SC26 workshop)，2026
- 关键字：RDMA、昇腾 NPU、设备发起通信、KV Cache、分布式推理
- 链接：https://visaworkshop.github.io/2026/papers/VISA2026-05-P055-Yang.pdf

随着模型规模增大、推理流程变复杂，分布式推理需要频繁在加速器之间搬运 KV cache、激活值和 MoE token，跨节点通信的低时延直接决定端到端性能。传统方式由主机侧发起 RDMA，NPU 需要等待 CPU 介入并承担额外的同步开销，难以满足细粒度传输的需求。
