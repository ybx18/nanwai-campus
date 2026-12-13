# -*- coding: utf-8 -*-
"""校园总平面数据层（世界坐标，米）

坐标系：x 向东、z 向南；模型里 y = -z。校园主轴已对齐（绕 Z 转 -27°）。

本文件只放数据，不含任何几何生成逻辑。生成层 build.py 只读这里，
不允许自己写死尺寸、朝向或材质。

建筑轮廓一律用多边形（outline），不再用矩形包围盒：
2 号、5 号是匚字形，7 号、9 号、13 号也不是规整矩形，用包围盒会失真。

数据来源
  建筑轮廓  OpenStreetMap 实测，按主轴旋转后取原始顶点
  场地要素  OSM 实测 + 现场指认（跑道贴主席台、景观池在食堂与女生宿舍之间、
            花坛在 5 号教学楼与自珍楼之间）
"""

# ---------------------------------------------------------------- 场地
SITE = dict(x0=-142.5, x1=123.4, z0=-173.5, z1=173.7)
SITE_AREA_MU = 138.5

# ---------------------------------------------------------------- 建筑
# id / 名称 / 类型 / 层数 / 轮廓顶点[(x,z), ...]
BUILDINGS = [
    dict(id='B01', key='SIZHOU', name='四洲楼', kind='teaching', floors=5, outline=[(-108.5, 139.7), (-45.2, 139.9), (-45.1, 127.8), (-49.2, 127.8), (-53.2, 127.8), (-70.8, 127.8), (-74.1, 127.7), (-98.0, 127.7), (-103.7, 127.6), (-108.4, 127.6)]),
    dict(id='B02', key='T02', name='2号教学楼', kind='teaching', floors=5, outline=[(19.1, 139.9), (-32.6, 140.4), (-32.7, 128.3), (-26.1, 128.5), (-25.9, 123.1), (-32.6, 122.9), (-32.9, 104.9), (-25.9, 104.8), (-26.0, 98.4), (-33.3, 98.5), (-33.4, 88.1), (0.1, 87.8), (7.9, 87.7), (19.6, 87.6), (19.7, 98.3), (16.6, 98.3), (-18.7, 98.7), (-18.4, 127.9), (16.6, 127.6), (19.0, 127.5)]),
    dict(id='B03', key='HALLS', name='光启小礼堂', kind='hall', floors=2, outline=[(-96.0, 102.7), (-96.3, 124.9), (-74.1, 125.1), (-74.1, 103.0)]),
    dict(id='B04', key='COR4', name='连廊C4', kind='corridor', floors=3, outline=[(-98.4, 99.7), (-98.0, 127.7), (-103.7, 127.6), (-103.7, 121.3), (-110.6, 121.3), (-110.8, 101.9), (-103.7, 101.9), (-103.7, 99.7)]),
    dict(id='B05', key='T05', name='5号教学楼', kind='teaching', floors=5, outline=[(43.1, 139.6), (94.9, 139.1), (94.8, 127.1), (88.1, 127.2), (88.1, 122.8), (94.8, 122.7), (94.7, 104.2), (87.4, 104.3), (87.3, 97.0), (94.8, 96.9), (94.7, 86.7), (41.7, 87.3), (41.8, 98.0), (49.6, 97.9), (80.2, 97.6), (80.5, 126.8), (49.9, 127.2), (43.0, 127.2)]),
    dict(id='B06', key='COR6', name='连廊C6', kind='corridor', floors=3, from_floor=2, outline=[(-26.0, 98.4), (-33.3, 98.5), (-49.4, 98.8), (-49.3, 105.2), (-44.5, 105.1), (-32.9, 104.9), (-25.9, 104.8)]),
    dict(id='B07', key='TIANYAN', name='天演楼', kind='teaching', floors=5, outline=[(-109.0, 99.8), (-103.7, 99.7), (-98.4, 99.7), (-74.1, 99.3), (-70.8, 99.3), (-53.3, 98.9), (-49.4, 98.8), (-49.4, 88.5), (-109.1, 89.3)]),
    dict(id='B08', key='COR8', name='长廊C8', kind='canopy', floors=3, outline=[(0.7, 17.5), (0.5, 37.8), (0.5, 41.1), (0.3, 59.5), (0.3, 63.6), (0.1, 87.8), (7.9, 87.7), (7.0, 17.7)]),
    dict(id='B09', key='HALL', name='光启大礼堂', kind='hall', floors=2, outline=[(-12.1, 34.5), (-12.1, 37.9), (-12.2, 41.1), (-12.2, 50.5), (-12.3, 59.3), (-12.3, 63.3), (-12.3, 68.0), (-44.9, 67.8), (-71.4, 67.6), (-71.4, 65.3), (-71.2, 34.2)]),
    dict(id='B10', key='GYM', name='室内体育馆', kind='gym', floors=2, outline=[(-78.8, 65.4), (-78.6, 50.0), (-78.5, 35.4), (-102.1, 35.1), (-118.1, 35.0), (-123.6, 35.0), (-123.9, 65.0), (-112.3, 65.1), (-95.9, 65.3)]),
    dict(id='B11', key='ZIZHEN', name='自珍楼', kind='teaching', floors=5, outline=[(106.0, 17.9), (75.7, 17.8), (59.2, 17.8), (59.2, 1.3), (106.1, 1.4), (106.0, 8.8)]),
    dict(id='B12', key='CAN', name='食堂', kind='canteen', floors=3, outline=[(46.1, 18.6), (46.4, 8.5), (46.9, -8.3), (47.3, -26.8), (1.9, -27.9), (0.7, 17.5), (7.0, 17.7)]),
    dict(id='B13', key='TCH', name='教师值班用房', kind='dorm', floors=4, outline=[(61.7, -44.9), (78.4, -44.9), (107.8, -44.8), (107.9, -58.8), (104.9, -58.8), (104.9, -62.4), (100.9, -62.5), (101.0, -66.0), (61.7, -66.1), (61.7, -50.3)]),
    dict(id='B14', key='STAGE', name='主席台', kind='podium', floors=1, outline=[(-118.6, -83.4), (-118.0, -61.0), (-126.5, -60.8), (-127.1, -83.2)]),
    dict(id='B16', key='D01', name='女生宿舍', kind='dorm', floors=5, outline=[(3.2, -96.3), (48.5, -96.5), (48.5, -102.6), (48.5, -111.2), (48.5, -116.1), (3.1, -115.9)]),
    dict(id='B18', key='D02', name='男生宿舍', kind='dorm', floors=5, outline=[(57.6, -96.8), (103.0, -97.0), (102.9, -116.5), (57.5, -116.3), (57.5, -111.1), (57.6, -102.7)]),
    dict(id='B19', key='SEC', name='保卫处', kind='guard', floors=2, outline=[(2.6, -158.8), (2.3, -153.4), (11.4, -153.0), (11.1, -146.6), (24.0, -146.0), (24.6, -157.8)]),
]

