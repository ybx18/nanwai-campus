# 南外九龙湖校园 3D 漫游

南昌市外国语学校九龙湖校区的可漫游三维校园。浏览器里直接走，不用装任何东西：鼠标拖拽转视角，WASD 走路，地图上点一下就能传送到对应楼栋。

在线体验：<https://nanwai-campus.app.workbuddy.host/?sharecode=G44W72ZOKW>

![运动区俯瞰](docs/screenshots/sport.jpg)

## 项目内容

| 模块 | 说明 |
| --- | --- |
| `dist/` | 正在运行的网页。单页应用，入口 `index.html`，模型 `campus.glb` |
| `build_v4.py` | 整个校园的 Blender 程序化建模脚本，一栋楼一个函数，坐标全部来自 `layout/` |
| `layout/` | 场地尺寸表。跑道、球场、广场、围墙的位置都从这里读，改布局只改这一处 |
| `campus-promo/` | 宣传片工程（HyperFrames）。63.5 秒，含分镜与配乐时间轴 |
| `deliverables/` | 文档：协作方案、分镜、平面核对报告、航拍逐帧分析、模型修订记录 |
| `_aerial_bili/` | 航拍视频逐帧分析脚本与标注数据（原始帧不入库） |
| `survey/` | 拍摄任务书与机位图。`素材采集任务书_v2.html` 是给拍照、无人机、AI 建模三组的分工书 |

## 页面能力

- 四个时段调色：清晨、正午、黄昏、夜晚。同一套后处理管线，参数按 `GRADE` 表切换
- 电影感后处理：S 曲线、分离色调、halation 泛光、暗角、颗粒、色散。渲染到 `WebGLRenderTarget` 再全屏合成
- 三档画质（`low` / `mid` / `high`），影响采样数、阴影、后期强度
- 20 个传送点、17 张建筑资料卡、12 个打卡点
- 移动端摇杆、第一人称、第三人称与俯瞰视角切换
- **无人机模式**：按 `V` 起飞，WASD 平飞、Q/E 升降、Shift 加速，仪表显示高度、水平速度、返航距离与电量，按 `R` 自动返航降落
- **校园时间**：左上角时钟按 18 倍速走，到点响上下课铃（合成音，不需要音频文件），时段随作息自动切换
- **环境音**：风声、树叶、远处人声、鸟鸣、虫鸣、脚步，全部 WebAudio 现场合成，不加载任何音频文件。音量随所在区域、时段、高度连续变化——食堂饭点人声最厚，上课时间广场变空，晚自习后虫鸣接上，飞高之后风变大。工具菜单里可关
- **内景相册**：建筑卡片上的「内景照片」全屏左右翻。照片放进 `dist/assets/inside/<楼栋id>/`，在 `INFO` 条目的 `pix` 里加一行即可，没配的楼不显示按钮
- **夜间窗光**：黄昏与夜里，宿舍和教学楼按 `campus_meta.json` 的楼栋尺寸自动铺发光窗，不用手工摆灯
- 云是公告板 sprite 云团，不是低面数球

![校门](docs/screenshots/gate.jpg)

## 本地跑起来

网页是纯静态的，任何静态服务器都行：

```bash
cd dist
python -m http.server 8080
# 浏览器打开 http://127.0.0.1:8080
```

不要直接双击 `index.html`。`file://` 协议下浏览器会拦掉 GLB 和模块加载。

### 调试接口

页面加载完成后，控制台里有一个 `window.__dbg`，改坐标、定点截图都靠它：

```js
__dbg.time(2)                  // 切时段：0 晨 1 日 2 昏 3 夜
__dbg.setQ('high')             // low / mid / high
__dbg.fly(82, 30, -95, 0, -0.5) // 相机放到 (x=82, y=30, z=-95)，yaw=0，pitch=-0.5
__dbg.goto(16)                 // 传送到第 16 个传送点
__dbg.state()                  // 加载状态、模型是否就绪
__dbg.camera / __dbg.scene / __dbg.THREE
__dbg.pump(30)                 // 手动推进 30 帧（无头截图时用，rAF 会被节流）
```

