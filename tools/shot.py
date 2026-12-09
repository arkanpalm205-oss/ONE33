import json, subprocess, time, sys, os
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8000"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
os.makedirs("outputs/shots", exist_ok=True); log = {}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--enable-webgl"])
        for flip in ("1", "0"):
            pg = b.new_page(viewport={"width": 1100, "height": 650}); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.goto(f"http://localhost:8000/splat.html?flip={flip}#reception", wait_until="domcontentloaded")
            t0 = time.time()
            while time.time() - t0 < 150 and not pg.evaluate("window.__ready||window.__error"): time.sleep(2)
            log[flip] = {"ready": pg.evaluate("!!window.__ready"), "error": pg.evaluate("window.__error||null"), "console": errs[:8], "secs": round(time.time() - t0)}
            log[flip]["info"] = pg.evaluate("window.__info||null")
            if flip == "0" and log[flip]["info"] and isinstance(log[flip]["info"].get("bbox"), dict):
                bb = log[flip]["info"]["bbox"]; c = [(a + b) / 2 for a, b in zip(bb["min"], bb["max"])]
                for i, yw in enumerate([0, 1.57, 3.14, -1.57]):
                    pg.evaluate(f"window.__at({c[0]},{c[1]},{c[2]},{yw},0)"); time.sleep(4); pg.screenshot(path=f"outputs/shots/center_{i}.jpg", type="jpeg", quality=80)
            for i, (y, pi, d) in enumerate([(0, 0, 0), (0.5, 0, 0), (-0.5, 0, 0), (0, 0, 0.8)]):
                pg.evaluate(f"window.__look&&window.__look({y},{pi},{d})"); time.sleep(4); pg.screenshot(path=f"outputs/shots/flip{flip}_{i}.jpg", type="jpeg", quality=80)
        b.close()
finally:
    srv.kill(); json.dump(log, open("outputs/shots/log.json", "w"), indent=1)
