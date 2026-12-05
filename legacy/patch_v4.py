# -*- coding: utf-8 -*-
"""【一次性脚本 · 已完成 · 勿重跑】从 build_v3.py 生成 build_v4.py

此脚本在 2026-11-29 把 v3 改造成 v4 时跑过一次，任务已完成。
它读取旧的 build_v3.py 并覆盖写 build_v4.py——现在再跑会拿旧版
代码把当前的 build_v4.py（含航拍修订、树形、屋顶设备等）全部冲掉。

要改模型，直接改 build_v4.py 和 layout/layout.py，不要用这个脚本。
路径也是硬编码的绝对路径，换个机器必然失败。
"""
import re, sys
sys.stdout.reconfigure(encoding='utf-8')

SRC = r'F:/lobster/2026-11-21-23-56-26/campus/build_v3.py'
DST = r'F:/lobster/2026-11-21-23-56-26/campus/build_v4.py'
s = open(SRC, encoding='utf-8').read()

def cut(src, name):
    """返回 (start, end) —— 函数定义到下一个顶层 def / 分隔行"""
    m = re.search(r'^def %s\(' % name, src, re.M)
    if not m:
        raise SystemExit('not found: ' + name)
    start = m.start()
    nxt = re.search(r'^(def |# ={8,})', src[m.end():], re.M)
    return start, m.end() + nxt.start()

GROUND = '''def ground():
    """场地基面：顶面严格落在 z=0；场地 490 × 328（中心 z=-36）"""
    o = []
    o.append(box("gd_env", 900.0, 900.0, 0.40, 0, 36, -0.46, M['cityGnd']))
    o.append(box("gd_kerb", 2 * 248.0, 2 * 167.0, 0.42, 0, 36, -0.24, M['stoneLt']))
    o.append(box("gd_base", 2 * 245.0, 2 * 164.0, 0.40, 0, 36, -0.20, M['grass']))
    return join(o, "GROUND")


'''

ROADS = '''def roads():
    """环路（贴围墙内侧一圈）+ 正门进校路 + 校内主路"""
    o = []
    t = 7.6
    # 场地：x -245…245，z -200…128（y = -z ∈ -128…200），中心 y=36
    XL, XR = -239.0, 239.0
    YN, YS = 194.0, -122.0
    o.append(box("rd_n", XR - XL + t, t, 0.06, 0, YN, 0.03, M['road']))
    o.append(box("rd_s", XR - XL + t, t, 0.06, 0, YS, 0.03, M['road']))
    o.append(box("rd_w", t, YN - YS, 0.06, XL, (YN + YS) / 2, 0.03, M['road']))
    o.append(box("rd_e", t, YN - YS, 0.06, XR, (YN + YS) / 2, 0.03, M['road']))
    # 路缘白线
    for nm, yy in (("n", YN), ("s", YS)):
        o.append(box(f"rd_l{nm}", XR - XL, 0.14, 0.02, 0, yy, 0.09, M['roadLn']))
    for nm, xx in (("w", XL), ("e", XR)):
        o.append(box(f"rd_l{nm}", 0.14, YN - YS, 0.02, xx, (YN + YS) / 2, 0.09, M['roadLn']))
    # 正门进校路（门在 x=-43）
    o.append(box("rd_gate", 9.6, 24.0, 0.06, -43.0, -110.0, 0.03, M['road']))
    # 校内主路：从广场往北串起食堂、教学区
    o.append(box("rd_mid", 8.0, 150.0, 0.06, -30.0, -20.0, 0.03, M['road']))
    o.append(box("rd_e2", 8.0, 120.0, 0.06, 100.0, 40.0, 0.03, M['road']))
    o.append(box("rd_x1", 130.0, 8.0, 0.06, 20.0, -60.0, 0.03, M['road']))
    o.append(box("rd_x2", 120.0, 8.0, 0.06, -60.0, 30.0, 0.03, M['road']))
    return join(o, "ROADS")


'''

