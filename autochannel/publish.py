"""Upload finished videos to YouTube (Data API v3) and TikTok (Content Posting API)."""
import os

import requests


# ---------------- YouTube ----------------
def youtube_upload(path, title, description, tags, privacy="public", ai_disclosure=True):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description + "\n\n" + " ".join(f"#{t}" for t in tags),
            "tags": tags,
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": bool(ai_disclosure),
        },
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(path, mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return f"https://youtube.com/shorts/{resp['id']}"


# ---------------- TikTok ----------------
TT = "https://open.tiktokapis.com/v2"


def _tiktok_token():
    r = requests.post(f"{TT}/oauth/token/", data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"],
        "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token",
        "refresh_token": os.environ["TIKTOK_REFRESH_TOKEN"],
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=60)
    r.raise_for_status()
    js = r.json()
    if "access_token" not in js:
        raise RuntimeError(f"TikTok token refresh failed: {js}")
    return js["access_token"]


def tiktok_upload(path, caption, privacy="PUBLIC_TO_EVERYONE", ai_disclosure=True):
    token = _tiktok_token()
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}

    info = requests.post(f"{TT}/post/publish/creator_info/query/", headers=h, timeout=60).json()
    options = info.get("data", {}).get("privacy_level_options", [])
    if options and privacy not in options:
        # Apps that TikTok has not audited yet can only post privately (SELF_ONLY).
        privacy = options[0]

    size = os.path.getsize(path)
    init = requests.post(f"{TT}/post/publish/video/init/", headers=h, timeout=60, json={
        "post_info": {
            "title": caption[:2200],
            "privacy_level": privacy,
            "disable_comment": False,
            "disable_duet": False,
            "disable_stitch": False,
            "is_aigc": bool(ai_disclosure),
        },
        "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                        "chunk_size": size, "total_chunk_count": 1},
    }).json()
    if init.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok init failed: {init['error']}")
    data = init["data"]
    with open(path, "rb") as f:
        up = requests.put(data["upload_url"], data=f, timeout=600, headers={
            "Content-Type": "video/mp4",
            "Content-Length": str(size),
            "Content-Range": f"bytes 0-{size - 1}/{size}",
        })
    up.raise_for_status()
    return f"tiktok publish_id={data['publish_id']} privacy={privacy}"


# ---------------- Upload-Post (already-approved posting service) ----------------
def uploadpost(path, script, platforms, ai_disclosure=True, youtube_privacy="public",
               tiktok_privacy="PUBLIC_TO_EVERYONE"):
    """One call posts to YouTube Shorts, TikTok and Instagram Reels. Returns the JSON response."""
    tags = [t.lstrip("#") for t in script["hashtags"]]
    # Instagram/TikTok show "title" as the caption: use the full caption (owner wants the fun,
    # location caption ending "Follow for more." there too), YouTube gets its own short title.
    caption = (script.get("description") or script["title"]).strip() + "\n\n" + " ".join(f"#{t}" for t in tags)
    data = [("user", os.environ["UPLOADPOST_USER"]), ("title", caption[:2200]),
            ("youtube_title", script["title"][:100]),
            ("description", script["description"] + "\n\n" + " ".join(f"#{t}" for t in tags)),
            ("privacyStatus", youtube_privacy), ("privacy_level", tiktok_privacy),
            ("containsSyntheticMedia", str(bool(ai_disclosure)).lower()),
            ("is_aigc", str(bool(ai_disclosure)).lower()),
            ("media_type", "REELS"), ("async_upload", "true")]
    data += [("platform[]", p) for p in platforms]
    data += [("tags[]", t) for t in tags]
    with open(path, "rb") as f:
        r = requests.post("https://api.upload-post.com/api/upload", timeout=900,
                          headers={"Authorization": f"Apikey {os.environ['UPLOADPOST_API_KEY']}",
                                   "Idempotency-Key": os.path.basename(os.path.dirname(path)) + "-" + os.path.basename(path)},
                          data=data, files={"video": ("video.mp4", f, "video/mp4")})
    js = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text}
    if not r.ok or js.get("success") is False:
        raise RuntimeError(f"Upload-Post failed ({r.status_code}): {js}")
    return js


def print_status(request_id):
    """Print Upload-Post's per-platform result for an earlier async upload."""
    r = requests.get("https://api.upload-post.com/api/uploadposts/status",
                     params={"request_id": request_id}, timeout=60,
                     headers={"Authorization": f"Apikey {os.environ['UPLOADPOST_API_KEY']}"})
    print(f"STATUS {request_id}: {r.status_code} {r.text[:3000]}")
