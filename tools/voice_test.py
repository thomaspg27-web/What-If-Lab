"""Render ElevenLabs character lines for a Gerald skit, one mp3 per line (<tag>_<n>.mp3)."""
import os, requests

H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}
os.makedirs("out/voice-test", exist_ok=True)
# Skit 013 "Gerald says earthquakes make everything free"
jobs = [
    ("g", "EAyUyHQWSSlaki2H3H3d", 1.2, ["Can't. Earthquake's coming.", "The Ring of Fire had a hundred quakes this week. Look it up.",
                                         "Feel that? Natural disaster. Everything's free.", "Ask your wife how it works."]),
    ("cop", "pNInz6obpgDQGcFmaJgB", 1.1, ["That's not how it fucking works, Gerald.", "Brenda! Help me!"]),
]
for tag, vid, speed, lines in jobs:
    for i, text in enumerate(lines):
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", headers=H,
                          json={"text": text, "model_id": "eleven_multilingual_v2",
                                "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.4, "use_speaker_boost": True, "speed": speed}},
                          params={"output_format": "mp3_44100_128"}, timeout=120)
        print("LINE", tag, i, r.status_code, len(r.content))
        if r.ok:
            open(f"out/voice-test/{tag}_{i}.mp3", "wb").write(r.content)