## 重建三维模型

需要 Blender 4.5（脚本用了 4.5 的 API），命令行无头运行：

```bash
blender -b -noaudio --python build_v4.py
```

产物是 `campus_v4.glb` 和 `campus_v4_meta.json`，拷进 `dist/` 改名 `campus.glb` 和 `campus_meta.json` 就生效：

```bash
cp campus_v4.glb dist/campus.glb
cp campus_v4_meta.json dist/campus_meta.json
```

脚本跑完会打印体量数量、三角面数，并做一次 `check_overlaps()` 检查建筑是否互相插进去。**动了 `layout/` 里的尺寸，必须重跑一次建模**，否则网页里的碰撞和传送点会对不上。

几个已知的坑，改之前先看一眼：

- `cyl()` 生成的圆柱轴向沿 Z，做钟面这种竖直圆盘必须绕 X 或 Y 转 90 度
- 两层贴面共面会打架（草坪和割草纹），高度错开 1~2 厘米
- 平屋面加女儿墙不要用 `parapet()` 的默认压顶，那是一整块盖板，会把屋顶光伏全遮住

## 宣传片

工程在 `campus-promo/`，HyperFrames 0.10.15：

```bash
npx hyperframes lint
npx hyperframes render
```

渲染依赖 `ffprobe`，找不到时用环境变量指过去：

```bash
HYPERFRAMES_FFPROBE_PATH="C:/Program Files/Shotcut/ffprobe.exe" npx hyperframes render
```

分镜、时间码、配乐剪辑点在 `deliverables/宣传片分镜.md`。配乐是有版权的商用曲目，不进仓库，渲染前自己放进 `campus-promo/audio/`。

![黄昏运动区](docs/screenshots/dusk.jpg)

## 部署

线上地址 <https://nanwai-campus.app.workbuddy.host/?sharecode=G44W72ZOKW> 跑在 WorkBuddy 的站点托管上，发布目录就是 `dist/`。

**发布是整目录上传、覆盖式替换。**这两点踩过坑：

- 只改本地 `dist/`，线上不会变，必须在 WorkBuddy 里对这个目录重新发布一次。
- `dist/` 里如果留着旧页面副本（`_index_bak*.html`、`check.html`），会一起被公开，别人能直接打开旧版。发布前挪走。

另有一个同名的 EdgeOne Pages 项目（`nanwai-campus`），默认域名有访问限制，不是线上实际入口，别对着它验收。

## 参与协作：怎么提 PR

仓库地址：<https://gitea.1536acef.top/silence/campus>

主分支 `main` 是线上版本。仓库维护者可以直接推送；**组员不要直推 `main`**，所有改动走分支加 Pull Request，哪怕只改一行文案。原因很简单：这个项目已经出现过一次“两个人各改一处，合并后互相覆盖”的事故。

### 一、先拿到代码

有仓库写权限的（协作组成员）：

```bash
git clone https://gitea.1536acef.top/silence/campus.git
cd campus
```

没有写权限的，先在网页上点右上角 **Fork**，把仓库复制到自己名下，再 clone 自己的副本：

```bash
git clone https://gitea.1536acef.top/<你的用户名>/campus.git
```

### 二、开一个分支

分支名用 `类型/简短说明`，全小写，词之间用连字符：

```bash
git checkout -b fix/track-flag-position
```

| 前缀 | 用在什么改动 |
| --- | --- |
| `feat/` | 新增功能、新增楼栋、新增打卡点 |
| `fix/` | 修错误：模型位置、文案事实、显示异常 |
| `docs/` | 只改文档、注释、README |
| `style/` | 不影响行为的视觉调整（颜色、字体、间距） |
| `chore/` | 构建脚本、依赖、目录整理 |

一个分支只做一件事。改了升旗台就别顺手改校门，出问题时要能单独回滚。

### 三、提交

只提交你要改的文件，别 `git add .`（仓库里有一堆本地调试产物）：

```bash
git add build_v4.py layout/layout.py
git commit -m "fix(track): 升旗台移到跑道外侧两组球场之间"
```

