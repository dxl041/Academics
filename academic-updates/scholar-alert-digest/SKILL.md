---
name: scholar-alert-digest
description: "Use when digesting Scholar alert mail. Weekly digests."
version: 2.1.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [Research, Email, Gmail, Scholar, Digest, Himalaya]
    related_skills: [himalaya, google-workspace, acadamic-paper-research]
---

# Google Scholar 周报流水线

## 任务本质：三步循环

这套东西只做三件事，其余都是细节：

1. **每周收**（阶段 A）：拉取本周 Google Scholar 快讯 → 去重 → 只留会议 + arXiv → 读摘要/引言 → 写中文介绍 → 加四档勾选框，产出 `00/01/02`。
2. **review 后重排**（阶段 B）：读你勾的四档 → 生成 `03-非常相关` / `04-一般相关` → 探测全文（拿不到原文的剔除）→ 补第一/通信作者 → 按“背景/问题/方案”重写介绍 → 每篇加「收录到研究方向」勾选框。
3. **再 review 后归档**（阶段 C）：只把勾了「收录」的论文追加到 `研究方向/<方向>.md`，并更新索引；重复运行不会重复收录。

两个旁路：
- **画像校准**：你写的边界疑问（`研究方向/标注待确认.md`）→ 我改标签、调 `directions.json` 的 core/stop 词表，再重跑 2、3。
- **需求回写**：流程一变，就改这份 skill 对应那一步，不要另外记。

不做的事：期刊/其他/误报不输出文件；不做逐章翻译与深度 critique（那是 `acadamic-paper-research`）。

把 `scholaralerts-noreply@google.com` 的推送流变成每周一份清单：会议论文、arXiv 论文，以及 review 之后圈出的
「非常相关 / 一般相关」两档论文（作者 + 重写的中文介绍），再把勾选过的论文累积到按研究方向维护的动态列表里。

只用 **会议 + arXiv**。期刊视为低价值直接过滤；其他（专利/学位论文）与同名作者误报只计数、不出文件。

## 何时使用

- 「整理本周谷歌学术推送」「看看学术快讯」「digest my scholar alerts」
- 用户 review 完 01/02 之后：「帮我总结标注」「更新研究方向」「分析这些论文」
- 用户回答 `研究方向/标注待确认.md` 里的问题之后

## 环境（本机已配好）

- himalaya v3：`C:\Users\admin\AppData\Local\hermes\bin\himalaya.exe`（不在 PATH）；配置 `%APPDATA%\himalaya\config.toml`，账户 `gmail`。
- 应用密码在 `C:\Users\admin\AppData\Local\hermes\.gmail_app_password`，配置里用
  `password.command = 'cmd /c type <路径>'` 读取；**路径不能加引号**，否则 IMAP 报「文件名语法不正确」。聊天里永不贴明文。
- himalaya 必须带代理环境变量：`HTTPS_PROXY`、`ALL_PROXY` = `socks5h://127.0.0.1:19828`（`weekly.py` 的 `sh()` 已默认注入），否则 `himalaya search failed:` 空错误、直连 10060 超时；先 `netstat -ano | grep 19828` 看代理端口在不在。
- 库根目录 `D:/Academics/学术动态`，脚本在 `_tools/`，原始 JSON 在 `_data/<date>/`。C 盘紧张，全部产出放 D。
- 阅读环境是 VS Code + Markdown Preview Enhanced：勾选框点击会回写源文件，但**不开 autoSave**，勾完要 Ctrl+S；脚本改写后旧标签页不会自动重载。

## 定时任务

cron job `谷歌学术周报`（id `e9fbcc9bacbf`）每周六 09:00（+08:00）跑「周报」部分，`workdir=D:/Academics/学术动态`。
阶段 A 由这个定时任务跑；阶段 B、C 由对话驱动，不进 cron。

用户问「跑完了么」时，别只看 `next_run_at`（它会提前指到下周），按下面三步看真实进度：

1. `sqlite3 %LOCALAPPDATA%/hermes/cron/executions.db`，`select status, started_at, finished_at, error from executions where job_id like 'e9fbcc%' order by rowid desc limit 3`；
   `running` 且 `started_at` 是今天 = 正在跑；同时间段多一条 `failed: Fire claim was not acquired` 是正常加锁，不是两次执行。
