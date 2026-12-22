# Layer-first Prefix KV Cache Loading for Low-latency Inference on Huawei CloudMatrix

> 分析对象：`LayerFirstKV.pdf`（arXiv:2612.05370v1，8 页）
> 逐段中英对照译文见 [`.pages/译文_中英对照.md`](.pages/译文_中英对照.md)（本文件不放逐段翻译）
> 标注约定：**【论文明确陈述】**＝原文/图表可直接读出；**【推论/我的判断】**＝我的机制推理或跨段推断。

---

## 论文一页版总结

### 基本信息

- **标题**: Layer-first Prefix KV Cache Loading for Low-latency Inference on Huawei CloudMatrix
- **来源**: arXiv 预印本（`arXiv:2612.05370v1 [cs.DC]`，2026-12-03，8 页）；**暂未标注投稿会议**（脚注自称 preliminary report）
- **作者与单位**

| 作者 | 单位 | 备注 |
|------|------|------|
| Runzhuo Gan | 电子科技大学（UESTC） | 第一作者 |
| Yuedong Xu（徐跃东） | 复旦大学 | 通讯作者，`ydxu@fudan.edu.cn`；脚注 1 说明研究在 Shenzhen Loop Area Institute 暑期实习期间完成 |

- **课题组**: Yuedong Xu 课题组 @ 复旦大学（论文为一篇 preliminary report，非正式会议论文）
- **致谢与资助**: **本文无 Acknowledgments 章节**。仅首页脚注 1 说明"preliminary report based on research conducted during a summer internship at Shenzhen Loop Area Institute"并给出通讯邮箱；无资助项目/编号、无计算资源致谢、无 Shepherd（预印本）、无 AI 使用声明（全文检索 `acknowledg|thank|fund|grant` 无命中）
- **图表**: 图 1–9，无表格

### 一句话标题
LayerFirstKV：层优先 KV 布局降低解码 TTFT

### 主要观点
- 前缀复用的瓶颈已从 prefill 计算转到 CPU→HBM 搬运；token-first 大块加载迫使 decode 等全部层到齐才开算，整段传输留在 TTFT 关键路径上。
- 逐层化的前提是低开销细粒度 H2D：直接拆 SDMA 反而更慢（157.0→192.8 ms），故改用 AIV 核 load/store + 层内融合 + 争用感知 block 数。
- 端到端收益条件苛刻：3,840-token 全块命中时逐层 AIV 仍慢于大块 SDMA（118.99 vs 113.19 ms），−11.4% 只在 6,912 token + 64 层跨层融合时成立。

### 摘要概述（100-150 字）
前缀复用的瓶颈已从 prefill 计算转到 CPU→NPU 搬运：token-first 大块布局须等各层到齐才解码，抬高 TTFT。作者在 CloudMatrix384 上改用 layer-first 布局逐层取数，以 AIV 核 load/store 替代 SDMA 搬小切片，配逐层预取；6,912-token 前缀下 P50 TTFT 降 11.4%。

### 四要素（各 ≤50 字）
1. **研究背景**：长上下文使 prefix KV-cache 复用普及，但 CPU→NPU 搬运成为 TTFT 瓶颈。
2. **要解决的问题**：decode 需等全部层 KV 到齐才能开算；逐层拆传输又被 SDMA 细粒度开销拖慢。
3. **现有方案不足**：token-first 大块布局与逐层执行错配；朴素逐层 SDMA 使 P50 TTFT 从 157.0 恶化到 192.8 ms。
4. **本文解决思路**：layer-first 布局 + AIV load/store 替代 SDMA（层内融合、争用感知 block 数）+ 逐层预取流水线。

### 章节结构
- §1 Introduction（含 Contributions）
- §2 Background and Motivation：2.1 Prefix KV-Cache Reuse / 2.2 Data Movement on CloudMatrix384 / 2.3 Motivation: Bulk transfer versus Layer-Wise Execution
- §3 Design：3.1 Overview / 3.2 Layer-Wise KV Organization / 3.3 AIV Load/Store Transfer / 3.4 Layer Pipeline Coordinator
- §4 Implementation
- §5 Evaluation：5.1 Benchmark Bandwidth / 5.2 SDMA Port Imbalance / 5.3 H2D Transfer Latency Comparison / 5.4 Mooncake Transfer-Stack Performance / 5.5 End-to-End TTFT
- §6 Conclusion；References [1]–[23]
- 无独立 Related Work 章节（相关工作散见 §1、§2.1）；无 Appendix；无 Acknowledgments