BOUNDARY = '''def boundary():
    """围墙：石基 + 铁艺栏杆 + 墩柱。
       正门在南边界 z=128（x=-43）留 30m 门洞；北门在东边界 z=-16（y=16）留 14m 门洞。"""
    o = []
    X, YN, YS = 245.0, 200.0, -128.0
    GX, GS, GY, GE = -43.0, 30.0, 16.0, 14.0
    hw, hb = 1.55, 0.55

    def seg(nm, cx, cy, lx, ly):
        o.append(box(f"bd_w{nm}", lx, ly, hb, cx, cy, hb / 2, M['stone']))
        o.append(box(f"bd_r{nm}", max(lx - 0.12, 0.10), max(ly - 0.12, 0.10), hw,
                     cx, cy, hb + hw / 2, M['steelDk']))
        ln = max(lx, ly)
        n = max(1, int(round(ln / 24.0)))
        for i in range(n + 1):
            off = -ln / 2 + ln * i / n
            px, py = (cx + off, cy) if lx >= ly else (cx, cy + off)
            o.append(box(f"bd_p{nm}{i}", 0.52, 0.52, 2.30, px, py, 1.15, M['stoneLt']))

    seg("S1", (-X + GX - GS / 2) / 2, YS, GX - GS / 2 + X, 0.36)
    seg("S2", (X + GX + GS / 2) / 2, YS, X - GX - GS / 2, 0.36)
    seg("N", 0, YN, 2 * X, 0.36)
    seg("W", -X, (YN + YS) / 2, 0.36, YN - YS)
    seg("E1", X, (YN + GY + GE / 2) / 2, 0.36, YN - GY - GE / 2)
    seg("E2", X, (YS + GY - GE / 2) / 2, 0.36, GY - GE / 2 - YS)
    return join(o, "BOUNDARY")


'''

COURT1 = '''def court_one(cx, cy, w, d, kind='basket'):
    """单块室外球场：地面 + 内场 + 白线 + 球架/网柱"""
    o = []
    o.append(box("co_g", w + 3.0, d + 3.0, 0.10, cx, cy, 0.05, M['grassDk']))
    o.append(box("co_s", w, d, 0.12, cx, cy, 0.06, M['courtB']))
    o.append(box("co_i", w - 4.0, d - 3.0, 0.015, cx, cy, 0.128, M['courtR']))
    o.append(box("co_m", 0.10, d - 3.0, 0.015, cx, cy, 0.132, M['white']))
    o.append(ring_pts("co_c", capsule(cx, cy, 0.2, min(w, d) * 0.16),
                      capsule(cx, cy, 0.2, min(w, d) * 0.15), 0.128, 0.138, M['white']))
    if kind == 'basket':
        for sx in (-1, 1):
            o.append(cyl(f"co_ho{sx}", 0.22, 3.05, cx + sx * (w / 2 - 0.9), cy, 0, M['steel'], 10))
            o.append(box(f"co_bk{sx}", 0.10, 1.7, 1.0, cx + sx * (w / 2 - 0.9), cy, 3.3, M['white']))
    else:
        for sx in (-1, 1):
            for sy in (-1, 1):
                o.append(cyl(f"co_po{sx}{sy}", 0.07, 1.05, cx + sx * (w / 2 - 0.6),
                             cy + sy * (d / 2 - 0.6), 0, M['steel'], 6))
        o.append(box("co_net", 0.05, d - 1.2, 0.95, cx, cy, 1.05, M['steelDk']))
    return join(o, "COURT")


'''

