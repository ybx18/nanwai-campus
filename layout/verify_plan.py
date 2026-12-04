# -*- coding: utf-8 -*-
"""生成平面图核对图与核对报告（只读检查，不改布局数据）。"""
import os
import sys
import json
import math
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import layout as LY

OUT = os.path.join(ROOT, 'deliverables')
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 自检
bad, out = LY.check()
issues = []
issues += ['建筑相交: ' + str(bad) if bad else '建筑相交: 无']
issues += ['建筑出界: ' + str(out) if out else '建筑出界: 无']

SITE = LY.SITE
for key in ('TRACK_W', 'LAKE_W', 'PLAZA_W', 'GATE_S_W', 'GATE_N_W', 'BED_W'):
    o = getattr(LY, key)
    x0, x1 = o['x'] - o.get('w', 2 * o.get('r', 0)) / 2, o['x'] + o.get('w', 2 * o.get('r', 0)) / 2
    z0, z1 = o['z'] - o.get('d', 2 * o.get('r', 0)) / 2, o['z'] + o.get('d', 2 * o.get('r', 0)) / 2
    # 大门本来跨在场地边界上，只要中心点在场地内即算正常
    if key.startswith('GATE'):
        ok = SITE['x0'] <= o['x'] <= SITE['x1'] and SITE['z0'] <= o['z'] <= SITE['z1']
        issues.append(f'{key} 中心在场地边界: {"是（正常）" if ok else "否"}')
        continue
    ok = x0 >= SITE['x0'] and x1 <= SITE['x1'] and z0 >= SITE['z0'] and z1 <= SITE['z1']
    issues.append(f'{key} 场地内: {"是" if ok else "否"}')

for i, c in enumerate(LY.COURTS_W):
    ok = (c['x'] - c['w'] / 2 >= SITE['x0'] and c['x'] + c['w'] / 2 <= SITE['x1']
          and c['z'] - c['d'] / 2 >= SITE['z0'] and c['z'] + c['d'] / 2 <= SITE['z1'])
    issues.append(f'室外球场{i+1} 场地内: {"是" if ok else "否"}')

# 建筑与球场/跑道/湖不得压盖
def overlap(a, b):
    dx = abs(a['x'] - b['x']) - (a.get('w', 0) + b.get('w', 0)) / 2
    dz = abs(a['z'] - b['z']) - (a.get('d', 0) + b.get('d', 0)) / 2
    return dx < 0 and dz < 0

clashes = []
for b in LY.BUILDINGS:
    for key in ('TRACK_W', 'LAKE_W', 'PLAZA_W'):
        if overlap(b, getattr(LY, key)):
            clashes.append((b['id'], key))
    for c in LY.COURTS_W:
        if overlap(b, c):
            clashes.append((b['id'], '球场'))
issues.append('建筑压占场地要素: ' + (str(clashes) if clashes else '无'))

# 与线上 meta 一致性
meta_path = os.path.join(ROOT, 'campus_v4_meta.json')
live_meta = json.load(open(meta_path, encoding='utf-8'))['buildings']
local_meta = LY.meta_buildings()
same = len(local_meta) == len(live_meta) == 12
if same:
    for a, b in zip(local_meta, live_meta):
        for k in ('id', 'name', 'x', 'z', 'w', 'd'):
            if a[k] != b[k]:
                same = False
                issues.append(f'meta 不一致: {a["id"]}.{k} {a[k]} != {b[k]}')
issues.append('布局表与线上 meta 一致: ' + ('是' if same else '否'))

# ---------------------------------------------------------------- 绘图
S = 2.4
x0, x1, z0, z1 = SITE['x0'], SITE['x1'], SITE['z0'], SITE['z1']
W, H = int((x1 - x0) * S), int((z1 - z0) * S)
im = Image.new('RGB', (W, H), '#f4f1ea')
d = ImageDraw.Draw(im, 'RGBA')
f = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 13)
fb = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 15)

def P(x, z):
    return ((x - x0) * S, (z - z0) * S)

def rect(o, fill, outline, label='', lw=2):
    xa, za = o['x'] - o['w'] / 2, o['z'] - o['d'] / 2
    xb, zb = o['x'] + o['w'] / 2, o['z'] + o['d'] / 2
    p0, p1 = P(xa, za), P(xb, zb)
    d.rectangle([p0, p1], fill=fill, outline=outline, width=lw)
    if label:
        d.text((p0[0] + 4, p0[1] + 3), label, font=fb, fill=outline)

