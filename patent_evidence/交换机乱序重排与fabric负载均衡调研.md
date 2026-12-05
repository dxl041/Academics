# 交换机侧（网络侧）数据包重排方案调研

**聚焦范围：重排（reordering / reassembly / resequencing）在交换机/网络设备内完成，端侧网卡无需乱序处理能力。**
端侧（NIC/DPU）重排方案（NVIDIA Spectrum-X、UEC、华为 NPLB-ER、新华三 SprayLink、锐捷 RALB、AWS SRD 等）不在本报告范围，仅在附录列出以划清边界。

调研日期：2026-11-25/26。核实标记：✅ 已直接抓取原始来源原文确认；🟡 多来源交叉印证（官方 URL 存在但反爬/需账号，或媒体一致报道）；⚠️ 单一来源未验证。

---

## 1. 产品级 / 商用方案（网络侧重排）

### 1.1 Broadcom Jericho3-AI —— 目的 Leaf 信元重组 ✅
- 官方新闻稿 2023-04-18（investors.broadcom.com）：帧切成**等长信元、携带序列号**（标记帧首/帧尾）喷洒到所有链路；**目的端 Leaf 交换机将信元重组为帧** —— 乱序重组完全在网络侧完成；
- 端到端调度 + 信用机制（接收侧交换机在目的 GPU 就绪时才授信）；Ramon ASIC 作 Spine；28.8Tb/s/芯片；单集群 32,000 GPU @ 800G；Zero-Impact Failover <10ns；
- 来源：[Broadcom 新闻稿](https://investors.broadcom.com/news-releases/news-release-details/broadcom-unveils-industrys-highest-performance-fabric-ai)、[Packet Pushers 深度解读](https://packetpushers.net/blog/a-look-at-broadcoms-jericho3-ai-ethernet-fabric-schedules-credits-and-cells/)、[ServeTheHome](https://www.servethehome.com/broadcom-jericho3-ai-ethernet-switch-launched-saying-nvidia-infiniband-is-bad-for-ai/)

### 1.2 Meta DSF（基于 Jericho3-AI/Ramon3 的 Disaggregated Scheduled Fabric）🟡
- Meta 已在其 AI fabric 部署调度式 fabric：入口切片为定长信元 → 轮询喷洒到 fabric 卡 → **出口重组成帧**，避免哈希不均与 RDMA 乱序；信用/VOQ 流控；
- 拓扑：RDSW（leaf，Jericho3-AI）、FDSW（spine，Ramon3）、SDSW（二级 fabric）；L1 zone ≈ 4.6K 800G GPU，4 zone ≈ 18K GPU/楼；
- 来源：[@Scale Networking 2025 "Scaling AI Network with DSF"](https://confpad.io/conferences/scale-networking-2025/scaling-ai-network-with-dsf)、[OCP 2025 Meta 演讲](https://hoti.org/assets/slides/2025_08_21_day2_Afternoon_Meta_sponsor_talk.pdf)、[中文解析](http://mp.weixin.qq.com/s?__biz=Mzg2NDUxNTk1NA==&mid=2247487780&idx=1&sn=c9b6c9f92c3c83ec625049b382dc6695)

### 1.3 中国移动 GSE —— 目的 GSP 做 PKTC 级排序 ✅
- **白皮书**（2023-05，英文版 PDF 已直接抓取）：
  - PKTC（报文容器）：定长逻辑虚拟容器为转发/负载均衡最小单位；"**属于同一报文容器的数据包被负载均衡到唯一路径转发**"（容器内保序），不同容器可走不同路径（容器间允许乱序）；
  - **乱序重排在网络侧**："报文到达目的 GSP 设备后，**先在 PKTC 级别排序**，再经转发表……最终发送给计算节点"（§3.2.3 Traffic Sorting Mechanism 原文）；
  - 容器长度设定受"芯片转发能力与**解乱序能力**"约束，取尽可能短；
  - DGSQ：接收侧授权 + 动态队列调度，从源头抑制拥塞；FEC 误码事前故障感知 + O 码快速通告。
- **行标**：YD/T 6991-2026《全调度以太网总体技术要求》（2026-09-01 实施）：目的 GSP 进行**容器间排序恢复报文顺序**、**通过超时机制处理乱序**；负载均衡支持逐路径轮询/随机/按拥塞状态（[标准页](https://www.instrument.com.cn/download/shtml/1413814.shtml)、[解读](http://mp.weixin.qq.com/s?__biz=MjM5MDM1OTQ0NQ==&mid=2453537638&idx=1&sn=6450c84f8a498240e7886fe5bcea4bbb)）🟡
- **商用**：哈尔滨智算中心 1.8 万卡（6.9 EFLOPS，2024-08-30 投产）GSE 1.0 首次规模商用，训练通信时间占比缩短 20%+（[中国通信网](https://www.cei.cn//defaultsite/s/article/2024/09/19/4b4ff607-90387d3c-0192-07a0b2ef-55e2_2024.html)、[国资委](http://www.sasac.gov.cn/n2588025/n2588119/c33547233/content.html)）✅
- 白皮书英文版：[PDF](https://regmedia.co.uk/2024/11/26/china_mobile_gse_whitepaper.pdf)（已抓取）；中文版：[cmri.chinamobile.com](http://cmri.chinamobile.com/wp-content/uploads/2023/05/%e5%85%a8%e8%b0%83%e5%ba%a6%e4%bb%a5%e5%a4%aa%e7%bd%91%e6%8a%80%e6%9c%af%e6%9e%b6%e6%9e%84%e7%99%bd%e7%9a%ae%e4%b9%a6-1.pdf)

### 1.4 中兴 GSE 产品（N2N = 纯网络侧模式）✅
- 《GSE 关键技术及产品实现》（中兴通讯技术 2025 年第 4 期，已直接抓取）：
  - "属于同一个报文容器的数据包被标记为相同的容器标识，**沿着相同路径转发，以保证同属于一个报文容器的数据包保序传输**"（原文）；
  - **GSF 从无状态改为有状态转发**：选路需参考同容器前序报文的选路结果（多端口 RAM 状态同步）—— 网络侧保序的硬件实现细节；
  - DGSQ 接收侧授权精细反压；FEC 事前故障感知（[文章](https://www.zte.com.cn/china/about/magazine/zte-technologies/2025/4/3/8.html)）
- **业界首款全面支持 GSE 的 51.2Tbps 盒式交换机**（2026-11-12 中国移动网络大会发布，官方新闻稿已直接抓取）：两层单平面 16K 400GE GPU 集群（成本较三层 RoCE -40%），多平面最大 128K GPU；PKTC 等长容器均匀喷洒、整网吞吐率 >95%；**GSE N2N（网络侧实现，兼容标准 RoCEv2 网卡、无需换网卡）与 E2E 双模式**（[新闻稿](https://www.zte.com.cn/china/about/news/20261112C1.html)）
- ZXR10 5960X-HN：51.2T 单芯片、600ns 时延，支持 GSE E2E/N2N 与 UEC（[产品页](https://www.zte.com.cn/china/product_index/ip_network/item03/zxr10-5960x-hn/zxr10-5960x-hn.html)）🟡

### 1.5 新华三 DDC（S12500AI）—— 网络侧信元重组、无需网卡重排 ✅
- 官方技术博客 2025-08-04（已直接抓取）：
  - "数据流切割为标准化的等长信元……到达目的地后，系统将分散的信元**完美重组**"（原文）；
  - "与 IB 相比，**DDC 技术在网络侧重组数据报文，无需网卡支持硬件报文重组功能**，实现了多品牌网卡的兼容"（原文）；
  - 逐包喷洒因包长不一无法理想均衡，信元等长切片实现 100% 负载分担；Tolly 验证有效带宽较 ECMP 最高提升 107%；
  - 架构：NCP（网络处理单元）切片/重组 + NCF（网络交换单元）信元转发，分布式协同、BGP 开放互操作（[博客原文](http://www.h3c.com/cn/Service/Technical_Blogs/Blog/DataCenter/202508/2610534_30005_0.htm)）
- S12500AI 系列（DDC）产品页：[科创中国](https://www.kczg.org.cn/fruit/detail?id=724736) 🟡

### 1.6 华为 DCP/AICN —— 网络侧逐包均衡：STOR 打序列号 + DTOR 重排窗口 ✅
- 《华为研究》2025-07（149 页 PDF 已直接抓取，[原文](https://www-file.huawei.com/admin/asset/v1/pro/view/e247fecdbbc9429e842087a0295ea645.pdf)）：
  - §2.2 网络侧逐包负载均衡："通过在 **STOR 进行路径拥塞状态感知的逐包选路，DTOR 在收到乱序报文后进行乱序重排**……若乱序度超过阈值，则通过源端流控反压到源端"（原文）；
  - §2.2.1 机制细节（原文）：
    - STOR 按（Pipeline 或 DTOR）粒度对报文**递增标记序列号**，超阈值后重置，逐包轮询转发到非拥塞上行端口；
    - **DTOR 重排**：报文序列号 ≤ 期望序列号 → 直接进实体出口队列转发；> 期望序列号且重排缓存低于阈值、≤ 计划序列号 → 进虚拟队列并反馈乱序信令；> 计划序列号 → 进**重排窗口**；重排缓存达阈值时从重排窗口挑"乱序度最小、缓存报文最多的流"释放；出口缓存超阈值 → 入口积压触发 PFC/直接反压源端；
  - 结果：AllReduce 正常场景吞吐 +22%（绝对 >95%）、丢包 +17%、链路故障 +30%；AlltoAll 丢包场景 +76%；
  - 定位：针对黑盒场景（流量不可知）设计；传统观点认为喷洒难点是"端侧重排序开销及乱序二义性"，DCP 用网络侧重排克服。

### 1.7 Cisco DSF —— 交换机喷洒 + 交换机重排 🟡
- IEEE 802.1 DCN 文档（1-24-0060，2024）将 **Cisco DSF** 归类为"switch-based spraying + switch-based reordering（a1-b1）"设计，与网卡解耦（[mentor.ieee.org PDF](https://mentor.ieee.org/802.1/dcn/24/1-24-0060-01-ICne-reviewing-load-balancing-issues-in-ai-computing-network.pdf)，官网反爬，内容经搜索索引确认）；
- Cisco DCAIE 培训材料：AI/ML 负载均衡方法答案为 "packet spray and reorder"，解释 "DSF enables packet reordering to achieve optimal traffic balancing across all the links"（[Docsity 课程材料](https://www.docsity.com/en/docs/ai-solutions-on-cisco-infrastructure-essentials-or-dcaie-test-questions-and-answers-latest/13485133/)）；
- 第三方解读：Cisco 调度式以太网用入口 VOQ、无哈希选路、逐包喷洒、**出口 Leaf 重排**，运行在自研 Silicon One 芯片上（[fabricmath.ai](https://fabricmath.ai/guides/scheduled-vs-leaf-spine/)）🟡
- ⚠️ Cisco 官方公开文档中 DSF 的细节披露很少，建议找 Cisco Live/白皮书进一步确认

### 1.8 字节跳动 DDC（B6020）🟡
- 102.4T 交换机 B6020（4U、128×800G、Tomahawk 6）：DDC 信元化 + 均匀喷洒，**信元重组在网络侧**；自研 SGLB 协议（全局/对称负载均衡）+ "定海"智算网卡（自定义 RoCE 拥塞算法）；
- 来源为媒体（[CSDN 长文](https://blog.csdn.net/qq_41834780/article/details/161657665)、[搜狐](https://m.sohu.com/a/985943605_258957/)），字节官方未公开发布文档 ⚠️→🟡

---

## 2. 专利（交换机/网络设备侧重排）

### 2.1 Google US11258710 —— ToR 出口段级重排 ✅
- fabric 逐段（flowlet/segment）负载均衡（SLB），**出口 ToR 做段级重排（egress segment reordering）**，再把报文交给服务器；
- [专利全文](https://patentimages.storage.googleapis.com/13/20/02/9ebbfbb92feec6/US11258710.pdf)（Google Patents 镜像）

### 2.2 Arista US20170295099A1 —— "re-orderable route" + 目的网络设备排队重排 ✅
- 专利原文（25 页 PDF 已直接抓取）：
  - 接收设备检查报文是否属于 **re-orderable route**；若是，取出**序列号**与"该流最后收到的序列号"比较：是下一个包 → 转发；**乱序 → 设备将其排队缓存**（原文：the device queues the packet）；
  - "re-orderable route is a route to a destination that is associated with a **queue to store an out-of-order packet**"——该路由由**网络设备**通过路由协议通告给其他网络设备（原文：advertises the route using a routing protocol from the network element to other network elements）；
  - 即：**重排发生在目的地网络设备（交换机）**，靠路由协议通告"可重排能力"；
- [专利全文](http://patentimages.storage.googleapis.com/4d/d9/ee/ba6e5728a65c53/US20170295099A1.pdf)（已抓取）；[freepatentsonline](https://www.freepatentsonline.com/y2017/0295099.html)

### 2.3 Juniper US10951527B2 / US11496398B2 —— 交换 fabric 流重排 ✅
- 入口 fabric 端点按拥塞状态把流的包分配到快/慢路径，用**带序列号的信元**在流内保持 FIFO，让不拥塞的流越过拥塞的流—— 多级 Clos fabric 内的保序/重排机制；
- [US10951527B2](http://patentimages.storage.googleapis.com/ac/1e/45/81a0f4e44dd7d1/US10951527.pdf)、[US11496398B2](http://patentimages.storage.googleapis.com/0e/c5/0c/5c83530c33d40e/US11496398.pdf)

---

## 3. 标准化进展（交换机侧重排方向）

### 3.1 IEEE 802.1 Nendica DCN：PSR（Switch-controlled Packet-level Spraying and Reordering）✅
- 文档 1-25-0020（李洁宇/中国移动、刘耀/中兴，2025-11 Plenary，7 页 PDF 已直接抓取，[链接](https://mentor.ieee.org/802.1/dcn/25/1-25-0020-00-ICne-solution-discussion-of-switch-controlled-packet-level-spraying-and-reordering.pdf)）：
  - 目标（原文）："**Switches provide identification, spraying and reordering of packets** for fully utilizing multiple paths bandwidth capacity"；
  - 应用场景（原文）："**suitable for endpoints with simple I/O ability (hardly dealing with out-of-order packets)**, network independently provide advanced load balancing service"—— 即面向**不能处理乱序的普通网卡**；
  - 框架三部分：① PSR flow 识别（源 devID 聚合，出口 Leaf 靠 tag 直接识别）② 序列化 + 喷洒（序列单位：单包 或 定长包组——组内 1 bit 标记首包、1 bit 标记尾包、一个组一个序列号；喷洒模式：随机轮询/最小负载端口/全局状态+拥塞通告）③ 出口 Leaf 重排；
- 后续文档：1-26-0003 Summary and Follow-up Discussion（[链接](https://mentor.ieee.org/802.1/dcn/26/1-26-0003-01-ICne-summary-and-follow-up-discussion-on-packet-spraying-and-reordering.pdf)）🟡
- 同系列 1-25-0001 行业动态更新将业界路线分为三类：端侧控制喷洒重排 / 交换机喷洒+网卡重排（NVIDIA hybrid）/ **完全交换机控制的 PSR**，正推动标准化立项（[链接](https://mentor.ieee.org/802.1/dcn/25/1-25-0001-01-ICne-update-on-recent-developments-in-industry.pdf)）🟡

### 3.2 YD/T 6991-2026《全调度以太网总体技术要求》✅/🟡
- 2026-09-01 实施；规定转发面以 PKTC 为基本单元，源 GSP 构建容器、**目的 GSP 容器间排序恢复报文顺序**、超时机制处理乱序；起草单位：中国移动、信通院、腾讯、华为、中兴、锐捷、新华三、盛科、云合智网、中国信科等；
- [标准全文目录](https://www.instrument.com.cn/download/shtml/1413814.shtml)、[antpedia 标准页](https://www.antpedia.com/standard/1340596804-1.html)

### 3.3 ODCC 全调度以太网（GSE）技术特设组 🟡
- ODCC 成立 GSE 技术特设组推进产业落地（[新闻](https://www.sohu.com/a/741682988_121036026)）；ODCC 报告将 GSE 归类为"网络设备保序乱序传输网络技术"，并指出交换机侧重排序需较大缓存、增加时延与实现复杂度，但可兼容传统端侧协议栈（[ODCC 报告](https://www.odcc.org.cn/download/p-1834160815270092801.html)）

---

## 4. 学术方案（交换机侧重排）

### ConWeave（SIGCOMM 2023）—— 目的 ToR 网内重排 ✅
- 《Network Load Balancing with In-network Reordering Support for RDMA》（[论文 PDF](https://www.comp.nus.edu.sg/~lijl/papers/conweave-sigcomm23.pdf)、[ACM](https://dl.acm.org/doi/abs/10.1145/3603269.3604849)）：
  - 源 ToR 持续监测每条路径时延/RTT，拥塞即换路（不等 flowlet 间隔）；**目的 ToR 把乱序包"屏蔽"在网内**，RDMA 端主机无感知；
  - 机制：目的 ToR 维护"下一个期望序列号"；按序包立即转发，乱序包在暂停队列中缓存，缺口补齐后放行；TAIL 包标记换路边界；T_resume 定时器（按路径时延估计）处理 TAIL 丢失；
  - 实现：P4 / Intel Tofino2，队列暂停/恢复原语；限制单流最多 2 条并发路径以约束队列占用（实测多数场景 <10 条重排队列，最坏 ≤15，商用芯片 32–128 队列）；
  - 结果：较 SOTA 平均 FCT -42.3%、p99 -66.8%；无需改网卡/应用。
- 局限性（后续文献指出）：重排能力受片上缓存/队列数量限制（Orderlock 相关工作、NJTU Reunion 对比）。

### 其他可参考
- 《面向智算中心的细粒度流量控制技术综述》（计算机研究与发展）：含各方案对比表与"乱序包重排"专节，提到 ConWeave FIFO 乱序插入原理可复用于可编程调度器（[PDF](https://crad.ict.ac.cn/cn/article/doi/10.7544/issn1000-1239.202440796)）✅

---

## 5. 招标 / 客户需求视角（网络侧重排相关）

### 5.1 GSE-N2N：面向"不换网卡"客户的网络侧模式 ✅
- 中国移动"智算互联 GSE 产业链攻坚计划"（2025-04 发布产业路标）明确 **GSE-N2N（纯网络侧优化，兼容存量标准 RoCEv2 网卡）与 GSE-E2E（端网协同）两种模式**；路线图：2026 年 400G 国产 GSE 智能网卡、**51.2T 国产 GSE 交换芯片及商用交换机**，2027 上半年十万卡级商用交付能力（[云脉芯联官网](https://www.yunsilicon.com/newdetail.html?id=127)）✅
- 中兴 51.2T GSE 盒式交换机产品定位即以 N2N 模式"兼容国内外主流网卡、GPU 卡，无需端侧硬件定制"（[新闻稿](https://www.zte.com.cn/china/about/news/20261112C1.html)）✅

### 5.2 中国移动 GSE 首标（网络侧设备采购）✅
- 《中国移动研究院 2024 年协同创新基地实验室用智算中心交换机采购项目》（2024-10 公示，C114 原文已抓取）：标包二为 **GSE 盒式交换机 4 台**（100G 汇聚 2 + 400G 接入 2），**锐捷独家中标**（报价 440.8 万元不含税；标包一 RoCE 交换机 233.7 万元）。C114 确认这是"中国移动主导的 GSE 标准体系的首次招标"（[C114 原文](http://www.c114.com.cn/news/22/c23699.html)）✅
- 2025-09《GSE-E2E 网络健壮性及 RDMA 调度机制优化研究与原型实现采购项目》上海云脉芯联 100% 中选（[公众号](http://mp.weixin.qq.com/s?__biz=Mzg4MjEyMjIzNQ==&mid=2247492773&idx=1&sn=28ac1a9db808d004ba410f4db4148d84)）🟡

### 5.3 大规模集采中"交换机侧重排"的现状 ⚠️→重要发现
- 中国移动 2025–2027 数据中心交换机集采（约 3.33 万台、6 标包、限价约 20.29 亿元，2025-06 公示，华为/中兴/新华三/锐捷/迈普中标）（[C114](https://www.c114.com.cn/news/6564/a1293566.html)）——**公开渠道未见其技术规范书把"逐包喷洒/交换机侧重排"列为强制要求**；
- 2025 年某运营商 RoCE 交换机技术要求（约 23 亿规模）：PFC/ECN 无损、死锁检测、大象/老鼠流分离、**Flowlet 粒度动态负载分担（可选）**——未见逐包与重排条款（[公众号](http://mp.weixin.qq.com/s?__biz=MzI2MjIzNDI0OA==&mid=2247487570&idx=1&sn=c611d4ffd889271b9ed1394a1bb695d6)）⚠️ 单一自媒体来源
- 政企侧（如中国人寿 2025 数据中心设备招标）为通用 IT 集采，无相关条款（[公告](https://www.ygbid.com/tender/20251217164535000006.html)）✅
- **结论**：交换机侧重排目前主要落在 GSE 体系（研究院专项采购 + 哈尔滨等智算中心商用部署）与厂商自研智算方案内；运营商大集采公开技术要求尚未强制。

---

## 6. 附录：明确不属于"交换机侧重排"的方案（划边界用）

| 方案 | 实际重排位置 | 依据 |
|---|---|---|
| NVIDIA Spectrum-X | BlueField-3 NIC（RoCE 层） | NVIDIA 官方材料（多来源一致）🟡 |
| UEC 1.0（UET） | 端侧，且**无需重排缓冲**（逐包 DDP 直接落位） | [UEC 官方页面](https://ultraethernet.org/uec-progresses-towards-v1-0-set-of-specifications/) ✅ |
| 华为 NPLB-ER | 服务器侧 | [华为官方词条](https://info.support.huawei.cn/info-finder/encyclopedia/zh/detail?action=queryEntityDetail&keyword=NPLB-ER) ✅ |
| 华为灵衢 UB 2.0 | TP Receiver（端点），PSN 乱序区间 128–2048 可配 | [UB 规范 6.5.1.4.1](https://github.com/bojieli/ai-infra-book/raw/refs/heads/main/references/files/specs/UB-Base-Specification-2.0.1-zh-clean.pdf) ✅（已抓取原文） |
| 新华三 SprayLink | 主机侧网卡 | [SprayLink 白皮书](https://download.h3c.com/app/cn/download.do?id=11565314) ✅ |
| 锐捷 RALB/AILB/ENLB | 网卡（需乱序重组能力） | [官方方案 PDF](https://yx.ruijie.com.cn/yx/download/1-29416/?field=PreviewFile) ✅ |
| AWS SRD/EFA | 端侧（libfabric 之上重排） | [IEEE Micro 论文](https://www.computer.org/csdl/magazine/mi/2020/06/09167399/1mhPZ3tEuaI) ✅ |
| Broadcom StrataXGS (Tomahawk/Trident) + OcNOS DLB | 无重排（flowlet 保序） | [OcNOS 方案简报](https://stordis.com/wp-content/uploads/2024/07/OcNOS_DC_Solution_Brief-OcNOS_800G_Ethernet-Based_Lossless_AI_Fabric_6.6.1.pdf) ✅ |
| Juniper 现行 DLB/GLB/RLB | 无重排（确定性路由保序） | [Junos 23.4R2 Release Notes](https://www.juniper.net/documentation/us/en/software/junos/release-notes/23.4/junos-evo-release-notes-23.4r2/topics/new-features/feature-descriptions/ai-ml.html) 🟡 |
| Juniper 旧 ALB per-packet（已弃用） | 目的节点重排（唯一例外，文档原文写明） | [CLI 参考](https://www.juniper.net/documentation/us/en/software/junos/cli-reference/topics/ref/statement/fabric-load-balance-forwarding-options-enhanced-hash-key.html) ✅ |
| Meta（现网 E-ECMP + TE） | 无喷洒（重要负例） | SIGCOMM'24 *RDMA over Ethernet for Distributed Training at Meta Scale* ✅ |

---

## 7. 交换机侧重排方案对比总表

| 方案 | 喷洒单元 | 序列号/标识 | 重排位置 | 端侧要求 | 状态 |
|---|---|---|---|---|---|
| Broadcom Jericho3-AI | 等长信元 | 信元序列号+帧首尾标记 | 目的 Leaf 重组 | 无 | 商用 ✅ |
| Meta DSF | 等长信元 | 信元序列号 | 出口（egress）重组 | 无 | 部署中 🟡 |
| 中国移动 GSE | 定长 PKTC | 容器标识（源 GSP ID+序号） | 目的 GSP PKTC 级排序（超时兜底） | 无（N2N）/可协同（E2E） | 行标+商用 ✅ |
| 中兴 GSE | 定长 PKTC | 容器标识 | 目的 GSP（GSF 有状态保序） | 无（N2N） | 商用发布 ✅ |
| 新华三 DDC | 等长信元 | 信元标签 | NCP 网络侧重组 | 无（多品牌网卡兼容） | 商用 ✅ |
| 华为 DCP/AICN | 单包 | STOR 按 Pipeline/DTOR 打序号 | DTOR 重排窗口+虚拟队列（超阈值反压源端） | 无 | 研究验证 ✅ |
| Cisco DSF | 包 | — | 出口 Leaf 重排 | 无（与网卡解耦） | 材料有限 🟡 |
| 字节 DDC | 等长信元 | 信元标签 | 网络侧重组 | 无 | 媒体 🟡 |
| Google（专利） | 段（flowlet/SLB） | 段序号 | 出口 ToR 段级重排 | 无 | 专利 ✅ |
| Arista（专利） | 包（re-orderable route） | 包序列号 | 目的网络设备排队重排 | 无 | 专利 ✅ |
| Juniper（专利） | 带序号信元 | 信元序号 | fabric 端点内 FIFO 保序 | 无 | 专利 ✅ |
| IEEE 802.1 PSR（标准提案） | 单包或定长包组 | devID+SeqInfo（tag） | 出口 Leaf 重排 | 无（面向简单 I/O 端点） | 标准讨论中 ✅ |
| ConWeave（学术） | 单包（≤2 并发路径） | 目的 ToR 维护期望序号 | 目的 ToR 暂停队列重排 | 无 | SIGCOMM'23 ✅ |

**两条实现路线清晰可见**：
1. **信元/容器化**（Jericho3-AI、DSF、GSE、DDC、字节）：等长单元 + 序列号，目的交换机重组/排序 —— 均衡效果最好，硬件改造大（有状态转发、大缓存）；
2. **逐包序列号 + 出口重排窗口**（华为 DCP、Arista 专利、ConWeave、IEEE PSR）：源交换机打序号、目的交换机按期望序号重排 —— 可增量实现（P4 可编程、专利路线），重排缓存与乱序度上限是关键约束。

---

## 8. 未能验证 / 待补的线索
- Cisco DSF 官方文档（Cisco Live 白皮书/BRKDCN 材料）—— 目前仅靠 IEEE 802.1 分类 + 培训材料 + 第三方解读
- 中国移动 DCSW 2025–2027 技术规范书原文（b2b.10086.cn 需登录）
- GSE 首标的技术规范书原文（是否有"交换机侧重排"条款的具体表述）
- IEEE 802.1 PSR 的后续立项状态（1-26-0003 文档）
- 华为 DCP 方案对应产品化进展（CE 系列哪个型号支持 DTOR 重排）
- 字节 B6020 官方资料
