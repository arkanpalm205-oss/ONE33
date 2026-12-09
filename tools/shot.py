import json, subprocess, time, sys, os, traceback
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8000"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
os.makedirs("outputs/shots", exist_ok=True)
for f in os.listdir("outputs/shots"): os.remove("outputs/shots/" + f)
log = {}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--enable-webgl"])
        for room in ["dining", "bedroom", "kitchen", "terrace", "courtyard", "double-height-living"]:
            try:
                pg = b.new_page(viewport={"width": 1100, "height": 650}); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.goto(f"http://localhost:8000/splat.html#{room}", wait_until="domcontentloaded")
                t0 = time.time()
                while time.time() - t0 < 150 and not pg.evaluate("window.__ready||window.__error"): time.sleep(2)
                time.sleep(5)
                log[room] = {"ready": pg.evaluate("!!window.__ready"), "error": pg.evaluate("window.__error||null"), "console": errs[:4]}
                for name, js in [("a", "window.__look(0,0,0)"), ("b", "window.__look(0.8,0,0)"), ("c", "window.__look(-0.8,0,0)"), ("d", "window.__look(0,0,0.9)")]:
                    pg.evaluate(js); time.sleep(3); pg.screenshot(path=f"outputs/shots/{room}_{name}.jpg", type="jpeg", quality=78)
                pg.close()
            except Exception:
                log.setdefault(room, {})["exception"] = traceback.format_exc()[-900:]
        b.close()
finally:
    srv.kill(); json.dump(log, open("outputs/shots/log.json", "w"), indent=1)
