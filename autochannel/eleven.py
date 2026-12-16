"""ElevenLabs text to speech with word timings (used when video.tts is "elevenlabs")."""
import base64
import os

import requests

from .grok import chars_to_words


def tts(text, path, voice_id, model="eleven_multilingual_v2", speed=1.0):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set")
    hdr = {"xi-api-key": key}
    settings = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True}
    try:  # use the voice's own tuned settings so it sounds like it does on the website
        info = requests.get(f"https://api.elevenlabs.io/v1/voices/{voice_id}", headers=hdr, timeout=30).json()
        print(f"    ElevenLabs voice: {info.get('name')} ({voice_id}), model {model}")
        settings.update({k: val for k, val in (info.get("settings") or {}).items() if val is not None})
    except Exception as e:
        print(f"    could not read voice info: {e}")
    settings["speed"] = max(0.7, min(1.2, speed))
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps",
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        params={"output_format": "mp3_44100_128"},
        json={"text": text, "model_id": model,
              "voice_settings": settings},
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


def _post_audio(url, body, path):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set")
    r = requests.post(url, headers={"xi-api-key": key, "Content-Type": "application/json"},
                      params={"output_format": "mp3_44100_128"}, json=body, timeout=600)
    if not r.ok:
        raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:300]}")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(r.content)
    return path


def sfx(prompt, path, seconds=1.0):
    """One sound effect (ElevenLabs sound generation)."""
    return _post_audio("https://api.elevenlabs.io/v1/sound-generation",
                       {"text": prompt, "duration_seconds": seconds, "prompt_influence": 0.6}, path)


def music(prompt, path, seconds=60):
    """One instrumental music track (ElevenLabs Music)."""
    return _post_audio("https://api.elevenlabs.io/v1/music",
                       {"prompt": prompt, "music_length_ms": int(seconds * 1000),
                        "force_instrumental": True}, path)


def ensure_sound(cfg, sfx_dir="assets/sfx", music_dir=None):
    """Make the sound kit once and keep it in the repo, so later videos cost nothing extra.

    Never raises: without sounds the video still uses the built-in whoosh and no music."""
    s = cfg.get("sound") or {}
    if not s.get("elevenlabs", True) or not os.environ.get("ELEVENLABS_API_KEY"):
        return
    music_dir = music_dir or s.get("music_dir", "assets/music")
    os.makedirs(music_dir, exist_ok=True)
    for name, (prompt, secs) in {
        "whoosh": (s.get("whoosh", "fast cinematic camera whoosh swipe transition, clean, no music"), 0.8),
        "pop": (s.get("pop", "bright UI pop with a soft click, picture appearing on screen, short"), 0.5),
        "hit": (s.get("hit", "deep cinematic boom hit with a short riser, trailer impact"), 1.5),
    }.items():
        p = os.path.join(sfx_dir, f"{name}.mp3")
        if not os.path.exists(p):
            try:
                sfx(prompt, p, secs)
                print(f"    made sound effect: {name}")
            except Exception as e:
                print(f"    sound effect {name} skipped: {e}")
    want = int(s.get("music_tracks", 3))
    have = [f for f in os.listdir(music_dir) if f.endswith(".mp3")] if os.path.isdir(music_dir) else []
    prompts = s.get("music_prompts") or [
        "energetic upbeat electronic documentary background music, driving beat, curious and playful, "
        "no vocals, steady energy, loopable",
        "fast modern cinematic pulse with plucky synths and light percussion, science explainer, no vocals",
        "quirky bouncy electronic beat with a sense of mischief, punchy drums, no vocals, loopable",
    ]
    for i in range(len(have), want):
        p = os.path.join(music_dir, f"bed{i + 1:02d}.mp3")
        try:
            music(prompts[i % len(prompts)], p, s.get("music_seconds", 60))
            print(f"    made music track {os.path.basename(p)}")
        except Exception as e:
            print(f"    music track skipped: {e}")
            break
