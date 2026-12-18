"""Post a finished video file as it is (no render, no voice, no music): lane "upload".

SCRIPT_FILE points to a JSON: {"video": "uploads/x.mp4", "title": "...", "description": "...",
"hashtags": ["..."]}. PLATFORMS overrides the platforms (default youtube,instagram).
"""
import json
import os
import sys

from . import publish


def main():
    meta_path = os.environ.get("SCRIPT_FILE", "")
    if not meta_path:
        sys.exit("upload lane needs a script file (the JSON describing the video)")
    meta = json.load(open(meta_path))
    if "video" not in meta:  # status-only file
        for rid in meta.get("check_status", []):
            publish.print_status(rid)
        return
    platforms = [p.strip() for p in (os.environ.get("PLATFORMS") or "youtube,instagram").split(",") if p.strip()]
    if "--no-post" in sys.argv:
        print(f"Test only: would post {meta['video']} to {', '.join(platforms)}")
        return
    for rid in meta.get("check_status", []):
        publish.print_status(rid)
    res = publish.uploadpost(meta["video"], meta, platforms, ai_disclosure=meta.get("ai_disclosure", True))
    print(f"posted to {', '.join(platforms)}: {res.get('request_id') or res.get('post_id') or res}")
    hist = "state/uploads.json"
    os.makedirs("state", exist_ok=True)
    log = json.load(open(hist)) if os.path.exists(hist) else []
    log.append({"file": meta["video"], "title": meta["title"], "platforms": platforms,
                "request_id": res.get("request_id")})
    json.dump(log, open(hist, "w"), indent=2)


if __name__ == "__main__":
    main()
