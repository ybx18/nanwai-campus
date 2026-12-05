# -*- coding: utf-8 -*-
"""
南昌市外国语学校 九龙湖校区（高中部）· 第三代参数化重建
Blender 4.5 无头运行： blender -b --python build_v3.py

设计原则（与 v2 的根本区别）
------------------------------------------------------------------
1. 墙体不再是"一块 box 再往上贴东西"，而是**真实开洞的墙板**：
      上下横带（厚 t=0.32）+ 竖向墙垛 + 退进 0.25 的玻璃 + 内芯实体
   洞口是真的洞，玻璃缩在里面，阴影是自己长出来的，不存在"贴图感"。
2. 屋顶是**封闭实体挤出**（五边形截面沿屋脊拉伸），端头由拉伸端盖自动封闭，
   不再需要 tri_wall 打补丁，因此也不会有补丁与墙体之间的缝。
3. 屋面光伏按**坡面法线**贴放（绕 X 轴旋转 atan(h/D)），不再是悬空的平板。
4. 所有实体网格生成后统一 `recalc_face_normals`，杜绝反面导致的黑面。
5. 场景构建完成后跑 `check_overlaps()`，用 AABB 交叉检测报告体量互相插入，
   把"穿模"变成可验证的数字而不是靠眼睛猜。
6. 材质降低饱和度、拉开明度层次（白墙 ≠ 混凝土 ≠ 石材），
   水面改为不透明深色低粗糙度，不再出现发光玻璃穹顶。

坐标：Blender Z-up，X 东、Y 北，单位米。导出 glTF(+Y up) 后 z = -y。
"""
import bpy
import bmesh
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


# 明度层次：墙(亮) > 石材(中) > 勒脚(暗) ；蓝顶是唯一的强色，不与其他色抢
M = {
    'wall':     mat('wall',     (0.882, 0.872, 0.845), 0.92),
    'wall2':    mat('wall2',    (0.800, 0.792, 0.768), 0.92),
    'wall3':    mat('wall3',    (0.610, 0.605, 0.588), 0.93),
    'trim':     mat('trim',     (0.948, 0.944, 0.928), 0.78),
    'frameDk':  mat('frameDk',  (0.150, 0.165, 0.180), 0.60, 0.30),
    'glass':    mat('glass',    (0.082, 0.116, 0.138), 0.10, 0.72),
    'glassLt':  mat('glassLt',  (0.290, 0.400, 0.450), 0.08, 0.55),
    'glassGrn': mat('glassGrn', (0.120, 0.230, 0.215), 0.07, 0.70),
    'blueRoof': mat('blueRoof', (0.145, 0.355, 0.660), 0.50, 0.12),
    'roof':     mat('roof',     (0.115, 0.132, 0.150), 0.62, 0.15),
    'roofLt':   mat('roofLt',   (0.660, 0.672, 0.678), 0.55, 0.18),
    'metalRoof': mat('metalRoof', (0.560, 0.585, 0.605), 0.42, 0.55),
    'solar':    mat('solar',    (0.030, 0.045, 0.085), 0.28, 0.30),
    'stone':    mat('stone',    (0.540, 0.532, 0.512), 0.94),
    'stoneLt':  mat('stoneLt',  (0.700, 0.692, 0.668), 0.94),
    'pave':     mat('pave',     (0.672, 0.660, 0.632), 0.95),
    'paveDk':   mat('paveDk',   (0.470, 0.462, 0.445), 0.95),
    'road':     mat('road',     (0.950, 0.955, 0.960), 0.94),
    'roadLn':   mat('roadLn',   (0.850, 0.845, 0.820), 0.90),
    'grass':    mat('grass',    (0.300, 0.432, 0.196), 0.96),
    'grassDk':  mat('grassDk',  (0.208, 0.330, 0.142), 0.96),
    'hedge':    mat('hedge',    (0.148, 0.288, 0.118), 0.94),
    'track':    mat('track',    (0.930, 0.905, 0.890), 0.90),
    'turf':     mat('turf',     (0.128, 0.372, 0.168), 0.94),
    'turfDk':   mat('turfDk',   (0.098, 0.300, 0.132), 0.94),
    'courtB':   mat('courtB',   (0.105, 0.345, 0.420), 0.88),
    'courtR':   mat('courtR',   (0.640, 0.248, 0.238), 0.88),
    'water':    mat('water',    (0.062, 0.148, 0.158), 0.34, 0.00),
    'bank':     mat('bank',     (0.395, 0.388, 0.366), 0.95),
    'steel':    mat('steel',    (0.545, 0.568, 0.592), 0.42, 0.78),
    'steelDk':  mat('steelDk',  (0.300, 0.318, 0.336), 0.46, 0.70),
    'trunk':    mat('trunk',    (0.212, 0.158, 0.108), 0.94),
    'leaf':     mat('leaf',     (0.132, 0.300, 0.122), 0.93),
    'leaf2':    mat('leaf2',    (0.178, 0.362, 0.140), 0.93),
    'leaf3':    mat('leaf3',    (0.098, 0.246, 0.106), 0.93),
    'white':    mat('white',    (0.952, 0.948, 0.934), 0.74),
    'plaque':   mat('plaque',   (0.130, 0.132, 0.128), 0.58, 0.12),
    'gold':     mat('gold',     (0.780, 0.615, 0.285), 0.42, 0.35),
    'red':      mat('red',      (0.520, 0.085, 0.082), 0.78),
    'lampGlow': mat('lampGlow', (1.000, 0.930, 0.760), 0.20, 0.0, 1.0, (1.0, 0.90, 0.68), 3.0),
    'dark':     mat('dark',     (0.105, 0.112, 0.120), 0.82),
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


def _recalc(mesh):
    """统一重算法线朝外，避免反面被背面剔除后出现黑洞"""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def box(name, sx, sy, sz, x, y, z, m, rz=0.0, rx=0.0, ry=0.0):
    """长方体；z 为中心高度"""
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


def cyl(name, r, h, x, y, z, m, seg=16, r2=None):
    """圆柱 / 圆台；z 为底面高度"""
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


def sphere(name, r, x, y, z, m, sx=1.0, sy=1.0, sz=1.0, seg=12, ring=8):
    """球 / 椭球——缩放直接烘进顶点，**不再改 object.scale**（v2 湖面事故根因）"""
    mesh = bpy.data.meshes.new(name)
    verts, faces = [], []
    for j in range(ring + 1):
        phi = math.pi * j / ring
        for i in range(seg):
            th = 2 * math.pi * i / seg
            verts.append((r * sx * math.sin(phi) * math.cos(th),
                          r * sy * math.sin(phi) * math.sin(th),
                          r * sz * math.cos(phi)))
    for j in range(ring):
        for i in range(seg):
            a = j * seg + i
            b = j * seg + (i + 1) % seg
            c = (j + 1) * seg + (i + 1) % seg
            d = (j + 1) * seg + i
            faces.append((a, b, c, d))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    _recalc(mesh)
    ob = _link(mesh, name, m)
    ob.location = (x, y, z)
    return ob


def extrude(name, pts, axis, a0, a1, x, y, m, base=0.0):
    """2D 闭合截面沿轴拉伸（端头自动封闭）
       axis='x' → pts 为 (y,z)，沿 x 从 a0 到 a1
       axis='y' → pts 为 (x,z)，沿 y 从 a0 到 a1
       base: 整体 z 偏移"""
    n = len(pts)
    verts = []
    for a in (a0, a1):
        for (u, v) in pts:
            if axis == 'x':
                verts.append((a, u, v + base))
            else:
                verts.append((u, a, v + base))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    _recalc(mesh)
    ob = _link(mesh, name, m)
    ob.location = (x, y, 0)
    return ob


def disc(name, cx, cy, a, b, z0, z1, m, seg=56):
    """椭圆台（湖面、绿岛、圆形铺装）"""
    mesh = bpy.data.meshes.new(name)
    verts, faces = [], []
    for i in range(seg):
        t = 2 * math.pi * i / seg
        verts.append((cx + math.cos(t) * a, cy + math.sin(t) * b, z0))
    for i in range(seg):
        t = 2 * math.pi * i / seg
        verts.append((cx + math.cos(t) * a, cy + math.sin(t) * b, z1))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((i, j, seg + j, seg + i))
    faces.append(tuple(range(seg - 1, -1, -1)))
    faces.append(tuple(range(seg, seg * 2)))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    _recalc(mesh)
    return _link(mesh, name, m)


def ring_pts(name, outer, inner, z0, z1, m):
    """任意闭合多边形环带（跑道、圆形标线）"""
    n = len(outer)
    verts = ([(px, py, z1) for px, py in outer] + [(px, py, z1) for px, py in inner] +
             [(px, py, z0) for px, py in outer] + [(px, py, z0) for px, py in inner])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))                      # 顶面
        faces.append((2 * n + i, 3 * n + i, 3 * n + j, 2 * n + j))  # 底面
        faces.append((i, 2 * n + i, 2 * n + j, j))              # 外侧面
        faces.append((n + j, 3 * n + j, 3 * n + i, n + i))      # 内侧面
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    _recalc(mesh)
    return _link(mesh, name, m)


