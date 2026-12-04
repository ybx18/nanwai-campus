# -*- coding: utf-8 -*-
"""航拍逐帧初步标注。数据来自对 143 张逐秒帧的人工判读。
输出：带标签联系表 / 按类别归档的关键帧 / Markdown 标注清单。
只做标注，不改动任何模型文件。"""
import os, math, shutil
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(BASE, 'frames')
SHEETS = os.path.join(BASE, 'sheets')
ANN = os.path.join(BASE, 'annotated')
os.makedirs(SHEETS, exist_ok=True)
os.makedirs(ANN, exist_ok=True)

FONT_PATH = 'C:/Windows/Fonts/msyh.ttc'
def font(sz):
    try:
        return ImageFont.truetype(FONT_PATH, sz)
    except Exception:
        return ImageFont.load_default()

# (秒, 短标签, 类别, 价值, 可核对事实)
# 价值 A = 可直接核对模型；B = 辅助参考；C = 过渡/重复
D = [
(0,'校门正面近景','gate','A','门额「南昌市外国语学校」；顶上一排彩色万国旗；右侧没有钟楼'),
(1,'校门正面','gate','A','校名与万国旗更清楚；门楼为整块白色石材过梁'),
(2,'校门正面','gate','A','门洞内是伸缩门；左侧门卫室'),
(3,'校门斜俯+广场','gate','B','门楼与广场圆坛同框'),
(4,'广场圆坛俯视+彩旗','plaza','A','彩旗沿广场边缘排开'),
(5,'广场圆坛俯视','plaza','B',''),
(6,'广场圆坛俯视','plaza','B',''),
(7,'广场圆坛俯视','plaza','B',''),
(8,'中轴广场+教学楼+跑道','plaza','A','广场尽头是中层建筑；远处红色跑道；建筑为平顶'),
(9,'教学楼屋顶+广场','teaching','B',''),
(10,'教学楼围合院内','teaching','A','四栋围合，中间是硬铺装小院，不是草坪'),
(11,'教学楼+跑道同框','teaching','B',''),
(12,'教学楼+跑道','teaching','B',''),
(13,'教学楼屋顶俯视','teaching','B',''),
(14,'教学楼+水池+跑道','lake','A','水池夹在教学楼与跑道之间'),
(15,'教学楼+水池俯视','lake','B',''),
(16,'教学楼+水池俯视','lake','B',''),
(17,'教学楼+水池俯视','lake','B',''),
(18,'水池+操场俯视','lake','B',''),
(19,'水池+操场俯视','track','B','足球场草坪上是临时活动图案，非常态'),

(20,'跑道+球场特写','track','A','八道红色塑胶跑道，内侧纯绿草坪，草坪上没有树'),
(21,'跑道+球场特写','track','A','跑道旁三片青绿底球场，砖红内场'),
(22,'水池+宿舍倒影','lake','B',''),
(23,'水池+六角亭','lake','A','曲桥 + 六角攒尖亭，红柱黑瓦'),
(24,'水池+六角亭','lake','A','亭子在水池北侧'),
(25,'六角亭+岸边黄花','lake','A','岸边种黄色花；亭边有石驳岸'),
(26,'宿舍楼+水池','dorm','B',''),
(27,'宿舍楼正面','dorm','A','白色多层，平顶铺太阳能板'),
(28,'宿舍楼侧视','dorm','A','平顶 + 太阳能板，不是坡顶'),
(29,'宿舍楼+远景高楼','dorm','B',''),
(30,'宿舍楼侧视','dorm','B',''),
(31,'宿舍楼+水池','dorm','B',''),
(32,'跑道+球场+太阳能屋顶','track','A','跑道东侧宿舍楼顶铺满太阳能板'),
(33,'跑道+球场+屋顶','track','B',''),
(34,'跑道+球场','track','B',''),
(35,'跑道+升旗台+三片球场','flag','A','升旗台在跑道弯道外侧，白色方台+红旗，夹在球场之间'),
(36,'升旗台近景','flag','A','同 035s，位置关系更清楚'),
(37,'跑道+升旗台+水池','flag','A','升旗台北侧紧接景观池'),
(38,'跑道全景','track','B',''),
(39,'跑道全景','track','B',''),

(40,'跑道+太阳能屋顶楼','track','A','跑道与宿舍楼之间隔着三片球场'),
(41,'跑道+屋顶','track','B',''),
(42,'跑道+屋顶','track','B',''),
(43,'跑道+屋顶','track','B',''),
(44,'高架桥+球场','road','A','校外紧邻高架/铁路，不是普通城市道路'),
(45,'高架+路口+球场','road','B',''),
(46,'高架+球场俯视','road','B',''),
(47,'高架+球场俯视','road','B',''),
(48,'球场+铁路高架','courts','A','六片球场：青绿地面配砖红区域；紧邻铁路高架'),
(49,'球场+道路','courts','B',''),
(50,'钥匙形花坛+球场','plaza','B',''),
(51,'球场+屋顶','courts','B',''),
(52,'教学楼围合+太阳能板','teaching','A','屋顶深蓝光伏板，不是蓝坡顶'),
(53,'教学楼围合庭院','teaching','A','围合院内是铺装+圆坛'),
(54,'教学楼围合庭院','teaching','A',''),
(55,'教学楼+圆坛','teaching','B',''),
(56,'教学楼+圆坛','teaching','B',''),
(57,'教学楼庭院','teaching','B',''),
(58,'教学楼庭院','teaching','B',''),
(59,'钥匙形花坛俯视','plaza','A','三部分：中间圆坛 + 右侧 NCFLS 扇形绿雕 + 左侧圆形绿岛'),

(60,'钥匙形花坛俯视近','plaza','A','圆坛中心是深色水面/雕塑'),
(61,'钥匙形花坛俯视','plaza','A',''),
(62,'钥匙形花坛俯视','plaza','A',''),
(63,'钥匙形花坛俯视','plaza','A',''),
(64,'教学楼+圆坛俯视','teaching','B',''),
(65,'教学楼中轴俯视','teaching','A','中轴对称，中央圆形广场'),
(66,'教学楼中轴俯视','teaching','A',''),
(67,'教学楼中轴俯视','teaching','B',''),
(68,'教学楼中轴俯视','teaching','B',''),
(69,'教学楼中轴俯视','teaching','B',''),
(70,'教学楼+道路俯视','teaching','B',''),
(71,'城市道路+教学楼','road','B',''),
(72,'道路+教学楼俯视','road','B',''),
(73,'道路+教学楼','road','B',''),
(74,'道路+体育场','road','B',''),
(75,'体育馆白顶+跑道','gym','A','体育馆是大跨银白色平顶'),
(76,'体育馆白顶+跑道','gym','A',''),
(77,'体育馆白顶+跑道','gym','B',''),
(78,'跑道+宿舍楼','track','B',''),
(79,'跑道+宿舍+球场','track','B',''),

(80,'宿舍+跑道俯视','dorm','B',''),
(81,'广场地面：校训墙','plaza','A','校训墙在中轴尽头；广场地面没有旗杆'),
(82,'广场地面：校训石','plaza','A','圆形下沉花坛+校训石；确认无旗杆'),
(83,'广场地面视角','plaza','A','两侧教学楼，中间广场'),
(84,'广场地面视角','plaza','B',''),
(85,'钥匙花坛地面近景','plaza','A','绿篱修剪+红叶植物，不是草坪'),
(86,'钥匙花坛地面近景','plaza','B',''),
(87,'钥匙花坛地面近景','plaza','B',''),
(88,'钥匙花坛地面近景','plaza','B',''),
(89,'钥匙花坛地面近景','plaza','B',''),
(90,'钥匙花坛俯视','plaza','A',''),
(91,'钥匙花坛近景','plaza','B',''),
(92,'钥匙花坛近景','plaza','B',''),
(93,'教学楼群俯视','teaching','B',''),
(94,'教学楼群俯视','teaching','B',''),
(95,'教学楼群俯视','teaching','B',''),
(96,'教学楼群俯视','teaching','B',''),
(97,'教学楼群俯视','teaching','B',''),
(98,'教学楼群俯视','teaching','B',''),
(99,'教学楼群俯视','teaching','B',''),

(100,'教学楼+圆坛俯视','teaching','B',''),
(101,'教学楼+圆坛俯视','teaching','B',''),
(102,'教学楼俯视','teaching','B',''),
(103,'教学楼俯视','teaching','B',''),
(104,'屋顶太阳能板特写','teaching','A','平顶铺满深蓝光伏板，成排布列'),
(105,'屋顶太阳能板特写','teaching','A',''),
(106,'屋顶太阳能板特写','teaching','A',''),
(107,'屋顶太阳能板特写','teaching','A',''),
(108,'屋顶太阳能板特写','teaching','B',''),
(109,'宿舍楼+水池俯视','dorm','B',''),
(110,'球场+林荫道','courts','B',''),
(111,'球场+林荫道','courts','B',''),
(112,'球场+林荫道','courts','B',''),
(113,'球场+林荫道','courts','B',''),
(114,'球场+林荫道','courts','B',''),
(115,'球场+教学楼','courts','B',''),
(116,'球场+教学楼','courts','B',''),
(117,'球场+教学楼','courts','B',''),
(118,'球场+教学楼','courts','B',''),
(119,'跑道+球场俯视','courts','B',''),

(120,'跑道+球场+草坪图案','track','A','草坪图案是毕业季临时布置'),
(121,'草坪图案特写','track','B',''),
(122,'升旗台+球场+跑道','flag','A','最清楚的一张：升旗台白色方台+红旗，跑道弯道外侧，两侧夹球场'),
(123,'跑道+草坪','track','B',''),
(124,'跑道+草坪','track','B',''),
(125,'跑道全景+宿舍','track','B',''),
(126,'教学楼群俯视','teaching','B',''),
(127,'教学楼群俯视','teaching','B',''),
(128,'教学楼群俯视','teaching','B',''),
(129,'教学楼群俯视','teaching','B',''),
(130,'教学楼群俯视','teaching','B',''),
(131,'教学楼+圆坛','teaching','B',''),
(132,'教学楼+圆坛','teaching','B',''),
(133,'教学楼+圆坛','teaching','B',''),
(134,'钥匙形花坛俯视','plaza','A',''),
(135,'钥匙形花坛俯视','plaza','A',''),
(136,'钥匙形花坛俯视','plaza','A',''),
(137,'钥匙形花坛俯视','plaza','A',''),
(138,'钥匙形花坛俯视（清晰）','plaza','A','最终定格：中圆坛 + NCFLS 扇形 + 左侧圆绿岛'),
(139,'钥匙形花坛俯视','plaza','A',''),

(140,'钥匙形花坛俯视','plaza','B',''),
(141,'钥匙形花坛俯视','plaza','B',''),
(142,'钥匙形花坛俯视','plaza','B',''),
]

