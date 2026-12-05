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
    'wall':     mat('wall',     (0.858, 0.848, 0.820), 0.92),
    'wall2':    mat('wall2',    (0.772, 0.764, 0.740), 0.92),
    'wall3':    mat('wall3',    (0.590, 0.585, 0.568), 0.93),
    'trim':     mat('trim',     (0.936, 0.932, 0.914), 0.78),
    'frameDk':  mat('frameDk',  (0.150, 0.165, 0.180), 0.60, 0.30),
    'glass':    mat('glass',    (0.155, 0.203, 0.240), 0.09, 0.58),
    'glassLt':  mat('glassLt',  (0.330, 0.430, 0.490), 0.07, 0.42),
    'glassGrn': mat('glassGrn', (0.150, 0.265, 0.245), 0.07, 0.62),
    'blueRoof': mat('blueRoof', (0.102, 0.268, 0.470), 0.56, 0.14),
    'roof':     mat('roof',     (0.115, 0.132, 0.150), 0.62, 0.15),
    'roofLt':   mat('roofLt',   (0.660, 0.672, 0.678), 0.55, 0.18),
    'tile':     mat('tile',     (0.132, 0.168, 0.176), 0.72, 0.06),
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
    'cityGnd':  mat('cityGnd',  (0.292, 0.318, 0.266), 0.97),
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
    'leaf4':    mat('leaf4',    (0.318, 0.372, 0.126), 0.93),
    'bench':    mat('bench',    (0.352, 0.248, 0.158), 0.86),
    'white':    mat('white',    (0.952, 0.948, 0.934), 0.74),
    'plaque':   mat('plaque',   (0.130, 0.132, 0.128), 0.58, 0.12),
    'gold':     mat('gold',     (0.780, 0.615, 0.285), 0.42, 0.35),
    'red':      mat('red',      (0.520, 0.085, 0.082), 0.78),
    'lampGlow': mat('lampGlow', (0.960, 0.930, 0.840), 0.34, 0.0, 1.0, (1.0, 0.90, 0.68), 0.22),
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
    # 平滑着色：树冠是低面数球，不光滑会读成一坨多边形
    for po in mesh.polygons:
        po.use_smooth = True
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


def capsule_y(cx, cy, L, r, seg=24):
    """纵向（南北长轴）跑道胶囊轮廓"""
    pts = []
    hy = L / 2
    for i in range(seg // 2 + 1):
        a = math.pi * i / (seg // 2)
        pts.append((cx + math.cos(a) * r, cy + hy + math.sin(a) * r))
    for i in range(seg // 2 + 1):
        a = math.pi + math.pi * i / (seg // 2)
        pts.append((cx + math.cos(a) * r, cy - hy + math.sin(a) * r))
    return pts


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
           sill=0.90, head=0.55, bay=3.95, pier=1.15,
           glass=None, pier_m=None, first_sill=None, mullion=True):
    """
    在指定立面**真实开窗**：
      · 每层 = 下横带（窗台墙）+ 上横带（过梁墙）+ 中间退进的玻璃
      · 竖向墙垛按 bay 等分，把通长窗带切成一个个窗洞
      · 每个窗洞再补一根竖梃 + 一根中横档，把玻璃分成四格——
        否则 3 米高的整块深色玻璃会读成"黑洞"，是一眼假的根源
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
        # 窗台石线：通长外挑 6cm。一层一道，给平墙投出横向阴影，
        # 这是立面从"纸片"变成"有厚度"最省面数的做法。
        sd, so = 0.26, 0.06 - 0.13
        if horiz:
            objs.append(box(f"{nm}{side}_sl{f}", Lw, sd, 0.075,
                            cx + nx * so, cy + ny * so, z0 + s + 0.037, M['trim']))
        else:
            objs.append(box(f"{nm}{side}_sl{f}", sd, Lw, 0.075,
                            cx + nx * so, cy + ny * so, z0 + s + 0.037, M['trim']))

        if not mullion:
            continue
        # 窗棂：竖梃（每开间一根）+ 中横档
        fm = M['frameDk'] if glass is M['glass'] else M['trim']
        mo = gi + 0.055                   # 比玻璃再向外 5.5cm
        mh = 0.11 if gh > 2.0 else 0.08
        mb = 0.085
        for i in range(n):
            off = -Lw / 2 + pier / 2 + step * (i + 0.5)
            if horiz:
                objs.append(box(f"{nm}{side}_mu{f}{i}", mb, 0.10, gh,
                                cx + off, cy + ny * mo, gz, fm))
            else:
                objs.append(box(f"{nm}{side}_mu{f}{i}", 0.10, mb, gh,
                                cx + nx * mo, cy + off, gz, fm))
        # 中横档（分成上下两排窗）
        if gh > 1.9:
            if horiz:
                objs.append(box(f"{nm}{side}_mh{f}", Lw, 0.10, mh,
                                cx + nx * mo, cy + ny * mo, z0 + s + gh * 0.62, fm))
            else:
                objs.append(box(f"{nm}{side}_mh{f}", 0.10, Lw, mh,
                                cx + nx * mo, cy + ny * mo, z0 + s + gh * 0.62, fm))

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
    """勒脚：外扩 0.10，压住墙脚，避免"盒子漂在草地上"；
       顶上加一圈浅色压顶石，勒脚才有"砌上去"的厚度"""
    m = m or M['wall3']
    objs.append(box(f"{nm}_pl", w + 0.20, d + 0.20, h, x, y, h / 2, m))
    objs.append(box(f"{nm}_plc", w + 0.30, d + 0.30, 0.09, x, y, h + 0.045, M['stoneLt']))


def apron(objs, nm, x, y, w, d, ext=3.0, m=None):
    """建筑周边硬质散水带：让体量"落"在地上，而不是直接插进草地"""
    m = m or M['paveDk']
    objs.append(box(f"{nm}_apr", w + 2 * ext, d + 2 * ext, 0.07, x, y, 0.035, m))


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
        # 檐口封边：屋面外沿加一道浅色板，远看有"屋檐线"，不再是悬空的蓝片子
        for sgn in (-1, 1):
            objs.append(box(f"{nm}_fe{sgn}", 2 * W, 0.18, 0.30,
                            x, y + sgn * D, z - 0.10, M['trim']))
    else:
        D, W = w / 2 + over, d / 2 + over
        pts = [(-D, 0.0), (0.0, h), (D, 0.0), (D, -thick), (-D, -thick)]
        objs.append(extrude(f"{nm}_rf", pts, 'y', -W, W, x, y, m, base=z))
        objs.append(box(f"{nm}_rdg", 0.42, 2 * W + 0.10, 0.20, x, y, z + h + 0.02, M['frameDk']))
        for sgn in (-1, 1):
            objs.append(box(f"{nm}_fe{sgn}", 0.18, 2 * W, 0.30,
                            x + sgn * D, y, z - 0.10, M['trim']))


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
    o.append(box(f"{nm}_pog", pw * 0.92, 0.10, 3.0, x, y + s * (d / 2 + 2.32), 1.60, M['glassLt']))
    for i in range(6):
        o.append(box(f"{nm}_pom{i}", 0.12, 0.18, 3.0,
                     x - pw * 0.46 + pw * 0.92 * i / 5, y + s * (d / 2 + 2.38), 1.60, M['frameDk']))
    for i in range(2):
        o.append(box(f"{nm}_poz{i}", pw * 0.92, 0.16, 0.14,
                     x, y + s * (d / 2 + 2.38), 1.30 + i * 1.35, M['frameDk']))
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


def admin(nm, bid, w, d, floors, x, y, fh=4.6, name_cn='图书馆'):
    """行政楼 / 图书馆：三层、大台阶、四柱门廊，二层为通高玻璃"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.85, sill=1.05,
               bay=4.3, glass=M['glassLt'] if side == 'S' else M['glass'])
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


def hall_east(nm, bid, w, d, x, z, name_cn='报告厅'):
    """报告厅，入口朝东（正对校门）。构造与 hall() 一致，只是把台阶/雨棚/红柱/
       玻璃门做在 +x 面上。
       注意：不能"先在原点建好再整体转 90°"——实测那样会把楼压平到地面。"""
    y = -z
    o = []
    h = 15.0
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N'):
        facade(o, nm, x, y, w, d, side, 3, h / 3, sill=1.10, head=0.75,
               bay=4.2, pier=1.0, glass=M['glassLt'], first_sill=1.10)
    for side in ('E', 'W'):
        facade(o, nm, x, y, w, d, side, 3, h / 3, sill=1.40, head=0.80,
               bay=4.4, pier=0.95, glass=M['glass'])
    corner_cols(o, nm, x, y, w, d, h, 0.82)
    plinth(o, nm, x, y, w, d, 1.25, M['stoneLt'])
    o.append(box(nm + "_cor", w + 0.85, d + 0.85, 0.44, x, y, h + 0.06, M['trim']))
    # 低坡金属屋面：厚檐口 + 女儿墙 + 分格缝
    o.append(box(nm + "_rf", w + 1.30, d + 1.30, 0.62, x, y, h + 0.37, M['metalRoof']))
    parapet(o, nm, x, y, w + 1.30, d + 1.30, h + 0.68, 0.80)
    for i in range(7):
        o.append(box(f"{nm}_sm{i}", 0.06, d + 1.30, 0.05,
                     x - w * 0.42 + w * 0.84 * i / 6, y, h + 0.70, M['steelDk']))
    # 入口（+x 面）：台阶 + 大雨棚 + 红柱 + 玻璃门
    for i in range(5):
        o.append(box(f"{nm}_st{i}", 0.60, 20.0, 0.20,
                     x + w / 2 + 0.30 + i * 0.60, y, 0.10 + i * 0.20, M['stoneLt']))
    o.append(box(nm + "_can", 5.7, 22.0, 0.36, x + w / 2 + 2.8, y, 5.2, M['trim']))
    for i in range(2):
        o.append(box(f"{nm}_rp{i}", 0.60, 0.60, 11.0,
                     x + w / 2 + 4.9, y - 8.6 + 17.2 * i, 5.5, M['red']))
    o.append(box(nm + "_dg", 0.12, 20.0, 4.6, x + w / 2 + 0.04, y, 2.6, M['glassLt']))
    for i in range(7):
        o.append(box(f"{nm}_dgm{i}", 0.20, 0.14, 4.6,
                     x + w / 2 + 0.10, y - 10.0 + 20.0 * i / 6, 2.6, M['frameDk']))
    if name_cn:
        signboard(o, nm, name_cn, x + w / 2 + 0.10, y, 7.55, 11.0, 'E')
    downpipes(o, nm, x, y, w, d, h)
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=z, w=w, d=d,
                          h=h + 1.5, floors=3, kind='hall'))
    return ob


