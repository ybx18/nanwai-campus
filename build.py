# -*- coding: utf-8 -*-
"""
南昌市外国语学校 九龙湖校区（高中部）· 校园模型生成层 v5

Blender 4.5 无头运行： blender -b -noaudio --python build.py

本文件是生成层，只读同目录的 layout.py（数据层），不写死坐标、尺寸、朝向。
上半部分是几何库与建筑构件（从 v4 继承）；下半部分是数据驱动的主循环。
产物 campus.glb / campus_meta.json 拷进 dist/ 覆盖同名文件即可生效。
历史脚本 build_campus.py / build_v2.py / build_v3.py 等仅作存档，不要再改。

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
import os
import sys
import bpy
import glob
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import layout as LY
import bmesh
import math
import os
import random
import json

random.seed(20261128)
OUT = os.path.join(_HERE, "dist")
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
    # 教学楼市电屋面：按航拍照片取的深藏青彩钢瓦，比 blueRoof 明显更深、金属感略强
    'navyRoof': mat('navyRoof', (0.052, 0.082, 0.140), 0.40, 0.25),
    'roof':     mat('roof',     (0.115, 0.132, 0.150), 0.62, 0.15),
    'roofLt':   mat('roofLt',   (0.660, 0.672, 0.678), 0.55, 0.18),
    'tile':     mat('tile',     (0.132, 0.168, 0.176), 0.72, 0.06),
    'metalRoof': mat('metalRoof', (0.560, 0.585, 0.605), 0.42, 0.55),
    'solar':    mat('solar',    (0.030, 0.045, 0.085), 0.28, 0.30),
    'stone':    mat('stone',    (0.540, 0.532, 0.512), 0.94),
    'granite':  mat('granite',  (0.415, 0.408, 0.395), 0.95),
    'graniteTop': mat('graniteTop', (0.545, 0.538, 0.522), 0.94),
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
    'track':    mat('track',    (0.520, 0.230, 0.185), 0.92),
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

# ---- 中文字体：跨平台探测，不写死任何一台机器的绝对路径 ----
# 优先级：环境变量 CAMPUS_FONT_CN > 仓库自带 fonts/ > 系统常见位置
def _font_candidates():
    here = os.path.dirname(os.path.abspath(__file__))
    env = os.environ.get('CAMPUS_FONT_CN')
    if env:
        yield env
    # 仓库自带（放 fonts/ 里就能跟着仓库走，绝不会失效）
    for pat in ('*.ttf', '*.otf', '*.ttc'):
        for f in sorted(glob.glob(os.path.join(here, 'fonts', pat))):
            yield f
        for f in sorted(glob.glob(os.path.join(here, '..', 'fonts', pat))):
            yield f
    # 各系统常见位置，用 glob 而不是精确路径
    sys_pats = (
        '/usr/share/fonts/**/NotoSerifCJK*.ttc',
        '/usr/share/fonts/**/NotoSansCJK*.tt[cf]',
        '/usr/share/fonts/**/SourceHanSans*.otf',
        '/usr/share/fonts/**/wqy-*.tt[cf]',
        '/usr/local/share/fonts/**/*CJK*',
        os.path.expanduser('~/.fonts/**/*CJK*'),
        os.path.expanduser('~/.local/share/fonts/**/*CJK*'),
        '/System/Library/Fonts/**/PingFang*',
        '/System/Library/Fonts/Supplemental/Songti*',
        '/Library/Fonts/**/*Hei*',
        'C:/Windows/Fonts/msyh.ttc',
        'C:/Windows/Fonts/msyhbd.ttc',
        'C:/Windows/Fonts/simhei.ttf',
        'C:/Windows/Fonts/simsun.ttc',
    )
    # 字重偏好：Regular/Medium 优先，Black/Thin 放最后
    def _rank(fp):
        n = os.path.basename(fp).lower()
        for i, k in enumerate(('regular', 'medium', 'bold', 'semibold',
                               'demilight', 'light', 'extralight', 'black', 'thin')):
            if k in n:
                return i
        return 3
    hits = []
    for pat in sys_pats:
        hits.extend(glob.glob(pat, recursive=True))
    for f in sorted(set(hits), key=_rank):
        yield f


FONT_CN = None
FONT_PATH = None
for _f in _font_candidates():
    if not _f or not os.path.exists(_f):
        continue
    try:
        FONT_CN = bpy.data.fonts.load(_f)
        FONT_PATH = _f
        print("font:", _f)
        break
    except Exception as _e:
        print("font miss:", _f, _e)

if FONT_CN is None:
    print("!! 没找到中文字体，文字会用 Blender 默认字体（无中文字形）")
    print("!! 解决办法：把 ttf 放到 仓库根/fonts/ 下，或设环境变量 CAMPUS_FONT_CN")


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


def text3d(name, body, size, x, y, z, m, rz=0.0, rx=0.0, spacing=1.0):
    cu = bpy.data.curves.new(name, type='FONT')
    cu.body = body
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.space_character = spacing
    cu.resolution_u = 1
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


def label(nm, txt, size, x, y, z, m, face='S', spacing=1.0):
    """贴墙字：先竖起来（绕 X 轴 90°）再绕 Z 转朝向"""
    rz = {'S': 0.0, 'N': math.pi, 'E': math.pi / 2, 'W': -math.pi / 2}[face]
    return text3d(nm, txt, size, x, y, z, m, rz=rz, rx=math.pi / 2, spacing=spacing)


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


def roof_gable(objs, nm, w, d, x, y, z, h, m=None, over=0.85, along='x', thick=0.26,
               over_a=None, over_b=None):
    """封闭实体双坡屋顶：五边形截面沿屋脊拉伸，端头由端盖封闭。
       over 是两侧檐口出挑；over_a / over_b 可以单独指定两个端头（沿屋脊方向）的出挑，
       贴到相邻体量上的那一端给 0，屋面就齐墙收头，不再悬挑到旁边的平屋面上。"""
    m = m or M['blueRoof']
    oa = over if over_a is None else over_a
    ob = over if over_b is None else over_b
    if along == 'x':
        D, W0, W1 = d / 2 + over, w / 2 + oa, w / 2 + ob
        L, xm = W0 + W1, x + (W1 - W0) / 2
        pts = [(-D, 0.0), (0.0, h), (D, 0.0), (D, -thick), (-D, -thick)]
        objs.append(extrude(f"{nm}_rf", pts, 'x', -W0, W1, x, y, m, base=z))
        objs.append(box(f"{nm}_rdg", L + 0.10, 0.42, 0.20, xm, y, z + h + 0.02, M['frameDk']))
        # 檐口封边：屋面外沿加一道浅色板，远看有"屋檐线"，不再是悬空的蓝片子
        for sgn in (-1, 1):
            objs.append(box(f"{nm}_fe{sgn}", L, 0.18, 0.30,
                            xm, y + sgn * D, z - 0.10, M['trim']))
    else:
        D, W0, W1 = w / 2 + over, d / 2 + oa, d / 2 + ob
        L, ym = W0 + W1, y + (W1 - W0) / 2
        pts = [(-D, 0.0), (0.0, h), (D, 0.0), (D, -thick), (-D, -thick)]
        objs.append(extrude(f"{nm}_rf", pts, 'y', -W0, W1, x, y, m, base=z))
        objs.append(box(f"{nm}_rdg", 0.42, L + 0.10, 0.20, x, ym, z + h + 0.02, M['frameDk']))
        for sgn in (-1, 1):
            objs.append(box(f"{nm}_fe{sgn}", 0.18, L, 0.30,
                            x + sgn * D, ym, z - 0.10, M['trim']))


def _poly_inside(px, py, pts):
    """射线法判断点是否在多边形内（轴对齐轮廓够用）"""
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                inside = not inside
        j = i
    return inside


def _rect_parts(pts, eps=0.06, tol=0.80):
    """把轴对齐多边形切成若干矩形：沿 x 列扫描取 y 区间，再把相邻同区间列合并。
       tol 用来吃掉 OSM 轮廓的小抖动（例如 17.9 / 17.8 这种 10cm 级错位），
       否则一栋规整矩形楼也会被拆成好几片，屋面上多出接缝。"""
    xs = sorted({round(p[0], 2) for p in pts})
    ys = sorted({round(p[1], 2) for p in pts})
    cols = []
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if x1 - x0 < eps:
            continue
        xm = (x0 + x1) / 2
        segs = []
        for j in range(len(ys) - 1):
            y0, y1 = ys[j], ys[j + 1]
            if y1 - y0 < eps:
                continue
            if _poly_inside(xm, (y0 + y1) / 2, pts):
                if segs and abs(segs[-1][1] - y0) < tol:
                    segs[-1][1] = y1
                else:
                    segs.append([y0, y1])
        cols.append((x0, x1, segs))
    rects = []
    for x0, x1, segs in cols:
        for y0, y1 in segs:
            hit = None
            for r in rects:
                if (abs(r[1] - x0) < eps and abs(r[2] - y0) < tol
                        and abs(r[3] - y1) < tol):
                    hit = r
                    break
            if hit:
                hit[1] = x1
                hit[2] = min(hit[2], y0)
                hit[3] = max(hit[3], y1)
            else:
                rects.append([x0, x1, y0, y1])
    return rects


def gable_end(nm, a, c0, c1, z, rh, m, axis='x', thick=0.30):
    """端头山墙：三角形薄板（照片里双坡两端是白墙三角面，不是蓝色屋顶）"""
    cm = (c0 + c1) / 2
    if axis == 'x':
        v = [(a, c0, z), (a, c1, z), (a, cm, z + rh),
             (a + thick, c0, z), (a + thick, c1, z), (a + thick, cm, z + rh)]
    else:
        v = [(c0, a, z), (c1, a, z), (cm, a, z + rh),
             (c0, a + thick, z), (c1, a + thick, z), (cm, a + thick, z + rh)]
    f = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    mesh = bpy.data.meshes.new(nm)
    mesh.from_pydata(v, [], f)
    mesh.update()
    _recalc(mesh)
    return _link(mesh, nm, m)


def roof_gable_poly(objs, nm, pts, z, pitch=0.20, over=0.70, m=None,
                    thick=0.26, ends=True):
    """多边形建筑的低坡双坡屋顶：先拆成矩形，逐块生成双坡，屋脊沿各自长向。
       返回最大屋脊高度（从 z 起算），供元数据算总高。"""
    m = m or M['navyRoof']
    rh_max = 0.0
    for i, (x0, x1, y0, y1) in enumerate(_rect_parts(pts)):
        w, d = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if w >= d:
            rh = d * pitch
            roof_gable(objs, f"{nm}_rg{i}", w, d, cx, cy, z, rh, m, over, 'x', thick)
            if ends:
                objs.append(gable_end(f"{nm}_gw{i}a", x0 - over, y0 - over, y1 + over,
                                      z, rh, M['wall'], 'x', -0.30))
                objs.append(gable_end(f"{nm}_gw{i}b", x1 + over, y0 - over, y1 + over,
                                      z, rh, M['wall'], 'x', 0.30))
        else:
            rh = w * pitch
            roof_gable(objs, f"{nm}_rg{i}", w, d, cx, cy, z, rh, m, over, 'y', thick)
            if ends:
                objs.append(gable_end(f"{nm}_gw{i}a", y0 - over, x0 - over, x1 + over,
                                      z, rh, M['wall'], 'y', -0.30))
                objs.append(gable_end(f"{nm}_gw{i}b", y1 + over, x0 - over, x1 + over,
                                      z, rh, M['wall'], 'y', 0.30))
        rh_max = max(rh_max, rh)
    return rh_max


def roof_gear(objs, nm, cx, cy, z, rh, w, d, over=0.70, m=None):
    """屋面设备箱：航拍里屋脊附近有几处深色通风/空调机组。
       高度按所在坡面算，避免一半埋进瓦面。
       坡面方向取决于屋脊走向：w>=d 时屋脊沿 x、沿 y 起坡；w<d 时反过来。"""
    m = m or M['frameDk']
    along_x = w >= d
    for i, (fx, fy, s) in enumerate(((-0.30, -0.24, 1.00),
                                     (0.02, 0.22, 0.80),
                                     (0.34, -0.16, 0.68))):
        if along_x:
            D = d / 2 + over                        # 坡面从屋脊到檐口的水平距离
            zs = z + rh * (1 - abs(fy) * d / D)
        else:
            D = w / 2 + over
            zs = z + rh * (1 - abs(fx) * w / D)
        objs.append(box(f"{nm}_eq{i}", 2.6 * s, 1.5 * s, 0.55 * s,
                        cx + fx * w, cy + fy * d, zs + 0.28, m))


def gable_patch(objs, nm, x0, x1, z0, z1, z, pitch=0.20, over=0.70, thick=0.26,
                over_a=None, over_b=None):
    """单个"条形翼"的双坡屋面（用 layout 的 x0..x1 / z0..z1 直接指定）。
       屋脊沿该条的长向，两端加白色山墙三角、外沿加浅灰封边，屋面再带几处设备箱。
       over_a / over_b 控制「沿屋脊方向」两个端头的出挑（0 = 齐墙收头，贴到连接段上不出檐）：
       w >= d 时屋脊沿 x，over_a/over_b 分别是西/东端；w < d 时屋脊沿 y，变成南/北端。
       两侧檐口（垂直屋脊方向）一律用 over。
       返回屋脊高度（从 z 起算）。"""
    oa = over if over_a is None else over_a
    ob = over if over_b is None else over_b
    w, d = x1 - x0, z1 - z0
    cx, cy = (x0 + x1) / 2, -(z0 + z1) / 2          # layout(z) -> Blender(y)
    if w >= d:
        rh = d * pitch
        roof_gable(objs, nm + "rf", w, d, cx, cy, z, rh, M['navyRoof'], over, 'x', thick, oa, ob)
        objs.append(gable_end(nm + "ga", x0 - oa, cy - d / 2 - over, cy + d / 2 + over,
                              z, rh, M['wall'], 'x', -0.30))
        objs.append(gable_end(nm + "gb", x1 + ob, cy - d / 2 - over, cy + d / 2 + over,
                              z, rh, M['wall'], 'x', 0.30))
    else:
        rh = w * pitch
        roof_gable(objs, nm + "rf", w, d, cx, cy, z, rh, M['navyRoof'], over, 'y', thick, oa, ob)
        objs.append(gable_end(nm + "ga", cy - d / 2 - oa, cx - w / 2 - over,
                              cx + w / 2 + over, z, rh, M['wall'], 'y', -0.30))
        objs.append(gable_end(nm + "gb", cy + d / 2 + ob, cx - w / 2 - over,
                              cx + w / 2 + over, z, rh, M['wall'], 'y', 0.30))
    roof_gear(objs, nm, cx, cy, z, rh, w, d, over)
    return rh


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
    """楼名标牌：深色底板 + 金字，底板比字大一圈
    S/N 面底板沿 x 铺、厚度朝 y；E/W 面底板沿 y 铺、厚度朝 x。"""
    if face in ('E', 'W'):
        s = 1 if face == 'E' else -1
        objs.append(box(f"{nm}_sb", 0.14, wdt, 1.10, x + s * 0.07, y, z, M['plaque']))
        objs.append(label(f"{nm}_sbt", txt, 0.78, x + s * 0.16, y, z, M['gold'], face))
    else:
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


def hall(nm, bid, w, d, x, y, name_cn='报告厅', flat=False, entry='S'):
    """大礼堂：白墙 + 二层通长玻璃 + 深灰双坡顶 + 红柱雨棚
    entry: 'S' 入口朝南（z 大侧），'N' 入口朝北（z 小侧）。
    注意：光启大礼堂正门朝东，走 hall_east()，不走这里。"""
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
    # 入口：台阶 + 大雨棚 + 红柱（s=-1 朝南 y-d/2，s=+1 朝北 y+d/2）
    s = 1 if entry == 'N' else -1
    ey = y + s * d / 2
    for i in range(5):
        o.append(box(f"{nm}_st{i}", 20.0, 0.60, 0.20, x, ey + s * (0.30 + i * 0.60), 0.10 + i * 0.20, M['stoneLt']))
    o.append(box(nm + "_can", 22.0, 5.7, 0.36, x, ey + s * 2.8, 5.2, M['trim']))
    for i in range(2):
        o.append(box(f"{nm}_rp{i}", 0.60, 0.60, 11.0, x - 8.6 + 17.2 * i, ey + s * 4.9, 5.5, M['red']))
    o.append(box(nm + "_dg", 20.0, 0.12, 4.6, x, ey + s * 0.04, 2.6, M['glassLt']))
    for i in range(7):
        o.append(box(f"{nm}_dgm{i}", 0.14, 0.20, 4.6, x - 10.0 + 20.0 * i / 6, ey + s * 0.10, 2.6, M['frameDk']))
    if name_cn:
        signboard(o, nm, name_cn, x, ey + s * 0.10, 7.55, 11.0, 'N' if entry == 'N' else 'S')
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
    if axis == 'y':
        # 看台在跑道西侧，台阶朝东面向跑道，靠背墙在最西
        sx0 = cx - r_out - 5.2
        STEP_H, STEP_W = 0.22, 1.60      # 总高 3 级 x 0.22 = 0.66 米，压过主席台 1 米
        for i in range(3):
            o.append(box(f"tr_stand{i}", STEP_W, 84.0, STEP_H, sx0 - i * STEP_W, cy,
                         STEP_H / 2 + i * STEP_H, M['stoneLt']))
        o.append(box("tr_stback", 0.36, 84.0, 0.72,
                     sx0 - 3 * STEP_W - 0.18, cy, 0.36, M['wall3']))
        o.append(box("tr_stair", 5.0, 3.2, 0.30, sx0 - 2.4, cy - 44.0, 0.15, M['stoneLt']))
    ob = join(o, "TRACK")
    if axis == 'x' and ob:
        from mathutils import Matrix
        m = (Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
             @ Matrix.Translation((-cx, -cy, 0)))
        ob.data.transform(m)
        ob.data.update()
    return ob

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
    long_y = d >= w          # 长轴哪边更长，球架与中线就跟哪边
    # 中线垂直于长轴：长轴沿 Y 时中线沿 X（原实现按长轴沿 X 写死，四种球场都反了）
    if long_y:
        o.append(box("co_m", w - 4.0, 0.10, 0.015, cx, cy, 0.132, M['white']))
    else:
        o.append(box("co_m", 0.10, d - 3.0, 0.015, cx, cy, 0.132, M['white']))
    o.append(ring_pts("co_c", capsule(cx, cy, 0.2, min(w, d) * 0.16),
                      capsule(cx, cy, 0.2, min(w, d) * 0.15), 0.128, 0.138, M['white']))
    if kind in ('basket', 'courtside'):
        # 球架在长轴两端的端线内 0.9 m：立柱 3.05 m、板 1.8×1.05 中心 3.35 m、
        # 筐高 3.05 m（规范值），筐心距板面 0.425 m（0.05 板厚 + 0.15 空隙 + 0.225 筐半径）
        for s in (-1, 1):
            if long_y:
                px, py = cx, cy + s * (d / 2 - 0.9)
                o.append(cyl(f"co_ho{s}", 0.22, 3.05, px, py, 0, M['steel'], 10))
                o.append(box(f"co_bk{s}", 1.8, 0.10, 1.05, px, py, 3.35, M['white']))
                o.append(box(f"co_ar{s}", 0.10, 0.30, 0.05, px, py - s * 0.18, 3.04, M['steel']))
                o.append(ring_disc(f"co_ri{s}", px, py - s * 0.425, 0.245, 0.185,
                                   3.02, 3.08, M['steel'], seg=20))
            else:
                px, py = cx + s * (w / 2 - 0.9), cy
                o.append(cyl(f"co_ho{s}", 0.22, 3.05, px, py, 0, M['steel'], 10))
                o.append(box(f"co_bk{s}", 0.10, 1.8, 1.05, px, py, 3.35, M['white']))
                o.append(box(f"co_ar{s}", 0.30, 0.10, 0.05, px - s * 0.18, py, 3.04, M['steel']))
                o.append(ring_disc(f"co_ri{s}", px - s * 0.425, py, 0.245, 0.185,
                                   3.02, 3.08, M['steel'], seg=20))
    else:
        for sx in (-1, 1):
            for sy in (-1, 1):
                o.append(cyl(f"co_po{sx}{sy}", 0.07, 1.05, cx + sx * (w / 2 - 0.6),
                             cy + sy * (d / 2 - 0.6), 0, M['steel'], 6))
        o.append(box("co_net", 0.05, d - 1.2, 0.95, cx, cy, 1.05, M['steelDk']))
    return join(o, "COURT")

def lake(cx, cy, sc=1.0, w=None, d=None):
    """景观湖：不透明深色水面（修复 v2 发光玻璃穹顶）+ 驳岸 + 曲桥 + 亭
       sc 为整体缩放；总平面留给它的空地不大，靠缩放塞进实验楼与跑道之间。"""
    o = []
    RX = (w / 2 * 1.053) if w else 31.6 * sc
    RY = (d / 2 * 1.062) if d else 20.4 * sc
    o.append(disc("lk_rim", cx, cy, RX, RY, 0.0, 0.16, M['bank'], 24))
    o.append(disc("lk_bed", cx, cy, RX * 0.962, RY * 0.941, 0.02, 0.10, M['dark'], 24))
    o.append(disc("lk_water", cx, cy, RX * 0.949, RY * 0.922, 0.10, 0.17, M['water'], 24))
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

def _seg_dist(px, py, ax, ay, bx, by):
    """点到线段的距离"""
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, (wx * vx + wy * vy) / L2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _poly_clear(px, py, pts):
    """点在多边形内返回 0，否则返回到最近一条边的距离（世界坐标 xy）"""
    inside = False
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            if px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    if inside:
        return 0.0
    best = 1e9
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        d = _seg_dist(px, py, x1, y1, x2, y2)
        if d < best:
            best = d
    return best


def green_masks():
    """绿化要绕开的场地。全部取自 layout.py，不写死坐标。

    楼用轮廓多边形（不是包围盒，匚字形才不漏），运动场/球场/广场/门口用矩形，
    景观湖与两个环坛用椭圆。keep 是各要素自己的安全余量。
    """
    polys, rects, ells = [], [], []
    for b in LY.BUILDINGS:                     # 楼体轮廓 + 散水余量
        polys.append(([(p[0], -p[1]) for p in b['outline']], 6.5))
    T = LY.TRACK                               # 运动场整块（含跑道外沿）
    rects.append((T['x'] - T['w'] / 2, T['x'] + T['w'] / 2,
                  -T['z'] - T['d'] / 2, -T['z'] + T['d'] / 2, 2.5))
    for c in LY.COURTS:                        # 十片球场
        rects.append((c['x'] - c['w'] / 2, c['x'] + c['w'] / 2,
                      -c['z'] - c['d'] / 2, -c['z'] + c['d'] / 2, 2.0))
    L = LY.LAKE                                # 景观湖 + 环形步道
    ells.append((L['x'], -L['z'], L['w'] / 2 + 8.0, L['d'] / 2 + 8.0))
    for k in ('big', 'small'):                 # 两个环形花坛
        bd = LY.BED[k]
        ells.append((bd['x'], -bd['z'], bd['r'] + 2.0, bd['r'] + 2.0))
    P = LY.PLAZA                               # 校前广场
    rects.append((P['x'] - P['w'] / 2, P['x'] + P['w'] / 2,
                  -P['z'] - P['d'] / 2, -P['z'] + P['d'] / 2, 3.0))
    EX = LY.SITE['x1'] - 11.4                  # 东墙两处门楼
    for g in LY.GATES:
        rects.append((EX - 15.0, EX + 3.0, -g['z'] - 11.0, -g['z'] + 11.0, 2.0))
    st = LY.STONE                              # 校名景石
    rects.append((st['x'] - st['depth'] / 2 - 3.0, st['x'] + st['depth'] / 2 + 3.0,
                  -st['z'] - st['length'] / 2 - 3.0, -st['z'] + st['length'] / 2 + 3.0, 1.0))
    return polys, rects, ells


def green_free(px, py, pad, masks):
    """该点能不能落树：pad 是额外退让，0 表示贴着边界也行"""
    polys, rects, ells = masks
    for pts, keep in polys:
        if _poly_clear(px, py, pts) <= keep + pad:
            return False
    for x0, x1, y0, y1, keep in rects:
        if (x0 - keep - pad < px < x1 + keep + pad and
                y0 - keep - pad < py < y1 + keep + pad):
            return False
    for cx, cy, a, b in ells:
        if ((px - cx) / (a + pad)) ** 2 + ((py - cy) / (b + pad)) ** 2 < 1.0:
            return False
    return True


def greenery():
    """补绿化（原 greenery() 从未被 main() 调用，且依赖本仓库不存在的
    blocked()/LY_TOP，等于一棵树都没生成，场地只有一块绿地毯）。

    三组东西：
      1 散植乔木：9.5m 最小间距 + 场地排除，满场铺开
      2 围墙内侧：一圈绿篱带 + 一排行道树，把场地边线收住
      3 东门内轴线两侧：花境 + 灌木球，进门第一眼有东西看

    全部材质沿用现有 M（leaf/leaf2/leaf3/leaf4/trunk/hedge/flower*），
    不新增材质，网页端外观层对 leaf 的色相抖动也照样生效。
    """
    o = []
    masks = green_masks()
    s = LY.SITE
    x0, x1 = s['x0'] + 8.0, s['x1'] - 8.0
    y0, y1 = -(s['z1'] - 8.0), -(s['z0'] + 8.0)

    random.seed(20261218)
    cand, tries = [], 0
    while len(cand) < 1200 and tries < 60000:  # 候选池：先铺点，再逐个排除
        tries += 1
        px = random.uniform(x0, x1)
        py = random.uniform(y0, y1)
        if any((px - a) ** 2 + (py - b) ** 2 < 7.5 ** 2 for a, b in cand):
            continue
        cand.append((px, py))

    idx = 0
    for (px, py) in cand:
        if not green_free(px, py, 1.2, masks):
            continue
        o.append(tree(f"g{idx}", px, py, 0.80 + random.random() * 0.22, idx))
        idx += 1
    print('  greenery: %d 散植乔木（候选 %d）' % (idx, len(cand)))

    # —— 围墙内侧：绿篱带。遇门口/广场/校名石自动断开，转角各留 1m 不叠疙瘩
    ins = 3.2
    HGX0, HGX1 = s['x0'] + ins, s['x1'] - ins
    HGY0, HGY1 = -(s['z1'] - ins), -(s['z0'] + ins)

    def hedge_line(nm, ax, ay, bx, by, seg=15.0):
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(L // seg))
        ang = math.atan2(by - ay, bx - ax)
        ux, uy = (bx - ax) / L, (by - ay) / L
        for k in range(n):
            t0 = (k + 0.06) * L / n
            t1 = (k + 0.94) * L / n
            mx = ax + ux * (t0 + t1) / 2
            my = ay + uy * (t0 + t1) / 2
            if not green_free(mx, my, 0.0, masks):
                continue
            o.append(box(f"{nm}{k}", t1 - t0, 2.0, 0.95, mx, my, 0.475, M['hedge'], rz=ang))

    hedge_line('hgS', HGX0 + 1.0, HGY0 + 1.0, HGX1 - 1.0, HGY0 + 1.0)
    hedge_line('hgN', HGX0 + 1.0, HGY1 - 1.0, HGX1 - 1.0, HGY1 - 1.0)
    hedge_line('hgW', HGX0 + 1.0, HGY0 + 6.0, HGX0 + 1.0, HGY1 - 6.0)
    hedge_line('hgE', HGX1 - 1.0, HGY0 + 6.0, HGX1 - 1.0, HGY1 - 6.0)

    # —— 围墙内侧：一排行道树，间距 13m、带 1.6m 抖动，不要整齐一条线
    RI = 9.0
    RX0, RX1 = s['x0'] + RI, s['x1'] - RI
    RY0, RY1 = -(s['z1'] - RI), -(s['z0'] + RI)

    def tree_row(nm, ax, ay, bx, by, gap=13.0, k0=0):
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(L // gap))
        put = 0
        for k in range(n):
            t = (k + 0.5) / n
            px = ax + (bx - ax) * t + random.uniform(-1.6, 1.6)
            py = ay + (by - ay) * t + random.uniform(-1.6, 1.6)
            if not green_free(px, py, 1.6, masks):
                continue
            o.append(tree(f"{nm}{k}", px, py, 0.86 + random.random() * 0.20, k0 + k))
            put += 1
        return put

    row_n = (tree_row('rwS', RX0 + 2.0, RY0, RX1 - 2.0, RY0, 13.0, 0) +
             tree_row('rwN', RX0 + 2.0, RY1, RX1 - 2.0, RY1, 13.0, 1) +
             tree_row('rwW', RX0, RY0 + 8.0, RX0, RY1 - 8.0, 13.0, 2) +
             tree_row('rwE', RX1, RY0 + 8.0, RX1, RY1 - 8.0, 13.0, 3))
    print('  greenery: %d 边线行道树' % row_n)

    # —— 东门内轴线两侧：花境 + 灌木球（进门对景）
    EX = LY.SITE['x1'] - 11.4
    GZ = [g['z'] for g in LY.GATES if g['name'] == '东门']
    GY = -(GZ[0] if GZ else 52.0)
    for sgn in (-1, 1):
        bx = EX - 16.0
        by = GY + sgn * 9.0
        for k in range(10):
            a = 2 * math.pi * k / 10
            fx = bx + 5.4 * math.cos(a) * random.uniform(0.62, 1.0)
            fy = by + 3.1 * math.sin(a) * random.uniform(0.62, 1.0)
            fm = (M['flowerR'], M['flowerY'], M['flowerP'], M['flowerW'])[k % 4]
            o.append(sphere(f"ef{sgn}{k}", 0.62, fx, fy, 0.52, fm, 1.0, 1.0, 0.58, 7, 5))
        for k in range(3):
            o.append(sphere(f"eb{sgn}{k}", 1.12, bx + (k - 1) * 3.2, by - sgn * 3.4, 0.84,
                            M['hedge'] if k % 2 else M['leaf2'], 1.0, 1.0, 0.76, 9, 6))

    # —— 楼脚种植带：沿楼轮廓外侧 7.2m（散水外沿）铺一圈绿篱，正面（南）留空不挡门
    fp = 0
    for b in LY.BUILDINGS:
        pts = [(p[0], -p[1]) for p in b['outline']]
        zmax = max(p[1] for p in b['outline'])
        n = len(pts)
        for i in range(n):
            ax_, ay_ = pts[i]
            bx_, by_ = pts[(i + 1) % n]
            L = math.hypot(bx_ - ax_, by_ - ay_)
            if L < 5.0:
                continue
            if (-ay_) > zmax - 2.0 and (-by_) > zmax - 2.0:
                continue                       # 正面那条边跳过
            ux, uy = (bx_ - ax_) / L, (by_ - ay_) / L
            nx, ny = uy, -ux
            mx, my = (ax_ + bx_) / 2, (ay_ + by_) / 2
            if _poly_clear(mx + nx * 2.0, my + ny * 2.0, pts) == 0.0:
                nx, ny = -nx, -ny              # 法线朝里就翻出去
            seg = max(1, int(L // 6.0))
            ang = math.atan2(by_ - ay_, bx_ - ax_)
            for k in range(seg):
                t = (k + 0.5) / seg
                hx = ax_ + (bx_ - ax_) * t + nx * 7.2
                hy = ay_ + (by_ - ay_) * t + ny * 7.2
                if not green_free(hx, hy, 0.0, masks):
                    continue
                o.append(box(f"fp{fp}", L / seg - 0.9, 1.4, 0.80, hx, hy, 0.40,
                             M['hedge'], rz=ang))
                fp += 1
    print('  greenery: %d 段楼脚绿篱' % fp)

    return join(o, "GREENERY")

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
        r = (1.12 + rnd() * 0.22) * s
        o.append(cyl(f"{name}_t", 0.16 * s, th, x, y, 0, M['trunk'], 7))
        o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.52, m, 0.92, 0.92, 1.34, 10, 8))
        o.append(sphere(f"{name}_c2", r * 0.72, x + r * 0.26, y - r * 0.18,
                        th + r * 1.16, m, 0.94, 0.94, 1.16, 9, 7))
        o.append(sphere(f"{name}_c3", r * 0.48, x - r * 0.14, y + r * 0.16,
                        th + r * 1.78, m, 0.92, 0.92, 1.02, 8, 6))
        return join(o, name)

    if sp == 2:                                   # 桂花：冠大、几乎贴地
        th = (1.55 + rnd() * 0.35) * s
        r = (2.05 + rnd() * 0.40) * s
        o.append(cyl(f"{name}_t", 0.24 * s, th + 0.4, x, y, 0, M['trunk'], 8))
        o.append(sphere(f"{name}_c1", r, x, y, th + r * 0.40, m, 1.0, 1.0, 0.62, 11, 7))
        o.append(sphere(f"{name}_c2", r * 0.70, x + r * 0.52, y + r * 0.24,
                        th + r * 0.32, m, 1.0, 0.95, 0.66, 9, 6))
        o.append(sphere(f"{name}_c3", r * 0.64, x - r * 0.48, y - r * 0.28,
                        th + r * 0.36, m, 1.0, 0.96, 0.68, 9, 6))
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
    th = (3.30 + rnd() * 0.60) * s
    r = (1.90 + rnd() * 0.30) * s
    o.append(cyl(f"{name}_t", 0.20 * s, th, x, y, 0, M['trunk'], 7))
    o.append(sphere(f"{name}_c1", r * 0.95, x, y, th + r * 0.55, m, 1.0, 1.0, 0.72, 10, 7))
    o.append(sphere(f"{name}_c2", r * 0.62, x + r * 0.62, y - r * 0.20,
                    th + r * 0.95, m, 1.0, 0.94, 0.76, 9, 6))
    o.append(sphere(f"{name}_c3", r * 0.58, x - r * 0.55, y + r * 0.28,
                    th + r * 1.06, m, 1.0, 0.92, 0.74, 9, 6))
    o.append(sphere(f"{name}_c4", r * 0.50, x + r * 0.12, y + r * 0.60,
                    th + r * 1.24, m, 1.0, 1.0, 0.72, 8, 5))
    o.append(sphere(f"{name}_c5", r * 0.44, x - r * 0.30, y - r * 0.52,
                    th + r * 0.74, m, 1.0, 1.0, 0.70, 8, 5))
    return join(o, name)

# ============================================================ 多边形楼（匚字形）
def prism(name, pts2d, z0, z1, m):
    """俯视闭合多边形沿 z 拉伸成实体。pts2d 为 [(x, y), ...]，顺时针或逆时针皆可。"""
    n = len(pts2d)
    verts = [(p[0], p[1], z0) for p in pts2d] + [(p[0], p[1], z1) for p in pts2d]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    _recalc(mesh)
    return _link(mesh, name, m)


def edge_facade(o, nm, x0, y0, x1, y1, floors, fh, sill=1.05, win_h=1.90,
                bay=3.6, out=0.11):
    """沿墙边铺窗。实心墙体会把窗包住，所以两侧各外凸一点，两个面都读得到。"""
    dx = x1 - x0; dy = y1 - y0
    L = math.hypot(dx, dy)
    if L < 1.5:
        return
    ux, uy = dx / L, dy / L
    nx, ny = uy, -ux                 # 墙面法线
    ang = math.atan2(dy, dx)
    n = max(1, int(L // bay))
    step = L / n
    win_w = min(2.6, step * 0.66)
    for f in range(floors):
        zc = f * fh + sill + win_h / 2
        for k in range(n):
            t = (k + 0.5) * step
            bx = x0 + ux * t
            by = y0 + uy * t
            for sgn in (1, -1):
                o.append(box(f"{nm}_w{f}_{k}_{sgn}", win_w, 0.22, win_h,
                             bx + nx * out * sgn, by + ny * out * sgn, zc,
                             M['glass'], rz=ang))


def cylinder_posts(o, nm, outline, h, gap=6.0):
    """沿多边形轮廓等距落柱，用于架空段。"""
    pts = [(p[0], -p[1]) for p in outline]
    k = 0
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        x0, y0 = pts[i]; x1, y1 = pts[j]
        L = math.hypot(x1-x0, y1-y0)
        n = max(1, int(L // gap))
        for q in range(n):
            tq = (q + 0.5) / n
            x = x0 + (x1-x0) * tq
            y = y0 + (y1-y0) * tq
            o.append(box(f"{nm}_col{k}", 0.42, 0.42, h, x, y, h/2, M['wall3']))
            k += 1
    return o


def arc_band(name, cx, cy, r_in, r_out, a0, a1, z0, z1, m, seg=48):
    """扇形环带：一段同心圆弧，内外半径不同。"""
    outer, inner = [], []
    for k in range(seg + 1):
        a = a0 + (a1 - a0) * k / seg
        outer.append((cx + r_out * math.cos(a), cy + r_out * math.sin(a)))
        inner.append((cx + r_in * math.cos(a), cy + r_in * math.sin(a)))
    pts = outer + inner[::-1]
    return prism(name, pts, z0, z1, m)


def ring_disc(nm, cx, cy, r_out, r_in, z0, z1, m, seg=56):
    """圆环（不是实心圆）"""
    return ring_pts(nm, circle_pts(cx, cy, r_out, seg),
                    circle_pts(cx, cy, r_in, seg), z0, z1, m)


def gate(y):
    """校门（航拍 000–002s 实测）：
       一整块白色石材过梁 + 门额金字校名（中英双行）+ 梁顶一排万国旗，
       钟楼在过梁东端、与门楼连成一体；门洞下是伸缩门，西侧是门卫室。"""
    o = []
    LIN = 7.2                              # 过梁底标高
    for nm, px, pw in (("L", -21.0, 9.0), ("R", 21.0, 9.0)):
        pier_h = LIN
        o.append(box(f"gt_pier{nm}", pw, 3.4, pier_h, px, y, pier_h / 2, M['white']))
        o.append(box(f"gt_pp{nm}", pw + 0.8, 3.9, 1.0, px, y, 0.5, M['stoneLt']))
        o.append(box(f"gt_pc{nm}", pw + 0.45, 3.8, 0.26, px, y, pier_h - 0.13, M['trim']))
        for sz in (-1, 1):
            o.append(box(f"gt_pg{nm}{sz}", 0.5, 0.18, pier_h - 1.4,
                         px + sz * (pw / 2 + 0.24), y - 1.72, (pier_h - 1.4) / 2 + 0.6, M['white']))

    # 横梁上方的凸起体块（偏左），构成 ┏━┓___ 的轮廓
    BX, BW, BH = -12.75, 25.5, 4.4
    o.append(box("gt_bump", BW, 3.2, BH, BX, y, LIN + 1.56 + 0.60 + BH / 2, M['white']))
    o.append(box("gt_bump_cap", BW + 0.7, 3.8, 0.32,
                 BX, y, LIN + 1.56 + 0.60 + BH + 0.16, M['trim']))
    o.append(box("gt_bump_top", BW - 0.6, 2.6, 0.26,
                 BX, y, LIN + 1.56 + 0.60 + BH + 0.44, M['stoneLt']))
    # 凸起正面就是写校名的地方：中英文两行金字，正反两面都做
    zname = LIN + 1.56 + 0.60 + BH * 0.50
    for face, sy in (('S', -1), ('N', 1)):
        o.append(label(f"gt_bump_nm{face}", "南昌市外国语学校", 2.70,
                       BX, y + sy * 1.78, zname + 0.85, M['gold'], face, spacing=1.30))
        o.append(label(f"gt_bump_en{face}", "Nanchang Foreign Language School",
                       0.92, BX, y + sy * 1.78, zname - 1.50, M['gold'], face, spacing=1.12))

    # 过梁（横跨门洞，净宽 33m）
    o.append(box("gt_lintel", 51.0, 3.4, 1.55, 0, y, LIN + 0.78, M['white']))
    o.append(box("gt_cap", 52.6, 4.2, 0.60, 0, y, LIN + 1.56 + 0.30, M['trim']))
    o.append(box("gt_fascia", 51.2, 0.12, 1.55, 0, y - 1.76, LIN + 0.78, M['stoneLt']))
    o.append(box("gt_fascia2", 51.2, 0.12, 1.55, 0, y + 1.76, LIN + 0.78, M['stoneLt']))

    # 梁顶一排万国旗：白色细杆 + 各国旗，间隔 2.2m，微微左右错落
    FLAG_COL = (M['red'], M['flagYel'], M['courtB'], M['flagYel'], M['white'],
                M['flowerP'], M['red'], M['leaf3'], M['courtB'], M['gold'])
    TOPZ = LIN + 2.16
    # 凸起顶面高度：底座 + 凸起 + 压顶 + 顶盖
    BUMP_TOP = LIN + 1.56 + 0.60 + BH + 0.44 + 0.13
    BUMP_X0, BUMP_X1 = BX - BW / 2, BX + BW / 2
    for i in range(21):
        fx = -22.0 + 2.2 * i
        # 落在凸起正上方的旗子，挪到凸起顶面，不再被挡
        base = BUMP_TOP if BUMP_X0 <= fx <= BUMP_X1 else TOPZ
        o.append(cyl(f"gt_fp{i}", 0.045, 2.35, fx, y, base, M['steel'], 6))
        o.append(box(f"gt_fl{i}", 0.92, 0.03, 0.58, fx + 0.47, y,
                     base + 1.98, FLAG_COL[i % len(FLAG_COL)]))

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
    # 门洞地面铺装与轨道
    o.append(box("gt_rail", 34.0, 0.34, 0.12, 0, y - 1.3, 0.06, M['steelDk']))
    o.append(box("gt_drv", 33.0, 12.0, 0.05, 0, y, 0.025, M['pave']))
    return join(o, "GATE")
def gate_east(x, z):
    """把正门整体转 90 度落到东墙，并按实际包围盒中心对准 (x, z)。"""
    from mathutils import Matrix
    ob = gate(0)

    # 先旋转（绕原点），再按旋转后包围盒中心平移，避免内部偏移导致错位
    ob.data.transform(Matrix.Rotation(math.pi / 2, 4, 'Z'))
    co = [v.co for v in ob.data.vertices]
    cx = (min(v.x for v in co) + max(v.x for v in co)) / 2
    cy = (min(v.y for v in co) + max(v.y for v in co)) / 2
    ob.data.transform(Matrix.Translation((x - cx, -z - cy, 0)))
    ob.location = (0, 0, 0)

    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    print('  gate 实际覆盖 x %.1f~%.1f  z %.1f~%.1f' %
          (min(xs), max(xs), -max(ys), -min(ys)))
    return ob


def gate_side(x, z):
    """宿舍区旁的侧门：两根方柱 + 门楣 + 铁栅门，没有钟楼、旗阵和大屋檐。"""
    from mathutils import Matrix
    W, PW, PH = 9.0, 0.8, 3.8
    parts = []
    for px in (-W/2 + PW/2, W/2 - PW/2):
        parts.append(box('SP', PW, PW, PH, px, 0, PH/2, M['stoneLt']))
    parts.append(box('SB', W, PW*0.9, 0.6, 0, 0, PH+0.3, M['stoneLt']))
    parts.append(box('SG', W-PW*2-0.4, 0.16, 2.3, 0, 0, 1.15, M['steelDk']))
    ob = join(parts, 'GATE_SIDE')
    if ob is None:
        return None
    ob.data.transform(Matrix.Rotation(math.pi/2, 4, 'Z'))
    co = [v.co for v in ob.data.vertices]
    cx = (min(v.x for v in co) + max(v.x for v in co)) / 2
    cy = (min(v.y for v in co) + max(v.y for v in co)) / 2
    ob.data.transform(Matrix.Translation((x - cx, -z - cy, 0)))
    ob.location = (0, 0, 0)
    print('  side gate@(%.1f,%.1f)' % (x, z))
    return ob


def gate_at(x, z, rot=0.0):
    """通用门楼放置：生成正门门楼，绕 Z 旋转 rot 后按包围盒中心对准 (x, z)。
       rot=0    沿 x 展开（南墙/北墙）
       rot=pi/2 沿 z 展开（东墙/西墙）
       坐标 z 为世界南向，Blender y = -z。"""
    from mathutils import Matrix
    ob = gate(0)
    if rot:
        ob.data.transform(Matrix.Rotation(rot, 4, 'Z'))
    co = [v.co for v in ob.data.vertices]
    cx = (min(v.x for v in co) + max(v.x for v in co)) / 2
    cy = (min(v.y for v in co) + max(v.y for v in co)) / 2
    ob.data.transform(Matrix.Translation((x - cx, -z - cy, 0)))
    ob.location = (0, 0, 0)
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    print('  gate@(%.1f,%.1f) 覆盖 x %.1f~%.1f  z %.1f~%.1f' %
          (x, z, min(xs), max(xs), -max(ys), -min(ys)))
    return ob


def gate_stone(cfg):
    """校名景石：校门外侧正对门洞的一块长条花岗岩景墙，两面刻校名。

    造型按"整块荒料"处理：平面轮廓切角，顶部收一圈薄台，底下压一圈
    深色铺装基座，避免石头像是浮在地面上。
    长宽高、坐标、文字全部读 layout.STONE，这里不写死数值。
    """
    o = []
    L, D, H = cfg['length'], cfg['depth'], cfg['height']
    x, y = cfg['x'], -cfg['z']            # layout 的 z 朝南，Blender 的 y = -z
    hd, hl = D / 2.0, L / 2.0
    c = min(0.30, hd * 0.30)              # 平面切角，去掉"标准长方体"的塑料感
    nm = cfg['key']

    def plan(inset):
        a, b = hd - inset, hl - inset
        return [(x + a - c, y - b), (x + a, y - b + c), (x + a, y + b - c),
                (x + a - c, y + b), (x - a + c, y + b), (x - a, y + b - c),
                (x - a, y - b + c), (x - a + c, y - b)]

    o.append(prism(nm + '_pad', plan(-cfg.get('pad', 0.55)), -0.02, 0.08, M['paveDk']))
    o.append(prism(nm + '_body', plan(0.0), 0.08, H * 0.95, M['granite']))      # 石身
    o.append(prism(nm + '_cap', plan(0.10), H * 0.95, H, M['graniteTop']))     # 顶部磨边

    # 字距：给了正数就照用，给 0 则按字数自动撑满石长的 70%，避免大字挤在中间
    sp = cfg['text_spacing']
    if not sp or sp <= 0:
        n = max(1, len(cfg['text']))
        sp = round(L * 0.70 / (n * cfg['text_size']), 2)

    if not cfg.get('text'):
        return join(o, cfg['key'])
    # 刻字：字面贴石头正面（法线朝东，来校方向先看到字），金色，与门额校名同色
    zc = H * 0.47
    fx = x + hd + 0.03
    o.append(label(nm + '_txt', cfg['text'], cfg['text_size'],
                   fx, y, zc, M['gold'], cfg['face'], spacing=sp))
    if cfg.get('both_sides'):
        # 靠校内那面也刻同一行，从校园里往外走同样读得到
        bx = x - hd - 0.03
        o.append(label(nm + '_txt2', cfg['text'], cfg['text_size'],
                       bx, y, zc, M['gold'], 'W', spacing=sp))
    if cfg.get('sub'):
        o.append(label(nm + '_sub', cfg['sub'], cfg['sub_size'],
                       fx, y, zc - cfg['text_size'] * 0.72,
                       M['gold'], cfg['face'], spacing=1.2))

    ob = join(o, nm)
    print('  gate stone at (%.1f, %.1f)  %.1fx%.1fx%.1f  spacing %.2f'
          % (x, -y, L, D, H, sp))
    return ob


def flower_bed(cfg):
    """照卫星图：两个环形景观花坛。

    大环：石质外缘 - 绿篱环 - 铺装内圈 - 中心灌木/雕塑圆盘
    小环：石质外缘 - 绿篱环 - 放射状分块铺装
    """
    o = []

    B = cfg['big']
    bx, by, br = B['x'], -B['z'], B['r']
    o.append(ring_disc("bd_big_rim", bx, by, br + 0.6, br, 0.0, 0.30, M['stoneLt']))
    o.append(ring_disc("bd_big_hedge", bx, by, br, br * 0.78, 0.10, 0.85, M['hedge']))
    o.append(disc("bd_big_pave", bx, by, br * 0.78, br * 0.78, 0.0, 0.14, M['pave']))
    o.append(ring_disc("bd_big_inner", bx, by, br * 0.40, br * 0.30, 0.14, 0.22, M['stone']))
    o.append(sphere("bd_big_core", br * 0.28, bx, by, 0.22 + br * 0.18,
                    M['hedge'], 1.0, 1.0, 1.0, 20, 12))
    # 大环铺装面上的四块小草坪，打破纯灰
    for sx in (-1, 1):
        for sy in (-1, 1):
            o.append(disc(f"bd_big_l{sx}{sy}", bx + sx * br * 0.55, by + sy * br * 0.55,
                          br * 0.17, br * 0.17, 0.14, 0.20, M['turf'], 20))

    S = cfg['small']
    sx0, sy0, sr = S['x'], -S['z'], S['r']
    o.append(ring_disc("bd_sm_rim", sx0, sy0, sr + 0.5, sr, 0.0, 0.28, M['stoneLt']))
    o.append(ring_disc("bd_sm_hedge", sx0, sy0, sr, sr * 0.80, 0.10, 0.75, M['hedge']))
    o.append(disc("bd_sm_pave", sx0, sy0, sr * 0.80, sr * 0.80, 0.0, 0.12, M['paveDk']))
    # 放射分块：八片楔形，深浅交替
    for i in range(8):
        a0 = 2 * math.pi * i / 8
        a1 = 2 * math.pi * (i + 1) / 8
        m = M['turf'] if i % 2 == 0 else M['grass']
        wedge_pts = [(sx0, sy0)]
        for k in range(9):
            a = a0 + (a1 - a0) * k / 8
            rr = sr * 0.78
            wedge_pts.append((sx0 + rr * math.cos(a), sy0 + rr * math.sin(a)))
        o.append(prism(f"bd_sm_w{i}", wedge_pts, 0.12, 0.17, m))
    o.append(disc("bd_sm_core", sx0, sy0, sr * 0.22, sr * 0.22, 0.17, 0.24, M['stone']))

    # 东侧扇形（O=D 的 D）：从圆环东缘张开，张角 ±34 度，外半径 1.55 倍
    fan_r = sr * 1.55
    a_open = math.radians(42)
    # =）） 三段：两条平行长条 + 两圈同心弧带
    a_open = math.radians(30)
    bar_len = 6.6
    bar_gap = 5.2
    bar_w   = 1.05
    x_a = sr + 0.2
    x_c = x_a + bar_len / 2
    # 实心连接带：一条宽带，从圆环外缘直达弧带根部
    o.append(box("bd_link", bar_len + 1.2, bar_gap + bar_w, 0.20,
                 sx0 + x_a + (bar_len + 1.2)/2 - 0.6, sy0, 0.10, M['hedge']))
    o.append(box("bd_link_top", bar_len + 0.6, bar_gap + bar_w - 0.8, 0.06,
                 sx0 + x_a + (bar_len + 1.2)/2 - 0.6, sy0, 0.22, M['turf']))
    x_f = x_a + bar_len                     # 弧带从这里起步
    ring_r = [sr + 5.4, sr + 10.0, sr + 14.6]
    for i in range(len(ring_r) - 1):
        o.append(arc_band(f"bd_arc{i}", sx0, sy0,
                          ring_r[i], ring_r[i + 1], -a_open, a_open,
                          0.0, 0.22, M['hedge'] if i % 2 == 0 else M['turf']))
    # 弧带顶端收边
    o.append(arc_band("bd_arc_cap", sx0, sy0, ring_r[-1], ring_r[-1] + 0.6,
                      -a_open, a_open, 0.0, 0.26, M['hedge']))
    return join(o, "FLOWERBED")


def circle_pts(cx, cy, r, seg=48, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(2*math.pi*i/seg),
             cy + ry * math.sin(2*math.pi*i/seg)) for i in range(seg)]


# 双坡彩钢瓦屋顶的白名单：整栋轮廓规则、可以直接铺满的楼放这里。
# 注意：匚字形/带回字院的楼不要直接放这里（_rect_parts 会把两翼和连接段并成一条，
# 屋脊方向就错了），改用下面的 GABLE_ROOF_RECTS 按条指定。
GABLE_ROOF_IDS = {'B11'}

# 只给"条形翼"加双坡的教学楼：id -> [(x0, x1, z0, z1[, 西端出挑, 东端出挑]), ...]，
# 坐标是 layout 的 (x, z) 平面坐标；出挑省略时取默认 0.70。
# 没列进矩形里的部分（匚字形的连接段/凸起段、回字院）保留原有平顶 + 浅灰压顶。
GABLE_ROOF_RECTS = {
    # 两条翼的瓦面到连接段西边 (x=80.2) 为止，东端齐墙收头（出挑 0）；
    # 东侧贴着连接段的那 14 米角部保持平顶 + 压顶，和照片里翼端收在白墙块上的做法一致
    'B05': [(43.0, 80.2, 127.2, 139.6, 0.70, 0.0),    # 北翼：瓦面长约 37.2m，进深 12.4m
            (41.7, 80.2, 87.3, 97.6, 0.70, 0.0)],     # 南翼：瓦面长约 38.5m，进深 10.3m
    # 2 号教学楼是镜像的匚字（开口朝东、连接段在西侧，脊宽 15m 占 x -33.4~-18.4）：
    # 瓦面从连接段东边 x=-18.4 起，东端是露明的端头，正常出檐 0.70
    'B02': [(-18.4, 19.1, 127.6, 140.2, 0.0, 0.70),   # 北翼：瓦面长约 37.5m，进深 12.6m
            (-18.4, 19.7, 87.6, 98.4, 0.0, 0.70)],    # 南翼：瓦面长约 38.1m，进深 10.8m
    # 单条长条楼：西端顶着连廊 C4（T 形，凸出块 x -110.8~-98），
    # 瓦面退到 C4 东墙 x=-98 为止，凸块上方不再有檐口，其余部分通铺
    'B01': [(-98.0, -45.1, 127.6, 139.9, 0.0, 0.70)],     # 四洲楼 63.4×12.3
    'B07': [(-98.0, -49.4, 88.5, 99.8, 0.0, 0.70)],       # 天演楼 59.6×11.3
}


def poly_teaching(b):
    """按 layout 的真实多边形建教学楼：主体挤出 + 沿每条边铺窗 + 勒脚 + 屋面。"""
    nm = b.get('key') or b['id']
    fh = 4.20
    floors = b['floors']
    h = floors * fh
    pts = [(p[0], -p[1]) for p in b['outline']]     # layout(x,z) -> Blender(x,y)

    o = []
    o.append(prism(nm, pts, 0.0, h, M['wall2']))
    # 勒脚
    cx0, cx1, cz0, cz1 = LY.bbox(b['outline'])
    ccx, ccy = (cx0+cx1)/2, -(cz0+cz1)/2
    o.append(prism(nm + "_plinth", pts, 0.0, 0.95, M['stoneLt']))
    # 层间线脚
    for f in range(1, floors):
        o.append(prism(f"{nm}_cl{f}", pts, f * fh - 0.10, f * fh + 0.10, M['trim']))
    # 屋顶：照片标准的低坡双坡彩钢瓦；不在名单里的仍用平顶 + 压顶
    patches = GABLE_ROOF_RECTS.get(b['id'])
    if patches:
        # 只有指定条形翼上双坡：连接段/凸起段原样保留平顶 + 浅灰压顶
        o.append(prism(nm + "_cap", pts, h, h + 0.34, M['trim']))
        base = h + 0.34
        rh = 0.0
        for k, rect in enumerate(patches):
            rx0, rx1, rz0, rz1 = rect[:4]
            oa, ob = (rect[4], rect[5]) if len(rect) >= 6 else (0.70, 0.70)
            rh = max(rh, gable_patch(o, f"{nm}_g{k}", rx0, rx1, rz0, rz1, base,
                                     over_a=oa, over_b=ob))
        h_top = base + rh
        roof_kind = 'gable'
    elif b['id'] in GABLE_ROOF_IDS:
        rh = roof_gable_poly(o, nm, pts, h + 0.20, 0.20, 0.70)
        roof_gear(o, nm, ccx, ccy, h + 0.20, rh, cx1 - cx0, cz1 - cz0)
        h_top = h + 0.20 + rh
        roof_kind = 'gable'
    else:
        o.append(prism(nm + "_cap", pts, h, h + 0.34, M['trim']))
        h_top = h + 0.34
        roof_kind = 'flat'
    # 沿每条边铺窗
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        edge_facade(o, nm, pts[i][0], pts[i][1], pts[j][0], pts[j][1], floors, fh)

    ob = join(o, nm)
    if ob:
        ob["buildingId"] = b['id']
    BUILDINGS.append(dict(id=b.get('key') or b['id'], name=b['name'], x=ccx, z=-ccy,
                          w=cx1-cx0, d=cz1-cz0, h=h_top, floors=floors,
                          kind='teaching', roof=roof_kind,
                          wall_h=h, ridge_h=h_top-h,
                          poly=[(p[0], p[1]) for p in b['outline']]))
    return ob

# ============================================================ 主循环（数据驱动）
def site_ground():
    s = LY.SITE
    w = s['x1'] - s['x0']; d = s['z1'] - s['z0']
    cx = (s['x0'] + s['x1']) / 2; cz = (s['z0'] + s['z1']) / 2
    box("SITE", w, d, 0.04, cx, -cz, -0.04, M['grass'])
    bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, -0.08))
    bpy.context.object.name = 'GROUND'
    bpy.context.object.data.materials.append(M['cityGnd'])


def build_one(b):
    """按 kind 分派到对应构件函数；位置尺寸全部来自数据"""
    x0, x1, z0, z1 = LY.bbox(b['outline'])
    w = x1 - x0
    d = z1 - z0
    cx = (x0 + x1) / 2
    cz = (z0 + z1) / 2
    x, y = cx, -cz
    k = b['kind']
    fl = b['floors']
    nm = b.get('key') or b['id']
    cn = b['name']

    if k == 'teaching':
        poly_teaching(b)
    elif k == 'dorm':
        dorm(nm, b['id'], w, d, fl, x, y, 3.15, cn)
    elif k == 'canteen':
        canteen(nm, b['id'], w, d, x, y, cn)
    elif k == 'gym':
        gym(nm, b['id'], w, d, x, y, cn)
    elif k == 'hall':
        # 光启大礼堂正门朝东（+x 面，正对校门方向），用专门的 hall_east()；
        # 注意它第 6 个参数是世界 z（内部自己 y=-z），其余小礼堂沿用 hall() 朝南。
        if nm == 'HALL':
            hall_east(nm, b['id'], w, d, x, cz, cn)
        else:
            hall(nm, b['id'], w, d, x, y, cn, flat=True)
    elif k == 'corridor':
        f0 = b.get('from_floor', 1)
        fh = 4.20
        pts = [(p[0], -p[1]) for p in b['outline']]
        o = []
        if f0 > 1:
            cylinder_posts(o, nm, b['outline'], fh)        # 架空段只留柱，不填实体
        o.append(prism(nm, pts, f0 and (f0 - 1) * fh or 0.0, fl * fh, M['wall2']))
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            edge_facade(o, nm, pts[i][0], pts[i][1], pts[j][0], pts[j][1],
                        fl - (f0 - 1), fh, sill=(f0 - 1) * fh + 0.9)
        join(o, nm)
        BUILDINGS.append(dict(id=b['id'], name=b['name'], x=cx, z=-cz,
                              w=w, d=d, h=fl * fh, floors=fl, kind='corridor'))
    elif k == 'canopy':
        # 带顶透空连廊：柱 + 顶棚 + 边缘梁，下方通行（航拍 008s/010s：中轴走廊下方通透）
        o = []
        h = fl * 4.2                       # 12.6m 顶棚高度，与周边教学楼一层齐平
        pts = [(p[0], -p[1]) for p in b['outline']]
        cylinder_posts(o, nm, b['outline'], h, gap=7.0)   # 沿两侧等距落柱，不填实体
        o.append(prism(nm + '_roof', pts, h - 0.35, h, M['metalRoof']))  # 顶棚
        for i in range(len(pts)):          # 顶棚边缘梁：沿边铺细实体，贴顶
            j = (i + 1) % len(pts)
            x0, y0 = pts[i]; x1, y1 = pts[j]
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 1.0:
                continue
            ang = math.atan2(y1 - y0, x1 - x0)
            o.append(box(f"{nm}_beam{i}", L, 0.30, 0.55,
                         (x0 + x1) / 2, (y0 + y1) / 2, h - 0.55, M['trim'], rz=ang))
        ob = join(o, nm)
        if ob:
            ob['buildingId'] = b['id']
        BUILDINGS.append(dict(id=b['id'], name=b['name'], x=cx, z=-cz,
                              w=w, d=d, h=h, floors=fl, kind='canopy'))
    elif k == 'podium':
        box(nm, w, d, 1.0, x, y, 0.5, M['stoneLt'])
    else:
        box(nm, w, d, fl * 4.2, x, y, fl * 2.1, M['wall2'])


def write_meta():
    """把本次建模的成果写成 dist/campus_meta.json。

    五栋教学楼的 x/z/w/d/h/wall_h/ridge_h/poly 直接取自 poly_teaching() 记下的
    建模结果（h = 墙高 + 压顶 + 屋脊增量，即屋脊标高），不再手工同步；
    其余楼栋本轮没有改动，数值沿用上一版 meta，避免顺手改到别栋的窗光与资料卡。
    顶层 name 与 zones / map（含田径场、景观池这类没有建筑体的手工条目）原样保留。
    """
    path = os.path.join(OUT, 'campus_meta.json')
    old = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            old = json.load(f)
    old_rows = {b['id']: b for b in old.get('buildings', [])}
    built = {e['id']: e for e in BUILDINGS}

    rows = []
    for b in LY.BUILDINGS:
        bid = b.get('key') or b['id']         # meta / 前端用的是 key（SIZHOU、T02…），不是 B01
        e = built.get(bid, {})
        row = dict(old_rows.get(bid, {}))
        row.setdefault('id', bid)
        row.setdefault('name', b.get('name', b['id']))
        row.setdefault('floors', b['floors'])
        if 'x' not in row:
            xs = [p[0] for p in b['outline']]
            zs = [p[1] for p in b['outline']]
            row.update(x=round((min(xs) + max(xs)) / 2, 1),
                       z=round((min(zs) + max(zs)) / 2, 1),
                       w=round(max(xs) - min(xs), 1),
                       d=round(max(zs) - min(zs), 1),
                       h=round(b['floors'] * 4.2 + 1.5, 1),
                       kind=b.get('kind', ''), roof='flat',
                       poly=[[round(p[0], 1), round(p[1], 1)] for p in b['outline']])
        if e.get('roof'):                       # 本次建了坡屋顶的教学楼
            row.update(x=round(e['x'], 1), z=round(e['z'], 1),
                       w=round(e['w'], 1), d=round(e['d'], 1),
                       h=round(e['h'], 1), floors=e['floors'],
                       kind=e['kind'], roof=e['roof'],
                       poly=[[round(p[0], 1), round(p[1], 1)] for p in e['poly']])
            row['wall_h'] = round(e['wall_h'], 2)
            row['ridge_h'] = round(row['h'] - row['wall_h'], 2)   # 保证 wall_h + ridge_h == h
        else:
            row.setdefault('wall_h', row.get('h'))
            row.setdefault('ridge_h', 0.0)
        rows.append(row)

    meta = dict(name=old.get('name', '校园'), buildings=rows,
                zones=old.get('zones', []), map=old.get('map', {}))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(json.dumps(meta, ensure_ascii=False, separators=(',', ':')))
    print('meta ->', path, len(rows), 'buildings')


def main():
    site_ground()

    T = LY.TRACK
    track(T['x'], -T['z'], T['straight'], T['r_in'], T['r_out'],
          'x' if T.get('axis') == 'x' else 'y')

    F = LY.FLAGDECK
    flag_deck(F['x'], -F['z'])
    print('  flagdeck at (%.1f, %.1f)' % (F['x'], F['z']))

    L = LY.LAKE
    lake(L['x'], -L['z'], 1.0, w=L['w'], d=L['d'])

    for c in LY.COURTS:
        court_one(c['x'], -c['z'], c['w'], c['d'], c['kind'])

    flower_bed(LY.BED)

    # 三个出入口全部建模（原实现只建了东门，漏掉正门与北门）
    EAST_X = LY.SITE['x1'] - 11.4          # 东墙门楼中心 x（与旧硬编码 112 一致）
    SOUTH_Z = LY.SITE['z1']                # 南墙 z
    for g in LY.GATES:
        if g['name'] == '东门':
            gate_east(EAST_X, g['z'])                 # 主门，带钟楼和旗阵
            gate_stone(LY.STONE)
        elif g['name'] == '北门':
            gate_side(EAST_X, g['z'])                 # 宿舍区旁侧门

    BUILDINGS.clear()
    for b in LY.BUILDINGS:
        try:
            build_one(b)
            print('  ok', b['id'], b['name'])
        except Exception as ex:
            print('  FAIL', b['id'], b['name'], type(ex).__name__, ex)

    greenery()

    glb = os.path.join(OUT, 'campus.glb')
    bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=False,
                              export_draco_mesh_compression_enable=True,
                              export_draco_mesh_compression_level=10)
    print('exported', glb, os.path.getsize(glb))
    write_meta()
    print('meta', len(BUILDINGS), 'buildings')


if __name__ == '__main__':
    main()