### AS-IS（研究背景 / 问题 / 现有方案的详细分析）

- **背景链**【论文明确陈述，§1、§2.1】：长上下文请求使 prefill 主导计算与延迟；共享前缀让这部分工作跨请求重复；prefix KV-cache 复用（Mooncake 把可复用 KV 存于 CPU DRAM 并可下探 SSD，按哈希寻址的分页块组织）省掉重复 prefill，但把关键路径移到 CPU→NPU 的数据搬运。
- **问题定量分解**【论文明确陈述，§2.1 式(1)】：`TTFT = control + KV load exposed + compute`。bulk loading 把"全层传输"整体放进 exposed 项；layer-wise loading 才能在第一层到达后把后层传输藏进 compute。
- **现有方案的错配**【论文明确陈述，§2.3】：Mooncake 的 token-first 粒度按模型规模与网络高效传输尺寸选取，把某 token block 在所有层上的 K/V 连续放置；这正是为大块 RDMA 优化的结果。decode 侧却逐层消费，只需要第 0 层就能开算，于是"等全部层"的屏障把后层加载无谓地放在关键路径上。
- **硬件前提**【论文明确陈述，§2.2】：CloudMatrix384 = 384 Ascend 910 NPU + 192 Kunpeng CPU；每节点 8 NPU / 4 CPU / 7 UB switch，全部挂同一 UB 平面，全局可寻址、非阻塞，可直接访问池化的 CPU DRAM 与 NPU HBM。SDMA 用专用 DMA 引擎（吃提交开销）；AIV 核可发 load/store 绕开 SDMA 启动开销，CPU buffer 可映射进设备地址空间（`aclrtHostRegister` + `ACL_RT_MEM_ATTR_VA_FLAG=1`）。
- **朴素逐层化的失败**【论文明确陈述，§2.3】：Qwen3-32B / TP8 / 3,840-token 前缀 = 480 MiB KV，64 层 × 8 rank = 512 个 rank-layer 组，每组由地址不必连续的 16 KiB 切片拼成；SDMA 的 runtime/driver/task-launch 固定开销被反复支付 → P50 warmstart TTFT 从 157.0 ms 升到 192.8 ms（反而更慢）。
- **补充诊断**【论文明确陈述，§5.2】：小 SDMA 请求的流量集中在少数 UB 端口，Jain 公平性指数在最小消息约 0.15、64 KiB 才 0.985、大请求趋近 0.997 —— 与"高聚合带宽"并不矛盾，说明大带宽数字掩盖了小请求的提交/调度代价。

### TO-BE（解决方案 / 效果 / 不足 + 高价值研究点）

- **方案三件套**【论文明确陈述，§3】：① Layer-Wise KV Manager 把一次前缀查找的结果复用到所有层，生成 layer-major 请求（请求内含 Store key + 最终 HBM 目的地）；② AIV Load/Store Transfer：对符合（等长、对齐、stride 规则）的本地 H2D 切片走 AIV，层内融合成一次 kernel 启动，块数按争用调节（孤立 16 KiB 测试 48 block，端到端 24 block）；③ Layer Pipeline Coordinator：默认预取窗口 1 层，顺序"提交 ℓ+1 / 计算 ℓ"，每层一次同步（而非每切片一次）。
- **实现**【论文明确陈述，§4】：CANN 9.1.0 / Mooncake 0.3.8.post1 / vLLM 0.19.1 / vLLM-Ascend 0.19.1rc1；改 vLLM-Ascend Store connector + 给 Mooncake 加映射 host buffer 与 AIV 路径；offload 与 reload 在同一 TP8 实例、同一份 INT8 页上做；计时前覆写 HBM，属纯搬运受控测量。
- **效果**【论文明确陈述】：单消息 AIV 在 64 B–8 KiB 更快、峰值 1.9×，但 16 KiB 单切片反而慢（22.68 vs 20.49 μs）；36 消息融合后 16 KiB 时 1.57×、峰值 13.6×、交叉点 ~28 KiB；Mooncake 传输栈 P50 45.303→24.837 ms（−45.2%）、P95 50.590→26.935 ms（−46.8%）；端到端 P50 TTFT：3,840 token 全块命中 bulk 113.19 / 逐层 SDMA 126.54 / 逐层 AIV 118.99 ms，6,912 token 逐层 SDMA 192.75→逐层 AIV 167.88 ms（−12.90%），6,912 token 跨层融合（64 层一次启动）159.77→141.53 ms（−11.42%）。
- **不足（我的归纳）**：单机单模型（Qwen3-32B/TP8）、12 轮配对、只报 P50；无并发 batch、无跨节点、无尾部指标；AIV 与计算的争用只有定性描述没有量化实验；block 数手调；3,840 全块命中时完整设计仍慢于 bulk 基线。
- **高价值研究点（我的判断）**：把"块数/窗口"等旋钮做成在线自适应（以层间气泡与向量核占用为反馈）；把 layer-first 加载推广到 PD 分离的跨节点场景（此时 RDMA 的固定开销又回来了，UB 的优势不再成立）；以及把"层内融合"与"逐层早可用"的语义边界讲清（一次 kernel 如何按层回报完成）。

