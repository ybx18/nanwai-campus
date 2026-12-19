#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
南外漫游校园 · 留言板小后端
单文件、零依赖（只要 Python 3.8+），数据落在 SQLite 文件里，重启不丢。

跑起来：
    PORT=8788 API_KEY=任意口令 python3 server.py
    # 想常驻： nohup python3 server.py > /tmp/notes.log 2>&1 &

接口（前端 HttpSync 已按这个协议写好，不用改前端）：
    GET    /rest/v1/notes?select=id,name,body,x,z,ts&order=created_at.desc&limit=200
    POST   /rest/v1/notes      body: {id,name,body,x,z,ts}   （主键重复返回 409）
    DELETE /rest/v1/notes?id=eq.<id>
    GET    /health             -> {"ok":true,"notes":N}

环境变量：
    PORT     监听端口，默认 8788
    DB       数据库文件，默认 ./notes.db
    API_KEY  若设置，则请求头 apikey / Authorization: Bearer <key> 必须匹配
    ORIGIN   CORS 允许的来源，默认 *
"""
import json, os, re, sqlite3, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

PORT = int(os.environ.get("PORT", "8788"))
DB = os.environ.get("DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "notes.db"))
API_KEY = os.environ.get("API_KEY", "")
ORIGIN = os.environ.get("ORIGIN", "*")
MAX_BODY = 40      # 单条留言字数上限
MAX_NAME = 12      # 署名长度上限
MAX_NOTES = 5000   # 超过就丢最旧的
POST_PER_MIN = 30  # 每个 IP 每分钟写上限

_hits = {}


def db():
    c = sqlite3.connect(DB, timeout=5)
    c.execute("""create table if not exists notes(
        id text primary key, name text, body text not null,
        x real not null, z real not null, ts integer,
        created_at text not null)""")
    c.execute("create index if not exists idx_notes_created on notes(created_at desc)")
    return c


def rate_ok(ip):
    now = time.time()
    q = [t for t in _hits.get(ip, []) if now - t < 60]
    if len(q) >= POST_PER_MIN:
        _hits[ip] = q
        return False
    q.append(now)
    _hits[ip] = q
    return True


def clip(s, n):
    s = "" if s is None else str(s)
    s = re.sub(r"[\r\n\t]+", " ", s).strip()
    return s[:n]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "CampusNotes/1.0"

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    # ---------- 基础 ----------
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET,POST,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "apikey,authorization,content-type,prefer,x-client-info")
        self.send_header("Access-Control-Expose-Headers", "content-range,content-type")
        self.send_header("Access-Control-Max-Age", "86400")

    def out(self, code, obj=None, raw=None):
        data = raw if raw is not None else (b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode())
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def authed(self):
        if not API_KEY:
            return True
        k = self.headers.get("apikey") or ""
        if not k:
            a = self.headers.get("Authorization") or ""
            if a.lower().startswith("bearer "):
                k = a[7:].strip()
        return k == API_KEY

    def ip(self):
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

    def hit(self):
        if not self.authed():
            self.out(401, {"message": "bad api key"})
            return False
        return True

    # ---------- 路由 ----------
    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/health":
            c = db()
            n = c.execute("select count(*) from notes").fetchone()[0]
            c.close()
            return self.out(200, {"ok": True, "notes": n})
        if u.path.rstrip("/") != "/rest/v1/notes":
            return self.out(404, {"message": "not found"})
        if not self.hit():
            return
        limit = 200
        if "limit" in q:
            try:
                limit = max(1, min(1000, int(q["limit"][0])))
            except Exception:
                pass
        order = "desc"
        if "order" in q and q["order"][0].endswith(".asc"):
            order = "asc"
        c = db()
        rows = c.execute(
            "select id,name,body,x,z,ts from notes order by created_at %s limit ?" % order,
            (limit,)).fetchall()
        c.close()
        return self.out(200, [{"id": r[0], "name": r[1], "body": r[2], "x": r[3], "z": r[4], "ts": r[5]}
                              for r in rows])

    def do_POST(self):
        u = urlparse(self.path)
        if u.path.rstrip("/") != "/rest/v1/notes":
            return self.out(404, {"message": "not found"})
        if not self.hit():
            return
        if not rate_ok(self.ip()):
            return self.out(429, {"message": "too many notes, slow down"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 64 * 1024:
                raise ValueError("bad length")
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return self.out(400, {"message": "bad json"})
        items = payload if isinstance(payload, list) else [payload]
        ok, dup, bad = 0, 0, 0
        c = db()
        for it in items:
            if not isinstance(it, dict):
                bad += 1
                continue
            nid = clip(it.get("id"), 40)
            body = clip(it.get("body"), MAX_BODY)
            if not nid or not body:
                bad += 1
                continue
            try:
                x = float(it.get("x") or 0)
                z = float(it.get("z") or 0)
                ts = int(it.get("ts") or int(time.time() * 1000))
            except Exception:
                bad += 1
                continue
            try:
                c.execute("insert into notes(id,name,body,x,z,ts,created_at) values(?,?,?,?,?,?,?)",
                          (nid, clip(it.get("name"), MAX_NAME), body, x, z, ts,
                           time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + ".%06dZ" % (int(time.time() * 1e6) % 1000000)))
                ok += 1
            except sqlite3.IntegrityError:
                dup += 1
        # 超量裁剪
        c.execute("delete from notes where id not in (select id from notes order by created_at desc limit ?)",
                  (MAX_NOTES,))
        c.commit()
        c.close()
        if ok == 0 and dup and bad == 0:
            return self.out(409, {"message": "duplicate id"})
        if ok == 0 and bad:
            return self.out(400, {"message": "nothing valid"})
        return self.out(201, {"ok": ok, "dup": dup, "bad": bad})

    def do_DELETE(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path.rstrip("/") != "/rest/v1/notes":
            return self.out(404, {"message": "not found"})
        if not self.hit():
            return
        cond = (q.get("id") or [""])[0]
        c = db()
        if cond.startswith("eq."):
            cur = c.execute("delete from notes where id=?", (unquote(cond[3:]),))
        else:
            cur = c.execute("delete from notes where 1=0")  # 没给条件不误删
        c.commit()
        n = cur.rowcount
        c.close()
        return self.out(200, {"deleted": n})


if __name__ == "__main__":
    c = db()
    n = c.execute("select count(*) from notes").fetchone()[0]
    c.close()
    print("campus notes api on :%d  db=%s  key=%s  notes=%d" % (PORT, DB, "on" if API_KEY else "off", n))
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
