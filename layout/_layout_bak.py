# -*- coding: utf-8 -*-
"""校园布局数据（场地本地坐标系）

坐标来源：招生鸟瞰图量测（像素），整张图相对场地轴旋转 -19.2°。
定义：
    u =  x*cosθ + y*sinθ      （沿场地长边，图右为 +）
    v = -x*sinθ + y*cosθ      （垂直于长边，图下为 +）
世界坐标： X = (u - U0) * K ，Z = (v - V0) * K
所有建筑的长边 L 沿 u，进深 W 沿 v，因此模型里不需要逐栋旋转。
"""
import math

THETA = math.radians(-19.2)
COS, SIN = math.cos(THETA), math.sin(THETA)
SITE = dict(x0=-252.0, x1=252.0, z0=-206.0, z1=176.0)

K = 1.15              # 米 / 像素
U0, V0 = 212.0, 273.0  # 场地中心（像素）


# 等轴测图里，屋顶面相对真实占地整体偏左上；层数越高偏得越多。
# 实测约 (2.0, 3.0) 像素 / 层，再加一个常数底数。
ISO_DX, ISO_DY = 2.0, 3.0
ISO_CX, ISO_CY = 25.0, 27.0


def uv(px, py):
    return (px * COS + py * SIN, -px * SIN + py * COS)


def w2(px, py):
    u, v = uv(px, py)
    return ((u - U0) * K, (v - V0) * K)


# 名称, 图心 px/py, 长 L(px,沿u), 进深 W(px,沿v), 层数, 类型, 屋顶
# 屋顶: gable=双坡, hip=四坡, flat=平顶带女儿墙, shed=单坡
BUILDINGS = [
    # o='u' 长边沿场地长轴；o='v' 长边沿短轴。L/W 都是沿 o 方向 / 垂直方向
    dict(id='LAB', name='实验楼',      px=102, py=128, L=80, W=58, fl=5, kind='lab',      roof='gable', shape='court', o='v'),
    dict(id='GYM', name='体育馆',      px=160, py=96,  L=72, W=36, fl=2, kind='gym',      roof='flat',  shape='box',   o='v'),
    dict(id='HALL', name='报告厅',     px=221, py=152, L=56, W=42, fl=2, kind='hall',     roof='flat',  shape='box',   o='v'),
    dict(id='T02', name='2号教学楼',   px=138, py=207, L=70, W=27, fl=5, kind='teaching', roof='gable', shape='slab',  o='v'),
    dict(id='T04', name='4号教学楼',   px=179, py=194, L=54, W=34, fl=5, kind='teaching', roof='gable', shape='box',   o='u'),
    dict(id='T03', name='3号教学楼',   px=199, py=268, L=66, W=36, fl=5, kind='teaching', roof='gable', shape='ell',   o='u'),
    dict(id='T07', name='1号教学楼',   px=174, py=311, L=58, W=26, fl=5, kind='teaching', roof='gable', shape='slab',  o='u'),
    dict(id='CAN', name='食堂',        px=279, py=176, L=52, W=36, fl=3, kind='canteen',  roof='gable', shape='box',   o='u'),
    dict(id='ZH',  name='综合楼',      px=307, py=251, L=45, W=40, fl=5, kind='admin',    roof='gable', shape='box',   o='v'),
    dict(id='TCH', name='教师值班用房', px=381, py=219, L=72, W=42, fl=4, kind='dorm',     roof='gable', shape='slab',  o='v'),
    dict(id='D01', name='女生宿舍',    px=404, py=112, L=62, W=44, fl=5, kind='dorm',     roof='gable', shape='slab',  o='u'),
    dict(id='D02', name='男生宿舍',    px=440, py=187, L=60, W=46, fl=6, kind='dorm',     roof='gable', shape='slab',  o='u'),
]

# 运动场（外沿跑道）
TRACK = dict(px=331, py=89, L=154, W=85)