def capsule(cx, cy, L, r, seg=24):
    """标准跑道胶囊轮廓：两段直道 + 两个半圆"""
    pts = []
    hx = L / 2
    for i in range(seg // 2 + 1):           # 东端半圆 (-90°→+90°)
        a = -math.pi / 2 + math.pi * i / (seg // 2)
        pts.append((cx + hx + math.cos(a) * r, cy + math.sin(a) * r))
    for i in range(seg // 2 + 1):           # 西端半圆 (+90°→+270°)
        a = math.pi / 2 + math.pi * i / (seg // 2)
        pts.append((cx - hx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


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
    """贴墙字：先竖起来（绕 X 轴 90°）再绕 Z 转朝向"""
    rz = {'S': 0.0, 'N': math.pi, 'E': math.pi / 2, 'W': -math.pi / 2}[face]
    return text3d(nm, txt, size, x, y, z, m, rz=rz, rx=math.pi / 2)


def join(objs, name):
    """合并；先给每个对象 apply 掉旋转，再 join，避免主动对象变换污染整体"""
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


# ============================================================ 立面系统（核心）
SIDES = {'S': (0.0, -1.0), 'N': (0.0, 1.0), 'E': (1.0, 0.0), 'W': (-1.0, 0.0)}
WALL_T = 0.34          # 墙厚：也是窗洞的进深
GLASS_INSET = 0.26     # 玻璃凹进外表面的距离


def _face(x, y, w, d, side):
    nx, ny = SIDES[side]
    if side in ('S', 'N'):
        return x, y + ny * d / 2, w, nx, ny, True
    return x + nx * w / 2, y, d, nx, ny, False


def facade(objs, nm, x, y, w, d, side, floors, fh,
           sill=0.90, head=0.55, bay=7.2, pier=0.50,
           glass=None, pier_m=None, first_sill=None):
    """
    在指定立面**真实开窗**：
      · 每层 = 下横带（窗台墙）+ 上横带（过梁墙）+ 中间退进的玻璃
      · 竖向墙垛按 bay 等分，把通长窗带切成一个个窗洞
      · 四边各退 t，转角由 corner_cols() 收头，绝不互相插入
    """
    glass = glass or M['glass']
    t = WALL_T
    cx, cy, L, nx, ny, horiz = _face(x, y, w, d, side)
    Lw = L - 2 * t                      # 参与立面的净长度
    # 横带的进深中心：外表面 -t/2
    k = -t / 2
    n = max(1, int(round(Lw / bay)))
    step = (Lw - pier) / n               # 每个开间的净宽
    n_open = n + 1                       # 墙垛数量（含两端）

    for f in range(floors):
        z0 = f * fh
        s = sill if (f > 0 or first_sill is None) else first_sill
        # 下横带
        hs = s
        if horiz:
            objs.append(box(f"{nm}{side}_s{f}", Lw, t, hs,
                            cx + nx * k, cy + ny * k, z0 + hs / 2, M['wall']))
        else:
            objs.append(box(f"{nm}{side}_s{f}", t, Lw, hs,
                            cx + nx * k, cy + ny * k, z0 + hs / 2, M['wall']))
        # 上横带
        hh = fh - s - (fh - s - head if head < fh - s else 0)
        hh = head
        if horiz:
            objs.append(box(f"{nm}{side}_h{f}", Lw, t, hh,
                            cx + nx * k, cy + ny * k, z0 + fh - hh / 2, M['wall']))
        else:
            objs.append(box(f"{nm}{side}_h{f}", t, Lw, hh,
                            cx + nx * k, cy + ny * k, z0 + fh - hh / 2, M['wall']))
        # 玻璃（退进 GLASS_INSET）
        gh = fh - s - hh
        gz = z0 + s + gh / 2
        gi = -(t - 0.06)
        if horiz:
            objs.append(box(f"{nm}{side}_g{f}", Lw, 0.06, gh,
                            cx + nx * gi, cy + ny * gi, gz, glass))
        else:
            objs.append(box(f"{nm}{side}_g{f}", 0.06, Lw, gh,
                            cx + nx * gi, cy + ny * gi, gz, glass))

    # 竖向墙垛（贯通全高，比横带再外挑 0.04，形成竖向阴影缝）
    pm = pier_m or M['wall']
    pt = t + 0.08
    for i in range(n_open):
        off = -Lw / 2 + (pier / 2 if i == 0 else 0) + (Lw - pier) * i / n
        if i == 0:
            off = -Lw / 2 + pier / 2
        elif i == n_open - 1:
            off = Lw / 2 - pier / 2
        # 墙垛与墙板同心（外表面平齐 + 内外各露 0.04），不是缩在墙里面
        if horiz:
            objs.append(box(f"{nm}{side}_p{i}", pier, pt, floors * fh,
                            cx + off, cy - ny * (t / 2), floors * fh / 2, pm))
        else:
            objs.append(box(f"{nm}{side}_p{i}", pt, pier, floors * fh,
                            cx - nx * (t / 2), cy + off, floors * fh / 2, pm))


def corner_cols(objs, nm, x, y, w, d, h, size=0.62, m=None):
    """四角壁柱：把四个立面的收头包住，避免相邻墙面互相插入"""
    m = m or M['wall']
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(box(f"{nm}_cc{sx}{sy}", size, size, h,
                            x + sx * (w / 2 - size / 2), y + sy * (d / 2 - size / 2),
                            h / 2, m))


def plinth(objs, nm, x, y, w, d, h=0.95, m=None):
    """勒脚：外扩 0.10，压住墙脚，避免"盒子漂在草地上" """
    m = m or M['wall3']
    objs.append(box(f"{nm}_pl", w + 0.20, d + 0.20, h, x, y, h / 2, m))


def parapet(objs, nm, x, y, w, d, z, h=1.05, m=None):
    """女儿墙：四面独立，转角留 0.24 不搭接"""
    t = 0.24
    m = m or M['trim']
    objs.append(box(f"{nm}_ppS", w - 2 * t, t, h, x, y - d / 2 + t / 2, z + h / 2, m))
    objs.append(box(f"{nm}_ppN", w - 2 * t, t, h, x, y + d / 2 - t / 2, z + h / 2, m))
    objs.append(box(f"{nm}_ppW", t, d - 2 * t, h, x - w / 2 + t / 2, y, z + h / 2, m))
    objs.append(box(f"{nm}_ppE", t, d - 2 * t, h, x + w / 2 - t / 2, y, z + h / 2, m))
    objs.append(box(f"{nm}_ppc", w + 0.06, d + 0.06, 0.09, x, y, z + h + 0.045, M['stoneLt']))


def roof_gable(objs, nm, w, d, x, y, z, h, m=None, over=0.85, along='x', thick=0.26):
    """封闭实体双坡屋顶：五边形截面沿屋脊拉伸，端头由端盖封闭"""
    m = m or M['blueRoof']
    if along == 'x':
        D, W = d / 2 + over, w / 2 + over
        pts = [(-D, 0.0), (0.0, h), (D, 0.0), (D, -thick), (-D, -thick)]
        objs.append(extrude(f"{nm}_rf", pts, 'x', -W, W, x, y, m, base=z))
        objs.append(box(f"{nm}_rdg", 2 * W + 0.10, 0.42, 0.20, x, y, z + h + 0.02, M['frameDk']))
    else:
        D, W = w / 2 + over, d / 2 + over
        pts = [(-D, 0.0), (0.0, h), (D, 0.0), (D, -thick), (-D, -thick)]
        objs.append(extrude(f"{nm}_rf", pts, 'y', -W, W, x, y, m, base=z))
        objs.append(box(f"{nm}_rdg", 0.42, 2 * W + 0.10, 0.20, x, y, z + h + 0.02, M['frameDk']))


def roof_hip(objs, nm, w, d, x, y, z, h, m=None, over=0.7, ridge_f=0.34):
    """四坡屋顶（体育馆大跨用），封闭实体"""
    m = m or M['metalRoof']
    W, D = w / 2 + over, d / 2 + over
    rl = w * ridge_f
    v = [(W, D, 0), (-W, D, 0), (-W, -D, 0), (W, -D, 0),
         (rl, 0, h), (-rl, 0, h)]
    f = [(0, 1, 5, 4), (3, 2, 5, 4), (1, 2, 5), (0, 4, 3), (0, 3, 2, 1)]
    mesh = bpy.data.meshes.new(nm + "_rf")
    mesh.from_pydata([(px, py, pz + z) for px, py, pz in v], [], f)   # 局部坐标
    mesh.update()
    _recalc(mesh)
    ob = _link(mesh, nm + "_rf", m)
    ob.location = (x, y, 0)
    objs.append(ob)


def solar(objs, nm, w, d, x, y, z_eave, h, over=0.85, rows=2, cols=5, pad=1.6):
    """屋面光伏：按坡面倾角贴放，完全贴合坡面，不再悬空"""
    D = d / 2 + over
    ang = math.atan2(h, D)
    total = 2 * (w / 2 + over) - pad * 2
    nmod = max(4, int(total / 9.0))          # 每块组件约 9m，中间留缝
    mw = total / nmod - 0.55
    for sgn in (-1, 1):
        for r in range(rows):
            fy = 0.28 + 0.36 * r
            yc = y + sgn * D * (1 - fy)          # 必须叠加建筑自身的 y
            zc = z_eave + h * fy + 0.14 / math.cos(ang)
            for k in range(nmod):
                px = x - total / 2 + (total / nmod) * (k + 0.5)
                objs.append(box(f"{nm}_pv{sgn}{r}{k}", mw, D * 0.26, 0.07,
                                px, yc, zc, M['solar'], rx=-sgn * ang))


def ac_units(objs, nm, x, y, w, d, side, floors, fh, every=2):
    """空调机位：外挑挂板 + 机体，整体在墙面之外"""
    cx, cy, L, nx, ny, horiz = _face(x, y, w, d, side)
    n = max(1, int(L / 4.0))
    for f in range(1, floors):
        if f % every:
            continue
        for i in range(n):
            if (i + f) % 2:
                continue
            t = -L / 2 + L * (i + 0.5) / n
            z = f * fh + 0.95
            if horiz:
                objs.append(box(f"{nm}_ac{f}_{i}", 1.30, 0.62, 0.14,
                                cx + t, cy + ny * 0.33, z - 0.44, M['steelDk']))
                objs.append(box(f"{nm}_acu{f}_{i}", 1.05, 0.50, 0.70,
                                cx + t, cy + ny * 0.36, z, M['steel']))
            else:
                objs.append(box(f"{nm}_ac{f}_{i}", 0.62, 1.30, 0.14,
                                cx + nx * 0.33, cy + t, z - 0.44, M['steelDk']))
                objs.append(box(f"{nm}_acu{f}_{i}", 0.50, 1.05, 0.70,
                                cx + nx * 0.36, cy + t, z, M['steel']))


def downpipes(objs, nm, x, y, w, d, h):
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(cyl(f"{nm}_dp{sx}{sy}", 0.09, h, x + sx * (w / 2 - 0.55),
                            y + sy * (d / 2 - 0.55), 0, M['steelDk'], 8))


def signboard(objs, nm, txt, x, y, z, wdt=7.5, face='S'):
    """楼名标牌：深色底板 + 金字，底板比字大一圈"""
    s = -1 if face == 'S' else 1
    objs.append(box(f"{nm}_sb", wdt, 0.14, 1.10, x, y + s * 0.07, z, M['plaque']))
    objs.append(label(f"{nm}_sbt", txt, 0.78, x, y + s * 0.16, z, M['gold'], face))


# ============================================================ 建筑原型
BUILDINGS = []


def teaching(nm, bid, w, d, floors, x, y, fh=4.20, name_cn='', entry='S',
             gallery_side=None, pv=True, roof_m=None):
    """教学楼：白墙 + 每层真实开洞的横窗 + 亮蓝双坡屋顶 + 屋面光伏"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.05)
    corner_cols(o, nm, x, y, w, d, h)
    plinth(o, nm, x, y, w, d, 0.95)
    # 层间线脚
    for f in range(1, floors):
        o.append(box(f"{nm}_cl{f}", w + 0.26, d + 0.26, 0.20, x, y, f * fh, M['trim']))
    ac_units(o, nm, x, y, w, d, 'N' if entry == 'S' else 'S', floors, fh)
    downpipes(o, nm, x, y, w, d, h)
    o.append(box(nm + "_cor", w + 0.62, d + 0.62, 0.34, x, y, h + 0.05, M['trim']))
    rh = min(5.6, d * 0.30 + 1.0)
    roof_gable(o, nm, w, d, x, y, h + 0.22, rh, roof_m or M['blueRoof'], 0.85, 'x')
    if pv:
        solar(o, nm, w, d, x, y, h + 0.22, rh, 0.85, 2, 5)
    # 入口门斗
    s = -1 if entry == 'S' else 1
    pw = min(w * 0.40, 15.0)
    o.append(box(f"{nm}_po", pw, 2.6, 3.9, x, y + s * (d / 2 + 1.0), 1.95, M['wall']))
    o.append(box(f"{nm}_por", pw + 0.60, 3.2, 0.30, x, y + s * (d / 2 + 1.1), 4.05, M['trim']))
    o.append(box(f"{nm}_pog", pw * 0.72, 0.10, 2.9, x, y + s * (d / 2 + 2.32), 1.55, M['glassLt']))
    for i in range(4):
        o.append(box(f"{nm}_pom{i}", 0.10, 0.16, 2.9,
                     x - pw * 0.36 + pw * 0.24 * i, y + s * (d / 2 + 2.38), 1.55, M['frameDk']))
    for i in range(3):
        o.append(box(f"{nm}_st{i}", pw + 2.0, 0.42, 0.17,
                     x, y + s * (d / 2 + 2.6 + i * 0.42), 0.085 + i * 0.17, M['stoneLt']))
    if name_cn:
        signboard(o, nm, name_cn, x, y + s * (d / 2 + 0.10), 4.78,
                  min(w * 0.34, 8.0), 'S' if entry == 'S' else 'N')
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=x, z=-y, w=w, d=d,
                          h=h + rh, floors=floors, kind='teaching'))
    return ob


def admin(nm, bid, w, d, floors, x, y, fh=4.6, name_cn='行政楼 · 图书馆'):
    """行政楼 / 图书馆：三层、大台阶、四柱门廊，二层为通高玻璃"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.85, sill=1.05,
               bay=6.4, glass=M['glassLt'] if side == 'S' else M['glass'])
    corner_cols(o, nm, x, y, w, d, h, 0.72)
    plinth(o, nm, x, y, w, d, 1.05)
    for f in range(1, floors):
        o.append(box(f"{nm}_cl{f}", w + 0.30, d + 0.30, 0.24, x, y, f * fh, M['trim']))
    # 顶部：檐口 + 女儿墙 + 中央坡顶小体量（图书馆中庭）
    o.append(box(nm + "_cor", w + 0.75, d + 0.75, 0.42, x, y, h + 0.06, M['trim']))
    parapet(o, nm, x, y, w + 0.75, d + 0.75, h + 0.42, 1.15)
    o.append(box(nm + "_atc", w * 0.30, d * 0.55, 2.4, x, y + d * 0.10, h + 1.6, M['glassGrn']))
    o.append(box(nm + "_atcr", w * 0.30 + 0.5, d * 0.55 + 0.5, 0.24, x, y + d * 0.10, h + 2.9, M['trim']))
    # 大台阶（南向，逐级退台）
    for i in range(6):
        o.append(box(f"{nm}_st{i}", 30.0, 0.62, 0.22,
                     x, y - d / 2 - 2.0 - i * 0.62, 0.11 + i * 0.22, M['stoneLt']))
    # 门廊四柱 + 雨棚
    o.append(box(nm + "_can", 30.0, 6.9, 0.42, x, y - d / 2 - 3.4, 9.6, M['trim']))
    for i in range(4):
        o.append(cyl(f"{nm}_col{i}", 0.62, 9.4, x - 10.5 + 7.0 * i,
                     y - d / 2 - 5.4, 0, M['trim'], 16))
    # 门厅通高玻璃
    o.append(box(nm + "_lb", 22.0, 0.12, 8.6, x, y - d / 2 - 0.04, 5.2, M['glassLt']))
    for i in range(9):
        o.append(box(f"{nm}_lbm{i}", 0.14, 0.20, 8.6, x - 11.0 + 22.0 * i / 8,
                     y - d / 2 - 0.10, 5.2, M['frameDk']))
    for i in range(3):
        o.append(box(f"{nm}_lbt{i}", 22.0, 0.18, 0.12, x, y - d / 2 - 0.10, 2.4 + i * 2.5, M['frameDk']))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 11.35, min(w * 0.30, 14.0), 'S')
    downpipes(o, nm, x, y, w, d, h)
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + 1.6, floors=floors, kind='admin'))
    return ob


def dorm(nm, bid, w, d, floors, x, y, fh=3.15, name_cn='宿舍楼'):
    """宿舍：7 层、南向阳台、楼梯间凸出、屋顶水箱 + 太阳能热水器"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, sill=1.15, head=0.45,
               bay=4.6, pier=0.46, first_sill=1.15)
    corner_cols(o, nm, x, y, w, d, h, 0.56)
    plinth(o, nm, x, y, w, d, 0.85, M['stone'])
    for f in range(1, floors):
        o.append(box(f"{nm}_cl{f}", w + 0.20, d + 0.20, 0.16, x, y, f * fh, M['trim']))
    # 南向阳台：楼板 + 栏板，挂在墙外
    for f in range(1, floors):
        z = f * fh
        o.append(box(f"{nm}_bs{f}", w * 0.84, 1.35, 0.16, x, y - d / 2 - 0.67, z + 0.08, M['stoneLt']))
        o.append(box(f"{nm}_br{f}", w * 0.84, 0.10, 1.02, x, y - d / 2 - 1.30, z + 0.60, M['trim']))
        for i in range(2):
            o.append(box(f"{nm}_bp{f}{i}", 0.34, 0.34, fh, x - w * 0.20 + w * 0.40 * i,
                         y - d / 2 - 1.10, z + fh / 2, M['wall']))
    # 楼梯间凸出（北侧）
    o.append(box(nm + "_stair", 4.4, 1.4, h + 3.6, x + w * 0.22, y + d / 2 + 0.7, (h + 3.6) / 2, M['wall']))
    o.append(box(nm + "_stairg", 2.4, 0.10, h * 0.72, x + w * 0.22, y + d / 2 + 1.42, h * 0.36 + 1.2, M['glass']))
    o.append(box(nm + "_cor", w + 0.55, d + 0.55, 0.34, x, y, h + 0.02, M['trim']))
    parapet(o, nm, x, y, w + 0.55, d + 0.55, h + 0.34, 1.05)
    # 屋顶设备
    for i in range(2):
        o.append(cyl(f"{nm}_tk{i}", 1.42, 2.0, x - 3.0 + i * 6.0, y - d * 0.18, h + 0.34, M['steel'], 14))
        o.append(box(f"{nm}_tkc{i}", 3.0, 3.0, 0.14, x - 3.0 + i * 6.0, y - d * 0.18, h + 0.38, M['steelDk']))
    for i in range(3):
        o.append(box(f"{nm}_shw{i}", 2.4, 1.5, 0.10, x - 4.0 + i * 4.4, y + d * 0.20,
                     h + 1.30, M['solar'], rx=0.62))
        o.append(box(f"{nm}_shwl{i}", 0.10, 0.10, 1.30, x - 4.0 + i * 4.4, y + d * 0.20 + 0.5, h + 0.65, M['steelDk']))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 5.15, 5.6, 'S')
    downpipes(o, nm, x, y, w, d, h)
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + 3.6, floors=floors, kind='dorm'))
    return ob


def canteen(nm, bid, w, d, x, y, name_cn='食堂'):
    """食堂：两层、通高玻璃、金属平屋面 + 排烟井"""
    o = []
    h = 9.6
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, 2, h / 2, sill=1.30, head=0.70,
               bay=5.4, first_sill=1.55, glass=M['glassLt'])
    corner_cols(o, nm, x, y, w, d, h, 0.64)
    plinth(o, nm, x, y, w, d, 1.15, M['stone'])
    o.append(box(nm + "_cor", w + 0.60, d + 0.60, 0.38, x, y, h + 0.04, M['trim']))
    o.append(box(nm + "_rf", w + 0.9, d + 0.9, 0.40, x, y, h + 0.42, M['metalRoof']))
    for i in range(5):
        o.append(box(f"{nm}_sm{i}", w + 0.9, 0.06, 0.05, x, y - d * 0.42 + d * 0.84 * i / 4, h + 0.64, M['steelDk']))
    for i in range(2):
        o.append(box(f"{nm}_exh{i}", 1.6, 1.6, 3.2, x - w * 0.24 + i * 8.0, y + d * 0.20, h + 2.2, M['steel']))
    # 入口雨棚
    o.append(box(nm + "_can", min(w * 0.6, 22), 3.6, 0.32, x, y - d / 2 - 1.6, 4.6, M['trim']))
    for i in range(3):
        o.append(cyl(f"{nm}_cp{i}", 0.20, 4.6, x - 8.0 + 8.0 * i, y - d / 2 - 2.9, 0, M['steel'], 10))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 5.95, 5.6, 'S')
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d, h=h + 4, floors=2, kind='canteen'))
    return ob


def gym(nm, bid, w, d, x, y, name_cn='体育馆'):
    """体育馆：大跨四坡金属屋面 + 通高玻璃基座 + 屋顶机组"""
    o = []
    hw = 11.5
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, hw, x, y, hw / 2, M['wall2']))
    # 体育馆以实墙为主，只在高处开一条高侧窗；底层另设一段基座玻璃（放在门厅一侧）
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, 1, hw, sill=6.30, head=1.15,
               bay=5.2, pier=0.44, glass=M['glassLt'], first_sill=6.30)
    corner_cols(o, nm, x, y, w, d, hw, 0.60)
    plinth(o, nm, x, y, w, d, 1.20, M['stone'])
    o.append(box(nm + "_cor", w + 0.70, d + 0.70, 0.45, x, y, hw + 0.06, M['trim']))
    roof_hip(o, nm, w, d, x, y, hw + 0.30, 4.4, M['metalRoof'], 0.75, 0.30)
    for i in range(9):
        o.append(box(f"{nm}_sm{i}", w * 0.94, 0.07, 0.05, x, y - d * 0.44 + d * 0.88 * i / 8, hw + 0.52, M['steelDk']))
    for i in range(3):
        o.append(box(f"{nm}_rtu{i}", 6.0, 3.4, 2.0, x - 15 + i * 15, y + d * 0.16, hw + 2.4, M['steel']))
    o.append(box(nm + "_basegl", 30.0, 0.12, 4.8, x, y - d / 2 - 0.04, 2.6, M['glassLt']))
    for i in range(9):
        o.append(box(f"{nm}_bgm{i}", 0.14, 0.20, 4.8, x - 15.0 + 30.0 * i / 8,
                     y - d / 2 - 0.10, 2.6, M['frameDk']))
    o.append(box(nm + "_can", 22.0, 4.6, 0.40, x, y - d / 2 - 2.0, 6.4, M['trim']))
    for i in range(4):
        o.append(cyl(f"{nm}_cp{i}", 0.26, 6.4, x - 7.5 + 5.0 * i, y - d / 2 - 3.9, 0, M['steel'], 12))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 6.25, 8.0, 'S')
    downpipes(o, nm, x, y, w, d, hw)
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d, h=hw + 4.4, floors=2, kind='gym'))
    return ob


def hall(nm, bid, w, d, x, y, name_cn='光启大礼堂'):
    """大礼堂：白墙 + 二层通长玻璃 + 深灰双坡顶 + 红柱雨棚"""
    o = []
    h = 15.0
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N'):
        facade(o, nm, x, y, w, d, side, 3, h / 3, sill=1.10, head=0.75,
               bay=6.0, pier=0.55, glass=M['glassLt'], first_sill=1.10)
    for side in ('E', 'W'):
        facade(o, nm, x, y, w, d, side, 3, h / 3, sill=1.40, head=0.80,
               bay=5.6, pier=0.55, glass=M['glass'])
    corner_cols(o, nm, x, y, w, d, h, 0.82)
    plinth(o, nm, x, y, w, d, 1.25, M['stoneLt'])
    o.append(box(nm + "_cor", w + 0.85, d + 0.85, 0.44, x, y, h + 0.06, M['trim']))
    roof_gable(o, nm, w, d, x, y, h + 0.28, 5.6, M['roof'], 1.15, 'x')
    # 入口：台阶 + 大雨棚 + 红柱
    for i in range(5):
        o.append(box(f"{nm}_st{i}", 20.0, 0.60, 0.20, x, y - d / 2 - 0.30 - i * 0.60, 0.10 + i * 0.20, M['stoneLt']))
    o.append(box(nm + "_can", 22.0, 5.7, 0.36, x, y - d / 2 - 2.8, 5.2, M['trim']))
    for i in range(2):
        o.append(box(f"{nm}_rp{i}", 0.60, 0.60, 11.0, x - 8.6 + 17.2 * i, y - d / 2 - 4.9, 5.5, M['red']))
    o.append(box(nm + "_dg", 20.0, 0.12, 4.6, x, y - d / 2 - 0.04, 2.6, M['glassLt']))
    for i in range(7):
        o.append(box(f"{nm}_dgm{i}", 0.14, 0.20, 4.6, x - 10.0 + 20.0 * i / 6, y - d / 2 - 0.10, 2.6, M['frameDk']))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 7.55, 11.0, 'S')
    downpipes(o, nm, x, y, w, d, h)
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d, h=h + 5.6, floors=3, kind='hall'))
    return ob


def lab(nm, bid, w, d, floors, x, y, fh=4.4, name_cn='实验楼'):
    """实验楼：平屋顶 + 屋面机组 + 排风立管"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.05, bay=6.6)
    corner_cols(o, nm, x, y, w, d, h)
    plinth(o, nm, x, y, w, d, 0.95)
    for f in range(1, floors):
        o.append(box(f"{nm}_cl{f}", w + 0.24, d + 0.24, 0.20, x, y, f * fh, M['trim']))
    ac_units(o, nm, x, y, w, d, 'E', floors, fh)
    downpipes(o, nm, x, y, w, d, h)
    o.append(box(nm + "_rf", w + 0.55, d + 0.55, 0.42, x, y, h + 0.21, M['roofLt']))
    parapet(o, nm, x, y, w + 0.55, d + 0.55, h + 0.42, 1.20)
    for i in range(3):
        o.append(box(f"{nm}_ahu{i}", 3.6, 2.4, 1.7, x - w * 0.25 + i * 6.6, y + d * 0.14, h + 1.28, M['steel']))
        o.append(cyl(f"{nm}_vt{i}", 0.40, 1.9, x - w * 0.25 + i * 6.6 + 1.35, y - d * 0.20, h + 0.44, M['steelDk'], 10))
    o.append(box(nm + "_can", min(w * 0.45, 17), 3.4, 0.28, x, y - d / 2 - 1.6, 4.30, M['trim']))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 4.70, 6.2, 'S')
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d, h=h + 1.2, floors=floors, kind='lab'))
    return ob


