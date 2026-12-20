# Academics

学术论文分析库。每篇论文一个子目录，结构约定如下（2026-11 统一整理）：

```
<论文简称>/
├── <论文简称>.pdf              # 论文原文
├── running_notes.md            # 唯一主文档：翻译 + 精炼笔记 + 深度分析章节
├── 疑问.md                     # 用户自己的 review 随笔（自动流程不创建）
├── *.pptx                      # 组会汇报等二次产出
├── image*.png                  # 被 running_notes 内嵌引用的插图
└── .pages/                     # 中间缓存（点开头：Obsidian 不索引、git 不跟踪）
    ├── fulltext.txt            # 全文提取（===== PAGE N ===== 分页标记）
    ├── page_NN.txt             # 逐页提取文本
    └── *_翻译*.md              # 译文等中间产物
```

- 顶层只放**直接结果**（PDF、笔记、图、PPT）；凡能从 PDF 重新生成的文本、译文一律进 `.pages/`。
- 深度分析不单独成文，作为 `## 8. 深度分析` 章节并入 `running_notes.md`；阅读导览/`*_指南.md` 属中间产物，进 `.pages/`，顶层不出现 `critique.md` / `*_指南.md`。
- 一个目录里有多份文档时（如 `MRC_SRv6/` 含论文 + 配套规范），`.pages/` 下按 PDF 名分子目录：
  `.pages/<pdf名>/{fulltext.txt,page_NN.txt,...}`。
- `.pages/` 已写入 `.gitignore`（可重建，避免仓库膨胀）；PDF 与笔记正常入库。

## 目录速览（2026-12 起）

- `00-深度分析清单.md`：主目录里每篇深度分析论文的登记表（论文/目录/来源/加入日期/分析状态/review 状态/收录方向/入方向页/备注）
- `学术动态/`：每周 Google Scholar 周报流水线（`<date>/00~04.md`、`_tools/`、`_data/`、`相关性词典.md`）；**只用来更新每周动态**
- `acadamic-paper-research/`、`academic-updates/`：两个 skill 的仓库快照（仅供推送 GitHub，Hermes 不从这里加载）；实际生效的 skill 在 `~/.hermes/skills/`，改动后用 robocopy/cp 覆盖快照再提交
- 其余 `<短名>/`：值得深入分析的高价值论文各占一个目录

已废弃：`学术动态/研究方向/`（方向页）、`11_directions.py`、`00-过滤结果.md`。

---

# Agent 使用方法

## hermes
直接hermes
或者 hermes -c <某个session的名称>

## DeepSeek harness
直接在终端运行下述命令，会自动弹开一个浏览器窗口（有记录历史会话）
npm @deepseek-ai/dsh web

或者 npm exec @deepseek-ai/dsh web
