"""Voice A/B test: print what ElevenLabs knows about the voice, then render the same lines
with several models and settings so the owner can pick the one that sounds right.

  python tools/voice_test.py            # writes out/voice-test/*.mp3
"""
import json
import os
import sys

import requests
import yaml

cfg = yaml.safe_load(open("config.yaml"))
vid = cfg["video"]["elevenlabs_voice_id"]
key = os.environ["ELEVENLABS_API_KEY"]
H = {"xi-api-key": key}
os.makedirs("out/voice-test", exist_ok=True)

info = requests.get(f"https://api.elevenlabs.io/v1/voices/{vid}", headers=H, timeout=30).json()
show = {k: info.get(k) for k in ("name", "category", "settings", "high_quality_base_model_ids",
                                  "fine_tuning", "labels", "verified_languages", "is_owner")}
if isinstance(show.get("fine_tuning"), dict):
    show["fine_tuning"] = {k: show["fine_tuning"].get(k) for k in ("is_allowed_to_fine_tune", "state")}
print("VOICE INFO", json.dumps(show, indent=1, default=str)[:3000])
sub = requests.get("https://api.elevenlabs.io/v1/user/subscription", headers=H, timeout=30)
if sub.ok:
    s = sub.json()
    print("PLAN", s.get("tier"), "chars used", s.get("character_count"), "of", s.get("character_limit"))

text = ("But the strangest thing in Gabon is underground. In 1972, scientists testing uranium from a mine "
        "at Oklo found something impossible. Some of its nuclear fuel was already used up, as if it had been "
        "through a reactor. And it had. About two billion years ago.")
tests = {
    "1-eleven-v4 (what the website preview uses)": ("eleven_v4", {}),
    "2-eleven-v4-hq": ("eleven_v4_hq", {}),
    "3-multilingual-v2 (what the test videos used)": ("eleven_multilingual_v2", {}),
    "4-multilingual-v2-more-expressive": ("eleven_multilingual_v2", {"stability": 0.35, "similarity_boost": 0.85, "style": 0.3, "use_speaker_boost": True}),
    "5-turbo-v2-5": ("eleven_turbo_v2_5", {}),
    "6-flash-v2-5": ("eleven_flash_v2_5", {}),
}
for name, (model, vs) in tests.items():
    body = {"text": text, "model_id": model}
    if vs:
        body["voice_settings"] = vs
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", headers=H, json=body,
                      params={"output_format": "mp3_44100_128"}, timeout=300)
    if r.ok:
        open(f"out/voice-test/{name.split(' ')[0]}.mp3", "wb").write(r.content)
        print("OK", name, len(r.content), "bytes")
    else:
        print("FAILED", name, r.status_code, r.text[:200])
    # does this model support word timings (needed for captions)?
    t = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps", headers=H,
                      json={"text": "Testing timings.", "model_id": model}, timeout=120)
    print("   timestamps:", "yes" if t.ok and (t.json().get("alignment") or {}).get("characters") else f"no ({t.status_code})")
# run 2