# ============================================================ 场地：校门
def gate(y):
    """校门：白色门楼 + 左侧灰石门房 + 右侧毛石墙 + 东端钟楼 + 伸缩门"""
    o = []
    # 门楼：两根边垛 + 中间门垛 + 过梁，中间是真的门洞（能看穿到广场）
    OPW, LIN = 8.4, 6.0                    # 门洞净宽 / 过梁底标高
    for nm, px, pw in (("L", -17.8, 8.4), ("M", 0.0, 8.4), ("R", 17.8, 8.4)):
        o.append(box(f"gt_pier{nm}", pw, 3.2, LIN, px, y, LIN / 2, M['white']))
        o.append(box(f"gt_pp{nm}", pw + 0.6, 3.6, 1.0, px, y, 0.5, M['stoneLt']))
        o.append(box(f"gt_pc{nm}", pw + 0.30, 3.5, 0.22, px, y, LIN - 0.10, M['trim']))
    o.append(box("gt_lintel", 44.0, 3.2, 1.4, 0, y, LIN + 0.7, M['white']))
    o.append(box("gt_cap", 45.4, 4.0, 0.55, 0, y, LIN + 1.4 + 0.27, M['trim']))
    o.append(box("gt_fascia", 44.2, 0.12, 1.4, 0, y - 1.66, LIN + 0.7, M['stoneLt']))
    # 伸缩门：只做半开的一扇，留在门洞里而不是当面板贴上去
    for i, sx in enumerate((-8.6, 8.6)):
        for k in range(6):
            o.append(cyl(f"gt_bar{i}{k}", 0.05, 4.6, sx + (k - 2.5) * 0.62, y - 1.2, 0.5, M['steel'], 6))
        o.append(box(f"gt_bart{i}", 3.8, 0.10, 0.10, sx, y - 1.2, 5.05, M['steel']))
    # 校名
    o.append(label("gt_name", "南昌市外国语学校", 1.85, 0, y - 1.68, LIN + 0.95, M['gold'], 'S'))
    o.append(label("gt_name2", "NANCHANG FOREIGN LANGUAGE SCHOOL", 0.46,
                   0, y - 1.68, LIN + 0.05, M['gold'], 'S'))
    # 左侧门房（灰石）
    o.append(box("gth", 8.4, 7.0, 4.2, -27.0, y - 1.2, 2.1, M['stone']))
    o.append(box("gth_r", 9.2, 7.8, 0.4, -27.0, y - 1.2, 4.4, M['stoneLt']))
    o.append(box("gth_w", 5.6, 0.16, 1.7, -27.0, y - 4.72, 2.5, M['glass']))
    o.append(box("gth_wr", 6.2, 0.30, 0.20, -27.0, y - 4.80, 3.45, M['trim']))
    # 右侧毛石墙
    o.append(box("gtw", 26.0, 1.1, 2.9, 37.0, y, 1.45, M['stone']))
    o.append(box("gtwc", 26.4, 1.5, 0.24, 37.0, y, 2.95, M['stoneLt']))
    # 东端钟楼
    o.append(box("gtt", 3.4, 3.4, 13.0, 51.5, y, 6.5, M['white']))
    o.append(box("gtt_c", 4.2, 4.2, 0.5, 51.5, y, 13.2, M['trim']))
    o.append(box("gtt_gl", 0.14, 2.4, 2.4, 51.5 - 1.72, y, 10.4, M['dark']))
    o.append(box("gtt_gl2", 0.14, 2.4, 2.4, 51.5 + 1.72, y, 10.4, M['dark']))
    for nm, px, py in (("S", 51.5, y - 1.74), ("N", 51.5, y + 1.74)):
        o.append(cyl(f"gt_dial{nm}", 1.10, 0.10, px, py, 12.0, M['white'], 20))
        o.append(box(f"gt_h1{nm}", 0.07, 0.05, 0.78, px, py - 0.06 if nm == "S" else py + 0.06, 12.42, M['dark']))
        o.append(box(f"gt_h2{nm}", 0.60, 0.05, 0.07, px, py - 0.06 if nm == "S" else py + 0.06, 12.0, M['dark']))
    # 伸缩门轨道
    o.append(box("gt_rail", 30.0, 0.30, 0.14, 0, y - 5.4, 0.07, M['steelDk']))
    return join(o, "GATE")