---

## 0. 摘要（≤350 字）

KV-cache 管理是高效 LLM 服务的关键。随着上下文与模型规模增长，host→device 的 KV-cache 传输成为延迟瓶颈。传统系统采用为 scale-out 大块 RDMA 优化的 token-first 布局，要求所有层到达后才能推理，抬高 TTFT。本文利用 Huawei CloudMatrix384 的高带宽 UnifiedBus：把 KV-cache 重设计为 layer-first 布局使每层可独立取数，并用细粒度 AIV load/store 替代大块 SDMA（小消息延迟更低），从而预取早期层 KV、把后层传输与计算重叠。在 8-NPU 实例上服务 Qwen3-32B、前缀 6,912 token 时，P50 warmstart TTFT 比大块 SDMA 低 11.4%，表明协同设计 cache 布局与传输机制有效。

---

## 1. 引言（§1）

- **动机链**【论文明确陈述】：长上下文使 prefill 昂贵；共享前缀让这部分计算可复用（Mooncake 把 KV 放在 CPU 内存）；复用把关键路径从计算搬到 CPU→HBM 搬运；而 CPU→HBM 搬运可能主导 TTFT（用户最直接感知的延迟）。
- **token-first 的由来**【论文明确陈述】：RDMA 每次操作有固定 setup/completion 开销 → 偏好大块连续传输 → 对每个 token block 把各层 K/V 连续放置 [9]，一次或少数几次发完。
- **屏障**【论文明确陈述】：模型逐层消费、只需第 0 层即可开始，但大块路径要等全部层驻留 HBM。
- **机会**【论文明确陈述】：CloudMatrix384 的 UB 互连（非阻塞、超高带宽、低延迟、可直达池化 CPU/NPU 内存）降低了细粒度 CPU→NPU 访问代价，"逐层加载"才变得可行。
- **不能简单拆分**【论文明确陈述】：把一次 SDMA 拆成逐层会打碎为大量小消息、反复暴露提交/同步开销，且各层数据在 CPU 内存中不连续；实测朴素逐层 SDMA 比大块更慢。
- **答案与自我约束**【论文明确陈述】：改用 AIV 核 load/store（绕开 SDMA），层内融合摊薄 kernel 启动开销；但 AIV 占用 NPU 执行与访存资源、会与模型计算争用，故要选争用感知的 block 数（增加 block 加速加载但加剧干扰）。
- **贡献三条**【论文明确陈述】：① 瓶颈刻画（细粒度 KV 传输 + 大块设计与逐层执行的错配）；② Mooncake + vLLM-Ascend 协同改造（AIV 传输路径 + 按层组织调度）；③ 评测（13.6× 批量小消息、Mooncake P50 传输 −45.2%、6,912-token 前缀 TTFT −11.4%）。

> 精炼：引言的因果链很干净：前缀复用把瓶颈从 prefill 计算搬到 CPU→HBM 搬运 → 现有大块 RDMA/SDMA 设计在 decode 侧形成"等所有层"屏障 → UB 互连让逐层取数在经济上成立 → 但直接拆分 SDMA 反而更慢 → 所以真正的问题是"低开销细粒度 H2D 后端" → 答案是用 NPU 的计算核（AIV）做 load/store，并以 block 数作为与模型计算争用的调节旋钮。最有价值的是它自己承认"仅拆分 SDMA 更慢"，后续所有设计都为解决这一点服务。

