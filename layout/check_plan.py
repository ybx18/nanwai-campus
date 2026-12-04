# -*- coding: utf-8 -*-
"""把布局表投影回原图，检查对位"""
import math, sys
sys.stdout.reconfigure(encoding='utf-8')
from PIL import Image, ImageDraw, ImageFont
import layout as LY

SRC = r'F:/documents/Tencent Files/2156002378/nt_qq/nt_data/Pic/2026-11/Ori/ef2c02763e380a26570a1e57f05c3671.JPG'
im = Image.open(SRC).convert('RGB')
S = 3
big = im.resize((im.width * S, im.height * S), Image.LANCZOS)
d = ImageDraw.Draw(big, 'RGBA')
f = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 17)

def w2p(x, z):
    """世界 -> 像素"""
    u = x / LY.K + LY.U0
    v = z / LY.K + LY.V0
    px = u * LY.COS - v * LY.SIN
    py = u * LY.SIN + v * LY.COS
    return px, py

def draw_rect(cx, cz, w, dd, color, label=''):
    pts = [w2p(cx - w / 2, cz - dd / 2), w2p(cx + w / 2, cz - dd / 2),
           w2p(cx + w / 2, cz + dd / 2), w2p(cx - w / 2, cz + dd / 2)]
    pts = [(p[0] * S, p[1] * S) for p in pts]
    d.polygon(pts, fill=color + (45,), outline=color + (255,))
    d.line(pts + [pts[0]], fill=color + (255,), width=2)
    if label:
        c = ((pts[0][0] + pts[2][0]) / 2, (pts[0][1] + pts[2][1]) / 2)
        bb = d.textbbox((0, 0), label, font=f)
        d.text((c[0] - (bb[2] - bb[0]) / 2, c[1] - 8), label, font=f, fill=color + (255,))

for b in LY.meta_buildings():
    draw_rect(b['x'], b['z'], b['w'], b['d'], (220, 20, 20), b['id'])

tx, tz, tw, td = LY.rect(LY.TRACK['px'], LY.TRACK['py'], LY.TRACK['L'], LY.TRACK['W'])
draw_rect(tx, tz, tw, td, (0, 80, 240))

for c in LY.COURTS:
    cx, cz, cw, cd = LY.rect(c['px'], c['py'], c['L'], c['W'])
    draw_rect(cx, cz, cw, cd, (200, 0, 200))

gx, gz, gw, gd = LY.rect(LY.GATE_S['px'], LY.GATE_S['py'], LY.GATE_S['w'], LY.GATE_S['d'])
draw_rect(gx, gz, gw, gd, (0, 140, 0), 'S')
nx, nz, nw, nd = LY.rect(LY.GATE_N['px'], LY.GATE_N['py'], LY.GATE_N['w'], LY.GATE_N['d'])
draw_rect(nx, nz, nw, nd, (0, 140, 0), 'N')

lake = [w2p(*LY.w2(px, py)) for px, py in LY.LAKE_PX]
d.line([(p[0] * S, p[1] * S) for p in lake] + [(lake[0][0] * S, lake[0][1] * S)],
       fill=(0, 190, 200, 255), width=3)

big.save(r'F:/lobster/2026-11-21-23-56-26/campus/layout/_plan_check.png')
print('ok')
