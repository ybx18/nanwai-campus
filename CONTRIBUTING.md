# 协作规范

本文档规定南外九龙湖校园 3D 漫游项目的分支命名、提交信息、Pull Request 与评审规则。
日常使用和构建请看 [README.md](README.md)。

仓库地址：<https://gitea.1536acef.top/silence/campus>

> **先读 [TOY_发布约束.md](TOY_发布约束.md)**：B 站 Toy 禁止 WebSocket、站外请求、外链和用户留言输入框。往 `dist/index.html` 加这类东西，自建站点能跑，Toy 会被审核打回。`main` 里的 `dist/` 不是 Toy 包，传 Toy 前必须剔除留言模块。

主分支 `main` 是线上版本。仓库维护者可以直接推送；**组员不要直推 `main`**，所有改动走分支加 Pull Request，哪怕只改一行文案。原因很简单：这个项目已经出现过一次“两个人各改一处，合并后互相覆盖”的事故。

## 一、先拿到代码

有仓库写权限的（协作组成员）：

```bash
git clone https://gitea.1536acef.top/silence/campus.git
cd campus
```

没有写权限的，先在网页上点右上角 **Fork**，把仓库复制到自己名下，再 clone 自己的副本：

```bash
git clone https://gitea.1536acef.top/<你的用户名>/campus.git
```

## 二、开一个分支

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

## 三、提交

只提交你要改的文件，别 `git add .`（仓库里有一堆本地调试产物）：

```bash
git add build.py layout.py
git commit -m "fix(track): 升旗台移到跑道外侧两组球场之间"
```

提交信息格式 `类型(范围): 一句话说清做了什么`。范围写楼栋或模块，比如 `gate`、`track`、`plaza`、`promo`、`dist`。

正文写**为什么**改，不要重复标题：

```
fix(track): 升旗台移到跑道外侧两组球场之间

航拍 122s 帧显示旗台在弯道外侧、两侧各三片球场，
原先建在场地北缘内侧。台身改为 20x9m，双旗杆。
```

一次提交解决一个问题。改完模型记得把 `build.py`、`layout.py` 和 `dist/campus.glb` 一起提交，否则别人拉下来看到的还是旧模型。

## 四、推送

```bash
git push -u origin fix/track-flag-position
```

推送成功后命令行会打印一条创建 PR 的链接，直接点开就是下一步。

## 五、发 Pull Request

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

## 六、评审与合并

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

## 哪些改动不用提 PR

- 内容文案的初稿、素材挑选、坐标核对：在腾讯文档里改，不进仓库
- 本地调试截图、中间产物：不要提交。`.gitignore` 已经挡掉了 `_*` 开头的目录、`*.mp4`、`*.blend`、`shots/`
- 单文件超过 10 MB 的东西先问一声，服务器有单文件大小限制

## 提交前自查

```bash
git status              # 暂存区里没有意外的文件
git diff --stat origin/main   # 改动范围和你说的一致
```

改了 `dist/index.html` 的，再跑一遍 Toy 红线自查（详情见 [TOY_发布约束.md](TOY_发布约束.md)）：

```bash
grep -nE "new WebSocket|wss://|/rest/v1/|<textarea|MqttLite|SYNC_HTTP|addNoteSprite|noteText" dist/index.html
```

有输出就说明 Toy 包会被打回，PR 描述里说明这是只上自建站点的功能、并告诉维护者打包时要剔除。
