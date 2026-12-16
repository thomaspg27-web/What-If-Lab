"""Find natural African American male voices in the ElevenLabs shared library, add the top 3
to the account, and render Gerald's golf cart lines in each (out/voice-test/gerald_<n>.mp3)."""
import json, os, requests

H = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}
os.makedirs("out/voice-test", exist_ok=True)
r = requests.get("https://api.elevenlabs.io/v1/shared-voices", headers=H, timeout=60,
                 params={"page_size": 40, "gender": "male", "language": "en", "accent": "african american",
                         "sort": "usage_character_count_1y"})
print("SEARCH", r.status_code)
vs = r.json().get("voices", [])
for v in vs[:20]:
    print("CAND", v["voice_id"], v["public_owner_id"], v["name"], v.get("accent"), v.get("age"), v.get("use_case"), v.get("descriptive"), (v.get("description") or "")[:100].replace("\n", " "))
WANT = ["Gerald - VA", "Tyrese Tate", "Drag Jackson", "Lamin"]
picks = [next(v for v in vs if v["name"].startswith(w)) for w in WANT if any(v["name"].startswith(w) for v in vs)]
text = ("Officer, I'm a fucking goose. ... Impossible. This thing only does ninety with the jet engine. ... "
        "Same place I got the golf cart. ... Then why's your wife in the back?")
summary = []
for i, v in enumerate(picks):
    a = requests.post(f"https://api.elevenlabs.io/v1/voices/add/{v['public_owner_id']}/{v['voice_id']}", headers=H,
                      json={"new_name": f"Gerald option {i + 1} - {v['name'][:40]}"}, timeout=60)
    print("ADD", i, a.status_code, a.text[:150])
    vid = (a.json() or {}).get("voice_id", v["voice_id"]) if a.ok else v["voice_id"]
    t = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", headers=H,
                      json={"text": text, "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.4, "use_speaker_boost": True, "speed": 1.1}},
                      params={"output_format": "mp3_44100_128"}, timeout=120)
    print("TTS", i, t.status_code, len(t.content), t.text[:150] if not t.ok else "")
    if t.ok:
        open(f"out/voice-test/gerald_{i + 1}.mp3", "wb").write(t.content)
    summary.append(f"{i + 1} {vid} {v['name']} | {v.get('age')} | {v.get('descriptive')} | {(v.get('description') or '')[:80]}")
open("out/voice-test/picked.txt", "w").write("\n".join(summary) + "\n")
print("\n".join(summary))
