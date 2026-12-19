# AI 集群互联与集合通信

集合通信算法、张量/专家并行下的通信调度、跨数据中心训练与重路由、可重构光交换。

> 本文件由 `_tools/11_directions.py` 维护：只收你在 03/04 里勾了「收录到研究方向」的论文，每篇只归最相关的一个方向，每周追加一节；条目直接拷自 03/04（来源/第一作者/通信作者/关键字/链接 + 分段介绍）。

## 2026-12-05（新增 1 篇）

### Generalized Tensor Parallelism: Powering Trillion-Parameter LLM Training at 10+ EFLOP/s
- 来源：arXiv:2611.32057
- 第一作者：Shiqing Fan（英伟达）
- 通信作者：Shiqing Fan、Deepak Narayanan、Vijay Anand Korthikanti（英伟达，Megatron-LM / Megatron-Core 团队）
- 相关性：非常相关
- 关键字：广义张量并行、FSDP、all-gather 调度、MoE 预训练、弱扩展效率
- 链接：https://arxiv.org/pdf/2611.32057

**背景**：万亿参数级 LLM 预训练同时受限于单卡显存与吞吐：数据并行复制参数，张量并行与 FSDP 在每个 microbatch 都要通信激活或参数，流水并行则在填充与排空阶段让 GPU 空转。

**问题**：这些手段各自把代价推给另一方：通信量、显存占用与空转时间只是在不同并行维度之间转移，现有方案因此总要在显存与吞吐之间取舍，规模继续放大时两边都难以同时守住。

**方案**：GTP 指出对线性层而言，数据、张量、序列、上下文并行与 FSDP 其实是同一框架的特例——每层参数与激活都可切分，并可选择在使用前通过 all-gather 重新物化；关键差别是 GTP 把参数 all-gather 视为矩阵乘某个输入上的可选预处理，而非像 FSDP 那样放在整个 Transformer block 之前。这一视角同时让每卡参数与激活显存随卡数近似线性下降，因此能按 GEMM 而不是按 block 调度 all-gather，发得足够早以掩盖通信、又足够晚以限制显存峰值。

## 2026-12-12（新增 1 篇）

### Decode Token Parallelism: Memory-Efficient Distributed Attention Parallelism for Scalable LLM Decoding
- 来源：arXiv:2611.13293
- 第一作者：Susav Shrestha（英伟达）
- 通信作者：Susav Shrestha（英伟达，sshrestha@nvidia.com；论文标注 Correspondence）
- 相关性：一般相关
- 关键字：解码并行、KV缓存、长上下文、专家并行、吞吐优化
- 链接：https://arxiv.org/pdf/2611.13293

**背景**：大模型服务要在高并发、长上下文下兼顾吞吐与响应：连续批处理把权重读摊薄到多个请求，但数百亿参数模型的权重已占去大部分显存，KV 容量有限。decode 阶段稠密层（投影、MLP）只处理新 token，权重读可在 batch 内共享，适合留在单机 NVLink 域；注意力却要为每个活跃请求读一遍变长的 KV 缓存。

**问题**：增大 batch 提升稠密计算效率，也抬高 KV 需求，让更多请求无法驻留。根源是权重读按 batch 摊薄，而注意力开销随每个请求的 KV 缓存增长。

**现有不足**：现有并行各有取舍：数据并行复制权重、压缩聚合 KV 容量；张量并行超过 KV 头数后复制 KV 头，跨节点后稠密 all-reduce 走上慢速网络；DCP 沿序列切分 KV 但需跨节点合并部分注意力结果；流水并行把注意力限定在一个 stage；注意力与 FFN 分离使权重设备贡献不出 KV 容量。

**方案**：作者提出解码 token 并行（TKNP）：单份模型按均衡层块分布到各节点，持有该层块的活跃根节点用节点内张量并行替全 batch 算投影与 MLP，各节点用本地 KV 缓存为自己请求算注意力；跨网只传当前 token 激活，稠密 all-reduce 留在 NVLink，注意力无需合并部分结果，KV 容量随层块拉平。
