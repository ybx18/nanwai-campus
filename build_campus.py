# -*- coding: utf-8 -*-
"""
南昌市外国语学校 九龙湖校区（高中部）· 精模生成脚本
Blender 4.5 无头运行： blender -b --python build_campus.py

真实依据
  · B站航拍 BV1HV411J79u 逐帧（真实布局 / 深蓝光伏坡顶 / 白色竖向窗带 / 粉青球场 / 红色跑道）
  · 官方《高中生的一天》内景（圆形下沉庭院 / 水景石桥 / 报告厅 / 宿舍 / 食堂）
  · 官方介绍：占地175亩，建筑面积65300㎡，四栋教学楼、两栋实验楼、体育馆、
    图书馆、食堂、综合楼；徽派风格；教学区位于入口中轴线左侧，由四个书香庭院
    构成，庭院之间以回廊相连；运动区设篮球/排球/羽毛球场与400米跑道。
  · 2025 探校报道中出现的真实场所名：光启大礼堂、光启小礼堂、智创工坊、模联教室

坐标：Blender Z-up，X 东、Y 北，单位米。导出 glTF(+Y up) 后 z = -y。
"""
import bpy, math, os, random, json
from collections import defaultdict

random.seed(20261122)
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
    'wall':     mat('wall',     (0.945, 0.940, 0.915), 0.88),
    'wall2':    mat('wall2',    (0.885, 0.880, 0.855), 0.88),
    'wall3':    mat('wall3',    (0.815, 0.810, 0.790), 0.90),
    'frame':    mat('frame',    (0.975, 0.975, 0.965), 0.72),
    'frameDk':  mat('frameDk',  (0.235, 0.250, 0.265), 0.62, 0.25),
    'glass':    mat('glass',    (0.085, 0.145, 0.185), 0.10, 0.62),
    'glassLt':  mat('glassLt',  (0.545, 0.680, 0.740), 0.08, 0.45),
    'roof':     mat('roof',     (0.032, 0.060, 0.110), 0.64, 0.08),
    'solar':    mat('solar',    (0.010, 0.026, 0.058), 0.38, 0.20),
    'roofLt':   mat('roofLt',   (0.735, 0.755, 0.760), 0.52, 0.22),
    'roofMetal':mat('roofMetal',(0.640, 0.665, 0.680), 0.40, 0.42),
    'road':     mat('road',     (0.175, 0.180, 0.190), 0.96),
    'roadLt':   mat('roadLt',   (0.255, 0.262, 0.272), 0.96),
    'path':     mat('path',     (0.620, 0.600, 0.560), 0.92),
    'pave':     mat('pave',     (0.735, 0.720, 0.690), 0.90),
    'paveDk':   mat('paveDk',   (0.500, 0.492, 0.472), 0.90),
    'paveWarm': mat('paveWarm', (0.760, 0.700, 0.600), 0.90),
    'curb':     mat('curb',     (0.800, 0.795, 0.775), 0.85),
    'track':    mat('track',    (0.600, 0.150, 0.115), 0.94),
    'trackDk':  mat('trackDk',  (0.470, 0.115, 0.090), 0.94),
    'grass':    mat('grass',    (0.255, 0.425, 0.180), 0.96),
    'grassDk':  mat('grassDk',  (0.185, 0.335, 0.135), 0.96),
    'hedge':    mat('hedge',    (0.125, 0.285, 0.125), 0.96),
    'hedgeRed': mat('hedgeRed', (0.330, 0.115, 0.115), 0.96),
    'trunk':    mat('trunk',    (0.235, 0.175, 0.130), 0.96),
    'leaf':     mat('leaf',     (0.165, 0.355, 0.145), 0.96),
    'leaf2':    mat('leaf2',    (0.225, 0.420, 0.175), 0.96),
    'leaf3':    mat('leaf3',    (0.300, 0.470, 0.210), 0.96),
    'gold':     mat('gold',     (0.720, 0.560, 0.145), 0.90),
    'water':    mat('water',    (0.075, 0.205, 0.265), 0.32, 0.05),
    'steel':    mat('steel',    (0.600, 0.620, 0.640), 0.42, 0.62),
    'steelDk':  mat('steelDk',  (0.240, 0.255, 0.270), 0.50, 0.50),
    'concrete': mat('concrete', (0.585, 0.580, 0.560), 0.95),
    'white':    mat('white',    (1.000, 1.000, 1.000), 0.60),
    'goldTxt':  mat('goldTxt',  (0.700, 0.545, 0.215), 0.42, 0.35),
    'plaque':   mat('plaque',   (0.155, 0.190, 0.235), 0.45, 0.30),
    'courtR':   mat('courtR',   (0.705, 0.315, 0.320), 0.94),
    'courtG':   mat('courtG',   (0.130, 0.415, 0.345), 0.94),
    'courtB':   mat('courtB',   (0.145, 0.320, 0.480), 0.94),
    'lampGlow': mat('lampGlow', (0.990, 0.945, 0.780), 0.35, 0.0, 1.0, (1.0, 0.92, 0.70), 2.4),
    'red':      mat('red',      (0.690, 0.130, 0.115), 0.85),
    'blue':     mat('blue',     (0.115, 0.235, 0.470), 0.80),
    'wood':     mat('wood',     (0.400, 0.270, 0.165), 0.92),
    'fence':    mat('fence',    (0.115, 0.330, 0.225), 0.85, 0.15),
    'asphalt':  mat('asphalt',  (0.235, 0.240, 0.245), 0.96),
    'soffit':   mat('soffit',   (0.955, 0.950, 0.928), 0.90, 0.0, 1.0, (0.90, 0.91, 0.88), 0.42),
}

FONT_CN = None
for _f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc",
           "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc"):
    try:
        FONT_CN = bpy.data.fonts.load(_f)
        print("font:", _f)
        break
    except Exception as e:
        print("font fail", _f, e)

# ============================================================ 基础几何
ALL = []
G = defaultdict(list)


def _link(mesh, name, m):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    if m:
        mesh.materials.append(m)
    ALL.append(ob)
    return ob


def box(name, sx, sy, sz, x, y, z, m, rz=0.0, rx=0.0, ry=0.0):
    """带 UV 的长方体（UV 按米平铺，便于贴程序化纹理）"""
    mesh = bpy.data.meshes.new(name)
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    verts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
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


def gable(name, w, d, h, x, y, z, m, over=0.7):
    W, D = w / 2 + over, d / 2 + over
    verts = [(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0), (-W, 0.0, h), (W, 0.0, h)]
    faces = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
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
    cu.extrude = 0.04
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


def sphere(name, r, x, y, z, m, sx=1.0, sy=1.0, sz=1.0, seg=8, ring=5):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring, radius=r, location=(x, y, z))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, sz)
    ob.data.materials.append(m)
    ALL.append(ob)
    return ob


def join(objs, name, keep=('buildingId',)):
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


def push(group, objs):
    if isinstance(objs, (list, tuple)):
        G[group].extend([o for o in objs if o])
    elif objs:
        G[group].append(objs)


# ============================================================ 立面构件
def strips(objs, nm, x, y, w, d, floors, fh, face, wall_sp=3.30, win_w=1.40, lit=False):
    """竖向窄窗带（航拍里的真实立面）"""
    gm = M['glassLt'] if lit else M['glass']
    if face in ('S', 'N'):
        s = -1 if face == 'S' else 1
        gy = y + s * (d / 2 + 0.06)
        n = max(1, int(w / wall_sp))
        span = n * wall_sp
        for f in range(floors):
            zc = f * fh + fh * 0.55
            gh = fh * 0.68
            for i in range(n):
                gx = x - span / 2 + wall_sp * (i + 0.5)
                objs.append(box(f"{nm}_{face}g{f}_{i}", win_w, 0.16, gh, gx, gy, zc, gm))
                objs.append(box(f"{nm}_{face}f{f}_{i}", win_w + 0.34, 0.10, gh + 0.34, gx, gy - s * 0.06, zc, M['frame']))
                objs.append(box(f"{nm}_{face}s{f}_{i}", win_w + 0.6, 0.30, 0.14, gx, gy - s * 0.05, zc - gh / 2 - 0.10, M['frame']))
    else:
        s = -1 if face == 'W' else 1
        gx = x + s * (w / 2 + 0.06)
        n = max(1, int(d / wall_sp))
        span = n * wall_sp
        for f in range(floors):
            zc = f * fh + fh * 0.55
            gh = fh * 0.68
            for i in range(n):
                gy = y - span / 2 + wall_sp * (i + 0.5)
                objs.append(box(f"{nm}_{face}g{f}_{i}", 0.16, win_w, gh, gx, gy, zc, gm))
                objs.append(box(f"{nm}_{face}f{f}_{i}", 0.10, win_w + 0.34, gh + 0.34, gx - s * 0.06, gy, zc, M['frame']))


def gallery(objs, nm, w, d, floors, fh, x, y, side='S', depth=2.4):
    """外廊：楼板 + 立柱 + 栏板 + 每层门洞（支持四个朝向）"""
    horiz = side in ('S', 'N')
    s = -1 if side in ('S', 'W') else 1
    if horiz:
        gy = y + s * (d / 2 + depth / 2)
        face_y = y + s * (d / 2 + depth)
        span = w
    else:
        gx = x + s * (w / 2 + depth / 2)
        face_x = x + s * (w / 2 + depth)
        span = d
    n = max(2, int(span / 4.2))
    for f in range(floors):
        z = f * fh
        if horiz:
            objs.append(box(f"{nm}_gslab{f}", w, depth, 0.26, x, gy, z + 0.13, M['frame']))
            objs.append(box(f"{nm}_grail{f}", w, 0.10, fh * 0.30, x, face_y, z + fh * 0.32, M['frameDk']))
        else:
            objs.append(box(f"{nm}_gslab{f}", depth, d, 0.26, gx, y, z + 0.13, M['frame']))
            objs.append(box(f"{nm}_grail{f}", 0.10, d, fh * 0.30, face_x, y, z + fh * 0.32, M['frameDk']))
        for i in range(n + 1):
            t = -span / 2 + 0.6 + (span - 1.2) * i / n
            if horiz:
                objs.append(box(f"{nm}_gcol{f}_{i}", 0.46, 0.46, fh, x + t, face_y - s * 0.3, z + fh / 2, M['frame']))
            else:
                objs.append(box(f"{nm}_gcol{f}_{i}", 0.46, 0.46, fh, face_x - s * 0.3, y + t, z + fh / 2, M['frame']))
        for i in range(n):
            t = -span / 2 + 0.6 + (span - 1.2) * (i + 0.5) / n
            if horiz:
                objs.append(box(f"{nm}_gdoor{f}_{i}", 1.3, 0.12, fh * 0.72, x + t, y + s * (d / 2 + 0.05), f * fh + fh * 0.38, M['glass']))
            else:
                objs.append(box(f"{nm}_gdoor{f}_{i}", 0.12, 1.3, fh * 0.72, x + s * (w / 2 + 0.05), y + t, f * fh + fh * 0.38, M['glass']))


def matou(nm, x, y, d, w, zbase, pitch, over=0.7):
    """马头墙（台阶式山墙）"""
    D = d / 2 + over
    out = []
    for i, (frac, hh, dd) in enumerate([(0.30, 0.55, 1.00), (0.62, 0.55, 0.72), (0.86, 0.55, 0.42)]):
        out.append(box(f"{nm}_mq{i}", 0.55, D * 2 * dd, hh, x, y, zbase + pitch * frac + hh / 2, M['wall']))
        out.append(box(f"{nm}_mqc{i}", 0.80, D * 2 * dd + 0.24, 0.16, x, y, zbase + pitch * frac + hh + 0.06, M['roof']))
    return out


