# Agent 负载与长上下文服务

agent 负载给推理系统与集群基础设施带来的新诉求：整段交互轨迹、长上下文、微任务并行、跨请求 KV 复用、关键路径流量。只收系统/基础设施视角，agent 拿去解决别的领域问题的一律不收。

> 本文件由 `_tools/11_directions.py` 维护，每周追加一节；同一篇论文只记录一次。

## 2026-12-05（新增 19 篇）

### Poster: CriticalFlow: Dependency-Aware Transport Scheduling for Multi-Agent LLM Systems
- 出处：未标注
- 你的标注：非常相关
- 关键字：智能体系统、DAG 工作流、传输调度、依赖感知、数据中心
- 链接：https://www.computer.org/csdl/proceedings-article/icnp/2026/11783030/2lFXLj6cS9q

智能体应用越来越像工作流：多个 LLM agent 与工具组成有向无环图（DAG），节点之间通过 prompt、检索上下文、工具输出等消息通信。当大量这样的工作流并发运行时，网络上的消息并不等价——有的处在关键路径上，晚一点就会拖垮整条工作流的完成时间；有的只是旁支，可以延后。

### A Controlled Experimental Evaluation of Configuration and Cache Architecture in LLM Serving Engines
- 出处：arXiv:2611.05991，提交 2026-11-04
- 你的标注：一般相关
- 关键字：LLM 服务引擎、前缀缓存、分块 prefill、受控实验、尾延迟
- 链接：https://arxiv.org/pdf/2611.05991

多智能体 LLM 应用在请求间重复大量 prompt token，服务引擎复用共享前缀的缓存状态：vLLM 以固定块存 KV 缓存、内容匹配即复用，SGLang 用基数树保留任意长度前缀。

### Axon: Asynchronous Global KV-Aware Scheduling Across Distributed Instances for Agentic Workloads
- 出处：Proceedings of the 2026 …，2026
- 你的标注：一般相关
- 关键字：智能体负载、KV Cache 复用、上下文并行、异步调度、分布式服务
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857095

大模型应用正转向智能体工作流，模型要跨数十轮与用户和工具交互，上下文长度逐渐主导序列构成，并在轮次之间不断累积。现有服务系统对此准备不足，通常忽略集群内分布式实例之间 KV 缓存的复用，每到一个新实例就要重新计算前缀。

### Config But Verify! ReGeNet: A Reflective Multi-Agent Framework for Multimodal Intent-Based Networking
- 出处：arXiv:2611.36629，提交 2026-11-26
- 你的标注：一般相关
- 关键字：意图驱动网络、多模态 LLM、自验证循环、拓扑理解、多智能体
- 链接：https://arxiv.org/pdf/2611.36629

企业环境中的通信网络工程既复杂又容易出错，一处配置失误或被忽略的拓扑变更，就可能中断业务运行并引入安全风险。

### CoreFlow: Context-Centric Resource Management for LLM-Based Agentic Workflows
- 出处：SC26 (International Conference for High Performance Computing, Networking, Storage and Analysis)，2026
- 你的标注：一般相关
- 关键字：智能体工作流、上下文管理、资源调度、LLM 服务
- 链接：https://www.computer.org/csdl/proceedings-article/sc/2026/478900b013/2lkuA6t5XWw

智能体工作流把多个 LLM 调用组织起来解决复杂任务，使 LLM 服务从“单次请求”转向多步、上下文驱动的执行范式。这一转变带来新的资源管理难题：不同会话的上下文长度分布极度偏斜，agent 之间的调用存在依赖与等待，缓存与显存在长会话中被反复占用又释放，传统的按请求调度难以兼顾吞吐与时延。

### Efficient Serving for Agentic LLM Workflows via Micro-Task-Level Parallelism
- 出处：SC26 (International Conference for High Performance Computing, Networking, Storage and Analysis)，2026
- 你的标注：一般相关
- 关键字：智能体工作流、微任务并行、LLM 服务、调度粒度
- 链接：https://www.computer.org/csdl/proceedings-article/sc/2026/478900b071/2lkuAa9SEMw

智能体应用把任务拆成多个 LLM 调用，形成由多个 agent 接力完成的多步流程；但主流服务系统的优化仍停留在“任务级”粗粒度——把一次 agent 调用整体排队、整体调度，忽略了同一次调用内部还可以切分并行的部分，导致 GPU 在等待工具返回、等待上下文准备时出现空转。

### Fairway: Load-Aware KV Cache Reuse for LLM Prefill Scheduling
- 出处：arXiv:2611.02082，提交 2026-11-01
- 你的标注：一般相关
- 关键字：KV 缓存复用、prefill 调度、TTFT 尾部、公平性、过载
- 链接：https://arxiv.org/pdf/2611.02082

智能体工作流与 RAG 用共享上下文拼出长 prompt，前缀相同时服务引擎复用 KV 缓存。复用是分级的，队列中各请求未缓存工作量可相差 100 倍，调度顺序因此决定排队请求的首 token 时间：优先 KV 命中最长者的调度中位 TTFT 最低，却在负载尖峰时饿死昂贵请求；先来先服务能压住尾部，却抬高中位数。

### Firepool: Brokering Warm GPU Capacity for Agentic and RL Workloads at LinkedIn
- 出处：arXiv:2611.10832，提交 2026-11-07
- 你的标注：一般相关
- 关键字：GPU 作业调度、热 pod 复用、无服务器、强化学习负载、显存零占用待命
- 链接：https://arxiv.org/pdf/2611.10832