# ---------------------------------------------------------------- 运动场
TRACK = dict(x=-72.1, z=-68.4, w=92.0, d=177.0, lanes=8, straight=74.0,
             r_in=34.0, r_out=43.0, axis='y')      # axis: 长轴方向，'x' 东西 / 'y' 南北
FLAGDECK = dict(x=-22.1, z=-68.4, size=4.6)       # 升旗台，跑道东侧外沿

# ---------------------------------------------------------------- 球场
# kind: basket / volley / badminton / tennis / sandpit
COURTS = [
    dict(kind='basket',    x= -115.1, z=   17.3, w=23.6, d=32.8),
    dict(kind='basket',    x=  -21.1, z=   14.8, w=25.6, d=31.3),
    dict(kind='basket',    x=   66.3, z= -152.7, w=18.5, d=33.4),
    dict(kind='basket',    x=   84.8, z= -152.7, w=18.5, d=33.4),
    dict(kind='volley',    x=  -14.3, z=  -42.7, w=18.1, d=44.3),
    dict(kind='volley',    x=  -14.0, z= -112.7, w=17.8, d=64.1),
    dict(kind='sandpit',   x=  -94.6, z=   21.0, w=13.4, d= 6.2),
    dict(kind='sandpit',   x=  -43.9, z=   20.8, w=10.6, d= 6.8),
    dict(kind='badminton', x=   45.4, z= -157.9, w=13.0, d=24.0),
    dict(kind='tennis',    x=  104.0, z= -149.8, w=11.0, d=24.0),
]

# ---------------------------------------------------------------- 景观
LAKE = dict(x=24.9, z=-55.4, w=40.0, d=26.0)
BED  = dict(
    big=dict(x=25.0, z=52.0, r=17.5),      # 大环：绿篱外圈 + 铺装内圈 + 中心圆
    small=dict(x=60.0, z=52.0, r=12.0),     # 小环：放射分块
)

