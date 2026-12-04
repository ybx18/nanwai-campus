# -*- coding: utf-8 -*-
"""拍摄机位路线图（按现有模型坐标绘制，仅供安排路线）"""
import json, sys
from PIL import Image, ImageDraw, ImageFont

META = json.load(open(r'F:/lobster/2026-11-21-23-56-26/campus/campus_v3_meta.json', encoding='utf-8'))
BLDG = {b['id']: b for b in META['buildings']}

FS = 1.52
S = 4.65
PADX = 70
PADT = 140
W = int(300 * S) + PADX * 2
H = int(372 * S) + PADT + 56

def T(x, z):
    return (PADX + (x + 150) * S, PADT + (z + 186) * S)

FONT = 'C:/Windows/Fonts/msyh.ttc'
def f(sz, bold=False):
    p = 'C:/Windows/Fonts/msyhbd.ttc' if bold else FONT
    sz = int(round(sz * FS))
    try:
        return ImageFont.truetype(p, sz)
    except Exception:
        return ImageFont.truetype(FONT, sz)

im = Image.new('RGB', (W, H), (255, 255, 255))
d = ImageDraw.Draw(im, 'RGBA')

# ---- 场地 ----
d.rectangle([T(-138, -170), T(138, 170)], fill=(247, 249, 246), outline=(120, 128, 120), width=2)
# 围墙加粗提示
d.rectangle([T(-138, -170), T(138, 170)], outline=(90, 96, 90), width=5)

# ---- 运动场 ----
tx0, tz0, tx1, tz1 = -12 - 88.5, -101 - 50, -12 + 88.5, -101 + 50
d.rounded_rectangle([T(tx0, tz0), T(tx1, tz1)], radius=int(50 * S), fill=(214, 226, 210), outline=(150, 168, 146), width=2)
d.rounded_rectangle([T(tx0 + 12, tz0 + 12), T(tx1 - 12, tz1 - 12)], radius=int(38 * S), fill=(203, 216, 156), outline=(170, 182, 130), width=2)

# 运动场标注
_tc = T(-12, -101)
_tw = d.textlength('运动场', font=f(14))
d.text((_tc[0] - _tw / 2, _tc[1] - 9), '运动场', font=f(14), fill=(108, 118, 96))

# ---- 室外球场 ----
d.rectangle([T(106 - 32, -125 - 26), T(106 + 32, -125 + 26)], fill=(188, 214, 196), outline=(150, 176, 156), width=2)

_cc = T(106, -125)
_tw2 = d.textlength('室外球场', font=f(12))
d.text((_cc[0] - _tw2 / 2, _cc[1] - 8), '室外球场', font=f(12), fill=(96, 118, 104))

# ---- 景观池 ----
cx, cz = T(76, -24)
r = 18 * S
d.ellipse([cx - r, cz - r * .72, cx + r, cz + r * .72], fill=(205, 226, 236), outline=(150, 180, 195), width=2)

# ---- 广场 ----
d.rectangle([T(62, 62), T(138, 102)], fill=(240, 238, 230), outline=(200, 196, 184), width=1)
bx, bz = T(105, 82)
d.ellipse([bx - 12.5 * S, bz - 12.5 * S, bx + 12.5 * S, bz + 12.5 * S], fill=(214, 228, 200), outline=(150, 172, 136), width=2)

# ---- 建筑 ----
for b in META['buildings']:
    x0, z0 = b['x'] - b['w'] / 2, b['z'] - b['d'] / 2
    x1, z1 = b['x'] + b['w'] / 2, b['z'] + b['d'] / 2
    d.rectangle([T(x0, z0), T(x1, z1)], fill=(226, 230, 236), outline=(120, 128, 142), width=2)
    nm = b.get('name', b['id'])
    ft = f(13)
    tw = d.textlength(nm, font=ft)
    d.text((T(b['x'], b['z'])[0] - tw / 2, T(b['x'], b['z'])[1] - 8), nm, font=ft, fill=(40, 44, 52))

