"""Post straight to Instagram with Meta's own free Graph API (no Upload-Post).

Needs three GitHub secrets, made once with tools/instagram_auth.py:
  IG_USER_ID       the Instagram professional account id
  IG_PAGE_ID       the Facebook Page linked to that account
  IG_ACCESS_TOKEN  the Page access token (does not expire)

Reels are uploaded from the file on disk (resumable upload). Carousel photos must be at a public
link when Instagram fetches them, so each slide is first added to the Facebook Page as an
UNPUBLISHED photo (nobody sees it), its link is handed to Instagram, and the Page photo is deleted
once the carousel is live.

Limits: 100 API posts a day, and the API takes at most 10 slides per carousel.
"""
import os
import time

import requests

VERSION = os.environ.get("META_GRAPH_VERSION", "v25.0")
GRAPH = f"https://graph.facebook.com/{VERSION}"
RUPLOAD = f"https://rupload.facebook.com/ig-api-upload/{VERSION}"
MAX_SLIDES = 10


def _env():
    try:
        return os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    except KeyError as e:
        raise RuntimeError(f"Instagram secret {e.args[0]} is missing (run tools/instagram_auth.py)") from None


def _check(r, what):
    try:
        js = r.json()
    except ValueError:
        js = {"text": r.text[:500]}
    if not r.ok or "error" in js:
        raise RuntimeError(f"Instagram {what} failed ({r.status_code}): {js.get('error', js)}")
    return js


def _wait(container, token, what, minutes=10):
    """Instagram processes a container before it can be published."""
    end = time.time() + minutes * 60
    while True:
        js = _check(requests.get(f"{GRAPH}/{container}", timeout=60,
                                 params={"fields": "status_code,status", "access_token": token}), f"{what} status")
        code = js.get("status_code")
        if code in ("FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process the {what}: {js.get('status', code)}")
        if time.time() > end:
            raise RuntimeError(f"Instagram still processing the {what} after {minutes} min")
        time.sleep(10)


def _publish(container, ig, token):
    js = _check(requests.post(f"{GRAPH}/{ig}/media_publish", timeout=120,
                              data={"creation_id": container, "access_token": token}), "publish")
    media = js["id"]
    try:
        link = requests.get(f"{GRAPH}/{media}", timeout=60,
                            params={"fields": "permalink", "access_token": token}).json().get("permalink")
    except Exception:
        link = None
    return link or f"instagram media {media}"


def reel(path, caption, share_to_feed=True):
    """Upload a video file as a Reel. Returns the post link."""
    ig, token = _env()
    js = _check(requests.post(f"{GRAPH}/{ig}/media", timeout=120, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200],
        "share_to_feed": "true" if share_to_feed else "false", "access_token": token}), "reel container")
    container = js["id"]
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        _check(requests.post(f"{RUPLOAD}/{container}", data=f, timeout=900, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}), "video upload")
    _wait(container, token, "reel")
    return _publish(container, ig, token)


def _host_on_page(path, token):
    """Add the slide to the Facebook Page as an unpublished photo; return (photo id, public link)."""
    page = os.environ.get("IG_PAGE_ID")
    if not page:
        raise RuntimeError("Instagram secret IG_PAGE_ID is missing (run tools/instagram_auth.py)")
    with open(path, "rb") as f:
        js = _check(requests.post(f"{GRAPH}/{page}/photos", timeout=300,
                                  data={"published": "false", "access_token": token},
                                  files={"source": (os.path.basename(path), f, "image/jpeg")}), "slide upload")
    pid = js["id"]
    imgs = _check(requests.get(f"{GRAPH}/{pid}", timeout=60,
                               params={"fields": "images", "access_token": token}), "slide link").get("images", [])
    if not imgs:
        raise RuntimeError("Facebook gave no link for the uploaded slide")
    best = max(imgs, key=lambda i: i.get("width", 0))
    return pid, best["source"]


def carousel(files, caption):
    """Post up to 10 JPEG slides as one carousel. Returns the post link."""
    ig, token = _env()
    if len(files) > MAX_SLIDES:
        raise RuntimeError(f"Instagram's API takes at most {MAX_SLIDES} slides, got {len(files)}")
    hosted, children = [], []
    try:
        for path in files:
            pid, url = _host_on_page(path, token)
            hosted.append(pid)
            js = _check(requests.post(f"{GRAPH}/{ig}/media", timeout=120, data={
                "image_url": url, "is_carousel_item": "true", "access_token": token}), "slide container")
            children.append(js["id"])
        for c in children:
            _wait(c, token, "slide", minutes=5)
        js = _check(requests.post(f"{GRAPH}/{ig}/media", timeout=120, data={
            "media_type": "CAROUSEL", "children": ",".join(children), "caption": caption[:2200],
            "access_token": token}), "carousel container")
        _wait(js["id"], token, "carousel")
        return _publish(js["id"], ig, token)
    finally:
        for pid in hosted:  # tidy the Page: the slides only had to exist until Instagram copied them
            try:
                requests.delete(f"{GRAPH}/{pid}", params={"access_token": token}, timeout=60)
            except Exception:
                pass


def video_caption(script, follow_line=""):
    """Title, the description, up to 5 hashtags (Instagram's cap), and the follow line last."""
    desc = script.get("description", "")
    if follow_line:
        desc = desc.replace(follow_line, "").rstrip()
    tags = [t.lstrip("#") for t in script.get("hashtags", []) if t.lstrip("#").lower() != "shorts"][:5]
    parts = [script["title"], desc.strip(), " ".join("#" + t for t in tags), follow_line]
    return "\n\n".join(p for p in parts if p)
