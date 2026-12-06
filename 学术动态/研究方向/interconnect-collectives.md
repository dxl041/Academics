# AI 集群互联与集合通信

集合通信算法、张量/专家并行下的通信调度、跨数据中心训练与重路由、可重构光交换。

> 本文件由 `_tools/11_directions.py` 维护，每周追加一节；同一篇论文只记录一次。

## 2026-12-05（新增 19 篇）

### Breaking Temporal Symmetry in Collective Communication Algorithms
- 出处：ACM HotNets 2026 (25th Workshop on Hot Topics in Networks)，2026
- 你的标注：非常相关
- 关键字：集合通信、时间对称性、调度、分布式训练、HotNets
- 链接：https://conferences.sigcomm.org/hotnets/2026/pdf/hotnets26-final169.pdf

分布式机器学习的集合通信算法继承自 HPC，其代价模型普遍假设“每个 rank 在算法调度要求的时刻都恰好准备好通信”。但真实训练里各 rank 的进度并不对齐：前一步计算耗时不同、网络排队时延不同、GPU 争用不同，于是理想调度与真实执行之间出现持续的时间错位，算法被迫等待最慢的一方。

### Generalized Tensor Parallelism: Powering Trillion-Parameter LLM Training at 10+ EFLOP/s
- 出处：arXiv:2611.32057，提交 2026-11-24
- 你的标注：非常相关
- 关键字：广义张量并行、FSDP、all-gather 调度、MoE 预训练、弱扩展效率
- 链接：https://arxiv.org/pdf/2611.32057

预训练万亿参数级的模型，参数、优化器状态与激活远超单卡显存，分布式训练因此要同时满足每卡内存随 GPU 数缩减与 GPU 保持忙碌。现有方案总在一处妥协：数据并行复制参数，加卡也不减参数内存；张量并行通信昂贵；FSDP 每个 microbatch 都要为参数做聚集。

### LinkPass: Transparent RDMA Link Failover and Recovery for Collective Communication
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：非常相关
- 关键字：RDMA、链路故障、故障切换、集合通信、AI 集群
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100d416/2lkuHyBLjKU

高带宽 AI 集群里的光链路容易因温度、振动、灰尘等因素失效：有的链路会短暂断开后恢复，有的直接坏掉，还有一类“灰度故障”——表现为间歇性丢包，最容易被误判成拥塞。对集合通信而言，一条链路出问题就会让整个集合操作卡住或反复重传，训练任务随之停摆。

### ATP: Workload-Adaptive Scheduling for Goodput-Optimized Tensor-Parallel LLM Serving with PD Disaggregation
- 出处：Proceedings of the 2026 …，2026
- 你的标注：一般相关
- 关键字：LLM 服务、goodput 优化、张量并行、P/D 分离、双时间尺度调度
- 链接：https://dl.acm.org/doi/full/10.1145/3828523.3857038

在线大模型服务要同时满足首 token 时延与 token 间隔两个目标，在此约束下提高利用率，就是优化同时满足两者的请求完成率，即 goodput。麻烦在于，交互式、智能体与长文档负载高度偏斜且随时间变化，静态的并行度配置与固定的 P/D GPU 划分都会在负载漂移时失效。

### An Experimental Testbed for Joint CCL Re-optimization and WAN Re-routing in Cross-Datacenter Training
- 出处：Proceedings of the 2nd …，2026
- 你的标注：一般相关
- 关键字：跨数据中心训练、集合通信、广域网重路由、测试床、带宽波动
- 链接：https://re.public.polimi.it/handle/11311/1333956

跨数据中心训练依赖广域网上的集合通信，而广域链路的可用容量随时间波动，固定不变的通信方案难以持续高效。理想的做法是让集合通信库重新优化通信算法与拓扑，同时让广域网重新选路，两者协同动作，但这需要可复现的实验环境来验证。

### Config But Verify! ReGeNet: A Reflective Multi-Agent Framework for Multimodal Intent-Based Networking
- 出处：arXiv:2611.36629，提交 2026-11-26
- 你的标注：一般相关
- 关键字：意图驱动网络、多模态 LLM、自验证循环、拓扑理解、多智能体
- 链接：https://arxiv.org/pdf/2611.36629

企业环境中的通信网络工程既复杂又容易出错，一处配置失误或被忽略的拓扑变更，就可能中断业务运行并引入安全风险。

### Minimizing Optical Circuit Reconfigurations for Concurrent Collectives
- 出处：arXiv:2611.34759，提交 2026-11-25
- 你的标注：一般相关
- 关键字：光电路交换、集合通信、重配置开销、二分图匹配、联合调度
- 链接：https://arxiv.org/pdf/2611.34759