---

## 2. 背景与动机（§2）

### 2.1 前缀 KV-cache 复用
- 自回归请求：prefill 对全部 prompt token 物化每层 K/V；decode 每步生成一个 token 并复用这些 K/V【论文明确陈述】。
- KV 占用随前缀长度与层数增长；重算长前缀＝重跑一次昂贵 prefill【论文明确陈述】。
- Mooncake：分离 prefill/decode 资源，池化闲置 CPU DRAM（SSD 为低层）为分布式 KV cache；Store 把 KV 分成哈希寻址的分页块、跟踪位置、提供批量搬运【论文明确陈述】。
- warm hit 时块在 CPU DRAM，必须先载入 decode NPU 的 HBM【论文明确陈述】。
- 式(1)：`TTFT = control + KV load exposed + compute`，control = 调度/前缀查找/传输编排【论文明确陈述】。
- 结论句：前缀复用省掉的是计算、省不掉的是加载；bulk 把全层传输放进 exposed 项，layer-wise 可在首层到达后把后层藏进计算【论文明确陈述】。

### 2.2 CloudMatrix384 上的数据搬运
- 384 Ascend 910 NPU + 192 Kunpeng CPU；每节点 8 NPU / 4 CPU / 7 UB switch，同挂一个 UB 平面；全局可寻址、非阻塞【论文明确陈述】。
- 两种机制：SDMA（专用 DMA 引擎，适合少数大传输摊薄提交开销）；AIV 核 load/store（绕开 SDMA 及启动开销，适合时延敏感小消息）。本地 H2D 可把 CPU buffer 映射进设备可见地址空间，由 AIV kernel 读→写 HBM【论文明确陈述】。

### 2.3 动机：大块传输 vs 逐层执行
- Mooncake 的 token-block 粒度按模型规模与网络高效传输尺寸选；token-first 把 token block 的 K/V 跨层连续放置【论文明确陈述】。
- CloudMatrix384 基线沿用大块组织：命中后用一次或少数几次大 SDMA 拷贝【论文明确陈述】。
- 量化：Qwen3-32B / TP8 / 3,840-token 前缀 = 480 MiB；8×64 = 512 个 rank-layer 组；切片 16 KiB 且地址不必连续；朴素逐层 SDMA 使 P50 从 157.0 ms 恶化到 192.8 ms【论文明确陈述】。
- 两难：bulk 摊薄开销但无法逐层消费；layer-wise 去掉屏障但需要低开销机制。所需三项能力：层感知组织、替代 SDMA 的低开销细粒度 H2D 路径、逐层流水线【论文明确陈述】。

> 精炼：§2 的骨架是三段递进。① §2.1 用 `TTFT = control + 暴露的 KV 加载 + compute` 指明"复用省掉的是计算、省不掉的是加载"，并交代 Mooncake Store 是哈希寻址的分页块、warm hit 时数据在 CPU DRAM。② §2.2 把硬件差异讲实：384 NPU/192 CPU、每节点 8/4/7、全挂 UB 平面、全局可寻址 → 本地 CPU→NPU 访问与 RDMA 本质不同；SDMA 吃提交开销，AIV 走计算核 load/store。③ §2.3 给出量化动机：3,840-token 前缀 480 MiB、512 个 rank-layer 组、16 KiB 不连续切片；朴素逐层 SDMA 让 P50 从 157.0 恶化到 192.8 ms。由此定义出三项能力，直接对应 §3 的三个组件。动机链是全文最有说服力的部分。

---

## 3. 设计（§3）

### 3.1 概览
- 目标：尽早交付被复用前缀的第 0 层、把后层加载藏到计算后；不改模型结果、不改 NPU 侧 KV-cache 布局【论文明确陈述】。
- 三组件：Layer-Wise KV Manager（按层分组的 Store key 与 HBM 目的地）、AIV Load/Store Transfer（搬一层 + 融合小拷贝）、Layer Pipeline Coordinator（提交/等待/预取）【论文明确陈述】。
- 端到端六步：前缀查找 → 为每层建有序请求 → 提交 Layer 0 → AIV 引擎搬到指定 HBM 目的地 → Layer 0 到达后模型开算并提交下一层 → 后层传输与前层计算重叠【论文明确陈述】。

