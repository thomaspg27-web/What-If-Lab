"""Render cop lines for the Gerald golf cart skit with an ElevenLabs premade voice.
Lists available voices, picks the first match in PREFER, writes out/voice-test/cop_<n>.mp3."""
import json, os, requests

H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}
os.makedirs("out/voice-test", exist_ok=True)
vs = requests.get("https://api.elevenlabs.io/v1/voices", headers=H, timeout=60).json().get("voices", [])
for v in vs:
    print("VOICE", v["voice_id"], v["name"], v.get("category"), json.dumps(v.get("labels"))[:160])
PREFER = ["Clyde", "Bill", "Brian", "Callum"]
pick = None
for want in PREFER:
    pick = next((v for v in vs if v["name"].lower().startswith(want.lower())), None)
    if pick:
        break
print("PICKED", pick["voice_id"], pick["name"])
lines = ["License and registration.", "You were doing ninety. In a golf cart.",
         "Where the hell did you get a jet engine?", "Sir. This is my golf cart.", "Brenda?"]
for i, text in enumerate(lines):
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{pick['voice_id']}", headers=H,
                      json={"text": text, "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True, "speed": 1.1}},
                      params={"output_format": "mp3_44100_128"}, timeout=120)
    print("LINE", i, r.status_code, len(r.content))
    if r.ok:
        open(f"out/voice-test/cop_{i}.mp3", "wb").write(r.content)
open("out/voice-test/picked.txt", "w").write(f"{pick['voice_id']} {pick['name']}\n")