光电路交换能在 GPU 集群中提供高带宽的点对点电路，但每个光端口同一时刻只连一个对端，重新配置连接会打断正在进行的传输。大模型训练中，这些端口被许多通信域共享，每个域各跑一份集合通信实例，即一个 CCL kernel，且常常有多个 kernel 同时执行同一种集合通信。

### NUMA-Torch: Compiler-Driven NUMA-Aware LLM Prefill on Multi-Socket CPUs
- 出处：arXiv:2611.07105，提交 2026-11-04
- 你的标注：一般相关
- 关键字：NUMA 感知、TorchInductor、张量并行、prefill、多路 CPU
- 链接：https://arxiv.org/pdf/2611.07105

大模型参数无法留在片上缓存时，多路 CPU 的 prefill 吞吐受可持续 DRAM 带宽而非峰值浮点性能限制。标准 PyTorch 编译路径 TorchInductor 分配权重时不看 NUMA 拓扑，内存 bank 与计算核的亲和性被忽略，相当比例权重访问穿越插槽间互连，削减每个插槽带宽。

### Occamy: A Semi-Oblivious Reconfigurable Datacenter Network
- 出处：arXiv:2611.29714，提交 2026-11-22
- 你的标注：一般相关
- 关键字：可重构数据中心网络、光电路交换、半无感知、簇级需求聚合、成本性能权衡
- 链接：https://arxiv.org/pdf/2611.29714

云应用让数据中心流量指数增长，数万台服务器之间需要拍比特级连接，而交换芯片逼近摩尔定律极限，Clos 分组交换的成本与复杂度难以为继；光电路交换以可重构光路省去电交换环节，降低成本和功耗。难点在配置：按流或源目的对匹配细粒度需求的方案，面对云负载中不可预测的短时突发需要很长的控制回路；完全无需求感知的方案又要求全互联，抵消成本优势。

### A Workload-Derived Contract for Reconfigurable Rack-Scale AI/HPC Fabrics
- 出处：SC26 Workshops (SC26-W)，2026
- 你的标注：相关性弱
- 关键字：机架级互联、可重构网络、工作负载契约、资源域、AI/HPC
- 链接：https://www.computer.org/csdl/proceedings-article/sc-w/2026/122100d424/2lkuHzfdyPS

当前机架级 AI/HPC 系统依赖静态划分的资源域和通信域，无法随工作负载需求动态调整；而生产 trace 又很少直接暴露“性能下界”“完成边界”这类可供网络重配置决策使用的信息，运维只能凭经验预留余量。

### Argus: Hardware-Software Co-Scaling of Tensor Parallelism for Efficient LLM Training
- 出处：Proceedings of the 32nd …，2027
- 你的标注：相关性弱
- 关键字：张量并行、LLM 训练、软硬件协同设计、无交换机 chiplet、内存带宽
- 链接：https://dl.acm.org/doi/abs/10.1145/3845814.3850081

训练大模型需要跨数千块 GPU 的混合并行，而张量并行——把大权重张量切开——在实践中始终停留在较小的并行度，受制于硬件与软件的可扩展性。并行度受限迫使系统加深流水并行或扩大数据并行，各自带来额外低效，还推高显存带宽需求。Argus 因此主张可扩展张量并行，让并行度随模型隐藏维度增长，并从硬件与软件两侧协同设计。

### Decode Token Parallelism: Memory-Efficient Distributed Attention Parallelism for Scalable LLM Decoding
- 出处：arXiv:2611.13293，提交 2026-11-09
- 你的标注：相关性弱
- 关键字：解码并行、KV 缓存容量、注意力归属、层块分布、长上下文服务
- 链接：https://arxiv.org/pdf/2611.13293

高并发、长上下文地服务大模型，需要随解码池扩张的 KV 容量与注意力量，现有并行策略只能在二者间取舍：数据并行复制权重、限制 KV 容量；张量并行在模型的 KV 头数处无法继续扩展注意力，还把稠密集合通信推过节点；解码上下文并行靠切分序列找回容量，却增加跨节点聚合部分注意力结果。

### GeneCCL: Towards Collective Communication Synthesis using Genetic Algorithms
- 出处：… of the 21st Asian Internet Engineering …，2026
- 你的标注：相关性弱
- 关键字：集合通信、遗传算法、调度合成、AllToAll、可扩展性
- 链接：https://dl.acm.org/doi/abs/10.1145/3858062.3858407