### 3.2 层的 KV 组织
- 一次前缀查找的结果复用到所有层，生成 layer-major 请求序列；一个 layer-ℓ 请求含该层在所有命中 token block 上的 Store key 与其在分页 KV cache 中的目的地；请求完成即该层数据齐备【论文明确陈述】。
- 图 3：传统把匹配的所有层放一个请求；本设计每层一个请求，Layer 0 不必等后层【论文明确陈述】。
- 目的地由命中 block ID + 分页表推导；提交时机由 Coordinator 决定【论文明确陈述】。

### 3.3 AIV load/store 传输
- 符合条件的本地 H2D 拷贝走 AIV 读映射 CPU 内存、写 HBM（图 4 对比两路径）【论文明确陈述】。
- 层内融合：每切片一次 kernel 启动有重复开销，且图 7a 显示对 16 KiB 切片单次启动不划算 → 把一层内兼容小拷贝成批，一次启动处理多份逻辑拷贝；整层切片都入 HBM 才标记就绪，所以 Coordinator 每层只等一次【论文明确陈述】。
- 争用感知 block 预算：block 增加先加速、触及 CPU→HBM 带宽上限后收益很小，且留给模型执行的资源更少；孤立 16 KiB 测试用 48 block，端到端只用 24 block；取"刚好能藏住下一层传输"的最小 block 数；字节上限控单次时长，block 上限控占用资源【论文明确陈述】。

### 3.4 逐层流水线协调
- 保持层请求顺序、限制在飞层数；开算前提交 Layer 0 并按层填满预取窗口【论文明确陈述】。
- 执行第 ℓ 层前检查 batch 内每个命中请求的该层是否到达；否则只等第 ℓ 层未完成的传输；传输完成后提交下一个等待层并开始第 ℓ 层计算【论文明确陈述】。
- 窗口 = 1 时：提交 0 → 等 0 → 提交 1 并计算 0 → 提交 2 并计算 1；即 Load(ℓ+1) + Compute(ℓ)，仅在下一层未及时到达时等待【论文明确陈述】。

> 精炼：§3 的三组件与 §2.3 的三项能力一一对应，接口划分干净。Manager 只做重排：一次查找复用到所有层、请求改 layer-major、目的地由 block ID 与分页表推出——不动 NPU 布局、不改模型输出，因此能直接挂到 vLLM-Ascend 的 paged KV cache 上。AIV 后端做两件事：层内融合（每层一次启动代替每切片一次）+ block 预算（孤立测试 48、端到端 24，因为 block 抢向量核），取"刚好藏住下一层传输"的最小值。Coordinator 是标准窗口预取，默认窗口 1 层，等待粒度是层不是切片。设计里最关键的取舍是：明确放弃"每切片异步"，换取"每层一次同步"，把与计算的资源争用当作一等约束。

---

## 4. 实现（§4）

- 版本：CANN 9.1.0、Mooncake 0.3.8.post1、vLLM 0.19.1、vLLM-Ascend 0.19.1rc1；改 vLLM-Ascend 的 Store connector 支持逐层加载；给 Mooncake 加映射 host buffer 与 AIV 传输路径；端到端实验固定单个 TP8 实例（offload 与 reload 同实例）【论文明确陈述】。
- 本地 offload：每个 TP rank 用自己常驻 CPU 的 Store segment；冷前缀用一个不计时请求填充；保存逐层把 K/V 页从 HBM 写入本地 segment，直接拷原生 INT8 页不做重量化；计时前关闭 offload 并覆写 HBM KV buffer【论文明确陈述】。
- host 映射：`aclrtMallocHostWithCfg` 分配对齐 pinned buffer，`aclrtHostRegister` 映射进设备地址空间；分配时设 `ACL_RT_MEM_ATTR_VA_FLAG=1` 请求 host/device 虚拟地址一致，注册后再校验地址匹配，AIV kernel 才能用 Store 元数据里的源地址；SDMA 与 AIV 都从映射的 buffer 读【论文明确陈述】。
- 按层请求与调度：初始化时各 rank 的 KV worker 注册 HBM buffer 并记基址/块大小；命中时用 block key 构造每层 Store key 列表、用分页 block ID 算最终 HBM 目的地；后台线程对每层发 multi-buffer get，按 (request ID, layer index) 记完成【论文明确陈述】。
- 调度接入：generator 把传输队列接到 vLLM-Ascend 的逐层 hook，默认预取窗口 1 层；计算第 ℓ 层前等 (request, layer) 的完成记录，然后提交队列下一层再把控制权交回模型【论文明确陈述】。
- AIV 后端：Mooncake 通过 `localCopy()` 派发；AIV 后端把等长、对齐、源/目的 stride 规则的切片成组，一次启动处理一组或融合同层两个兼容组；kernel 把 64 字节拷贝单元分到各 AIV block，直写 KV worker 给的 HBM 地址；每次启动有字节与 block 上限，超限在大组内拆多次启动（ACL stream）；不满足映射/对齐要求者回落 Mooncake SDMA；整层切片到齐才算该层读完【论文明确陈述】。

