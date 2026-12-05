# -*- coding: utf-8 -*-
"""
南昌市外国语学校 九龙湖校区（高中部）· 第二代参数化重建
Blender 4.5 无头运行： blender -b --python build_v2.py

与第一代的区别
  · 建筑不再逐栋手工堆 box，改为「体量 + 统一立面系统」生成
  · 窗带、勒脚、腰线、女儿墙、挑檐全部由同一套参数推导，杜绝穿模
  · 依据 2026-11 抖音探校原片（空中探校 / 极速版探校）核对外观：
      校门 = 白色门楼 + 左侧灰石门房 + 右侧石墙 + 东端钟楼
      广场 = 两个圆形绿岛（WELCOME / WY 绿篱字）+ 校训墙
      中轴 = 三层行政楼（大台阶 + 门廊，图书馆在二层）
      教学 = 白墙 + 亮蓝坡顶 + 屋面光伏 + 连廊 + 圆形庭院
      体育馆 = 大跨平屋面（银灰压型板）
      操场 = 东北角 400 米红色跑道 + 深绿草坪 + 北侧看台

坐标：Blender Z-up，X 东、Y 北，单位米。导出 glTF(+Y up) 后 z = -y。
"""
import bpy
import math
import os
import random
import json

random.seed(20261128)
OUT = r"F:/lobster/2026-11-21-23-56-26/campus"
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'


# ============================================================ 材质
def mat(name, rgb, rough=0.85, metal=0.0, alpha=1.0, emit=None, es=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.blend_method = 'BLEND'
        except Exception:
            pass
    if emit is not None:
        for k in ("Emission Color", "Emission"):
            if k in b.inputs:
                b.inputs[k].default_value = (*emit, 1.0)
                break
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = es
    return m


M = {
    'wall':     mat('wall',     (0.930, 0.925, 0.900), 0.90),
    'wall2':    mat('wall2',    (0.865, 0.860, 0.838), 0.90),
    'wall3':    mat('wall3',    (0.780, 0.778, 0.760), 0.92),
    'frame':    mat('frame',    (0.968, 0.968, 0.955), 0.70),
    'frameDk':  mat('frameDk',  (0.190, 0.210, 0.230), 0.58, 0.25),
    'glass':    mat('glass',    (0.070, 0.120, 0.160), 0.08, 0.65),
    'glassLt':  mat('glassLt',  (0.480, 0.610, 0.680), 0.06, 0.45),
    'blueRoof': mat('blueRoof', (0.115, 0.330, 0.620), 0.44, 0.30),
    'roof':     mat('roof',     (0.105, 0.135, 0.175), 0.55, 0.20),
    'roofLt':   mat('roofLt',   (0.700, 0.715, 0.720), 0.52, 0.18),
    'metalRoof': mat('metalRoof', (0.615, 0.640, 0.665), 0.38, 0.55),
    'solar':    mat('solar',    (0.020, 0.040, 0.090), 0.26, 0.35),
    'stone':    mat('stone',    (0.600, 0.600, 0.585), 0.92),
    'stoneLt':  mat('stoneLt',  (0.760, 0.752, 0.730), 0.94),
    'pave':     mat('pave',     (0.740, 0.730, 0.705), 0.95),
    'paveDk':   mat('paveDk',   (0.520, 0.515, 0.500), 0.95),
    'road':     mat('road',     (0.215, 0.220, 0.225), 0.92),
    'grass':    mat('grass',    (0.255, 0.395, 0.175), 0.96),
    'grassDk':  mat('grassDk',  (0.185, 0.310, 0.135), 0.96),
    'hedge':    mat('hedge',    (0.145, 0.290, 0.120), 0.94),
    'track':    mat('track',    (0.640, 0.185, 0.150), 0.90),
    'turf':     mat('turf',     (0.075, 0.300, 0.135), 0.94),
    'courtB':   mat('courtB',   (0.110, 0.400, 0.470), 0.88),
    'courtR':   mat('courtR',   (0.700, 0.270, 0.265), 0.88),
    'water':    mat('water',    (0.170, 0.310, 0.265), 0.10, 0.10, 0.86),
    'steel':    mat('steel',    (0.560, 0.585, 0.610), 0.40, 0.80),
    'steelDk':  mat('steelDk',  (0.330, 0.350, 0.370), 0.44, 0.75),
    'trunk':    mat('trunk',    (0.230, 0.170, 0.115), 0.94),
    'leaf':     mat('leaf',     (0.155, 0.330, 0.140), 0.92),
    'leaf2':    mat('leaf2',    (0.205, 0.390, 0.160), 0.92),
    'white':    mat('white',    (0.960, 0.955, 0.940), 0.72),
    'plaque':   mat('plaque',   (0.180, 0.180, 0.175), 0.55, 0.15),
    'gold':     mat('gold',     (0.720, 0.560, 0.250), 0.35, 0.85),
    'red':      mat('red',      (0.560, 0.090, 0.090), 0.80),
    'lampGlow': mat('lampGlow', (1.000, 0.930, 0.760), 0.20, 0.0, 1.0, (1.0, 0.90, 0.68), 3.0),
    'dark':     mat('dark',     (0.120, 0.130, 0.140), 0.80),
}

FONT_CN = None
for _f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc",
           "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc"):
    try:
        FONT_CN = bpy.data.fonts.load(_f)
        print("font:", _f)
        break
    except Exception:
        pass


# ============================================================ 基础几何
ALL = []


def _link(mesh, name, m):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    if m:
        mesh.materials.append(m)
    ALL.append(ob)
    return ob


def box(name, sx, sy, sz, x, y, z, m, rz=0.0, rx=0.0, ry=0.0):
    """带米制 UV 的长方体"""
    mesh = bpy.data.meshes.new(name)
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    verts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uvl = mesh.uv_layers.new(name="UVMap")
    dims = [(sx, sy), (sx, sy), (sx, sz), (sy, sz), (sx, sz), (sy, sz)]
    for fi, (fw, fh) in enumerate(dims):
        for c in range(4):
            uvl.data[fi * 4 + c].uv = ([0, 1, 1, 0][c] * fw, [0, 0, 1, 1][c] * fh)
    ob = _link(mesh, name, m)
    ob.location = (x, y, z)
    ob.rotation_euler = (rx, ry, rz)
    return ob


def cyl(name, r, h, x, y, z, m, seg=14, r2=None):
    mesh = bpy.data.meshes.new(name)
    r2 = r if r2 is None else r2
    verts, faces = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.append((math.cos(a) * r, math.sin(a) * r, 0))
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.append((math.cos(a) * r2, math.sin(a) * r2, h))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((i, j, seg + j, seg + i))
    faces.append(tuple(range(seg - 1, -1, -1)))
    faces.append(tuple(range(seg, seg * 2)))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = _link(mesh, name, m)
    ob.location = (x, y, z)
    return ob


def sphere(name, r, x, y, z, m, sx=1.0, sy=1.0, sz=1.0, seg=10, ring=7):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring,
                                        radius=r, location=(x, y, z))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, sz)
    ob.data.materials.append(m)
    ALL.append(ob)
    return ob


def prism(name, pts, z0, z1, x, y, m):
    """任意平面多边形拉伸（pts 为本地坐标）"""
    n = len(pts)
    verts = [(px, py, z0) for px, py in pts] + [(px, py, z1) for px, py in pts]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = _link(mesh, name, m)
    ob.location = (x, y, 0)
    return ob


