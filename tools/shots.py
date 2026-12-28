#!/usr/bin/env python3
"""로컬 site/ 를 띄우고 화면을 찍는다: python3 tools/shots.py [path] [width] [name]"""
import os, sys, threading, functools, http.server, socketserver
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
OUT = ROOT / "media" / "screens"

def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 8137), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd

def main():
    serve()
    path = sys.argv[1] if len(sys.argv) > 1 else "/"
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 1440
    name = sys.argv[3] if len(sys.argv) > 3 else "home"
    height = 900 if width > 500 else 844
    with sync_playwright() as p:
        env = dict(os.environ)
        env["LD_LIBRARY_PATH"] = "/workspace/.local/chromium-libs"
        env["FONTCONFIG_FILE"] = "/workspace/.config/fontconfig/fonts.conf"
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"], env=env)
        pg = b.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        msgs = []
        pg.on("console", lambda m: msgs.append((m.type, m.text)))
        pg.on("pageerror", lambda e: msgs.append(("pageerror", str(e))))
        pg.goto("http://127.0.0.1:8137" + path, wait_until="networkidle", timeout=30000)
        pg.wait_for_timeout(1200)
        full = "--vp" not in sys.argv
        extra = [a for a in sys.argv[4:] if not a.startswith("--")]
        sel = extra[0] if extra else None
        if sel:
            pg.locator(sel).screenshot(path=str(OUT / f"{name}-{width}.png"))
        else:
            pg.screenshot(path=str(OUT / f"{name}-{width}.png"), full_page=full)
        print("saved", OUT / f"{name}-{width}.png", "console:", msgs)
        b.close()

if __name__ == "__main__":
    main()
