# 南外九龙湖校园 3D 漫游

南昌市外国语学校九龙湖校区的可漫游三维校园。浏览器里直接走，不用装任何东西：鼠标拖拽转视角，WASD 走路，地图上点一下就能传送到对应楼栋。

在线体验：<https://campus.huaruan.tech/>（备用：<https://nanwai.huaruan.tech/>）

![运动区俯瞰](docs/screenshots/sport.jpg)

## 项目内容

> 根目录维护 `build.py`（生成层）和 `layout.py`（数据层）。建模系统已在 v5 重写：数据只放 `layout.py`，生成逻辑只在 `build.py`。旧版脚本与元数据归档在 [`legacy/`](legacy/README.md)，仅作历史参考，不要当数据源用。

| 模块 | 说明 |
| --- | --- |
| `dist/` | 正在运行的网页。单页应用，入口 `index.html`，模型 `campus.glb` |
| `build.py` | Blender 程序化建模脚本（生成层），只读 `layout.py`，不写死坐标 |
| `layout.py` | 总平面数据层，建筑多边形轮廓 + 跑道/球场/广场/围墙坐标都在这里，改布局只改这一处 |
| `campus-promo/` | 宣传片工程（HyperFrames）。63.5 秒，含分镜与配乐时间轴 |
| `deliverables/` | 文档：协作方案、分镜、平面核对报告、航拍逐帧分析、模型修订记录 |
| `_aerial_bili/` | 航拍视频逐帧分析脚本与标注数据（原始帧不入库） |
| `survey/` | 无人机采集任务书（五个架次的参数、交付与验收），另有早期机位图 |

## 页面能力

- 四个时段调色：清晨、正午、黄昏、夜晚。同一套后处理管线，参数按 `GRADE` 表切换
- 电影感后处理：S 曲线、分离色调、halation 泛光、暗角、颗粒、色散。渲染到 `WebGLRenderTarget` 再全屏合成
- 三档画质（`low` / `mid` / `high`），影响采样数、阴影、后期强度
- 20 个传送点、17 张建筑资料卡、12 个打卡点
- 移动端摇杆、第一人称、第三人称与俯瞰视角切换
- **触屏电脑 / 二合一**：只要设备支持触摸就会显示摇杆与跳跃键，鼠标键盘照常用；左半屏跟手摇杆走动，右半屏拖动转视角，鼠标锁定会在手指触摸时自动放开
- **手机横屏游戏模式**：点进入时请求全屏并尝试锁横屏；锁不了（iOS Safari）就弹旋转引导，转过来自动消失。横屏重排 HUD，摇杆跟手落点、推到底自动跑，右下角跳跃带轻震动，工具盘里可随时开关「横屏全屏」
- **无人机模式**：按 `V` 起飞，WASD 平飞、Q/E 升降、Shift 加速，仪表显示高度、水平速度、返航距离与电量，按 `R` 自动返航降落
- **校园时间**：左上角时钟按 18 倍速走，到点响上下课铃（合成音，不需要音频文件），时段随作息自动切换
- **环境音**：风声、树叶、远处人声、鸟鸣、虫鸣、脚步，全部 WebAudio 现场合成，不加载任何音频文件。音量随所在区域、时段、高度连续变化——食堂饭点人声最厚，上课时间广场变空，晚自习后虫鸣接上，飞高之后风变大。工具菜单里可关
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
blender -b -noaudio --python build.py
```

产物直接是 `campus.glb` 和 `campus_meta.json`（位于仓库根），拷进 `dist/` 覆盖同名文件就生效：

```bash
cp campus.glb dist/campus.glb
cp campus_meta.json dist/campus_meta.json
```

脚本跑完会逐栋打印 `ok` / `FAIL`，并有 `gate` 覆盖范围等几何校验输出。**动了 `layout.py` 里的坐标，必须重跑一次建模**，并同步检查 `dist/campus_meta.json`、前端 `INFO` 资料卡和 `TPOINTS` 传送点是否还对得上。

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

线上地址 <https://campus.huaruan.tech/>，备用 <https://nanwai.huaruan.tech/>。两个域名都指向 Cloudflare Pages 项目 `nanwai-campus`，发布目录是 `_deploy_clean/`。

国内访问走 WorkBuddy 的国内托管：`index.html` 是一个全屏 iframe，内容来自 WorkBuddy，地址栏仍是自己的域名。WorkBuddy 的资源靠访问首页下发的 Cookie 放行，如果 Cookie 被浏览器拦掉会退回 403，这种情况下用 <https://campus.huaruan.tech/full.html> 直连 Cloudflare Pages 的同一份最新版。

`_deploy_clean/` 里的文件：`index.html` 是套壳页，`full.html` 是从 `dist/index.html` 拷来的完整版，`campus.glb` / `assets/` / `vendor/` 给 `full.html` 用。

发布命令：

```bash
npx wrangler@latest pages deploy ./_deploy_clean --project-name=nanwai-campus
```

**直传部署不会删除旧文件**，这点踩过坑：

- `dist/` 里如果留着旧页面副本（`_index_bak*.html`），会一起被公开，别人能直接打开旧版。发布前挪走。

`check.html` 是**故意发布**的环境检测页，不要挪走。打不开网页的同学打开 <https://campus.huaruan.tech/check> 就能看到 WebGL、模型加载、网络三项的检测结果，出问题直接截图发群里。注意 Cloudflare 会把 `/check.html` 308 重定向到 `/check`，对外发链接用后者。
- 不要把 `.workbuddy/`、`.edgeone/` 这类部署元数据拷进发布目录。误传的敏感文件只能删掉 Pages 项目重建。

另有一个同名的 EdgeOne Pages 项目（`nanwai-campus`），默认域名有访问限制，自定义域名要等实名认证，不是线上实际入口，别对着它验收。

### B 站 Toy

Toy 里的版本和自建站点不是同一份包：Toy 沙箱禁止 WebSocket、站外请求、外链和用户留言输入框，所以留言功能只在自建域名与 WorkBuddy 上线，Toy 传的是剔除留言后的版本。打包与自查步骤见 [TOY_发布约束.md](TOY_发布约束.md)。

## 参与协作

所有改动走分支加 Pull Request，不要直推 `main`。
分支命名、提交信息格式、PR 描述模板、评审与合并规则见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 目录约定

```
campus/
├── dist/                 正在运行的网页
│   ├── index.html        全部前端逻辑（单文件，约 108 KB）
│   ├── campus.glb        三维模型
│   ├── campus_meta.json  楼栋清单，资料卡和传送点读它
│   ├── assets/           校徽、封面图、图标
│   └── vendor/           Three.js 及 draco 解码器
├── layout.py             总平面数据层，所有坐标的唯一来源
├── build.py              建模脚本（生成层）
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