2. `ls -l _data/<date>/run*.log` 并看最后一个的尾部：`[4b/5] sources` 之后会打 `abstracts N`、`pdf intros x/y`，进度停在哪一步一目了然。
3. 周目录的 mtime 是最后一次落盘时间；`grep -c '^\*\*关键字\*\*' 01-*.md` 为 0 说明介绍还没合并，四档框也为 0 说明 8_add_labels 还没跑。

## 阶段 A：每周收（自动）

```bash
DATE=$(date +%F)                      # 产物目录名
python _tools/weekly.py --date $DATE   # 抓信→解析→分类→补出处→抓摘要/引言→渲染 00/01/02
python _tools/4_make_intro_inputs.py --date $DATE
#   → _data/$DATE/intro_input/*.json（~35 篇一批），分发给子代理写简介
python _tools/5_merge_intros.py --date $DATE
python _tools/8_add_labels.py --date $DATE     # 每篇加四档勾选框
python _tools/7_validate_docs.py --date $DATE  # 唯一校验：整份文件是否自洽（应输出“内容自洽”）
```

- **跳过去重（跨周）**：`weekly.py` 启动后用此前所有已完成的 `_data/<week>/papers_final.json` 建索引，标题归一化后相似度 >= 70%（difflib，带长度预筛）就跳过，并在 00 里写“另有 N 篇此前周报已整理，已自动跳过”，清单存 `_data/<d>/skipped_prev.json`（带 ratio 与 seen_in）。同周内也按 70% 合并近似重复（保留较长标题）。老周补做：`24_dedupe_history.py --date <d>`。前周已出现的不管当时标什么档位，一律不重复展示。
- `weekly.py` 的要点：

- 抓取窗口 =「上次成功目录的日期 + 1 天」到现在；无历史时回退 7 天。`--since` 可覆盖，`--date` 必须是 ISO 日期。
- `himalaya envelope search ... --page-size 500`：单页 100 会**静默截断**（一周 117 封）。Gmail 的 `date:` 按 UTC 日过滤，而快讯在
  北京时间 06:25 左右到达，所以取回后要按**本地日期**再过滤一遍，并在报告里写明实际覆盖窗口。
- 邮件体缓存在 `_data/<date>/scholar_json/`，失败可续跑；`himalaya` v3 没有 `message export`，用 `message read --json`。
- 解析 `<h3>` + `class="gse_alrt_title"` 锚点；标题链接是 scholar_url 包装，取 `url=` 参数才是真链接。
- 去重按标题归一化（去掉 `[^a-z0-9\u4e00-\u9fff]`），再用 difflib > 0.9 复查近似重复。
- 分类：arXiv → 会议（proceedings/conference/symposium/workshop、usenix/openreview/dl.acm.org）→ 期刊（transactions/journal/letters…）→ 其他。
  期刊、其他、误报**只进统计**，`render()` 不写文件。
- 出处走**快模式**：只调批量 arXiv API（编号 + v1 日期 + 摘要），DOI 从链接正则提取，会议名照抄 Scholar（常被截断）。
  `--full` 才做 DOI→OpenAlex/Crossref 全量补全，留给需要引用级信息时用。
- 摘要与引言：`build_sources()` 按标题找 arXiv 预印本，下载 PDF，用 `pdftotext -f 1 -l 4` 抽引言开头（~1200 字符），
  6 线程、用完即删，缓存到 `_data/<date>/sources.json`。期刊不做这一步。~150 篇约 2–5 分钟；`--no-intro` 跳过下载。
  它**没有断点续传、也只在全部跑完后才写一次** `sources.json`：中途被杀就全丢，`abstracts 140` 看着快完了也没落盘。
  所以重试前先看 `run*.log` 尾部与 `ps -W | grep curl`，不是真卡死就别重启；一次不行就 `--no-intro` 出稿（条目加 †），事后再补引言。

产物（每周只有这三个文件）：

