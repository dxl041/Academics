# MoE 与并行推理

专家并行、专家卸载、变长负载下的负载均衡、MoE 分布式推理的通信与拥塞。

> 本文件由 `_tools/11_directions.py` 维护，每周追加一节；同一篇论文只记录一次。

## 2026-12-05（新增 8 篇）

### Generalized Tensor Parallelism: Powering Trillion-Parameter LLM Training at 10+ EFLOP/s
- 出处：arXiv:2611.32057，提交 2026-11-24
- 你的标注：非常相关
- 关键字：广义张量并行、FSDP、all-gather 调度、MoE 预训练、弱扩展效率
- 链接：https://arxiv.org/pdf/2611.32057

预训练万亿参数级的模型，参数、优化器状态与激活远超单卡显存，分布式训练因此要同时满足每卡内存随 GPU 数缩减与 GPU 保持忙碌。现有方案总在一处妥协：数据并行复制参数，加卡也不减参数内存；张量并行通信昂贵；FSDP 每个 microbatch 都要为参数做聚集。

### Inference-Aware Congestion Control for Distributed MoE Inference
- 出处：arXiv:2611.32083，提交 2026-11-24
- 你的标注：非常相关
- 关键字：拥塞控制、MoE 分布式推理、消费者进度、QP 速率分配、加权 max-min
- 链接：https://arxiv.org/pdf/2611.32083

拥塞控制是低延迟数据中心通信的核心，但链路利用率与队列状态无法说明已交付的字节是否推进了应用。这在分布式 MoE 推理中尤为关键：集合通信共同满足多个 GPU 的依赖，计算可与通信重叠，卡住消费者的传输会随时间变化，消费者仍在计算时多给的带宽几乎无用。交换机看不到消费端进度，按链路拥塞分配速率就会把预算投向暂时无用的传输。

### A Per-Step Load-Balancing Engine for Expert-Parallel MoE Serving
- 出处：arXiv:2611.11402，提交 2026-11-08
- 你的标注：一般相关
- 关键字：专家并行、MoE 服务、负载均衡、线性规划松弛、解码步
- 链接：https://arxiv.org/pdf/2611.11402

在专家并行的混合专家模型服务中，一层要等组内负载最重的那张 GPU 完成才算结束；而 token 的路由结果在每个解码步都会变化，并集中落在少数专家上，于是组内预留的大部分 GPU 时间都耗在等待掉队者上。要挽回这部分时间，就必须在每个解码步的每一层重新决定，每个被复制的专家所接收的 token 应如何在它的多个副本之间划分。

### Accelerating Offloading-Based MoE Inference by Interleaving Concurrent Requests
- 出处：arXiv:2611.04794，提交 2026-11-03
- 你的标注：一般相关
- 关键字：混合专家模型、专家卸载、请求调度、提前执行、专家缓存
- 链接：https://arxiv.org/pdf/2611.04794

专家卸载让大规模混合专家模型得以在本地设备上运行，但常规批处理在取回缺失专家时会让 GPU 停下等待。常见补救是预取，即预测稍后会用到的专家，趁链路空闲提前搬运；预测不准则浪费带宽与显存。文章发现了一个反直觉的现象：当 GPU 显存中已经存在专家缓存时，预取可能反而有害，因为缓存中容纳的必要专家越多，对下一步专家选择的预测就越不准确。

### Analytical Modeling and Optimal GPU Provisioning for Disaggregated LLM Inference
- 出处：arXiv:2611.28760，提交 2026-11-21
- 你的标注：一般相关
- 关键字：分离式推理、prefill 与 decode 划分、容量模型、GPU 配置、vLLM
- 链接：https://arxiv.org/pdf/2611.28760

分离式推理把 prefill 与 decode 放在不同 worker 上，难点是给两个池分配合适的 GPU、实例与并行组：张量、数据与 MoE 专家并行都影响算力、权重存储、通信与可承受的请求并发。

### NanoCP: Taming Load Imbalance in Data-Expert Parallel Decoding under Variable-Length Workloads
- 出处：Proceedings of the 32nd …，2027
- 你的标注：一般相关
- 关键字：专家并行、动态上下文并行、KV Cache、负载均衡、MoE 推理
- 链接：https://dl.acm.org/doi/abs/10.1145/3845814.3850079

混合专家模型的服务系统普遍采用混合的数据-专家并行：专家并行把专家切分到多块 GPU 上扩容，数据并行在实例间复制注意力层以处理独立请求。

### Rimuru: Unified Memory Management for Modern LLM Serving via Elastic Expert Offloading
- 出处：arXiv:2610.40305，提交 2026-10-29
- 你的标注：相关性弱
- 关键字：统一内存管理、专家卸载、页表视图、MoE 服务、vLLM
- 链接：https://arxiv.org/pdf/2610.40305

现代 LLM 用庞大的模型权重与注意力状态挤压设备内存，在资源受限场景尤甚。现有系统为权重与状态分别预置内存，划定固定边界，无法跟随负载变化的需求：重载时状态容量不足会限制并发、压低吞吐，轻载时一块区域的空闲内存又无法挪给另一块；现代架构还引入布局与生命周期各异的异构张量，进一步增加管理难度。

### CaMFuzz: Testing Distributed Training Frameworks via Abundant Configuration–Model Interactions
- 出处：EuroSys 2027，2027
- 关键字：分布式训练框架、配置组合、模糊测试、混合精度、模型结构
- 链接：http://wingtecher.com/themes/WingTecherResearch/assets/papers/paper_from_27/CaMFuzz_eurosys_camera_ready.pdf

分布式训练框架要同时协调梯度同步、流水线调度与混合精度计算，并在多张 GPU 上训练用户自定义的模型结构，例如 Transformer、MoE 与 LoRA。这些机制各自带有大量配置参数，配置与模型结构之间还存在组合关系，许多缺陷只在特定组合下才会触发，靠人工枚举难以覆盖。
