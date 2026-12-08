"""First Atlas API request (images2PosedRGBD on the sample photo from the quickstart). Writes a full log to outputs/atlas-test/."""
import json, os, time, uuid, urllib.request, urllib.error
BASE = "https://api.atlas.worldlabs.ai/api/v2"
KEY = os.environ.get("WLT_API_KEY", "")
os.makedirs("outputs/atlas-test", exist_ok=True)
log = {"key_length": len(KEY), "steps": []}
def save(): json.dump(log, open("outputs/atlas-test/log.json", "w"), indent=1)
def http(method, path, body=None, extra=None):
    h = {"WLT-Api-Key": KEY, "Content-Type": "application/json"}; h.update(extra or {})
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except Exception as e: return -1, repr(e)
url = "https://images.pexels.com/photos/31252468/pexels-photo-31252468.jpeg?auto=compress&cs=tinysrgb&w=1280"
s, t = http("GET", "/health"); log["steps"].append({"health": [s, t[:300]]}); save()
cands = [
  {"frames": [{"imageAsset": {"url": url}}], "targetResolution": [1280, 720]},
  {"frames": [{"imageAsset": url}], "targetResolution": [1280, 720]},
  {"frames": [{"imageAsset": {"uri": url}}], "targetResolution": [1280, 720]},
  {"frames": [{"imageAsset": {"source": "uri", "uri": url}}], "targetResolution": [1280, 720]},
  {"frames": [{"imageAsset": {"type": "url", "url": url}}], "targetResolution": [1280, 720]},
]
op = None
for body in cands:
    s, t = http("POST", "/tasks:images2PosedRGBD", body, {"Idempotency-Key": str(uuid.uuid4())})
    log["steps"].append({"submit": {"body": body, "status": s, "response": t[:1500]}}); save()
    if s in (200, 201, 202):
        op = json.loads(t); break
    if s in (401, 403): break
if op:
    oid = op.get("operationId") or op.get("operation_id") or op.get("id") or (op.get("operation") or {}).get("id")
    log["operation_id"] = oid
    for i in range(60):
        time.sleep(10)
        s, t = http("GET", f"/operations/{oid}")
        log["last_poll"] = [s, t[:4000]]; save()
        if s == 200 and json.loads(t).get("done"): break
    save()
