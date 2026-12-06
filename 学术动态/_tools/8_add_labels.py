#!/usr/bin/env python3
"""Insert the four relevance checkboxes after each paper's intro (idempotent, normalizing).

Obsidian/VSCode have no radio buttons, so four checkboxes are written and the reader ticks one.
Any pre-existing checkbox lines (including the older 3-level trio) are stripped first, so
re-running never duplicates them.
"""
import argparse, os, re

ROOT = r"D:\Academics\学术动态"
BOXES = ["- [ ] 非常相关", "- [ ] 一般相关", "- [ ] 相关性弱", "- [ ] 完全不相关"]
BOX_RE = re.compile(r"^\s*- \[[ xX]\] (非常相关|一般相关|相关性弱|完全不相关|高度相关)\s*$")


LEGACY = {"高度相关": "非常相关"}
PRIORITY = ["非常相关", "一般相关", "相关性弱", "完全不相关"]


def label_block(block):
    """Return the block with exactly one checkbox group after the intro paragraph.

    Preserves an existing tick (including the legacy 高度相关 label, mapped to 非常相关);
    ties resolve to the highest tier.
    """
    if not block.startswith("### ") or "**关键字**：" not in block:
        return block
    chosen = None
    for l in block.split("\n"):
        m = BOX_RE.match(l)
        if m and "[x]" in l.lower().replace(" ", ""):
            name = LEGACY.get(m.group(1), m.group(1))
            if chosen is None or PRIORITY.index(name) < PRIORITY.index(chosen):
                chosen = name
    lines = [l for l in block.split("\n") if not BOX_RE.match(l)]
    # locate keywords line and the intro paragraph (first non-empty line after it)
    kw = next((i for i, l in enumerate(lines) if l.startswith("**关键字**：")), None)
    if kw is None:
        return block
    j = kw + 1
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    if j >= len(lines) or lines[j].startswith(("#", "- ", "**")):
        return block  # no intro paragraph to anchor on
    boxes = [(f"- [x] {b[6:]}" if chosen and b[6:] == chosen else b) for b in BOXES]
    out = lines[:j + 1] + [""] + boxes + lines[j + 1:]
    # collapse runs of blank lines
    cleaned = []
    for l in out:
        if l.strip() == "" and cleaned and cleaned[-1].strip() == "":
            continue
        cleaned.append(l)
    return "\n".join(cleaned)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    out = os.path.join(ROOT, a.date)
    for fname in sorted(os.listdir(out)):
        if not fname.endswith(".md") or fname.startswith("00"):
            continue
        path = os.path.join(out, fname)
        text = open(path, encoding="utf-8").read()
        parts = re.split(r"\n(?=### )", text)
        new = "\n".join(label_block(p) for p in parts)
        if not new.endswith("\n"):
            new += "\n"
        open(path, "w", encoding="utf-8").write(new)
        print(f"{fname}: blocks={len(parts) - 1} sets={new.count('- [ ] 非常相关')}")


if __name__ == "__main__":
    main()