# ============================================================ 场地：广场
def plaza():
    o = []
    # 中轴铺装
    o.append(box("pz_main", 44.0, 96.0, 0.12, 0, -116.0, 0.06, M['pave']))
    o.append(box("pz_edgeW", 0.55, 96.0, 0.20, -22.0, -116.0, 0.10, M['stoneLt']))
    o.append(box("pz_edgeE", 0.55, 96.0, 0.20, 22.0, -116.0, 0.10, M['stoneLt']))
    # 中央大圆岛（绿篱拼 WELCOME）
    o.append(disc("pz_isA", 0, -124.0, 15.5, 15.5, 0.0, 0.34, M['stoneLt'], 48))
    o.append(disc("pz_isA1", 0, -124.0, 14.4, 14.4, 0.34, 0.44, M['grassDk'], 48))
    o.append(disc("pz_isA2", 0, -124.0, 11.4, 11.4, 0.44, 0.50, M['hedge'], 44))
    o.append(disc("pz_isA3", 0, -124.0, 7.6, 7.6, 0.50, 0.56, M['grass'], 40))
    o.append(label("pz_wel", "WELCOME", 2.5, 0, -125.4, 0.62, M['white'], 'S'))
    # 小圆岛（WY）
    o.append(disc("pz_isB", -30.0, -120.0, 8.6, 8.6, 0.0, 0.32, M['stoneLt'], 40))
    o.append(disc("pz_isB1", -30.0, -120.0, 7.8, 7.8, 0.32, 0.42, M['grassDk'], 40))
    o.append(disc("pz_isB2", -30.0, -120.0, 6.4, 6.4, 0.42, 0.48, M['hedge'], 36))
    o.append(label("pz_wy", "WY", 3.0, -30.0, -120.0, 0.54, M['white'], 'S'))
    # 校训墙
    o.append(box("pz_tw", 15.0, 0.60, 3.4, 34.0, -104.0, 1.70, M['white']))
    o.append(box("pz_twc", 15.6, 0.95, 0.26, 34.0, -104.0, 3.52, M['stoneLt']))
    o.append(box("pz_twp", 15.9, 1.20, 0.30, 34.0, -104.0, 0.15, M['stoneLt']))
    o.append(label("pz_mt", "明德敬业　正己立人", 0.98, 34.0, -104.34, 2.10, M['gold'], 'S'))
    # I ❤ NCFLS
    o.append(box("pz_il", 13.0, 2.4, 0.34, 0, -152.0, 0.20, M['stoneLt']))
    o.append(box("pz_ilp", 13.4, 2.8, 0.22, 0, -152.0, 0.11, M['paveDk']))
    o.append(label("pz_il_t", "I", 3.2, -4.8, -153.0, 1.35, M['white'], 'S'))
    o.append(sphere("pz_il_h", 1.32, -1.4, -153.0, 1.30, M['red'], 1.16, 0.5, 1.0, 14, 10))
    o.append(label("pz_il_n", "NCFLS", 2.7, 4.8, -153.0, 1.30, M['white'], 'S'))
    # 旗杆
    for i, xx in enumerate((-33.0, -29.4, -25.8)):
        o.append(cyl(f"pz_flag{i}", 0.10, 13.0, xx, -150.0, 0, M['steel'], 8))
        o.append(box(f"pz_fl{i}", 0.05, 1.9, 1.25, xx + 0.05, -150.95, 11.75,
                     M['red'] if i == 0 else M['white']))
        o.append(disc(f"pz_fb{i}", xx, -150.0, 0.65, 0.65, 0, 0.42, M['stoneLt'], 18))
    # 挡车球
    for i in range(7):
        o.append(sphere(f"pz_ball{i}", 0.46, -9.0 + 3.0 * i, -172.0, 0.46, M['stoneLt'], 1, 1, 1, 12, 9))
    # 两侧行道灯
    for i in range(5):
        for sx in (-1, 1):
            yy = -168 + 22 * i
            o.append(cyl(f"pz_lp{sx}{i}", 0.10, 4.6, sx * 20.4, yy, 0, M['steelDk'], 8))
            o.append(box(f"pz_lh{sx}{i}", 0.55, 0.55, 0.42, sx * 20.4, yy, 4.75, M['lampGlow']))
    return join(o, "PLAZA")