BUILD_ALL = '''def build_all():
    """按招生鸟瞰图还原总平面。场地本地坐标：+x 为图右，+z 为图下（y = -z）。
       楼栋坐标与尺寸来自 layout/layout.py（图上量测，统一朝向）。"""
    import sys as _sys
    _here = os.path.dirname(os.path.abspath(__file__))
    if os.path.join(_here, 'layout') not in _sys.path:
        _sys.path.insert(0, os.path.join(_here, 'layout'))
    import layout as LY

    ground()
    roads()
    boundary()

    # ---- 出入口：正门在南边界，北门在东边界
    g = gate(-128.0)
    if g:
        g.location.x += -43.0
    side_gate(245.0, 16.0, '北门', axis='y')
    pz = plaza_east()
    if pz:
        pz.location.x += -143.0
        pz.location.y += -26.0

    # ---- 运动场：北部居中，东西长轴（直道 84.5 + 弯道 46.3）
    tx, tz, tw, td = LY.rect(LY.TRACK['px'], LY.TRACK['py'], LY.TRACK['L'], LY.TRACK['W'])
    track(tx, -tz, 84.5, 36.5, 46.3, 'x')

    # ---- 室外球场
    for c in LY.COURTS:
        cx, cz, cw, cd = LY.rect(c['px'], c['py'], c['L'], c['W'])
        court_one(cx, -cz, cw, cd, c.get('k', 'basket'))

    # ---- 景观池
    lx = sum(p[0] for p in LY.LAKE_PX) / len(LY.LAKE_PX)
    ly_ = sum(p[1] for p in LY.LAKE_PX) / len(LY.LAKE_PX)
    wx, wz = LY.w2(lx, ly_)
    lake(wx, -wz, 0.62)

    B = {b['id']: b for b in LY.meta_buildings()}

    # ---- 实验楼：U 形围合，开口朝南（朝 2 号楼）
    b = B['LAB']
    x0, x1 = b['x'] - b['w'] / 2, b['x'] + b['w'] / 2
    z0, z1 = b['z'] - b['d'] / 2, b['z'] + b['d'] / 2
    u_building('LAB', 'LAB', [
        (b['x'], -(z0 + 7.0), b['w'], 14.0),
        (x0 + 7.0, -((z0 + 14.0 + z1) / 2), 14.0, b['d'] - 14.0),
        (x1 - 7.0, -((z0 + 14.0 + z1) / 2), 14.0, b['d'] - 14.0),
    ], b['floors'], 4.4, '实验楼', M['blueRoof'], kind='lab',
        garden=(b['x'], -((z0 + 14.0 + z1) / 2), 7.5))

    # ---- 体育馆 / 报告厅（平顶大体量）
    b = B['GYM']
    gym('GYM', 'GYM', b['w'], b['d'], b['x'], -b['z'], '体育馆')
    b = B['HALL']
    hall('HALL', 'HALL', b['w'], b['d'], b['x'], -b['z'], '报告厅', flat=True)

    # ---- 教学楼
    b = B['T02']
    teaching('T02', 'T02', b['w'], b['d'], b['floors'], b['x'], -b['z'], 4.2,
             '2号教学楼', entry='E')
    b = B['T04']
    teaching('T04', 'T04', b['w'], b['d'], b['floors'], b['x'], -b['z'], 4.2,
             '4号教学楼', entry='S')
    b = B['T03']
    teaching('T03', 'T03', b['w'], b['d'], b['floors'], b['x'], -b['z'], 4.2,
             '3号教学楼', entry='E')
    b = B['T07']
    teaching('T07', 'T07', b['w'], b['d'], b['floors'], b['x'], -b['z'], 4.2,
             '7号教学楼', entry='N')

    # ---- 食堂 / 综合楼
    b = B['CAN']
    canteen('CAN', 'CAN', b['w'], b['d'], b['x'], -b['z'], '食堂')
    b = B['ZH']
    teaching('ZH', 'ZH', b['w'], b['d'], b['floors'], b['x'], -b['z'], 4.4,
             '综合楼', entry='S', pv=False)

    # ---- 宿舍区
    b = B['D01']
    dorm('D01', 'D01', b['w'], b['d'], b['floors'], b['x'], -b['z'], 3.15, '女生宿舍')
    b = B['D02']
    dorm('D02', 'D02', b['w'], b['d'], b['floors'], b['x'], -b['z'], 3.15, '男生宿舍')
    b = B['TCH']
    dorm('TCH', 'TCH', b['w'], b['d'], b['floors'], b['x'], -b['z'], 3.05, '教师值班用房')

    # ---- 以布局表为准重建 BUILDINGS（函数自登记的是各自的局部坐标）
    BUILDINGS.clear()
    BUILDINGS.extend(LY.meta_buildings())

    aprons()
    greenery()
    city_context()


'''

