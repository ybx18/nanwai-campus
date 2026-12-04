# -*- coding: utf-8 -*-
"""校园布局数据（世界坐标，米）

坐标系：x 向东（图右）、z 向南（图下），模型里 y = -z。
数据来源：把招生鸟瞰图「整流」到正交坐标系后逐栋量取屋顶外沿。
等轴测下屋顶相对真实地面整体上移，同层数的楼偏移一致，
因此楼与楼的相对关系准确；绝对位置用环形道路、广场、跑道校核。

  w  = 东西向宽度（沿 x）
  d  = 南北向进深（沿 z）
  fl = 层数
"""

# ---------------------------------------------------------------- 场地边界
SITE = dict(x0=-228.0, x1=236.0, z0=-228.0, z1=156.0)

# ---------------------------------------------------------------- 建筑
BUILDINGS = [
    dict(id='LAB', name='实验楼',       x=-153.5, z=-155.0, w= 97.0, d= 94.0, fl=5, kind='lab',      roof='gable', shape='court'),
    dict(id='GYM', name='体育馆',       x= -68.0, z=-169.0, w= 53.0, d= 62.0, fl=2, kind='gym',      roof='flat',  shape='box'),
    dict(id='HALL',name='报告厅',       x= -64.0, z= -92.0, w= 50.0, d= 80.0, fl=2, kind='hall',     roof='flat',  shape='box'),
    dict(id='T02', name='2号教学楼',    x=-193.0, z= -53.0, w= 27.0, d= 82.0, fl=5, kind='teaching', roof='gable', shape='slab'),
    dict(id='T04', name='4号教学楼',    x=-110.0, z= -53.0, w= 27.0, d= 82.0, fl=5, kind='teaching', roof='gable', shape='slab'),
    dict(id='T07', name='1号教学楼',    x=-193.0, z=  62.0, w= 27.0, d= 96.0, fl=5, kind='teaching', roof='gable', shape='slab'),
    dict(id='T03', name='3号教学楼',    x=-113.0, z=  62.0, w= 27.0, d= 96.0, fl=5, kind='teaching', roof='gable', shape='slab'),
    dict(id='CAN', name='食堂',         x=  -5.0, z=  -2.0, w= 42.0, d= 46.0, fl=3, kind='canteen',  roof='gable', shape='box'),
    dict(id='ZH',  name='综合楼',       x=  14.0, z=  88.0, w= 48.0, d= 56.0, fl=5, kind='admin',    roof='gable', shape='box'),
    dict(id='TCH', name='教师值班用房', x= 112.0, z=  62.0, w= 42.0, d= 52.0, fl=4, kind='dorm',     roof='gable', shape='slab'),
    dict(id='D01', name='女生宿舍',     x= 159.0, z= -18.0, w= 52.0, d= 50.0, fl=5, kind='dorm',     roof='gable', shape='slab'),
    dict(id='D02', name='男生宿舍',     x= 160.0, z=  76.0, w= 42.0, d= 50.0, fl=6, kind='dorm',     roof='gable', shape='slab'),
]

# ---------------------------------------------------------------- 围合院落
# parts: [(cx, cz, w, d), ...] 各翼楼；hall: 门厅；garden: 圆形庭院 (cx, cz, r)
COURTS_PARTS = {
    # 实验楼：北翼 + 东西两翼，开口朝南；南侧另有门厅
    'LAB': dict(parts=[(-153.5, -193.0,  97.0, 18.0),
                       (-197.0, -134.0,  19.0, 82.0),
                       (-110.0, -134.0,  19.0, 82.0)],
                hall=(-153.5, -101.0, 60.0, 16.0),
                garden=(-153.5, -140.0, 13.0)),
    # 2 号 + 4 号：东西两翼 + 北翼，开口朝南
    'M':   dict(parts=[(-193.0,  -53.0,  27.0, 82.0),
                       (-110.0,  -53.0,  27.0, 82.0),
                       (-151.5,  -85.0,  83.0, 18.0)],
                garden=(-151.5, -44.0, 12.0)),
    # 7 号 + 3 号：东西两翼 + 南翼，开口朝北；北端圆形广场
    'S':   dict(parts=[(-193.0,   62.0,  27.0, 96.0),
                       (-113.0,   62.0,  27.0, 96.0),
                       (-153.0,  102.0,  80.0, 20.0)],
                garden=(-153.0,  34.0, 15.0)),
}