# 小型球场（图心 px/py, L, W）
COURTS = [
    dict(px=272, py=205, L=34, W=22, k='basket'),
    dict(px=305, py=200, L=30, W=20, k='basket'),
    dict(px=470, py=150, L=40, W=24, k='tennis'),
    dict(px=470, py=196, L=40, W=24, k='tennis'),
    dict(px=478, py=245, L=40, W=24, k='tennis'),
]

# 正门 / 北门（图心 px/py）
GATE_S = dict(px=288, py=296, w=26, d=12)
GATE_N = dict(px=466, py=112, w=14, d=10)

# 人工湖（图上轮廓，像素）
LAKE_PX = [(352, 150), (372, 143), (388, 152), (386, 170), (372, 178), (356, 172), (346, 160)]

# 围墙四角（图上粗略），用于生成环形道路与边界
FENCE_PX = [(20, 100), (566, 258), (404, 470), (52, 300)]


def rect(cx_px, cy_px, L_px, W_px, o='u'):
    """像素矩形 -> 世界 (x, z, w, d)；o='v' 时长边转向 Z"""
    x, z = w2(cx_px, cy_px)
    if o == 'v':
        return x, z, W_px * K, L_px * K
    return x, z, L_px * K, W_px * K


def meta_buildings():
    out = []
    for b in BUILDINGS:
        px = b['px'] + ISO_DX * b['fl'] + ISO_CX
        py = b['py'] + ISO_DY * b['fl'] + ISO_CY
        x, z, w, d = rect(px, py, b['L'], b['W'], b.get('o', 'u'))
        h = b['fl'] * 4.2 + 1.5
        out.append(dict(id=b['id'], name=b['name'], x=round(x, 1), z=round(z, 1),
                        w=round(w, 1), d=round(d, 1), h=round(h, 1),
                        floors=b['fl'], kind=b['kind'], roof=b['roof']))
    return out


def meta_zones():
    zs = []
    for b in meta_buildings():
        zs.append(dict(n=b['name'], x=b['x'], z=b['z'], r=round(max(b['w'], b['d']) / 2 + 6, 1)))
    tx, tz, tw, td = rect(TRACK['px'], TRACK['py'], TRACK['L'], TRACK['W'])
    zs.append(dict(n='运动场', x=round(tx, 1), z=round(tz, 1), r=round(max(tw, td) / 2, 1)))
    lx = sum(p[0] for p in LAKE_PX) / len(LAKE_PX)
    ly = sum(p[1] for p in LAKE_PX) / len(LAKE_PX)
    wx, wz = w2(lx, ly)
    zs.append(dict(n='景观池', x=round(wx, 1), z=round(wz, 1), r=12))
    gx, gz, _, _ = rect(GATE_S['px'], GATE_S['py'], GATE_S['w'], GATE_S['d'])
    zs.append(dict(n='正门', x=round(gx, 1), z=round(gz, 1), r=14))
    return zs


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    bs = meta_buildings()
    print('%-5s %-10s %8s %8s %7s %7s %5s' % ('id', 'name', 'x', 'z', 'w', 'd', 'h'))
    for b in bs:
        print('%-5s %-10s %8.1f %8.1f %7.1f %7.1f %5.1f' % (b['id'], b['name'], b['x'], b['z'], b['w'], b['d'], b['h']))
    bad = []
    for i, a in enumerate(bs):
        for c in bs[i + 1:]:
            dx = abs(a['x'] - c['x']) - (a['w'] + c['w']) / 2
            dz = abs(a['z'] - c['z']) - (a['d'] + c['d']) / 2
            if dx < 0 and dz < 0:
                bad.append((a['id'], c['id'], round(-dx, 1), round(-dz, 1)))
    print('重叠', len(bad), bad)
    tx, tz, tw, td = rect(TRACK['px'], TRACK['py'], TRACK['L'], TRACK['W'])
    print('track', round(tx, 1), round(tz, 1), round(tw, 1), round(td, 1))
