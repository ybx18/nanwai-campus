# 留言板后端 · 部署说明

前端已经写好"云端通道"，你只要部署一个后端、把地址填进 `dist/index.html` 里的一行常量，留言就永久存住，任何人进来都能看到。

```js
// dist/index.html 约 2423 行
const SYNC_HTTP={ url:'', key:'', table:'notes' };
```

- 两个都留空 → 纯实时模式（MQTT，只同步在线玩家的，关掉就散）
- 填了 → 云端模式（先拉历史，再实时；状态栏显示"云端已同步"）

---

## 方案 A：自己的服务器（推荐，最省事）

`server.py` 是单文件零依赖（只要 Python 3.8+），数据落 SQLite，重启不丢。

```bash
# 放到任意一台有公网的机器
PORT=8788 API_KEY=随便一串口令 python3 server.py
# 常驻
nohup env PORT=8788 API_KEY=随便一串口令 python3 server.py > /tmp/notes.log 2>&1 &
```

Nginx 反代（让它和校园站同域，省掉跨域麻烦）：

```nginx
location /notesapi/ {
    proxy_pass http://127.0.0.1:8788/;
    proxy_set_header X-Forwarded-For $remote_addr;
}
```

前端：

```js
const SYNC_HTTP={ url:'https://你的域名/notesapi', key:'随便一串口令', table:'notes' };
```

接口（想自己重写后端照这个实现就行）：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/rest/v1/notes?select=id,name,body,x,z,ts&order=created_at.desc&limit=200` | 拉历史 |
| POST | `/rest/v1/notes` | body `{id,name,body,x,z,ts}`，主键重复返回 409 |
| DELETE | `/rest/v1/notes?id=eq.<id>` | 删一条 |
| GET | `/health` | `{"ok":true,"notes":N}` |

请求头带 `apikey: <key>` 或 `Authorization: Bearer <key>`；已开 CORS，`OPTIONS` 预检返回 204。
内置限制：单条 ≤40 字、署名 ≤12 字、同 IP 每分钟 ≤30 条、总量上限 5000 条（超了丢最旧）。

---

## 方案 B：Supabase（不想养服务器）

1. 注册 supabase.com，新建项目
2. SQL Editor 里跑 `supabase.sql`（已写好建表 + RLS 策略）
3. 前端填：

```js
const SYNC_HTTP={
  url:'https://<项目ref>.supabase.co',
  key:'<anon public key>',
  table:'notes'
};
```

免费额度足够一个校园站用；国内直连偶尔慢，状态栏会显示"云端连接中…"，重试后自动恢复。

---

## 两个方案的共同点

- 留言是**公共频道**：谁都能看、谁都能删自己那条，别写电话住址
- 前端每 6 秒拉一次增量（其实拉全量 200 条，按 id 去重），关掉实时通道也能用
- 留言气泡位置由发帖时的 `x/z`（世界坐标）决定，和发帖人站在哪无关