```
D:/Academics/学术动态/<date>/
  00-本周总览.md     条目数、分类计数、主题分布、被多位学者推送的论文
  01-会议论文.md     按会议分组，每篇：来源、作者、关键字、链接 + 中文介绍 + 四档勾选框
  02-arXiv论文.md    同上，按 arXiv 提交日期倒序
```

中文介绍：3–5 个关键字 + 一段中文（研究背景 → 要解决的问题 → 大致方案）。
**不要写实验结果与性能数字**（“提升 1.9 倍”“降低 38%”这类全部删掉）；只在必要时保留非指标性事实（如“已在真实集群验证”“面向万卡集群”）。
字数不硬性限制，400–500 字讲清楚最好，原文信息不足时短一点也不要注水。数字必须能在摘要/引言里找到；
只有 Scholar 片段的条目在标题后加 † 并在文件头说明覆盖面更窄。

## 阶段 A2：过滤（2026-12 新增，用户嫌每周太多）

先把“完全不相关”与“非 CCF 会议”挡掉，再让用户 review：

```
python _tools/16_classify_week.py --eval            # 用上周标注校准规则（当前 90.4%）
python _tools/16_classify_week.py --date <d>        # 看 keep / drop / undecided
python _tools/17_filter_apply.py --date <d>         # 应用：上周同题标签 → 规则 → 人工 decisions → CCF → 去重
python _tools/18_filter_report.py --date <d>        # 在 00-本周总览.md 写一行过滤摘要（不单独出报告文件）
```

- 规则词表在 `16_classify_week.py` 顶部（方向词 +2、周边词 +1、外围词 -2）；改后必须“--eval”对上周 153 条重测，低于 88% 不要上。
- **上周同题先查**：同标题上周已标 “完全不相关” 的直接剔；标为三档的强制保留，不再让规则否决。
- 边界条目（`--date` 输出里的 UNDECIDED）与歧义条目写进 `_data/<d>/filter_decisions.json`（keep/drop），17 用 fuzzy 匹配，标题截断也能对上。
- 会议只认《CCF 第七版推荐目录》：venue 经常被 Scholar 截成 “Proceedings of the 2026 …”，要靠 DOI 前缀（如 3828523=SOSP、3828161=SoCC vol2、3801920=Middleware 工业轨、3844665=CoNEXT、3856347/3856350/3856377=PACMMOD/SIGMOD、3856973/5/9=PACMNET/SIGCOMM、385737x=SIGMETRICS、3767308=CIKM）与链接域名映射；映射表在 17 的 `CCF` 里。
- 遇到 UNMAPPED（“会议无法确认”）不要直接当不相关丢掉：拿 DOI 去 `api.crossref.org/works/<doi>` 读 `container-title`（OpenAlex 对新会议常为 null），确认后再把前缀补进映射表；本次靠这一招救回 27 篇（SoCC/Middleware/CoNEXT/SIGMOD/SIGCOMM/SIGMETRICS）。workshop（EuroP4、FRECSYS、SC-W 以外的子会）不单独计入 CCF。
- 过滤后必须重算 01 的分组标题 `## 名称（N 篇）` 并删除空组（`17_filter_apply.py` 的 `regroup()`）；否则会出现 “## AINTEC（1 篇）” 下面没论文。**校验只保留一条“整文件是否自洽”**（`7_validate_docs.py`：表头计数、分组计数、每块有无标题/关键字/介绍/四档框），不要再加长度、数字溯源、旧标签之类的一堆细项——用户明确说只要一条。
- 周目录只放 00/01/02（review 后多 03/04），不再有 `00-过滤结果.md`：过滤只在一号文件用 2–3 句话交代（各阶段剔了多少、为什么），被剔清单留在 `_data/<d>/{filter_report,rank_report,dedupe_vs_history}.json`。
- 过滤前原件备份在 `_data/<d>/pre_filter/`；重复条目（同名/截断标题）要 prefix 去重。
- 过滤后必须同步改写 01/02 表头的「共 N 篇」（`17_filter_apply.py` 已内置），否则正文只剩 23/64 而表头还写 58/85，用户会以为没生效。脚本改写后让用户关掉旧标签页重新打开，别在旧缓冲区 Ctrl+S。

