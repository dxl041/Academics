# -*- coding: utf-8 -*-
"""把生成的 pptx 按几何+字体画成 PNG，用于视觉自检（不替代真机渲染）。"""
import os
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE_TYPE

SRC = "/home/dxl/Academics/发明专利-高价值论证-3页.pptx"
OUT = "/home/dxl/Academics/preview"
S = 150  # px per inch
REG = "/mnt/c/Windows/Fonts/msyh.ttc"
BLD = "/mnt/c/Windows/Fonts/msyhbd.ttc"
os.makedirs(OUT, exist_ok=True)
_cache = {}

def font(size_pt, bold=False):
    px = max(6, int(round(size_pt * S / 72)))
    k = (px, bold)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(BLD if bold else REG, px)
    return _cache[k]

def rgb(c, default=(232, 238, 247)):
    try:
        if c and c.type is not None:
            v = c.rgb
            return (v[0], v[1], v[2])
    except Exception:
        pass
    return default

prs = Presentation(SRC)
for si, slide in enumerate(prs.slides, 1):
    img = Image.new("RGB", (int(prs.slide_width / 914400 * S), int(prs.slide_height / 914400 * S)), (11, 18, 32))
    d = ImageDraw.Draw(img)
    for sh in slide.shapes:
        x = sh.left / 914400 * S; y = sh.top / 914400 * S
        w = sh.width / 914400 * S; h = sh.height / 914400 * S
        if sh.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
            fill = None
            try:
                if sh.fill.type is not None and sh.fill.type == 1:
                    fill = rgb(sh.fill.fore_color)
            except Exception:
                pass
            if fill:
                name = str(sh.auto_shape_type)
                if "ROUNDED" in name:
                    d.rounded_rectangle([x, y, x + w, y + h], radius=max(4, int(min(w, h) * 0.08)), fill=fill)
                else:
                    d.rectangle([x, y, x + w, y + h], fill=fill)
        if not sh.has_text_frame:
            continue
        tf = sh.text_frame
        cy = y
        for p in tf.paragraphs:
            text = "".join(r.text for r in p.runs)
            if not text:
                continue
            r0 = p.runs[0]
            size = r0.font.size.pt if r0.font.size else 14
            bold = bool(r0.font.bold)
            col = rgb(r0.font.color if r0.font.color else None)
            f = font(size, bold)
            # wrap
            maxw = w - 2
            lines, cur = [], ""
            for ch in text:
                if ch == "\n":
                    lines.append(cur); cur = ""; continue
                if f.getlength(cur + ch) > maxw and cur:
                    lines.append(cur); cur = ch
                else:
                    cur += ch
            if cur:
                lines.append(cur)
            lh = size * S / 72 * (p.line_spacing if isinstance(p.line_spacing, float) else 1.2)
            if p.space_before:
                cy += p.space_before.pt * S / 72
            for ln in lines:
                tw = f.getlength(ln)
                tx = x
                if p.alignment == PP_ALIGN.CENTER:
                    tx = x + (w - tw) / 2
                elif p.alignment == PP_ALIGN.RIGHT:
                    tx = x + w - tw
                d.text((tx, cy), ln, font=f, fill=col)
                cy += lh
    p = os.path.join(OUT, f"slide{si}.png")
    img.save(p)
    print(p, img.size)
