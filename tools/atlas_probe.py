import json, os, urllib.request, urllib.error
KEY = os.environ.get("WLT_API_KEY", "")
os.makedirs("outputs/atlas-schema", exist_ok=True)
for name, url in [("openapi_v2", "https://api.atlas.worldlabs.ai/api/v2/openapi.json"), ("openapi_root", "https://api.atlas.worldlabs.ai/openapi.json"),
                  ("docs_json", "https://api.atlas.worldlabs.ai/api/v2/docs"), ("tasks", "https://api.atlas.worldlabs.ai/api/v2/tasks")]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"WLT-Api-Key": KEY}), timeout=60)
        body = r.read(); open(f"outputs/atlas-schema/{name}.json", "wb").write(body); print(name, r.status, len(body))
    except urllib.error.HTTPError as e:
        open(f"outputs/atlas-schema/{name}.err", "w").write(f"{e.code} {e.read().decode()[:800]}")
    except Exception as e:
        open(f"outputs/atlas-schema/{name}.err", "w").write(repr(e))