集合通信可占据分布式训练的大部分时间，调度又高度依赖互连拓扑。TE-CCL 是先进的精确合成器，把调度建模为多商品流问题，但随 GPU 数增加，求解规模迅速失控。GeneCCL-base 改走启发式：遗传算法为每个数据块搜索路由，确定性解码器分配传输时刻。

### HybridFaaS: Efficient GPU Serverless via Hybrid Autoscaling
- 出处：Proceedings of the 2026 ACM SIGOPS …，2026
- 你的标注：相关性弱
- 关键字：GPU 无服务器、自动扩缩容、模型换入换出、张量并行、尾延迟
- 链接：https://dl.acm.org/doi/pdf/10.1145/3828523.3857036

无服务器计算因简单、自动扩缩与细粒度计费而被广泛采用，但基于 GPU 的无服务器框架往往直接沿用面向 CPU 的设计，在机器学习推理上暴露出低效。具体而言，在 CPU 上颇为有效的保活策略，到了 GPU 上因硬件被刚性绑定而不再合适；基于副本的扩缩容虽然灵活，却带来可观的显存开销与频繁的模型换入换出，模型越大问题越被放大。

### Provisioning Networks for AI Supercomputers: A Trace-Driven Study of Performance Sensitivity at Unprecedented Scale
- 出处：arXiv:2610.41700，提交 2026-10-30
- 你的标注：相关性弱
- 关键字：AI 超算、互连网络、轨迹驱动分析、线性规划、性能敏感性
- 链接：https://arxiv.org/pdf/2610.41700

AI 负载运行在超算上，使互连网络的性能成为首要设计约束，可仅凭硬件规格与微基准，无法判断真实负载会如何响应延迟、带宽与抖动的变化，网络该配多快、钱该花在哪里缺少依据。文章因此开展轨迹驱动的网络敏感性研究，覆盖规模最大到 4096 张 GPU 的训练与推理负载。

### Starscream: Reimagining LLM Sharding on AMD Instinct GPUs with GPU Partitioning
- 出处：arXiv:2611.15951，提交 2026-11-11
- 你的标注：相关性弱
- 关键字：GPU 分区、chiplet、NUMA、张量并行、AMD Instinct
- 链接：https://arxiv.org/pdf/2611.15951

GPU 为满足算力需求越做越大，非均匀访存特征愈发明显；chiplet 是做大 GPU 又缓解良率约束的现实路径，AMD Instinct MI300X 采用多 die 设计并提供 GPU 分区，可把一块物理 GPU 分成多个带 NUMA 感知内存域的逻辑设备。

### CaMFuzz: Testing Distributed Training Frameworks via Abundant Configuration–Model Interactions
- 出处：EuroSys 2027，2027
- 关键字：分布式训练框架、配置组合、模糊测试、混合精度、模型结构
- 链接：http://wingtecher.com/themes/WingTecherResearch/assets/papers/paper_from_27/CaMFuzz_eurosys_camera_ready.pdf

分布式训练框架要同时协调梯度同步、流水线调度与混合精度计算，并在多张 GPU 上训练用户自定义的模型结构，例如 Transformer、MoE 与 LoRA。这些机制各自带有大量配置参数，配置与模型结构之间还存在组合关系，许多缺陷只在特定组合下才会触发，靠人工枚举难以覆盖。

### Exploring Distributed Training Architectures: From Foundational Machine Learning to Large Language Models
- 出处：个人主页综述 PDF（未标注发表出处），2026
- 关键字：分布式训练、并行策略、大语言模型、系统综述、通信优化
- 链接：https://marcofasoli.com/DML_survey.pdf

过去十年，深度学习在自然语言处理、计算机视觉与自动驾驶等方向取得显著成功，其背后是模型参数与训练数据规模的持续增长。单张加速器已无法容纳这样的训练负载，分布式训练从可选优化变成了必需品，围绕并行划分、通信调度与容错恢复形成了一整套工程体系。

### VEDRFOLNIR: Diagnosing RDMA Network Performance Anomalies in Collective Communications
- 出处：未标注
- 关键字：RDMA、集合通信、性能异常诊断、大模型训练、网络可观测性
- 链接：https://zhangmenghao.github.io/papers/TON2026-Vedrfolnir.pdf

大语言模型的训练依赖集合通信，节点之间通过 RDMA 网络互联以获得高吞吐与低时延；一次 all-reduce 或 all-to-all 的性能直接决定整个训练任务的效率。RDMA 网络难免出现性能异常，而这类异常发生在集合通信路径上时会同时拖慢所有参与节点，端到端指标只能看到整体变慢，很难判断问题出在网络、网卡还是通信库。
