import json, subprocess, time, sys, os, traceback
from playwright.sync_api import sync_playwright
srv = subprocess.Popen([sys.executable, "-m", "http.server", "8000"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
os.makedirs("outputs/shots", exist_ok=True)
for f in os.listdir("outputs/shots"): os.remove("outputs/shots/" + f)
log = {}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--enable-webgl"])
        for flip in ("0", "1"):
            try:
                pg = b.new_page(viewport={"width": 1100, "height": 650}); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.goto(f"http://localhost:8000/splat.html?flip={flip}#reception", wait_until="domcontentloaded")
                t0 = time.time()
                while time.time() - t0 < 150 and not pg.evaluate("window.__ready||window.__error"): time.sleep(2)
                time.sleep(6)
                info = pg.evaluate("window.__info||null")
                log[flip] = {"ready": pg.evaluate("!!window.__ready"), "msg_present": pg.evaluate("!!document.getElementById('msg')"), "info": info, "console": errs[:8]}
                bb = info["bbox"]; c = [(a + b2) / 2 for a, b2 in zip(bb["min"], bb["max"])]
                shots = [("orig", "window.__look(0,0,0)"), ("orig_l", "window.__look(0.6,0,0)"), ("orig_r", "window.__look(-0.6,0,0)")]
                shots += [(f"c{i}", f"window.__at({c[0]},{c[1]},{c[2]},{yw},0)") for i, yw in enumerate([0, 1.57, 3.14, -1.57])]
                shots += [(f"o{i}", f"window.__at(0,0,0,{yw},0)") for i, yw in enumerate([0, 1.57, 3.14, -1.57])]
                for name, js in shots:
                    pg.evaluate(js); time.sleep(3); pg.screenshot(path=f"outputs/shots/f{flip}_{name}.jpg", type="jpeg", quality=80)
            except Exception:
                log.setdefault(flip, {})["exception"] = traceback.format_exc()[-1500:]
        b.close()
finally:
    srv.kill(); json.dump(log, open("outputs/shots/log.json", "w"), indent=1)