for name, body in (('ground', GROUND), ('roads', ROADS), ('boundary', BOUNDARY), ('build_all', BUILD_ALL)):
    a, b = cut(s, name)
    s = s[:a] + body + s[b:]

# 元数据：分区与地图范围
s = s.replace('''    "zones": (
        [{"n": b["name"], "x": b["x"], "z": b["z"],
          "r": round(max(b["w"], b["d"]) / 2 + 9, 1)} for b in BUILDINGS]
        + [
            {"n": "运动场", "x": TRK_C[0], "z": -TRK_C[1], "r": TRK_R + 12},
            {"n": "室外球场", "x": CRT_C[0], "z": -CRT_C[1], "r": 32},
            {"n": "景观池", "x": LAKE_C[0], "z": -LAKE_C[1], "r": 18},
            {"n": "校前广场", "x": 108.0, "z": 90.0, "r": 34},
            {"n": "正门", "x": GATE_E[0], "z": GATE_E[1], "r": 20},
            {"n": "北门", "x": GATE_N[0], "z": -GATE_N[1], "r": 14},
        ]
    ),
    "map": {"x0": -176, "x1": 176, "z0": -190, "z1": 190},''',
'''    "zones": (
        [{"n": b["name"], "x": b["x"], "z": b["z"],
          "r": round(max(b["w"], b["d"]) / 2 + 9, 1)} for b in BUILDINGS]
        + [
            {"n": "运动场", "x": round(TX, 1), "z": round(-TY, 1), "r": 62},
            {"n": "室外球场", "x": 130.0, "z": -12.0, "r": 30},
            {"n": "景观池", "x": round(LKX, 1), "z": round(-LKY, 1), "r": 16},
            {"n": "校前广场", "x": -43.0, "z": 100.0, "r": 32},
            {"n": "正门", "x": -43.0, "z": 128.0, "r": 22},
            {"n": "北门", "x": 245.0, "z": -16.0, "r": 16},
        ]
    ),
    "map": {"x0": -250, "x1": 250, "z0": -205, "z1": 134},''')

# 记录 TX/TY/LKX/LKY 供 META 使用
s = s.replace('''    BUILDINGS.clear()
    BUILDINGS.extend(LY.meta_buildings())''',
'''    BUILDINGS.clear()
    BUILDINGS.extend(LY.meta_buildings())
    globals().update(TX=tx, TY=tz, LKX=wx, LKY=wz)''')

s = s.replace('glb = os.path.join(OUT, "campus_v3.glb")', 'glb = os.path.join(OUT, "campus_v4.glb")')
s = s.replace('os.path.join(OUT, "campus_v3_meta.json")', 'os.path.join(OUT, "campus_v4_meta.json")')

# 去掉旧的旋转段（保留函数定义但不调用）
# ---- 城景与绿化适配新场地
s = s.replace('o.append(box("cc_rW", 15.0, 900, 0.06, -152, 0, 0.03, M[\'road\']))',
              'o.append(box("cc_rW", 15.0, 900, 0.06, -272, 0, 0.03, M[\'road\']))')
s = s.replace('o.append(box("cc_rE", 15.0, 900, 0.06, 152, 0, 0.03, M[\'road\']))',
              'o.append(box("cc_rE", 15.0, 900, 0.06, 272, 0, 0.03, M[\'road\']))')
s = s.replace("0.02, -152, py + 4.5", "0.02, -272, py + 4.5")
s = s.replace("0.02, 152, py + 4.5", "0.02, 272, py + 4.5")
s = s.replace("px = random.uniform(-114, 114)", "px = random.uniform(-238, 238)")
s = s.replace("py = random.uniform(-158, 150)", "py = random.uniform(-193, 193)")
s = s.replace("if len(cand) >= 210:", "if len(cand) >= 420:")
s = s.replace("for _ in range(1400):", "for _ in range(3200):")

# 4) 加入 court_one 定义
a, b = cut(s, 'build_all')
s = s[:a] + COURT1 + s[a:]

open(DST, 'w', encoding='utf-8').write(s)
print('written', DST, len(s.splitlines()), 'lines')