### A2b：LLM 语义预筛（2026-12-19 新增，每周必做）

反例教训：12-19 周我留的 112 篇里用户标了 25 篇“完全不相关”。原因：旧 NB 词典是从 12-05/12-12 学的，那两周“大模型服务/智能体负载”都算相关，且词典里的通用词（调度/推理/缓存/训练/集群）几乎每篇都中，“关键字不在相关方向”这条规则从没触发过。只靠词表追不上用户的尺度，必须加一层语义判断。

```
python _tools/25_llm_prefilter.py --date <d>       # 按 25 篇一批出 judge_in_N.json
# 3～6 个子代理并行：只读 title/keywords/intro，按固定 rubric 判 keep/drop → judge_out_N.json
python _tools/26_apply_judge.py --date <d>         # 集成 + 与 labels 对账；--write-decisions 写进 filter_decisions.json
python _tools/17_filter_apply.py --date <d>        # 从 pre_filter/ 重放，把 judge 结果落实
```

rubric（写进子代理任务里）：
- keep（命中任一）：1) 数据中心/广域传输：RDMA、拥塞控制、丢包恢复、多路径、重路由、负载均衡、光交换；2) 互连/集合通信：AllReduce、并行通信、NVLink/PCIe/CXL、网内聚合、通信卸载、可编程交换机；3) LLM 推理服务：KV/前缀缓存调度、P/D 分离、请求调度批处理、冷启动、弹性扩容带宽、SLO/尾延迟、投机解码、稀疏注意力、卸载；4) MoE 推理；5) 智能体负载的 GPU 服务/集群层。
- drop（只有明确属于这 8 类才 drop）：A 量化/KV压缩算法/扩散语言模型/模型结构/RL训练/微调算法；B 训练框架/编译器；C K8s 多智能体平台/沙箱装箱/微服务过载/功耗电源/可观测性；D 存储/数据库/键值存储；E 评测/基准；F 编码智能体/硬件文档；G 无线/6G/边缘；H 视频/安全隐私/联邦学习/eBPF。
- 拿不准就 keep；只读标题+关键字+260 字 intro 即可（不联网，一组 25 篇十几秒完）。

**集成规则**（在 12-19 的 74 篇上穷测）：`drop = judge 说 drop 且 16 规则分 <= 2`。单看 judge 会误伤 18%（会把用户标“弱”的存储/评测/训练类当零类论文剔掉）；加上规则门槛后：提 15/25 的完全不相关（60%），误伤 4/49（8%）。规则单用只有 53%/8%。

- 用户尺度本身跨周有漂移（同样的“键值存储/评测”在 12-05 标弱、在 12-19 标完全不相关），先做到“先提纯后排序”就行，排序仍由 22 把弱的压后。
- judge 的输出文件名用 `judge*_out_*.json`（`26` 用 glob 读）；judge 子代理快得不正常（3 次 API 调用）不等于没做，拿 labels 对账看 precision/recall。
- 16 的 DROP 表已根据三周标注扩充（微服务/可观测性/编码智能体/沙箱/功耗电源/扩散语言模型/递归自我改进/视频/数据库/资源定容…）；改词表后把三周 labels 一起重评，`drop-at=-1` 为佳（53% 召回 / 8% 误伤）；仍然无法只靠规则区分“弱 vs 完全”。

## 阶段 A3：用标注学相关性，重筛 + 排序（2026-12 新增，每周都要做）

每周 review 完后把四档标注全当语料，学“什么算相关、什么算完全不相关”，再用它重筛与排序下一周：

```
python _tools/21_relevance.py --learn 2026-12-05 2026-12-12   # 写 relevance_lexicon.json
python _tools/22_rank_week.py --date 2026-12-19                # 重筛 + 按强弱重排 01/02
```

规则（用户原话）：
- 关键字多数（>=30%）落在学到的“完全不相关方向”词汇 → 剔除；
- 关键字完全不在学到的相关方向词汇 → 剔除；
- 剩下的按 NB 分数从强到弱排序，**01 不再按会议分组**（平铺、强的在前），02 同样排序。

