# -*- coding: utf-8 -*-
"""生成 3 页论证 PPT（16:9，深色极简）。"""
import math
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

W, H = 13.333, 7.5
BG     = RGBColor(0x0B, 0x12, 0x20)
CARD   = RGBColor(0x14, 0x1C, 0x2E)
CARD2  = RGBColor(0x18, 0x22, 0x38)
TXT    = RGBColor(0xE8, 0xEE, 0xF7)
SUB    = RGBColor(0x93, 0xA4, 0xBF)
MINT   = RGBColor(0x35, 0xE0, 0xA1)
AMBER  = RGBColor(0xF2, 0xB5, 0x44)
BLUE   = RGBColor(0x6A, 0xA9, 0xFF)
DIM    = RGBColor(0x5B, 0x6B, 0x86)
FONT   = "微软雅黑"

warn = []

def set_run(run, size=14, color=TXT, bold=False, font=FONT, spacing=None):
    f = run.font
    f.size = Pt(size); f.bold = bold; f.color.rgb = color; f.name = font
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set("typeface", font)
    if spacing is not None:
        rPr.set("spc", str(int(spacing * 100)))

def textbox(slide, x, y, w, h, lines, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT,
            line_spacing=1.25, name=""):
    """lines: list of dicts(text,size,color,bold,space_before,align)"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0; tf.margin_right = 0; tf.margin_top = 0; tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    total_h = 0
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = ln.get("align", align)
        p.line_spacing = line_spacing
        if ln.get("space_before"):
            p.space_before = Pt(ln["space_before"])
        r = p.add_run(); r.text = ln["text"]
        set_run(r, ln.get("size", 14), ln.get("color", TXT), ln.get("bold", False),
                spacing=ln.get("spacing"))
        size = ln.get("size", 14)
        cpl = max(1, int(w * 72 / size * 1.02))
        n = max(1, math.ceil(visual_len(ln["text"]) / cpl))
        total_h += n * size * line_spacing / 72 + ln.get("space_before", 0) / 72
    if total_h > h * 1.02:
        warn.append(f"OVERFLOW {name or lines[0]['text'][:12]}: need {total_h:.2f}in > box {h:.2f}in")
    return tb

def visual_len(s):
    return sum(1.0 if ord(c) > 127 else 0.55 for c in s)

def rect(slide, x, y, w, h, fill=CARD, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line; s.line.width = Pt(1)
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            s.adjustments[0] = radius
        except Exception:
            pass
    return s

def bar(slide, x, y, w, h, color):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = color
    s.line.fill.background(); s.shadow.inherit = False
    return s

def new_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid(); s.background.fill.fore_color.rgb = BG
    return s

def kicker(slide, num, label, color=MINT):
    textbox(slide, 0.85, 0.52, 3.0, 0.3,
            [dict(text=f"{num}  /  {label}", size=12, color=color, bold=True, spacing=1.2)],
            name="kicker")

def footer(slide, page, src):
    bar(slide, 0.85, 6.86, 11.63, 0.012, RGBColor(0x25, 0x31, 0x47))
    textbox(slide, 0.85, 6.98, 10.6, 0.3, [dict(text=src, size=8.5, color=DIM)], name="src")
    textbox(slide, 12.05, 6.98, 0.45, 0.3,
            [dict(text=f"{page}/3", size=9, color=DIM, align=PP_ALIGN.RIGHT)], name="pg")

prs = Presentation()
prs.slide_width = Inches(W); prs.slide_height = Inches(H)

# ============ Slide 1 ============
s = new_slide(prs)
kicker(s, "01", "问题")
textbox(s, 0.85, 0.92, 11.6, 0.85,
        [dict(text="交换机排序窗口，正在成为智算网络的硬约束", size=31, bold=True)],
        name="s1title")
textbox(s, 0.85, 1.72, 11.4, 0.4,
        [dict(text="客户已把「逐包」写进标书，却没有配套的排序保护", size=15, color=SUB)],
        name="s1sub")

cards = [
    ("≈ 26 µs", MINT,  "800G 端口可用重排窗口", "165MB 共享缓存 ÷ 64 口 ≈ 2.6MB/口"),
    ("100 µs+", AMBER, "多路径时延差",           "拥塞排队 / 光电异构 / 跨域长距"),
    ("1–2 年",  BLUE,  "IEEE 802.1 PSR 窗口",    "2024 立项 → 2026 细化 → 2027–28 成文"),
]
for i, (big, color, lab, note) in enumerate(cards):
    x = 0.85 + i * 4.0
    rect(s, x, 2.42, 3.72, 2.02, CARD)
    bar(s, x, 2.42, 0.055, 2.02, color)
    textbox(s, x + 0.32, 2.62, 3.1, 0.72, [dict(text=big, size=34, bold=True, color=color)], name=f"stat{i}")
    textbox(s, x + 0.32, 3.36, 3.1, 0.34, [dict(text=lab, size=13.5, bold=True)], name=f"lab{i}")
    textbox(s, x + 0.32, 3.70, 3.15, 0.6, [dict(text=note, size=10.5, color=SUB)], line_spacing=1.2, name=f"note{i}")

rect(s, 0.85, 4.78, 11.63, 1.42, CARD2)
bar(s, 0.85, 4.78, 0.055, 1.42, AMBER)
textbox(s, 1.22, 4.99, 10.9, 1.0, [
    dict(text="标准给出的答案仍然是粗粒度的", size=13, color=AMBER, bold=True),
    dict(text="「缓冲压力 → PFC / ECN / credit 反压 → 源端降速」，只缓解、不保证；没有「不溢出」的准入条件。",
         size=15.5, space_before=6),
], name="s1band")
footer(s, 1, "来源：[39] IEEE 802.1 1-26-0048（缓冲深度 / 反压原文）；[67] 中国电信天翼云 400G 集采；[79] 中国移动 RoCE 集采")

# ============ Slide 2 ============
s = new_slide(prs)
kicker(s, "02", "方案")
textbox(s, 0.85, 0.92, 11.6, 0.62,
        [dict(text="排序能力感知 + 速率 / 缓存联合控制", size=31, bold=True)], name="s2title")
textbox(s, 0.85, 1.60, 11.4, 0.4,
        [dict(text="把「目的端排序能力」变成端到端可约束的变量", size=15, color=SUB)], name="s2sub")

steps = [
    ("1", "感知", MINT, "出口重排窗口占用率 / 剩余深度", "能力四元组 { W, N, T, policy }"),
    ("2", "约束", AMBER, "每流在途上限 = f ( W, Δ )", "rate-based 闭环，降速优先于丢包"),
    ("3", "协同", BLUE, "沿途 buffer 预留 + 准入判据", "λ · ( Δ + ε ) ≤ W_eff"),
]
for i, (n, name, color, l1, l2) in enumerate(steps):
    x = 0.85 + i * 4.0
    rect(s, x, 2.22, 3.72, 2.05, CARD)
    textbox(s, x + 0.28, 2.38, 0.5, 0.4, [dict(text=n, size=15, bold=True, color=color)], name=f"n{i}")
    textbox(s, x + 0.72, 2.36, 2.6, 0.36, [dict(text=name, size=15, bold=True)], name=f"nm{i}")
    textbox(s, x + 0.28, 2.86, 3.16, 0.62, [dict(text=l1, size=13.5, bold=True)], line_spacing=1.25, name=f"l1{i}")
    textbox(s, x + 0.28, 3.52, 3.18, 0.6, [dict(text=l2, size=11, color=SUB)], line_spacing=1.2, name=f"l2{i}")

textbox(s, 0.85, 4.50, 4.6, 0.32, [dict(text="四约束交集", size=12, color=SUB, bold=True)], name="chiphead")
chips = ["不改网卡", "不改芯片", "多厂商混插", "存量设备"]
for i, c in enumerate(chips):
    x = 0.85 + i * 1.95
    rect(s, x, 4.86, 1.78, 0.46, CARD2, line=RGBColor(0x2A, 0x38, 0x50))
    textbox(s, x, 4.98, 1.78, 0.3, [dict(text=c, size=11.5, color=SUB, align=PP_ALIGN.CENTER)], name=f"chip{i}")
textbox(s, 8.72, 4.92, 3.75, 0.4,
        [dict(text="→  五族解法只剩本族", size=14, bold=True, color=MINT)], name="conc")

textbox(s, 0.85, 5.62, 11.6, 0.95, [
    dict(text="与现有技术的分界：US7633861 是设备内深度门限回压；GSE DGSQ 是容量口径的授权门控；"
              "802.1 只写「反压降速」，未定义端到端闭环与准入判据。", size=11.5, color=SUB),
], line_spacing=1.35, name="s2note")
footer(s, 2, "来源：[39] IEEE 802.1；[52] US7633861B2；[74] 中兴 GSE N2N 部署文")

# ============ Slide 3 ============
s = new_slide(prs)
kicker(s, "03", "价值")
textbox(s, 0.85, 0.92, 11.6, 0.62,
        [dict(text="三条标准，两条今天就能公开举证", size=31, bold=True)], name="s3title")
textbox(s, 0.85, 1.60, 11.4, 0.4,
        [dict(text="主攻「新产业方向 + 友商发力」，企业标准作加强", size=15, color=SUB)], name="s3sub")

cols = [
    ("①", "新产业方向", MINT, "满足", [
        ("GSE-N2N 要求 GSP「数据排序」", 11.5),
        ("YD/T 6991-2026 已实施", 11.5),
        ("IEEE 802.1 PSR：中国移动 + 中兴", 11.5),
        ("GSE 2.5：RDMA 全操作乱序接收", 11.5),
    ]),
    ("②", "友商发力", AMBER, "满足", [
        ("六家主流厂商全部投入", 11.5),
        ("中兴 2026-03：排序 + 缓存阈值", 11.5),
        ("→ PFC → 源端速率调控", 11.5),
        ("Broadcom 反向：CAST 绕开喷洒", 11.5),
    ]),
    ("③", "市场空间", BLUE, "可查", [
        ("移动 RoCE 1790 台 / 9.97 亿", 11.5),
        ("大规模集群 2450 台 / 40.8 亿", 11.5),
        ("华为中标约 4.23 亿", 11.5),
        ("电信超节点 374 台 RoCE", 11.5),
    ]),
]
for i, (n, title, color, tag, items) in enumerate(cols):
    x = 0.85 + i * 4.0
    rect(s, x, 2.10, 3.72, 2.48, CARD)
    bar(s, x, 2.10, 0.055, 2.48, color)
    textbox(s, x + 0.30, 2.26, 0.5, 0.4, [dict(text=n, size=15, bold=True, color=color)], name=f"c{i}n")
    textbox(s, x + 0.72, 2.24, 2.2, 0.36, [dict(text=title, size=15, bold=True)], name=f"c{i}t")
    textbox(s, x + 2.62, 2.28, 0.9, 0.3, [dict(text=tag, size=9.5, color=color, align=PP_ALIGN.RIGHT)], name=f"c{i}tag")
    lines = [dict(text=t, size=sz, color=TXT, space_before=(0 if j == 0 else 6)) for j, (t, sz) in enumerate(items)]
    textbox(s, x + 0.30, 2.80, 3.15, 1.62, lines, line_spacing=1.2, name=f"c{i}b")

rect(s, 0.85, 4.92, 11.63, 1.02, CARD2)
bar(s, 0.85, 4.92, 0.055, 1.02, MINT)
textbox(s, 1.20, 5.06, 11.0, 0.78, [
    dict(text="申报口径：主攻 ③ + ② 的「企业标准」；不写「唯一实现 / 不可规避 / 已进标书」——无公开证据。",
         size=12.5, color=TXT),
    dict(text="若后续取得投标应答表 / 权利要求 / 实验数据，可升级为「标书证明 + 权利要求级不可规避」。",
         size=10.5, color=SUB, space_before=5),
], line_spacing=1.25, name="s3band")
footer(s, 3, "来源：[74] 中兴；[19] YD/T 6991-2026；[61] IEEE 802.1 PSR；[64][65][79] 中国移动集采与中标公示")

out = "/home/dxl/Academics/发明专利-高价值论证-3页.pptx"
notes = [
    "数据口径：165MB 为 Tomahawk 5 渠道口径（另有 83MB 说法，Broadcom 未公开确认）；按 64×800G 均摊≈2.6MB/口，800G 下≈26µs。"
    "多路径时延差：空闲同构 CLOS 为 µs 级（IEEE 802.1 原文），拥塞/光电异构/跨域才到百 µs（联通白皮书）。"
    "标准现状：802.1 1-26-0048 原文只给『缓冲压力→PFC/ECN/credit 反压→源端降速』，未定义准入判据。"
    "客户侧：中国电信天翼云 2025 年 400G 集采关键技术指标含『支持逐包、逐流、flowlet』。",
    "三步分别对应交底书的三个要素：观测量（窗口占用/剩余深度）、控制律（每流在途上限=f(W,Δ)，rate-based）、"
    "协同（沿途 buffer + λ(Δ+ε)≤W_eff 准入判据）。四约束交集用于替代『唯一实现』表述。"
    "分界：US7633861 是设备内深度门限回压；GSE DGSQ 是容量口径授权门控；802.1 只写反压降速。",
    "三条标准：①新产业方向＝GSE-N2N 要求 GSP『数据排序』+ YD/T 6991-2026 + IEEE 802.1 PSR（中国移动+中兴）；"
    "②友商发力＝六家产品 + 中兴 2026-03『排序+缓存阈值→PFC→源端调速』+ Broadcom CAST 反向线索；"
    "③市场＝移动 RoCE 1790 台/9.97 亿、2450 台/40.8 亿、华为中标 4.23 亿、电信超节点 374 台 RoCE。"
    "边界：不主张唯一/不可规避/已进标书；申请日 2025-11-04，PCT 优先权 2026-11-04 已过。",
]
for sl, note in zip(prs.slides, notes):
    sl.notes_slide.notes_text_frame.text = note
prs.save(out)
print("saved", out)
for w in warn:
    print("WARN", w)
print("no-warn" if not warn else f"{len(warn)} warnings")
