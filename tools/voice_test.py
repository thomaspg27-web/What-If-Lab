"""Render ElevenLabs character lines for the Gerald court skit, one mp3 per line (<tag>_<n>.mp3)."""
import os, requests

H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}
os.makedirs("out/voice-test", exist_ok=True)
jobs = [
    ("g", "EAyUyHQWSSlaki2H3H3d", 1.2, ["Your honor, I'm a fucking goose.", "Then not guilty. Geese can't hold guns. No thumbs.",
                                         "Deepfake.", "You carded a goose, Brenda.", "And your wife.", "Who's thirsty?"]),
    ("cop", "pNInz6obpgDQGcFmaJgB", 1.1, ["He stole my golf cart!", "Brenda?"]),
    ("judge", "pqHfZKP75CvOlQylNhV4", 1.1, ["Gerald the Goose. You're charged with shooting a cashier, assaulting a cashier, and stealing a golf cart. How do you plead?",
                                            "That's not a plea.", "There's video.", "Order! Any last words, Gerald?", "Case dismissed."]),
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