# ============================================================ 场地：运动区
def track(cx, cy):
    """标准 400 米跑道：直道 84m + 弯道半径 36.5m，八道"""
    o = []
    L = 84.0
    r_in, r_out = 36.5, 46.3
    o.append(ring_pts("tr_pad", capsule(cx, cy, L, r_out + 3.4), capsule(cx, cy, L, r_out),
                      0.0, 0.10, M['grassDk']))
    o.append(ring_pts("tr_lane", capsule(cx, cy, L, r_out), capsule(cx, cy, L, r_in),
                      0.0, 0.13, M['track']))
    o.append(box("tr_field", L, 2 * r_in, 0.10, cx, cy, 0.06, M['turf']))
    o.append(disc("tr_fw", cx - L / 2, cy, r_in, r_in, 0.0, 0.11, M['turf'], 44))
    o.append(disc("tr_fe", cx + L / 2, cy, r_in, r_in, 0.0, 0.11, M['turf'], 44))
    for i in range(1, 8):
        r = r_in + (r_out - r_in) * i / 8
        o.append(ring_pts(f"tr_ln{i}", capsule(cx, cy, L, r + 0.055),
                          capsule(cx, cy, L, r - 0.055), 0.13, 0.145, M['white']))
    # 足球场标线
    o.append(box("tr_mid", 0.12, 2 * r_in * 0.96, 0.015, cx, cy, 0.115, M['white']))
    o.append(ring_pts("tr_circle", capsule(cx, cy, 0.2, 9.15), capsule(cx, cy, 0.2, 8.95),
                      0.11, 0.125, M['white']))
    for sx in (-1, 1):
        o.append(box(f"tr_box{sx}", 0.12, 40.3, 0.015, cx + sx * (L / 2 + r_in - 16.5), cy, 0.115, M['white']))
        o.append(box(f"tr_goal{sx}", 0.12, 7.32, 0.015, cx + sx * (L / 2 + r_in - 0.4), cy, 0.115, M['white']))
        # 球门
        o.append(box(f"tr_gp{sx}", 0.16, 7.32, 0.12, cx + sx * (L / 2 + r_in + 1.2), cy, 2.44, M['white']))
        for sy in (-1, 1):
            o.append(box(f"tr_gu{sx}{sy}", 0.16, 0.16, 2.44,
                         cx + sx * (L / 2 + r_in + 1.2), cy + sy * 3.66, 1.22, M['white']))
    # 东侧看台（四级，朝西）。北侧留给围墙与道路，避免体量撞出围界
    sx0 = cx + L / 2 + r_out + 6.4
    for i in range(4):
        o.append(box(f"tr_stand{i}", 1.9, 92.0, 0.56, sx0 + i * 1.9, cy,
                     0.28 + i * 0.56, M['stoneLt']))
    o.append(box("tr_stback", 0.50, 92.0, 2.9, sx0 + 4 * 1.9 + 0.25, cy, 1.45, M['wall3']))
    o.append(box("tr_stair", 7.9, 3.2, 0.30, sx0 + 3.8, cy - 47.6, 1.60, M['stoneLt']))
    # 场地围网（东西两侧短段）
    for i in range(2):
        o.append(box(f"tr_fence{i}", 0.06, 2 * (r_out + 3.4), 2.2,
                     cx + (1 if i else -1) * (L / 2 + r_out + 3.4), cy, 1.10, M['steelDk']))
    return join(o, "TRACK")


