# -*- coding: utf-8 -*-
"""绘制校园总平面图（米制坐标，北向朝上）"""
import math
import random
from PIL import Image, ImageDraw, ImageFont
import campus_site as S

FONT = 'C:/Windows/Fonts/msyh.ttc'
FONTB = 'C:/Windows/Fonts/msyhbd.ttc'

BG = (246, 244, 239)
OUT = (233, 231, 225)
GND = (241, 238, 230)
LINE = (42, 42, 48)
BLD = (203, 196, 183)
ROAD = (230, 227, 218)
PAVE = (224, 218, 206)
TRK = (183, 104, 78)
FLD = (132, 163, 105)
FLD2 = (124, 155, 98)
CRT = (108, 140, 146)
WTR = (166, 195, 205)
TREE = (148, 168, 136)
TXT = (33, 33, 38)
SUB = (112, 112, 118)


def font(sz, bold=False):
    try:
        return ImageFont.truetype(FONTB if bold else FONT, sz)
    except Exception:
        return ImageFont.load_default()


def stadium(cx, cz, w, d, n=30):
    """南北长轴跑道形轮廓"""
    r = w / 2
    L = d - w
    pts = []
    for i in range(n + 1):
        a = math.pi + math.pi * i / n
        pts.append((cx + math.cos(a) * r, cz - L / 2 + math.sin(a) * r))
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((cx + math.cos(a) * r, cz + L / 2 + math.sin(a) * r))
    return pts


def inside_stadium(px, pz, cx, cz, w, d, pad=0.0):
    r = w / 2 + pad
    L = max(0.0, d - w)
    qz = min(max(pz, cz - L / 2), cz + L / 2)
    return (px - cx) ** 2 + (pz - qz) ** 2 <= r * r


def seg_dist(px, pz, ax, az, bx, bz):
    vx, vz = bx - ax, bz - az
    t = ((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + vx * t), pz - (az + vz * t))