def solar_roof(objs, nm, w, d, x, y, z, pitch=3.4, over=0.75, panels=True):
    objs.append(gable(nm + "_rf", w, d, pitch, x, y, z, M['roof'], over))
    D = d / 2 + over
    a = math.atan2(pitch, D)
    objs.append(box(nm + "_ridge", w + over * 2 + 0.2, 0.34, 0.26, x, y, z + pitch + 0.08, M['roof']))
    if panels:
        rows = max(3, int(D / 2.6))
        cols = max(2, int(w / 2.8))
        for s in (-1, 1):
            for r in range(rows):
                t = (r + 0.5) / rows
                py = y + s * D * (1 - t)
                pz = z + pitch * t + 0.10
                for c in range(cols):
                    px = x - w * 0.46 + (w * 0.92) * (c + 0.5) / cols
                    objs.append(box(f"{nm}_sp{s}_{r}_{c}", w * 0.92 / cols * 0.84, D / rows * 0.78, 0.07,
                                    px, py, pz, M['solar'], rx=-s * a))
    objs += matou(nm + "mA", x - w / 2 - 0.05, y, d, w, z, pitch, over)
    objs += matou(nm + "mB", x + w / 2 + 0.05, y, d, w, z, pitch, over)


def canopy(objs, nm, w, d, x, y, face='S', depth=3.4, h=4.4):
    """门厅雨棚 + 台阶 + 无障碍坡道（贴合外立面）"""
    horiz = face in ('S', 'N')
    s = -1 if face in ('S', 'W') else 1
    span = w if horiz else d
    half = (d if horiz else w) / 2.0
    cw = min(span * 0.34, 16)
    if horiz:
        ey = y + s * (half + depth / 2)
        objs.append(box(f"{nm}_cp", cw, depth, 0.40, x, ey, h, M['frame']))
        objs.append(box(f"{nm}_cpc", cw + 0.3, depth + 0.3, 0.12, x, ey, h + 0.24, M['frameDk']))
        for k in (-1, 1):
            objs.append(box(f"{nm}_cpcp{k}", 0.44, 0.44, h, x + k * cw * 0.38, y + s * (half + depth - 0.6), h / 2, M['frame']))
        objs.append(box(f"{nm}_stp", cw, 3.2, 0.30, x, y + s * (half + depth * 0.72), 0.15, M['paveDk']))
        objs.append(box(f"{nm}_stp2", cw * 0.92, 1.9, 0.20, x, y + s * (half + depth * 0.30), 0.10, M['pave']))
        objs.append(box(f"{nm}_ramp", 3.2, depth * 1.15, 0.24, x + cw / 2 + 2.2, y + s * (half + depth * 0.55), 0.16, M['pave']))
        objs.append(box(f"{nm}_door", min(span * 0.20, 9), 0.16, 3.2, x, y + s * (half + 0.04), 1.7, M['glass']))
        objs.append(box(f"{nm}_docr", min(span * 0.20, 9) + 1.0, 0.20, 0.36, x, y + s * (half + 0.05), 3.46, M['frame']))
    else:
        ex = x + s * (half + depth / 2)
        objs.append(box(f"{nm}_cp", depth, cw, 0.40, ex, y, h, M['frame']))
        objs.append(box(f"{nm}_cpc", depth + 0.3, cw + 0.3, 0.12, ex, y, h + 0.24, M['frameDk']))
        for k in (-1, 1):
            objs.append(box(f"{nm}_cpcp{k}", 0.44, 0.44, h, x + s * (half + depth - 0.6), y + k * cw * 0.38, h / 2, M['frame']))
        objs.append(box(f"{nm}_stp", 3.2, cw, 0.30, x + s * (half + depth * 0.72), y, 0.15, M['paveDk']))
        objs.append(box(f"{nm}_stp2", 1.9, cw * 0.92, 0.20, x + s * (half + depth * 0.30), y, 0.10, M['pave']))
        objs.append(box(f"{nm}_ramp", depth * 1.15, 3.2, 0.24, x + s * (half + depth * 0.55), y + cw / 2 + 2.2, 0.16, M['pave']))
        objs.append(box(f"{nm}_door", 0.16, min(span * 0.20, 9), 3.2, x + s * (half + 0.04), y, 1.7, M['glass']))
        objs.append(box(f"{nm}_docr", 0.20, min(span * 0.20, 9) + 1.0, 0.36, x + s * (half + 0.05), y, 3.46, M['frame']))


def plaque(objs, nm, txt, x, y, w, d, side, z=3.2, off=0.30, bw=5.6, bh=1.35):
    """楼名铭牌，贴在指定立面"""
    if side in ('S', 'N'):
        s = -1 if side == 'S' else 1
        py = y + s * (d / 2 + off)
        px = x - w * 0.30
        objs.append(box(f"{nm}_plq", bw, 0.14, bh, px, py, z, M['plaque']))
        objs.append(label(f"{nm}_plqt", txt, bh * 0.66, px, py + s * 0.10, z, M['white'], side))
    else:
        s = -1 if side == 'W' else 1
        px = x + s * (w / 2 + off)
        py = y - d * 0.30
        objs.append(box(f"{nm}_plq", 0.14, bw, bh, px, py, z, M['plaque']))
        objs.append(label(f"{nm}_plqt", txt, bh * 0.66, px + s * 0.10, py, z, M['white'], side))


def ac_units(objs, nm, x, y, w, d, floors, fh, face='N'):
    s = 1 if face == 'N' else -1
    n = max(2, int(w / 6.0))
    for f in range(1, floors):
        for i in range(n):
            px = x - w * 0.40 + (w * 0.80) * i / max(1, n - 1)
            objs.append(box(f"{nm}_ac{f}_{i}", 0.95, 0.62, 0.72, px, y + s * (d / 2 + 0.34), f * fh + 0.55, M['steel']))
            objs.append(box(f"{nm}_acg{f}_{i}", 0.85, 0.06, 0.62, px, y + s * (d / 2 + 0.66), f * fh + 0.55, M['frameDk']))


def downpipes(objs, nm, x, y, w, d, h):
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(cyl(f"{nm}_dp{sx}{sy}", 0.09, h, x + sx * (w / 2 + 0.12), y + sy * (d / 2 + 0.12), 0, M['steel'], 6))


# ============================================================ 建筑
BUILDINGS = []   # 供 meta 使用


def teaching(nm, bid, w, d, floors, x, y, fh=4.4, gal_side='S', name_cn='', face_name='S'):
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    # 底部勒脚
    objs.append(box(nm + "_plinth", w + 0.3, d + 0.3, 1.0, x, y, 0.5, M['wall3']))
    # 腰线
    for f in range(1, floors):
        objs.append(box(f"{nm}_band{f}", w + 0.34, d + 0.34, 0.34, x, y, f * fh, M['frame']))
    objs.append(box(nm + "_cornice", w + 0.62, d + 0.62, 0.44, x, y, h, M['frame']))
    # 立面
    for fc in ('N', 'S', 'E', 'W'):
        if fc == gal_side:
            continue
        strips(objs, nm, x, y, w, d, floors, fh, fc)
    gallery(objs, nm, w, d, floors, fh, x, y, gal_side, 2.4)
    ac_units(objs, nm, x, y, w, d, floors, fh, 'N')
    downpipes(objs, nm, x, y, w, d, h)
    # 屋顶
    solar_roof(objs, nm, w, d, x, y, h + 0.44, 3.4)
    # 屋顶设备
    for i in range(2):
        objs.append(box(f"{nm}_rfx{i}", 2.4, 1.8, 1.2, x - w * 0.22 + i * 4.6, y + d * 0.10, h + 4.5, M['steel']))
    canopy(objs, nm, w, d, x, y, gal_side, 3.6, 4.5)
    if name_cn:
        plaque(objs, nm, name_cn, x, y, w, d, gal_side, 3.2, 2.62)
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h, kind='teaching'))
    return ob


def lab(nm, bid, w, d, floors, x, y, fh=4.4, name_cn=''):
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    objs.append(box(nm + "_plinth", w + 0.3, d + 0.3, 1.0, x, y, 0.5, M['wall3']))
    for f in range(1, floors):
        objs.append(box(f"{nm}_band{f}", w + 0.34, d + 0.34, 0.30, x, y, f * fh, M['frame']))
    for fc in ('N', 'S', 'E', 'W'):
        strips(objs, nm, x, y, w, d, floors, fh, fc)
    ac_units(objs, nm, x, y, w, d, floors, fh, 'S')
    downpipes(objs, nm, x, y, w, d, h)
    # 实验楼：平屋面 + 设备平台 + 排风管
    objs.append(box(nm + "_roof", w + 0.5, d + 0.5, 0.5, x, y, h + 0.25, M['roofLt']))
    objs.append(box(nm + "_parapet", w + 0.9, d + 0.9, 1.0, x, y, h + 0.7, M['frame']))
    for i in range(3):
        objs.append(box(f"{nm}_ahu{i}", 3.2, 2.0, 1.6, x - w * 0.26 + i * 6.0, y + d * 0.16, h + 1.2, M['steel']))
        objs.append(cyl(f"{nm}_vent{i}", 0.42, 1.6, x - w * 0.26 + i * 6.0 + 1.0, y - d * 0.14, h + 0.5, M['steelDk'], 8))
    canopy(objs, nm, w, d, x, y, 'S', 3.4, 4.3)
    if name_cn:
        py = y - (d / 2 + 2.4)
        objs.append(box(f"{nm}_plq", 5.2, 0.14, 1.3, x - w * 0.28, py, 3.1, M['plaque']))
        objs.append(label(f"{nm}_plqt", name_cn, 0.88, x - w * 0.28, py - 0.10, 3.1, M['white'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h, kind='lab'))
    return ob


def dorm(nm, bid, w, d, floors, x, y, fh=3.2, name_cn=''):
    objs = []
    h = floors * fh
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    objs.append(box(nm + "_plinth", w + 0.3, d + 0.3, 0.9, x, y, 0.45, M['wall3']))
    for f in range(floors):
        # 南面：窗 + 阳台
        for i in range(int(d / 3.6)):
            gy = y - d * 0.44 + d * 0.88 * (i + 0.5) / int(d / 3.6)
            objs.append(box(f"{nm}_w{f}_{i}", 0.14, 1.6, fh * 0.5, x - w / 2 - 0.06, gy, f * fh + fh * 0.55, M['glass']))
            objs.append(box(f"{nm}_wf{f}_{i}", 0.09, 1.9, fh * 0.5 + 0.3, x - w / 2 - 0.11, gy, f * fh + fh * 0.55, M['frame']))
        objs.append(box(f"{nm}_bal{f}", 1.1, d * 0.88, 0.12, x - w / 2 - 0.55, y, f * fh + 0.12, M['concrete']))
        objs.append(box(f"{nm}_balr{f}", 0.08, d * 0.88, 1.0, x - w / 2 - 1.08, y, f * fh + 0.62, M['frame']))
    # 东面窗
    strips(objs, nm, x, y, w, d, floors, fh, 'E')
    strips(objs, nm, x, y, w, d, floors, fh, 'W')
    ac_units(objs, nm, x, y, w, d, floors, fh, 'E')
    downpipes(objs, nm, x, y, w, d, h)
    objs.append(box(nm + "_roof", w + 0.4, d + 0.4, 0.4, x, y, h + 0.2, M['roofLt']))
    objs.append(box(nm + "_parapet", w + 0.8, d + 0.8, 0.9, x, y, h + 0.55, M['frame']))
    for i in range(2):
        objs.append(box(f"{nm}_tank{i}", 2.2, 2.2, 1.6, x, y - d * 0.2 + i * 6.0, h + 1.1, M['steel']))
    canopy(objs, nm, w, d, x, y, 'N', 3.0, 3.6)
    if name_cn:
        objs.append(box(f"{nm}_plq", 5.0, 0.14, 1.25, x, y + d / 2 + 2.35, 3.0, M['plaque']))
        objs.append(label(f"{nm}_plqt", name_cn, 0.85, x, y + d / 2 + 2.45, 3.0, M['white'], 'N'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h, kind='dorm'))
    return ob


def library(nm, bid, w, d, floors, x, y, fh=4.6, name_cn='', opening=15.0):
    """中轴图书馆·综合楼：底层中央架空门洞（可穿行）。
       东西两翼各自独立成对象（各自碰撞），中间门洞保持通行；顶部连廊/屋面归入 D_ 装饰组不参与碰撞。"""
    h = floors * fh
    half = (w - opening) / 2
    for sx, tag in ((-1, 'W'), (1, 'E')):
        objs = []
        cx = x + sx * (opening / 2 + half / 2)
        objs.append(box(f"{nm}{tag}_body", half, d, h, cx, y, h / 2, M['wall']))
        objs.append(box(f"{nm}{tag}_plinth", half + 0.3, d + 0.3, 1.0, cx, y, 0.5, M['wall3']))
        for f in range(1, floors):
            objs.append(box(f"{nm}{tag}_band{f}", half + 0.3, d + 0.3, 0.32, cx, y, f * fh, M['frame']))
        objs.append(box(f"{nm}{tag}_corn", half + 0.5, d + 0.5, 0.40, cx, y, h, M['frame']))
        for fc in ('S', 'N', 'E', 'W'):
            strips(objs, nm + tag, cx, y, half, d, floors, fh, fc)
        ac_units(objs, nm + tag, cx, y, half, d, floors, fh, 'N')
        downpipes(objs, nm + tag, cx, y, half, d, h)
        ob = join(objs, nm + tag)
        if ob:
            ob["buildingId"] = bid
        objs2 = None
    # 装饰体量（不碰撞）
    dec = []
    dec.append(box(nm + "_bridge", opening + 1.2, d, h - 7.4, x, y, 7.4 + (h - 7.4) / 2, M['wall']))
    dec.append(box(nm + "_bl", opening, d * 0.94, 0.55, x, y, 7.15, M['frame']))
    dec.append(box(nm + "_arch", opening + 2.6, 0.6, 0.7, x, y - d / 2 + 0.2, 7.4, M['frame']))
    for sx in (-1, 1):
        dec.append(box(f"{nm}_pier{sx}", 0.9, 1.0, 7.4, x + sx * opening / 2, y - d / 2 + 0.3, 3.7, M['frame']))
    dec.append(box(nm + "_floor", opening, d, 0.3, x, y, 0.15, M['pave']))
    # 浅灰双坡瓦顶（frame_10 的浅灰坡顶，非光伏板）
    rv = [(-w/2-0.8, -d/2-0.8, h), (w/2+0.8, -d/2-0.8, h),
          (w/2+0.8, d/2+0.8, h), (-w/2-0.8, d/2+0.8, h),
          (-w/2-0.8, 0, h+3.6), (w/2+0.8, 0, h+3.6)]
    rf = [(0,1,5,4),(2,3,4,5),(0,4,3),(1,2,5),(0,3,2,1)]
    rm = bpy.data.meshes.new(nm+"_gabm"); rm.from_pydata(rv, [], rf); rm.update()
    rb = _link(rm, nm+"_gab", M['roofLt']); rb.location = (x, y, 0)
    dec.append(rb)
    dec.append(box(nm+"_ridge", w+1.8, 0.5, 0.30, x, y, h+3.7, M['frame']))
    canopy(dec, nm, opening + 8, d, x, y, 'S', 3.6, 5.2)
    dec.append(box(nm + "_plq", 9.0, 0.16, 1.5, x, y - d / 2 - 3.2, 5.9, M['plaque']))
    dec.append(label(nm + "_plqt", name_cn, 1.0, x, y - d / 2 - 3.3, 5.9, M['white'], 'S'))
    ob = join(dec, "D_" + nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h, kind='lib'))
    return ob


