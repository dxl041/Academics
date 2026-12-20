# academic-updates — 学术动态流水线的 skill 备份

这份目录不是工作目录，只是 **skill 的只读备份**，跟着 `D:/Academics` 仓库走，防止 Hermes profile 被重装/换机时把流程知识弄丢。

- 运行时真正加载的是：`C:\Users\admin\AppData\Local\hermes\skills\research\scholar-alert-digest\`
- 这里的内容是它的镜像：`SKILL.md` + `references/`
- 实际脚本与产物在：`D:\Academics\学术动态\`（`_tools/` 脚本、`_data/` 中间数据、`<date>/` 周报、`相关性词典.md`）
- 深度分析在主目录 `D:\Academics\<短名>/`，登记在 `D:\Academics\00-深度分析清单.md`（`学术动态/研究方向/` 已删除）

## 什么时候更新

流程或格式每变一次（新增文件、改编号、改单篇字段、改定时任务），先改运行时的 skill，再把这两处同步：

```bash
cp "C:/Users/admin/AppData/Local/hermes/skills/research/scholar-alert-digest/SKILL.md" \
   "D:/Academics/academic-updates/scholar-alert-digest/"
cp -r "C:/Users/admin/AppData/Local/hermes/skills/research/scholar-alert-digest/references" \
   "D:/Academics/academic-updates/scholar-alert-digest/"
```

## 内容速查

- 阶段 A（每周六 cron `e9fbcc9bacbf`）：`weekly.py` → 简介子代理 → `5_merge_intros.py` → `8_add_labels.py` → `7_validate_docs.py`，产物只有 `00/01/02`
- 阶段 B（review 后手动）：`10_collect_labels` → `12_high_relevance` → `14_probe_fulltext` → 逐篇分析 → `13_build_reviews`（每篇带「需要深度分析」勾选框）
- 阶段 C（review 03/04 后手动）：勾「需要深度分析」的论文按 `acadamic-paper-research` 在主目录建目录精读，并登记到 `00-深度分析清单.md`
- 阶段 A2/A2b/A3：`16/17/18` 规则+CCF 过滤、`25/26` LLM 语义预筛、`21/22` 相关性排序、`29_export_lexicon` 生成 `相关性词典.md`
- 只收会议 + arXiv；期刊/其他/误报只统计不出文件；找不到原文的论文不进 03/04