# ---- 点位 ----
PTS = [
    ('01', 152, 82, '正门外'),
    ('02', 126, 82, '门内回看'),
    ('03', 118, 86, '轴线'),
    ('04', 74, 76, '报告厅'),
    ('05', 12, 34, '报告厅与体育馆之间'),
    ('06', -42, -18, '体育馆'),
    ('07', -46, 33, '实验楼'),
    ('08A', 88, -160, '操场东南角'),
    ('08B', -112, -160, '操场西南角'),
    ('08C', -112, -42, '操场西北角'),
    ('08D', 110, -44, '操场东北角'),
    ('09', -12, -158, '看台'),
    ('10', 56, 22, '食堂'),
    ('11A', 4, 128, '5号/2号教学楼'),
    ('11B', 22, 88, '4号教学楼'),
    ('11C', 92, 79, '3号教学楼'),
    ('11D', 105, 122, '7号教学楼'),
    ('12', 78, 47, '综合楼'),
    ('13A', 52, -88, '女生宿舍'),
    ('13B', 112, -64, '男生宿舍'),
    ('14', 86, -66, '教师值班用房'),
    ('15', 106, -92, '室外球场'),
    ('16A', -132, -164, '西北墙角'),
    ('16B', 132, -164, '东北墙角'),
    ('16C', 132, 164, '东南墙角'),
    ('16D', -132, 164, '西南墙角'),
    ('17', 76, -4, '景观池'),
]

# 路线
route = [(152, 82), (126, 82), (118, 86), (74, 76), (12, 34), (-42, -18), (-46, 33),
         (88, -160), (-112, -160), (-112, -42), (-12, -160),
         (88, -42), (106, -92), (102, -62), (86, -30), (52, -88),
         (56, 22), (76, -4), (78, 47), (92, 84), (105, 122), (22, 88), (4, 128)]


DOT = 20
for tag, x, z, nm in PTS:
    px, py = T(x, z)
    bb0 = d.textbbox((0, 0), tag, font=f(12.5, True))
    rr = DOT if (bb0[2] - bb0[0]) < 2 * DOT - 10 else int(DOT * 1.28)
    d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(255, 255, 255), outline=(40, 44, 52), width=2)
    ft = f(12.5, True)
    bb = d.textbbox((0, 0), tag, font=ft)
    d.text((px - (bb[2] - bb[0]) / 2 - bb[0], py - (bb[3] - bb[1]) / 2 - bb[1]), tag, font=ft, fill=(26, 30, 36))

# ---- 指北 ----
ax, ay = W - 92, 96
d.line([(ax, ay + 60), (ax, ay)], fill=(40, 44, 52), width=3)
d.polygon([(ax - 9, ay + 14), (ax + 9, ay + 14), (ax, ay - 3)], fill=(40, 44, 52))
d.text((ax - 7, ay + 66), 'N', font=f(14, True), fill=(40, 44, 52))

# ---- 标题与说明 ----
d.text((PADX, 18), '现场拍摄机位图', font=f(21, True), fill=(24, 26, 30))
note = '按现有模型坐标绘制，仅用于安排路线与顺序，实际方位与尺寸以现场为准。编号对应《拍摄任务书》机位清单。'
d.text((PADX, 62), note, font=f(11), fill=(112, 118, 126))
# 图例
lg = [((PADX, 100), 'circle', '机位编号'), ((PADX + 132, 100), 'fill', '建筑'), ((PADX + 236, 100), 'rect', '围墙')]
for (lx, ly), kind, txt in lg:
    if kind == 'circle':
        d.ellipse([lx, ly, lx + 19, ly + 19], fill=(255, 255, 255), outline=(40, 44, 52), width=2)
    elif kind == 'fill':
        d.rectangle([lx + 1, ly, lx + 19, ly + 19], fill=(226, 230, 236), outline=(120, 128, 142), width=1)
    else:
        d.rectangle([lx + 1, ly, lx + 19, ly + 19], outline=(90, 96, 90), width=2)
    d.text((lx + 30, ly + 1), txt, font=f(11), fill=(100, 106, 114))

seq = '建议顺序：01-04 门口与报告厅 → 05-07 西区两馆 → 08-09 操场 → 10-15 东区宿舍球场 → 11-12 教学区 → 16 围墙四角'
d.text((PADX, H - 40), seq, font=f(11), fill=(112, 118, 126))

out = r'F:/lobster/2026-11-21-23-56-26/campus/survey/机位路线图.png'
im.save(out)
print('ok', im.size, out)
