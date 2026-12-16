"""Thin client for the xAI (Grok) API: chat, images, video and text to speech."""
import base64
import os
import time

import requests

API = "https://api.x.ai/v1"


def _headers():
    key = os.environ.get("XAI_API_KEY")
    if not key:
        raise RuntimeError("XAI_API_KEY is not set")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def chat(model, system, user, temperature=1.0):
    r = requests.post(
        f"{API}/chat/completions",
        headers=_headers(),
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
        },
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def image(model, prompt, path, aspect_ratio="9:16"):
    r = requests.post(
        f"{API}/images/generations",
        headers=_headers(),
        json={"model": model, "prompt": prompt, "n": 1,
              "aspect_ratio": aspect_ratio, "response_format": "b64_json"},
        timeout=300,
    )
    r.raise_for_status()
    item = r.json()["data"][0]
    if item.get("b64_json"):
        data = base64.b64decode(item["b64_json"])
    else:
        data = requests.get(item["url"], timeout=120).content
    with open(path, "wb") as f:
        f.write(data)
    return path


def video(model, prompt, path, image_path=None, duration=6, resolution="720p",
          aspect_ratio="9:16", poll_every=5, max_wait=900):
    body = {"model": model, "prompt": prompt, "duration": duration,
            "resolution": resolution, "aspect_ratio": aspect_ratio}
    if image_path:
        b64 = base64.b64encode(open(image_path, "rb").read()).decode()
        body["image"] = {"url": f"data:image/png;base64,{b64}"}
    r = requests.post(f"{API}/videos/generations", headers=_headers(), json=body, timeout=120)
    r.raise_for_status()
    request_id = r.json()["request_id"]
    waited = 0
    while waited < max_wait:
        time.sleep(poll_every)
        waited += poll_every
        s = requests.get(f"{API}/videos/{request_id}", headers=_headers(), timeout=60)
        s.raise_for_status()
        js = s.json()
        status = js.get("status")
        if status == "done":
            with open(path, "wb") as f:
                f.write(requests.get(js["video"]["url"], timeout=300).content)
            return path
        if status in ("failed", "expired"):
            raise RuntimeError(f"Grok video {status}: {js}")
    raise TimeoutError("Grok video generation timed out")


def tts(text, path, voice_id="rex", speed=1.0):
    """Returns word timings [(word, start, end), ...] for captions."""
    r = requests.post(
        f"{API}/tts",
        headers=_headers(),
        json={"text": text, "voice_id": voice_id, "language": "en", "speed": speed,
              "with_timestamps": True,
              "output_format": {"codec": "mp3", "sample_rate": 44100, "bit_rate": 192000}},
        timeout=300,
    )
    r.raise_for_status()
    js = r.json()
    with open(path, "wb") as f:
        f.write(base64.b64decode(js["audio"]))
    ts = js.get("audio_timestamps") or {}
    return chars_to_words(ts.get("graph_chars", []), ts.get("graph_times", []))


def chars_to_words(chars, times):
    """Group per-character timestamps into words. times may be [start,end] pairs or starts."""
    words, cur, start, end = [], "", None, None
    for ch, t in zip(chars, times):
        t0, t1 = (t[0], t[1]) if isinstance(t, (list, tuple)) else (t, t)
        if ch.isspace():
            if cur:
                words.append((cur, start, end))
            cur, start = "", None
            continue
        if start is None:
            start = t0
        cur += ch
        end = t1
    if cur:
        words.append((cur, start, end))
    return words


def image_edit(model, prompt, ref_path, path):
    """Generate a new image that keeps the character from ref_path (character consistency)."""
    b64 = base64.b64encode(open(ref_path, "rb").read()).decode()
    r = requests.post(
        f"{API}/images/edits",
        headers=_headers(),
        json={"model": model, "prompt": prompt, "response_format": "b64_json",
              "image": {"url": f"data:image/png;base64,{b64}", "type": "image_url"}},
        timeout=300,
    )
    r.raise_for_status()
    item = r.json()["data"][0]
    data = base64.b64decode(item["b64_json"]) if item.get("b64_json") else \
        requests.get(item["url"], timeout=120).content
    with open(path, "wb") as f:
        f.write(data)
    return path