> 精炼：§4 是"改了多少"的诚实交代：只改两处——vLLM-Ascend 的 Store connector（按层加载）+ Mooncake（映射 host buffer 与 AIV 路径），版本号写得具体。实现要点三：地址一致技巧（VA_FLAG=1 + 注册后校验）让 AIV kernel 直接用 Store 元数据里的源地址；逐层请求由后台线程 multi-buffer get、按 (request ID, layer) 记完成，再由 generator 接进逐层 hook（默认窗口 1 层）；AIV 只吃等长/对齐/规则 stride 的切片，其余回落 SDMA。实验设定也要注意：offload 与 reload 在同一 TP8 实例、同一份 INT8 页上做，计时前覆写 HBM，属"纯搬运延迟"的受控测量。

---

## 5. 评测（§5）

- **设置**：单个 Qwen3-32B 实例跑在 8 个 Ascend NPU die 上（TP8），复用 host 内存中的前缀 KV；三基线：Bulk SDMA / Layer-wise SDMA（用本文逐层组织与调度但仍走 SDMA）/ 完整设计（AIV）；模型、请求、字节数、HBM 目的地都不变【论文明确陈述】。
- **5.1 带宽标定**：CloudMatrix384 为双 die Ascend 910C 封装，官方每 die 单向节点内带宽 NPU-NPU 读 167 / 写 137 GB/s，NPU-CPU 读 151 / 写 110 GB/s【论文明确陈述】。实测（不同封装的两个 die）读 164.4 / 写 137.6 GB/s（差 1.6% / 0.4%）；聚合双向 269.6 / 248.8 GB/s（对官方 270.1 / 250.0，差 0.2% / 0.5%）→ 先排除"环境偏弱"【论文明确陈述】。
- **5.2 SDMA 端口不均衡**：一个逻辑 NPU-NPU 读拆四条 SDMA stream、每尺寸 20 次试验取 modal 端口向量；小请求集中少数端口，Jain 指数最小消息约 0.15 → 64 KiB 0.985 → 大请求趋近 0.997【论文明确陈述】。作者强调这只是 SDMA/UB 调度的诊断，不能替代 §5.3 的 CPU-NPU 延迟测量【论文明确陈述】。
- **5.3 H2D 延迟**（每尺寸扫 blockDim，取中位延迟最低者）【论文明确陈述】：
  - 单消息：AIV 在 64 B–8 KiB 更快，峰值 1.9×；**16 KiB 单切片反而慢**（22.68 vs 20.49 μs）→ 一一替换 SDMA 不够。
  - 36 消息：SDMA 36 次拷贝/4 stream，AIV 全部 36 条描述给一次启动；16 KiB 时 154.05 vs 242.56 μs（1.57×），一直快到期 26 KiB，28 KiB 附近交叉，峰值 13.6×。