# ---------------------------------------------------------------- 出入口
# wall: 所在围墙方位（south / north / east / west）
GATES = [
    dict(name='东门',  wall='east',  z=52.0),     # 5 号教学楼与自珍楼之间，主门
    dict(name='北门',  wall='east',  z=-96.0),    # 宿舍区旁，侧门
]

PLAZA = dict(x=-40.0, z=150.0, w=58.0, d=32.0)

# ---------------------------------------------------------------- 校名景石
# 东门外侧、正对门洞的一块长条校名墙石，两面刻字。
# 长轴沿 z（与门楼平行），正面朝东，来校方向先看到字。
# x 取「东门门楼中心 EAST_X + 18」= SITE.x1 - 11.4 + 18，场地尺寸变了自己跟着改。
STONE = dict(
    key='GATE_STONE',
    name='南昌市外国语',
    x=112.0, z=52.0,          # 石心：挪到门洞中轴，正对东门门洞
    length=15.0,              # 长（沿 z）：收到门洞宽度量级，不再挡门面
    depth=2.00,               # 厚（沿 x）
    height=1.50,              # 高：收到原来的一半
    pad=1.60,                 # 基座铺装外扩
    yaw=0.0,                  # 绕 Z 旋转，0 = 长轴沿 z
    face='E',                 # 刻字朝向：E 朝东，正对来校方向
    text='',                  # 暂时不刻字
    text_size=2.40,
    text_spacing=0.0,         # 0 = 自动：按字数把字撑满石长的 70%
    both_sides=True,          # 靠校内那面也刻同一行
    sub='',                   # 副行（例如英文校名），留空则不生成
    sub_size=0.60,
)


# ---------------------------------------------------------------- 材质（按建筑类型）
MATERIALS = {
    'teaching': 'wallTeach',
    'hall':     'wallHall',
    'gym':      'wallGym',
    'canteen':  'wallCanteen',
    'dorm':     'wallDorm',
    'corridor': 'wallCorr',
    'canopy':   'roofGlass',
    'podium':   'stoneLt',
    'guard':    'wallDorm',
}

# ---------------------------------------------------------------- 换算参数（招生图整流用）
COS, SIN = 0.8910, -0.4540
K_PX = 0.43
U0, V0 = 550.0, 450.0


def by_id(bid):
    for b in BUILDINGS:
        if b['id'] == bid:
            return b
    return None


def bbox(outline):
    xs = [p[0] for p in outline]; zs = [p[1] for p in outline]
    return min(xs), max(xs), min(zs), max(zs)


def center(b):
    x0, x1, z0, z1 = bbox(b['outline'])
    return (x0 + x1) / 2, (z0 + z1) / 2


def meta_buildings():
    out = []
    for b in BUILDINGS:
        x0, x1, z0, z1 = bbox(b['outline'])
        out.append(dict(id=b['id'], name=b['name'], kind=b['kind'],
                        floors=b['floors'], x=round((x0+x1)/2, 1), z=round((z0+z1)/2, 1),
                        w=round(x1-x0, 1), d=round(z1-z0, 1),
                        h=round(b['floors'] * 4.2 + 1.5, 1)))
    return out


def meta_map():
    return dict(x0=SITE['x0'], x1=SITE['x1'], z0=SITE['z0'], z1=SITE['z1'])


def check():
    bad = []
    bs = meta_buildings()
    for i, a in enumerate(bs):
        for c in bs[i+1:]:
            dx = abs(a['x']-c['x']) - (a['w']+c['w'])/2
            dz = abs(a['z']-c['z']) - (a['d']+c['d'])/2
            if dx < 0 and dz < 0:
                bad.append((a['id'], c['id']))
    out = [b['id'] for b in bs
           if b['x']-b['w']/2 < SITE['x0'] or b['x']+b['w']/2 > SITE['x1']
           or b['z']-b['d']/2 < SITE['z0'] or b['z']+b['d']/2 > SITE['z1']]
    return bad, out


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    print('%-5s %-12s %-9s %3s %8s %8s %6s %6s' % ('id','name','kind','fl','x','z','w','d'))
    for b in meta_buildings():
        print('%-5s %-12s %-9s %3d %8.1f %8.1f %6.1f %6.1f'
              % (b['id'], b['name'], b['kind'], b['floors'], b['x'], b['z'], b['w'], b['d']))
    bad, out = check()
    print('相交:', bad or '无')
    print('出界:', out or '无')
    print('建筑数:', len(BUILDINGS))