def courts(cx, cy):
    """4 片室外篮球场：蓝绿地面 + 砖红内场 + 围网"""
    o = []
    cw, cd, gap = 30.0, 19.0, 3.4
    for ix in range(2):
        for iy in range(2):
            x = cx + (ix - 0.5) * (cw + gap)
            y = cy + (iy - 0.5) * (cd + gap)
            o.append(box(f"ct_s{ix}{iy}", cw, cd, 0.12, x, y, 0.06, M['courtB']))
            o.append(box(f"ct_i{ix}{iy}", cw - 9.0, cd - 7.0, 0.015, x, y, 0.128, M['courtR']))
            o.append(box(f"ct_m{ix}{iy}", 0.10, cd - 3.2, 0.015, x, y, 0.132, M['white']))
            o.append(ring_pts(f"ct_c{ix}{iy}", capsule(x, y, 0.2, 2.4), capsule(x, y, 0.2, 2.25),
                              0.128, 0.138, M['white']))
            for sx in (-1, 1):
                o.append(box(f"ct_b{ix}{iy}{sx}", 0.10, 4.6, 0.015,
                             x + sx * (cw / 2 - 4.5), y, 0.132, M['white']))
                o.append(cyl(f"ct_ho{ix}{iy}{sx}", 0.26, 3.05, x + sx * (cw / 2 - 1.2), y, 0, M['steel'], 10))
                o.append(box(f"ct_bk{ix}{iy}{sx}", 0.12, 1.8, 1.05,
                             x + sx * (cw / 2 - 1.2), y, 3.35, M['white']))
    # 围网：立柱 + 上中下三档横杆（实心板会读成一道混凝土墙）
    FW = (cw + gap) * 2 + 4
    for k, yy in enumerate((cy + (cd + gap) * 0.5 + cd / 2 + 1.4,
                            cy - (cd + gap) * 0.5 - cd / 2 - 1.4)):
        for lvl, zz in enumerate((0.55, 2.05, 3.55)):
            o.append(box(f"ct_r{k}{lvl}", FW, 0.05, 0.06, cx, yy, zz, M['steel']))
        for i in range(13):
            o.append(cyl(f"ct_p{k}{i}", 0.06, 3.9, cx - FW / 2 + FW * i / 12, yy, 0, M['steel'], 6))
    return join(o, "COURTS")