def gable_mesh(name, w, d, h, x, y, z, m, over=0.75, along='x'):
    """双坡屋顶：along='x' 屋脊沿 x 向；沿 y 向自动转 90 度"""
    if along == 'x':
        W, D = w / 2 + over, d / 2 + over
        verts = [(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0),
                 (-W, 0, h), (W, 0, h)]
    else:
        W, D = w / 2 + over, d / 2 + over
        verts = [(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0),
                 (0, -D, h), (0, D, h)]
    if along == 'x':
        faces = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    else:
        faces = [(0, 3, 5, 4), (1, 4, 5, 2), (0, 1, 4), (3, 5, 2), (0, 3, 2, 1)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = _link(mesh, name, m)
    ob.location = (x, y, z)
    return ob


def text3d(name, body, size, x, y, z, m, rz=0.0, rx=0.0):
    cu = bpy.data.curves.new(name, type='FONT')
    cu.body = body
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.extrude = 0.05
    if FONT_CN:
        cu.font = FONT_CN
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    ob.location = (x, y, z)
    ob.rotation_euler = (rx, 0.0, rz)
    cu.materials.append(m)
    try:
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.convert(target='MESH')
        ob = bpy.context.active_object
        ob.name = name
        ALL.append(ob)
    except Exception as e:
        print("text convert fail", e)
    return ob


def label(nm, txt, size, x, y, z, m, face='S'):
    rz = {'S': 0.0, 'N': math.pi, 'E': math.pi / 2, 'W': -math.pi / 2}[face]
    return text3d(nm, txt, size, x, y, z, m, rz=rz, rx=math.pi / 2)


def join(objs, name):
    objs = [o for o in objs if o and o.name in bpy.data.objects]
    if not objs:
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    try:
        if len(objs) > 1:
            bpy.ops.object.join()
        ob = bpy.context.active_object
        ob.name = name
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        return ob
    except Exception as e:
        print("join fail", name, e)
        return objs[0]


# ============================================================ 统一立面系统
SIDES = {
    'S': (0.0, -1.0),
    'N': (0.0, 1.0),
    'E': (1.0, 0.0),
    'W': (-1.0, 0.0),
}


def face_geo(x, y, w, d, side):
    """返回 (面中心 x, 面中心 y, 沿面长度, 法线 nx, ny, 是否东西向)"""
    nx, ny = SIDES[side]
    if side in ('S', 'N'):
        return x, y + ny * d / 2, w, nx, ny, False
    return x + nx * w / 2, y, d, nx, ny, True


def band(objs, nm, x, y, w, d, side, z, length, height=1.75,
         sill=True, head=True, mullion=3.3, glass=None, inset=0.10):
    """单层横向窗带：玻璃内凹 + 上下框 + 竖梃，绝不与墙体共面"""
    cx, cy, L, nx, ny, horiz = face_geo(x, y, w, d, side)
    glass = glass or M['glass']
    out = 0.05
    gx, gy = cx + nx * (out - inset), cy + ny * (out - inset)
    if horiz:
        objs.append(box(f"{nm}_{side}gl{z:.0f}", L * 0.94, 0.06, height, gx, gy, z, glass))
        if sill:
            objs.append(box(f"{nm}_{side}si{z:.0f}", L * 0.96, 0.30, 0.12,
                            cx + nx * out, cy + ny * out, z - height / 2 - 0.06, M['frame']))
        if head:
            objs.append(box(f"{nm}_{side}hd{z:.0f}", L * 0.96, 0.26, 0.14,
                            cx + nx * out, cy + ny * out, z + height / 2 + 0.07, M['frame']))
        n = max(1, int(L / mullion))
        for i in range(n + 1):
            tx = cx - L * 0.47 + L * 0.94 * i / n
            objs.append(box(f"{nm}_{side}mu{z:.0f}_{i}", 0.09, 0.16, height,
                            tx, cy + ny * (out + 0.02), z, M['frame']))
    else:
        objs.append(box(f"{nm}_{side}gl{z:.0f}", 0.06, L * 0.94, height, gx, gy, z, glass))
        if sill:
            objs.append(box(f"{nm}_{side}si{z:.0f}", 0.30, L * 0.96, 0.12,
                            cx + nx * out, cy + ny * out, z - height / 2 - 0.06, M['frame']))
        if head:
            objs.append(box(f"{nm}_{side}hd{z:.0f}", 0.26, L * 0.96, 0.14,
                            cx + nx * out, cy + ny * out, z + height / 2 + 0.07, M['frame']))
        n = max(1, int(L / mullion))
        for i in range(n + 1):
            ty = cy - L * 0.47 + L * 0.94 * i / n
            objs.append(box(f"{nm}_{side}mu{z:.0f}_{i}", 0.16, 0.09, height,
                            cx + nx * (out + 0.02), ty, z, M['frame']))


def plinth(objs, nm, x, y, w, d, h=0.85, m=None):
    """勒脚：比主体外扩 0.06，高度统一"""
    objs.append(box(f"{nm}_plinth", w + 0.12, d + 0.12, h, x, y, h / 2, m or M['wall3']))


def parapet(objs, nm, x, y, w, d, z, h=1.05, cap=True, m=None):
    """女儿墙：四面独立板，转角不重叠"""
    t = 0.22
    m = m or M['frame']
    objs.append(box(f"{nm}_ppS", w, t, h, x, y - d / 2 + t / 2, z + h / 2, m))
    objs.append(box(f"{nm}_ppN", w, t, h, x, y + d / 2 - t / 2, z + h / 2, m))
    objs.append(box(f"{nm}_ppW", t, d - 2 * t, h, x - w / 2 + t / 2, y, z + h / 2, m))
    objs.append(box(f"{nm}_ppE", t, d - 2 * t, h, x + w / 2 - t / 2, y, z + h / 2, m))
    if cap:
        objs.append(box(f"{nm}_ppc", w + 0.10, d + 0.10, 0.09, x, y, z + h + 0.045, M['wall3']))


def solar_array(objs, nm, x, y, w, d, z, along='x', rows=3, pitch=2.2):
    """屋面光伏阵列：按屋面坡向铺贴，略高于瓦面 0.10"""
    if along == 'x':
        for r in range(rows):
            yy = y - d * 0.30 + d * 0.30 * r
            objs.append(box(f"{nm}_pv{r}", w * 0.74, 1.55, 0.09, x, yy, z, M['solar']))
    else:
        for r in range(rows):
            xx = x - w * 0.30 + w * 0.30 * r
            objs.append(box(f"{nm}_pv{r}", 1.55, d * 0.74, 0.09, xx, y, z, M['solar']))


def ac_units(objs, nm, x, y, w, d, side, floors, fh, every=2):
    """空调机位：只放在指定立面，避开窗带正中没有关系——外挑 0.35 不穿墙"""
    cx, cy, L, nx, ny, horiz = face_geo(x, y, w, d, side)
    n = max(1, int(L / 3.4))
    for f in range(floors):
        if f % every:
            continue
        for i in range(n):
            if (i + f) % 3:
                continue
            t = -L / 2 + L * (i + 0.5) / n
            z = f * fh + fh * 0.30
            if horiz:
                objs.append(box(f"{nm}_ac{f}_{i}", 0.92, 0.40, 0.62,
                                cx + t, cy + ny * 0.18, z, M['steelDk']))
            else:
                objs.append(box(f"{nm}_ac{f}_{i}", 0.40, 0.92, 0.62,
                                cx + nx * 0.18, cy + t, z, M['steelDk']))


def downpipes(objs, nm, x, y, w, d, h):
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(cyl(f"{nm}_dp{sx}{sy}", 0.09, h, x + sx * (w / 2 - 0.35),
                            y + sy * (d / 2 - 0.35), 0, M['frameDk'], 8))


# ============================================================ 建筑原型
BUILDINGS = []


def teaching(nm, bid, w, d, floors, x, y, fh=4.20, name_cn='', entry='S',
             roof=True, pv=True, gallery_side=None):
    """教学楼：白墙 + 连续横向窗带 + 亮蓝坡顶 + 屋面光伏"""
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    plinth(objs, nm, x, y, w, d, 0.90)
    # 层间腰线（只到墙外 0.10，不与窗框打架）
    for f in range(1, floors):
        objs.append(box(f"{nm}_bf{f}", w + 0.20, d + 0.20, 0.22, x, y, f * fh, M['frame']))
    for side in ('S', 'N', 'E', 'W'):
        for f in range(floors):
            if gallery_side == side:
                continue
            band(objs, nm, x, y, w, d, side, f * fh + fh * 0.56, 0, height=1.80)
    if gallery_side:
        gallery(objs, nm, x, y, w, d, gallery_side, floors, fh)
    ac_units(objs, nm, x, y, w, d, 'N' if entry == 'S' else 'S', floors, fh)
    downpipes(objs, nm, x, y, w, d, h)
    objs.append(box(nm + "_cornice", w + 0.46, d + 0.46, 0.30, x, y, h, M['frame']))
    if roof:
        rh = min(5.2, d * 0.30)
        objs.append(gable_mesh(nm + "_roof", w, d, rh, x, y, h + 0.15, M['blueRoof'], 0.80))
        if pv:
            solar_array(objs, nm, x, y, w, d, h + rh * 0.42, 'x', 3)
        objs.append(box(nm + "_ridge", w + 1.5, 0.42, 0.26, x, y, h + rh + 0.18, M['frame']))
        # 山墙填充，避免坡顶与墙身之间露空
        for sx in (-1, 1):
            objs.append(tri_wall(f"{nm}_gw{sx}", x + sx * (w / 2 - 0.14), y, d, rh,
                                 h + 0.16, 0.30, M['wall']))
    else:
        objs.append(box(nm + "_roof", w + 0.4, d + 0.4, 0.35, x, y, h + 0.17, M['roofLt']))
        parapet(objs, nm, x, y, w + 0.4, d + 0.4, h + 0.35, 1.0)
    # 入口门斗（凸出 2.2m，与墙体搭接 0.2）
    s = -1 if entry == 'S' else 1
    objs.append(box(f"{nm}_porch", min(w * 0.42, 14), 2.4, 3.4,
                    x, y + s * (d / 2 + 1.0), 1.7, M['wall2']))
    objs.append(box(f"{nm}_porchR", min(w * 0.42, 14) + 0.5, 2.9, 0.28,
                    x, y + s * (d / 2 + 1.1), 3.5, M['frame']))
    objs.append(box(f"{nm}_porchG", min(w * 0.42, 12), 0.12, 2.7,
                    x, y + s * (d / 2 + 2.16), 1.45, M['glassLt']))
    if name_cn:
        objs.append(box(f"{nm}_plq", min(w * 0.30, 7.5), 0.12, 1.05,
                        x, y + s * (d / 2 + 2.30), 4.25, M['plaque']))
        objs.append(label(f"{nm}_plqt", name_cn, 0.72,
                          x, y + s * (d / 2 + 2.38), 4.25, M['gold'],
                          'S' if entry == 'S' else 'N'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, z=-y, w=w, d=d,
                          h=h + (5.2 if roof else 1.4), floors=floors, kind='teaching'))
    return ob


def gallery(objs, nm, x, y, w, d, side, floors, fh, depth=2.0):
    """外廊：楼板 + 栏杆 + 立柱，全部落在墙外，不与窗带相交"""
    nx, ny = SIDES[side]
    horiz = side in ('S', 'N')
    span = w if horiz else d
    n = max(2, int(span / 4.2))
    for f in range(floors):
        z = f * fh
        if horiz:
            cx, cy = x, y + ny * (d / 2 + depth / 2)
            objs.append(box(f"{nm}_gslab{f}", w, depth, 0.22, cx, cy, z + 0.11, M['frame']))
            objs.append(box(f"{nm}_grail{f}", w, 0.08, 1.05,
                            x, y + ny * (d / 2 + depth - 0.06), z + 0.62, M['frameDk']))
            for i in range(n + 1):
                t = -span / 2 + 0.7 + (span - 1.4) * i / n
                objs.append(box(f"{nm}_gcol{f}_{i}", 0.40, 0.40, fh,
                                x + t, y + ny * (d / 2 + depth - 0.28), z + fh / 2, M['frame']))
        else:
            cx, cy = x + nx * (w / 2 + depth / 2), y
            objs.append(box(f"{nm}_gslab{f}", depth, d, 0.22, cx, cy, z + 0.11, M['frame']))
            objs.append(box(f"{nm}_grail{f}", 0.08, d, 1.05,
                            x + nx * (w / 2 + depth - 0.06), y, z + 0.62, M['frameDk']))
            for i in range(n + 1):
                t = -span / 2 + 0.7 + (span - 1.4) * i / n
                objs.append(box(f"{nm}_gcol{f}_{i}", 0.40, 0.40, fh,
                                x + nx * (w / 2 + depth - 0.28), y + t, z + fh / 2, M['frame']))


def admin(nm, bid, w, d, floors, x, y, fh=4.6, name_cn='行政楼'):
    """中轴行政楼：三层、平顶、中央大台阶 + 四柱门廊，图书馆在二层"""
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    plinth(objs, nm, x, y, w, d, 1.05, M['stoneLt'])
    for f in range(1, floors):
        objs.append(box(f"{nm}_bf{f}", w + 0.24, d + 0.24, 0.26, x, y, f * fh, M['frame']))
    # 正立面：底层入口 + 二三层通高玻璃
    for f in range(floors):
        band(objs, nm, x, y, w, d, 'N', f * fh + fh * 0.58, 0, height=2.0)
        band(objs, nm, x, y, w, d, 'E', f * fh + fh * 0.58, 0, height=2.0)
        band(objs, nm, x, y, w, d, 'W', f * fh + fh * 0.58, 0, height=2.0)
    for f in range(1, floors):
        band(objs, nm, x, y, w, d, 'S', f * fh + fh * 0.58, 0, height=2.0)
    # 台阶（南向，逐级后退不影响主体）
    steps = 8
    for i in range(steps):
        objs.append(box(f"{nm}_st{i}", 24 - i * 0.0, 0.62, 0.20,
                        x, y - d / 2 - 0.31 - i * 0.62, 0.10 + i * 0.20, M['stoneLt']))
    # 门廊：4 根方柱 + 檐口
    for i in range(4):
        px = x - 9.0 + 6.0 * i
        objs.append(cyl(f"{nm}_col{i}", 0.55, 8.4, px, y - d / 2 - 3.4, 1.6, M['frame'], 12))
    objs.append(box(nm + "_portico", 24, 6.2, 0.55, x, y - d / 2 - 3.2, 10.0, M['frame']))
    objs.append(box(nm + "_phdr", 23, 5.6, 1.6, x, y - d / 2 - 3.2, 11.1, M['wall2']))
    objs.append(box(nm + "_pglass", 21, 0.14, 7.4, x, y - d / 2 - 0.30, 5.2, M['glassLt']))
    for i in range(1, 4):
        objs.append(box(f"{nm}_pmu{i}", 0.16, 0.22, 7.4, x - 10.5 + 7.0 * i,
                        y - d / 2 - 0.34, 5.2, M['frame']))
    # 平屋面 + 女儿墙 + 屋顶设备
    objs.append(box(nm + "_roof", w + 0.5, d + 0.5, 0.40, x, y, h + 0.20, M['roofLt']))
    parapet(objs, nm, x, y, w + 0.5, d + 0.5, h + 0.40, 1.15)
    for i in range(2):
        objs.append(box(f"{nm}_ahu{i}", 4.2, 2.6, 1.5, x - 8 + i * 9, y + 2.0, h + 1.2, M['steel']))
    downpipes(objs, nm, x, y, w, d, h)
    objs.append(box(nm + "_name", 12.5, 0.16, 1.5, x, y - d / 2 - 6.4, 11.6, M['plaque']))
    objs.append(label(nm + "_namet", name_cn, 1.15, x, y - d / 2 - 6.5, 11.6, M['gold'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + 1.6, floors=floors, kind='admin'))
    return ob


def dorm(nm, bid, w, d, floors, x, y, fh=3.15, name_cn='宿舍楼'):
    """宿舍：7 层、外挂阳台、每间独立窗，平屋顶 + 女儿墙"""
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    plinth(objs, nm, x, y, w, d, 0.80)
    # 长边（东西两面）每层开间 3.5m：窗 + 阳台交替
    for side in ('W', 'E'):
        nx, ny = SIDES[side]
        L = d
        n = max(2, int(L / 3.5))
        for f in range(floors):
            z = f * fh + fh * 0.55
            for i in range(n):
                t = -L / 2 + L * (i + 0.5) / n
                gx = x + nx * (w / 2 + 0.05)
                gy = y + t
                objs.append(box(f"{nm}_{side}w{f}_{i}", 0.10, 1.55, 1.55, gx, gy, z, M['glass']))
                objs.append(box(f"{nm}_{side}f{f}_{i}", 0.12, 1.90, 1.85, gx - nx * 0.03, gy, z, M['frame']))
            # 每层一条通长阳台板（只在偶数层，避免过密）
            if f % 2 == 1:
                objs.append(box(f"{nm}_{side}ba{f}", 0.95, d * 0.94, 0.14,
                                x + nx * (w / 2 + 0.50), y, f * fh + 0.08, M['frame']))
                objs.append(box(f"{nm}_{side}br{f}", 0.08, d * 0.94, 0.92,
                                x + nx * (w / 2 + 0.96), y, f * fh + 0.62, M['frameDk']))
    for side in ('S', 'N'):
        for f in range(floors):
            band(objs, nm, x, y, w, d, side, f * fh + fh * 0.58, 0, height=1.5)
    # 楼梯间凸出体量
    objs.append(box(nm + "_stair", 4.0, 1.2, h + 2.4, x, y + d / 2 + 0.55, (h + 2.4) / 2, M['wall2']))
    objs.append(box(nm + "_roof", w + 0.4, d + 0.4, 0.35, x, y, h + 0.17, M['roofLt']))
    parapet(objs, nm, x, y, w + 0.4, d + 0.4, h + 0.35, 1.0)
    # 屋顶水箱 + 太阳能热水器
    for i in range(2):
        objs.append(cyl(f"{nm}_tank{i}", 1.5, 2.2, x - 2.0 + i * 5.0, y - d * 0.2, h + 0.35, M['steel'], 12))
        objs.append(box(f"{nm}_sw{i}", 2.4, 1.6, 0.10, x - 2.0 + i * 5.0, y + d * 0.22, h + 1.35, M['solar']))
    ac_units(objs, nm, x, y, w, d, 'S', floors, fh, every=1)
    downpipes(objs, nm, x, y, w, d, h)
    if name_cn:
        objs.append(box(nm + "_plq", 4.6, 0.14, 1.1, x, y + d / 2 + 1.30, 3.9, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 0.62, x, y + d / 2 + 1.38, 3.9, M['gold'], 'N'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h, floors=floors, kind='dorm'))
    return ob


def canteen(nm, bid, w, d, x, y, name_cn='食堂'):
    """食堂：两层大空间、通高玻璃、平顶女儿墙、屋顶排风"""
    objs = []
    h = 9.6
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    plinth(objs, nm, x, y, w, d, 0.85)
    for side in ('S', 'N'):
        for f in range(2):
            band(objs, nm, x, y, w, d, side, 2.4 + f * 4.5, 0, height=2.5,
                 mullion=3.1, glass=M['glassLt'])
    for side in ('E', 'W'):
        for f in range(2):
            band(objs, nm, x, y, w, d, side, 2.4 + f * 4.5, 0, height=2.0,
                 mullion=3.4, glass=M['glassLt'])
    objs.append(box(nm + "_bf", w + 0.26, d + 0.26, 0.30, x, y, 4.7, M['frame']))
    objs.append(box(nm + "_roof", w + 0.6, d + 0.6, 0.40, x, y, h + 0.20, M['roofLt']))
    parapet(objs, nm, x, y, w + 0.6, d + 0.6, h + 0.40, 1.1)
    for i in range(3):
        objs.append(cyl(f"{nm}_fan{i}", 0.62, 1.1, x - w * 0.22 + i * 7.4, y + d * 0.12, h + 0.6, M['steel'], 10))
    # 入口雨棚 + 台阶
    objs.append(box(nm + "_canopy", min(w * 0.55, 22), 4.6, 0.26, x, y - d / 2 - 2.1, 4.9, M['frame']))
    for i in range(3):
        objs.append(box(f"{nm}_st{i}", min(w * 0.55, 22), 0.60, 0.16,
                        x, y - d / 2 - 0.3 - i * 0.60, 0.08 + i * 0.16, M['stoneLt']))
    for i in range(4):
        objs.append(cyl(f"{nm}_cp{i}", 0.18, 4.7, x - 8.4 + 5.6 * i, y - d / 2 - 3.9, 0, M['steel'], 8))
    if name_cn:
        objs.append(box(nm + "_plq", 6.4, 0.14, 1.2, x, y - d / 2 - 4.55, 5.9, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 0.86, x, y - d / 2 - 4.64, 5.9, M['gold'], 'S'))
    downpipes(objs, nm, x, y, w, d, h)
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + 1.1, floors=2, kind='canteen'))
    return ob