def dorm(nm, bid, w, d, floors, x, y, fh=3.15, name_cn='宿舍楼'):
    """宿舍：7 层、南向阳台、楼梯间凸出、屋顶水箱 + 太阳能热水器"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, sill=1.15, head=0.45,
               bay=3.65, pier=0.95, first_sill=1.15)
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
    # 深蓝坡屋顶（平面图里男女宿舍、值班用房都是坡顶），脊沿长边，坡面铺光伏
    rh = min(5.0, w * 0.36 + 1.0)
    roof_gable(o, nm, w, d, x, y, h + 0.34, rh, M['blueRoof'], 0.72, 'y')
    solar(o, nm, w, d, x, y, h + 0.34, rh, 0.72, 2, 3)
    for i in range(2):
        o.append(cyl(f"{nm}_fl{i}", 0.22, 1.6, x - w * 0.30 + i * w * 0.60, y + d * 0.22,
                     h + rh * 0.55, M['steelDk'], 8))
    if name_cn:
        signboard(o, nm, name_cn, x, y - d / 2 - 0.10, 5.15, 5.6, 'S')
    downpipes(o, nm, x, y, w, d, h)
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + 4.2, floors=floors, kind='dorm'))
    return ob


def canteen(nm, bid, w, d, x, y, name_cn='食堂'):
    """食堂：两层、通高玻璃、金属平屋面 + 排烟井"""
    o = []
    h = 9.6
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, 2, h / 2, sill=1.30, head=0.70,
               bay=4.4, pier=1.0, first_sill=1.55, glass=M['glassLt'])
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
               bay=4.8, pier=0.95, glass=M['glassLt'], first_sill=6.30)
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


def hall(nm, bid, w, d, x, y, name_cn='报告厅', flat=False):
    """大礼堂：白墙 + 二层通长玻璃 + 深灰双坡顶 + 红柱雨棚"""
    o = []
    h = 15.0
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N'):
        facade(o, nm, x, y, w, d, side, 3, h / 3, sill=1.10, head=0.75,
               bay=4.2, pier=1.0, glass=M['glassLt'], first_sill=1.10)
    for side in ('E', 'W'):
        facade(o, nm, x, y, w, d, side, 3, h / 3, sill=1.40, head=0.80,
               bay=4.4, pier=0.95, glass=M['glass'])
    corner_cols(o, nm, x, y, w, d, h, 0.82)
    plinth(o, nm, x, y, w, d, 1.25, M['stoneLt'])
    o.append(box(nm + "_cor", w + 0.85, d + 0.85, 0.44, x, y, h + 0.06, M['trim']))
    if flat:
        # 报告厅是低坡金属屋面：厚檐口 + 女儿墙 + 屋面分格缝
        o.append(box(nm + "_rf", w + 1.30, d + 1.30, 0.62, x, y, h + 0.37, M['metalRoof']))
        parapet(o, nm, x, y, w + 1.30, d + 1.30, h + 0.68, 0.80)
        for i in range(7):
            o.append(box(f"{nm}_sm{i}", 0.06, d + 1.30, 0.05,
                         x - w * 0.42 + w * 0.84 * i / 6, y, h + 0.70, M['steelDk']))
    else:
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
    BUILDINGS.append(dict(id=bid, name=name_cn, x=x, z=-y, w=w, d=d,
                          h=h + (1.5 if flat else 5.6), floors=3, kind='hall'))
    return ob


def lab(nm, bid, w, d, floors, x, y, fh=4.4, name_cn='实验楼'):
    """实验楼：平屋顶 + 屋面机组 + 排风立管"""
    o = []
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", w - 2 * t, d - 2 * t, h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.05, bay=4.2)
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


def wing(o, nm, w, d, floors, fh, x, y, roof_m=None, pv=True):
    """U 形楼的一翼：自带四面开窗、勒脚、层线脚、坡顶与光伏"""
    h = floors * fh
    t = WALL_T
    o.append(box(nm + "_core", max(1.2, w - 2 * t), max(1.2, d - 2 * t), h, x, y, h / 2, M['wall2']))
    for side in ('S', 'N', 'E', 'W'):
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.05, bay=4.6, pier=0.95)
    corner_cols(o, nm, x, y, w, d, h, 0.56)
    plinth(o, nm, x, y, w, d, 0.95)
    for f in range(1, floors):
        o.append(box(f"{nm}_cl{f}", w + 0.24, d + 0.24, 0.18, x, y, f * fh, M['trim']))
    o.append(box(nm + "_cor", w + 0.52, d + 0.52, 0.30, x, y, h + 0.04, M['trim']))
    if roof_m:
        rh = min(4.8, min(w, d) * 0.34 + 0.9)
        roof_gable(o, nm, w, d, x, y, h + 0.20, rh, roof_m, 0.62, 'x' if w >= d else 'y')
        if pv and w >= 16:
            solar(o, nm, w, d, x, y, h + 0.20, rh, 0.62, 2, max(2, int(w / 9)))
    else:
        parapet(o, nm, x, y, w + 0.52, d + 0.52, h + 0.34, 1.05)
    return h


def u_building(nm, bid, parts, floors, fh, name_cn, roof_m=None, pv=True,
               kind='teaching', garden=None):
    """U / 回字形教学楼：由若干矩形翼拼成，中间留给庭院。
       parts = [(x, y, w, d), ...]（blender 坐标）；garden=(x, y, r) 画圆形庭院"""
    o = []
    for i, (px, py, pw, pd) in enumerate(parts):
        wing(o, f"{nm}_{chr(65 + i)}", pw, pd, floors, fh, px, py, roof_m, pv)
    x0 = min(c[0] - c[2] / 2 for c in parts)
    x1 = max(c[0] + c[2] / 2 for c in parts)
    y0 = min(c[1] - c[3] / 2 for c in parts)
    y1 = max(c[1] + c[3] / 2 for c in parts)
    h = floors * fh
    # 庭院铺装 + 圆形花坛
    o.append(box(nm + "_cyt", x1 - x0 - 1.2, y1 - y0 - 1.2, 0.10,
                 (x0 + x1) / 2, (y0 + y1) / 2, 0.05, M['pave']))
    if garden:
        gx, gy, gr = garden
        o.append(disc(nm + "_gd1", gx, gy, gr + 1.1, gr + 1.1, 0.0, 0.22, M['stoneLt'], 40))
        o.append(disc(nm + "_gd2", gx, gy, gr, gr, 0.22, 0.30, M['grassDk'], 40))
        o.append(disc(nm + "_gd3", gx, gy, gr * 0.62, gr * 0.62, 0.30, 0.36, M['hedge'], 36))
        o.append(disc(nm + "_gd4", gx, gy, gr * 0.26, gr * 0.26, 0.36, 0.44, M['grass'], 28))
    # 入口门斗落在中翼南侧
    mw = min((x1 - x0) * 0.42, 15.0)
    o.append(box(nm + "_po", mw, 2.6, 3.9, (x0 + x1) / 2, y0 - 1.0, 1.95, M['wall']))
    o.append(box(nm + "_por", mw + 0.60, 3.2, 0.30, (x0 + x1) / 2, y0 - 1.1, 4.05, M['trim']))
    o.append(box(nm + "_pog", mw * 0.92, 0.10, 3.0, (x0 + x1) / 2, y0 - 2.32, 1.60, M['glassLt']))
    for i in range(6):
        o.append(box(f"{nm}_pom{i}", 0.12, 0.18, 3.0,
                     (x0 + x1) / 2 - mw * 0.46 + mw * 0.92 * i / 5, y0 - 2.38, 1.60, M['frameDk']))
    for i in range(2):
        o.append(box(f"{nm}_poz{i}", mw * 0.92, 0.16, 0.14,
                     (x0 + x1) / 2, y0 - 2.38, 1.30 + i * 1.35, M['frameDk']))
    for i in range(3):
        o.append(box(f"{nm}_st{i}", mw + 2.0, 0.42, 0.17,
                     (x0 + x1) / 2, y0 - 2.6 - i * 0.42, 0.085 + i * 0.17, M['stoneLt']))
    if name_cn:
        signboard(o, nm, name_cn, (x0 + x1) / 2, y0 - 0.10, 4.78, min(mw * 0.72, 8.0), 'S')
    ob = join(o, nm)
    if ob:
        ob["buildingId"] = bid
    BUILDINGS.append(dict(id=bid, name=name_cn or nm, x=(x0 + x1) / 2, z=-(y0 + y1) / 2,
                          w=x1 - x0, d=y1 - y0, h=h + 4.0, floors=floors, kind=kind))
    return ob


def side_gate(x, y, name_cn='北门', axis='y'):
    """侧门：门垛 + 门额 + 门牌。
       axis='y' 门开在南北向的墙上（东/西墙）；axis='x' 门开在东西向的墙上（北/南墙）。
       不用"先按东西墙建好再整体转 90°"的老写法——那样绕着门垛原点转，
       整座门会平移半个门洞宽，和围墙上的缺口错开 6 米。"""
    o = []
    ax = axis == 'x'
    for k, d in ((-1, -6.2), (1, 6.2)):
        px, py = (x + d, y) if ax else (x, y + d)
        o.append(box(f"sg_p{k}", 3.2 if ax else 2.6, 2.6 if ax else 3.2,
                     6.4, px, py, 3.2, M['white']))
        o.append(box(f"sg_b{k}", 3.8 if ax else 3.2, 3.2 if ax else 3.8,
                     0.9, px, py, 0.45, M['stoneLt']))
    bwx, bwy = (13.6, 2.0) if ax else (2.0, 13.6)
    o.append(box("sg_beam", bwx, bwy, 1.5, x, y, 7.15, M['white']))
    o.append(box("sg_cap", bwx + 0.6, bwy + 0.6, 0.30, x, y, 8.05, M['trim']))
    if ax:
        o.append(label("sg_nm", name_cn, 1.30, x, y - 1.05, 6.95, M['gold'], 'S'))
    else:
        o.append(label("sg_nm", name_cn, 1.30, x - 1.05, y, 6.95, M['gold'], 'W'))
    return join(o, "SIDEGATE")


# ============================================================ 场地：校门
def gate(y):
    """校门：两根门垛 + 跨中轴的过梁形成大门洞，右侧独立钟楼（参照实景航拍）"""
    o = []
    LIN = 7.2                              # 过梁底标高
    for nm, px, pw in (("L", -21.0, 9.0), ("R", 21.0, 9.0)):
        o.append(box(f"gt_pier{nm}", pw, 3.4, LIN, px, y, LIN / 2, M['white']))
        o.append(box(f"gt_pp{nm}", pw + 0.8, 3.9, 1.0, px, y, 0.5, M['stoneLt']))
        o.append(box(f"gt_pc{nm}", pw + 0.45, 3.8, 0.26, px, y, LIN - 0.13, M['trim']))
        # 侧向壁柱，避免大面积纯白
        for sz in (-1, 1):
            o.append(box(f"gt_pg{nm}{sz}", 0.5, 0.18, LIN - 1.4,
                         px + sz * (pw / 2 + 0.24), y - 1.72, (LIN - 1.4) / 2 + 0.6, M['white']))
    # 过梁（横跨门洞，净宽 33m）
    o.append(box("gt_lintel", 51.0, 3.4, 1.55, 0, y, LIN + 0.78, M['white']))
    o.append(box("gt_cap", 52.6, 4.2, 0.60, 0, y, LIN + 1.56 + 0.30, M['trim']))
    o.append(box("gt_fascia", 51.2, 0.12, 1.55, 0, y - 1.76, LIN + 0.78, M['stoneLt']))
    o.append(box("gt_fascia2", 51.2, 0.12, 1.55, 0, y + 1.76, LIN + 0.78, M['stoneLt']))
    # 校名
    o.append(label("gt_name", "南昌市外国语学校", 2.35, 0, y - 1.84, LIN + 1.10, M['gold'], 'S'))
    o.append(label("gt_name2", "南昌市外国语学校", 2.35, 0, y + 1.84, LIN + 1.10, M['gold'], 'N'))
    # 英文校名在 51m 宽的过梁上小到看不清，去掉反而干净

    # 伸缩门：半开两扇，收在门洞两侧
    for i, sx in enumerate((-15.2, 15.2)):
        for k in range(7):
            o.append(cyl(f"gt_bar{i}{k}", 0.055, 5.4, sx + (k - 3) * 0.60, y - 1.3, 0.4, M['steel'], 6))
        o.append(box(f"gt_bart{i}", 4.4, 0.10, 0.10, sx, y - 1.3, 5.85, M['steel']))
        o.append(box(f"gt_barb{i}", 4.4, 0.10, 0.10, sx, y - 1.3, 0.55, M['steel']))
    # 左侧门房（灰石）
    o.append(box("gth", 10.0, 7.4, 4.4, -33.0, y - 1.0, 2.2, M['stone']))
    o.append(box("gth_r", 10.9, 8.2, 0.42, -33.0, y - 1.0, 4.6, M['stoneLt']))
    o.append(box("gth_w", 7.0, 0.16, 1.8, -33.0, y - 4.68, 2.6, M['glass']))
    o.append(box("gth_wr", 7.6, 0.30, 0.22, -33.0, y - 4.76, 3.60, M['trim']))
    o.append(box("gth_d", 1.6, 0.14, 2.5, -36.4, y - 4.66, 1.25, M['frameDk']))
    # 右侧毛石墙（连到钟楼）
    o.append(box("gtw", 14.0, 1.2, 3.0, 33.0, y, 1.5, M['stone']))
    o.append(box("gtwc", 14.4, 1.6, 0.26, 33.0, y, 3.06, M['stoneLt']))
    # 钟楼：方形塔 + 四面钟面 + 玻璃栏板
    TX = 43.0
    o.append(box("gtt", 4.2, 4.2, 15.0, TX, y, 7.5, M['white']))
    o.append(box("gtt_b", 4.8, 4.8, 1.2, TX, y, 0.6, M['stoneLt']))
    o.append(box("gtt_c", 5.0, 5.0, 0.55, TX, y, 15.2, M['trim']))
    o.append(box("gtt_gl", 4.1, 4.1, 1.5, TX, y, 15.75, M['glassLt']))
    for nm, ox, oy in (("S", 0, -2.16), ("N", 0, 2.16), ("W", -2.16, 0), ("E", 2.16, 0)):
        if nm in ("S", "N"):
            o.append(cyl(f"gt_dial{nm}", 1.32, 0.12, TX + ox, y + oy, 12.6, M['white'], 22))
            o.append(box(f"gt_h1{nm}", 0.09, 0.05, 0.92, TX, y + oy + (0.06 if nm == "S" else -0.06), 13.02, M['dark']))
            o.append(box(f"gt_h2{nm}", 0.72, 0.05, 0.09, TX + 0.14, y + oy + (0.06 if nm == "S" else -0.06), 12.55, M['dark']))
        else:
            o.append(cyl(f"gt_dial{nm}", 1.32, 0.12, TX + ox, y, 12.6, M['white'], 22, r2=None))
    # 钟楼门洞
    o.append(box("gtt_d", 1.5, 0.14, 2.8, TX, y - 2.14, 1.4, M['frameDk']))
    # 门洞地面铺装与轨道
    o.append(box("gt_rail", 34.0, 0.34, 0.12, 0, y - 1.3, 0.06, M['steelDk']))
    o.append(box("gt_drv", 33.0, 12.0, 0.05, 0, y, 0.025, M['paveDk']))
    return join(o, "GATE")


def plaza():
    o = []
    # 中轴铺装
    o.append(box("pz_main", 50.0, 96.0, 0.12, 0, -116.0, 0.06, M['pave']))
    o.append(box("pz_edgeW", 0.55, 96.0, 0.20, -25.0, -116.0, 0.10, M['stoneLt']))
    o.append(box("pz_edgeE", 0.55, 96.0, 0.20, 25.0, -116.0, 0.10, M['stoneLt']))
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
    # I ❤ NCFLS：移到广场东侧草坪，别堵住中轴第一眼
    IX, IZ = 42.0, -152.0
    o.append(box("pz_il", 10.0, 2.2, 0.30, IX, IZ, 0.18, M['stoneLt']))
    o.append(box("pz_ilp", 10.4, 2.6, 0.20, IX, IZ, 0.10, M['paveDk']))
    o.append(label("pz_il_t", "I", 2.40, IX - 3.7, IZ - 1.0, 1.05, M['white'], 'S'))
    # 心形：两球 + 45° 方块，从正面读成 ♥ 而不是一个红球
    for hx in (-0.48, 0.48):
        o.append(sphere(f"pz_il_h{hx}", 0.62, IX + hx, IZ - 1.0, 1.02, M['red'], 1.0, 0.62, 1.0, 12, 9))
    o.append(box("pz_il_hv", 1.58, 0.40, 1.58, IX, IZ - 1.0, 0.62, M['red'], ry=math.pi / 4))
    o.append(label("pz_il_n", "NCFLS", 2.00, IX + 3.4, IZ - 1.0, 1.02, M['white'], 'S'))
    # 旗杆
    for i, xx in enumerate((-33.0, -29.4, -25.8)):
        o.append(cyl(f"pz_flag{i}", 0.10, 13.0, xx, -150.0, 0, M['steel'], 8))
        o.append(box(f"pz_fl{i}", 0.05, 1.9, 1.25, xx + 0.05, -150.95, 11.75,
                     M['red'] if i == 0 else M['white']))
        o.append(disc(f"pz_fb{i}", xx, -150.0, 0.65, 0.65, 0, 0.42, M['stoneLt'], 18))
    # 校门外广场（黄岗山路一侧）
    o.append(box("pz_out", 66.0, 34.0, 0.11, 0, -180.0, 0.075, M['pave']))
    o.append(box("pz_outw", 66.4, 0.55, 0.20, 0, -163.4, 0.10, M['stoneLt']))
    o.append(box("pz_outw2", 66.4, 0.55, 0.20, 0, -196.6, 0.10, M['stoneLt']))
    # 挡车球
    for i in range(7):
        o.append(sphere(f"pz_ball{i}", 0.36, -9.0 + 3.0 * i, -157.0, 0.36, M['stoneLt'], 1, 1, 1, 12, 9))
    # 两侧行道灯
    for i in range(5):
        for sx in (-1, 1):
            yy = -156 + 21 * i
            o.append(cyl(f"pz_lp{sx}{i}", 0.10, 4.6, sx * 23.6, yy, 0, M['steelDk'], 8))
            o.append(box(f"pz_lh{sx}{i}", 0.55, 0.55, 0.42, sx * 23.6, yy, 4.75, M['lampGlow']))
    return join(o, "PLAZA")


def detail_furniture():
    """广场家具与路灯（按正门内广场与生活区主路布置）"""
    o = []
    # 广场长椅（花坛西侧）
    for i, xx in enumerate((68.0, 82.0)):
        for sz in (-1, 1):
            zz = 82.0 + sz * 18.0
            o.append(box(f"bn{i}{sz}s", 2.20, 0.64, 0.10, xx, -zz, 0.45, M['bench']))
            o.append(box(f"bn{i}{sz}b", 2.20, 0.10, 0.44, xx, -(zz + sz * 0.27), 0.70, M['bench']))
            for dx in (-0.82, 0.82):
                o.append(box(f"bn{i}{sz}l{dx}", 0.10, 0.58, 0.42, xx + dx, -zz, 0.21, M['steelDk']))
    # 果皮箱
    for xx in (66.0, 90.0):
        for sz in (-1, 1):
            o.append(cyl(f"bin{xx}{sz}", 0.26, 0.86, xx, -(82 + sz * 17.0), 0, M['steelDk'], 10))

    def lamp(nm, x, z, dx, dz):
        o.append(cyl(nm + "_p", 0.10, 5.30, x, -z, 0, M['steelDk'], 8))
        ax, az = x + dx * 0.62, z + dz * 0.62
        if dx:
            o.append(box(nm + "_a", 1.24, 0.09, 0.09, ax, -az, 5.24, M['steelDk']))
        else:
            o.append(box(nm + "_a", 0.09, 1.24, 0.09, ax, -az, 5.24, M['steelDk']))
        hx, hz = x + dx * 1.12, z + dz * 1.12
        o.append(box(nm + "_h", 0.56 if dx else 0.30, 0.30 if dx else 0.56,
                     0.15, hx, -hz, 5.19, M['steelDk']))
        o.append(box(nm + "_g", 0.46 if dx else 0.22, 0.22 if dx else 0.46,
                     0.02, hx, -hz, 5.10, M['lampGlow']))

    # 生活区主路两侧
    for i, zz in enumerate((-30.0, 0.0, 30.0, 60.0)):
        lamp(f"lpA{i}", 22.0, zz, -1, 0)
        lamp(f"lpB{i}", 34.0, zz, 1, 0)
    # 广场北侧与南侧各一排
    for i, xx in enumerate((68.0, 96.0, 126.0)):
        lamp(f"lpC{i}", xx, 63.5, 0, 1)
        lamp(f"lpD{i}", xx, 100.5, 0, -1)
    return join(o, "FURNITURE")


# ============================================================ 场地：运动区
def track(cx, cy, L=84.0, r_in=36.5, r_out=46.3, axis='y'):
    """标准跑道：直道 L + 弯道半径 r，八道。axis='x' 时整体转成东西长轴"""
    o = []
    o.append(ring_pts("tr_pad", capsule_y(cx, cy, L, r_out + 3.4),
                      capsule_y(cx, cy, L, r_out), 0.0, 0.10, M['grassDk']))
    o.append(ring_pts("tr_lane", capsule_y(cx, cy, L, r_out),
                      capsule_y(cx, cy, L, r_in), 0.0, 0.13, M['track']))
    o.append(box("tr_field", 2 * r_in, L, 0.10, cx, cy, 0.06, M['turf']))
    # 草坪割草纹：深浅相间的横带，远看足球场才不是一块纯色塑料
    for i in range(9):
        o.append(box(f"tr_ms{i}", 2 * r_in - 1.2, L / 9, 0.006,
                     cx, cy - L / 2 + L * (i + 0.5) / 9, 0.113, M['turfDk']))
    o.append(disc("tr_fw", cx, cy - L / 2, r_in, r_in, 0.0, 0.11, M['turf'], 44))
    o.append(disc("tr_fe", cx, cy + L / 2, r_in, r_in, 0.0, 0.11, M['turf'], 44))
    for i in range(1, 8):
        r = r_in + (r_out - r_in) * i / 8
        o.append(ring_pts(f"tr_ln{i}", capsule_y(cx, cy, L, r + 0.055),
                          capsule_y(cx, cy, L, r - 0.055), 0.13, 0.145, M['white']))
    o.append(box("tr_mid", 2 * r_in * 0.96, 0.16, 0.015, cx, cy, 0.128, M['white']))
    o.append(ring_pts("tr_circle", capsule_y(cx, cy, 0.2, 9.15),
                      capsule_y(cx, cy, 0.2, 8.95), 0.11, 0.125, M['white']))
    for sy in (-1, 1):
        o.append(box(f"tr_box{sy}", 40.3, 0.12, 0.015,
                     cx, cy + sy * (L / 2 + r_in - 16.5), 0.115, M['white']))
        o.append(box(f"tr_goal{sy}", 7.32, 0.12, 0.015,
                     cx, cy + sy * (L / 2 + r_in - 0.4), 0.115, M['white']))
        o.append(box(f"tr_gp{sy}", 7.32, 0.16, 0.12,
                     cx, cy + sy * (L / 2 + r_in + 1.2), 2.44, M['white']))
        for sx in (-1, 1):
            o.append(box(f"tr_gu{sy}{sx}", 0.16, 0.16, 2.44,
                         cx + sx * 3.66, cy + sy * (L / 2 + r_in + 1.2), 1.22, M['white']))
    if axis == 'y':
        sx0 = cx + r_out + 5.2
        for i in range(4):
            o.append(box(f"tr_stand{i}", 1.9, 84.0, 0.56, sx0 + i * 1.9, cy,
                         0.28 + i * 0.56, M['stoneLt']))
        o.append(box("tr_stback", 0.50, 84.0, 2.9, sx0 + 4 * 1.9 + 0.25, cy, 1.45, M['wall3']))
        o.append(box("tr_stair", 7.9, 3.2, 0.30, sx0 + 3.8, cy - 44.0, 1.60, M['stoneLt']))
    ob = join(o, "TRACK")
    if axis == 'x' and ob:
        from mathutils import Matrix
        m = (Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
             @ Matrix.Translation((-cx, -cy, 0)))
        ob.data.transform(m)
        ob.data.update()
    return ob


def courts(cx, cy, cw=28.0, cd=15.0, gap=3.0):
    """4 片室外篮球场：蓝绿地面 + 砖红内场 + 围网"""
    o = []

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
def lake(cx, cy, sc=1.0):
    """景观湖：不透明深色水面（修复 v2 发光玻璃穹顶）+ 驳岸 + 曲桥 + 亭
       sc 为整体缩放；总平面留给它的空地不大，靠缩放塞进实验楼与跑道之间。"""
    o = []
    o.append(disc("lk_rim", cx, cy, 31.6 * sc, 20.4 * sc, 0.0, 0.16, M['bank'], 56))
    o.append(disc("lk_bed", cx, cy, 30.4 * sc, 19.2 * sc, 0.02, 0.10, M['dark'], 56))
    o.append(disc("lk_water", cx, cy, 30.0 * sc, 18.8 * sc, 0.10, 0.17, M['water'], 56))
    # 驳岸石
    for i in range(34):
        a = 2 * math.pi * i / 34
        px = cx + math.cos(a) * 31.0 * sc
        py = cy + math.sin(a) * 19.7 * sc
        o.append(sphere(f"lk_rock{i}", (0.75 + (i % 3) * 0.26) * sc, px, py, 0.20,
                        M['stone'], 1.35, 1.0, 0.62, 7, 5))
    # 曲桥（三段，避开湖心亭）
    o.append(box("lk_bn1", 2.6 * sc, 9.0 * sc, 0.28, cx - 9.0 * sc, cy - 14.0 * sc, 0.70, M['stoneLt']))
    o.append(box("lk_bn2", 12.0 * sc, 2.6 * sc, 0.28, cx - 15.0 * sc, cy - 9.5 * sc, 0.70, M['stoneLt']))
    for i in range(2):
        o.append(box(f"lk_rl{i}", 0.12, 9.0 * sc, 0.85,
                     cx - (9.0 + 1.25 - i * 2.5) * sc, cy - 14.0 * sc, 1.26, M['stoneLt']))
    # 湖心亭
    o.append(cyl("lk_plat", 3.0 * sc, 0.34, cx + 9.0 * sc, cy + 2.0 * sc, 0.16, M['stoneLt'], 8))
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        o.append(cyl(f"lk_col{i}", 0.13, 2.85 * sc, cx + (9.0 + math.cos(a) * 2.2) * sc,
                     cy + (2.0 + math.sin(a) * 2.2) * sc, 0.50, M['red'], 8))
    # 六角攒尖：檐口薄板 → 锥台收顶 → 宝顶（cyl 的 z 是底面，r2 给收顶半径）
    o.append(cyl("lk_eave", 4.10 * sc, 0.20 * sc, cx + 9.0 * sc, cy + 2.0 * sc, 3.20 * sc, M['tile'], 6))
    o.append(cyl("lk_roof", 3.75 * sc, 1.90 * sc, cx + 9.0 * sc, cy + 2.0 * sc, 3.38 * sc,
                 M['tile'], 6, r2=0.22 * sc))
    o.append(cyl("lk_fin", 0.13 * sc, 0.62 * sc, cx + 9.0 * sc, cy + 2.0 * sc, 4.76 * sc, M['gold'], 6))
    return join(o, "LAKE")


# ============================================================ 道路 / 围界 / 绿化
def roads():
    """校内外道路：外圈环路 + 正门进校路 + 生活区南北主路（正门在东墙南段）。"""
    o = []
    W, D, t = 252.0, 340.0, 7.2
    o.append(box("rd_n", W, t, 0.06, 0, 158, 0.03, M['road']))
    o.append(box("rd_s", W, t, 0.06, 0, -158, 0.03, M['road']))
    o.append(box("rd_w", t, D, 0.06, -128, 0, 0.03, M['road']))
    for nm, sx, sy, ww, hh in (("n", 0, 158, W, 0.14), ("s", 0, -158, W, 0.14)):
        o.append(box(f"rd_l{nm}", ww, hh, 0.02, sx, sy, 0.09, M['roadLn']))
    # 正门进校路：门洞两侧各一段（门内是广场铺装，不再铺路以免闪面）
    o.append(box("rd_gate", 26.0, 9.0, 0.06, 129.0, -82.0, 0.03, M['road']))
    # 生活区南北主路：广场往北，停在报告厅南侧
    o.append(box("rd_c", 7.0, 100.0, 0.06, 28.0, -10.0, 0.03, M['road']))
    for i in range(6):
        o.append(box(f"rd_cd{i}", 0.16, 4.4, 0.02, 28.0, -54 + 16.0 * i, 0.09, M['roadLn']))
    return join(o, "ROADS")


def boundary():
    """围墙：石材矮墙 + 铁艺栏杆 + 墩柱。正门在**东墙南段**（黄岗山路），
       东墙在模型 z 56.5…107.5（y -56.5…-107.5）留 51m 门洞；
       北门在北墙 x=GATE_N[0] 处留 13.6m 门洞。"""
    o = []
    X, Y = 138.0, 170.0
    OPEN = 25.5
    hw, hb = 1.55, 0.55
    segs = [
        # 北墙：在 GATE_N 处留 13.6m 门洞（北门）
        ("N1", (-X + GATE_N[0] - 6.8) / 2, Y, GATE_N[0] - 6.8 + X, True),
        ("N2", (X + GATE_N[0] + 6.8) / 2, Y, X - GATE_N[0] - 6.8, True),
        ("S", 0.0, -Y, 2 * X, True),
        ("W", -X, 0.0, 2 * Y, False),
        # 东墙：门洞以北 244.5m、以南 44.5m（门洞中心 z=100）
        ("EN", X, 56.75, 226.5, False),
        ("ES", X, -138.75, 62.5, False),
    ]
    for nm, sx, sy, ln, alongx in segs:
        lx, ly = (ln, 0.36) if alongx else (0.36, ln)
        o.append(box(f"bd_w{nm}", lx, ly, hb, sx, sy, hb / 2, M['stone']))
        o.append(box(f"bd_r{nm}", lx * 0.995 if alongx else 0.10,
                     ly * 0.995 if not alongx else 0.10,
                     hw, sx, sy, hb + hw / 2, M['steelDk']))
        n = max(1, int(round(ln / 24.4)))
        for i in range(n + 1):
            off = -ln / 2 + ln * i / n
            px, py = (sx + off, sy) if alongx else (sx, sy + off)
            o.append(box(f"bd_p{nm}{i}", 0.52, 0.52, 2.30, px, py, 1.15, M['stoneLt']))
    return join(o, "BOUNDARY")


# ============================================================ 校外城市背景
def block_flat(name, x, y, w, d, h, m=None):
    """远景住宅板楼：墙体 + 每层外凸窗带 + 女儿墙。
       只做剪影，不参与碰撞、不进 META。窗带用深色，远看是"洞"不是"灯"。"""
    o = []
    # 按名字散列取三档墙体色，避免整排天际线一个灰
    _pal = (M['wall'], M['wall2'], M['wall3'])
    m = m or _pal[sum(ord(c) for c in name) % 3]
    m = m or M['wall3']
    o.append(box(name + "_b", w, d, h, x, y, h / 2, m))
    fl = max(2, int(h / 3.0))
    for i in range(1, fl):
        # 窗带只比墙面凸 2.5cm：原来的 7cm 外挑在远景里会读成"一摞盘子"
        o.append(box(f"{name}_w{i}", w + 0.05, d + 0.05, 0.62, x, y, i * 3.0, M['frameDk']))
    o.append(box(name + "_p", w + 0.55, d + 0.55, 0.55, x, y, h + 0.27, M['roofLt']))
    # 单元分隔缝，避免读成一整块积木
    for k in range(1, 3):
        o.append(box(f"{name}_s{k}", 0.18, d + 0.18, h, x - w / 2 + w * k / 3, y, h / 2, M['wall2']))
    return o


def city_context():
    """校外环境：四条城市道路 + 成片远景住区 + 校前街道树。
       目的只有一个——把校园从"浮在空地上"变成"长在城市里"。
       远景全部低模剪影，退到 230m 以外并压低高度，避免读成"围墙"。"""
    o = []
    # 城市道路（比校内道路宽，双向四车道）
    o.append(box("cc_rS", 900, 15.0, 0.06, 0, -190, 0.03, M['road']))
    o.append(box("cc_rN", 900, 15.0, 0.06, 0, 202, 0.03, M['road']))
    o.append(box("cc_rW", 15.0, 900, 0.06, -152, 0, 0.03, M['road']))
    o.append(box("cc_rE", 15.0, 900, 0.06, 152, 0, 0.03, M['road']))
    # 中心虚线
    for i in range(30):
        px = -420 + 29 * i
        o.append(box(f"cc_dS{i}", 9.0, 0.16, 0.02, px + 4.5, -190, 0.09, M['roadLn']))
        o.append(box(f"cc_dN{i}", 9.0, 0.16, 0.02, px + 4.5, 202, 0.09, M['roadLn']))
    for i in range(30):
        py = -420 + 29 * i
        o.append(box(f"cc_dW{i}", 0.16, 9.0, 0.02, -152, py + 4.5, 0.09, M['roadLn']))
        o.append(box(f"cc_dE{i}", 0.16, 9.0, 0.02, 152, py + 4.5, 0.09, M['roadLn']))
    # 人行道
    for nm, sx, sy, ww, dd in (("S", 0, -198, 900, 4.0), ("N", 0, 210, 900, 4.0),
                               ("W", -160, 0, 4.0, 900), ("E", 160, 0, 4.0, 900)):
        o.append(box(f"cc_p{nm}", ww, dd, 0.14, sx, sy, 0.07, M['stoneLt']))

    # 南侧（校门正对）住区：三排低层，留中轴视线通廊
    for i, (px, py, hh) in enumerate(((-300,-268,22),(-246,-292,27),(-192,-270,20),(-140,-294,25),
                                      (140,-272,23),(192,-296,26),(246,-268,21),(300,-290,28))):
        o += block_flat(f"cf_s{i}", px, py, 26, 14, hh, M['wall3'])
    # 东侧街区
    for i,(px,py,hh) in enumerate(((206,-176,26),(224,-118,21),(204,-62,29),(226,-6,23),
                                    (208,50,27),(228,106,20),(206,162,25),(226,214,22))):
        o += block_flat(f"cf_e{i}", px, py, 17, 30, hh, M['wall3'])
    # 西侧街区
    for i,(px,py,hh) in enumerate(((-214,-182,24),(-232,-124,28),(-212,-66,21),(-234,-8,26),
                                    (-214,50,23),(-232,108,27),(-210,166,20),(-230,222,25))):
        o += block_flat(f"cf_w{i}", px, py, 17, 30, hh, M['wall3'])
    # 北侧天际线：更密、高低错落
    for i,(px,py,hh) in enumerate(((-330,300,32),(-286,330,24),(-242,304,36),(-198,332,27),
                                    (-154,306,34),(-110,334,22),(-66,302,38),(-22,330,26),
                                    (22,304,35),(66,332,24),(110,306,37),(154,334,28),
                                    (198,302,33),(242,330,25),(286,306,36),(330,332,23))):
        o += block_flat(f"cf_n{i}", px, py, 28, 16, hh, M['wall3'])

    # 城市道路两侧行道树
    for i in range(26):
        px = -390 + 31 * i
        for py in (-206, 218):
            o.append(cyl(f"cc_t1{i}{py}", 0.15, 2.6, px, py, 0, M['trunk'], 6))
            o.append(sphere(f"cc_c1{i}{py}", 1.8, px, py, 3.9, M['leaf'], 1, 1, .74, 8, 6))
    for i in range(26):
        py = -390 + 31 * i
        for px in (-168, 168):
            o.append(cyl(f"cc_t2{i}{px}", 0.15, 2.6, px, py, 0, M['trunk'], 6))
            o.append(sphere(f"cc_c2{i}{px}", 1.8, px, py, 3.9, M['leaf2'], 1, 1, .74, 8, 6))

    # 校前街道树：沿南侧人行道，只在校门两侧，不挡中轴
    for i in range(13):
        px = -132 + 22 * i
        for py in (-205.0, -175.0):
            if abs(px) < 18:
                continue
            o.append(cyl(f"cc_tr{i}{py}", 0.16, 2.4, px, py, 0, M['trunk'], 6))
            o.append(sphere(f"cc_tc{i}{py}", 2.0, px, py, 3.6, M['leaf2'], 1.0, 1.0, 0.72, 9, 6))
    return join(o, "CITY")


def tree(name, x, y, s=1.0, kind=0):
    """行道树：树干 + 四层树冠。
       冠层故意错开并压扁，避免三球对称的"棒棒糖"；树种按 7:1 混入少量黄绿，
       整片绿地才不会是一块同色积木。"""
    o = []
    th = (2.1 + random.random() * 0.5) * s
    o.append(cyl(f"{name}_t", 0.14 * s, th, x, y, 0, M['trunk'], 7))
    m = (M['leaf'], M['leaf2'], M['leaf3'], M['leaf2'], M['leaf'],
         M['leaf4'], M['leaf3'])[kind % 7]
    r = (1.85 + random.random() * 0.45) * s
    o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.58, m, 1.0, 1.0, 0.70, 10, 7))
    o.append(sphere(f"{name}_c2", r * 0.70, x + r * 0.56, y - r * 0.18, th + r * 1.16, m, 1.0, 0.94, 0.76, 9, 6))
    o.append(sphere(f"{name}_c3", r * 0.60, x - r * 0.52, y + r * 0.24, th + r * 1.30, m, 1.0, 0.92, 0.74, 9, 6))
    o.append(sphere(f"{name}_c4", r * 0.46, x + r * 0.10, y + r * 0.62, th + r * 1.02, m, 1.0, 1.0, 0.72, 8, 5))
    return join(o, name)


# ============================================================ 场地总控（唯一坐标源）
# 以下均为 Blender 坐标：x 向东、y 向北（导出后模型 z = -y）。
#
# 平面图是一张**斜投影轴测图**（不是正北朝上的平面图）：指北针 N 指屏幕右上，
# 东指右下。实测围墙四条边得：东向 ≈ 屏幕 (0.68, 0.74)、北向 ≈ (0.95, -0.31)，
# 即"右"是北的混合、"下"是东南的混合。早先按"上=北"读图，整版布局错了一个方位
# （跑道被放到西北、教学楼放到西南），所以这里全部按反解坐标重排。
#
# 以跑道（177×100 m）作标尺反解出的真实方位（u=东西 0..1，v=南北 0..1）：
#   北门 .64/.08 · 球场 .94/.16 · 女生宿舍 .62/.20 · 运动场 .43/.21
#   男生宿舍 .88/.29 · 教师值班 .82/.39 · 体育馆 .22/.45 · 水池 .78/.47
#   报告厅 .50/.50 · 食堂 .62/.52 · 实验楼 .21/.61 · 综合楼 1.0/.74
#   正门 1.12/.87 · 4号 .58/.89 · 3号 .87/.92 · 2号 .51/1.03 · 1号 .94/1.08
#
# 结论：跑道在**中北部**（不是西北）；实验楼、体育馆在**西侧**；食堂、水池、
# 教师值班、两栋宿舍、球场沿**东侧**由南向北排；四栋教学楼沿**南墙**由西向东
# 排（2号最西 → 4号 → 3号 → 1号最东）；综合楼在**东墙内侧**、正门在**东南角**。
TRK_C = (-12.0, 101.0)         # 运动场中心（南北长轴，贴近北墙）
TRK_L, TRK_R = 64.0, 31.0      # 直道长 / 外圈半径 → 总长 126、总宽 62（含边线外扩）
CRT_C = (106.0, 125.0)         # 室外球场中心（东北角，紧贴东墙）
CRT_W, CRT_D, CRT_G = 27.0, 14.0, 3.0
LAKE_C = (76.0, 24.0)          # 景观池中心（食堂东侧、教师值班用房南侧）
LAKE_S = 0.40                  # 景观池缩放
GATE_E = (138.0, 82.0)         # 正门：东墙南段（黄岗山路），模型 z = 82
GATE_N = (47.0, 170.0)         # 北门：北墙东段（女生宿舍正北）


def _reserved():
    """场地预留区（x0, x1, y0, y1，Blender 坐标）：绿化绝不能落进来。
       全部由上面的场地参数算出，不再手写坐标——手写的那一版和实际点位
       差了 90°（是旋转前的旧布局），树会种到跑道和球场里去。"""
    tx, ty = TRK_C
    cx, cy = CRT_C
    lx, ly = LAKE_C
    cw = (CRT_W + CRT_G) * 2 + 4.0
    ch = (CRT_D + CRT_G) * 2 + 4.0
    return [
        # 运动场（含四面退让带）
        (tx - TRK_R - 9, tx + TRK_R + 9,
         ty - TRK_L / 2 - TRK_R - 9, ty + TRK_L / 2 + TRK_R + 9),
        # 室外球场 + 围网
        (cx - cw / 2 - 4, cx + cw / 2 + 4, cy - ch / 2 - 4, cy + ch / 2 + 4),
        # 景观池
        (lx - 32 * LAKE_S - 3, lx + 32 * LAKE_S + 3,
         ly - 21 * LAKE_S - 3, ly + 21 * LAKE_S + 3),
        # 正门内广场（铺装 + 门前）
        (54, 140, -92, -56),
        # 正门门洞
        (126, 150, -110, -54),
        # 北门 + 门前车行铺装
        (GATE_N[0] - 10, GATE_N[0] + 10, GATE_N[1] - 14, GATE_N[1] + 6),
        # 环路
        (-140, 140, 150, 166),
        (-140, 140, -166, -150),
        (-136, -120, -174, 174),
        # 校内道路：正门进校路（东西）/ 生活区南北路
        (50, 140, -90, -74),
        (20, 36, -96, 86),
    ]


RESERVED = _reserved()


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
    """绿化：候选点 + 预留区排除"""
    o = []
    idx = 0
    # 随机散布 + 11m 最小间距：网格排列会在大俯视里露出整齐的斜行，很像程序生成
    random.seed(20261129)
    cand = []
    for _ in range(1400):
        px = random.uniform(-114, 114)
        py = random.uniform(-158, 150)
        if any((px - cx_) ** 2 + (py - cy_) ** 2 < 11.0 ** 2 for cx_, cy_ in cand):
            continue
        cand.append((px, py))
        if len(cand) >= 210:
            break
    for (px, py) in cand:
        # 6.5m 退让：树干不会戳到墙根、也不会站在门前铺装正中挡镜头
        if blocked(px, py, 6.5):
            continue
        o.append(tree(f"g{idx}", px, py, 0.82 + random.random() * 0.22, idx))
        idx += 1
    for i in range(8):
        for sx in (-1, 1):
            px = sx * 27.2
            py = -74 - 10.0 * i
            if blocked(px, py, 1.5):
                continue
            o.append(box(f"gsh{i}{sx}", 1.5, 7.4, 0.78, px, py, 0.39, M['hedge']))
    for k in range(4):
        px = -96 + 64 * (k % 2)
        py = -100 + 36 * (k // 2)
        if blocked(px, py, 2.0):
            continue
        o.append(box(f"gsod{k}", 14.0, 6.0, 0.10, px, py, 0.05, M['grassDk']))
    return join(o, "GREENERY")


def garden_sw():
    """校门西侧绿地：一圈回环步道 + 中央圆形小广场 + 四条放射径 + 园内树"""
    o = []
    X0, X1, Z0, Z1 = -112.0, -46.0, 52.0, 142.0
    CX, CZ = (X0 + X1) / 2, (Z0 + Z1) / 2
    W = 3.6
    o.append(box("gs_a", X1 - X0, W, 0.10, CX, -(Z0 + W / 2), 0.05, M['pave']))
    o.append(box("gs_b", X1 - X0, W, 0.10, CX, -(Z1 - W / 2), 0.05, M['pave']))
    o.append(box("gs_c", W, Z1 - Z0, 0.10, X0 + W / 2, -CZ, 0.05, M['pave']))
    o.append(box("gs_d", W, Z1 - Z0, 0.10, X1 - W / 2, -CZ, 0.05, M['pave']))
    # 放射径：中央广场连到四条边
    o.append(box("gs_rn", 3.2, CZ - Z0, 0.09, CX, -(Z0 + CZ) / 2, 0.045, M['pave']))
    o.append(box("gs_rs", 3.2, Z1 - CZ, 0.09, CX, -(CZ + Z1) / 2, 0.045, M['pave']))
    o.append(box("gs_re", X1 - CX, 3.2, 0.09, (CX + X1) / 2, -CZ, 0.045, M['pave']))
    o.append(box("gs_rw", CX - X0, 3.2, 0.09, (X0 + CX) / 2, -CZ, 0.045, M['pave']))
    # 中央圆广场 + 花坛
    o.append(disc("gs_pl", CX, -CZ, 8.0, 8.0, 0.0, 0.13, M['pave'], 36))
    o.append(disc("gs_pc", CX, -CZ, 5.6, 5.6, 0.13, 0.19, M['grassDk'], 32))
    o.append(cyl("gs_pm", 1.15, 0.60, CX, -CZ, 0.19, M['stoneLt'], 12))
    o.append(sphere("gs_pt", 2.4, CX, -CZ, 2.3, M['leaf'], 1.0, 0.86, 1.0, 10, 7))
    # 园内树：沿环道内侧一圈 + 四角各两棵
    idx = 0
    for i in range(9):
        px = X0 + 8 + (X1 - X0 - 16) * i / 8
        for pz in (Z0 + 7.0, Z1 - 7.0):
            o.append(tree(f"gt{idx}", px, -pz, 0.82 + random.random() * 0.3, idx))
            idx += 1
    for i in range(5):
        pz = Z0 + 12 + (Z1 - Z0 - 24) * i / 4
        for px in (X0 + 6.5, X1 - 6.5):
            o.append(tree(f"gt{idx}", px, -pz, 0.80 + random.random() * 0.3, idx))
            idx += 1
    return join(o, "GARDEN")


def ground():
    """场地基面：顶面严格落在 z=0"""
    o = []
    o.append(box("gd_env", 760.0, 760.0, 0.40, 0, 0, -0.46, M['cityGnd']))
    o.append(box("gd_kerb", 2 * 141.6, 2 * 173.6, 0.42, 0, 0, -0.24, M['stoneLt']))
    o.append(box("gd_base", 2 * 141.0, 2 * 173.0, 0.40, 0, 0, -0.20, M['grass']))
    return join(o, "GROUND")


def aprons():
    """按 BUILDINGS 统一生成建筑周边散水带（单独成组，不进任何 buildingId）。
       从 5.4m 加宽到 8m，并压一条浅色边石——楼前才有一块真正的硬质场地，
       而不是草坪直接顶到墙根。"""
    o = []
    for b in BUILDINGS:
        cz = -b['z']
        front, back = 10.5, 4.0
        # 北侧实验楼、体育馆离北环路只有几米，散水不能铺到马路上
        if cz - b['d'] / 2 - back < -151.2:
            back = max(1.0, (cz - b['d'] / 2) + 151.2)
        deep = b['d'] + front + back
        cz2 = cz - b['d'] / 2 - back + deep / 2
        wide = b['w'] + 6.0
        o.append(box(f"ap_{b['id']}", wide, deep, 0.09, b['x'], cz2, 0.045, M['paveDk']))
        # 楼前压一条浅色边石，硬质场地才有边界
        o.append(box(f"apf_{b['id']}", wide, 0.55, 0.14,
                     b['x'], cz2 + deep / 2 - 0.275, 0.07, M['stoneLt']))
    return join(o, "APRON")


# ============================================================ 楼间连廊
def corridor(nm, x0, x1, z0, z1, w=5.0, fh=4.2, floors=2):
    """楼间连廊：两层封闭走廊，白墙 + 上下两道连续玻璃带。
       (x0,z0)->(x1,z1) 只支持正南北/正东西。"""
    o = []
    east_west = abs(x1 - x0) > abs(z1 - z0)
    L = abs(x1 - x0) if east_west else abs(z1 - z0)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    h = floors * fh
    if east_west:
        o.append(box(nm + "_b", L, w, h, cx, -cz, h / 2, M['wall2']))
        o.append(box(nm + "_c", L + 0.7, w + 0.7, 0.34, cx, -cz, h + 0.17, M['trim']))
        for f in range(floors):
            for sz in (-1, 1):
                o.append(box(f"{nm}_g{f}{sz}", L * 0.94, 0.10, 2.0,
                             cx, -(cz + sz * (w / 2 + 0.05)), f * fh + 1.9, M['glassLt']))
    else:
        o.append(box(nm + "_b", w, L, h, cx, -cz, h / 2, M['wall2']))
        o.append(box(nm + "_c", w + 0.7, L + 0.7, 0.34, cx, -cz, h + 0.17, M['trim']))
        for f in range(floors):
            for sx in (-1, 1):
                o.append(box(f"{nm}_g{f}{sx}", 0.10, L * 0.94, 2.0,
                             cx + sx * (w / 2 + 0.05), -cz, f * fh + 1.9, M['glassLt']))
    return join(o, nm)


# ============================================================ 总平面
def gate_east(x, z):
    """正门：按老门楼建好，整体转 90° 落到东墙。"""
    ob = gate(0)
    from mathutils import Matrix
    M = Matrix.Translation((x, -z, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
    ob.data.transform(M)
    ob.location = (0, 0, 0)
    return ob


def gate_north(x, y):
    """北门：平面图上女生宿舍东侧的那个侧门（原来 side_gate 写了却从没被调用）。"""
    box("gn_drv", 10.0, 14.0, 0.05, x, y - 8.0, 0.025, M['paveDk'])
    return side_gate(x, y, '北门', 'x')


def plaza_east():
    """正门内广场（东墙南段）：门前铺装 + 钥匙形绿色花坛 + 校训墙 + 旗杆。
       进门先看到花坛（圆头朝里、花柄朝门），绕过去正对报告厅。"""
    o = []
    PX, PW, PD = 100.0, 76.0, 40.0          # 广场中心 x / 宽 / 深 → x 62…138、z 62…102
    o.append(box("pe_f", PW, PD, 0.12, PX, -82.0, 0.06, M['pave']))
    for sz in (-1, 1):
        o.append(box(f"pe_e{sz}", PW, 0.55, 0.20, PX, -(82.0 + sz * 20.0), 0.10, M['stoneLt']))

    # 钥匙形花坛：圆头（里）+ 花柄（外，朝校门）
    BX, BZ, BR = 105.0, 82.0, 12.5
    o.append(disc("pe_bd0", BX, -BZ, BR + 1.30, BR + 1.30, 0.10, 0.34, M['stoneLt'], 56))
    o.append(disc("pe_bd1", BX, -BZ, BR, BR, 0.34, 0.42, M['grassDk'], 52))
    o.append(disc("pe_bd2", BX, -BZ, BR - 2.30, BR - 2.30, 0.42, 0.50, M['hedge'], 48))
    o.append(disc("pe_bd3", BX, -BZ, BR - 4.30, BR - 4.30, 0.50, 0.58, M['grass'], 44))
    # 花柄
    o.append(box("pe_st0", 9.6, 9.6, 0.24, 121.0, -BZ, 0.22, M['stoneLt']))
    o.append(box("pe_st1", 8.8, 8.2, 0.26, 121.0, -BZ, 0.36, M['grassDk']))
    for sz in (-1, 1):
        o.append(box(f"pe_st2{sz}", 8.2, 1.5, 0.26, 121.0, -(BZ + sz * 3.1), 0.48, M['hedge']))
    # 花坛里的树与灌木（俯视上是一团绿，不是空花池）
    o.append(tree("pe_tr0", BX - 4.2, -(BZ + 3.6), 1.15, 71))
    for k, (tx, ty) in enumerate(((BX - 6.6, -BZ + 5.4), (BX + 5.4, -BZ - 5.6), (BX + 3.4, -BZ + 6.2))):
        o.append(sphere(f"pe_sh{k}", 1.30, tx, ty, 0.62, M['leaf3'], 1.0, 0.80, 1.0, 10, 7))

    # 校训墙（广场北侧，面向广场）
    o.append(box("pe_tw", 16.0, 0.60, 3.4, 100.0, -64.0, 1.70, M['white']))
    o.append(box("pe_twc", 16.6, 0.95, 0.26, 100.0, -64.0, 3.52, M['stoneLt']))
    o.append(label("pe_mt", "明德敬业　正己立人", 1.02, 100.0, -64.34, 2.10, M['gold'], 'S'))
    # 旗杆（花坛南侧）
    for i, xx in enumerate((96.0, 102.0, 108.0)):
        o.append(cyl(f"pe_flag{i}", 0.10, 13.0, xx, -98.0, 0, M['steel'], 8))
        o.append(box(f"pe_fl{i}", 0.05, 1.9, 1.25, xx + 0.05, -98.95, 11.75,
                     M['red'] if i == 0 else M['white']))
        o.append(disc(f"pe_fb{i}", xx, -98.0, 0.65, 0.65, 0, 0.42, M['stoneLt'], 18))
    # 挡车球（门洞内侧，避开中轴花坛）
    for i, zz in enumerate((66.0, 70.0, 94.0, 98.0)):
        o.append(sphere(f"pe_ball{i}", 0.36, 134.0, -zz, 0.36,
                        M['stoneLt'], 1, 1, 1, 12, 9))
    return join(o, "PLAZA")


def build_all():
    """按平面图重排（北 = -z，东 = +x）。方位按跑道标尺反解，见 TRK_C 上方注释：
       运动场在中北部（长轴南北，贴北墙）；西侧自北向南是体育馆、实验楼；
       报告厅在体育馆东南、跑道南端西南侧；食堂在跑道南侧；
       东侧由北向南是女生宿舍、球场（东北角）、男生宿舍、教师值班用房、
       景观池、图书馆、综合楼；四栋教学楼沿南墙由西向东 2→4→3→1；
       正门在东南角（东墙南段），北门在北墙东段。
       函数参数 y 为 Blender 坐标，模型 z = -y。
    """
    ground()
    roads()
    boundary()
    gate_east(*GATE_E)
    gate_north(*GATE_N)
    plaza_east()
    detail_furniture()
    # 运动场：中北部，南北长轴（直道 72 + 弯道 34 ≈ 140×68）
    track(TRK_C[0], TRK_C[1], TRK_L, TRK_R - 9.6, TRK_R, 'y')
    # 室外球场：东北角，紧贴东墙
    courts(CRT_C[0], CRT_C[1], CRT_W, CRT_D, CRT_G)
    # 景观池：食堂东侧、教师值班用房南侧
    lake(LAKE_C[0], LAKE_C[1], LAKE_S)

    # 实验楼：西侧中部，U 形带内院（平面图最西的一栋）
    u_building('LAB', 'LAB',
               [(-80, -41.5, 41, 12), (-95, -27.5, 12, 18), (-65, -27.5, 12, 18)],
               5, 4.4, '实验楼', M['blueRoof'], kind='lab',
               garden=(-80, -27.5, 6.4))

    # 西侧：体育馆在实验楼东北
    gym('GYM', 'GYM', 42, 28, -76, 18, '体育馆')

    # 报告厅：正门内广场尽头，正对花坛与大门（入口朝东）
    hall_east('HALL', 'HALL', 40, 22, 42, 76, '报告厅')

    # 教学楼：平面图共五栋（2/4/5/3/7），沿南墙与西南角成组
    u_building('T05', 'T05',
               [(-62, -135, 50, 11), (-77, -122, 12, 16), (-47, -122, 12, 16)],
               5, 4.2, '5号教学楼', M['blueRoof'], garden=(-62, -122, 6.0))
    u_building('T02', 'T02',
               [(4, -155, 50, 11), (-11, -142, 12, 16), (19, -142, 12, 16)],
               5, 4.2, '2号教学楼', M['blueRoof'], garden=(4, -142, 6.0))
    u_building('T04', 'T04',
               [(22, -112, 42, 10), (9, -101, 11, 15), (35, -101, 11, 15)],
               5, 4.2, '4号教学楼', M['blueRoof'], garden=(22, -101, 5.5))
    u_building('T03', 'T03',
               [(92, -95, 54, 12), (71, -109, 12, 16), (113, -109, 12, 16)],
               5, 4.2, '3号教学楼', M['blueRoof'], garden=(92, -109, 7.0))
    u_building('T07', 'T07',
               [(105, -150, 52, 10), (86, -139, 13, 16), (124, -139, 13, 16)],
               5, 4.2, '7号教学楼', M['blueRoof'], garden=(105, -139, 6.0))

    # 中部：食堂在跑道南侧
    canteen('CAN', 'CAN', 44, 30, 56, 6, '食堂')

    # 东侧自南向北：综合楼（东墙内侧，正门以北）、教师值班用房
    teaching('ZH', 'ZH', 50, 24, 5, 112, -47, 4.2, '综合楼', pv=False)

    # 生活区：女生宿舍（跑道东北、北门南）、男生宿舍（东侧）、教师值班用房
    dorm('D01', 'D01', 42, 24, 7, 52, 106, 3.15, '女生宿舍')
    dorm('D02', 'D02', 50, 24, 7, 102, 80, 3.15, '男生宿舍')
    dorm('SF', 'SF', 32, 18, 4, 86, 48, 3.05, '教师值班用房')

    # 楼间连廊：4号—3号（东西）、3号—1号（南北），还原平面图里的连廊关系
    corridor('LNK1', 43.0, 65.0, 105.0, 105.0)
    corridor('LNK2', 100.0, 100.0, 117.0, 131.0)
    corridor('LNK3', 10.0, 10.0, 117.0, 134.0)

    aprons()
    # 绿化必须放在所有建筑之后：blocked() 是拿 BUILDINGS 判定的，
    # 原来先种树后盖楼，楼体避让永远命中不了，树会长到墙根和门厅前面
    greenery()
    city_context()


# ============================================================ 总平面旋转
def rotate_site():
    """把整个场地绕 Z 轴旋转 +90°：正门从南墙转到东墙（黄岗山路一侧），
       操场长轴随之变成南北向。卫星图上正门就在东南角、跑道南北长轴，
       之前按南门建的整张总平面相当于转错了 90°。"""
    from mathutils import Matrix
    R = Matrix.Rotation(math.pi / 2, 4, 'Z')
    bpy.context.view_layer.update()
    for ob in list(bpy.context.scene.objects):
        if ob.parent is None:
            ob.matrix_world = R @ ob.matrix_world
    bpy.context.view_layer.update()
    for b in BUILDINGS:
        x, z = b['x'], b['z']
        b['x'], b['z'] = z, -x
        b['w'], b['d'] = b['d'], b['w']


def rot_pt(x, z):
    return (z, -x)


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
        print("体量自检：%d 栋建筑互不相交" % len(BUILDINGS))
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
    # Draco：11MB 的盒子森林压到 ~2MB，老手机和老电脑才载得动
    export_draco_mesh_compression_enable=True,
    export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14,
    export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12,
)

META = {
    "name": "南昌市外国语学校 · 九龙湖校区",
    "buildings": BUILDINGS,
    # 分区直接用建好后的真实坐标生成，不再手写——手写那版是旋转 90° 之前的
    # 旧点位（"实验楼"写成 -132,98，而实际在 -107,20），点区域/传送会飞到空地
    "zones": (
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
    "map": {"x0": -176, "x1": 176, "z0": -190, "z1": 190},
}
with open(os.path.join(OUT, "campus_v3_meta.json"), "w", encoding="utf-8") as f:
    json.dump(META, f, ensure_ascii=False, indent=1)

print("exported", glb, os.path.getsize(glb))
print("meta written", len(BUILDINGS), "buildings")

# 可选：重建后直接渲染正交俯视图，用于和卫星影像对照
if os.environ.get("TOP_RENDER"):
    bpy.ops.object.camera_add(location=(0, 0, 700))
    _cam = bpy.context.object
    _cam.rotation_euler = (0, 0, 0)
    _cam.data.type = 'ORTHO'
    _cam.data.ortho_scale = 400
    bpy.context.scene.camera = _cam
    _sc = bpy.context.scene
    _sc.render.engine = 'BLENDER_WORKBENCH'
    _sc.render.resolution_x = 900
    _sc.render.resolution_y = 900
    _sc.render.resolution_percentage = 100
    _sc.render.image_settings.file_format = 'PNG'
    _sc.display.shading.color_type = 'MATERIAL'
    _sc.display.shading.light = 'FLAT'
    if _sc.world is None:
        _sc.world = bpy.data.worlds.new('render_bg')
    _sc.world.color = (0.93, 0.94, 0.95)
    _sc.render.filepath = os.path.join(os.path.dirname(OUT), "_acc6", "top_new.png")
    bpy.ops.render.render(write_still=True)
    print("top render saved", _sc.render.filepath)
