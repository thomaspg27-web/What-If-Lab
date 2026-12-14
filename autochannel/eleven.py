"""ElevenLabs text to speech with word timings (used when video.tts is "elevenlabs")."""
import base64
import os

import requests

from .grok import chars_to_words


def tts(text, path, voice_id, model="eleven_multilingual_v2", speed=1.0):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set")
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps",
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        params={"output_format": "mp3_44100_128"},
        json={"text": text, "model_id": model,
              "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3,
                                 "speed": max(0.7, min(1.2, speed))}},
        timeout=300,
    )
    if not r.ok:
        raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:300]}")
    js = r.json()
    with open(path, "wb") as f:
        f.write(base64.b64decode(js["audio_base64"]))
    al = js.get("alignment") or js.get("normalized_alignment") or {}
    times = list(zip(al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])))
    return chars_to_words(al.get("characters", []), times)
