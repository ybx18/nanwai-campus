# -*- coding: utf-8 -*-
"""
南昌市外国语学校 九龙湖校区（高中部）· 当前建模脚本（第四代）
Blender 4.5 无头运行： blender -b -noaudio --python build_v4.py

注意：本文件由 build_v3.py 演进而来，早期注释里残留的 "build_v3.py"
命令是笔误。当前唯一在用的建模脚本是本文件，坐标源在 layout/layout.py。
历史版本 build_campus.py / build_v2.py / build_v3.py / build_v3_backup.py
仅作存档，不要再改它们。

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
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'layout'))
import layout as LY_TOP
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
    'blueRoof': mat('blueRoof', (0.096, 0.204, 0.404), 0.44, 0.26),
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
    'roadPink': mat('roadPink', (0.560, 0.315, 0.310), 0.93),
    'roadCream': mat('roadCream', (0.700, 0.640, 0.520), 0.94),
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
    'waterLt':  mat('waterLt',  (0.110, 0.320, 0.340), 0.22, 0.05),
    'flowerR':  mat('flowerR',  (0.760, 0.180, 0.160), 0.90),
    'flowerY':  mat('flowerY',  (0.880, 0.680, 0.170), 0.90),
    'flagYel':  mat('flagYel',  (0.820, 0.700, 0.240), 0.86),
    'soil':     mat('soil',     (0.285, 0.225, 0.170), 0.97),
    'flowerP':  mat('flowerP',  (0.600, 0.340, 0.560), 0.90),
    'flowerW':  mat('flowerW',  (0.920, 0.900, 0.860), 0.90),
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

# 字体：Noto Sans SC（思源黑体简体）子集，SIL Open Font License 1.1。
# 不依赖微软雅黑/黑体/宋体——那些是系统专有字体，不能随项目分发。
# 子集由 C:/Windows/Fonts/NotoSansSC-VF.ttf 固定到 wght=500 后生成，
# 只含本项目用得到的 857 个字符，许可证见 assets/fonts/OFL.txt。
FONT_CN = None
_FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'fonts')
for _f in (os.path.join(_FONT_DIR, 'NotoSansSC-Medium-subset.ttf'),
           "C:/Windows/Fonts/NotoSansSC-VF.ttf",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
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


def pv_flat(objs, nm, w, d, x, y, z, tilt=0.20, rowgap=2.5):
    """平屋面光伏：南向小倾角组件阵列 + 组件支架。航拍里宿舍/综合楼屋顶就是这样一片片排开。"""
    n = max(1, int(d / rowgap))
    dh = d / n
    ncol = max(2, int(w / 3.2))
    for r in range(n):
        py = y - d / 2 + dh * (r + 0.5)
        for k in range(ncol):
            px = x - w / 2 + (w / ncol) * (k + 0.5)
            objs.append(box(f"{nm}_pv{r}_{k}", w / ncol - 0.30, 1.60, 0.07,
                            px, py, z + 0.30, M['solar'], rx=tilt))
        for k in range(ncol + 1):
            px = x - w / 2 + (w / ncol) * k
            objs.append(box(f"{nm}_pvl{r}_{k}", 0.09, 0.09, 0.46,
                            px, py, z + 0.17, M['steelDk']))


def ac_units(objs, nm, x, y, w, d, side, floors, fh, every=2, dense=False):
    """空调机位：外挑挂板 + 机体，整体在墙面之外"""
    cx, cy, L, nx, ny, horiz = _face(x, y, w, d, side)
    n = max(1, int(L / 4.0))
    for f in range(1, floors):
        if f % every:
            continue
        for i in range(n):
            if (not dense) and (i + f) % 2:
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
    rh = min(6.8, d * 0.30 + 1.2)
    roof_gable(o, nm, w, d, x, y, h + 0.22, rh, roof_m or M['blueRoof'], 0.85, 'x')
    if pv:
        solar(o, nm, w, d, x, y, h + 0.22, rh, 0.85, 3, 5)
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
    CLOTH = (M['white'], M['trim'], M['roofLt'], M['flowerR'], M['courtB'])
    for f in range(1, floors):
        z = f * fh
        o.append(box(f"{nm}_bs{f}", w * 0.84, 1.35, 0.16, x, y - d / 2 - 0.67, z + 0.08, M['stoneLt']))
        o.append(box(f"{nm}_br{f}", w * 0.84, 0.10, 1.02, x, y - d / 2 - 1.30, z + 0.60, M['trim']))
        for i in range(2):
            o.append(box(f"{nm}_bp{f}{i}", 0.34, 0.34, fh, x - w * 0.20 + w * 0.40 * i,
                         y - d / 2 - 1.10, z + fh / 2, M['wall']))
        # 晾晒：栏板上方拉一根杆，挂两三件。远景只要剪影，但"有人住"立刻出来了
        if random.random() < 0.64:
            ry = y - d / 2 - 1.24
            o.append(box(f"{nm}_cr{f}", w * 0.60, 0.035, 0.035, x, ry, z + 1.60, M['steelDk']))
            for k in range(3):
                kw = 0.34 + random.random() * 0.24
                kh = 0.48 + random.random() * 0.36
                kx = x - w * 0.26 + k * w * 0.20 + random.random() * 0.09
                o.append(box(f"{nm}_cw{f}_{k}", kw, 0.02, kh, kx, ry + 0.03,
                             z + 1.58 - kh / 2, CLOTH[(f + k) % 5]))
    # 楼梯间凸出（北侧）
    ac_units(o, nm, x, y, w, d, 'S', floors, fh, every=1, dense=True)
    ac_units(o, nm, x, y, w, d, 'N', floors, fh, every=2)
    o.append(box(nm + "_stair", 4.4, 1.4, h + 3.6, x + w * 0.22, y + d / 2 + 0.7, (h + 3.6) / 2, M['wall']))
    o.append(box(nm + "_stairg", 2.4, 0.10, h * 0.72, x + w * 0.22, y + d / 2 + 1.42, h * 0.36 + 1.2, M['glass']))
    o.append(box(nm + "_cor", w + 0.55, d + 0.55, 0.34, x, y, h + 0.02, M['trim']))
    # 平屋面 + 女儿墙 + 满铺光伏（航拍 027s / 028s / 104s：宿舍都是平顶铺太阳能板）
    o.append(box(nm + "_rf", w - 0.2, d - 0.2, 0.32, x, y, h + 0.32, M['roofLt']))
    # 女儿墙：四面矮墙 + 压顶。**不能沿用 parapet() 的整块盖板**——那会把屋面光伏全盖住
    PW, PD2, PH, PT = w + 0.30, d + 0.30, 1.05, 0.24
    for tag, sx, sy, sw, sd in (("S", 0, -PD2 / 2 + PT / 2, PW - 2 * PT, PT),
                                ("N", 0, PD2 / 2 - PT / 2, PW - 2 * PT, PT),
                                ("W", -PW / 2 + PT / 2, 0, PT, PD2 - 2 * PT),
                                ("E", PW / 2 - PT / 2, 0, PT, PD2 - 2 * PT)):
        o.append(box(f"{nm}_pp{tag}", sw, sd, PH, x + sx, y + sy, h + 0.46 + PH / 2, M['trim']))
        o.append(box(f"{nm}_ppc{tag}", sw + 0.12, sd + 0.12, 0.10,
                     x + sx, y + sy, h + 0.46 + PH + 0.05, M['stoneLt']))
    pv_flat(o, nm, w - 4.0, d - 4.5, x, y, h + 0.48, 0.20, 2.4)
    # 屋顶设备：航拍 110s / 120s 除了光伏，还有一排水箱和集热板。
    # 这些铁疙瘩是"这栋楼在用"的证据，纯色屋面看着就像效果图。
    for i in range(2):
        cx = x - w * 0.28 + i * w * 0.56
        cy = y + d * 0.30
        o.append(box(f"{nm}_flp{i}", 1.9, 1.9, 0.22, cx, cy, h + 0.60, M['steelDk']))
        o.append(cyl(f"{nm}_fl{i}", 0.56, 1.45, cx, cy, h + 0.71, M['steel'], 12))
        o.append(cyl(f"{nm}_flc{i}", 0.59, 0.10, cx, cy, h + 2.16, M['steelDk'], 12))
    # 太阳能集热器：斜置深色板 + 侧支架，宿舍屋面最常见的一组
    for i in range(3):
        cx = x - w * 0.30 + i * 2.35
        o.append(box(f"{nm}_sc{i}", 1.95, 1.35, 0.09, cx, y - d * 0.26,
                     h + 1.06, M['solar'], rx=0.40))
        o.append(box(f"{nm}_scs{i}", 0.09, 1.30, 0.58, cx - 1.02,
                     y - d * 0.26, h + 0.90, M['steelDk']))
    # 屋面风帽 + 检修钢梯（贴西山墙）
    for i, (fx, fy) in enumerate(((-w * 0.10, d * 0.06), (w * 0.16, -d * 0.10))):
        o.append(box(f"{nm}_rv{i}", 0.85, 0.85, 0.55, x + fx, y + fy, h + 0.78, M['steel']))
        o.append(cyl(f"{nm}_rvc{i}", 0.47, 0.12, x + fx, y + fy, h + 1.09, M['steelDk'], 10))
    lx = x - w / 2 - 0.34
    for sx in (-0.30, 0.30):
        o.append(box(f"{nm}_ldr{sx}", 0.07, 0.07, h + 1.4, lx + sx, y + d * 0.34,
                     (h + 1.4) / 2, M['steelDk']))
    for k in range(int((h + 1.2) / 1.1)):
        o.append(box(f"{nm}_lds{k}", 0.58, 0.06, 0.05, lx, y + d * 0.34,
                     0.55 + k * 1.1, M['steelDk']))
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
        facade(o, nm, x, y, w, d, side, floors, fh, first_sill=1.05, bay=5.0, pier=1.45)
    corner_cols(o, nm, x, y, w, d, h, 0.56)
    plinth(o, nm, x, y, w, d, 0.95)
    for f in range(1, floors):
        o.append(box(f"{nm}_cl{f}", w + 0.24, d + 0.24, 0.18, x, y, f * fh, M['trim']))
    o.append(box(nm + "_cor", w + 0.52, d + 0.52, 0.30, x, y, h + 0.04, M['trim']))
    if roof_m:
        rh = min(7.4, min(w, d) * 0.34 + 0.9)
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
    # 庭院：铺装 + 四块草坪 + 十字步道 + 圆形花坛
    cw, cd = x1 - x0, y1 - y0
    ccx, ccy = (x0 + x1) / 2, (y0 + y1) / 2
    o.append(box(nm + "_cyt", cw - 1.2, cd - 1.2, 0.10, ccx, ccy, 0.05, M['pave']))
    if cw > 26 and cd > 26:
        gw, gd = (cw - 14) / 2, (cd - 14) / 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                o.append(box(f"{nm}_lawn{sx}{sy}", gw, gd, 0.12,
                             ccx + sx * (cw / 4 + 1.6), ccy + sy * (cd / 4 + 1.6),
                             0.11, M['grass']))
                o.append(box(f"{nm}_lawne{sx}{sy}", gw, 0.5, 0.16,
                             ccx + sx * (cw / 4 + 1.6),
                             ccy + sy * (cd / 4 + 1.6) + sy * (gd / 2 - 0.25),
                             0.13, M['hedge']))
        # 十字步道
        o.append(box(nm + "_px", 4.2, cd - 6.0, 0.14, ccx, ccy, 0.12, M['stoneLt']))
        o.append(box(nm + "_py", cw - 6.0, 4.2, 0.14, ccx, ccy, 0.12, M['stoneLt']))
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
    """校门（航拍 000–002s 实测）：
       一整块白色石材过梁 + 门额金字校名（中英双行）+ 梁顶一排万国旗，
       钟楼在过梁东端、与门楼连成一体；门洞下是伸缩门。西侧不设门卫室（实景没有）。"""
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
    # 校名：中文大字 + 底下一行英文小字（实景就是这样两行）
    for face, sy in (('S', -1), ('N', 1)):
        o.append(label(f"gt_name{face}", "南昌市外国语学校", 2.35, 0, y + sy * 1.84,
                       LIN + 1.16, M['gold'], face))
        o.append(label(f"gt_en{face}", "Nanchang Foreign Language School", 0.55,
                       0, y + sy * 1.84, LIN + 0.10, M['gold'], face))

    # 梁顶一排万国旗：白色细杆 + 各国旗，间隔 2.2m，微微左右错落
    FLAG_COL = (M['red'], M['flagYel'], M['courtB'], M['flagYel'], M['white'],
                M['flowerP'], M['red'], M['leaf3'], M['courtB'], M['gold'])
    TOPZ = LIN + 2.16
    for i in range(21):
        fx = -22.0 + 2.2 * i
        o.append(cyl(f"gt_fp{i}", 0.045, 2.35, fx, y, TOPZ, M['steel'], 6))
        o.append(box(f"gt_fl{i}", 0.92, 0.03, 0.58, fx + 0.47, y,
                     TOPZ + 1.98, FLAG_COL[i % len(FLAG_COL)]))

    # 伸缩门：半开两扇，收在门洞两侧
    for i, sx in enumerate((-15.2, 15.2)):
        for k in range(7):
            o.append(cyl(f"gt_bar{i}{k}", 0.055, 5.4, sx + (k - 3) * 0.60, y - 1.3, 0.4, M['steel'], 6))
        o.append(box(f"gt_bart{i}", 4.4, 0.10, 0.10, sx, y - 1.3, 5.85, M['steel']))
        o.append(box(f"gt_barb{i}", 4.4, 0.10, 0.10, sx, y - 1.3, 0.55, M['steel']))
    # 东端：钟楼与门楼连成一体（实景 010s：灰石方塔、四面钟、下方是门洞雨棚）
    TX = 26.6
    o.append(box("gtt", 5.0, 5.0, 16.0, TX, y, 8.0, M['stone']))
    o.append(box("gtt_b", 5.6, 5.6, 1.1, TX, y, 0.55, M['stoneLt']))
    o.append(box("gtt_c", 5.6, 5.6, 0.40, TX, y, 16.10, M['stoneLt']))
    o.append(box("gtt_top", 4.6, 4.6, 0.30, TX, y, 16.45, M['trim']))
    # 顶部百叶段：塔身内缩，四面立竖向薄板（实景 100s 是灰色石材塔 + 百叶开口）
    o.append(box("gtt_lv", 4.4, 4.4, 2.2, TX, y, 13.55, M['dark']))
    for side in (-1, 1):
        for i in range(9):
            t = -1.9 + 3.8 * i / 8.0
            o.append(box(f"gtt_lvS{i}{side}", 0.16, 0.10, 2.1,
                         TX + t, y + side * 2.22, 13.55, M['stoneLt']))
            o.append(box(f"gtt_lvE{i}{side}", 0.10, 0.16, 2.1,
                         TX + side * 2.22, y + t, 13.55, M['stoneLt']))
    for nm, ox, oy, face in (("S", 0, -2.52, 'S'), ("N", 0, 2.52, 'N'),
                             ("W", -2.52, 0, 'W'), ("E", 2.52, 0, 'E')):
        # 钟面必须是"竖着的圆盘"：cyl 默认轴沿 Z（躺平），要绕 X/Y 转 90°
        if face in ('S', 'N'):
            d = cyl(f"gt_dial{nm}", 1.55, 0.10, TX + ox, y + oy, 11.6, M['white'], 24)
            d.rotation_euler = (math.pi / 2 if face == 'S' else -math.pi / 2, 0, 0)
            o.append(d)
            o.append(box(f"gt_h1{nm}", 0.08, 0.05, 1.05, TX, y + oy + (-0.16 if face == 'S' else 0.16),
                         12.10, M['dark']))
            o.append(box(f"gt_h2{nm}", 0.85, 0.05, 0.08, TX + 0.18,
                         y + oy + (-0.16 if face == 'S' else 0.16), 11.60, M['dark']))
        else:
            d = cyl(f"gt_dial{nm}", 1.55, 0.10, TX + ox, y, 11.6, M['white'], 24)
            d.rotation_euler = (0, math.pi / 2 if face == 'E' else -math.pi / 2, 0)
            o.append(d)
            o.append(box(f"gt_h1{nm}", 0.05, 0.08, 1.05, TX + ox + (-0.16 if face == 'W' else 0.16),
                         y, 12.10, M['dark']))
            o.append(box(f"gt_h2{nm}", 0.05, 0.85, 0.08, TX + ox + (-0.16 if face == 'W' else 0.16),
                         y + 0.18, 11.60, M['dark']))
    # 钟楼门洞与雨棚（朝校门内侧）
    o.append(box("gtt_d", 1.7, 0.14, 3.0, TX, y - 2.54, 1.5, M['frameDk']))
    o.append(box("gtt_can", 7.0, 3.4, 0.28, TX, y - 3.6, 4.55, M['trim']))
    # 东侧矮墙：连到钟楼外，墙顶也插一排小旗（实景门楼右侧就是这样）
    o.append(box("gtw", 9.0, 1.2, 2.6, 34.0, y, 1.3, M['stone']))
    o.append(box("gtwc", 9.4, 1.6, 0.24, 34.0, y, 2.66, M['stoneLt']))
    for i in range(5):
        fx = 30.2 + 1.9 * i
        o.append(cyl(f"gt_wfp{i}", 0.04, 1.9, fx, y, 2.78, M['steel'], 6))
        o.append(box(f"gt_wfl{i}", 0.70, 0.03, 0.44, fx + 0.35, y, 4.36,
                     FLAG_COL[(i + 3) % len(FLAG_COL)]))
    # 门洞地面铺装与轨道
    o.append(box("gt_rail", 34.0, 0.34, 0.12, 0, y - 1.3, 0.06, M['steelDk']))
    o.append(box("gt_drv", 33.0, 12.0, 0.05, 0, y, 0.025, M['pave']))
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
    # 广场不设旗杆：实际校园只有运动场升旗台那一根，见 flag_deck()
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
    # 广场长椅（校前花坛两侧，正门内 z≈128）
    for i, xx in enumerate((-83.0, -31.0)):
        for sz in (-1, 1):
            zz = 128.0 + sz * 15.0
            o.append(box(f"bn{i}{sz}s", 2.20, 0.64, 0.10, xx, -zz, 0.45, M['bench']))
            o.append(box(f"bn{i}{sz}b", 2.20, 0.10, 0.44, xx, -(zz + sz * 0.27), 0.70, M['bench']))
            for dx in (-0.82, 0.82):
                o.append(box(f"bn{i}{sz}l{dx}", 0.10, 0.58, 0.42, xx + dx, -zz, 0.21, M['steelDk']))
    # 果皮箱
    for xx in (-86.0, -28.0):
        for sz in (-1, 1):
            o.append(cyl(f"bin{xx}{sz}", 0.26, 0.86, xx, -(128 + sz * 14.0), 0, M['steelDk'], 10))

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

    # 中央南北主路（n1, x≈-33）两侧
    for i, zz in enumerate((-70.0, -30.0, 10.0, 50.0)):
        lamp(f"lpA{i}", -39.0, zz, -1, 0)
        lamp(f"lpB{i}", -27.0, zz, 1, 0)
    # 校前广场横轴（z≈128）南北各一排。
    # 中轴（x=-57）上不放灯杆：单独立在中轴正中的一根杆，远看会被读成旗杆。
    for i, xx in enumerate((-96.0, -18.0)):
        lamp(f"lpC{i}", xx, 116.0, 0, 1)
        lamp(f"lpD{i}", xx, 140.0, 0, -1)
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
        o.append(box(f"tr_ms{i}", 2 * r_in - 1.2, L / 9, 0.008,
                     cx, cy - L / 2 + L * (i + 0.5) / 9, 0.126, M['turfDk']))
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
    ob = join(o, "TRACK")
    if axis == 'x' and ob:
        from mathutils import Matrix
        m = (Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
             @ Matrix.Translation((-cx, -cy, 0)))
        ob.data.transform(m)
        ob.data.update()
    return ob


def grandstand(cx, cy, r_out, length=56.0, gap=2.4):
    """看台：跑道**北侧外沿之外**，台身整体不落在跑道上。

    上一版把看台写死成随跑道一起旋转的局部坐标，转 90° 之后前沿只剩
    5.2m 的余量、台身一路压到红色跑道上，看起来像是"跑道里长出来的台阶"。
    这一版单独按世界坐标建，前沿从跑道垫层外沿（r_out + 3.4）再退 gap，
    依次往北抬升，跑道、垫层、看台三者互不相交。

    形制：5 级混凝土座阶 + 后排挡墙 + 两端上下楼梯 + 台前铺装。
    注意这是**看台**，不是主席台；实景北侧只有矮围网和绿化，看台属于
    项目自加的观赛设施，不与任何一栋建筑发生关系。
    """
    o = []
    y0 = cy + r_out + 3.4 + gap          # 第一级前缘：跑道垫层外沿再退 2.4m
    n, depth, rise = 5, 1.80, 0.46
    # 台前铺装：把看台与跑道垫层的草地分开，避免两块面共面打架
    o.append(box("gs_apron", length + 6.0, gap - 0.1, 0.12,
                 cx, y0 - (gap - 0.1) / 2.0, 0.06, M['pave']))
    # 5 级座阶：每级做通高实体，前沿逐级后退，远看是规整的台阶而不是一摞板
    for i in range(n):
        h = rise * (i + 1)
        o.append(box(f"gs_tep{i}", length, depth, h,
                     cx, y0 + depth * (i + 0.5), h / 2.0 + 0.02, M['stoneLt']))
    top_y = y0 + depth * n
    # 后排挡墙（兼作最高一级的靠背）
    o.append(box("gs_back", length + 1.2, 0.50, 3.00,
                 cx, top_y + 0.25, 1.50, M['wall3']))
    o.append(box("gs_cap", length + 1.6, 0.72, 0.18,
                 cx, top_y + 0.25, 3.05, M['stone']))
    # 两端上下楼梯：10 级小踏步，从台前地面爬到最高一级
    for s in (-1, 1):
        sx = cx + s * (length / 2.0 + 1.6)
        for k in range(10):
            h = rise * n * (k + 1) / 10.0
            o.append(box(f"gs_st{s}{k}", 3.0, depth * n / 10.0, h,
                         sx, y0 + depth * n * (k + 0.5) / 10.0,
                         h / 2.0 + 0.02, M['stone']))
    return join(o, "GRANDSTAND")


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
    # —— 湖周浅黄色弯曲步道（任务书五·1）：闭合曲线带，半径随角度起伏，不是同心正圆
    def wave(a0, b0, phase, amp):
        pts = []
        for i in range(64):
            t = 2 * math.pi * i / 64
            w = 1.0 + amp * math.sin(3 * t + phase) + 0.05 * math.cos(5 * t - phase)
            pts.append((cx + math.cos(t) * a0 * sc * w,
                        cy + math.sin(t) * b0 * sc * w))
        return pts
    o.append(ring_pts("lk_path", wave(34.5, 23.0, 0.6, 0.055),
                      wave(31.8, 20.6, 0.6, 0.055), 0.18, 0.26, M['roadCream']))
    # 湖滨草坪：北侧与东侧两块，给花境和树做底
    o.append(disc("lk_lawnN", cx + 2.0 * sc, cy + 22.5 * sc, 20.0 * sc, 5.2 * sc,
                  0.10, 0.19, M['grass'], 36))
    o.append(disc("lk_lawnE", cx + 26.0 * sc, cy - 2.0 * sc, 5.6 * sc, 11.0 * sc,
                  0.10, 0.19, M['grass'], 30))
    # —— 彩色花卉（任务书五·1）：北岸橙红+金黄花境、东岸紫色花境、岸边点缀白花
    fcol = [M['flowerR'], M['flowerY'], M['flowerP'], M['flowerW']]
    fi = 0
    for band, (bx, by, ax, ay, cnt, pal) in enumerate((
            (cx + 1.0 * sc, cy + 22.0 * sc, 18.0 * sc, 4.0 * sc, 16, (0, 1, 0, 1)),
            (cx + 26.0 * sc, cy - 2.0 * sc, 4.2 * sc, 10.0 * sc, 10, (2, 2, 3, 2)))):
        for i in range(cnt):
            t = 2 * math.pi * i / cnt
            fx = bx + math.cos(t) * ax * (0.35 + 0.65 * ((i * 7) % cnt) / cnt)
            fy = by + math.sin(t) * ay * (0.35 + 0.65 * ((i * 5) % cnt) / cnt)
            m = fcol[pal[i % len(pal)]]
            o.append(sphere(f"lk_fl{fi}a", 0.72 * sc, fx, fy, 0.62 * sc,
                            m, 1.0, 1.0, 0.55, 8, 5))
            o.append(sphere(f"lk_fl{fi}b", 0.52 * sc, fx + 0.7 * sc, fy + 0.4 * sc,
                            0.54 * sc, m, 1.0, 1.0, 0.55, 8, 5))
            fi += 1
    # 灌木球：沿弯曲步道内侧散点，打断"光秃秃一圈水"的观感
    for i in range(14):
        t = 2 * math.pi * (i + 0.5) / 14
        w = 1.0 + 0.055 * math.sin(3 * t + 0.6)
        sx = cx + math.cos(t) * 29.6 * sc * w
        sy = cy + math.sin(t) * 18.6 * sc * w
        o.append(sphere(f"lk_sh{i}", (0.9 + (i % 3) * 0.2) * sc, sx, sy,
                        (0.9 + (i % 3) * 0.2) * sc * 0.72,
                        M['hedge'] if i % 3 else M['leaf2'], 1.0, 1.0, 0.72, 8, 6))
    # 景观乔木：北岸 3 棵、东岸 2 棵，用现有 tree() 保证与全场树形一致
    for i, (tx, ty, tk) in enumerate((
            (cx - 14 * sc, cy + 24 * sc, 3), (cx + 6 * sc, cy + 25 * sc, 5),
            (cx + 17 * sc, cy + 21 * sc, 2), (cx + 30 * sc, cy + 7 * sc, 6),
            (cx + 29 * sc, cy - 12 * sc, 1))):
        o.append(tree(f"lk_tree{i}", tx, ty, 0.92, tk))
    # 水面浅色波纹：两道窄环，给静水一点高光层次（不透明，避免玻璃穹顶问题）
    o.append(ring_pts("lk_glint1", wave(19.0, 11.5, 1.1, 0.06),
                      wave(18.4, 11.0, 1.1, 0.06), 0.172, 0.178, M['waterLt']))
    o.append(ring_pts("lk_glint2", wave(10.0, 5.8, 2.3, 0.08),
                      wave(9.5, 5.4, 2.3, 0.08), 0.173, 0.179, M['waterLt']))
    return join(o, "LAKE")


# ============================================================ 道路 / 围界 / 绿化
def roads():
    """环路（贴围墙内侧）+ 正门进校路 + 校内主路"""
    o = []
    S = LY_TOP.SITE
    t = 7.6
    XL, XR = S['x0'] + 8, S['x1'] - 8
    YS, YN = -(S['z1'] - 8), -(S['z0'] + 8)
    # 任务书七：外围道路转角圆弧处理。用带圆角的闭合环带一次成型，
    # 四角为真正的圆弧（不是两条直路直角相交），并保留中线。
    R = 16.0
    def rr(hw, hh, r, n=10):
        """以原点为中心的圆角矩形闭合点列：半宽 hw、半高 hh、角半径 r"""
        pts = []
        for ccx, ccy, a0 in ((hw - r, hh - r, 0.0),
                             (-(hw - r), hh - r, math.pi / 2),
                             (-(hw - r), -(hh - r), math.pi),
                             (hw - r, -(hh - r), 3 * math.pi / 2)):
            for k in range(n + 1):
                ang = a0 + (math.pi / 2) * k / n
                pts.append((ccx + r * math.cos(ang), ccy + r * math.sin(ang)))
        return pts
    cx, cy = (XL + XR) / 2, (YN + YS) / 2
    hw, hh = (XR - XL) / 2, (YN - YS) / 2
    o.append(ring_pts("rd_loop",
                      [(cx + x, cy + y) for x, y in rr(hw, hh, R)],
                      [(cx + x, cy + y) for x, y in rr(hw - t, hh - t, R - t)],
                      0.0, 0.06, M['roadPink']))
    # 中线：同形状更窄的一圈
    o.append(ring_pts("rd_loop_ln",
                      [(cx + x, cy + y) for x, y in rr(hw - t / 2, hh - t / 2, R - t / 2, 8)],
                      [(cx + x, cy + y) for x, y in rr(hw - t / 2 - 0.14, hh - t / 2 - 0.14, R - t / 2 - 0.14, 8)],
                      0.075, 0.09, M['roadLn']))

    # 内部道路：按新布局的建筑间隙排布，逐条与楼体做过相交校验
    for nm, x, z, w, dd in (
            ("w2", -151.0,    1.0, 110.0, 8.0),    # 2+4 号与 7+3 号之间
            ("w3", -118.0,  122.0, 176.0, 8.0),    # 7+3 号南侧
            ("n1",  -33.0,  -20.0,   9.0, 250.0),  # 报告厅与食堂之间，南北贯通
            ("n2",  -57.0,   48.0,   9.0,  60.0),  # 校门中轴：广场 -> 3 号楼
            ("e1",  130.0,  150.0, 170.0, 8.0),    # 宿舍区南侧东西主路
            ("e2",  126.0,   -3.0,   7.0, 130.0),  # 教师楼与女生宿舍之间（球场南侧起步）
            ("e3",  110.0,  -64.0, 286.0, 8.0)):   # 球场东侧（球场紧贴跑道，路在球场外面）
        o.append(box(f"ir_{nm}", w, dd, 0.06, x, -z, 0.03, M['roadCream']))
    return join(o, "ROADS")


def boundary():
    """围墙：石基 + 铁艺栏杆 + 墩柱。正门在南墙，北门在东墙。"""
    o = []
    S = LY_TOP.SITE
    X0, X1 = S['x0'], S['x1']
    YN, YS = -S['z0'], -S['z1']
    GX, GS = -57.0, 32.0
    GY, GE = -LY_TOP.GATE_N_W['z'], 16.0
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

    seg("S1", (X0 + GX - GS / 2) / 2, YS, GX - GS / 2 - X0, 0.36)
    seg("S2", (X1 + GX + GS / 2) / 2, YS, X1 - GX - GS / 2, 0.36)
    seg("N", (X0 + X1) / 2, YN, X1 - X0, 0.36)
    seg("W", X0, (YN + YS) / 2, 0.36, YN - YS)
    seg("E1", X1, (YN + GY + GE / 2) / 2, 0.36, YN - GY - GE / 2)
    seg("E2", X1, (YS + GY - GE / 2) / 2, 0.36, GY - GE / 2 - YS)
    return join(o, "BOUNDARY")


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
    o.append(box("cc_rS", 900, 15.0, 0.06, 0, -238, 0.03, M['road']))
    o.append(box("cc_rN", 900, 15.0, 0.06, 0, 202, 0.03, M['road']))
    o.append(box("cc_rW", 15.0, 900, 0.06, -272, 0, 0.03, M['road']))
    o.append(box("cc_rE", 15.0, 900, 0.06, 272, 0, 0.03, M['road']))
    # 中心虚线
    for i in range(30):
        px = -420 + 29 * i
        o.append(box(f"cc_dS{i}", 9.0, 0.16, 0.02, px + 4.5, -238, 0.09, M['roadLn']))
        o.append(box(f"cc_dN{i}", 9.0, 0.16, 0.02, px + 4.5, 202, 0.09, M['roadLn']))
    for i in range(30):
        py = -420 + 29 * i
        o.append(box(f"cc_dW{i}", 0.16, 9.0, 0.02, -272, py + 4.5, 0.09, M['roadLn']))
        o.append(box(f"cc_dE{i}", 0.16, 9.0, 0.02, 272, py + 4.5, 0.09, M['roadLn']))
    # 人行道
    for nm, sx, sy, ww, dd in (("S", 0, -250, 900, 4.0), ("N", 0, 210, 900, 4.0),
                               ("W", -288, 0, 4.0, 900), ("E", 288, 0, 4.0, 900)):
        o.append(box(f"cc_p{nm}", ww, dd, 0.14, sx, sy, 0.07, M['stoneLt']))

    # 北侧铁路高架（航拍 035s / 044s / 104s：围墙外紧贴一条高架，桥上过高铁）
    VY = 262.0
    o.append(box("cc_vdk", 900, 11.0, 1.0, 0, VY, 9.5, M['wall3']))
    for sy in (-1, 1):
        o.append(box(f"cc_vdb{sy}", 900, 0.30, 1.25, 0, VY + sy * 5.4, 10.6, M['stoneLt']))
    for i in range(31):
        px = -450 + 30 * i
        o.append(box(f"cc_vcp{i}", 3.4, 9.6, 0.9, px, VY, 8.55, M['wall3']))
        for sy in (-1, 1):
            o.append(cyl(f"cc_vp{i}{sy}", 0.85, 8.1, px, VY + sy * 3.4, 0, M['stone'], 12))
    for i in range(23):                        # 接触网立柱
        px = -440 + 40 * i
        o.append(cyl(f"cc_vm{i}", 0.15, 5.6, px, VY - 4.9, 10.0, M['steelDk'], 6))
        o.append(box(f"cc_vma{i}", 0.10, 3.8, 0.10, px, VY - 3.1, 15.4, M['steelDk']))
        o.append(box(f"cc_vmw{i}", 0.06, 3.4, 0.06, px, VY - 3.0, 14.2, M['steel']))

    # 南侧（校门正对）住区：三排低层，留中轴视线通廊
    for i, (px, py, hh) in enumerate(((-300,-268,22),(-246,-292,27),(-192,-270,20),(-140,-294,25),
                                      (140,-272,23),(192,-296,26),(246,-268,21),(300,-290,28))):
        o += block_flat(f"cf_s{i}", px, py, 26, 14, hh, M['wall3'])
    # 东侧街区
    for i,(px,py,hh) in enumerate(((304,-176,26),(322,-118,21),(302,-62,29),(324,-6,23),
                                    (306,50,27),(326,106,20),(304,162,25),(324,214,22))):
        o += block_flat(f"cf_e{i}", px, py, 17, 30, hh, M['wall3'])
    # 西侧街区
    for i,(px,py,hh) in enumerate(((-304,-182,24),(-322,-124,28),(-302,-66,21),(-324,-8,26),
                                    (-304,50,23),(-322,108,27),(-300,166,20),(-320,222,25))):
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
        for py in (-250, 218):
            o.append(cyl(f"cc_t1{i}{py}", 0.15, 2.6, px, py, 0, M['trunk'], 6))
            o.append(sphere(f"cc_c1{i}{py}", 1.8, px, py, 3.9, M['leaf'], 1, 1, .74, 8, 6))
    for i in range(26):
        py = -390 + 31 * i
        for px in (-288, 288):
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
    """行道树：按 kind 分五种树形，不再是同一个球冠复制几百次。

    校园里绝大多数是香樟（宽冠、常绿），间插银杏（主干高、冠窄而挺）、
    桂花（冠大、几乎贴地起冠）；水杉只在水池边和北门那一排；
    剩下少量小叶女贞球，当绿篱里的点缀。
    树种取 kind%3==0 时才换（约 3/4 仍是香樟），颜色另按 kind%4 走，
    两个周期不同步，同一树种也会深浅不一，俯拍才看不出是同一个模子。"""
    o = []
    sp = 0 if (kind % 3) else (kind % 5)
    m = (M['leaf'], M['leaf2'], M['leaf3'], M['leaf4'])[kind % 4]
    rnd = random.random

    if sp == 1:                                   # 银杏：主干高、冠窄而高
        th = (4.30 + rnd() * 0.70) * s
        r = (1.32 + rnd() * 0.28) * s
        o.append(cyl(f"{name}_t", 0.18 * s, th, x, y, 0, M['trunk'], 7))
        o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.52, m, 0.92, 0.92, 1.30, 10, 8))
        o.append(sphere(f"{name}_c2", r * 0.74, x + r * 0.30, y - r * 0.22,
                        th + r * 1.18, m, 0.94, 0.94, 1.18, 9, 7))
        o.append(sphere(f"{name}_c3", r * 0.50, x - r * 0.16, y + r * 0.20,
                        th + r * 1.82, m, 0.92, 0.92, 1.05, 8, 6))
        return join(o, name)

    if sp == 2:                                   # 桂花：冠大、几乎贴地
        th = (1.55 + rnd() * 0.35) * s
        r = (2.55 + rnd() * 0.50) * s
        o.append(cyl(f"{name}_t", 0.26 * s, th + 0.4, x, y, 0, M['trunk'], 8))
        o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.42, m, 1.0, 1.0, 0.66, 11, 7))
        o.append(sphere(f"{name}_c2", r * 0.72, x + r * 0.50, y + r * 0.26,
                        th + r * 0.34, m, 1.0, 0.95, 0.70, 9, 6))
        o.append(sphere(f"{name}_c3", r * 0.66, x - r * 0.46, y - r * 0.30,
                        th + r * 0.38, m, 1.0, 0.96, 0.72, 9, 6))
        return join(o, name)

    if sp == 3:                                   # 水杉：细高圆锥，一层层收
        th = (3.20 + rnd() * 0.50) * s
        r = (0.95 + rnd() * 0.14) * s
        o.append(cyl(f"{name}_t", 0.15 * s, th, x, y, 0, M['trunk'], 7))
        # 层数多、每层收得少，轮廓才是细长柱形；收太快就成了圣诞树
        for k in range(8):
            o.append(sphere(f"{name}_c{k}", r * (1.0 - k * 0.085), x, y,
                            th + k * r * 0.52, m, 0.92, 0.92, 0.46, 9, 6))
        return join(o, name)

    if sp == 4:                                   # 小叶女贞球：矮球，绿篱里的点缀
        th = (1.00 + rnd() * 0.30) * s
        r = (1.30 + rnd() * 0.32) * s
        o.append(cyl(f"{name}_t", 0.12 * s, th, x, y, 0, M['trunk'], 6))
        o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.72, m, 1.0, 1.0, 0.90, 10, 7))
        o.append(sphere(f"{name}_c2", r * 0.62, x + r * 0.34, y - r * 0.30,
                        th + r * 1.08, m, 1.0, 1.0, 0.82, 8, 6))
        return join(o, name)

    # sp == 0 香樟：主形态，冠幅最大，主干道两侧基本都是它
    th = (3.05 + rnd() * 0.65) * s
    r = (2.45 + rnd() * 0.55) * s
    o.append(cyl(f"{name}_t", 0.21 * s, th, x, y, 0, M['trunk'], 7))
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
def _reserved():
    """场地预留区（x0, x1, y0, y1，布局坐标；y = -z）：绿化绝不能落进来。

    全部从 layout.py 现算，一个数都不写死。上一版把这几个中心点留在旧布局上
    （跑道写的是 (-12,101)，实际在 (82,136)；而且长短轴还倒了 90°），
    预留框只盖住跑道的一小块，结果足球场里长出一片树。以后只改 layout.py。"""
    R = []

    # 运动场：长轴沿 x（东西 158m）。南侧只让 5m，北侧留 17m 给看台和通道
    T = LY_TOP.TRACK_W
    ty = -T['z']
    R.append((T['x'] - T['w'] / 2 - 9, T['x'] + T['w'] / 2 + 9,
              ty - T['d'] / 2 - 5, ty + T['d'] / 2 + 17))

    # 室外球场：一片一个框，各自留围网边距（原来只框了一个大框，位置还是错的）
    for c in LY_TOP.COURTS_W:
        cy = -c['z']
        R.append((c['x'] - c['w'] / 2 - 4, c['x'] + c['w'] / 2 + 4,
                  cy - c['d'] / 2 - 4, cy + c['d'] / 2 + 4))
    # 升旗台与台前铺装：夹在两组球场之间，紧贴跑道外侧（航拍 35s/122s）
    R.append((60.0, 104.0, 68.0, 108.0))

    # 景观池：水面 + 驳岸
    L = LY_TOP.LAKE_W
    ly = -L['z']
    R.append((L['x'] - L['w'] / 2 - 3, L['x'] + L['w'] / 2 + 3,
              ly - L['d'] / 2 - 3, ly + L['d'] / 2 + 3))

    # 校前广场 / 中轴铺装 / 正门门洞
    P = LY_TOP.PLAZA_W
    py = -P['z']
    R.append((P['x'] - P['w'] / 2, P['x'] + P['w'] / 2,
              py - P['d'] / 2, py + P['d'] / 2))
    R.append((-26.0, 26.0, -166.0, -66.0))          # plaza() 的 50×96 中轴铺装
    G = LY_TOP.GATE_S_W
    R.append((G['x'] - G['w'] / 2 - 5, G['x'] + G['w'] / 2 + 5,
              -G['z'] - G['d'] / 2 - 8, -G['z'] + G['d'] / 2 + 8))

    # 北门 + 门前车行铺装
    N = LY_TOP.GATE_N_W
    R.append((N['x'] - N['w'] / 2 - 8, N['x'] + N['w'] / 2 + 10,
              -N['z'] - N['d'] / 2 - 12, -N['z'] + N['d'] / 2 + 8))

    # 环路与校内道路
    R += [(-140, 140, 150, 166),
          (-140, 140, -166, -150),
          (-136, -120, -174, 174),
          (50, 140, -90, -74),
          (20, 36, -96, 86)]
    return R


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
    # 预留区改正后有一批候选点被挡掉，这里把候选池放大，保持总树量与之前相当
    random.seed(20261129)
    cand = []
    for _ in range(6000):
        px = random.uniform(LY_TOP.SITE['x0'] + 12, LY_TOP.SITE['x1'] - 12)
        py = random.uniform(-(LY_TOP.SITE['z1'] - 12), -(LY_TOP.SITE['z0'] + 12))
        if any((px - cx_) ** 2 + (py - cy_) ** 2 < 11.0 ** 2 for cx_, cy_ in cand):
            continue
        cand.append((px, py))
        if len(cand) >= 620:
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



def band_west():
    """西侧景观带：沿西墙的带状步道 + 三个圆形景观节点 + 绿篱"""
    o = []
    XS = -211.0
    for i, (z0, z1) in enumerate(((-198.0, -122.0), (-114.0, -18.0), (-10.0, 64.0))):
        o.append(box(f"bw_p{i}", 3.6, z1 - z0, 0.10, XS, -(z0 + z1) / 2, 0.05, M['pave']))
    for i, z in enumerate((-160.0, -66.0, 26.0)):
        o.append(disc(f"bw_n{i}", XS, -z, 7.4, 7.4, 0.0, 0.12, M['pave'], 30))
        o.append(disc(f"bw_g{i}", XS, -z, 5.0, 5.0, 0.12, 0.18, M['grassDk'], 28))
        o.append(tree(f"bw_t{i}", XS, -z, 1.02, 11 + i))
    for i in range(5):
        o.append(box(f"bw_h{i}", 1.8, 24.0, 0.72, XS + 5.2, -( -190.0 + 56 * i), 0.36, M['hedge']))
    return join(o, "BANDW")


def band_south():
    """南侧景观带：沿南墙的绿篱 + 行道树 + 花丛"""
    o = []
    ZS = LY_TOP.SITE['z1'] - 12.0
    X0 = LY_TOP.SITE['x0'] + 26
    X1 = LY_TOP.SITE['x1'] - 26
    n = int((X1 - X0) / 26)
    for i in range(n + 1):
        px = X0 + (X1 - X0) * i / n
        if abs(px + 57.0) < 26.0:
            continue
        o.append(tree(f"bs_t{i}", px, -ZS, 0.98, 20 + i))
    for i in range(n):
        px = X0 + (X1 - X0) * (i + 0.5) / n
        if abs(px + 57.0) < 24.0:
            continue
        o.append(box(f"bs_h{i}", (X1 - X0) / n - 8.0, 1.8, 0.72, px, -ZS + 5.0, 0.36, M['hedge']))
    return join(o, "BANDS")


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


def central_roundel():
    """中央圆形绿化广场（任务书五·2）：按招生图同心圆构图还原。
       图上圆心约世界 (-150, 28)、外圆半径约 20m，位于南院（1号/3号教学楼）
       围合庭院北端；由浅色铺装外环 + 草坪环 + 圆花坛 + 圆心小品 + 十字步道组成。"""
    o = []
    CX, CY = -153.0, -34.0
    R = 12.5
    def ring(r_out, r_in, z0, z1, m, seg=56):
        outer = [(CX + r_out * math.cos(2 * math.pi * i / seg),
                  CY + r_out * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        inner = [(CX + r_in * math.cos(2 * math.pi * i / seg),
                  CY + r_in * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        return ring_pts("", outer, inner, z0, z1, m)
    # 外圈浅色铺装环 + 内侧草坪环 + 中央圆花坛（三层同心，图上是明显的同心圆）
    o.append(ring(R, R - 3.0, 0.10, 0.20, M['stoneLt']))
    o.append(ring(R - 3.0, R - 6.4, 0.10, 0.18, M['grass']))
    o.append(disc("cr_core", CX, CY, R - 6.6, R - 6.6, 0.10, 0.24, M['pave'], 48))
    o.append(disc("cr_grass", CX, CY, R - 9.0, R - 9.0, 0.24, 0.30, M['grassDk'], 44))
    o.append(disc("cr_bed", CX, CY, 3.0, 3.0, 0.30, 0.40, M['hedge'], 36))
    o.append(disc("cr_ctr", CX, CY, 1.2, 1.2, 0.40, 0.46, M['stoneLt'], 28))
    # 同心圆上的点景树（4 棵，避免正圆太规整）
    for i, a in enumerate((0.4, 1.9, 3.5, 5.1)):
        o.append(tree(f"cr_t{i}", CX + math.cos(a) * (R - 0.6),
                      CY + math.sin(a) * (R - 0.6), 0.72, 4 + i))


def east_green():
    """东侧绿化（任务书五·5）：女生宿舍、男生宿舍与外围道路之间的树、草坪、灌木。"""
    o = []
    X0, X1 = 176.0, 214.0
    ZA, ZB = -70.0, 120.0
    # 行列式树阵，落在宿舍与球场之间、避开球场（球场 x 182..222、z -59..33）
    idx = 0
    for z in range(int(ZA), int(ZB), 22):
        for x in (X0, X1):
            if 182 <= x <= 222 and -62 <= z <= 36:
                continue
            if blocked(x, -z, 4.0):
                continue
            o.append(tree(f"eg_t{idx}", x, -z, 0.86 + (idx % 3) * 0.06, idx))
            idx += 1
    # 草坪条带 + 绿篱，填在两排树之间（分段避开球场）
    for i, (z0, z1) in enumerate(((ZA, -64.0), (38.0, 74.0), (78.0, ZB))):
        o.append(box(f"eg_ln{i}", X1 - X0 - 2.0, z1 - z0, 0.12,
                     (X0 + X1) / 2, -(z0 + z1) / 2, 0.06, M['grass']))
        for sx in (-1, 1):
            o.append(box(f"eg_h{i}{sx}", 1.8, z1 - z0 - 4.0, 0.72,
                         (X0 + X1) / 2 + sx * (X1 - X0) / 2, -(z0 + z1) / 2, 0.36, M['hedge']))
    return join(o, "EASTG")


def ground():
    """场地基面：顶面严格落在 z=0；场地 490 × 328（中心 z=-36）"""
    o = []
    S = LY_TOP.SITE
    cx, cy = (S['x0'] + S['x1']) / 2, -(S['z0'] + S['z1']) / 2
    w, d = (S['x1'] - S['x0']), (S['z1'] - S['z0'])
    o.append(box("gd_env", 1000.0, 1000.0, 0.40, 0, cy, -0.46, M['cityGnd']))
    o.append(box("gd_kerb", w + 6, d + 6, 0.42, cx, cy, -0.24, M['stoneLt']))
    o.append(box("gd_base", w, d, 0.40, cx, cy, -0.20, M['grass']))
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


def plaza_south():
    """正门内广场（南墙中段）：铺装 + 钥匙形花坛三段 + 校训墙。

    航拍 059s / 061s / 090s 实测：钥匙形花坛其实是**三段**——
      靠门一段：扇形/胶囊花池，中间立白色校训石；
      中段：大圆坛，外圈绿篱、内圈草、圆心是深色旱溪；
      里段：第二个圆坛，草坪上是一组深绿「NCFLS」绿雕字。
    三段沿进校轴排开，不是原来的一圆一柄。"""
    import sys as _sys
    _here = os.path.dirname(os.path.abspath(__file__))
    if os.path.join(_here, 'layout') not in _sys.path:
        _sys.path.insert(0, os.path.join(_here, 'layout'))
    import layout as LY
    P, BD = LY.PLAZA_W, LY.BED_W
    PX, PZ, PW, PD = P['x'], P['z'], P['w'], P['d']
    BX = BD['x']
    o = []
    # 铺装：从门口一直铺到第二个圆坛
    o.append(box("ps_f", PW, 68.0, 0.12, PX, -118.0, 0.06, M['pave']))
    for sz in (-1, 1):
        o.append(box(f"ps_e{sz}", PW, 0.55, 0.20, PX, -(118.0 + sz * 34.0), 0.10, M['stoneLt']))
    # 铺装分格线：大块石板缝，俯视才不是一片糊的米色
    for i in range(9):
        o.append(box(f"ps_gl{i}", PW - 1.0, 0.16, 0.02, PX, -(84.0 + 8.0 * i), 0.125, M['stoneLt']))

    # ---- 第一段：校训石扇形花池（靠门）
    SZ = 140.0
    o.append(box("ps_fan", 17.0, 9.0, 0.30, BX, -SZ, 0.15, M['stoneLt']))
    o.append(box("ps_fan1", 15.6, 7.8, 0.16, BX, -SZ, 0.34, M['grassDk']))
    for sx in (-1, 1):
        o.append(disc(f"ps_fanc{sx}", BX + sx * 7.8, -SZ, 3.9, 3.9, 0.18, 0.34, M['stoneLt'], 32))
        o.append(disc(f"ps_fanc1{sx}", BX + sx * 7.8, -SZ, 3.3, 3.3, 0.34, 0.42, M['hedge'], 30))
    o.append(box("ps_fanh", 15.6, 1.4, 0.30, BX, -(SZ - 3.0), 0.60, M['hedge']))
    o.append(box("ps_fanh2", 15.6, 1.4, 0.30, BX, -(SZ + 3.0), 0.60, M['hedge']))
    # 校训石：白色石板，两侧夹深色基座
    o.append(box("ps_stele", 1.30, 0.34, 3.10, BX, -(SZ + 0.1), 1.55, M['white']))
    o.append(box("ps_steleb", 2.10, 0.90, 0.24, BX, -(SZ + 0.1), 0.12, M['stoneLt']))
    # 两块字各贴碑的一面：北面的朝北、南面的朝南。原来写反了——字法线朝里，
    # 嵌进碑体，渲染出来是从背面透过去的一排镜像字
    # 字号 1.05 时四个字宽 4.2 米，而碑只有 1.3 米宽——字整排浮在碑外面。
    # 收到 0.28：四字刚好 1.1 米，落在碑面上
    o.append(label("ps_stelet", "明德敬业", 0.28, BX, -(SZ - 0.09), 1.90, M['gold'], 'N'))
    o.append(label("ps_stelet2", "正己立人", 0.28, BX, -(SZ + 0.29), 1.90, M['gold'], 'S'))

    # ---- 第二段：主圆坛（深色旱溪圆心）
    CM = 122.0
    o.append(disc("ps_bd0", BX, -CM, 14.3, 14.3, 0.10, 0.30, M['stoneLt'], 56))
    o.append(disc("ps_bd1", BX, -CM, 13.4, 13.4, 0.30, 0.38, M['hedge'], 54))
    o.append(disc("ps_bd2", BX, -CM, 11.0, 11.0, 0.38, 0.46, M['grass'], 50))
    o.append(disc("ps_bd3", BX, -CM, 7.4, 7.4, 0.46, 0.54, M['hedge'], 44))
    o.append(disc("ps_bd4", BX, -CM, 6.0, 6.0, 0.54, 0.58, M['soil'], 40))
    for i in range(12):                       # 外圈点的几丛球形灌木，打散规矩感
        a = 2 * math.pi * i / 12 + 0.26
        o.append(sphere(f"ps_sh{i}", 0.95, BX + math.cos(a) * 12.2, -CM + math.sin(a) * 12.2,
                        0.72, M['leaf3'], 1.0, 0.86, 1.0, 8, 6))

    # ---- 第三段：NCFLS 绿雕圆坛
    NM = 100.0
    o.append(disc("ps_nc0", BX, -NM, 12.2, 12.2, 0.10, 0.28, M['stoneLt'], 52))
    o.append(disc("ps_nc1", BX, -NM, 11.4, 11.4, 0.28, 0.36, M['hedge'], 50))
    o.append(disc("ps_nc2", BX, -NM, 9.6, 9.6, 0.36, 0.44, M['grass'], 46))
    # 深绿绿雕字：平躺在草坪上，从门口方向读
    o.append(text3d("ps_ncfls", "NCFLS", 3.35, BX, -NM, 0.56, M['hedge']))
    # 校训墙：广场东侧，面向中轴
    o.append(box("ps_tw", 0.60, 15.0, 3.2, BX + 30.0, -(PZ - 8.0), 1.60, M['white']))
    o.append(box("ps_twc", 0.95, 15.6, 0.26, BX + 30.0, -(PZ - 8.0), 3.32, M['stoneLt']))
    o.append(label("ps_mt", "明德敬业　正己立人", 0.98, BX + 29.66, -(PZ - 8.0), 1.98, M['gold'], 'W'))
    # 挡车球
    for i, xx in enumerate((BX - 9.0, BX - 4.5, BX + 4.5, BX + 9.0)):
        o.append(sphere(f"ps_ball{i}", 0.36, xx, -(PZ + PD / 2 - 5.0), 0.36,
                        M['stoneLt'], 1, 1, 1, 12, 9))
    return join(o, "PLAZA")


def court_one(cx, cy, w, d, kind='basket'):
    """单块室外球场：地面 + 内场 + 白线 + 球架/网柱"""
    o = []
    o.append(box("co_g", w + 3.0, d + 3.0, 0.10, cx, cy, 0.05, M['grassDk']))
    if kind == 'green':
        base, inner = M['turf'], M['turfDk']
    elif kind == 'courtside':
        # 航拍 036s / 120s：跑道外侧六片是红色硅 PU 场地 + 青绿围网
        base, inner = M['courtR'], M['courtR']
    else:
        base, inner = M['turf'], M['courtR']
    o.append(box("co_s", w, d, 0.12, cx, cy, 0.06, base))
    o.append(box("co_i", w - 4.0, d - 3.0, 0.015, cx, cy, 0.128, inner))
    o.append(box("co_m", 0.10, d - 3.0, 0.015, cx, cy, 0.132, M['white']))
    o.append(ring_pts("co_c", capsule(cx, cy, 0.2, min(w, d) * 0.16),
                      capsule(cx, cy, 0.2, min(w, d) * 0.15), 0.128, 0.138, M['white']))
    if kind in ('basket', 'courtside'):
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


def flag_deck(cx, cy):
    """三杆旗座：一小块方形台面 + 三根白旗杆。

    航拍 036s / 120s：跑道直道外侧、两组球场正中间，只有一块 4.6 米见方的台，
    台面暗红，三根白色旗杆（中间高、两侧低），没有台阶也没有护栏。
    全校只此一处旗杆，广场上没有。"""
    o = []
    W = D = 4.6
    H = 0.30
    o.append(box("fd_apron", W + 7.0, D + 7.0, 0.10, cx, cy, 0.05, M['pave']))
    o.append(box("fd_base", W, D, H, cx, cy, H / 2, M['stoneLt']))
    o.append(box("fd_top", W - 0.24, D - 0.24, 0.06, cx, cy, H + 0.03, M['courtR']))
    for k, (ox, ph, fm) in enumerate((
            (0.0, 12.5, M['red']),
            (-1.35, 10.4, M['red']),
            (1.35, 10.4, M['flagYel']))):
        o.append(cyl(f"fd_pole{k}", 0.09, ph, cx + ox, cy, H, M['white'], 10))
        o.append(sphere(f"fd_cap{k}", 0.13, cx + ox, cy, H + ph, M['gold'], 1, 1, 1, 10, 8))
        o.append(box(f"fd_flag{k}", 1.70, 0.05, 1.10,
                     cx + ox + 0.88, cy, H + ph - 0.85, fm))
    return join(o, "FLAGDECK")


def build_all():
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

    # ---- 出入口：正门在南墙（x≈-57），北门在东墙
    g = gate(-LY.GATE_S_W['z'])
    if g:
        g.location.x += LY.GATE_S_W['x']
    side_gate(LY.GATE_N_W['x'], -LY.GATE_N_W['z'], '北门', axis='y')
    pz = plaza_south()
    if pz:
        pass

    # ---- 运动场：北部偏东，东西长轴
    T = LY.TRACK_W
    TRK_L, TRK_RIN, TRK_ROUT = 74.0, 34.0, 43.0
    track(T['x'], -T['z'], TRK_L, TRK_RIN, TRK_ROUT, 'x')
    # 看台：跑道北侧外沿之外（台身前缘离跑道垫层还有 2.4m，不压跑道）
    grandstand(T['x'], -T['z'], TRK_ROUT)
    # 升旗台：跑道东侧外沿、两组球场之间（全校唯一一处旗杆）
    flag_deck(T['x'], -T['z'] - TRK_ROUT - 4.5)

    # ---- 室外球场（东侧三片）
    for c in LY.COURTS_W:
        court_one(c['x'], -c['z'], c['w'], c['d'], c.get('k', 'basket'))

    # ---- 人工湖
    L = LY.LAKE_W
    lake(L['x'], -L['z'], 1.0)

    B = {b['id']: b for b in LY.meta_buildings()}

    # ---- 实验楼：北翼 + 东西两翼 + 南门厅，中间圆形庭院
    P = LY.COURTS_PARTS['LAB']
    parts = [(cx, -cz, w, d) for cx, cz, w, d in P['parts']] + [(P['hall'][0], -P['hall'][1], P['hall'][2], P['hall'][3])]
    gx, gz, gr = P['garden']
    u_building('LAB', 'LAB', parts, 5, 4.4, '实验楼', M['blueRoof'],
               kind='lab', garden=(gx, -gz, gr))

    # ---- 体育馆 / 报告厅（平顶大体量）
    b = B['GYM']
    gym('GYM', 'GYM', b['w'], b['d'], b['x'], -b['z'], '体育馆')
    b = B['HALL']
    hall('HALL', 'HALL', b['w'], b['d'], b['x'], -b['z'], '报告厅', flat=True)

    # ---- 西侧两组围合教学楼
    P = LY.COURTS_PARTS['M']
    gx, gz, gr = P['garden']
    u_building('T02', 'T02', [(cx, -cz, w, d) for cx, cz, w, d in P['parts']],
               5, 4.2, '2号教学楼', M['blueRoof'], pv=False, garden=(gx, -gz, gr))
    P = LY.COURTS_PARTS['S']
    # 南院圆广场由 central_roundel() 单独按图还原（同心圆构图），这里不再画简单花坛
    u_building('T07', 'T07', [(cx, -cz, w, d) for cx, cz, w, d in P['parts']],
               5, 4.2, '7号教学楼', M['blueRoof'], pv=False)

    # ---- 食堂 / 综合楼
    b = B['CAN']
    canteen('CAN', 'CAN', b['w'], b['d'], b['x'], -b['z'], '食堂')
    b = B['ZH']
    teaching('ZH', 'ZH', b['w'], b['d'], b['floors'], b['x'], -b['z'], 4.4,
             '综合楼', entry='S', pv=False)

    # ---- 宿舍区
    for bid, nm in (('D01', '女生宿舍'), ('D02', '男生宿舍'), ('TCH', '教师值班用房')):
        b = B[bid]
        dorm(bid, bid, b['w'], b['d'], b['floors'], b['x'], -b['z'], 3.15, nm)

    # ---- 以布局表为准重建 BUILDINGS（函数自登记的是各自的局部坐标）
    BUILDINGS.clear()
    BUILDINGS.extend(LY.meta_buildings())
    globals().update(TX=LY.TRACK_W['x'], TY=LY.TRACK_W['z'],
                     LKX=LY.LAKE_W['x'], LKY=LY.LAKE_W['z'])

    aprons()
    greenery()
    band_west()
    band_south()
    east_green()
    central_roundel()
    detail_furniture()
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

glb = os.path.join(OUT, "campus_v4.glb")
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
            {"n": "运动场", "x": round(TX, 1), "z": round(-TY, 1), "r": 62},
            {"n": "室外球场", "x": 130.0, "z": -12.0, "r": 30},
            {"n": "景观池", "x": round(LKX, 1), "z": round(-LKY, 1), "r": 16},
            {"n": "校前广场", "x": -43.0, "z": 142.0, "r": 32},
            {"n": "正门", "x": -43.0, "z": 170.0, "r": 22},
            {"n": "北门", "x": 245.0, "z": -16.0, "r": 16},
        ]
    ),
    "map": {"x0": -252, "x1": 252, "z0": -206, "z1": 176},
}
with open(os.path.join(OUT, "campus_v4_meta.json"), "w", encoding="utf-8") as f:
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
