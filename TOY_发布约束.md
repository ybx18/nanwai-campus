# Toy 发布约束（硬红线）

> 给所有改 `dist/index.html`、打包或发布 Toy 的协作者。踩了这些，B 站 Toy 审核会直接打回——本地跑得通不代表能过审。

B 站 Toy 小游戏跑在受限沙箱里，和自建站点、WorkBuddy 国内托管不是同一套规则。**`main` 里的 `dist/` 不能原样传到 Toy。**

## 一、Toy 包里绝对不能出现

| 红线 | 具体表现 | 本项目踩过的实例 |
| --- | --- | --- |
| WebSocket / MQTT 长连接 | `new WebSocket(...)`、`wss://` 地址 | 留言同步用的 `MqttLite`，连 `wss://broker.emqx.io:8084/mqtt` |
| 站外 XHR / fetch | `fetch('https://<站外域名>/rest/v1/...')` 之类的 PostgREST / API 调用 | 留言持久化 `SYNC_HTTP`，三处 `fetch` 打站外数据库 |
| 外链 | 页面内跳站外的链接、外链脚本或资源 | — |
| 用户生成文字输入 | 文本输入框 / `<textarea>`，且把输入内容显示到页面上 | 留言板输入框 `noteText`、留言气泡 `addNoteSprite`、`helloName` 进校园问名字框 |
| 文本输入未接内容检测 SDK | 页面有 `<input type="text">` 却没调用 `toy.checkInputSafety()` | 2026-12-20 的 v127987 被驳回：`input_safety_sdk_missing`，回执"未接入玩家输入内容检测 SDK" |

本地静态资源请求（`campus_meta.json`、`./notes.json`、`assets/*.glb`、`vendor/`）不算站外请求，照常保留。

**只要包里还留着文本输入框（哪怕只是本地搜索建筑名），就必须接入 Toy 输入安全 SDK**，否则审核按 `input_safety_sdk_missing` 直接驳回。当前包已在搜索框处接入 `toy.checkInputSafety()`（见 `index.html` 里的 `__toyCheckInput`），仅在 Toy 容器内生效，普通浏览器里静默跳过。新增任何输入框都照这个模式接。

## 二、留言功能只上这些平台

- ✅ 自建域名 <https://campus.huaruan.tech/>（及备用域名）
- ✅ WorkBuddy 国内托管，含完整留言版
- ❌ **B 站 Toy：必须传剔除留言模块的版本**

`backend/notes/`（后端与 SQL）和 `dist/notes.json`（种子数据）是留言功能的配套文件，**不要放进 Toy 包**。

PR #32 把留言功能合进了 `main`，但 Toy 上运行的仍是剔除留言后的篮球版。后续别看到 `main` 有留言就把整份 `dist/` 直接传 Toy。

## 三、做 Toy 包的步骤

1. 从最新 `main` 的 `dist/` 复制一份到临时目录，**不要直接改仓库里的 `dist/`**。
2. 剔除留言相关代码，涉及符号：`MqttLite`、`NET_BROKERS`、`SYNC_HTTP`、`escNote`、`addNoteSprite`、`renderNoteList`、`noteText`、留言面板 DOM 与事件、`notes.json` 的读取。
3. 自查，下面这条命令**应当没有输出**：

   ```bash
   grep -nE "new WebSocket|wss://|/rest/v1/|<textarea|MqttLite|SYNC_HTTP|addNoteSprite|noteText" dist/index.html
   ```

4. 确认漫游、投篮、雪天、足球等玩法仍在，再用 Toy CLI 上传：

   ```bash
   toy update --json --yes
   ```

5. 上传后在 Toy 里实际打开一次，确认能进场景、能走路投篮；提交审核后看状态，别只信本地结果。

## 四、PR 自查

- 改了 `dist/index.html` 的 PR，在描述里写一句是否影响 Toy 包。
- 新增任何网络请求、输入框、外链之前，先对照上面的红线表。
- 只改文档也要同步这条约束到 Gitee / GitHub 镜像，避免镜像协作者看到的是旧规则。

有拿不准的，先在 PR 里问，别等审核打回再补。
