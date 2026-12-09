"""Build a splat for each room with Atlas: pose the photo(s) -> generate extra views -> splats.
Reads run/atlas_request.json ({"rooms":[...]}), photos from inputs/<room>/, writes outputs/<room>/."""
import base64, json, math, os, sys, time, traceback, uuid, urllib.request, urllib.error
BASE = "https://api.atlas.worldlabs.ai/api/v2"
KEY = os.environ["WLT_API_KEY"]

def http(method, path, body=None, extra=None, absolute=False):
    h = {"WLT-Api-Key": KEY, "Content-Type": "application/json"}; h.update(extra or {})
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(path if absolute else BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {e.read().decode()[:2500]}")

def task(name, body, out, tag, wait_min=45):
    op = http("POST", f"/tasks:{name}", body, {"Idempotency-Key": str(uuid.uuid4())})
    oid = op["id"]; t0 = time.time(); time.sleep(3)
    while True:
        try: op = http("GET", f"/operations/{oid}")
        except RuntimeError as e:
            if "404" in str(e) and time.time() - t0 < 60: time.sleep(5); continue
            raise
        if op.get("done"): break
        if time.time() - t0 > wait_min * 60: raise RuntimeError(f"{name} timed out ({oid})")
        time.sleep(10)
    json.dump(op, open(f"{out}/step_{tag}.json", "w"), indent=1)
    if op.get("error"): raise RuntimeError(f"{name} failed: {json.dumps(op['error'])[:1500]}")
    return op["response"], op

def upload(path):
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    mime = "image/png" if path.lower().endswith(".png") else "image/jpeg"
    a = http("POST", "/assets", {"asset": {"displayName": os.path.basename(path)[:200], "type": "image", "base64": f"data:{mime};base64,{b64}"}})
    return (a.get("asset") or a)["id"]

def qmul(a, b):  # xyzw
    x1, y1, z1, w1 = a; x2, y2, z2, w2 = b
    return [w1*x2 + x1*w2 + y1*z2 - z1*y2, w1*y2 - x1*z2 + y1*w2 + z1*x2, w1*z2 + x1*y2 - y1*x2 + z1*w2, w1*w2 - x1*x2 - y1*y2 - z1*z2]
def rot(q, v):
    x, y, z, w = q; vx, vy, vz = v
    t = [2*(y*vz - z*vy), 2*(z*vx - x*vz), 2*(x*vy - y*vx)]
    return [vx + w*t[0] + y*t[2] - z*t[1], vy + w*t[1] + z*t[0] - x*t[2], vz + w*t[2] + x*t[1] - y*t[0]]
def target(cam, yaw_deg, dx):
    q0 = cam["extrinsics"]["quaternion"]; p0 = cam["extrinsics"]["position"]
    h = math.radians(yaw_deg) / 2; q = qmul([0, math.sin(h), 0, math.cos(h)], q0)
    d = rot(q0, [dx, 0, 0])
    return {"extrinsics": {"position": [p0[i] + d[i] for i in range(3)], "quaternion": q, "coordinateSystem": cam["extrinsics"].get("coordinateSystem", "rub")}, "intrinsics": cam["intrinsics"]}

def download(url, dest):
    with urllib.request.urlopen(url, timeout=600) as r, open(dest, "wb") as f:
        while True:
            c = r.read(1 << 20)
            if not c: break
            f.write(c)
    return os.path.getsize(dest)

def make(room):
    src, out = f"inputs/{room}", f"outputs/{room}"; os.makedirs(out + "/views", exist_ok=True)
    cfg = json.load(open(f"{src}/prompt.json")) if os.path.exists(f"{src}/prompt.json") else {}
    files = sorted(f for f in os.listdir(src) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    ids = [upload(f"{src}/{f}") for f in files]
    pose, _ = task("images2PosedRGBD", {"frames": [{"imageAsset": {"assetId": i}} for i in ids], "targetResolution": [1280, 720], "canonicalizeToFirstFrame": True}, out, "1_pose")
    posed = pose["frames"]
    frames = [{"imageAsset": f["imageAsset"], "camera": f["camera"], "depth": f["depth"]} for f in posed]
    if len(posed) == 1:  # invent extra views around the single photo
        offs = cfg.get("views") or [[20, -0.25], [-20, 0.25], [40, -0.5], [-40, 0.5]]
        cams = [target(posed[0]["camera"], y, dx) for y, dx in offs]
        gen_body = {"contextFrames": frames, "targetCameras": cams, "returnDepth": True, "enhancePrompt": True}
        if cfg.get("text"): gen_body["prompt"] = cfg["text"]
        gen, _ = task("atlasGenerate", gen_body, out, "2_generate")
        for g in gen["frames"]:
            frames.append({"imageAsset": g["imageAsset"], "camera": g["camera"], "depth": g["depth"]})
        for i, g in enumerate(gen["frames"]):
            u = (g["imageAsset"] or {}).get("url")
            if u: download(u, f"{out}/views/view{i+1}.jpg")
    counts = cfg.get("splatCounts") or [500000]
    spl, op = task("posedImages2Splats", {"posedFrames": frames, "targetSplatCounts": counts, "refine": cfg.get("refine", True)}, out, "3_splats", wait_min=75)
    got = {}
    for k, v in (spl.get("refinedSplats") or {}).items():
        if v.get("url"): got[f"splat_{k}.spz"] = download(v["url"], f"{out}/splat_{k}.spz")
    if spl.get("draftSplat") and spl["draftSplat"].get("url"): got["draft.spz"] = download(spl["draftSplat"]["url"], f"{out}/draft.spz")
    open(f"{out}/status.txt", "w").write("ok\n" + json.dumps({"files": got, "cost": op.get("cost")}, indent=1))
    print(room, "done", got)

for room in json.load(open("run/atlas_request.json"))["rooms"]:
    try: make(room)
    except Exception:
        os.makedirs(f"outputs/{room}", exist_ok=True)
        open(f"outputs/{room}/status.txt", "w").write("error\n" + traceback.format_exc()[-3500:]); print(room, "FAILED")
