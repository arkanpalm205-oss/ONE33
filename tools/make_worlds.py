"""Send room photos from inputs/<room>/ to the World Labs API and save the 3D results in outputs/<room>/.
Uses only the Python standard library. Reads the API key from the WORLDLABS_API_KEY environment variable."""
import json, os, sys, time, mimetypes, urllib.request, urllib.error, traceback

BASE = "https://api.worldlabs.ai/marble/v1"
KEY = os.environ["WORLDLABS_API_KEY"]
MODEL = os.environ.get("MODEL") or "marble-1.1"


def call(method, url, body=None, headers=None, raw=False):
    h = {"WLT-Api-Key": KEY, "Content-Type": "application/json"}
    h.update(headers or {})
    data = body if raw else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            out = r.read()
            return json.loads(out) if out and not raw else out
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url} -> HTTP {e.code}: {e.read().decode()[:1500]}")


def upload(path):
    name = os.path.basename(path)
    ext = name.rsplit(".", 1)[-1].lower()
    mime = mimetypes.guess_type(name)[0] or "image/jpeg"
    info = call("POST", f"{BASE}/media-assets:prepare_upload",
                {"file_name": name[:64], "extension": ext, "kind": "image", "metadata": {}})
    up = info["upload_info"]
    hdr = dict(up.get("required_headers") or {})
    hdr.setdefault("Content-Type", mime)
    req = urllib.request.Request(up["upload_url"], data=open(path, "rb").read(), method=up.get("upload_method", "PUT"), headers=hdr)
    urllib.request.urlopen(req, timeout=300).read()
    return info["media_asset"]["media_asset_id"]


def download(url, dest):
    with urllib.request.urlopen(url, timeout=600) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    return os.path.getsize(dest)


def make(room):
    src, out = f"inputs/{room}", f"outputs/{room}"
    os.makedirs(out, exist_ok=True)
    cfg = {}
    if os.path.exists(f"{src}/prompt.json"):
        cfg = json.load(open(f"{src}/prompt.json"))
    files = sorted(f for f in os.listdir(src) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
    ids = [upload(f"{src}/{f}") for f in files]
    text = cfg.get("text")
    if len(ids) == 1:
        wp = {"type": "image", "image_prompt": {"source": "media_asset", "media_asset_id": ids[0]}}
    else:
        az = cfg.get("azimuths") or [i * 360 // len(ids) for i in range(len(ids))]
        wp = {"type": "multi-image", "multi_image_prompt": [
            {"azimuth": a, "content": {"source": "media_asset", "media_asset_id": i}} for a, i in zip(az, ids)]}
    if text:
        wp["text_prompt"] = text
    if "is_pano" in cfg and len(ids) == 1:
        wp["is_pano"] = cfg["is_pano"]
    op = call("POST", f"{BASE}/worlds:generate", {"display_name": room[:64], "model": cfg.get("model", MODEL),
                                                   "permission": {"public": False}, "world_prompt": wp})
    opid = op["operation_id"]
    t0 = time.time()
    while True:
        op = call("GET", f"{BASE}/operations/{opid}")
        if op.get("done"):
            break
        if time.time() - t0 > 40 * 60:
            raise RuntimeError("timed out waiting for the world")
        time.sleep(15)
    if op.get("error"):
        raise RuntimeError(f"generation failed: {json.dumps(op['error'])}")
    world = op["response"]
    json.dump({"operation": {k: op.get(k) for k in ("operation_id", "cost", "metadata")}, "world": world},
              open(f"{out}/world.json", "w"), indent=1)
    assets = world.get("assets", {})
    got = {}
    spz = (assets.get("splats") or {}).get("spz_urls") or {}
    for k, u in spz.items():
        if any(s in k for s in ("100k", "500k")):  # keep the small versions only
            got[f"splat_{k}.spz"] = download(u, f"{out}/splat_{k}.spz")
    for label, u in (("pano.jpg", (assets.get("imagery") or {}).get("pano_url")),
                     ("thumb.jpg", assets.get("thumbnail_url"))):
        if u:
            got[label] = download(u, f"{out}/{label}")
    open(f"{out}/status.txt", "w").write("ok\n" + json.dumps({"spz_keys": list(spz), "files": got, "credits": (op.get('cost') or {}).get('total_credits')}, indent=1))
    print(room, "done", got)


req = json.load(open("run/request.json"))
rooms = req.get("rooms") or sorted(os.listdir("inputs"))
MODEL = req.get("model") or MODEL
for room in rooms:
    try:
        make(room)
    except Exception:
        os.makedirs(f"outputs/{room}", exist_ok=True)
        open(f"outputs/{room}/status.txt", "w").write("error\n" + traceback.format_exc()[-3000:])
        print(room, "FAILED")