def draw(out='_fix/plan.png', k=3.0):
    MX, MT, MB = 62.0, 96.0, 96.0
    x0, x1 = S.X0 - MX, S.X1 + MX
    z0, z1 = S.Z0 - MT, S.Z1 + MB
    Wc, Hc = int((x1 - x0) * k), int((z1 - z0) * k)

    im = Image.new('RGB', (Wc, Hc), BG)
    d = ImageDraw.Draw(im, 'RGBA')
    P = lambda x, z: ((x - x0) * k, (z - z0) * k)
    T = lambda pts: [P(*p) for p in pts]

    d.rectangle([0, 0, Wc, Hc], fill=OUT)

    # ---------- 地块 ----------
    d.rectangle([P(S.X0, S.Z0), P(S.X1, S.Z1)], fill=GND)

    # ---------- 广场 ----------
    q = S.PLAZA
    d.rectangle([P(q['x'] - q['w'] / 2, q['z'] - q['d'] / 2),
                 P(q['x'] + q['w'] / 2, q['z'] + q['d'] / 2)], fill=PAVE)
    for (dx, dz, rr) in ((-18, -14, 10.0), (8, 10, 13.0)):
        a, b = P(q['x'] + dx - rr, q['z'] + dz - rr), P(q['x'] + dx + rr, q['z'] + dz + rr)
        d.ellipse([a, b], fill=(212, 219, 193), outline=(148, 156, 130), width=2)

    # ---------- 道路 ----------
    for a, b in S.ROADS:
        d.line([P(*a), P(*b)], fill=ROAD, width=int(S.ROAD_W * k))

    # ---------- 运动场 ----------
    t = S.TRACK
    d.polygon(T(stadium(t['x'], t['z'], t['w'] + 12, t['d'] + 12)), fill=(206, 166, 146))
    d.polygon(T(stadium(t['x'], t['z'], t['w'], t['d'])), fill=TRK)
    d.polygon(T(stadium(t['x'], t['z'], t['w'] - 26, t['d'] - 26)), fill=FLD)
    for i in range(1, 4):
        ww = t['w'] - 26 * i / 4
        dd = t['d'] - 26 * i / 4
        d.polygon(T(stadium(t['x'], t['z'], ww, dd)), outline=(238, 236, 228), width=2)
    # 割草纹
    L = t['d'] - t['w']
    for i in range(0, 9, 2):
        za = t['z'] - L / 2 + L * i / 9
        zb = t['z'] - L / 2 + L * (i + 1) / 9
        d.rectangle([P(t['x'] - t['w'] / 2 + 13, za), P(t['x'] + t['w'] / 2 - 13, zb)], fill=FLD2)

    # ---------- 球场 ----------
    c = S.COURTS
    d.rectangle([P(c['x'] - c['w'] / 2, c['z'] - c['d'] / 2),
                 P(c['x'] + c['w'] / 2, c['z'] + c['d'] / 2)], fill=CRT,
                outline=(78, 104, 110), width=2)
    for i in (1, 2):
        xx = c['x'] - c['w'] / 2 + c['w'] * i / 3
        d.line([P(xx, c['z'] - c['d'] / 2 + 2), P(xx, c['z'] + c['d'] / 2 - 2)],
               fill=(220, 234, 234), width=2)

    # ---------- 水池 ----------
    p = S.POND
    d.ellipse([P(p['x'] - p['w'] / 2, p['z'] - p['d'] / 2),
               P(p['x'] + p['w'] / 2, p['z'] + p['d'] / 2)],
              fill=WTR, outline=(118, 148, 162), width=2)

    # ---------- 树 ----------
    random.seed(11)

    def free(px, pz):
        for b in S.B:
            if (abs(px - b[3]) < b[5] / 2 + 4.5 and abs(pz - b[4]) < b[6] / 2 + 4.5):
                return False
        for a, bb in S.ROADS:
            if seg_dist(px, pz, a[0], a[1], bb[0], bb[1]) < S.ROAD_W / 2 + 3.0:
                return False
        if inside_stadium(px, pz, t['x'], t['z'], t['w'] + 14, t['d'] + 14):
            return False
        if (abs(px - c['x']) < c['w'] / 2 + 3 and abs(pz - c['z']) < c['d'] / 2 + 3):
            return False
        if (abs(px - q['x']) < q['w'] / 2 + 2 and abs(pz - q['z']) < q['d'] / 2 + 2):
            return False
        if (abs(px - p['x']) < p['w'] / 2 + 3 and abs(pz - p['z']) < p['d'] / 2 + 3):
            return False
        return True

    n = 0
    for _ in range(9000):
        px = random.uniform(S.X0 + 6, S.X1 - 6)
        pz = random.uniform(S.Z0 + 6, S.Z1 - 6)
        if not free(px, pz):
            continue
        cx_, cz_ = P(px, pz)
        r = (1.5 + random.random() * 1.1) * k
        d.ellipse([cx_ - r, cz_ - r, cx_ + r, cz_ + r], fill=TREE)
        n += 1
        if n > 270:
            break

    # ---------- 建筑 ----------
    for b in S.B:
        _id, nm, no, bx, bz, bw, bd, fl, kind = b
        a = P(bx - bw / 2, bz - bd / 2)
        bb = P(bx + bw / 2, bz + bd / 2)
        d.rectangle([a, bb], fill=BLD, outline=LINE, width=3)
        # 屋脊（长向）
        if bw >= bd:
            d.line([P(bx, bz - bd / 2), P(bx, bz + bd / 2)], fill=(150, 143, 132), width=2)
        else:
            d.line([P(bx - bw / 2, bz), P(bx + bw / 2, bz)], fill=(150, 143, 132), width=2)

    # 3号教学楼内院
    b3 = [b for b in S.B if b[0] == 'T03'][0]
    ix, iz, iw, id_ = b3[3], b3[4], b3[5], b3[6]
    d.rectangle([P(ix - iw / 2 + 11, iz - id_ / 2 + 11), P(ix + iw / 2 - 11, iz + id_ / 2 - 11)],
                fill=(246, 244, 238), outline=LINE, width=2)
    d.ellipse([P(ix - 7.5, iz - 7.5), P(ix + 7.5, iz + 7.5)],
              fill=(158, 182, 138), outline=(104, 126, 92), width=2)

    # ---------- 围墙（留门洞） ----------
    def wall(a, b):
        d.line([P(*a), P(*b)], fill=LINE, width=max(3, int(0.85 * k)))

    gy = S.GATE_MAIN[1]
    wall((S.X1, S.Z0), (S.X1, gy - 9))
    wall((S.X1, gy + 9), (S.X1, S.Z1))
    gx = S.GATE_N[0]
    wall((S.X0, S.Z0), (gx - 8, S.Z0))
    wall((gx + 8, S.Z0), (S.X1, S.Z0))
    wall((S.X0, S.Z0), (S.X0, S.Z1))
    wall((S.X0, S.Z1), (S.X1, S.Z1))

    # ---------- 校门 ----------
    for (gxx, gzz), nm, horiz in ((S.GATE_MAIN, '正门', False), (S.GATE_N, '北门', True)):
        if horiz:
            d.rectangle([P(gxx - 8, gzz - 2.2), P(gxx + 8, gzz + 2.2)],
                        fill=(252, 250, 246), outline=LINE, width=2)
            d.text((P(gxx, gzz)[0] - 16, P(gxx, gzz)[1] + 9), nm, fill=TXT, font=font(15, True))
        else:
            d.rectangle([P(gxx - 2.2, gzz - 9), P(gxx + 2.2, gzz + 9)],
                        fill=(252, 250, 246), outline=LINE, width=2)
            d.text((P(gxx, gzz)[0] - 52, P(gxx, gzz)[1] - 9), nm, fill=TXT, font=font(15, True))

    # ---------- 楼名 + 楼号 ----------
    for b in S.B:
        _id, nm, no, bx, bz, bw, bd, fl, kind = b
        cx_, cz_ = P(bx, bz)
        fs = 17 if len(nm) <= 5 else 15
        f_ = font(fs, True)
        tw = d.textlength(nm, font=f_)
        sub = 0.0 if no in ('—', '') else 15.0
        ty = cz_ - fs * 0.62 - sub / 2 - (32 if b[0] == 'T03' else 0)
        if not (bw >= bd) and len(nm) > 4:
            f_ = font(14, True)
            tw = d.textlength(nm, font=f_)
        d.text((cx_ - tw / 2, ty), nm, font=f_, fill=TXT,
               stroke_width=2, stroke_fill=(255, 255, 255))
        if sub:
            f2 = font(11)
            tw2 = d.textlength(no, font=f2)
            d.text((cx_ - tw2 / 2, ty + fs * 1.02), no, font=f2, fill=(96, 96, 102),
                   stroke_width=2, stroke_fill=(255, 255, 255))

    # 场地名
    for nm, (ax, az), dy, col, stk in (
            ('运动场', (t['x'], t['z']), -6, (46, 46, 50), (240, 238, 230)),
            ('球场', (c['x'], c['z']), -6, (250, 250, 248), (70, 92, 98)),
            ('水池', (p['x'], p['z']), -8, (252, 252, 250), (96, 126, 140))):
        f_ = font(15, True)
        tw = d.textlength(nm, font=f_)
        P_ = P(ax, az)
        d.text((P_[0] - tw / 2, P_[1] + dy), nm, font=f_, fill=col,
               stroke_width=2, stroke_fill=stk)

    # ---------- 图面要素 ----------
    d.text((46, 30), '校园总平面图', font=font(31, True), fill=TXT)
    d.text((48, 30 + 44), '北向朝上　　单位：米', font=font(14), fill=SUB)

    # 指北针
    nx, ny = Wc - 92, 88
    d.ellipse([nx - 32, ny - 32, nx + 32, ny + 32], outline=(126, 126, 132), width=2)
    d.polygon([(nx, ny - 28), (nx + 10, ny), (nx, ny - 5), (nx - 10, ny)], fill=TXT)
    d.polygon([(nx, ny + 28), (nx + 10, ny), (nx, ny + 5), (nx - 10, ny)], fill=(202, 198, 190))
    d.text((nx - 6, ny - 56), 'N', font=font(17, True), fill=TXT)

    # 比例尺
    sx, sy = 46, Hc - 58
    seg = int(50 * k)
    for i in range(2):
        d.rectangle([sx + i * seg, sy, sx + (i + 1) * seg, sy + 8],
                    fill=TXT if i % 2 == 0 else (252, 250, 246), outline=TXT, width=2)
    d.text((sx - 2, sy + 13), '0', font=font(11), fill=TXT)
    d.text((sx + seg * 2 - 20, sy + 13), '100 m', font=font(11), fill=TXT)

    # 图例
    lx, ly = Wc - 214, Hc - 172
    for i, (nm, col) in enumerate((('教学 / 宿舍楼', BLD), ('运动场', TRK),
                                   ('室外球场', CRT), ('景观水池', WTR),
                                   ('广场铺装', PAVE))):
        yy = ly + i * 28
        d.rectangle([lx, yy, lx + 20, yy + 13], fill=col, outline=LINE, width=1)
        d.text((lx + 28, yy - 3), nm, font=font(12), fill=TXT)

    im.save(out)
    print('->', out, im.size)


if __name__ == '__main__':
    draw()
