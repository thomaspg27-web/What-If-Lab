"""Read-only: what Upload-Post still has scheduled, and the state of recent Gerald uploads. Posts nothing."""
import json
import os

import requests

API = "https://api.upload-post.com/api/uploadposts"
H = {"Authorization": f"Apikey {os.environ['UPLOADPOST_API_KEY']}"}


def get(path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers=H, timeout=60)
    return r.status_code, r.text[:1500]


print("SCHEDULED", *get("schedule"))
for e in json.load(open("state/gerald-posted.json")):
    links = e.get("links", {})
    if len(links) == 3 and all(u.startswith("http") for u in links.values()):
        continue
    for rid in e["requests"]:
        print("UPLOAD", e["skit"], rid, *get("status", request_id=rid))