# ============================================================ 场地：水景
def lake(cx, cy):
    """景观湖：不透明深色水面（修复 v2 发光玻璃穹顶）+ 驳岸 + 曲桥 + 亭"""
    o = []
    o.append(disc("lk_rim", cx, cy, 31.6, 20.4, 0.0, 0.16, M['bank'], 56))
    o.append(disc("lk_bed", cx, cy, 30.4, 19.2, 0.02, 0.10, M['dark'], 56))
    o.append(disc("lk_water", cx, cy, 30.0, 18.8, 0.10, 0.17, M['water'], 56))
    # 驳岸石
    for i in range(34):
        a = 2 * math.pi * i / 34
        px = cx + math.cos(a) * 31.0
        py = cy + math.sin(a) * 19.7
        o.append(sphere(f"lk_rock{i}", 0.75 + (i % 3) * 0.26, px, py, 0.20,
                        M['stone'], 1.35, 1.0, 0.62, 7, 5))
    # 曲桥（三段，避开湖心亭）
    o.append(box("lk_bn1", 2.6, 9.0, 0.28, cx - 9.0, cy - 14.0, 0.70, M['stoneLt']))
    o.append(box("lk_bn2", 12.0, 2.6, 0.28, cx - 15.0, cy - 9.5, 0.70, M['stoneLt']))
    for i in range(2):
        o.append(box(f"lk_rl{i}", 0.12, 9.0, 0.85, cx - 9.0 - 1.25 + i * 2.5, cy - 14.0, 1.26, M['stoneLt']))
    # 湖心亭
    o.append(cyl("lk_plat", 3.0, 0.34, cx + 9.0, cy + 2.0, 0.16, M['stoneLt'], 8))
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        o.append(cyl(f"lk_col{i}", 0.13, 3.0, cx + 9.0 + math.cos(a) * 2.2,
                     cy + 2.0 + math.sin(a) * 2.2, 0.50, M['red'], 8))
    o.append(cyl("lk_roof", 3.6, 1.8, cx + 9.0, cy + 2.0, 3.50, M['roof'], 4))
    o.append(cyl("lk_fin", 0.16, 0.8, cx + 9.0, cy + 2.0, 5.25, M['gold'], 6))
    return join(o, "LAKE")


# ============================================================ 道路 / 围界 / 绿化
def roads():
    o = []
    W, D, t = 372.0, 336.0, 7.2
    o.append(box("rd_n", W, t, 0.06, 0, 170, 0.03, M['road']))
    o.append(box("rd_s", W, t, 0.06, 0, -168, 0.03, M['road']))
    o.append(box("rd_w", t, D, 0.06, -182, 1, 0.03, M['road']))
    o.append(box("rd_e", t, D, 0.06, 182, 1, 0.03, M['road']))
    # 中线
    for nm, sx, sy, ww, hh in (("n", 0, 170, W, 0.14), ("s", 0, -168, W, 0.14),
                               ("w", -182, 1, 0.14, D), ("e", 182, 1, 0.14, D)):
        o.append(box(f"rd_l{nm}", ww, hh, 0.02, sx, sy, 0.09, M['roadLn']))
    # 门前引道（围界之外，不然校门外是一片草坪）
    o.append(box("rd_apr", 28.0, 150.0, 0.06, 0, -249, 0.03, M['road']))
    for i in range(10):
        o.append(box(f"rd_aprd{i}", 0.18, 5.0, 0.02, 0, -180 - 14.0 * i, 0.09, M['roadLn']))
    for sx in (-1, 1):
        o.append(box(f"rd_apre{sx}", 0.20, 150.0, 0.02, sx * 13.0, -249, 0.09, M['roadLn']))
    return join(o, "ROADS")


def boundary():
    """围墙：连续石材矮墙 + 铁艺栏杆 + 间隔墩柱"""
    o = []
    X, Y = 186.0, 174.0
    hw, hb = 1.55, 0.55
    for nm, sx, sy, lx, ly in (("N", 0, Y, 2 * X, 0.36), ("S", 0, -Y, 2 * X, 0.36),
                               ("W", -X, 0, 0.36, 2 * Y), ("E", X, 0, 0.36, 2 * Y)):
        o.append(box(f"bd_w{nm}", lx, ly, hb, sx, sy, hb / 2, M['stone']))
        o.append(box(f"bd_r{nm}", lx * 0.995 if nm in "NS" else 0.10,
                     ly * 0.995 if nm in "WE" else 0.10, hw, sx, sy, hb + hw / 2, M['steelDk']))
    for i in range(13):
        for j in range(13):
            if i not in (0, 12) and j not in (0, 12):
                continue
            px = -X + 2 * X * i / 12
            py = -Y + 2 * Y * j / 12
            if abs(px) < 24 and py < -Y + 1:
                continue
            o.append(box(f"bd_p{i}_{j}", 0.52, 0.52, 2.30, px, py, 1.15, M['stoneLt']))
    return join(o, "BOUNDARY")