# ---------------------------------------------------------------- 场地要素
TRACK_W = dict(x=82.0, z=-136.0, w=158.0, d=84.0)

COURTS_W = [# 运动场东侧：紧贴跑道外侧，升旗台两侧各三片（航拍 35s/122s 实测）
            # 长边平行跑道，宽 24 深 16，间距 4；升旗台居中占 x 72~92
            dict(x= -2.0, z=-81.0, w=24.0, d=16.0, k='courtside'),
            dict(x= 26.0, z=-81.0, w=24.0, d=16.0, k='courtside'),
            dict(x= 54.0, z=-81.0, w=24.0, d=16.0, k='courtside'),
            dict(x=110.0, z=-81.0, w=24.0, d=16.0, k='courtside'),
            dict(x=138.0, z=-81.0, w=24.0, d=16.0, k='courtside'),
            dict(x=166.0, z=-81.0, w=24.0, d=16.0, k='courtside'),
            # 男生宿舍东侧，沿南北排列
            dict(x=206.0, z=-48.0, w=40.0, d=22.0, k='tennis'),
            dict(x=206.0, z=-12.0, w=40.0, d=22.0, k='tennis'),
            dict(x=206.0, z= 22.0, w=40.0, d=22.0, k='tennis')]

LAKE_W = dict(x=48.0, z=-22.0, w=58.0, d=34.0)

GATE_S_W = dict(x=-57.0, z=156.0, w=26.0, d=12.0)
GATE_N_W = dict(x=232.0, z=-40.0, w=12.0, d=14.0)

PLAZA_W = dict(x=-57.0, z=128.0, w=74.0, d=42.0)
BED_W = dict(x=-57.0, z=99.0, r=17.0)


# ---------------------------------------------------------------- 导出
def meta_buildings():
    out = []
    for b in BUILDINGS:
        out.append(dict(id=b['id'], name=b['name'], x=b['x'], z=b['z'],
                        w=b['w'], d=b['d'], h=round(b['fl'] * 4.2 + 1.5, 1),
                        floors=b['fl'], kind=b['kind'], roof=b['roof']))
    return out


def meta_zones():
    zs = [dict(n=b['name'], x=b['x'], z=b['z'],
               r=round(max(b['w'], b['d']) / 2 + 6, 1)) for b in meta_buildings()]
    zs.append(dict(n='运动场', x=TRACK_W['x'], z=TRACK_W['z'], r=80.0))
    zs.append(dict(n='景观池', x=LAKE_W['x'], z=LAKE_W['z'], r=16.0))
    zs.append(dict(n='室外球场', x=184.0, z=26.0, r=32.0))
    zs.append(dict(n='校前广场', x=PLAZA_W['x'], z=PLAZA_W['z'], r=34.0))
    zs.append(dict(n='正门', x=GATE_S_W['x'], z=GATE_S_W['z'], r=16.0))
    return zs


def meta_map():
    return dict(x0=SITE['x0'], x1=SITE['x1'], z0=SITE['z0'], z1=SITE['z1'])


def check():
    """自检：建筑互不相交、不出围墙。"""
    bad = []
    bs = meta_buildings()
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            dx = abs(a['x'] - b['x']) - (a['w'] + b['w']) / 2
            dz = abs(a['z'] - b['z']) - (a['d'] + b['d']) / 2
            if dx < 0 and dz < 0:
                bad.append((a['id'], b['id'], round(-dx, 1), round(-dz, 1)))
    out = []
    for a in bs:
        if (a['x'] - a['w'] / 2 < SITE['x0'] or a['x'] + a['w'] / 2 > SITE['x1'] or
                a['z'] - a['d'] / 2 < SITE['z0'] or a['z'] + a['d'] / 2 > SITE['z1']):
            out.append(a['id'])
    return bad, out


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    print('%-5s %-12s %8s %8s %7s %7s %5s' % ('id', 'name', 'x', 'z', 'w', 'd', 'h'))
    for b in meta_buildings():
        print('%-5s %-12s %8.1f %8.1f %7.1f %7.1f %5.1f'
              % (b['id'], b['name'], b['x'], b['z'], b['w'], b['d'], b['h']))
    bad, out = check()
    print('相交:', bad if bad else '无')
    print('出界:', out if out else '无')