- 词典 = 两周五档标注的关键字统计 + `directions.json` 的方向词 + 同义词（大模型服务/LLM服务等）+ 通用系统词兜底；`NEG_EXTRA` 里的词要随标注修正（仅根据关键字判断会误杀新颖命名的论文，如 TimelyRT/Refit）。
- 这套规则在 240 篇标注上的准确率约 84%，它只能拦下 2/3 的完全不相关；剩下的靠排序把弱论文压到后面，不靠硬剔。
- 每周序列：A（抓取）→ A2（规则+CCF 过滤）→ 用户 review → A3（重学 + 重筛排序下一周）。

## 阶段 B：review 后重排（人工触发，顺序不能错）

```
10_collect_labels → 12_high_relevance → 14_probe_fulltext → 逐篇分析 → 13_build_reviews
```

1. **收标注**：`python _tools/10_collect_labels.py --date <d>` 解析 01/02 的 `- [x]`，写 `_data/<d>/labels.json`，
   打印四档计数，并列出 01/02 里漏标的论文。
2. **首版 03/04**：`python _tools/12_high_relevance.py --date <d>` 生成
   `03-非常相关论文.md` / `04-一般相关论文.md`，每篇标题下带 `- [ ] 收录到研究方向` / `- [ ] 不收录`。
3. **全文探测**：`python _tools/14_probe_fulltext.py --date <d>` —— 逐篇请求链接，只有 `%PDF-` 才算拿到，结果写
   `_data/<d>/availability.json`；请求头带浏览器 UA **和** `Accept: application/pdf,*/*`（只带 UA 会把公开 PDF 误判成 403，
   TENURE 就这样被误杀过）。若某篇明显有公开版本却被判死，手工复测一次再下结论。
   拿不到原文的论文**直接剔除**，不要写「原文不可获取」占位——用户规则：找不到原文就不进 03/04。
4. **逐篇分析**：`delegate_task`，每批 6–7 篇，子代理下载 PDF、读前 3 页（`pdftotext -f 1 -l 3 -layout`），
   返回 JSON `{title, source, first_author, corr_author, intro}`。
5. **重写 03/04**：`python _tools/13_build_reviews.py --date <d>`（按 availability 过滤并写入分析）。

顺序错了会静默失败：13 是重建文件，会抹掉已经勾好的「收录」——B 是勾选前最后一步，C 之后不要再跑 13；12/13 重跑也会重置勾选框。
阶段 B 到此交付；C 要等你勾完「收录」。

### 03/04 的单篇格式

```
### <完整标题>
- [ ] 收录到研究方向
- [ ] 不收录

- 来源：HotNets'26            （只写会议简写；无会议信息写 arXiv:2611.32057）
- 第一作者：Arjun Devraj（康奈尔大学）
- 通信作者：<姓名（单位），课题组/团队>；判不出来就写「未明确标注通讯作者」
- 关键字：…
- 链接：<原文链接>

**背景**：…
**问题**：…
**现有不足**：…
**方案**：…
```

- 同一篇只归**一个**方向（得分最高的那个），不再双归属；`_state.json` 里同一标题只出现一次；跨周重复勾选时取最早那一周。已有页用 `28_rebuild_strict.py` 重排。
- 勾选框必须在标题正下方：`11_directions.py` 只从那里读。
- 研究方向条目必须直接拷 03/04 的块（来源/第一作者/通信作者/相关性/关键字/链接 + 背景/问题/现有不足/方案分段），不能从 01/02 拷（只有出处+关键字+单段介绍）；`11_directions.py` 已解析 03/04 块，旧条目用 `27_rebuild_directions.py` 重生成。
- 介绍 250–500 字（信息不足可短），**只切不改**地拆成 2–4 个带标签的段落，标签只用 背景/问题/现有不足/方案；
  不要「结果」段——用户不关心实验结果，性能数字一律不写；没有这一拍就跳过，拆不干净就保留整段。
- 不要会议全称、不要全作者大表、不要四要素编号块、不要致谢、不要章节结构。
- `acadamic-paper-research` 只借语气与取舍，不要整套 Phase 2 模板。

## 阶段 C：勾「收录」后归档（人工触发）

