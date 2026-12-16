"""Render Gerald (voice 'Gerald - VA', fast) + cop (Adam) lines for the golf cart skit, one mp3 per line."""
import os, requests

H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}
os.makedirs("out/voice-test", exist_ok=True)
G, COP = "EAyUyHQWSSlaki2H3H3d", "pNInz6obpgDQGcFmaJgB"
jobs = [("g", G, 1.2, ["Officer, I'm a fucking goose.", "Impossible. This thing only does ninety with the jet engine.",
                       "Same place I got the golf cart.", "Then why's your wife in the back?"]),
        ("cop", COP, 1.1, ["License and registration.", "You were doing ninety. In a golf cart.",
                           "Where the hell did you get a jet engine?", "Sir. This is my golf cart.", "Brenda?"])]
for tag, vid, speed, lines in jobs:
    for i, text in enumerate(lines):
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", headers=H,
                          json={"text": text, "model_id": "eleven_multilingual_v2",
                                "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.4, "use_speaker_boost": True, "speed": speed}},
                          params={"output_format": "mp3_44100_128"}, timeout=120)
        print("LINE", tag, i, r.status_code, len(r.content))
        if r.ok:
            open(f"out/voice-test/{tag}_{i}.mp3", "wb").write(r.content)
