---
name: scholar-alert-digest
description: "Use when digesting Scholar alert mail. Weekly digests."
version: 2.0.0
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
- 必须走本地代理 `socks5h://127.0.0.1:19828`（端口来自 Windows Internet Settings，IMAP 超时先重查）。发信用 smtp，读信只用 IMAP。
- 库根目录 `D:/Academics/学术动态`，脚本在 `_tools/`，原始 JSON 在 `_data/<date>/`。C 盘紧张，全部产出放 D。
- 阅读环境是 VS Code + Markdown Preview Enhanced：勾选框点击会回写源文件，但**不开 autoSave**，勾完要 Ctrl+S；脚本改写后旧标签页不会自动重载。

## 定时任务

cron job `谷歌学术周报`（id `e9fbcc9bacbf`）每周六 09:00（+08:00）跑「周报」部分，`workdir=D:/Academics/学术动态`。
阶段 A 由这个定时任务跑；阶段 B、C 由对话驱动，不进 cron。

## 阶段 A：每周收（自动）

```bash
DATE=$(date +%F)                      # 产物目录名
python _tools/weekly.py --date $DATE   # 抓信→解析→分类→补出处→抓摘要/引言→渲染 00/01/02
python _tools/4_make_intro_inputs.py --date $DATE
#   → _data/$DATE/intro_input/*.json（~35 篇一批），分发给子代理写简介
python _tools/5_merge_intros.py --date $DATE
python _tools/8_add_labels.py --date $DATE     # 每篇加四档勾选框
python _tools/7_validate_docs.py --date $DATE  # 权威校验；必须 ALL CHECKS PASSED
```

`weekly.py` 的要点：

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

- 勾选框必须在标题正下方：`11_directions.py` 只从那里读。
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
_tools/7_validate_docs.py     文档级检查（权威，只认 01/02）
_tools/8_add_labels.py        四档勾选框（保留已勾，旧「高度相关」→ 非常相关）
_tools/10_collect_labels.py   读回四档标注 → labels.json
_tools/12_high_relevance.py   首版 03/04（含「收录」勾选框）
_tools/14_probe_fulltext.py   探测全文可得性 → availability.json
_tools/13_build_reviews.py    终版 03/04（过滤无原文 + 作者/分段介绍）
_tools/prep_focus_inputs.py   抽出现有介绍，按 26 篇一批供重写
_tools/apply_focus.py         把重写结果写回 01/02（整段）与 03/04（分段）
_tools/11_directions.py       只收录勾过的论文 → 研究方向/*.md + 索引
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
- 全文是准入门槛：没有 `%PDF-` 的论文直接剔除，不留占位。
- 只带 UA 的请求会被不少出版站点 403；加 `Accept: application/pdf,*/*` 复测一次再判死。
- 用 `re.split(r"\n(?=### )", text)` 拆块后重拼必须用 `"\n".join(parts)`：分隔符已被消耗，用 `"".join` 会把每个标题粘在上一个段落的句尾；`### ` 子串数不变但行首标题从 64 掉到 54，后续解析全错，检查时要数 `(?m)^### `。
- 不要用 heredoc 改 Python 脚本：反斜杠会被吞，`"\n\n"` 变成真实换行导致 `SyntaxError`；用 `write_file` / `patch`。
- 中文标题归一化时不能把 `\u4e00-\u9fff` 清掉，否则所有中文标题被归一化成空串，校验全部误报。

## 维护约定

流程或格式每变一次（新增文件、改编号、改单篇字段、改定时任务），**同一次回复里就更新这份 skill**：改正文对应段落 + 必要时补一条 pitfall + 必要时升 version。不要等下一个人来考古。`references/interest-profile.md` 记录的是「为什么这样定」的决策根据，改动时同步对齐。

## 验收

- 分类计数之和 = 去重总数；01/02 每篇都有 `**关键字**：` 与一段介绍；不存在 `03-期刊论文.md` / `04-其他与疑似误报.md` 这类旧文件。
- 01/02 每块恰好一组四档勾选框，`高度相关` 残留为 0；`7_validate_docs.py` 输出 `ALL CHECKS PASSED`。
- 03/04 只包含**确实下载到全文**的论文；标题在 labels 里但不在 03/04 中的，应当是探测失败的，不是漏做。
- 03/04 每篇：来源简写、第一作者、通信作者+课题组、关键字、链接、分段介绍（背景/问题/现有不足/方案，不带结果与性能数字）；没有致谢/章节结构/全作者表。
- 同一篇论文不会同时出现在两个分类文件里。
- `11_directions.py` 幂等：同日期二次运行每个方向都 `0 new`，方向页每个日期只有一节。

细节参考：`references/interest-profile.md`（标注体系、兴趣画像、方向维护、矛盾审计）与
`references/venue-metadata.md`（出处补全的来源与字段）。