提交信息格式 `类型(范围): 一句话说清做了什么`。范围写楼栋或模块，比如 `gate`、`track`、`plaza`、`promo`、`dist`。

正文写**为什么**改，不要重复标题：

```
fix(track): 升旗台移到跑道外侧两组球场之间

航拍 122s 帧显示旗台在弯道外侧、两侧各三片球场，
原先建在场地北缘内侧。台身改为 20x9m，双旗杆。
```

一次提交解决一个问题。改完模型记得把 `build_v4.py` 和 `dist/campus.glb` 一起提交，否则别人拉下来看到的还是旧模型。

### 四、推送

```bash
git push -u origin fix/track-flag-position
```

推送成功后命令行会打印一条创建 PR 的链接，直接点开就是下一步。

### 五、发 Pull Request

网页操作：

1. 打开仓库，进 **Pull Requests**，点 **New Pull Request**
2. 左边 `base` 选 `silence/campus` 的 `main`，右边 `compare` 选你刚推的分支
3. 标题照抄提交信息的第一行，描述里写三件事：**改了什么、为什么改、怎么验证的**
4. 右侧 **Reviewers** 选 `silence`，**Labels** 按类型选 `bug` / `enhancement` / `documentation`
5. 点 **Create Pull Request**

描述模板（直接复制）：

```markdown
## 改了什么
- 升旗台从场地北缘移到跑道外侧，两侧各三片球场
- 台身 20x9m，国旗杆 12.6m、校旗杆 10.4m

## 为什么
航拍 122s 帧显示旗台在弯道外侧，原位置错了。

## 怎么验证的
- Blender 重建，体量 45 个，三角面 19.1 万
- 本地起服务，俯视和场地视角各截一张图，贴在下面

## 影响范围
只动运动区。升旗台坐标变了，传送点 16 已同步。
```

### 六、评审与合并

- 至少一个人看过才能合。评审人只看两件事：**改动是不是只有它声称的那些**、**有没有验证**
- 有意见就在 PR 里留评论，作者继续往同一个分支推提交，PR 会自动更新，不用重开
- 合并用 **Squash Merge**，一个 PR 在 `main` 上只留一个提交
- 合并前如果提示冲突，先在本地把 `main` 合进你的分支解决，再推上来：

```bash
git fetch origin
git merge origin/main
# 解决冲突后
git add <冲突文件>
git commit
git push
```

### 哪些改动不用提 PR

- 内容文案的初稿、素材挑选、坐标核对：在腾讯文档里改，不进仓库
- 本地调试截图、中间产物：不要提交。`.gitignore` 已经挡掉了 `_*` 开头的目录、`*.mp4`、`*.blend`、`shots/`
- 单文件超过 10 MB 的东西先问一声，服务器有单文件大小限制

### 提交前自查

```bash
git status              # 暂存区里没有意外的文件
git diff --stat origin/main   # 改动范围和你说的一致
```

## 目录约定

```
campus/
├── dist/                 正在运行的网页
│   ├── index.html        全部前端逻辑（单文件，约 108 KB）
│   ├── campus.glb        三维模型
│   ├── campus_meta.json  楼栋清单，资料卡和传送点读它
│   ├── assets/           校徽、封面图、图标
│   └── vendor/           Three.js 及 draco 解码器
├── layout/layout.py      场地尺寸表，所有坐标的唯一来源
├── build_v4.py           建模脚本
├── campus-promo/         宣传片工程
├── deliverables/         文档
├── docs/screenshots/     README 用的截图
└── _aerial_bili/         航拍帧分析（原始帧不入库）
```

## 维护者

- 自建 Gitea：`silence`　<https://gitea.1536acef.top/silence/campus>
- GitHub 镜像：[ybx18/nanwai-campus](https://github.com/ybx18/nanwai-campus)

GitHub 那份是为了能在个人主页看到这个项目，去掉了模型二进制和宣传片，也去掉了一切含同学姓名的协作材料。能跑起来的完整仓库在 Gitea。

问题、素材、想加的东西，开 Issue 或者在协作群里说。