你读完 03/04 并勾了「收录到研究方向」之后：

```
python _tools/11_directions.py --date <d>
```

- 只读 03/04 里 `- [x] 收录到研究方向` 的条目，没勾的一律不进；同一天重跑输出 `0 new`。
- 方向页的条目会带**完整中文介绍**（`lead()` 上限 900 字，实际就是整段）；别再截成 170 字，那样只剩背景、把「方案」砍掉了。
- 归属由 `directions.json` 打分决定（可落 1–2 个方向），每篇只记录一次。

### 研究方向

- 配置 `_tools/directions.json`：每个方向 `{slug, name, desc, patterns, core}` + 全局 `stop` 词表（隐私/安全/仿真/区块链/agent 应用等）。
- 方向口径要对齐用户语义：`moe-and-parallelism` 只收**推理侧**（core 必须命中 `moe 推理/moe inference/专家并行/专家卸载`），单纯提一句 MoE 的训练类论文归 `interconnect-collectives`，不要双挂。
- 打分：标题 + 关键字 + 介绍里命中 `core` 记 3 分、`patterns` 记 1 分；命中 `stop` 直接丢弃；每篇最多归 2 个方向。
- 状态 `研究方向/_state.json` 记录已收录标题，保证追加幂等（同日期重跑输出 0 new）。
- 索引 `研究方向/00-索引.md` 由脚本重写：方向、累计篇数、最近更新。

### 标注待确认

把需要澄清的边界写成 `研究方向/标注待确认.md`，**每节自带材料**：标题、标注、出处、关键字、完整中文介绍，
末尾留一空行 `你的回答：`。用户会在文件里直接作答；不要只报标题让他回忆。
拿到回答后按**改标签**处理：翻转 01/02 里的 `- [x]`，重跑 10 → 12 → 14 → 13，再删方向页与 `_state.json` 重跑 11。
判断性的改动（例如用户说「非常相关或一般靠前」）要明确指出自己选了哪个，便于他一句话否决。

## 数据与脚本

```
_tools/weekly.py              抓取+解析+分类+补出处+抓摘要/引言+渲染 00/01/02
_tools/4_make_intro_inputs.py 生成简介批次输入（读 sources.json）
_tools/5_merge_intros.py      把子代理产出合并进 01/02
_tools/6_validate_intros.py   批次级检查
_tools/7_validate_docs.py     唯一的文档检查：整文件自洽（共N篇/分组计数/每块结构）
_tools/8_add_labels.py        四档勾选框（保留已勾，旧「高度相关」→ 非常相关）
_tools/10_collect_labels.py   读回四档标注 → labels.json
_tools/12_high_relevance.py   首版 03/04（含「收录」勾选框）
_tools/14_probe_fulltext.py   探测全文可得性 → availability.json
_tools/13_build_reviews.py    终版 03/04（过滤无原文 + 作者/分段介绍）
_tools/prep_focus_inputs.py   抽出现有介绍，按 26 篇一批供重写
_tools/apply_focus.py         把重写结果写回 01/02（整段）与 03/04（分段）
_tools/19_extra_abstracts.py  给 † 块用 OpenAlex/arXiv 补完整摘要 → extra_abstracts.json
_tools/20_merge_extra.py      用新摘要重写的介绍替换 † 块并去掉 †
_tools/24_dedupe_history.py    老周补做跨周去重（同标题跳过、更新表头与 00）
_tools/23_split_from_analysis.py 把 analysis 里的 segments 转成 13 要读的 split/outN.json
_tools/25_llm_prefilter.py    每周 A2b：出 judge_in_N.json（25 篇/批，title/keywords/intro-260）
_tools/26_apply_judge.py      A2b：judge 与 16 规则集成（drop 需 judge=drop 且规则分<=2）+ 与 labels 对账
_tools/21_relevance.py        从已标注周学习相关/不相关词典（→ relevance_lexicon.json）
_tools/22_rank_week.py        用词典重筛 + 按相关性从强到弱排序（01 平铺无分组）
_tools/16_classify_week.py    方向规则打分（对上周标签校准）
_tools/17_filter_apply.py     应用过滤（标签/规则/人工/CCF） + 去重
_tools/18_filter_report.py    往 00-本周总览.md 写 2–3 句过滤摘要（不另出 md）
_tools/11_directions.py       只收录勾过的论文 → 研究方向/*.md + 索引（条目拷自 03/04 块）
_tools/27_rebuild_directions.py 一次性迁移：把旧的方向页条目从 01/02 版式重建成 03/04 版式
_data/<date>/{scholar_json,papers3.json,papers_final.json,enrich.json,sources.json,
              intro_input,intro_out,labels.json,availability.json,analysis,split}
```

