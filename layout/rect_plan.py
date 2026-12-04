# -*- coding: utf-8 -*-
"""把招生图整流到场地正交坐标系，输出按世界米标注的图，便于直接读建筑占地。"""
import sys, math
sys.stdout.reconfigure(encoding='utf-8')
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import layout as LY

SRC = r'F:/documents/Tencent Files/2156002378/nt_qq/nt_data/Pic/2026-11/Ori/ef2c02763e380a26570a1e57f05c3671.JPG'
X0, X1, Z0, Z1, S = -262.0, 22.0, -184.0, 202.0, 4
W, H = int((X1 - X0) * S), int((Z1 - Z0) * S)

c, s = LY.COS, LY.SIN          # cos(-19.2), sin(-19.2)
K, U0, V0 = LY.K, LY.U0, LY.V0
# 世界 -> 原图像素： px = c*u + s*(-v)?? 依 layout: px = u*c - v*s， py = u*s + v*c
# 用 u = x/K+U0, v = z/K+V0
def w2p(x, z):
    u, v = x / K + U0, z / K + V0
    return u * c - v * s, u * s + v * c

# 原图像素 -> 目标像素
def p2d(px, py):
    u = px * c + py * s
    v = -px * s + py * c
    return (u - U0) * K, (v - V0) * K

A = []
for (px, py) in [(0, 0), (1, 0), (0, 1)]:
    x, z = p2d(px, py)
    A.append(((x - X0) * S, (z - Z0) * S))
Mx = np.array([[A[1][0] - A[0][0], A[2][0] - A[0][0], A[0][0]],
               [A[1][1] - A[0][1], A[2][1] - A[0][1], A[0][1]]], np.float32)

src = cv2.imread(SRC)
dst = cv2.warpAffine(src, Mx, (W, H), flags=cv2.INTER_CUBIC)

# 网格（世界米）
f = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 15)
pil = Image.fromarray(cv2.cvtColor(dst, cv2.COLOR_BGR2RGB))
d = ImageDraw.Draw(pil, 'RGBA')
for x in range(int(X0 // 20 * 20), int(X1) + 1, 20):
    i = (x - X0) * S
    d.line([(i, 0), (i, H)], fill=(0, 210, 255, 90), width=1)
    if x % 40 == 0:
        d.text((i + 2, 2), str(x), font=f, fill=(230, 0, 120, 255))
for z in range(int(Z0 // 20 * 20), int(Z1) + 1, 20):
    j = (z - Z0) * S
    d.line([(0, j), (W, j)], fill=(0, 210, 255, 90), width=1)
    if z % 40 == 0:
        d.text((2, j), str(z), font=f, fill=(230, 0, 120, 255))
pil.save('_rect_plan.png')
print('rect', pil.size)

# 屋面掩膜在整流图上取包围盒
a = np.asarray(pil.convert('RGB')).astype(int)
R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
roof = ((B > R + 12) & (B > 85) & (R < 140) & (B < 200) & (G < B + 10)).astype('uint8') * 255
roof = cv2.morphologyEx(roof, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)), iterations=2)
n, lab, st, cent = cv2.connectedComponentsWithStats(roof, 8)
print('%-3s %8s %8s %8s %8s %7s' % ('#', 'x0', 'x1', 'z0', 'z1', 'area'))
rows = []
for i in range(1, n):
    x, y, w, h, ar = st[i]
    if ar < 2500:
        continue
    wx0, wx1 = x / S + X0, (x + w) / S + X0
    wz0, wz1 = y / S + Z0, (y + h) / S + Z0
    rows.append((ar, wx0, wx1, wz0, wz1))
rows.sort(key=lambda r: r[3])
for k, r in enumerate(rows, 1):
    print('%-3d %8.1f %8.1f %8.1f %8.1f %7d' % (k, r[1], r[2], r[3], r[4], r[0]))