def gym(nm, bid, w, d, x, y, name_cn='体育馆'):
    """体育馆：大跨平屋面（银灰压型板）+ 通高玻璃基座，屋面不上人"""
    objs = []
    hw = 11.0          # 墙身高度
    hr = 4.2           # 屋面起拱
    objs.append(box(nm + "_body", w, d, hw, x, y, hw / 2, M['wall2']))
    plinth(objs, nm, x, y, w, d, 1.1, M['stone'])
    # 四个立面：下部通高玻璃带 + 上部实墙
    for side in ('S', 'N', 'E', 'W'):
        nx, ny = SIDES[side]
        horiz = side in ('S', 'N')
        L = w if horiz else d
        cx, cy = (x, y + ny * d / 2) if horiz else (x + nx * w / 2, y)
        if horiz:
            objs.append(box(f"{nm}_{side}gl", L * 0.97, 0.10, 6.6, cx, cy + ny * 0.04, 4.1, M['glassLt']))
            n = max(4, int(L / 2.4))
            for i in range(n + 1):
                objs.append(box(f"{nm}_{side}mu{i}", 0.10, 0.18, 6.6,
                                cx - L * 0.485 + L * 0.97 * i / n, cy + ny * 0.09, 4.1, M['frameDk']))
            objs.append(box(f"{nm}_{side}sl", L * 0.97, 0.22, 0.26, cx, cy + ny * 0.08, 0.86, M['frameDk']))
        else:
            objs.append(box(f"{nm}_{side}gl", 0.10, L * 0.97, 6.6, cx + nx * 0.04, cy, 4.1, M['glassLt']))
            n = max(4, int(L / 2.4))
            for i in range(n + 1):
                objs.append(box(f"{nm}_{side}mu{i}", 0.18, 0.10, 6.6,
                                cx + nx * 0.09, cy - L * 0.485 + L * 0.97 * i / n, 4.1, M['frameDk']))
        # 上部实墙压边
        if horiz:
            objs.append(box(f"{nm}_{side}up", L, 0.24, hw - 7.4, cx, cy + ny * 0.02, 7.4 + (hw - 7.4) / 2, M['wall3']))
        else:
            objs.append(box(f"{nm}_{side}up", 0.24, L, hw - 7.4, cx + nx * 0.02, cy, 7.4 + (hw - 7.4) / 2, M['wall3']))
    # 屋面：四坡微拱（用两个方向的坡面近似，交接处留 0.2 搭接）
    objs.append(box(nm + "_roofbase", w + 1.2, d + 1.2, 0.40, x, y, hw + 0.20, M['metalRoof']))
    objs.append(gable_mesh(nm + "_rf1", w, d, hr, x, y, hw + 0.40, M['metalRoof'], 0.60, 'x'))
    objs.append(box(nm + "_ridge", w + 0.4, 1.5, 0.22, x, y, hw + hr + 0.42, M['steel']))
    # 屋面压型板分缝
    for i in range(7):
        objs.append(box(f"{nm}_seam{i}", w * 0.96, 0.10, 0.06,
                        x, y - d * 0.42 + d * 0.84 * i / 6, hw + 0.42, M['steelDk']))
    # 屋顶空调机组
    for i in range(3):
        objs.append(box(f"{nm}_rtu{i}", 5.0, 3.0, 1.7, x - 14 + i * 14, y + d * 0.18, hw + 1.6, M['steel']))
    downpipes(objs, nm, x, y, w, d, hw)
    if name_cn:
        objs.append(box(nm + "_plq", 7.2, 0.16, 1.5, x, y - d / 2 - 3.2, 8.0, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 1.0, x, y - d / 2 - 3.3, 8.0, M['gold'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=hw + hr, floors=2, kind='gym'))
    return ob


def hall(nm, bid, w, d, x, y, name_cn='光启大礼堂'):
    """大礼堂：白墙 + 大面积横向玻璃 + 深灰坡顶 + 人口台阶与红色标语柱"""
    objs = []
    h = 14.5
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    plinth(objs, nm, x, y, w, d, 1.2, M['stoneLt'])
    for side in ('S', 'N'):
        nx, ny = SIDES[side]
        cx, cy = x, y + ny * d / 2
        # 二层通长玻璃（4.2~12.6）
        objs.append(box(f"{nm}_{side}gl", w * 0.90, 0.10, 8.2, cx, cy + ny * 0.04, 8.4, M['glassLt']))
        n = max(4, int(w * 0.9 / 2.6))
        for i in range(n + 1):
            objs.append(box(f"{nm}_{side}mu{i}", 0.12, 0.20, 8.2,
                            cx - w * 0.45 + w * 0.90 * i / n, cy + ny * 0.09, 8.4, M['frame']))
        for i in range(n):
            objs.append(box(f"{nm}_{side}tr{i}", w * 0.90 / n * 0.96, 0.22, 0.16,
                            cx - w * 0.45 + w * 0.90 * (i + 0.5) / n, cy + ny * 0.08, 8.4, M['frame']))
        # 一层门厅玻璃
        objs.append(box(f"{nm}_{side}gl1", w * 0.44, 0.10, 3.6, cx, cy + ny * 0.04, 1.95, M['glassLt']))
        for i in range(4):
            objs.append(box(f"{nm}_{side}m1{i}", 0.14, 0.20, 3.6,
                            cx - w * 0.21 + w * 0.14 * i, cy + ny * 0.09, 1.95, M['frame']))
    for side in ('E', 'W'):
        for f in range(3):
            band(objs, nm, x, y, w, d, side, 2.6 + f * 4.2, 0, height=2.2, mullion=3.6)
    # 深灰坡顶
    rh = 5.0
    objs.append(box(nm + "_cornice", w + 0.8, d + 0.8, 0.36, x, y, h + 0.18, M['frame']))
    objs.append(gable_mesh(nm + "_roof", w, d, rh, x, y, h + 0.36, M['roof'], 1.05))
    objs.append(box(nm + "_ridge", w + 2.0, 0.55, 0.30, x, y, h + rh + 0.50, M['roofLt']))
    for sx in (-1, 1):
        objs.append(tri_wall(f"{nm}_gw{sx}", x + sx * (w / 2 - 0.16), y, d, rh,
                             h + 0.38, 0.32, M['wall']))
    # 人口台阶 + 雨棚 + 红柱
    for i in range(4):
        objs.append(box(f"{nm}_st{i}", 18, 0.58, 0.18, x, y - d / 2 - 0.29 - i * 0.58, 0.09 + i * 0.18, M['stoneLt']))
    objs.append(box(nm + "_canopy", 20, 4.4, 0.30, x, y - d / 2 - 2.2, 4.02, M['frame']))
    for i in range(2):
        objs.append(box(f"{nm}_rp{i}", 0.55, 0.55, 8.4, x - 8.2 + 16.4 * i, y - d / 2 - 3.9, 4.2, M['red']))
    if name_cn:
        objs.append(box(nm + "_plq", 9.0, 0.16, 1.5, x, y - d / 2 - 5.6, 4.9, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 1.05, x, y - d / 2 - 5.7, 4.9, M['gold'], 'S'))
    downpipes(objs, nm, x, y, w, d, h)
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + rh, floors=3, kind='hall'))
    return ob


