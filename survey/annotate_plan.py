# -*- coding: utf-8 -*-
"""在招生平面图上标注拍摄机位（坐标为原图像素，580x428）"""
from PIL import Image, ImageDraw, ImageFont

SRC = r'F:/documents/Tencent Files/2156002378/nt_qq/nt_data/Pic/2026-11/Ori/ef2c02763e380a26570a1e57f05c3671.JPG'
OUT = r'F:/lobster/2026-11-21-23-56-26/campus/survey/拍摄机位图_原图标注.png'

S = 3
im = Image.open(SRC).convert('RGB').resize((580 * S, 428 * S), Image.LANCZOS)
d = ImageDraw.Draw(im, 'RGBA')

F = 'C:/Windows/Fonts/msyhbd.ttc'
def fs(n):
    return ImageFont.truetype(F, n)

# (编号, 圆标位置, 引线指向, 备注)
PINS = [
    ('01', 306, 330, 283, 302),
    ('02', 246, 316, 268, 292),
    ('03', 274, 232, 259, 254),
    ('04', 224, 178, 206, 164),
    ('05', 234, 142, 212, 132),
    ('06', 236, 104, 210, 101),
    ('07', 74, 152, 100, 128),
    ('08A', 366, 22, 356, 36),
    ('08B', 428, 70, 408, 79),
    ('08C', 322, 158, 316, 138),
    ('08D', 238, 106, 252, 103),
    ('09', 330, 140, 350, 127),
    ('10', 302, 210, 292, 193),
    ('11A', 106, 244, 118, 224),
    ('11B', 158, 248, 168, 224),
    ('11C', 198, 314, 190, 291),
    ('11D', 126, 322, 139, 305),
    ('12', 332, 302, 322, 279),
    ('13A', 442, 158, 424, 151),
    ('13B', 472, 240, 453, 219),
    ('14', 386, 260, 399, 241),
    ('15', 526, 190, 500, 186),
    ('16A', 340, 10, 352, 22),
    ('16B', 570, 220, 561, 215),
    ('16C', 74, 386, 84, 374),
    ('16D', 12, 94, 28, 106),
    ('17', 368, 230, 362, 209),
]

INK = (18, 24, 32)
WHITE = (255, 255, 255)

def halo_line(a, b, w=2):
    d.line([a, b], fill=(255, 255, 255, 190), width=w + 3)
    d.line([a, b], fill=INK + (215,), width=w)

for tag, bx, by, tx, ty in PINS:
    b = (bx * S, by * S)
    t = (tx * S, ty * S)
    if (bx, by) != (tx, ty):
        halo_line(b, t, 2)
    r = 9 * S if len(tag) == 2 else 11 * S
    d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=(255, 255, 255, 235))
    d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], outline=INK, width=3)
    ft = fs(int(9 * S) if len(tag) == 2 else int(7.6 * S))
    bb = d.textbbox((0, 0), tag, font=ft)
    d.text((b[0] - (bb[2] - bb[0]) / 2 - bb[0], b[1] - (bb[3] - bb[1]) / 2 - bb[1]),
           tag, font=ft, fill=INK)
    # 指向端的小实心点
    d.ellipse([t[0] - 3.5, t[1] - 3.5, t[0] + 3.5, t[1] + 3.5], fill=INK)

# ---- 图例（左上空白处）----
lx, ly = 8, 6
box = [lx * S, ly * S, (lx + 152) * S, (ly + 44) * S]
d.rectangle(box, fill=(255, 255, 255, 230), outline=(60, 66, 74), width=3)
d.text(((lx + 7) * S, (ly + 5) * S), '拍摄机位图', font=fs(int(8 * S)), fill=INK)
d.text(((lx + 7) * S, (ly + 22) * S), '编号对应《拍摄任务书》', font=fs(int(5.4 * S)), fill=(70, 76, 84))
d.text(((lx + 7) * S, (ly + 33) * S), '08A-D 跑道四角  16A-D 围墙四角', font=fs(int(5.4 * S)), fill=(70, 76, 84))

im.save(OUT)
im.save(OUT.replace('.png', '.jpg'), quality=93, subsampling=0, optimize=True)
print('ok', im.size, OUT)
