# -*- coding: utf-8 -*-
"""从招生平面图量取：屋顶外接矩形、跑道、围墙/环路、水景、球场
输出 measure.json（像素坐标）+ overlay 供人工核对
"""
import json, math, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
SRC = r'F:/documents/Tencent Files/2156002378/nt_qq/nt_data/Pic/2026-11/Ori/ef2c02763e380a26570a1e57f05c3671.JPG'
OUT = r'F:/lobster/2026-11-21-23-56-26/campus/layout/measure.json'

im = Image.open(SRC).convert('RGB')
W, H = im.size
a = np.asarray(im).astype(int)
R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
print('image', W, H)

# ---------- 1. 蓝灰屋顶 ----------
roof = ((B > R + 12) & (B > 85) & (R < 140) & (B < 200) & (G < B + 10)).astype('uint8') * 255
roof = cv2.morphologyEx(roof, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=2)
n, lab, st, cent = cv2.connectedComponentsWithStats(roof, 8)
blocks = []
for i in range(1, n):
    if st[i, 4] < 120:
        continue
    mm = (lab == i).astype('uint8')
    cnt = max(cv2.findContours(mm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
    (cx, cy), (rw, rh), ang = cv2.minAreaRect(cnt)
    if rw < rh:
        rw, rh, ang = rh, rw, ang + 90
    blocks.append(dict(px=round(cx, 1), py=round(cy, 1), pw=round(rw, 1), ph=round(rh, 1),
                       ang=round(ang, 1), area=int(st[i, 4])))
blocks.sort(key=lambda b: -b['area'])
print('roof blocks', len(blocks))

# ---------- 2. 塑胶跑道 ----------
red = ((R > 110) & (R < 215) & (G < 100) & (B < 110) & ((R - G) > 55)).astype('uint8')
red = cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8), iterations=2)
n, lab, st, cent = cv2.connectedComponentsWithStats(red, 8)
k = 1 + int(np.argmax(st[1:, 4]))
track_mask = (lab == k).astype('uint8')
cnt = max(cv2.findContours(track_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
(cx, cy), (tw, th), tng = cv2.minAreaRect(cnt)
if tw < th:
    tw, th, tng = th, tw, tng + 90
track = dict(px=round(cx, 1), py=round(cy, 1), pw=round(tw, 1), ph=round(th, 1), ang=round(tng, 1))
print('track', track)

# ---------- 3. 粉色环路 ----------
pink = ((R > 195) & ((R - G) > 45) & ((R - G) < 95) & ((R - B) > 45) & ((R - B) < 105) & (G > 130) & (G < 205)).astype('uint8') * 255
pink = cv2.morphologyEx(pink, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)), iterations=3)
cnts, _ = cv2.findContours(pink, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
c = max(cnts, key=cv2.contourArea)
road_poly = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True).reshape(-1, 2)
print('road poly', road_poly.tolist())

# ---------- 4. 水面 ----------
water = ((B > 150) & (B > R + 25) & (G > 120) & (G < 215) & (R < 150)).astype('uint8') * 255
water = cv2.morphologyEx(water, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)), iterations=2)
cnts, _ = cv2.findContours(water, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
lake_poly = None
if cnts:
    c = max(cnts, key=cv2.contourArea)
    if cv2.contourArea(c) > 300:
        lake_poly = cv2.approxPolyDP(c, 0.03 * cv2.arcLength(c, True), True).reshape(-1, 2)
print('lake', None if lake_poly is None else lake_poly.tolist())

# ---------- 5. 绿色球场（中绿，非草坪浅绿） ----------
court = ((G > 100) & (G < 175) & (R < 130) & (B < 140) & ((G - R) > 25)).astype('uint8') * 255
court = cv2.morphologyEx(court, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)), iterations=2)
n, lab, st, cent = cv2.connectedComponentsWithStats(court, 8)
courts = []
for i in range(1, n):
    x, y, w, h, ar = st[i]
    if ar < 400 or w < 12 or h < 12:
        continue
    mm = (lab == i).astype('uint8')
    cc = max(cv2.findContours(mm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
    (ccx, ccy), (cw, ch), cang = cv2.minAreaRect(cc)
    if cw < ch:
        cw, ch, cang = ch, cw, cang + 90
    fill = ar / max(cw * ch, 1)
    if fill < 0.55:
        continue
    courts.append(dict(px=round(ccx, 1), py=round(ccy, 1), pw=round(cw, 1), ph=round(ch, 1),
                       ang=round(cang, 1), area=int(ar)))
courts.sort(key=lambda b: -b['area'])
print('courts', len(courts))

json.dump(dict(size=[W, H], buildings=blocks, track=track,
               road=[p.tolist() for p in road_poly],
               lake=None if lake_poly is None else lake_poly.tolist(),
               courts=courts),
          open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('saved', OUT)

# ---------- 6. 核对图 ----------
S = 3
big = im.resize((W * S, H * S), Image.LANCZOS)
d = ImageDraw.Draw(big, 'RGBA')
f = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 20)
F2 = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 15)
for idx, b in enumerate(blocks, 1):
    cx, cy, bw, bh, ang = b['px'], b['py'], b['pw'], b['ph'], b['ang']
    th = math.radians(ang)
    ca, sa = math.cos(th), math.sin(th)
    pts = []
    for dx, dy in ((-bw / 2, -bh / 2), (bw / 2, -bh / 2), (bw / 2, bh / 2), (-bw / 2, bh / 2)):
        pts.append(((cx + dx * ca - dy * sa) * S, (cy + dx * sa + dy * ca) * S))
    d.polygon(pts, fill=(255, 60, 60, 60), outline=(230, 20, 20, 255))
    d.line(pts + [pts[0]], fill=(230, 20, 20, 255), width=2)
    d.rectangle([cx * S - 14, cy * S - 14, cx * S + 14, cy * S + 14], fill=(255, 255, 0, 235))
    t = str(idx)
    bb = d.textbbox((0, 0), t, font=f)
    d.text((cx * S - (bb[2] - bb[0]) / 2, cy * S - 10), t, font=f, fill=(20, 20, 20))

# 跑道
if True:
    th = math.radians(track['ang']); ca, sa = math.cos(th), math.sin(th)
    pts = []
    for dx, dy in ((-track['pw'] / 2, -track['ph'] / 2), (track['pw'] / 2, -track['ph'] / 2),
                   (track['pw'] / 2, track['ph'] / 2), (-track['pw'] / 2, track['ph'] / 2)):
        pts.append(((track['px'] + dx * ca - dy * sa) * S, (track['py'] + dx * sa + dy * ca) * S))
    d.line(pts + [pts[0]], fill=(0, 90, 255, 255), width=3)
# 环路
d.line([(p[0] * S, p[1] * S) for p in road_poly] + [(road_poly[0][0] * S, road_poly[0][1] * S)],
       fill=(0, 200, 0, 255), width=3)
# 湖
if lake_poly is not None:
    d.line([(p[0] * S, p[1] * S) for p in lake_poly] + [(lake_poly[0][0] * S, lake_poly[0][1] * S)],
           fill=(0, 220, 220, 255), width=3)
for c in courts:
    d.rectangle([c['px'] * S - 3, c['py'] * S - 3, c['px'] * S + 3, c['py'] * S + 3], fill=(255, 0, 255, 255))
big.save(r'F:/lobster/2026-11-21-23-56-26/campus/layout/_measure_check.png')
print('overlay ok')