def lab(nm, bid, w, d, floors, x, y, fh=4.4, name_cn='实验楼'):
    """实验楼：平屋顶 + 设备平台 + 排风管，立面为规则窗阵"""
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    plinth(objs, nm, x, y, w, d, 0.90)
    for f in range(1, floors):
        objs.append(box(f"{nm}_bf{f}", w + 0.22, d + 0.22, 0.24, x, y, f * fh, M['frame']))
    for side in ('S', 'N', 'E', 'W'):
        for f in range(floors):
            band(objs, nm, x, y, w, d, side, f * fh + fh * 0.58, 0, height=1.85)
    ac_units(objs, nm, x, y, w, d, 'E', floors, fh)
    downpipes(objs, nm, x, y, w, d, h)
    objs.append(box(nm + "_roof", w + 0.5, d + 0.5, 0.40, x, y, h + 0.20, M['roofLt']))
    parapet(objs, nm, x, y, w + 0.5, d + 0.5, h + 0.40, 1.15)
    for i in range(3):
        objs.append(box(f"{nm}_ahu{i}", 3.4, 2.2, 1.6, x - w * 0.26 + i * 6.4, y + d * 0.10, h + 1.2, M['steel']))
        objs.append(cyl(f"{nm}_vt{i}", 0.38, 1.8, x - w * 0.26 + i * 6.4 + 1.1, y - d * 0.22, h + 0.4, M['steelDk'], 8))
    # 入口雨棚
    objs.append(box(nm + "_canopy", min(w * 0.45, 16), 3.2, 0.24, x, y - d / 2 - 1.5, 4.1, M['frame']))
    if name_cn:
        objs.append(box(nm + "_plq", 6.0, 0.14, 1.15, x, y - d / 2 - 3.2, 4.6, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 0.82, x, y - d / 2 - 3.3, 4.6, M['gold'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + 1.4, floors=floors, kind='lab'))
    return ob


# ============================================================ 山墙 / 椭圆环
def tri_wall(name, x, y, span, rh, z0, thick, m):
    """沿 y 展开的三角形山墙（法线朝 ±x）"""
    hx = thick / 2
    verts = [(-hx, -span / 2, 0), (-hx, span / 2, 0), (-hx, 0, rh),
             (hx, -span / 2, 0), (hx, span / 2, 0), (hx, 0, rh)]
    faces = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = _link(mesh, name, m)
    ob.location = (x, y, z0)
    return ob


def ellipse_disc(name, cx, cy, a, b, z0, z1, m, seg=64):
    """椭圆盘（用多边形拉伸，避免对象缩放污染 join）"""
    pts = [(cx + math.cos(2 * math.pi * i / seg) * a,
            cy + math.sin(2 * math.pi * i / seg) * b) for i in range(seg)]
    return prism(name, pts, z0, z1, 0, 0, m)


def ring_from_pts(name, outer, inner, z0, z1, m):
    """任意闭合多边形环带（外圈/内圈点数必须一致）"""
    n = len(outer)
    verts = [(px, py, z0) for px, py in outer] + \
            [(px, py, z0) for px, py in inner] + \
            [(px, py, z1) for px, py in outer] + \
            [(px, py, z1) for px, py in inner]
    faces = []
    O0, I0, O1, I1 = 0, n, 2 * n, 3 * n
    for i in range(n):
        j = (i + 1) % n
        faces.append((O1 + i, O1 + j, I1 + j, I1 + i))
        faces.append((O0 + j, O0 + i, I0 + i, I0 + j))
        faces.append((O0 + i, O0 + j, O1 + j, O1 + i))
        faces.append((I0 + j, I0 + i, I1 + i, I1 + j))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return _link(mesh, name, m)


def capsule_path(cx, cy, L, r, seg=28):
    """标准跑道胶囊形轮廓：两段直道 + 两个半圆"""
    pts = []
    half = L / 2.0
    for i in range(seg + 1):                      # 上直道，向东
        pts.append((cx - half + L * i / seg, cy + r))
    for i in range(1, seg):                       # 右半圆，90° → -90°
        a = math.pi / 2 - math.pi * i / seg
        pts.append((cx + half + math.cos(a) * r, cy + math.sin(a) * r))
    for i in range(seg + 1):                      # 下直道，向西
        pts.append((cx + half - L * i / seg, cy - r))
    for i in range(1, seg):                       # 左半圆，-90° → -270°
        a = -math.pi / 2 - math.pi * i / seg
        pts.append((cx - half + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def capsule_ring(name, cx, cy, L, r_in, r_out, z0, z1, m, seg=28):
    return ring_from_pts(name, capsule_path(cx, cy, L, r_out, seg),
                         capsule_path(cx, cy, L, r_in, seg), z0, z1, m)


# ============================================================ 校门
def gate(y):
    """白色门楼 + 左侧灰石门房 + 右侧石墙 + 东端钟楼（抖音实拍）"""
    o = []
    gw = 42.0          # 门楼净跨
    gh = 9.2
    # 两侧门柱
    for sx in (-1, 1):
        o.append(box(f"gt_p{sx}", 2.4, 2.0, gh, sx * (gw / 2 + 1.2), y, gh / 2, M['white']))
        o.append(box(f"gt_pb{sx}", 2.9, 2.5, 0.55, sx * (gw / 2 + 1.2), y, 0.28, M['stoneLt']))
    # 横梁（门额）
    o.append(box("gt_beam", gw + 4.8, 3.4, 2.4, 0, y, gh - 1.2, M['white']))
    o.append(box("gt_cap", gw + 5.4, 4.0, 0.30, 0, y, gh + 0.05, M['stoneLt']))
    o.append(box("gt_under", gw, 3.0, 0.22, 0, y, gh - 2.52, M['frame']))
    # 校名（金色）+ 英文
    o.append(label("gt_cn", "南昌市外国语学校", 2.15, 0, y - 1.72, gh - 0.95, M['gold'], 'S'))
    o.append(label("gt_en", "Nanchang Foreign Language School", 0.56, 0, y - 1.72, gh - 2.10, M['gold'], 'S'))
    # 左侧门房
    o.append(box("gt_house", 11.0, 8.0, 4.6, -(gw / 2 + 8.0), y - 0.6, 2.3, M['stone']))
    o.append(box("gt_hroof", 11.8, 8.8, 0.35, -(gw / 2 + 8.0), y - 0.6, 4.72, M['stoneLt']))
    o.append(box("gt_hwin", 4.6, 0.12, 1.5, -(gw / 2 + 8.0) + 1.4, y - 4.64, 2.7, M['glass']))
    o.append(box("gt_hboard", 3.0, 0.10, 2.0, -(gw / 2 + 8.0) - 2.6, y - 4.62, 2.4, M['dark']))
    # 右侧毛石墙
    o.append(box("gt_wall", 15.0, 1.1, 3.1, gw / 2 + 9.5, y - 0.2, 1.55, M['stone']))
    o.append(box("gt_wcap", 15.4, 1.35, 0.20, gw / 2 + 9.5, y - 0.2, 3.20, M['stoneLt']))
    # 东端钟楼
    tx = gw / 2 + 3.2
    o.append(box("gt_tower", 5.2, 5.2, 14.5, tx, y - 0.8, 7.25, M['white']))
    o.append(box("gt_tcap", 6.0, 6.0, 0.45, tx, y - 0.8, 14.7, M['stoneLt']))
    for sx in (-1, 1):
        for sy in (-1, 1):
            o.append(box(f"gt_tw{sx}{sy}", 0.14, 0.14, 1.1, tx + sx * 2.5, y - 0.8 + sy * 2.5, 9.6, M['frame']))
    # 钟面（四面）
    for rz, nm in ((0, 'S'), (math.pi, 'N'), (math.pi / 2, 'E'), (-math.pi / 2, 'W')):
        d = 2.65 if nm in ('S', 'N') else 2.65
        px = tx + (math.sin(rz) * d)
        py = y - 0.8 + (math.cos(rz) * d) * (-1 if nm in ('S', 'N') else 1)
        if nm == 'S':
            px, py = tx, y - 0.8 - 2.65
        elif nm == 'N':
            px, py = tx, y - 0.8 + 2.65
        elif nm == 'E':
            px, py = tx + 2.65, y - 0.8
        else:
            px, py = tx - 2.65, y - 0.8
        o.append(cyl(f"gt_dial{nm}", 1.25, 0.12, px, py, 11.9, M['stoneLt'], 20))
        o.append(cyl(f"gt_hub{nm}", 0.14, 0.16, px, py, 12.02, M['dark'], 8))
    # 伸缩门（折叠格栅）
    n = 22
    for i in range(n):
        xx = -gw / 2 + gw * (i + 0.5) / n
        o.append(box(f"gt_gr{i}", 0.10, 0.10, 1.55, xx, y + 0.6, 0.85, M['steel']))
    o.append(box("gt_grtop", gw, 0.10, 0.10, 0, y + 0.6, 1.62, M['steel']))
    o.append(box("gt_grbot", gw, 0.12, 0.12, 0, y + 0.6, 0.10, M['steel']))
    return join(o, "GATE")


# ============================================================ 入口广场
def plaza():
    o = []
    # 铺装（浅灰石材，两段，中间留绿岛位置）
    o.append(box("pz_main", 62, 112, 0.14, 0, -118, 0.07, M['pave']))
    # 中央大圆岛（WELCOME）
    o.append(cyl("pz_isA", 15.0, 0.42, 7.0, -122.0, 0.0, M['grassDk'], 48))
    o.append(cyl("pz_isA2", 8.6, 0.10, 7.0, -122.0, 0.42, M['hedge'], 44))
    o.append(cyl("pz_isA3", 4.2, 0.16, 7.0, -122.0, 0.50, M['grass'], 36))
    o.append(box("pz_stone", 1.2, 2.4, 1.5, 22.5, -120.0, 0.75, M['white']))
    o.append(label("pz_wel", "WELCOME", 3.2, 13.6, -124.0, 0.30, M['white'], 'S'))
    # 左侧小圆岛（WY）
    o.append(cyl("pz_isB", 9.0, 0.42, -25.5, -119.5, 0.0, M['grassDk'], 40))
    o.append(cyl("pz_isB2", 4.6, 0.10, -25.5, -119.5, 0.42, M['hedge'], 32))
    o.append(label("pz_wy", "WY", 4.4, -25.5, -119.5, 0.30, M['white'], 'S'))
    # 校训墙
    o.append(box("pz_tw", 13.0, 0.55, 3.3, 35.0, -101.0, 1.65, M['white']))
    o.append(box("pz_twc", 13.6, 0.90, 0.22, 35.0, -101.0, 3.42, M['stoneLt']))
    o.append(label("pz_mt", "明德敬业　正己立人", 1.05, 35.0, -101.36, 2.05, M['gold'], 'S'))
    # I ❤ NCFLS 雕塑
    o.append(box("pz_il", 13.0, 2.2, 0.55, 0, -152.0, 0.28, M['courtB']))
    o.append(label("pz_il_t", "I", 3.4, -4.6, -153.1, 1.35, M['white'], 'S'))
    o.append(sphere("pz_il_h", 1.35, -1.4, -153.1, 1.30, M['red'], 1.15, 0.55, 1.0, 12, 8))
    o.append(label("pz_il_n", "NCFLS", 2.9, 4.6, -153.1, 1.35, M['white'], 'S'))
    # 旗杆
    for i, xx in enumerate((-32.0, -28.6, -25.2)):
        o.append(cyl(f"pz_flag{i}", 0.11, 12.0, xx, -150.0, 0, M['steel'], 8))
        o.append(box(f"pz_fl{i}", 0.06, 1.9, 1.2, xx + 0.06, -150.0 - 0.95, 10.9,
                     M['red'] if i == 0 else M['white']))
    # 门前挡车球
    for i in range(5):
        o.append(sphere(f"pz_ball{i}", 0.48, -8.0 + 4.0 * i, -172.5, 0.48, M['stoneLt'], 1, 1, 1, 10, 7))
    return join(o, "PLAZA")


# ============================================================ 运动场
def track(cx, cy):
    """标准 400 米跑道：直道 84m + 弯道半径 36.5m，八道"""
    o = []
    L = 84.0
    r_in, r_out = 36.5, 46.3
    o.append(capsule_ring("tr_pad", cx, cy, L, r_out, r_out + 3.2, 0.0, 0.10, M['turf']))
    o.append(capsule_ring("tr_lane", cx, cy, L, r_in, r_out, 0.0, 0.14, M['track']))
    # 内场草坪（矩形 + 两个半圆，正好是胶囊）
    o.append(box("tr_field", L, 2 * r_in, 0.10, cx, cy, 0.06, M['turf']))
    o.append(cyl("tr_fw", r_in, 0.10, cx - L / 2, cy, 0.06, M['turf'], 44))
    o.append(cyl("tr_fe", r_in, 0.10, cx + L / 2, cy, 0.06, M['turf'], 44))
    # 分道线
    for i in range(1, 8):
        r = r_in + (r_out - r_in) * i / 8
        o.append(capsule_ring(f"tr_ln{i}", cx, cy, L, r - 0.06, r + 0.06, 0.15, 0.17, M['white']))
    # 足球场标线
    o.append(box("tr_mid", 0.12, 2 * r_in * 0.94, 0.02, cx, cy, 0.13, M['white']))
    o.append(ring_from_pts("tr_circle",
                           capsule_path(cx, cy, 0.2, 9.15, 24),
                           capsule_path(cx, cy, 0.2, 8.95, 24), 0.13, 0.15, M['white']))
    for sx in (-1, 1):
        o.append(box(f"tr_box{sx}", 0.12, 40.3, 0.02, cx + sx * (L / 2 + r_in - 16.5), cy, 0.13, M['white']))
        o.append(box(f"tr_goal{sx}", 0.12, 7.32, 0.02, cx + sx * (L / 2 + r_in - 0.3), cy, 0.13, M['white']))
    # 北侧看台（五级 + 背墙）
    for i in range(5):
        o.append(box(f"tr_stand{i}", 104, 2.2, 0.55, cx, cy + r_out + 8.0 + i * 2.2,
                     0.28 + i * 0.55, M['stoneLt']))
    o.append(box("tr_stback", 104, 0.6, 3.6, cx, cy + r_out + 8.0 + 5 * 2.2, 1.8, M['frame']))
    return join(o, "TRACK")


def courts(cx, cy):
    """4 片室外篮球场：蓝绿地面 + 白线 + 围网"""
    o = []
    cw, cd, gap = 30.0, 19.0, 3.0
    for ix in range(2):
        for iy in range(2):
            x = cx + (ix - 0.5) * (cw + gap)
            y = cy + (iy - 0.5) * (cd + gap)
            o.append(box(f"ct_s{ix}{iy}", cw, cd, 0.12, x, y, 0.06, M['courtB']))
            o.append(box(f"ct_i{ix}{iy}", cw - 4, cd - 3, 0.02, x, y, 0.13, M['courtR']))
            o.append(box(f"ct_m{ix}{iy}", 0.10, cd - 3, 0.02, x, y, 0.15, M['white']))
            o.append(cyl(f"ct_c{ix}{iy}", 2.4, 0.02, x, y, 0.15, M['white'], 24))
            for sx in (-1, 1):
                o.append(box(f"ct_b{ix}{iy}{sx}", 0.10, 4.6, 0.02, x + sx * (cw / 2 - 4.5), y, 0.15, M['white']))
    # 围网
    for i in range(10):
        o.append(cyl(f"ct_p{i}", 0.07, 4.0, cx - (cw + gap) * 0.5 - 1 + i * 3.4, cy - cd - 1.2, 0, M['steel'], 6))
    o.append(box("ct_mesh", (cw + gap) + 2, 0.06, 3.6, cx, cy - cd - 1.2, 1.9, M['steel']))
    return join(o, "COURTS")


# ============================================================ 水景
def lake(cx, cy):
    o = []
    o.append(ellipse_disc("lk_water", cx, cy, 30.0, 19.0, 0.02, 0.12, M['water']))
    # 驳岸石
    for i in range(26):
        a = 2 * math.pi * i / 26
        px = cx + math.cos(a) * 30.6
        py = cy + math.sin(a) * 19.6
        o.append(sphere(f"lk_rock{i}", 0.9 + (i % 3) * 0.3, px, py, 0.25, M['stone'], 1.2, 1.0, 0.7, 7, 5))
    # 石桥
    o.append(box("lk_bridge", 3.0, 22.0, 0.35, cx - 6.0, cy, 1.05, M['stoneLt'], 0, 0, 0))
    for i in range(2):
        o.append(box(f"lk_rail{i}", 0.14, 22.0, 0.95, cx - 6.0 - 1.35 + i * 2.7, cy, 1.70, M['stoneLt']))
    # 湖心亭
    o.append(cyl("lk_plat", 2.9, 0.35, cx + 9.0, cy + 2.0, 0.30, M['stoneLt'], 8))
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        o.append(cyl(f"lk_col{i}", 0.14, 2.9, cx + 9.0 + math.cos(a) * 2.1,
                     cy + 2.0 + math.sin(a) * 2.1, 0.65, M['red'], 6))
    o.append(cyl("lk_roof", 3.4, 1.7, cx + 9.0, cy + 2.0, 3.55, M['roof'], 4))
    return join(o, "LAKE")


# ============================================================ 道路 / 围墙 / 绿化
def roads():
    o = []
    # 环校路（矩形环，宽 7）
    W, D, t = 372.0, 336.0, 7.0
    o.append(box("rd_n", W, t, 0.06, 0, 165, 0.03, M['road']))
    o.append(box("rd_s", W, t, 0.06, 0, -168, 0.03, M['road']))
    o.append(box("rd_w", t, D, 0.06, -182, -3, 0.03, M['road']))
    o.append(box("rd_e", t, D, 0.06, 182, -3, 0.03, M['road']))
    # 主轴车道（广场两侧）
    o.append(box("rd_a1", 8.0, 100, 0.06, -40.0, -118, 0.04, M['road']))
    o.append(box("rd_a2", 8.0, 100, 0.06, 40.0, -118, 0.04, M['road']))
    # 横向连接路
    o.append(box("rd_c1", 300, 7.0, 0.06, 0, -72, 0.04, M['road']))
    o.append(box("rd_c2", 300, 7.0, 0.06, 0, 6, 0.04, M['road']))
    o.append(box("rd_c3", 300, 7.0, 0.06, 0, 86, 0.04, M['road']))
    o.append(box("rd_c4", 7.0, 190, 0.06, 58, 60, 0.04, M['road']))
    return join(o, "ROADS")


def boundary():
    o = []
    W, D, h = 376.0, 340.0, 2.6
    for sx in (-1, 1):
        o.append(box(f"wr_e{sx}", 0.4, D, h, sx * W / 2, -3, h / 2, M['wall2']))
    for sy in (-1, 1):
        o.append(box(f"wr_s{sy}", W, 0.4, h, 0, -3 + sy * D / 2, h / 2, M['wall2']))
    return join(o, "WALL")


def house_tree(name, x, y, s=1.0, kind=0):
    o = []
    th = 3.2 * s
    o.append(cyl(f"{name}_t", 0.16 * s, th, x, y, 0, M['trunk'], 7))
    m = M['leaf'] if kind % 2 == 0 else M['leaf2']
    o.append(sphere(f"{name}_c1", 2.0 * s, x, y, th + 1.5 * s, m, 1.0, 1.0, 0.95, 9, 6))
    o.append(sphere(f"{name}_c2", 1.5 * s, x + 1.1 * s, y - 0.7 * s, th + 2.4 * s, m, 1.0, 1.0, 0.9, 8, 5))
    return o


def in_building(x, y, pad=3.0):
    for b in BUILDINGS:
        bx, by = b['x'], -b['z']
        if abs(x - bx) < b['w'] / 2 + pad and abs(y - by) < b['d'] / 2 + pad:
            return True
    return False


def greenery():
    objs = []
    random.seed(7)
    # 行道树：沿环校路内侧
    for yy in range(-160, 161, 16):
        for sx in (-1, 1):
            x = sx * 172
            if not in_building(x, yy):
                objs += house_tree(f"tr_e{sx}_{yy}", x, yy, 0.95 + random.random() * 0.25, yy % 3)
    for xx in range(-160, 161, 18):
        for sy in (-1, 1):
            y = -158 if sy < 0 else 156
            if not in_building(xx, y):
                objs += house_tree(f"tr_s{sy}_{xx}", xx, y, 0.9 + random.random() * 0.3, xx % 3)
    # 广场两侧树池
    for i in range(6):
        for sx in (-1, 1):
            x, y = sx * 27.0, -160 + i * 16
            if not in_building(x, y):
                objs += house_tree(f"tr_pz{sx}_{i}", x, y, 0.85, i)
    # 教学庭院树
    for i in range(18):
        x = -160 + random.random() * 190
        y = -70 + random.random() * 160
        if not in_building(x, y, 5.0):
            objs += house_tree(f"tr_c{i}", x, y, 0.8 + random.random() * 0.35, i)
    # 灌木球（沿路）
    for i in range(40):
        x = -170 + random.random() * 340
        y = -160 + random.random() * 320
        if not in_building(x, y, 4.0):
            objs.append(sphere(f"sh{i}", 1.0 + random.random() * 0.5, x, y, 0.5, M['hedge'], 1.0, 1.0, 0.7, 7, 5))
    return join(objs, "TREES")


def ground():
    o = []
    o.append(box("gd_base", 380, 344, 0.20, 0, -3, -0.10, M['grass']))
    o.append(box("gd_out", 520, 480, 0.10, 0, -3, -0.22, M['grassDk']))
    return join(o, "GROUND")


# ============================================================ 总平面
print("building campus v2 ...")

ground()

admin('LIB', 'LIB', 78, 24, 3, 0, -52, 4.6, '行政楼 · 图书馆')
hall('HAL', 'HAL', 46, 36, 95, -96, '光启大礼堂')
teaching('ZH', 'ZH', 24, 58, 5, -95, -113, 4.2, '综合楼')
teaching('T01', 'T01', 96, 20, 5, -100, 88, 4.2, '教学楼一')
teaching('T02', 'T02', 96, 20, 5, -100, 24, 4.2, '教学楼二')
teaching('T03', 'T03', 20, 44, 5, -158, 56, 4.2, '教学楼三')
teaching('T04', 'T04', 20, 44, 5, -42, 56, 4.2, '教学楼四')
lab('L01', 'L01', 56, 22, 5, -136, 0, 4.4, '实验楼一')
lab('L02', 'L02', 56, 22, 5, -72, 0, 4.4, '实验楼二')
gym('GYM', 'GYM', 66, 48, 108, 40, '体育馆')
canteen('CAN', 'CAN', 44, 28, -30, 140, '食堂')
dorm('D01', 'D01', 20, 40, 7, -132, 140, 3.15, '宿舍楼一')
dorm('D02', 'D02', 20, 40, 7, -78, 140, 3.15, '宿舍楼二')

gate(-165)
plaza()
track(74, 114)
courts(20, 20)
lake(30, 52)
roads()
boundary()
greenery()

# ============================================================ 导出
glb = os.path.join(OUT, "campus_v2.glb")
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_apply=True,
                          export_yup=True, export_extras=True, use_selection=False)
print("exported", glb, os.path.getsize(glb) if os.path.exists(glb) else -1)

meta = dict(
    name="南昌市外国语学校 · 九龙湖校区",
    buildings=BUILDINGS,
)
with open(os.path.join(OUT, "campus_v2_meta.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=1)
print("meta written", len(BUILDINGS), "buildings")