# 网格
for x in range(-220, 241, 40):
    px, _ = P(x, 0)
    d.line([(px, 0), (px, H)], fill=(90, 110, 130, 45), width=1)
    d.text((px + 2, H - 20), str(x), font=f, fill=(60, 70, 80, 180))
for z in range(-220, 157, 40):
    _, pz = P(0, z)
    d.line([(0, pz), (W, pz)], fill=(90, 110, 130, 45), width=1)
    d.text((2, pz + 2), str(z), font=f, fill=(60, 70, 80, 180))

# 场地要素
rect(LY.TRACK_W, (205, 72, 62, 120), (170, 45, 38, 255), '运动场')
for i, c in enumerate(LY.COURTS_W):
    rect(c, (60, 120, 175, 110), (35, 85, 130, 255), '球场' if i < 3 else '网球场')
rect(LY.LAKE_W, (70, 160, 180, 150), (30, 110, 130, 255), '景观池')
rect(LY.PLAZA_W, (225, 218, 195, 180), (165, 140, 110, 255), '校前广场')
rect(LY.GATE_S_W, (60, 140, 80, 220), (30, 90, 50, 255), '南门')
rect(LY.GATE_N_W, (60, 140, 80, 220), (30, 90, 50, 255), '北门')
for key, lab in (('BED_W', '花坛'),):
    o = getattr(LY, key)
    p = P(o['x'], o['z'])
    r = o['r'] * S
    d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(120, 170, 110, 150), outline=(60, 110, 60, 255), width=2)
    d.text((p[0] - 12, p[1] - 8), lab, font=f, fill=(40, 80, 40, 255))

# 建筑
for b in LY.BUILDINGS:
    rect(b, (235, 230, 220, 235), (70, 60, 50, 255), b['name'])

# 庭院
for k, c in LY.COURTS_PARTS.items():
    for px, pz, w, dd in c['parts']:
        rect(dict(x=px, z=pz, w=w, d=dd), (215, 210, 195, 90), (120, 105, 85, 180))
    if 'garden' in c:
        gx, gz, r = c['garden']
        p = P(gx, gz)
        rr = r * S
        d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=(150, 190, 140, 160), outline=(70, 120, 70, 255), width=2)

# 标注冲突：女生宿舍与东侧网球场重叠
if clashes:
    for bid, what in clashes:
        b = next(z for z in LY.BUILDINGS if z['id'] == bid)
        p = P(b['x'] + b['w'] / 2, -18 if '球场' in what else b['z'])
        d.ellipse([p[0] - 22, p[1] - 22, p[0] + 22, p[1] + 22], outline=(230, 30, 30, 255), width=3)
    d.text((W - 260, H - 34), '红圈：宿舍与网球场重叠（需确认）', font=f, fill=(210, 25, 25, 255))

# 标题与图例
d.text((16, 12), '南外九龙湖校区 · 平面图核对（坐标：米，x 东 / z 南）', font=fb, fill=(35, 35, 35, 255))
d.text((16, 36), f'建筑 {len(LY.BUILDINGS)} 栋 · 场地 {int(x1-x0)}×{int(z1-z0)} m · 来源 campus/layout/layout.py', font=f, fill=(80, 80, 80, 255))
# 指北针
d.line([(W - 50, 60), (W - 50, 20)], fill=(30, 30, 30, 255), width=3)
d.polygon([(W - 50, 14), (W - 56, 26), (W - 44, 26)], fill=(30, 30, 30, 255))
d.text((W - 62, 66), 'N', font=fb, fill=(30, 30, 30, 255))

img_path = os.path.join(OUT, '平面图核对.png')
im.save(img_path)

report = os.path.join(OUT, '平面图核对报告.md')
with open(report, 'w', encoding='utf-8') as fp:
    fp.write('# 南外九龙湖校区平面图核对\n\n')
    fp.write('数据源：`campus/layout/layout.py`（世界坐标，x 东正、z 南正，Blender y = -z）。\n\n')
    fp.write('## 核对结果\n\n')
    for s in issues:
        fp.write(f'- {s}\n')
    fp.write('\n## 建筑清单（12 栋）\n\n')
    fp.write('| 编号 | 名称 | x | z | 宽 w | 深 d | 高 h | 层数 |\n|---|---|---:|---:|---:|---:|---:|---:|\n')
    for b in local_meta:
        fp.write(f'| {b["id"]} | {b["name"]} | {b["x"]:.1f} | {b["z"]:.1f} | {b["w"]:.1f} | {b["d"]:.1f} | {b["h"]:.1f} | {b["floors"]} |\n')
    fp.write('\n核对图：`平面图核对.png`。\n')

print('issues:', *issues, sep='\n  ')
print('saved', img_path)
print('saved', report)