def tree(name, x, y, s=1.0, kind=0):
    """行道树：树干 + 三层树冠（避免"棒棒糖"）"""
    o = []
    th = (2.2 + random.random() * 0.5) * s
    o.append(cyl(f"{name}_t", 0.14 * s, th, x, y, 0, M['trunk'], 7))
    m = (M['leaf'], M['leaf2'], M['leaf3'])[kind % 3]
    r = (1.95 + random.random() * 0.4) * s
    o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.55, m, 1.0, 1.0, 0.72, 10, 7))
    o.append(sphere(f"{name}_c2", r * 0.72, x + r * 0.55, y - r * 0.20, th + r * 1.15, m, 1.0, 1.0, 0.78, 9, 6))
    o.append(sphere(f"{name}_c3", r * 0.62, x - r * 0.50, y + r * 0.25, th + r * 1.30, m, 1.0, 1.0, 0.76, 9, 6))
    return join(o, name)


# 场地预留区（x0, x1, y0, y1）：绿化绝不能落进来
RESERVED = [
    (-22, 172, 54, 160),        # 跑道
    (96, 162, -60, -18),        # 景观湖
    (-14, 54, -12, 38),         # 篮球场
    (-25, 25, -174, -62),       # 中轴广场
    (-58, 58, -176, -146),      # 校门
    (-190, 190, 162, 180),      # 北环路
    (-190, 190, -178, -158),    # 南环路
    (-190, -172, -180, 180),    # 西环路
    (172, 190, -180, 180),      # 东环路
]


def blocked(x, y, pad=3.0):
    for b in BUILDINGS:
        if (abs(x - b['x']) < b['w'] / 2 + pad and
                abs(y + b['z']) < b['d'] / 2 + pad):
            return True
    for x0, x1, y0, y1 in RESERVED:
        if x0 - pad < x < x1 + pad and y0 - pad < y < y1 + pad:
            return True
    return False


def greenery():
    """绿化：候选点 + 预留区排除，保证不可能长在跑道/湖/路上"""
    o = []
    idx = 0
    cand = []
    # 沿主要道路内侧的行道树
    for i in range(15):
        px = -168 + 336 * i / 14
        cand += [(px, 158), (px, -152)]
    for i in range(12):
        py = -140 + 280 * i / 11
        cand += [(-168, py), (168, py)]
    # 广场两侧
    for i in range(5):
        cand += [(-30, -104 - 12 * i), (30, -104 - 12 * i)]
    # 教学区绿化带
    for i in range(8):
        px = -156 + 128 * i / 7
        cand.append((px, 46))
    for i in range(7):
        px = -150 + 112 * i / 6
        cand.append((px, -24))
    for i in range(9):
        px = -150 + 120 * i / 8
        cand.append((px, 110))
    # 行政楼前
    for i in range(6):
        cand.append((-30 + 12 * i, -70))
    for (px, py) in cand:
        if blocked(px, py, 3.2):
            continue
        o.append(tree(f"g{idx}", px, py, 0.86 + random.random() * 0.24, idx))
        idx += 1
    # 绿篱：广场两侧、校门内、宿舍区
    for i in range(9):
        for sx in (-1, 1):
            px = sx * 23.5
            py = -70 - 10.0 * i
            if blocked(px, py, 1.5):
                continue
            o.append(box(f"gsh{i}{sx}", 1.5, 7.0, 0.78, px, py, 0.39, M['hedge']))
    for i in range(6):
        px = -150 + 60 * i
        if blocked(px, 116, 1.0):
            continue
        o.append(box(f"gsh2{i}", 9.0, 1.2, 0.80, px, 116, 0.40, M['hedge']))
    # 草坪花坛（教学楼之间）
    for i in range(4):
        px = -150 + 100 * i / 3
        if blocked(px, 62, 2.0):
            continue
        o.append(box(f"gsod{i}", 14.0, 6.0, 0.10, px, 62, 0.05, M['grassDk']))
    return join(o, "GREENERY")


def ground():
    """场地基面：顶面严格落在 z=0，所有铺装/跑道/水面才能在它上面"""
    o = []
    o.append(box("gd_env", 760.0, 760.0, 0.40, 0, 0, -0.46, M['grassDk']))    # 顶面 -0.06，绝不与场地基面共面
    o.append(box("gd_kerb", 2 * 190.6, 2 * 178.6, 0.42, 0, 2, -0.24, M['stoneLt']))  # 顶面 -0.03，不与基面共面
    o.append(box("gd_base", 2 * 190.0, 2 * 178.0, 0.40, 0, 2, -0.20, M['grass']))     # -0.40..0
    return join(o, "GROUND")


# ============================================================ 总平面
def build_all():
    ground()
    roads()
    boundary()
    gate(-165)
    plaza()
    track(74, 108)
    courts(20, 14)
    lake(128, -40)
    greenery()

    admin('LIB', 'LIB', 78, 24, 3, 0, -52, 4.6, '行政楼 · 图书馆')
    hall('HAL', 'HAL', 46, 36, 95, -96, '光启大礼堂')
    teaching('ZH', 'ZH', 24, 58, 5, -95, -113, 4.2, '综合楼')
    teaching('T01', 'T01', 96, 20, 5, -100, 88, 4.2, '教学楼一')
    teaching('T02', 'T02', 96, 20, 5, -100, 24, 4.2, '教学楼二')
    teaching('T03', 'T03', 20, 44, 5, -158, 56, 4.2, '教学楼三')
    teaching('T04', 'T04', 20, 44, 5, -42, 56, 4.2, '教学楼四')
    lab('L01', 'L01', 56, 22, 5, -136, 0, 4.4, '实验楼一')
    lab('L02', 'L02', 56, 22, 5, -72, 0, 4.4, '实验楼二')
    gym('GYM', 'GYM', 66, 48, 108, 32, '体育馆')
    canteen('CAN', 'CAN', 44, 28, -30, 138, '食堂')
    dorm('D01', 'D01', 20, 40, 7, -132, 138, 3.15, '宿舍楼一')
    dorm('D02', 'D02', 20, 40, 7, -78, 138, 3.15, '宿舍楼二')


# ============================================================ 穿模自检
def check_overlaps():
    """体量 AABB 交叉检测：报告任意两栋建筑是否插入"""
    bad = []
    for i, a in enumerate(BUILDINGS):
        for b in BUILDINGS[i + 1:]:
            dx = abs(a['x'] - b['x']) - (a['w'] + b['w']) / 2
            dz = abs(a['z'] - b['z']) - (a['d'] + b['d']) / 2
            if dx < 0 and dz < 0:
                bad.append((a['id'], b['id'], round(-dx, 2), round(-dz, 2)))
    print("=" * 56)
    if bad:
        print("!! 体量相交 %d 处：" % len(bad))
        for r in bad:
            print("   %s <-> %s  重叠 X%.1fm / Z%.1fm" % r)
    else:
        print("体量自检：13 栋建筑互不相交")
    print("=" * 56)
    return bad


# ============================================================ 导出
build_all()
check_overlaps()

# 应用所有变换并统一法线
bpy.ops.object.select_all(action='SELECT')
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
for o in meshes:
    bpy.context.view_layer.objects.active = o

tri = sum(len(o.data.polygons) for o in meshes)
print("objects:", len(meshes), " faces:", tri)

glb = os.path.join(OUT, "campus_v3.glb")
bpy.ops.export_scene.gltf(
    filepath=glb,
    export_format='GLB',
    export_apply=True,
    export_yup=True,
    export_extras=True,
    export_cameras=False,
    export_lights=False,
)

META = {
    "name": "南昌市外国语学校 · 九龙湖校区",
    "buildings": BUILDINGS,
    "zones": [
        {"n": "校门广场", "x": 0, "z": 168, "r": 30},
        {"n": "教学楼", "x": -100, "z": 56, "r": 60},
        {"n": "行政楼", "x": 0, "z": 52, "r": 36},
        {"n": "体育馆", "x": 108, "z": -32, "r": 40},
        {"n": "运动场", "x": 74, "z": -108, "r": 70},
        {"n": "宿舍区", "x": -105, "z": -140, "r": 50},
    ],
    "map": {"x0": -195, "x1": 195, "z0": -185, "z1": 185},
}
with open(os.path.join(OUT, "campus_v3_meta.json"), "w", encoding="utf-8") as f:
    json.dump(META, f, ensure_ascii=False, indent=1)

print("exported", glb, os.path.getsize(glb))
print("meta written", len(BUILDINGS), "buildings")