def hall(nm, bid, w, d, h, x, y, name_cn=''):
    """大礼堂 / 报告厅：大跨屋盖 + 竖向石材墙 + 长条高窗"""
    objs = []
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    objs.append(box(nm + "_plinth", w + 0.4, d + 0.4, 1.2, x, y, 0.6, M['wall3']))
    for fc, dd in (('S', d), ('N', d)):
        s = -1 if fc == 'S' else 1
        for i in range(int(w / 5.0)):
            px = x - w * 0.42 + w * 0.84 * i / max(1, int(w / 5.0) - 1)
            objs.append(box(f"{nm}_{fc}{i}", 1.1, 0.18, h * 0.52, px, y + s * (d / 2 + 0.06), h * 0.62, M['glass']))
    for sx in (-1, 1):
        objs.append(box(f"{nm}_fin{sx}", 0.5, d * 0.9, h * 0.7, x + sx * (w / 2 + 0.2), y, h * 0.62, M['wall3']))
    # 屋盖
    verts = [(-w / 2 - 1.2, -d / 2 - 1.2, h), (w / 2 + 1.2, -d / 2 - 1.2, h),
             (w / 2 + 1.2, d / 2 + 1.2, h), (-w / 2 - 1.2, d / 2 + 1.2, h),
             (-w / 2 - 1.2, 0, h + 4.2), (w / 2 + 1.2, 0, h + 4.2)]
    faces = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    mesh = bpy.data.meshes.new(nm + "_roofm")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    rb = _link(mesh, nm + "_roof", M['roofMetal'])
    rb.location = (x, y, 0)
    objs.append(rb)
    for i in range(6):
        objs.append(box(f"{nm}_rib{i}", 0.36, d * 0.92, 0.16, x - w * 0.40 + i * (w * 0.8 / 5), y, h + 2.2, M['steel']))
    canopy(objs, nm, w, d, x, y, 'S', 5.0, 5.0)
    if name_cn:
        objs.append(box(nm + "_plq", 9.5, 0.16, 1.55, x, y - d / 2 - 5.3, 5.0, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 1.05, x, y - d / 2 - 5.4, 5.0, M['white'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h + 4, kind='hall'))
    return ob


def gym(nm, bid, w, d, h, x, y, name_cn=''):
    objs = []
    objs.append(box(nm + "_body", w, d, h * 0.60, x, y, h * 0.30, M['wall2']))
    objs.append(box(nm + "_plinth", w + 0.4, d + 0.4, 1.2, x, y, 0.6, M['wall3']))
    # 一层玻璃带 + 竖向柱
    for sy in (-1, 1):
        # 通高玻璃幕墙（1.1~8.4m）+ 密排竖梃，避免立面糊成一块白板
        objs.append(box(f"{nm}_gl{sy}", w * 0.94, 0.16, 7.3, x, y + sy * (d / 2 + 0.05), 4.75, M['glassLt']))
        objs.append(box(f"{nm}_glb{sy}", w * 0.94, 0.22, 0.28, x, y + sy * (d / 2 + 0.05), 8.42, M['frame']))
        objs.append(box(f"{nm}_gls{sy}", w * 0.94, 0.22, 0.34, x, y + sy * (d / 2 + 0.05), 1.22, M['frameDk']))
        nMul = max(4, int(w * 0.94 / 2.3))
        for i in range(nMul + 1):
            objs.append(box(f"{nm}_mul{sy}_{i}", 0.11, 0.20, 7.3,
                            x - w * 0.47 + w * 0.94 * i / nMul, y + sy * (d / 2 + 0.08), 4.75, M['frameDk']))
        for i in range(int(w / 6.5) + 1):
            objs.append(box(f"{nm}_col{sy}_{i}", 0.7, 0.7, h * 0.60, x - w * 0.47 + w * 0.94 * i / max(1, int(w / 6.5)), y + sy * (d / 2 + 0.3), h * 0.30, M['frame']))
    objs.append(box(nm + "_band", w + 0.5, d + 0.5, 0.8, x, y, h * 0.60, M['frame']))
    # 大跨屋盖
    verts = [(-w / 2 - 1.0, -d / 2 - 1.0, h * 0.60), (w / 2 + 1.0, -d / 2 - 1.0, h * 0.60),
             (w / 2 + 1.0, d / 2 + 1.0, h * 0.60), (-w / 2 - 1.0, d / 2 + 1.0, h * 0.60),
             (-w / 2 - 1.0, 0, h), (w / 2 + 1.0, 0, h)]
    faces = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    mesh = bpy.data.meshes.new(nm + "_roofm")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    rb = _link(mesh, nm + "_roof", M['roofMetal'])
    rb.location = (x, y, 0)
    objs.append(rb)
    for i in range(9):
        objs.append(box(f"{nm}_rib{i}", 0.30, d * 0.94, 0.14, x - w * 0.44 + i * (w * 0.88 / 8), y, h * 0.60 + 2.6, M['steel']))
    canopy(objs, nm, w, d, x, y, 'S', 5.0, 5.2)
    # 侧墙玻璃
    for sx in (-1, 1):
        objs.append(box(f"{nm}_gside{sx}", 0.16, d * 0.5, 5.0, x + sx * (w / 2 + 0.06), y, 4.0, M['glassLt']))
    if name_cn:
        objs.append(box(nm + "_plq", 7.5, 0.16, 1.4, x, y - d / 2 - 5.3, 5.4, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 1.0, x, y - d / 2 - 5.4, 5.4, M['white'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h, kind='gym'))
    return ob


def canteen(nm, bid, w, d, h, x, y, name_cn=''):
    objs = []
    objs.append(box(nm + "_body", w, d, h, x, y, h / 2, M['wall']))
    objs.append(box(nm + "_plinth", w + 0.3, d + 0.3, 1.0, x, y, 0.5, M['wall3']))
    for f in range(2):
        for sy in (-1, 1):
            objs.append(box(f"{nm}_gl{f}{sy}", w * 0.90, 0.16, 2.4, x, y + sy * (d / 2 + 0.06), 2.2 + f * 4.4, M['glassLt']))
            for i in range(int(w / 3.2) + 1):
                objs.append(box(f"{nm}_mu{f}{sy}_{i}", 0.16, 0.22, 2.4, x - w * 0.45 + w * 0.90 * i / max(1, int(w / 3.2)), y + sy * (d / 2 + 0.06), 2.2 + f * 4.4, M['frame']))
    objs.append(box(nm + "_band", w + 0.4, d + 0.4, 0.5, x, y, 4.4, M['frame']))
    objs.append(box(nm + "_roof", w + 0.8, d + 0.8, 0.5, x, y, h + 0.25, M['roofLt']))
    objs.append(box(nm + "_parapet", w + 1.2, d + 1.2, 0.9, x, y, h + 0.7, M['frame']))
    for i in range(2):
        objs.append(cyl(f"{nm}_fan{i}", 0.7, 1.2, x - w * 0.2 + i * 8, y + d * 0.1, h + 1.0, M['steel'], 10))
    canopy(objs, nm, w, d, x, y, 'S', 4.2, 4.4)
    if name_cn:
        objs.append(box(nm + "_plq", 5.0, 0.14, 1.3, x, y - d / 2 - 4.5, 4.8, M['plaque']))
        objs.append(label(nm + "_plqt", name_cn, 0.9, x, y - d / 2 - 4.6, 4.8, M['white'], 'S'))
    ob = join(objs, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, y=y, w=w, d=d, h=h, kind='canteen'))
    return ob


# ============================================================ 景观小品
def tree(x, y, s=1.0, kind=0):
    objs = []
    th = (3.4 + random.uniform(-0.4, 0.6)) * s
    objs.append(cyl(f"tr{x:.0f}_{y:.0f}", 0.20 * s, th, x, y, 0, M['trunk'], 7))
    lm = [M['leaf'], M['leaf2'], M['leaf3']][kind % 3]
    if kind % 5 == 4:
        lm = M['gold']
    # 树冠：2 个压扁球体
    objs.append(sphere(f"crA{x:.0f}_{y:.0f}", 2.5 * s, x, y, th + 2.0 * s, lm, 1.15, 1.15, 0.85))
    objs.append(sphere(f"crB{x:.0f}_{y:.0f}", 1.8 * s, x + 0.8 * s, y - 0.6 * s, th + 3.1 * s, lm, 1.0, 1.0, 0.8))
    return objs


def tree_line(x1, y1, x2, y2, n, s=1.0, kind0=0, jitter=0.0):
    out = []
    for i in range(n):
        t = i / max(1, n - 1)
        px = x1 + (x2 - x1) * t + random.uniform(-jitter, jitter)
        py = y1 + (y2 - y1) * t + random.uniform(-jitter, jitter)
        out += tree(px, py, s * random.uniform(0.88, 1.12), kind0 + i)
    return out


def shrub(x, y, r=1.1, red=False, s=1.0):
    m = M['hedgeRed'] if red else M['hedge']
    return [sphere(f"sh{x:.0f}_{y:.0f}", r * s, x, y, r * 0.75 * s, m, 1.2, 1.2, 0.75, 7, 4)]


def lamp(x, y, rz=0.0):
    """庭院灯：黑杆 + 球形灯头（真实校园灯具）"""
    o = [cyl(f"lp{x:.0f}_{y:.0f}", 0.085, 4.0, x, y, 0, M['steelDk'], 8),
         box(f"lpb{x:.0f}_{y:.0f}", 0.34, 0.34, 0.16, x, y, 0.08, M['steelDk']),
         sphere(f"lpg{x:.0f}_{y:.0f}", 0.30, x, y, 4.18, M['lampGlow'], 1, 1, 1, 8, 6),
         box(f"lpc{x:.0f}_{y:.0f}", 0.16, 0.16, 0.20, x, y, 3.98, M['steelDk'])]
    return o


def bench(x, y, rz=0.0):
    o = [box(f"bn{x:.0f}_{y:.0f}", 1.9, 0.55, 0.10, x, y, 0.45, M['wood'], rz)]
    for sx in (-0.72, 0.72):
        o.append(box(f"bng{x:.0f}_{y:.0f}{sx}", 0.09, 0.48, 0.42, x + sx * math.cos(rz), y + sx * math.sin(rz), 0.23, M['steelDk'], rz))
    o.append(box(f"bnb{x:.0f}_{y:.0f}", 1.9, 0.09, 0.45, x - 0.26 * math.sin(rz), y - 0.26 * math.cos(rz), 0.70, M['wood'], rz))
    return o


def bin_(x, y):
    return [cyl(f"bnk{x:.0f}_{y:.0f}", 0.30, 0.95, x, y, 0, M['steelDk'], 10),
            cyl(f"bnk2{x:.0f}_{y:.0f}", 0.33, 0.12, x, y, 0.95, M['steel'], 10)]


def signpost(x, y, txt, rz=0.0, w=3.6):
    o = [cyl(f"sg{x:.0f}_{y:.0f}", 0.10, 2.7, x, y, 0, M['steelDk'], 8),
         box(f"sgb{x:.0f}_{y:.0f}", w, 0.12, 0.9, x + w * 0.25 * math.cos(rz), y + w * 0.25 * math.sin(rz), 2.35, M['blue'], rz)]
    o.append(label(f"sgt{x:.0f}_{y:.0f}", txt, 0.34, x + w * 0.25 * math.cos(rz), y + w * 0.25 * math.sin(rz) - 0.09, 2.35, M['white'], 'S'))
    return o


def bollard(x, y):
    return [cyl(f"bl{x:.0f}_{y:.0f}", 0.12, 0.85, x, y, 0, M['steelDk'], 8),
            cyl(f"blh{x:.0f}_{y:.0f}", 0.13, 0.06, x, y, 0.85, M['goldTxt'], 8)]


def car(x, y, rz=0.0, col=None):
    m = col or M['white']
    o = [box(f"car{x:.0f}_{y:.0f}", 1.85, 4.35, 0.62, x, y, 0.72, m, rz)]
    o.append(box(f"carc{x:.0f}_{y:.0f}", 1.70, 2.30, 0.56, x, y - 0.15, 1.30, M['glass'], rz))
    for sx in (-0.78, 0.78):
        for sy in (-1.35, 1.35):
            o.append(cyl(f"carw{x:.0f}_{y:.0f}{sx}{sy}", 0.31, 0.22, x + sx * math.cos(rz) - sy * math.sin(rz), y + sx * math.sin(rz) + sy * math.cos(rz), 0.31, M['steelDk'], 10))
            o[-1].rotation_euler = (math.pi / 2, 0, rz)
    return o


def manhole(x, y):
    return [cyl(f"mh{x:.0f}_{y:.0f}", 0.36, 0.05, x, y, 0.075, M['steelDk'], 10)]


# ============================================================ 场地
def slab(name, sx, sy, top, m, x=0, y=0, thick=0.12):
    return box(name, sx, sy, thick, x, y, top - thick / 2, m)


def curbs_along(x1, y1, x2, y2, w=0.26, h=0.16):
    out = []
    if abs(y1 - y2) < 1e-3:
        out.append(box(f"crb{len(G['curb'])}", abs(x2 - x1), w, h, (x1 + x2) / 2, y1, h / 2, M['curb']))
    else:
        out.append(box(f"crb{len(G['curb'])}", w, abs(y2 - y1), h, x1, (y1 + y2) / 2, h / 2, M['curb']))
    return out


def stadium_ring(name, L, R, cx, cy, off, width, m, z=0.10, seg=120, thick=0.10):
    """体育场形（跑道）环带：off=外缘内缩量，width=环带宽度"""
    total = 2 * L + 2 * math.pi * R
    half = L / 2
    verts, faces = [], []

    def pt(u):
        d = u * total
        if d < L:
            return (-half + d, -R, 0, -1)
        d -= L
        if d < math.pi * R:
            a = -math.pi / 2 + d / R
            return (half + R * math.cos(a), R * math.sin(a), math.cos(a), math.sin(a))
        d -= math.pi * R
        if d < L:
            return (half - d, R, 0, 1)
        d -= L
        a = math.pi / 2 + d / R
        return (-half + R * math.cos(a), R * math.sin(a), math.cos(a), math.sin(a))

    for i in range(seg + 1):
        u = i / seg
        px, py, nx, ny = pt(u)
        # pt() 已在跑道外缘线上，这里只向内偏移
        po = -off
        pi_ = -off - width
        verts.append((px + nx * pi_, py + ny * pi_, z))
        verts.append((px + nx * po, py + ny * po, z))
    for i in range(seg):
        a = i * 2
        faces.append((a, a + 2, a + 3, a + 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = _link(mesh, name, m)
    ob.location = (cx, cy, 0)
    return ob


def rect_lines(nm, x, y, w, h, t=0.14, z=0.165, m=None):
    m = m or M['white']
    return [box(nm + "_a", w, t, 0.02, x, y - h / 2, z, m),
            box(nm + "_b", w, t, 0.02, x, y + h / 2, z, m),
            box(nm + "_c", t, h, 0.02, x - w / 2, y, z, m),
            box(nm + "_d", t, h, 0.02, x + w / 2, y, z, m)]


def circle_line(nm, x, y, r, t=0.13, z=0.165, seg=44, m=None):
    m = m or M['white']
    o = []
    for i in range(seg):
        a = i * 2 * math.pi / seg
        o.append(box(f"{nm}{i}", t, 2 * math.pi * r / seg * 1.15, 0.02,
                     x + math.cos(a) * r, y + math.sin(a) * r, z, m, rz=a + math.pi / 2))
    return o


def track(cx, cy, L=78, R=46.5):
    """400m 标准跑道（外缘半径 R，8 道，道宽 1.22），内场 100x64 足球场"""
    o = []
    o.append(box("tk_base", L + 2 * R + 12, 2 * R + 12, 0.08, cx, cy, 0.04, M['grassDk']))
    o.append(stadium_ring("tk_surf", L, R, cx, cy, 0.0, 9.76, M['track'], 0.11, 160))
    o.append(stadium_ring("tk_curb", L, R, cx, cy, 9.76, 0.45, M['curb'], 0.13, 160))
    for i in range(1, 8):
        o.append(stadium_ring(f"tk_lane{i}", L, R, cx, cy, i * 1.22, 0.08, M['white'], 0.135, 160))
    # 内场草坪
    o.append(box("tk_pitch", 100, 64, 0.05, cx, cy, 0.115, M['grass']))
    # 足球场标线（只画线，不填白块）
    o += rect_lines("tk_touch", cx, cy, 100, 64, 0.14, 0.165)
    o.append(box("tk_half", 0.14, 64, 0.02, cx, cy, 0.165, M['white']))
    o.append(stadium_ring("tk_centre", 0, 9.15, cx, cy, 0.0, 0.13, M['white'], 0.166, 72))
    for sx in (-1, 1):
        o += rect_lines(f"tk_box{sx}", cx + sx * 41.75, cy, 16.5, 40.32, 0.14, 0.165)
        o += rect_lines(f"tk_goal{sx}", cx + sx * 47.0, cy, 5.5, 18.32, 0.14, 0.165)
        # 球门（门柱 + 横梁 + 网）
        o.append(box(f"tk_gp{sx}a", 0.16, 0.16, 2.44, cx + sx * 50, cy - 3.66, 1.22, M['white']))
        o.append(box(f"tk_gp{sx}b", 0.16, 0.16, 2.44, cx + sx * 50, cy + 3.66, 1.22, M['white']))
        o.append(box(f"tk_gb{sx}", 0.16, 7.48, 0.16, cx + sx * 50, cy, 2.44, M['white']))
        o.append(box(f"tk_net{sx}", 0.04, 7.3, 2.3, cx + sx * 51.6, cy, 1.2, M['fence']))
    # 跳远沙坑
    o.append(box("tk_sand", 9, 3, 0.26, cx - 64, cy - 34, 0.13, M['paveWarm']))
    return o


def court(nm, x, y, w, d, surface, inner, lines=3, posts=True):
    o = [box(f"{nm}_s", w, d, 0.10, x, y, 0.06, surface),
         box(f"{nm}_i", w - 1.4, d - 1.4, 0.06, x, y, 0.11, inner)]
    # 场地线
    o.append(box(f"{nm}_l0", w - 1.4, 0.12, 0.02, x, y - d / 2 + 0.7, 0.15, M['white']))
    o.append(box(f"{nm}_l1", w - 1.4, 0.12, 0.02, x, y + d / 2 - 0.7, 0.15, M['white']))
    o.append(box(f"{nm}_l2", 0.12, d - 1.4, 0.02, x - w / 2 + 0.7, y, 0.15, M['white']))
    o.append(box(f"{nm}_l3", 0.12, d - 1.4, 0.02, x + w / 2 - 0.7, y, 0.15, M['white']))
    o.append(box(f"{nm}_l4", w - 1.4, 0.12, 0.02, x, y, 0.15, M['white']))
    if posts:
        for sx in (-1, 1):
            o.append(cyl(f"{nm}_post{sx}", 0.09, 3.2, x + sx * (w / 2 - 1.2), y, 0.1, M['steel'], 8))
            o.append(box(f"{nm}_net{sx}", 0.06, d - 2.0, 1.0, x + sx * (w / 2 - 1.2), y, 2.6, M['white']))
    return o


def fence_rect(x1, y1, x2, y2, h=4.2, step=4.0):
    """球场围网：立柱 + 半透明网片"""
    o = []
    nx = max(1, int(abs(x2 - x1) / step))
    ny = max(1, int(abs(y2 - y1) / step))
    for i in range(nx + 1):
        px = x1 + (x2 - x1) * i / nx
        for py in (y1, y2):
            o.append(cyl(f"fnc{px:.0f}_{py:.0f}", 0.07, h, px, py, 0, M['steelDk'], 6))
    for i in range(ny + 1):
        py = y1 + (y2 - y1) * i / ny
        for px in (x1, x2):
            o.append(cyl(f"fnc{px:.0f}_{py:.0f}", 0.07, h, px, py, 0, M['steelDk'], 6))
    for py in (y1, y2):
        o.append(box(f"fncp{py:.0f}", abs(x2 - x1), 0.05, h * 0.82, (x1 + x2) / 2, py, h * 0.55, M['fence']))
    for px in (x1, x2):
        o.append(box(f"fncq{px:.0f}", 0.05, abs(y2 - y1), h * 0.82, px, (y1 + y2) / 2, h * 0.55, M['fence']))
    return o


# ============================================================ 校园总平面
print("== 场地 ==")

# 城市地面（避免校园像一块悬浮的绿板）
push('city', [slab("city_gnd", 1400, 1400, -0.10, M['grassDk'], 0, 0, 0.6)])
push('city', [slab("city_roadS", 1400, 18, -0.02, M['asphalt'], 0, -222, 0.2)])
push('city', [slab("city_roadN", 1400, 16, -0.02, M['asphalt'], 0, 200, 0.2)])
push('city', [slab("city_roadW", 16, 1400, -0.02, M['asphalt'], -196, 0, 0.2)])
push('city', [slab("city_roadE", 16, 1400, -0.02, M['asphalt'], 196, 0, 0.2)])

# 校园绿地基底
push('ground', [slab("g_grass", 332, 320, 0.02, M['grass'], 0, 10, 0.10)])

# —— 校前广场（门外）
push('ground', [slab("g_fore", 168, 56, 0.06, M['pave'], 0, -180)])
push('ground', [slab("g_fore2", 120, 40, 0.07, M['paveWarm'], 0, -180)])
# 扇形放射纹（仅右侧 WY 岛背后，对应 frame_23/24 的铺装纹样）
for i in range(9):
    a = -math.pi / 2 + i * math.pi / 8
    push('ground', [box(f"rad{i}", 0.10, 17, 0.02, 50 + math.cos(a) * 9, -180 + math.sin(a) * 9,
                        0.09, M['paveDk'], 0, 0, a - math.pi / 2)])


def green_islands():
    """校前广场三绿岛（航拍 frame_23/24）：西椭圆 1963 / 中大圆池 / 东扇形 WY"""
    o = []
    # —— 西：椭圆绿岛 + 1963 植物字样
    o.append(cyl("giw_edge", 1.0, 0.26, -50, -180, 0.13, M['curb'], 40))
    o[-1].scale = (14.5, 9.5, 1.0)
    o.append(cyl("giw_g", 1.0, 0.30, -50, -180, 0.15, M['grass'], 40))
    o[-1].scale = (14.0, 9.0, 1.0)
    for c, dx in zip('1963', (-5.4, -1.8, 1.8, 5.4)):
        o.append(label(f"giw_t{c}", c, 4.2, -50 + dx, -180, 0.33, M['goldTxt'], 'S'))
    # —— 中：大圆环 + 深色中心池（航拍里是深色圆形）
    o.append(cyl("gic_edge", 14.0, 0.24, 0, -180, 0.13, M['curb'], 48))
    o.append(cyl("gic_g", 13.4, 0.28, 0, -180, 0.15, M['grass'], 48))
    o.append(cyl("gic_pool", 6.6, 0.12, 0, -180, 0.32, M['paveDk'], 40))
    o.append(cyl("gic_pool2", 6.1, 0.04, 0, -180, 0.39, M['water'], 40))
    for i in range(18):
        a = 2 * math.pi * i / 18
        o.append(sphere(f"gic_b{i}", 0.85, math.cos(a) * 9.6, -180 + math.sin(a) * 9.6, 0.62,
                        M['hedge'], 1.2, 1.1, 0.65, 7, 4))
    # —— 东：扇形绿雕 + WY 字样 + 白色立条
    o.append(cyl("gie_base", 1.0, 0.24, 50, -180, 0.13, M['curb'], 24))
    o[-1].scale = (13.0, 10.0, 1.0)
    o.append(cyl("gie_g", 1.0, 0.28, 50, -180, 0.15, M['grass'], 24))
    o[-1].scale = (12.5, 9.5, 1.0)
    o.append(label("gie_wy", "WY", 5.2, 50, -181, 0.33, M['goldTxt'], 'S'))
    o.append(box("gie_bar", 0.9, 1.0, 2.6, 62.5, -180, 1.50, M['white']))
    # 三个岛之间的矮绿篱带
    for x0 in (-25, 25):
        o.append(box(f"gi_h{x0}", 2.0, 7.0, 0.42, x0, -180, 0.21, M['hedge']))
    return o


push('ground', green_islands())
# 门前道路 + 斑马线
push('ground', [slab("g_approach", 22, 22, 0.05, M['road'], 0, -206)])
for i in range(9):
    push('ground', [box(f"zeb{i}", 1.0, 12, 0.02, -8 + i * 2.0, -196, 0.08, M['white'])])

# —— 校门
def gate():
    o = []
    gy = -152
    for sx in (-1, 1):
        o.append(box(f"gt_w{sx}", 44, 1.8, 4.6, sx * 37, gy, 2.3, M['wall']))
        o.append(box(f"gt_cap{sx}", 44.4, 2.2, 0.36, sx * 37, gy, 4.75, M['roof']))
        o.append(box(f"gt_plq{sx}", 12, 0.14, 1.15, sx * 34, gy - 1.0, 3.1, M['plaque']))
    o.append(box("gt_pL", 2.8, 2.8, 7.6, -14, gy, 3.8, M['wall']))
    o.append(box("gt_pR", 2.8, 2.8, 7.6, 14, gy, 3.8, M['wall']))
    o.append(box("gt_pcL", 3.2, 3.2, 0.34, -14, gy, 7.8, M['roof']))
    o.append(box("gt_pcR", 3.2, 3.2, 0.34, 14, gy, 7.8, M['roof']))
    o.append(box("gt_beam", 30, 2.0, 1.7, 0, gy, 7.1, M['wall']))
    o.append(box("gt_beamc", 30.6, 2.4, 0.34, 0, gy, 8.05, M['roof']))
    o.append(box("gt_name", 22, 0.20, 1.3, 0, gy - 1.15, 7.1, M['plaque']))
    o.append(label("gt_namet", "南昌市外国语学校", 1.15, 0, gy - 1.28, 7.1, M['goldTxt'], 'S'))
    o.append(label("gt_en", "NANCHANG FOREIGN LANGUAGE SCHOOL", 0.40, 0, gy - 1.28, 6.35, M['goldTxt'], 'S'))
    # 门卫室
    o.append(box("gt_guard", 9, 7, 3.8, -27, gy + 5.5, 1.9, M['wall']))
    o.append(box("gt_guardr", 9.8, 7.8, 0.32, -27, gy + 5.5, 3.95, M['roof']))
    o.append(box("gt_guardg", 7.4, 0.14, 1.9, -27, gy + 1.95, 2.40, M['glassLt']))
    # 道闸
    o.append(box("gt_arm", 6.5, 0.12, 0.12, -8, gy + 0.6, 1.15, M['red']))
    o.append(cyl("gt_armb", 0.22, 1.2, -11.2, gy + 0.6, 0, M['steelDk'], 8))
    return o

push('gate', gate())


def culture_wall(x, y, w=9.0):
    """校歌墙：影壁式矮墙 + 铜牌 + 五线谱意象装饰线"""
    o = [box(f"cw_b{x:.0f}", w, 0.9, 3.4, x, y, 1.70, M['wall3'])]
    o.append(box(f"cw_c{x:.0f}", w + 0.6, 1.15, 0.30, x, y, 3.50, M['roof']))
    o.append(box(f"cw_t{x:.0f}", w - 1.6, 1.16, 0.16, x, y - 0.50, 2.45, M['plaque']))
    o.append(label(f"cw_n{x:.0f}", "校歌《希望在召唤》", 0.62, x, y - 0.58, 2.45, M['goldTxt'], 'S'))
    # 五线谱装饰线（下段）
    for i in range(5):
        o.append(box(f"cw_l{i}_{x:.0f}", w - 2.2, 0.05, 0.05, x, y - 0.50, 0.94 + i * 0.125, M['white']))
    # 两侧石墩
    for s_ in (-1, 1):
        o.append(box(f"cw_s{s_}_{x:.0f}", 0.8, 1.3, 1.5, x + s_ * (w / 2 + 0.4), y, 0.75, M['wall']))
        o.append(box(f"cw_sc{s_}_{x:.0f}", 1.0, 1.5, 0.16, x + s_ * (w / 2 + 0.4), y, 1.56, M['roof']))
    return o


push('sign', culture_wall(34, -138, 9.0))

# —— 内广场
push('ground', [slab("g_plaza", 156, 74, 0.08, M['pave'], 0, -113)])
push('ground', [slab("g_plazaC", 62, 74, 0.09, M['paveWarm'], 0, -113)])
for i in range(1, 14):
    push('ground', [box(f"plx{i}", 0.16, 74, 0.02, -78 + i * 12, -113, 0.10, M['paveDk'])])
for i in range(1, 7):
    push('ground', [box(f"ply{i}", 156, 0.16, 0.02, 0, -150 + i * 11, 0.10, M['paveDk'])])

# 长条抬高花坛（内广场中轴，真实特征）
def long_bed(x, y, w, d, h=0.90):
    """内广场中轴的抬高花坛：石质边石 + 连续红叶/绿篱植物带"""
    o = [box(f"lbd_{x:.0f}", w, d, h, x, y, h / 2, M['paveDk']),
         box(f"lbdc_{x:.0f}", w + 0.5, d + 0.5, 0.16, x, y, h + 0.05, M['curb']),
         box(f"lbds_{x:.0f}", w - 1.4, d - 1.4, 0.14, x, y, h + 0.06, M['grassDk'])]
    # 密集灌木球带（红 + 绿），比色块更像真实花坛
    n = max(8, int(w / 1.25))
    for i in range(n):
        px = x - w / 2 + 1.2 + (w - 2.4) * i / max(1, n - 1)
        rr = 0.78 + random.uniform(-0.10, 0.10)
        o.append(sphere(f"lbr{i}_{x:.0f}", rr, px, y - d * 0.20, h + 0.34, M['hedgeRed'], 1.25, 1.15, 0.72, 7, 4))
    n2 = max(6, int(w / 2.2))
    for i in range(n2):
        px = x - w / 2 + 1.6 + (w - 3.2) * i / max(1, n2 - 1)
        o.append(sphere(f"lbg{i}_{x:.0f}", 0.70, px, y + d * 0.22, h + 0.30, M['hedge'], 1.2, 1.1, 0.75, 7, 4))
    n = max(3, int(w / 13))
    for i in range(n):
        px = x - w / 2 + w * (i + 0.5) / n
        o += tree(px, y - d * 0.02, 0.72, 0)
    return o

push('bed', long_bed(0, -112, 52, 11))

# 广场两侧树池花台 + 宣传栏
for i in range(5):
    yy = -142 + i * 15
    for sx in (-1, 1):
        xx = sx * 66
        push('hedge', [box(f"plb{sx}{i}", 10, 4.2, 0.45, xx, yy, 0.22, M['paveDk'])])
        push('hedge', [box(f"plh{sx}{i}", 9.2, 3.4, 0.60, xx, yy, 0.52, M['hedge'])])
        if i % 2 == 0:
            push('tree', tree(xx, yy, 1.15, i))

for sx in (-1, 1):
    px = sx * 52
    push('sign', [box(f"bbs{sx}", 7.2, 0.28, 2.0, px, -126, 1.6, M['plaque'])])
    push('sign', [box(f"bbsp{sx}", 7.6, 0.5, 0.22, px, -126, 2.7, M['steel']), 
                  box(f"bbsp2{sx}", 7.6, 0.5, 0.22, px, -126, 0.5, M['steel'])])
    for k in (-1, 1):
        push('sign', [cyl(f"bbsc{sx}{k}", 0.10, 2.8, px + k * 3.2, -126, 0, M['steelDk'], 6)])

# 旗杆
for i, sx in enumerate((-1, 0, 1)):
    push('flag', [cyl(f"pole{i}", 0.12, 16.5, -42 + sx * 3.4, -132, 0, M['steel'], 10)])
    push('flag', [box(f"flagc{i}", 0.06, 3.6, 2.4, -42 + sx * 3.4, -130.2, 15.0, M['red'])])
push('ground', [slab("g_flagbase", 16, 8, 0.22, M['paveDk'], -42, -132)])

# —— 中轴图书馆·综合楼
library("LIB", "LIB", 78, 24, 4, 0, -52, 4.6, "图书馆·综合楼", 13.0)

# 中轴拱门（frame_10：校园中轴的白色拱形门洞）
def axis_arch(x, y, w=18.0, h=6.6, rise=3.4):
    """中轴白色拱门：两柱 + 扁圆拱（拱在 x-z 平面，故绕 Y 轴旋转）"""
    o = []
    r = w / 2
    for sx in (-1, 1):
        o.append(box(f"ax_p{sx}", 1.7, 2.4, h, x + sx * r, y, h / 2, M['wall']))
        o.append(box(f"ax_pc{sx}", 2.3, 3.0, 0.32, x + sx * r, y, h + 0.16, M['frame']))
    n = 28
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        x0, z0 = x + math.cos(a0) * r, h + math.sin(a0) * rise
        x1, z1 = x + math.cos(a1) * r, h + math.sin(a1) * rise
        px, pz = (x0 + x1) / 2, (z0 + z1) / 2
        tx, tz = -math.sin(am) * r, math.cos(am) * rise
        ang = math.atan2(-tz, tx)          # 绕 Y 轴，使长边沿切线
        L = math.hypot(x1 - x0, z1 - z0)
        o.append(box(f"ax_a{i}", L + 0.18, 1.9, 0.55, px, y, pz, M['wall'], 0, 0, ang))
    o.append(box("ax_top", w + 3.0, 2.6, 0.34, x, y, h + rise + 0.45, M['roofLt']))
    return o

push('gate', axis_arch(0, -78))

# —— 入口广场两侧：综合楼（西）/ 光启大礼堂（东）
hall("HALL", "HAL", 46, 36, 13, 95, -96, "光启大礼堂")
teaching("ZH", "ZH", 24, 58, 5, -95, -113, 4.2, 'E', "综合楼")

# —— 教学区：四栋教学楼围合四个书香庭院
teaching("T01", "T01", 96, 20, 5, -100, 88, 4.1, 'S', "教学楼一")
teaching("T02", "T02", 96, 20, 5, -100, 24, 4.1, 'N', "教学楼二")
teaching("T03", "T03", 20, 48, 5, -152, 56, 4.1, 'E', "教学楼三")
teaching("T04", "T04", 20, 48, 5, -48, 56, 4.1, 'W', "教学楼四")

# —— 两栋实验楼
lab("L01", "L01", 56, 22, 5, -136, 0, 4.4, "实验楼一")
lab("L02", "L02", 56, 22, 5, -72, 0, 4.4, "实验楼二")

# —— 回廊（十字，连接四个庭院）
def corridor(nm, x1, y1, x2, y2, w=4.2, h=4.3):
    o = []
    if abs(y1 - y2) < 1e-3:
        L = abs(x2 - x1)
        o.append(box(nm + "_f", L, w, 0.30, (x1 + x2) / 2, y1, 0.30, M['pave']))
        o.append(box(nm + "_r", L, w + 1.0, 0.24, (x1 + x2) / 2, y1, h, M['soffit']))
        o.append(box(nm + "_r2", L, w * 0.5, 0.32, (x1 + x2) / 2, y1, h + 0.28, M['soffit']))
        for sy in (-1, 1):
            o.append(box(f"{nm}_ev{sy}", L, 0.32, 0.44, (x1 + x2) / 2, y1 + sy * (w / 2 + 0.26), h - 0.04, M['frame']))
        n = max(2, int(L / 4.5))
        for i in range(n + 1):
            px = x1 + L * i / n
            for sy in (-1, 1):
                o.append(box(f"{nm}_c{i}{sy}", 0.36, 0.36, h, px, y1 + sy * (w / 2 - 0.3), h / 2, M['frame']))
        for sy in (-1, 1):
            o.append(box(f"{nm}_rail{sy}", L, 0.12, 1.02, (x1 + x2) / 2, y1 + sy * (w / 2), 0.51, M['frame']))
            o.append(box(f"{nm}_railc{sy}", L, 0.20, 0.11, (x1 + x2) / 2, y1 + sy * (w / 2), 1.08, M['wood']))
    else:
        L = abs(y2 - y1)
        o.append(box(nm + "_f", w, L, 0.30, x1, (y1 + y2) / 2, 0.30, M['pave']))
        o.append(box(nm + "_r", w + 1.0, L, 0.24, x1, (y1 + y2) / 2, h, M['soffit']))
        o.append(box(nm + "_r2", w * 0.5, L, 0.32, x1, (y1 + y2) / 2, h + 0.28, M['soffit']))
        for sx in (-1, 1):
            o.append(box(f"{nm}_ev{sx}", 0.32, L, 0.44, x1 + sx * (w / 2 + 0.26), (y1 + y2) / 2, h - 0.04, M['frame']))
        n = max(2, int(L / 4.5))
        for i in range(n + 1):
            py = y1 + L * i / n
            for sx in (-1, 1):
                o.append(box(f"{nm}_c{i}{sx}", 0.36, 0.36, h, x1 + sx * (w / 2 - 0.3), py, h / 2, M['frame']))
        for sx in (-1, 1):
            o.append(box(f"{nm}_rail{sx}", 0.12, L, 1.02, x1 + sx * (w / 2), (y1 + y2) / 2, 0.51, M['frame']))
            o.append(box(f"{nm}_railc{sx}", 0.20, L, 0.11, x1 + sx * (w / 2), (y1 + y2) / 2, 1.08, M['wood']))
    return o

push('corr', corridor("cw", -143, 56, -57, 56))
push('corr', corridor("cn", -100, 33, -100, 79))


def moon_gate(x, y, face='E', r=2.2, H=5.6):
    """月亮门：留真洞口的墙体（两侧墙垛 + 上部过梁 + 圆形门套），可穿行"""
    o = []
    horiz = face in ('E', 'W')          # 墙体沿 y 方向延伸（横跨南北向道路）
    span = 7.0
    side = (span - 2 * (r + 0.30)) / 2  # 单侧墙垛长度
    for s_ in (-1, 1):
        if horiz:
            o.append(box(f"mg_w{s_}", 0.55, side, H, x, y + s_ * (span / 2 - side / 2), H / 2, M['wall']))
        else:
            o.append(box(f"mg_w{s_}", side, 0.55, H, x + s_ * (span / 2 - side / 2), y, H / 2, M['wall']))
    # 门洞以上过梁
    top_z = 2.55 + r + 0.30
    if horiz:
        o.append(box("mg_t", 0.55, 2 * (r + 0.30), H - top_z, x, y, top_z + (H - top_z) / 2, M['wall']))
    else:
        o.append(box("mg_t", 2 * (r + 0.30), 0.55, H - top_z, x, y, top_z + (H - top_z) / 2, M['wall']))
    # 圆形门套（两侧各一圈）
    for s_ in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=r + 0.06, minor_radius=0.16,
                                         major_segments=32, minor_segments=8,
                                         location=(x, y, 2.55))
        t = bpy.context.active_object
        t.name = f"mgr{s_}"
        if horiz:
            t.rotation_euler = (0, math.pi / 2, 0)
        t.location = (x + s_ * 0.36, y, 2.55) if horiz else (x, y + s_ * 0.36, 2.55)
        t.data.materials.append(M['wall3'])
        ALL.append(t)
        o.append(t)
    # 门额小匾 + 压顶
    if horiz:
        o.append(box("mg_cap", 0.80, span + 0.3, 0.16, x, y, H + 0.08, M['roof']))
    else:
        o.append(box("mg_cap", span + 0.3, 0.80, 0.16, x, y, H + 0.08, M['roof']))
    return o

push('corr', moon_gate(-100, 56, 'E'))

# 四个书香庭院：铺装 + 石桌石凳 + 读书角
def courtyard_pad(cx, cy, w=30, d=17.5):
    """书香庭院：白石铺装 + 卵形草坪岛 + 中央环形步道（航拍 frame_10/23 的真实形态）"""
    o = [slab(f"cyp{cx:.0f}{cy:.0f}", w, d, 0.10, M['pave'], cx, cy, 0.10)]
    # 铺装分格线（只画在草坪岛外侧，避免压在草坪上形成十字）
    for i in range(1, 6):
        half = w * 0.44
        sgn = -1 if (i - 3) < 0 else 1
        o.append(box(f"cypx{cx:.0f}{i}", 0.16, d * 0.30, 0.02,
                     cx + sgn * (w / 2 - w * 0.10), cy - d / 2 + (d * 0.15 if i % 2 else d * 0.85), 0.155, M['paveDk']))
    # 卵形草坪岛（压扁圆柱）+ 缘石
    o.append(cyl(f"cylo{cx:.0f}{cy:.0f}", 1.0, 0.20, cx, cy, 0.10, M['curb'], 36))
    o[-1].scale = (w * 0.44, d * 0.42, 1.0)
    o.append(cyl(f"cylg{cx:.0f}{cy:.0f}", 1.0, 0.24, cx, cy, 0.12, M['grass'], 36))
    o[-1].scale = (w * 0.44 - 0.4, d * 0.42 - 0.4, 1.0)
    # 岛内环形步道（一圈浅色环 + 环内草坪）
    o.append(cyl(f"cylr{cx:.0f}{cy:.0f}", 1.0, 0.06, cx, cy, 0.35, M['path'], 28))
    o[-1].scale = (6.2, 5.0, 1.0)
    o.append(cyl(f"cylr2{cx:.0f}{cy:.0f}", 1.0, 0.08, cx, cy, 0.36, M['grassDk'], 24))
    o[-1].scale = (4.4, 3.6, 1.0)
    # 岛上树与灌木
    o += tree(cx, cy, 0.95, 0)
    o += tree(cx - 5.6, cy - 2.2, 0.72, 1)
    o += tree(cx + 5.2, cy + 2.0, 0.68, 2)
    for i, ang in enumerate((0.4, 2.1, 3.6, 5.2)):
        o.append(sphere(f"cysh{cx:.0f}{i}", 0.85, cx + math.cos(ang) * 8.0, cy + math.sin(ang) * 5.6, 0.55,
                        M['hedge'], 1.25, 1.1, 0.6, 7, 4))
    # 角部石桌石凳
    for sx in (-1, 1):
        o.append(cyl(f"tab{cx:.0f}{sx}", 0.85, 0.76, cx + sx * (w * 0.40), cy - d * 0.34, 0.12, M['concrete'], 12))
        for i in range(3):
            a = i * 2 * math.pi / 3 + 0.4
            o.append(cyl(f"stl{cx:.0f}{sx}{i}", 0.28, 0.44, cx + sx * (w * 0.40) + math.cos(a) * 1.6,
                         cy - d * 0.34 + math.sin(a) * 1.6, 0.12, M['concrete'], 10))
    return o

for _cx, _cy in [(-124, 69.5), (-76, 69.5), (-124, 44)]:
    push('ground', courtyard_pad(_cx, _cy))
    push('bench', bench(_cx, _cy - 7.6, 0))

# —— 圆形下沉庭院（航拍 frame_11 的真实特征）
def sunken_court(x, y, r=9.0):
    o = []
    o.append(cyl(f"sc_o{x:.0f}", r + 4.2, 0.22, x, y, 0.10, M['pave'], 48))
    for i in range(4):
        o.append(cyl(f"sc_s{i}_{x:.0f}", r - i * 0.85, 0.26, x, y, 0.10 - i * 0.26 + 0.26 * i * 0, M['concrete'], 48))
    # 环形台阶（逐级下降）
    for i in range(5):
        o.append(cyl(f"sc_t{i}_{x:.0f}", r - i * 0.9, 0.22, x, y, -0.16 * i, M['paveDk'], 48))
    o.append(cyl(f"sc_f{x:.0f}", r - 4.5, 0.24, x, y, -0.80, M['paveWarm'], 48))
    # 中心树池 + 一棵树
    o.append(cyl(f"sc_pit{x:.0f}", 1.9, 0.5, x, y, -0.62, M['paveDk'], 24))
    o += tree(x, y, 0.95, 1)
    # 螺旋铺装（几条弧线示意）
    for i in range(3):
        o.append(cyl(f"sc_sp{i}_{x:.0f}", 2.9 + i * 1.6, 0.03, x, y, -0.55, M['pave'], 48))
    # 入口小桥 / 坡道
    o.append(box(f"sc_br{x:.0f}", 6.0, 3.2, 0.22, x, y - r + 0.5, 0.28, M['concrete']))
    for sx in (-1, 1):
        o.append(box(f"sc_rl{sx}_{x:.0f}", 6.0, 0.10, 0.9, x, y - r + 0.5 + sx * 1.5, 1.0, M['frame']))
    return o

push('courtY', sunken_court(-76, 44, 8.6))

# —— 水景庭院（假山石景 + 水池 + 小桥 + 亭）
def water_garden(x, y):
    """自然式水景：不规则水面 + 景石驳岸 + 木栈道 + 六角亭 + 睡莲（对应航拍 frame_19 的坡地水塘）"""
    o = []
    RX, RY, N = 13.5, 8.6, 46

    def rad(a):
        return 1.0 + 0.15 * math.sin(a * 3 + 0.6) + 0.085 * math.sin(a * 5 - 1.2) + 0.045 * math.sin(a * 7 + 2.4)

    def pt(a, k=1.0):
        r = rad(a) * k
        return x + math.cos(a) * RX * r, y + math.sin(a) * RY * r

    # 岸坡草地（水面外扩 1.35 倍）
    verts, faces = [], []
    verts.append((x, y, 0.30))
    for i in range(N):
        px, py = pt(2 * math.pi * i / N, 1.0)
        verts.append((px, py, 0.30))
    for i in range(N):
        verts.append((*pt(2 * math.pi * i / N, 1.42), 0.06))
    for i in range(N):
        faces.append((0, 1 + i, 1 + (i + 1) % N))
    for i in range(N):
        a0, a1 = 1 + i, 1 + (i + 1) % N
        b0, b1 = 1 + N + i, 1 + N + (i + 1) % N
        faces.append((a0, b0, b1, a1))
    mesh = bpy.data.meshes.new("wg_bankm")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = _link(mesh, "wg_bank", M['grassDk'])
    o.append(ob)
    # 水面
    verts, faces = [(x, y, 0.30)], []
    for i in range(N):
        verts.append((*pt(2 * math.pi * i / N, 1.0), 0.30))
    for i in range(N):
        faces.append((0, 1 + i, 1 + (i + 1) % N))
    mesh = bpy.data.meshes.new("wg_wm")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    o.append(_link(mesh, "wg_w", M['water']))
    # 景石驳岸（小体量景石密排，模拟自然石砌护岸）
    for i in range(40):
        a = 2 * math.pi * i / 40 + 0.04
        r = 1.0 + 0.02 * math.sin(i * 2.3)
        px, py = pt(a, r)
        sz = 0.34 + 0.20 * ((i * 7) % 5) / 4.0
        o.append(sphere(f"wg_rk{i}", sz, px, py, 0.08 + sz * 0.22, M['concrete'], 1.3, 1.05, 0.62, 6, 4))
    # 叠石假山（西岸主峰 + 次峰，控制在 1.5m 内）
    for i, (a, sz) in enumerate([(3.05, 1.45), (2.78, 1.05), (3.32, 0.95), (4.55, 0.85), (1.75, 0.70)]):
        px, py = pt(a, 0.92)
        o.append(sphere(f"wg_hill{i}", sz, px, py, sz * 0.34, M['concrete'], 1.2, 1.0, 0.80, 7, 4))
        o.append(sphere(f"wg_hillb{i}", sz * 0.52, px + 0.45, py - 0.45, sz * 0.62, M['concrete'], 1.1, 1.0, 0.88, 6, 4))
    # 睡莲
    for i, (a, k, r) in enumerate([(0.55, 0.55, 1.5), (1.35, 0.30, 1.1), (5.10, 0.60, 1.3),
                                    (2.20, 0.45, 1.0), (4.20, 0.70, 0.9)]):
        px, py = pt(a, k)
        o.append(cyl(f"wg_ly{i}", r, 0.03, px, py, 0.332, M['leaf'], 14))
        o.append(cyl(f"wg_lyb{i}", r * 0.26, 0.05, px + 0.25, py - 0.2, 0.345, M['white'], 8))
    # 木栈道（东岸伸入水面）+ 栏杆
    dx, dy = pt(6.0, 0.62)
    for i in range(7):
        o.append(box(f"wg_deck{i}", 1.5, 2.2, 0.12, dx + 1.1 - i * 1.5, dy, 0.40, M['wood']))
    for k in (-1, 1):
        o.append(box(f"wg_drail{k}", 10.4, 0.09, 0.09, dx - 3.4, dy + k * 1.05, 1.28, M['wood']))
        o.append(box(f"wg_drail2{k}", 10.4, 0.07, 0.07, dx - 3.4, dy + k * 1.05, 0.95, M['wood']))
        for i in range(6):
            o.append(box(f"wg_drp{k}{i}", 0.11, 0.11, 0.92, dx + 1.1 - i * 2.0, dy + k * 1.05, 0.84, M['wood']))
    # 六角亭（北岸高地）
    px, py = pt(1.62, 1.62)
    o.append(cyl(f"wg_plat{x:.0f}", 1.0, 0.40, px, py, 0.20, M['paveDk'], 6))
    o[-1].scale = (3.9, 3.9, 1.0)
    for i in range(6):
        a = i * math.pi / 3 + math.pi / 6
        o.append(cyl(f"wg_p{i}", 0.17, 3.34, px + math.cos(a) * 2.60, py + math.sin(a) * 2.60, 0.40, M['wood'], 8))
    for i in range(6):
        a = i * math.pi / 3 + math.pi / 6
        o.append(box(f"wg_se{i}", 1.4, 0.34, 0.10, px + math.cos(a) * 2.15, py + math.sin(a) * 2.15, 0.86, M['wood'], rz=-a))
    o.append(cyl("wg_eave", 1.0, 0.22, px, py, 3.78, M['roof'], 6))
    o[-1].scale = (4.35, 4.35, 1.0)
    o.append(cyl("wg_cone", 4.05, 1.55, px, py, 4.60, M['roof'], 6, 0.18))
    o.append(cyl("wg_ridge", 1.0, 0.10, px, py, 3.86, M['roofMetal'], 6))
    o[-1].scale = (4.45, 4.45, 1.0)
    o.append(cyl(f"wg_prc{x:.0f}", 0.20, 0.60, px, py, 4.72, M['goldTxt'], 8))
    o.append(sphere(f"wg_prs{x:.0f}", 0.22, px, py, 5.10, M['goldTxt'], 1, 1, 1, 8, 5))
    # 岸边灌木（自然化）
    for i in range(12):
        a = 2 * math.pi * i / 12 + 0.2
        px, py = pt(a, 1.48)
        o.append(sphere(f"wg_sh{i}", 0.80, px, py, 0.38, M['hedge'], 1.25, 1.1, 0.62, 6, 4))
    return o

push('water', water_garden(30, 52))

# —— 体育馆
gym("GYM", "GYM", 66, 48, 20, 108, 44, "体育馆")

# —— 球场群（粉红场地 + 青绿底色 + 围网）
push('court', court("CB1", 28, 2, 30, 17, M['courtR'], M['courtG']))
push('court', court("CB2", 28, 28, 30, 17, M['courtR'], M['courtG']))
push('court', court("CV1", 58, 4, 24, 15, M['courtG'], M['courtB']))
push('court', fence_rect(13, -6, 72, 38))

# —— 400 米跑道
push('track', track(74, 114, 78, 46.5))

# —— 生活区：食堂 + 两栋宿舍
canteen("CAN", "CAN", 44, 28, 9.4, -30, 140, "食堂")
dorm("D01", "D01", 20, 40, 7, -132, 140, 3.2, "宿舍楼一")
dorm("D02", "D02", 20, 40, 7, -78, 140, 3.2, "宿舍楼二")

# ============================================================ 道路
push('road', [slab("r_a", 332, 10, 0.06, M['road'], 0, -74, 0.16)])
push('road', [slab("r_b", 136, 9, 0.06, M['road'], -98, 8, 0.16)])
push('road', [slab("r_c", 126, 9, 0.06, M['road'], -103, 102, 0.16)])
push('road', [slab("r_d", 9, 176, 0.06, M['road'], -32, 14, 0.16)])
push('road', [slab("r_e", 9, 144, 0.06, M['road'], 20, 2, 0.16)])
push('road', [slab("r_f", 146, 8, 0.06, M['road'], 93, 70, 0.16)])
push('road', [slab("r_g", 9, 140, 0.06, M['road'], 166, -4, 0.16)])
# 路面标线
for i in range(11):
    push('road', [box(f"rm{i}", 3.2, 0.24, 0.02, -160 + i * 32, -74, 0.20, M['white'])])
for i in range(6):
    push('road', [box(f"rmd{i}", 0.24, 3.2, 0.02, -32, -60 + i * 30, 0.20, M['white'])])
# 路缘石
for seg in [(-166, -79, 166, -79), (-166, -69, 166, -69), (-166, 12.5, -30, 12.5),
            (-166, 3.5, -30, 3.5), (-166, 106.5, -40, 106.5), (-166, 97.5, -40, 97.5)]:
    push('curb', curbs_along(*seg))
# 人行步道
push('path', [slab("p_axis", 7.0, 74, 0.09, M['path'], 0, -113, 0.10)])
push('path', [slab("p_teach", 4.0, 46, 0.09, M['path'], -100, 56, 0.10)])
push('path', [slab("p_court", 86, 4.0, 0.09, M['path'], -100, 56, 0.10)])
push('path', [slab("p_walk1", 4.0, 60, 0.09, M['path'], 0, -18, 0.10)])

# ============================================================ 植被
print("== 植被 ==")
push('tree', tree_line(-72, -158, -15, -158, 5, 1.0, 1, 0.3))       # 门外行道树（西）
push('tree', tree_line(15, -158, 72, -158, 5, 1.0, 1, 0.3))         # 门外行道树（东）
push('tree', tree_line(-104, -150, -104, -78, 6, 1.0, 2))           # 广场西
push('tree', tree_line(104, -150, 104, -78, 6, 1.0, 0))            # 广场东
push('tree', tree_line(-74, -86, 74, -86, 9, 0.95, 1))             # 广场北缘
push('tree', tree_line(-160, 150, 150, 150, 14, 1.15, 0, 0.6))     # 北侧防风林
push('tree', tree_line(-166, -150, -166, 150, 12, 1.0, 2, 0.5))    # 西边界
push('tree', tree_line(166, -150, 166, 150, 12, 1.0, 1, 0.5))      # 东边界
push('tree', tree_line(-170, -196, 170, -196, 12, 1.1, 0, 0.6))    # 校前道路
# 四个书香庭院
for cx, cy in [(-124, 70), (-76, 70), (-124, 42), (-76, 42)]:
    push('tree', tree(cx - 8, cy + 6, 1.05, 1))
    push('tree', tree(cx + 9, cy - 5, 0.92, 0))
    push('tree', tree(cx + 3, cy + 9, 0.85, 2))
# 教学区周边
push('tree', tree_line(-166, 96, -36, 96, 12, 0.95, 1))
push('tree', tree_line(-166, 16, -36, 16, 12, 0.95, 0))
push('tree', tree_line(-36, 20, -36, 96, 6, 0.9, 2))
# 实验楼周边
push('tree', tree_line(-160, 20, -40, 20, 10, 1.0, 1))
# 生活区
push('tree', tree_line(-160, 118, -100, 118, 6, 0.95, 0))
push('tree', tree_line(-166, 104, -166, 164, 5, 0.95, 2))
# 运动区
push('tree', tree_line(-8, 176, 170, 176, 14, 1.1, 1, 0.5))
push('tree', tree_line(-8, 68, 24, 68, 5, 0.9, 0))
push('tree', tree_line(76, -60, 76, -14, 4, 0.9, 2))
push('tree', tree_line(140, -110, 140, -78, 4, 0.9, 0))

# 灌木绿篱（沿主路与广场边）
for y in range(-146, -78, 6):
    push('hedge', shrub(-83, y, 1.1, y % 12 == 0, 0.85))
    push('hedge', shrub(83, y, 1.1, y % 12 == 6, 0.85))
for x in range(-70, 72, 7):
    push('hedge', shrub(x, -80, 1.0, x % 14 == 0, 0.8))
for x in range(-160, -40, 8):
    push('hedge', shrub(x, 96, 1.0, x % 16 == 0, 0.8))
    push('hedge', shrub(x, 16, 1.0, x % 16 == 8, 0.8))

# ============================================================ 街道家具
print("== 街道家具 ==")
# 庭院灯
for y in range(-146, -74, 20):
    push('lamp', lamp(-11.5, y))
    push('lamp', lamp(11.5, y + 10))
for x in range(-70, 72, 22):
    push('lamp', lamp(x, -82))
for cx, cy in [(-124, 70), (-76, 70), (-124, 42), (-76, 42)]:
    push('lamp', lamp(cx, cy + 3))
for y in range(20, 100, 22):
    push('lamp', lamp(-34.5, y))
    push('lamp', lamp(22.5, y))
for i in range(8):
    push('lamp', lamp(-160 + i * 36, 70))
for i in range(7):
    push('lamp', lamp(-6 + i * 26, 72))

# 长椅 + 垃圾桶
for x in (-40, -18, 18, 40):
    push('bench', bench(x, -122, 0)); push('bench', bench(x, -102, math.pi))
    push('bin', bin_(x + 3, -122))
for cx, cy in [(-124, 70), (-76, 70), (-124, 42), (-76, 42)]:
    push('bench', bench(cx + 4, cy, 0)); push('bench', bench(cx - 4, cy + 6, math.pi))
for i in range(4):
    push('bench', bench(-100 + i * 14, 58.5, 0))
for i in range(3):
    push('bench', bench(30 + i * 12, 66, 0)); push('bin', bin_(32 + i * 12, 66))

# 导视牌
push('sign', signpost(-16, -84, "教学区 · 图书馆"))
push('sign', signpost(24, -84, "体育馆 · 运动场"))
push('sign', signpost(-34, 20, "实验楼 · 教学楼"))
push('sign', signpost(58, -60, "光启大礼堂"))

# 隔离柱（校门内）
for i in range(11):
    push('bollard', bollard(-10 + i * 2.0, -148))

# 停车位 + 车
push('ground', [slab("g_park", 34, 16, 0.05, M['roadLt'], 138, -132)])
for i in range(6):
    push('curb', [box(f"pk{i}", 0.14, 15, 0.10, 124 + i * 5.4, -132, 0.05, M['white'])])
push('car', car(127, -132, 0, M['white']))
push('car', car(138, -132, 0, M['steelDk']))
push('car', car(149, -132, 0, M['blue']))

# 井盖
for x, y in [(-30, -120), (18, -90), (-36, 40), (30, 40), (100, 90), (-120, 10)]:
    push('mh', manhole(x, y))

# 校训石 + 办学理念
push('monu', [box("motto", 9.5, 1.3, 2.9, 66, -140, 1.45, M['concrete'])])
push('monu', [label("mottot", "明德敬业　正己立人", 0.62, 66, -140.72, 1.55, M['goldTxt'], 'S')])
push('monu', [box("idea", 12, 0.9, 2.4, -66, -140, 1.20, M['concrete'])])
push('monu', [label("ideat", "让视野更宽　与世界更近", 0.52, -66, -140.52, 1.30, M['goldTxt'], 'S')])

# ============================================================ 北侧高铁高架
print("== 高铁 ==")
def rail(y=176):
    o = [box("rl_deck", 460, 13, 1.6, 0, y, 10.4, M['concrete']),
         box("rl_deck2", 460, 11, 0.7, 0, y, 11.4, M['roadLt'])]
    for i in range(-8, 9):
        o.append(box(f"rl_p{i}", 3.2, 3.4, 10.4, i * 28, y, 5.2, M['concrete']))
        o.append(box(f"rl_pc{i}", 4.0, 4.2, 0.5, i * 28, y, 10.1, M['concrete']))
    for sx in (-1, 1):
        o.append(box(f"rl_r{sx}", 460, 0.18, 0.45, 0, y + sx * 3.4, 12.0, M['steel']))
        o.append(box(f"rl_w{sx}", 460, 0.12, 1.4, 0, y + sx * 4.6, 12.6, M['steel']))
    # 列车
    for i in range(8):
        o.append(box(f"train{i}", 24, 3.1, 3.4, -120 + i * 25.5, y, 13.9, M['white']))
        o.append(box(f"traing{i}", 24, 3.15, 1.0, -120 + i * 25.5, y, 14.9, M['glass']))
        o.append(box(f"trainb{i}", 24, 3.2, 0.30, -120 + i * 25.5, y, 12.55, M['blue']))
    return o

push('rail', rail(176))

# ============================================================ 城市背景
def tower(prefix, i, x, y, w, d, h):
    o = [box(f"{prefix}{i}", w, d, h, x, y, h / 2, M['wall3'])]
    nb = max(2, int(w / 6))
    for k in range(nb):
        px = x - w * 0.42 + w * 0.84 * k / max(1, nb - 1)
        o.append(box(f"{prefix}{i}_win{k}", 0.9, d + 0.12, h * 0.82, px, y, h * 0.52, M['glass']))
    o.append(box(f"{prefix}{i}_top", w + 0.8, d + 0.8, 0.8, x, y, h + 0.3, M['roofLt']))
    return o

for i in range(14):
    push('city', tower("bg", i, -200 + i * 32 + random.uniform(-5, 5),
                       315 + random.uniform(-22, 22), random.uniform(18, 26),
                       random.uniform(16, 24), random.uniform(38, 74)))
for i in range(9):
    push('city', tower("bgw", i, -290 + random.uniform(-12, 12), -120 + i * 44,
                       random.uniform(16, 24), random.uniform(16, 22), random.uniform(40, 80)))
    push('city', tower("bge", i, 290 + random.uniform(-12, 12), -120 + i * 44,
                       random.uniform(16, 24), random.uniform(16, 22), random.uniform(40, 80)))

# ============================================================ 围墙
def wall_run(name, x1, y1, x2, y2, h=2.4):
    o = []
    if abs(y1 - y2) < 1e-3:
        L = abs(x2 - x1)
        o.append(box(name + "_w", L, 0.7, h, (x1 + x2) / 2, y1, h / 2, M['wall2']))
        o.append(box(name + "_c", L, 1.0, 0.24, (x1 + x2) / 2, y1, h + 0.12, M['roof']))
        n = max(1, int(L / 9))
        for i in range(n + 1):
            o.append(box(f"{name}_p{i}", 0.8, 1.0, h + 0.5, x1 + L * i / n, y1, (h + 0.5) / 2, M['wall']))
    else:
        L = abs(y2 - y1)
        o.append(box(name + "_w", 0.7, L, h, x1, (y1 + y2) / 2, h / 2, M['wall2']))
        o.append(box(name + "_c", 1.0, L, 0.24, x1, (y1 + y2) / 2, h + 0.12, M['roof']))
        n = max(1, int(L / 9))
        for i in range(n + 1):
            o.append(box(f"{name}_p{i}", 1.0, 0.8, h + 0.5, x1, y1 + L * i / n, (h + 0.5) / 2, M['wall']))
    return o

push('wall', wall_run("wW", -166, -150, -166, 166))
# 东门开口 y=32..52（通向运动区），北门开口 x=-24..-4
push('wall', wall_run("wE1", 166, -150, 166, 30))
push('wall', wall_run("wE2", 166, 54, 166, 166))
push('wall', wall_run("wN1", -166, 166, -26, 166))
push('wall', wall_run("wN2", -2, 166, 166, 166))

def side_gate(x, y, face='E'):
    """侧门：双柱 + 门头 + 校名小牌（东门/北门）"""
    o = []
    horiz = face == 'E'
    span = 20
    for s_ in (-1, 1):
        if horiz:
            o.append(box(f"sg_p{s_}", 1.6, 2.6, 4.8, x, y + s_ * span / 2, 2.4, M['wall']))
            o.append(box(f"sg_pc{s_}", 2.2, 3.0, 0.32, x, y + s_ * span / 2, 4.95, M['roof']))
        else:
            o.append(box(f"sg_p{s_}", 2.6, 1.6, 4.8, x + s_ * span / 2, y, 2.4, M['wall']))
            o.append(box(f"sg_pc{s_}", 3.0, 2.2, 0.32, x + s_ * span / 2, y, 4.95, M['roof']))
    if horiz:
        o.append(box("sg_b", 1.2, span + 3, 0.9, x, y, 5.4, M['frame']))
    else:
        o.append(box("sg_b", span + 3, 1.2, 0.9, x, y, 5.4, M['frame']))
    return o

push('gate', side_gate(166, 42, 'E'))
push('gate', side_gate(-14, 166, 'N'))
push('wall', wall_run("wS1", -166, -150, -14, -150))
push('wall', wall_run("wS2", 14, -150, 166, -150))

# ============================================================ 合并 & 导出
print("== 合并 ==")
bpy.ops.object.select_all(action='DESELECT')
for g, objs in list(G.items()):
    if not objs:
        continue
    ob = join(objs, "site_" + g)
    if ob:
        ob["group"] = g
print("objects:", len(bpy.data.objects))

# 三角面统计
tris = 0
for o in bpy.data.objects:
    if o.type == 'MESH':
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
print("triangles:", tris)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "campus.blend"))

glb = os.path.join(OUT, "campus.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_apply=True,
                          export_yup=True, export_extras=True, use_selection=False)
print("exported", glb, os.path.getsize(glb) if os.path.exists(glb) else -1)

# meta：给前端小地图与介绍卡用（glTF 坐标：x=x, z=-y）
meta = dict(
    name="南昌市外国语学校 · 九龙湖校区",
    buildings=[dict(id=b['id'], name=b['name'], x=b['x'], z=-b['y'],
                    w=b['w'], d=b['d'], h=b['h'], kind=b['kind']) for b in BUILDINGS],
)
with open(os.path.join(OUT, "campus_meta.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=1)
print("meta written", len(BUILDINGS), "buildings")
