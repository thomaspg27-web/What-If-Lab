"""Print Upload-Post status for request ids (args). Shows platform results only, never the key."""
import json, os, sys, requests
for rid in sys.argv[1:]:
    r = requests.get("https://api.upload-post.com/api/uploadposts/status", params={"request_id": rid},
                     headers={"Authorization": f"Apikey {os.environ['UPLOADPOST_API_KEY']}"}, timeout=60)
    try: d = r.json()
    except Exception: d = {"raw": r.text[:300]}
    print(f"== {rid} HTTP {r.status_code} status={d.get('status')} msg={d.get('message')}")
    for x in d.get("results") or []:
        print("  ", json.dumps({k: x.get(k) for k in ("platform","success","message","error_code","post_url","platform_post_id","skipped","skip_reason")}))