`D:/Academics` 是 git 仓库：**只有用户明确说提交时才 git add/commit/push**。旧的 `1_fetch_mail / 2_parse_classify /
3_generate_docs / 4_fetch_abstracts / enrich*` 已并入 `weekly.py` 并删除，不要重建。

## 坑（都是踩过的）

- `re.X` 会吞掉字面量里的空格（`"climatic change"` → `"climaticchange"`），带空格的分支永远不匹配；本条全用 `re.I` 单行模式。
- 统计 `gse_alrt_title` 会重复计数：每封邮件 `<style>` 里也出现两次。
- Scholar 的会议名被截断；OpenAlex 里新会议 `primary_location.source` 可能为 null，但 `raw_source_name` 仍是全名。
- dblp 有反爬墙、Semantic Scholar 无 key 会 429、dl.acm.org 403、computer.org 只给 JS 壳 —— 别去爬，走 OpenAlex/Crossref。
- 合并简介前必须整体重渲染文档；同一份文件二次注入会把每段简介复制一遍。
- 所有按标题索引的脚本必须共用同一个归一化（去掉全部非字母数字与中文），否则「arXiv 全被判成只有片段」。
- 预印本按标题匹配要严：去掉 `vN`、difflib > 0.9，否则会把别人的摘要接到这篇上。
- 子代理的 `keywords` 有两种坏形状（分隔符字符串、或只有一个元素的数组），`isinstance(list)` 查不出来；合并前按 `[、,，;；/|]` 拆开并断言 ≥3 个。
- 勾选框锚在简介段落之后（`**关键字**：` 下一条非空行），不要按 `(?=### )` 切最后一块插到附录后面。
- 插入必须幂等：先剥掉旧标记行再补一组；「存在就跳过」的判断会检查到错误切片。
- 重命名库根目录要多点同步：每个脚本的 `ROOT`、cron 的 `workdir` 与 prompt 内路径、本 skill 里的路径。
- 标签写入器必须先记住哪一档被勾选再重写整组，纯删除重插会把一整周的标注清掉。
- 文档处理脚本用**白名单**（只 01/02），不要「除 00 以外所有 md」：03/04 也是 md，会被误校验、被注入第二组勾选框，更隐蔽的是 `10_collect_labels.py` 曾用 `0[1-4]-*.md`，把 03/04 同名条目的 label 覆盖成空值——27 篇突然变「未标注」、四档计数全部偏少。凡读周文档的脚本一律写 `0[12]-*.md`。
- 重建 03/04 会用 labels 覆盖文件，**抹掉「收录到研究方向」的勾**；这是独立于四档的标注，别处没有备份。能先读现文件就回填，实在要重建就明确告诉用户哪些需要重点。
- `build_sources()` 在代理受限时会卡在下载 PDF：一次跑到 20/89 就断，智能体会反复重跑 `weekly.py`，一小时无产出。抽引言超过约 10 分钟还没跑完，就改用 `--no-intro` 先出稿（介绍标 †），下次再补；不要让它自己重试超过两次。
- 每周任务被取消/中断后，未完成的 `<date>/` 与 `_data/<date>/` 要改名成 `*.incomplete`：`last_completed_run()` 看到 `papers_final.json` 就会把抓取窗口推到次日，漏掉中间几天的邮件。
- 标题匹配要留**归一化兜底**：Scholar 标题里常带 `\xa0`、`…`，子代理输出的标题与文档标题差一个不可见字符就合并不上（`5_merge_intros.py` 现在先用精确匹配、再走 norm 字典）。
- 校验「旧标签残留」不能用 `"高度相关" in block`：正文里本来就会出现“两者高度相关”这种句子，会误报 FAIL；只匹配行首的勾选行 `^- \[[ x]\] 高度相关$`。
- 会议论文大半只有 Scholar 片段（†），该补摘要再 review：`19_extra_abstracts.py` 走 OpenAlex DOI/标题；`†` 是 `5_merge_intros` 合并时才加的，新周只有 sources.json 可查，此时 19 会从未有 abstract 的 paper 标题出发（全量 193 标题能拿到 140）。补齐后先把 abstract 井回 sources.json 再跑 `4_make_intro_inputs`，介绍一次写到位，不用二次重写。拿不到的是 computer.org JS 壳页。arXiv `id_list` 查回来的标题可能是改过名的 v2。
- 子代理下 arXiv PDF 必须带代理 `curl -x socks5h://127.0.0.1:19828 -L`；不加代理 curl 会直接超时（exit 28），子代理会卡在 download 步不进（12-19 那次卡了 6 分钟还没落盘），不如自己下完直接写 analysis JSON。
- 子代理写 analysis 时必须逐字沿用输入里的 title（PDF 里的标题可能已经改过名，如 arXiv:2612.15197 原题 UnifiedKV、PDF 改叫 UnifiedSparse）；来源里注明“PDF 标题为 …”。
- `13_build_reviews.py` 需要 `analysis/batch*.json` 带 `segments`→用 `23_split_from_analysis.py` 转成 `split/out*.json`，否则 13 会按旧切片把分段粘在一起。
- 全文是准入门槛：没有 `%PDF-` 的论文直接剔除，不留占位。
- 只带 UA 的请求会被不少出版站点 403；加 `Accept: application/pdf,*/*` 复测一次再判死。
- 用 `re.split(r"\n(?=### )", text)` 拆块后重拼必须用 `"\n".join(parts)`：分隔符已被消耗，用 `"".join` 会把每个标题粘在上一个段落的句尾；`### ` 子串数不变但行首标题从 64 掉到 54，后续解析全错，检查时要数 `(?m)^### `。
- 不要用 heredoc 改 Python 脚本：反斜杠会被吞，`"\n\n"` 变成真实换行导致 `SyntaxError`；用 `write_file` / `patch`。
- 定时任务失败时不要让它整条重跑 `weekly.py`：每一轮都重新搜信 + 重下全部 PDF，能烧一小时还停在 `pdf intros 20/89`；`scholar_json/`、`sources.json` 的缓存只有跑完才有。先用同一日期 + `--no-intro` 拿到 00/01/02，再单独补引言。
- 中文标题归一化时不能把 `\u4e00-\u9fff` 清掉，否则所有中文标题被归一化成空串，校验全部误报。