AI 智能体与 RL 训练器要跑成千上万个短小、隔离的 GPU 作业，作业常几秒结束，启动一个 GPU pod 却要 20-35 秒，镜像不在节点上时还要数分钟。热 pod 只有能被下一个作业复用才消除等待，而保温不能浪费 GPU，也不能泄漏调用者状态。

### MORTIS: Compiler-Guided KV-Cache Management for LLM Agent Programs
- 出处：arXiv:2611.08638，提交 2026-11-05
- 你的标注：一般相关
- 关键字：KV 缓存、编译器分析、LLM 智能体程序、前缀复用、缓存淘汰
- 链接：https://arxiv.org/pdf/2611.08638

现有智能体服务系统把每个 prompt 切成可复用的前缀和一块不透明的后缀，KV 缓存只在这个粗粒度上管理，前缀内部与后缀内部各成分被一视同仁。观察发现，prompt 的各个成分在两点上差别很大：哪些 LLM 调用会共享它的取值，以及这些取值能保持可复用多久，文章称之为 prompt 内部异构性。

### Make Graphs Great Again: Rethinking LLM Agent Architecture via Structure-Semantic Separation
- 出处：Proceedings of the 2026 ACM SIGOPS …，2026
- 你的标注：一般相关
- 关键字：LLM 智能体、结构-语义分离、可执行图、KV 复用、服务调度
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857104

以模型为中心的智能体架构把每一次观察都送回模型做下一决策，控制逻辑隐含在膨胀的提示里：即使运行时证据已经决定了下一步转移，系统仍要反复重建任务状态与例行的执行进度，既费 token 又拖慢响应。MotifAgent 提出以结构-语义分离作为控制边界，把反复出现的工具使用结构显式化、可执行化，只把结构无法裁决的语义判断留给模型。

### Rethinking KV Cache Eviction for Agentic LLM Serving
- 出处：arXiv:2611.00391，提交 2026-10-30
- 你的标注：一般相关
- 关键字：KV 缓存驱逐、智能体负载、后缀保留、KV 重算、两级缓存
- 链接：https://arxiv.org/pdf/2611.00391

KV 缓存给服务系统带来很大显存压力，容量不足时需驱逐。现有机制通常从缓存序列两端驱逐以保住跨请求的前缀共享，但智能体负载会在连续多轮中反复复用很长的历史；而重算序列末尾附近 token 的 KV 比靠前的贵得多，其注意力计算涉及更长历史。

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

### HiState: Hierarchical Prefix Cache Management for Hybrid LLM Serving in Agentic Workloads
- 出处：arXiv:2610.41508，提交 2026-10-30
- 你的标注：相关性弱
- 关键字：混合模型、前缀缓存、循环检查点、分层存储、智能体负载
- 链接：https://arxiv.org/pdf/2610.41508

混合大模型把全注意力层与循环线性层组合起来以降低推理成本，前缀缓存能进一步消除请求间的重复计算，但循环结构的状态无法从检查点回退到某个更短前缀所对应的早期状态。现有系统只在选定边界保留检查点，以覆盖常规对话的复用模式；智能体负载却会修改并重新访问此前的上下文，由此暴露出的可复用前缀，其检查点要么从未保存，要么已经被驱逐。

### Instantiating the Knowledge Plane
- 出处：arXiv:2611.07827，提交 2026-11-05
- 你的标注：相关性弱
- 关键字：知识平面、自主网络管理、LLM 智能体、跨域协作、多智能体
- 链接：https://arxiv.org/pdf/2611.07827

2003 年 Clark 等人提出了知识平面的构想：在网络之上设一层智能体，让它们共享关于网络状态的丰富信息，从而跨越各管理域协同管理互联网。

### Pacemaker: Keeping Training Fed in Long-Horizon Agentic RL via Progress-Driven Training-Rollout Co-Orchestration
- 出处：arXiv:2611.37166，提交 2026-11-27
- 你的标注：相关性弱
- 关键字：智能体强化学习、GRPO、训练-推演协同、长尾、资源编排
- 链接：https://arxiv.org/pdf/2611.37166

长程智能体强化学习在真实软件工程与多步工具使用上训练模型，按 GRPO 这类组相对算法，每次策略更新都要消费完整的采样组。交互深度与工具时延差异巨大，于是出现两级长尾：单个拖后腿的轨迹会卡住整组，各组完成时间又参差不齐，使训练间歇性断粮。

### Presage: Server-Aware Configuration and Predictive Scheduling for LLM Agent Serving
- 出处：arXiv:2611.36851，提交 2026-11-27
- 你的标注：相关性弱
- 关键字：LLM 智能体、服务系统、配置选择、预测调度、Pareto 采样
- 链接：https://arxiv.org/pdf/2611.36851

智能体把一次查询执行成由推理与工具调用阶段构成的依赖工作流，不同的 agent 与模型组合会带来不同的答案质量与资源需求。麻烦在于两重不确定性：配置的时延随服务器负载和模型驻留而变，阶段时长本身难以预知，加上阶段之间存在依赖，系统很难判断哪些 agent 即将完成、何时需要哪个模型。

### The Evaluation Substrate Matters: Benchmarking Multi-Agent Serving Substrates
- 出处：arXiv:2611.28671，提交 2026-11-21
- 你的标注：相关性弱
- 关键字：多智能体系统、服务底座、基准测试、KV 缓存压力、尾延迟
- 链接：https://arxiv.org/pdf/2611.28671

多智能体系统通常协调异构模型与工具来求解复杂任务，对可靠评估的需求随之增长。但即使模型、prompt 与任务不变，同一个工作流在一个服务环境里最快，换到另一个环境就可能失去优势，基准结果因此取决于工作流如何被执行。