CAT_NAME = {
 'gate':'校门', 'plaza':'广场花坛', 'teaching':'教学楼', 'dorm':'宿舍',
 'track':'跑道操场', 'courts':'室外球场', 'flag':'升旗台', 'lake':'景观池',
 'gym':'体育馆', 'road':'校外道路',
}

assert len(D) == 143, len(D)
by_sec = {r[0]: r for r in D}

# ---------- 1. 带标签联系表 ----------
per, cols, tw, th, pad, lab = 20, 5, 340, 191, 6, 30
f_small, f_big = font(17), font(19)
for si in range(0, len(D), per):
    chunk = D[si:si+per]
    W = cols*(tw+pad)+pad
    H = math.ceil(len(chunk)/cols)*(th+lab+pad)+pad
    sh = Image.new('RGB', (W,H), (238,239,241)); dr = ImageDraw.Draw(sh)
    for i,(sec,label,cat,val,note) in enumerate(chunk):
        fp = os.path.join(FRAMES, 'f_%04d.png' % (sec+1))
        im = Image.open(fp).convert('RGB').resize((tw,th), Image.LANCZOS)
        x = pad+(i%cols)*(tw+pad); y = pad+(i//cols)*(th+lab+pad)
        sh.paste(im, (x,y))
        dr.rectangle((x,y+th,x+tw,y+th+lab), fill=(26,30,36))
        color = (255,214,120) if val=='A' else ((196,206,218) if val=='B' else (130,138,148))
        dr.text((x+6,y+th+5), '%03ds  %s' % (sec,label), font=f_small, fill=(244,246,249))
        dr.text((x+tw-52,y+th+5), '[%s]' % val, font=f_big, fill=color)
    out = os.path.join(SHEETS, 'labeled_%02d.jpg' % (si//per+1))
    sh.save(out, quality=92)
    print('sheet', out)

# ---------- 2. A 级帧按类别归档 ----------
for cat in CAT_NAME:
    os.makedirs(os.path.join(ANN, cat), exist_ok=True)
copied = 0
for sec,label,cat,val,note in D:
    if val != 'A':
        continue
    src = os.path.join(FRAMES, 'f_%04d.png' % (sec+1))
    safe = label.replace('/','').replace(' ','')
    dst = os.path.join(ANN, cat, '%03ds_%s.png' % (sec, safe))
    shutil.copy2(src, dst); copied += 1
print('A级帧归档', copied)

# ---------- 3. Markdown 清单 ----------
md = []
md.append('# 航拍逐帧标注清单\n')
md.append('素材：BV1HV411J79u《航拍南昌市外国语学校九龙湖校区》，2021-04-21，142.6s。')
md.append('从 143 张逐秒帧人工判读。**A = 可直接核对模型，B = 辅助参考，C = 过渡/重复。**\n')
md.append('## 按类别汇总\n')
md.append('| 类别 | A级帧数 | 关键秒数 |')
md.append('|---|---:|---|')
for cat, cn in CAT_NAME.items():
    secs = [str(r[0]) for r in D if r[2]==cat and r[3]=='A']
    md.append('| %s | %d | %s |' % (cn, len(secs), ', '.join(secs) if secs else '—'))
md.append('\n## 全部 143 帧\n')
md.append('| 秒 | 标签 | 类别 | 价值 | 可核对的事实 |')
md.append('|---:|---|---|---|---|')
for sec,label,cat,val,note in D:
    md.append('| %03d | %s | %s | %s | %s |' % (sec,label,CAT_NAME[cat],val,note or '—'))
md.append('\n## 产物\n')
md.append('- `sheets/labeled_01.jpg` ~ `labeled_08.jpg`：带标签联系表，每格标注秒数、主体、价值等级。')
md.append('- `annotated/<类别>/`：A 级帧按类别归档，文件名含秒数与标签。')
md.append('- `frames/`：原始 143 张逐秒帧。\n')
md.append('**本轮只做标注，未改动任何模型文件。**')
out_md = 'F:/lobster/2026-11-21-23-56-26/campus/deliverables/航拍逐帧标注清单.md'
open(out_md,'w',encoding='utf-8').write('\n'.join(md))
print('清单', out_md)