## 维护约定

流程或格式每变一次（新增文件、改编号、改单篇字段、改定时任务），**同一次回复里就更新这份 skill**：改正文对应段落 + 必要时补一条 pitfall + 必要时升 version。不要等下一个人来考古。`references/interest-profile.md` 记录的是「为什么这样定」的决策根据，改动时同步对齐。

## 验收

- 分类计数之和 = 去重总数；01/02 每篇都有 `**关键字**：` 与一段介绍；不存在 `03-期刊论文.md` / `04-其他与疑似误报.md` 这类旧文件。
- 01/02 每块恰好一组四档勾选框，`高度相关` 残留为 0；`7_validate_docs.py` 两份文件都输出“内容自洽”。
- 03/04 只包含**确实下载到全文**的论文；标题在 labels 里但不在 03/04 中的，应当是探测失败的，不是漏做。
- 03/04 每篇：来源简写、第一作者、通信作者+课题组、关键字、链接、分段介绍（背景/问题/现有不足/方案，不带结果与性能数字）；没有致谢/章节结构/全作者表。
- 同一篇论文不会同时出现在两个分类文件里。
- `11_directions.py` 幂等：同日期二次运行每个方向都 `0 new`，方向页每个日期只有一节。

细节参考：`references/interest-profile.md`（标注体系、兴趣画像、方向维护、矛盾审计）与
`references/venue-metadata.md`（出处补全的来源与字段）。