- **5.4 Mooncake 传输栈**（保留完整本地拷贝路径，只换 H2D 后端；每层 64×16 KiB=1 MiB/rank，64 层共 64 MiB/rank；含 API、切片元数据、派发、后端执行、完成）【论文明确陈述】：P50 45.303→24.837 ms（−45.2%）、P95 50.590→26.935 ms（−46.8%）、均值 45.600→24.725 ms；作者声明该数字不能直接映射到 TTFT。
- **5.5 端到端 TTFT**（Qwen3-32B，INT8 C8 KV，TP8；3,840-token 前缀 = 30 block、480 MiB、每 rank-layer 60 个 16 KiB 切片；12 轮配对、关日志、P50）【论文明确陈述】：

| 场景 | Bulk SDMA | Layer-wise SDMA | Layer-wise AIV | Cross-layer AIV |
|---|---|---|---|---|
| 3,840 全块命中 | 113.19 ms | 126.54 ms（+11.8%） | 118.99 ms（较逐层 SDMA −5.96%） | — |
| 6,912 全块命中 | 未单列（基线） | 192.75 ms | 167.88 ms（−12.90%） | 141.53 ms（自 159.77，−11.42%） |
| 30 块 + 余 128 token | 388.87 ms | — | 369.09 ms（−5.09%） | — |

- 一致性检查：每个被测 prompt 开/关前缀缓存生成文本完全相同；两个全块命中请求都要重载 512 个 rank-layer 组的 KV【论文明确陈述】。

> 精炼：§5 层次是"先证明环境可信 → 再证明机制有效 → 再给端到端收益"。§5.1 用实测带宽（164.4/137.6 GB/s，与官方差 1.6%/0.4%）排除环境质疑；§5.2 提供新证据——小 SDMA 请求流量只落少数 UB 端口（Jain 0.15→0.985），解释"高聚合带宽 + 高提交开销"何以并存，作者也明确它只是诊断；§5.3 是关键转折：16 KiB 单切片 AIV 反而慢（22.68 vs 20.49 μs），只有 36 条融合进一次启动才有 1.57×~13.6×，交叉点 ~28 KiB → "融合"是必需品；§5.4 只换 H2D 后端即得 P50 −45.2%、P95 −46.8%。§5.5 有需要留意的裂缝：3,840 全块命中时逐层 AIV（118.99 ms）仍慢于 bulk SDMA（113.19 ms）约 5.1%，−11.4% 的 headline 来自 6,912 token + 64 层跨层融合这一最强配置。另注意"覆盖 3,840-token 前缀并计算剩余 128 token"的 388.87→369.09 ms 是含新 token prefill 的另一种负载，与全块命中不可混用。

---

## 6. 结论（§6）

- 方法：layer-first 前缀 KV-cache 加载 + 用 AIV load/store 优化 Mooncake 本地 H2D 路径（CloudMatrix384）【论文明确陈述】。
- 机制：每层到达即开始计算，后层加载与计算重叠【论文明确陈述】。
- 三个数字：Mooncake P50 H2D 传输延迟 −45.2%；Qwen3-32B/6,912-token 前缀 P50 warm-start TTFT 对 Bulk SDMA −11.4%、对 Layer-wise SDMA −12.9%【论文明确陈述】。

> 精炼：结论只有三句：方法（layer-first 加载 + AIV load/store 改造 Mooncake 本地 H2D）、机制（每层到达即算、后层与计算重叠）、三个数字（H2D P50 −45.2%；TTFT −11.4% vs Bulk SDMA / −12.9% vs Layer-wise SDMA，均 6,912-token 前缀）。结论未重复微基准的 13.6×，也未提 3,840-token 下逐层 AIV 仍慢于 bulk SDMA 的事实——读时需自己补上。

---

## 9. 深度分析（我的判断，非原文）

1. 贡献不在 layer-first 布局，而在把 H2D 后端从 DMA 引擎换成通用 AIV 核，两个旋钮：层内融合摊薄启动开销、block 数平衡向量核争用；只改传输引擎与 vLLM hook 即可复制。【推论/我的判断】
2. 评估面窄：单机单模型 TP8、12 轮配对、只报 P50，无并发、跨节点与尾部；−11.4% 仅 6,912 token 加跨层融合时成立，3,840 全块命中时逐层 AIV 反慢 5.1%。【推论/我的判断】
3. §3.3 承认 AIV 与计算争用向量核，但无干扰量化实验，block 数手调；§2.3 的 157.0→192.8 与 §5.5 的 113.19→126.54 口径不一致（192.75 属 6,912），需核对。【论文明确陈述】
