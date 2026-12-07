# Research-interest profile for the digest

How the weekly digest learns what the user actually works on, and how that knowledge changes
ranking, annotation and filtering. Load this when the task is "prioritize / filter / learn from"
the digest rather than "generate another week".

## Why keyword rules alone fail

A digest of ~300 papers is dominated by LLM / network / cache vocabulary, so a naive
"does it contain my keywords" filter marks most of the corpus relevant. Durable signals, strongest
first:

1. **Authors already followed** — every Scholar alert email subject is `<author> - …`, so the
   followed-author list is a hand-curated seed set. Parse it from the alert subjects.
2. **Papers the user engaged with** — titles they asked about in conversation, and the paper
   directories under the notes repo (`D:\Academics`), which are effectively a research portfolio.
3. **Explicit labels** — the four-level checkbox group in each weekly markdown (below).
4. **Implicit behaviour** — Gmail read/star flags on alert mails, and Scholar "save" clicks
   (the latter needs the user's account, no API).

## Label conventions (must match the generator)

Each paper ends with exactly one four-line group:

```
- [ ] 非常相关      # 我感兴趣的领域
- [ ] 一般相关      # 关注的领域，但不是当前研究重点，知道进展即可
- [ ] 相关性弱      # 在我相关领域的研究背景内，但不是关注方向
- [ ] 完全不相关    # 既不是研究领域也不在研究背景内
```

The four levels are two orthogonal cuts, which is why three levels were not enough: the top two
describe *degree of attention*, the bottom two describe the *boundary of the field*.

- Plain checkboxes, no radios: the reader ticks one, but multiple ticks are legal. Resolve a tie to
  the highest level (非常 > 一般 > 弱 > 完全不相关).
- **Unticked means unknown, not negative.** Only 完全不相关 is a hard negative; 相关性弱 is a soft
  one (known but not worked on) — useful for learning the boundary, not for excluding a topic.
- Labels are read back from the markdown itself (`- [x]`), so they survive git and need no separate file.
- The generator must preserve existing ticks when re-run, and map the retired `高度相关` label to
  `非常相关` (it was the old top tier).
- Expect 20–40 ticks per week, not full coverage — that is enough signal.

## Reading environment

The user reviews the digest in VS Code with **Markdown Preview Enhanced**, which writes checkbox
clicks back into the source file; VS Code's built-in preview cannot toggle them. No autoSave is
configured, so a label reaches disk only after Ctrl+S, and a tab opened before a regeneration keeps
showing the old buffer. When the user says "the file did not change", verify on disk first
(`grep -c 非常相关 <file>`): if the new labels are there, ask them to revert the tab rather than
rewriting the file and wiping their ticks.

## profile.json (keep in `_data/`)

```
{
  "topics": {"可重构数据中心网络": 3.0, "KV cache": 2.5, ...},
  "positive_authors": ["Chuanxiong Guo", ...],
  "negative_topics": ["碳排", "土地利用", "供应链"],
  "seed_papers": ["Occamy", "LinkPass", ...]
}
```

Seeding: followed authors + repo directory names + papers the user asked about. Ask the user to
edit the seed once rather than guessing silently. While 非常相关 samples are scarce, fold
非常+一般 into the positive class and train 弱/完全不相关 as negatives; split the classes only
after a dozen weeks of labels.

## Scoring and bucketing

score = weighted topic hits + author hits (self / followed / second-hop co-author) + venue tier
(SIGCOMM, NSDI, SOSP, OSDI, ASPLOS, SC, ICML, NeurIPS… > workshop > generic journal).

Four tiers, four dispositions (the user confirmed the appendix choice):

| label | where it goes | what it gets |
|---|---|---|
| 非常相关 | top of the body | copied into `03-非常相关论文.md` with authors + rewritten intro (only when full text is fetchable) |
| 一般相关 | body | copied into `04-一般相关论文.md`, same treatment as 非常相关 |
| 相关性弱 | nowhere | counted in the summary only (the old 04 appendix was dropped) |
| 完全不相关 | nowhere | counted in the summary only |

Never delete papers from 01/02 — cold-start profile misfires are common, and those two files are the
recoverable record. The relevance documents 03/04 are derived views: they only carry what the user asked
to see, and they get regenerated on every review.

## Feedback loop

- Preferred: after generating, ask one question — "这周哪几篇判断错了？" with a few papers as
  multi-select; write the answers back into weights and negative topics.
- Cheaper fallback: mine Gmail read/star flags on that week's alert mails as implicit positives;
  confirm the user is willing before relying on it.
- Without one of these the profile drifts within a few weeks; do not ship ranking without a loop.

## Author graph (the second half of the request)

From 非常相关 papers + papers the user asked about, extract first author, corresponding author and
frequent co-authors, then produce two lists:

- followed but rarely hitting → candidates to mute;
- not followed but recurring → candidates to subscribe, with the Scholar author-page link so the
  user can click "follow" in one pass.

## `03-非常相关论文.md` / `04-一般相关论文.md` (implemented: `12_high_relevance.py`)

Run after the user ticks the four tiers: two files per week, 非常相关 and 一般相关, each paper with
venue, direction tag, keywords, full Chinese intro and link. `相关性弱` / `完全不相关` / unticked
papers stay out; journals are never rendered.

**Each heading carries a two-option gate** (`- [ ] 收录到研究方向` / `- [ ] 不收录`) directly under the
title. Nothing enters `研究方向/` without a tick — the first version filed every non-journal paper and
the user rejected it ("没必要把本周所有论文都收录进来"). Keep the pair directly under `### <title>` so
the reader meets it before the metadata bullets. Note that `12_high_relevance.py` and `13_build_reviews.py`
rebuild the files from `labels.json`, so a rebuild **does** drop existing ticks — run 13 before the user
ticks 收录, and if you must rebuild afterwards, re-emit every `- [x] 收录到研究方向` you can still see in
the old file.

## Analysis lives inside 03/04 (implemented: `13_build_reviews.py`)

The user first asked for separate 05/06 analysis documents and then merged them back into 03/04 — one file per
tier, analysis inline. Do not recreate 05/06.

Per paper, in this order:

```
### <完整标题>
- [ ] 收录到研究方向
- [ ] 不收录

- 来源：<会议简写，如 HotNets'26；无会议信息写 arXiv:2611.32057>
- 第一作者：<英文名（单位中文名）>
- 通信作者：<姓名（单位），课题组/团队；判不出来就写「未明确标注通讯作者」>
- 关键字：<…>
- 链接：<原文链接>

**背景**：<…>

**问题**：<…>

**现有不足**：<…>

**方案**：<…>
```

The intro is split into 2–4 labelled paragraphs (背景/问题/现有不足/方案) — a light
四要素 nod, not a template. Rules: only cut and re-join the text already written, never add facts or numbers;
skip a label when the paragraph does not naturally have that beat (most papers have no 现有不足); there is deliberately no 结果 paragraph — the user does not read experiments or performance numbers. If a paper's intro cannot be split cleanly, keep it as one paragraph (`single: true`). Splitting is a
delegated step (6–14 papers per child) writing `_data/<d>/split/out*.json`; `13_build_reviews.py` renders
whichever form it finds.

Length is a target, not a cap: ~500 characters is ideal but shorter is fine when the paper has little to say.
What the user actually reads is 背景 → 问题 → 方案; experiment results and performance numbers ("提升 1.9 倍",
"降低 38%") are noise and should be dropped from both 01/02 and 03/04 intros. Keep only non-numeric facts about
deployment scale when they explain why the problem matters.

What NOT to emit: the full proceedings name, an all-authors table, 四要素 1–4, 致谢与资助, 章节结构. The
checkbox pair must sit directly under the heading — `11_directions.py` only reads ticks from there.

**Full text is the admission ticket.** Probe each 非常/一般 paper's link once and cache
`{title, label, link, pdf}` in `_data/<d>/availability.json`; only `%PDF-` responses count. Papers with no
obtainable PDF are removed from 03/04 entirely (找不到原文就不整理进非常相关或一般相关), not kept with a
「原文不可获取」 note. Probe with a browser UA **plus** `Accept: application/pdf,*/*` — a bare UA 403s some
public PDFs (TENURE was misjudged this way). ACM DL, computer.org and OpenReview stayed blocked; no arXiv
preprint existed for them.

Fan out with `delegate_task`, 6–7 papers per child, each downloading and reading pages 1–3
(`pdftotext -f 1 -l 3 -layout`) and returning JSON `{title, source, first_author, corr_author, intro}`.
Match titles case-insensitively (a child may write "of" where the digest has "Of"). Never invent authors,
affiliations or numbers to fill a field.

## Collecting labels (implemented: `10_collect_labels.py`)

`python _tools/10_collect_labels.py --date <d>` parses 01 and 02 only (03/04 are derived from it, never its inputs) and writes `_data/<d>/labels.json`
keyed by title: `{label, venue, keywords, intro, file, tag}`, with `label: ""` for unticked
papers. It prints per-tier counts. Run it only when the user says they finished reviewing, and
report the unticked ones — a paper silently missing a tick looks like a negative sample later.

## Applying the user's written answers

The user answers the boundary questions inline in `研究方向/标注待确认.md` (`你的回答：…`). Treat those
answers as label edits, not as prose to summarise:

1. Read the file and turn each answer into `{title → new tier}`; if the answer is ambiguous ("非常相关 or
top of 一般相关"), pick one, and say in the reply which one you picked so it can be vetoed in one line.
2. Flip the checkbox lines in 01/02 directly: tick the corrected tier, untick every other tier in that
block, leave the intro untouched. Never rewrite a whole block by hand — the intros are long and easy to
corrupt.
3. Re-run `10_collect_labels.py` → `12_high_relevance.py` → `13_build_reviews.py` so 03/04 and the counts reflect
   the fix (13 restores the author/intro analysis after 12's one-sentence first cut).
4. Delete `研究方向/<slug>.md` + `_state.json` and re-run `11_directions.py`: the ledger is append-only, so
without the reset a corrected paper keeps its old tier position and old membership.
5. Re-run `7_validate_docs.py`; blocked checkboxes or a block with two ticks show up there.

Keep the questions paper-scoped with the full Chinese intro attached — the user reviews the answers days
later and cannot map a bare title back to a paper.

## Research directions (implemented: `11_directions.py` + `_tools/directions.json`)

Each direction keeps one continuously updated digest under `学术动态/研究方向/`:

```
研究方向/00-索引.md          # table: direction | total papers | last week
研究方向/<slug>.md           # "## <date>（新增 N 篇）" sections, newest appended
研究方向/_state.json         # {slug: [titles]}; the dedupe ledger
```

Config shape per direction: `{slug, name, desc, patterns[], core[]}`. Assignment rule:

- **only papers whose 收录 box is ticked in 03/04 are admitted** — the tick is the sole admission
  signal; a 非常相关 label alone is not enough, and unticked papers are not "undecided", they are out;
- a **core** hit puts the paper in that direction outright;
- otherwise it needs ≥3 plain `patterns` hits, to stop generic vocabulary from absorbing the corpus;
- at most two directions per paper, highest score first, `stop[]` (satellite, quantum, video analytics,
  UAV, climate…) rejects the paper up front;
- `完全不相关` papers are never written into a direction file — they are counted only;
- journals (`cat == "journal"`) and noise are skipped too: the user treats journals as low-value, so they must
  not inflate a direction's running list even though classification still counts them.

Set the direction list from the labels, not from the field in general. For this user the stable set is
数据中心网络与传输 / AI 集群互联与集合通信 / LLM 推理服务系统 / Agent 负载与长上下文服务 / MoE 与并行推理,
and 非常相关 concentrates in the first two: RDMA, congestion control, in-network assistance, collectives,
tensor parallelism; LLM serving is a secondary interest (mostly 一般/弱); agent papers are interesting as a
*workload* for serving systems, not as agents applied to other domains.

The actual selection criterion he stated is **proximity to cluster infrastructure and switch hardware** — he
builds switches and needs to track what the layer above will demand. That cuts across topic labels:

- KV-cache *scheduling* is in (it changes cluster memory/bandwidth needs); KV-cache privacy, side channels,
  memory-safety checkers and checkpoint management are out.
- Agent systems are in only for what the workload asks of the infra (workflow scheduling, dependency-aware
  transport, long-context traffic); agents used to solve quantum compilation / robotics / kernel verification are out.
- Measurement and auto-tuning papers are downweighted even on a hot system; design papers that change
  communication or parallelism stay in.
- Out of field entirely: blockchain, network simulators (even RDMA ones), satellite/LEO, quantum, UAV/IoV,
  federated learning and differential privacy.

Keep those as `stop[]` entries so a paper about congestion control in a blockchain or a flow-level simulator
never lands in a direction file.

Pitfalls that cost iterations here:

- Generic patterns (`调度`, `scheduling`, `batch`, `serving`) match half the digest — one direction grabbed
  115 of 286 papers and pulled in a collectives paper. Put such words in `patterns` only, never in `core`,
  and check the per-direction counts before believing the split.
- Truncate the stored intro on a sentence boundary (`。`), not at a fixed character count, or the running
  digest stores paragraphs that stop mid-clause.
- Re-running must be append-only: the `_state.json` ledger makes a second run report `0 new`. Verify that
  explicitly; a direction file that grows on every rerun is useless as a history.
- The ledger cuts both ways: after the user corrects a label, an append-only rerun keeps the paper in the
  direction and tier position it first landed in. To apply corrections, delete `研究方向/<slug>.md` and
  `_state.json` and regenerate the whole set — cheap while only one or two weeks exist, and the only way the
  tier order inside a week reflects the final labels.

## Narrow slices: no separate file

An agent-workflow slice (`06-Agent工作流.md`) was tried and retired — agent work is already one of the
research directions, so a second weekly file duplicated it. Keep slice-specific filtering rules (agent term
in title/keywords, LLM anchor, RL/MARL and UAV/IoV/video-analytics exclusions) for when a one-off slice is
asked for, but write it under `研究方向/` or produce it once on request, never as a standing weekly artifact.

## Contradiction audit (do this before trusting any weighting)

Two cheap passes over `labels.json`:

1. **Direction × label table** — a direction holding both 非常相关 and 完全不相关 means either two distinct
   sub-topics or a boundary the user has not articulated.
2. **Nearest-positive similarity** — for each 弱/完全不相关 paper, the highest Jaccard overlap (title +
   keywords) against a 非常/一般 paper; surface the top ~10 pairs.

Write the findings to `研究方向/标注待确认.md` as paper pairs + one question each, then ask the user by
number in chat. Do not adjust weights, relabel, or drop papers from the audit — the answers are what make
next week's ranking better.

## Still to build

- `12_learn_profile.py` — fold labels into `profile.json` (topic term counts, authors from
  `papers_final.json`, negative topics) and print a diff. `12_high_relevance.py` only renders 03/04; the
  per-paper author/intro pass is delegated and editorial, so neither learns weights yet.
- `weekly.py` — read `profile.json`, score each paper, sort sections by bucket, annotate headings.
