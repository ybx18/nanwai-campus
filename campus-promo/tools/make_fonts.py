"""把 Noto Sans SC 各字重落到本地 assets/fonts，渲染时不依赖网络、也不依赖系统字体。
数据源：fontsource 的中文简体整包（每个字重约 1.1MB，本地渲染很稳）。
用法: python tools/make_fonts.py
"""
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "fonts")
WEIGHTS = [400, 500, 600, 700]
BASE = "https://cdn.jsdelivr.net/npm/@fontsource/noto-sans-sc@5.0.18/files/noto-sans-sc-chinese-simplified-%d-normal.woff2"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0 Safari/537.36"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main():
    os.makedirs(OUT, exist_ok=True)
    for w in WEIGHTS:
        name = "noto-sans-sc-%d.woff2" % w
        path = os.path.join(OUT, name)
        if os.path.exists(path) and os.path.getsize(path) > 500000:
            print("exists", name, os.path.getsize(path))
            continue
        data = fetch(BASE % w)
        open(path, "wb").write(data)
        print("saved", name, len(data))

    lines = [
        "@font-face{font-family:'Noto Sans SC';font-style:normal;font-weight:%d;"
        "font-display:block;src:url('./assets/fonts/noto-sans-sc-%d.woff2') format('woff2');}" % (w, w)
        for w in WEIGHTS
    ]
    open(os.path.join(OUT, "faces.css"), "w", encoding="utf-8").write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
