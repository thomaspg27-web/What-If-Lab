"""Voices + timing for a Gerald skit.

ElevenLabs voices for Gerald, the cop, the judge and each skit's own actors; Kokoro af_heart for Brenda.
An actor picks a voice by name from ACTOR_VOICES ("actors": {"diane": {"voice": "dry_woman", ...}}).
Writes voice.wav and timing.json (per line: start/end, speaker, word times, mouth envelope, sfx).
"""
import json
import os
import re
import subprocess
import tempfile

import numpy as np
import requests
import soundfile as sf

SR = 24000
TEMPO = 1.1  # owner: faster pace
# ElevenLabs switches its old "default" voices off on 2026-12-31, so everyone but Gerald (a library voice)
# has a list of voices to try in order, and a free Kokoro voice if ElevenLabs has none of them any more.
# who: ([voice ids, best first], ElevenLabs speed, extra ffmpeg atempo, Kokoro stand-in)
EL = {
    'gerald': (['EAyUyHQWSSlaki2H3H3d'], 1.2, 1.1, None),   # "Gerald - VA" (owner's pick), never replaced
    'cop': (['pNInz6obpgDQGcFmaJgB'], 1.1, 1.0, 'am_fenrir'),   # Adam - Dominant, Firm
    'judge': (['pqHfZKP75CvOlQylNhV4', 'FrS6cKLB1wg4WYgPa9GW'], 1.1, 1.25, 'am_onyx'),   # Bill, then Wyatt
}
ACTOR_VOICES = {  # mostly the new library voice first, then the default voice it replaces
    'dry_woman': (['WQP7cQUF5aAS6Axh5yaa', 'FGY2WhTYpPnrIDTdsKH5'], 1.1, 1.05, 'af_kore'),
    'loud_woman': (['g7LVvkPWALzPxOQbF6OE', 'cgSgspJ2msm6clMCkdW9'], 1.15, 1.05, 'af_bella'),
    'warm_woman': (['QtY3JBOUKEB5xzrRfOKc', 'XrExE9yKIg1WjnnlVkGX'], 1.1, 1.05, 'af_nicole'),
    'posh_woman': (['BFd5oBc2DDna33pSi4Gf', 'Xb7hH8MSUJpSbSDYk0k2'], 1.1, 1.05, 'bf_emma'),
    'nervous_man': (['ktkP7Nsj67dw2zcplQYt', 'TX3LPaxmHKxFdv7VOQHJ'], 1.15, 1.05, 'am_puck'),
    'bro': (['7QN34D2r3hCNwbOYIeK0', 'bIHbv24MWmeRgasZH58o'], 1.15, 1.05, 'am_liam'),
    'posh_man': (['fnYMz3F5gMEDGMWcH1ex', 'onwK4e9ZLuTAKqWW03F9'], 1.1, 1.05, 'bm_george'),
    'gruff_man': (['N2lVS1w4EtoT3dr4eOWO', '8dEUmyPMdDdK91vboYih'], 1.1, 1.05, 'am_onyx'),
    'average_man': (['l7kNoIfnJKPg7779LI2t', 'cjVigY5qzO86Huf0OWal'], 1.1, 1.05, 'am_eric'),
    'deep_man': (['8dEUmyPMdDdK91vboYih', 'nPczCjzI2devNBz1zQrb'], 1.1, 1.05, 'am_michael'),
    'old_man': (['FrS6cKLB1wg4WYgPa9GW', 'pqHfZKP75CvOlQylNhV4'], 1.0, 1.1, 'am_santa'),
    'aussie_man': (['jSuBIjxMKhqIfb0wCK1F', 'IKne3meq5aSn9XLyUdCD'], 1.1, 1.05, 'bm_fable'),
}
KOKORO_DIR = os.environ.get('KOKORO_DIR', 'tts')
_kokoro = None


def voice_of(who, skit):
    if who in EL:
        return EL[who]
    name = skit.get('actors', {}).get(who, {}).get('voice', 'average_man')
    if name not in ACTOR_VOICES:
        raise ValueError(f'{who}: no voice called {name}; pick one of {", ".join(ACTOR_VOICES)}')
    return ACTOR_VOICES[name]


def eleven(text, who, voice):
    """the line as audio, or None when ElevenLabs no longer has any of this character's voices"""
    ids, speed, atempo, stand_in = voice
    for vid in ids:
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                          headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                          json={"text": text, "model_id": "eleven_multilingual_v2",
                                "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.4,
                                                   "use_speaker_boost": True, "speed": speed}},
                          params={"output_format": "mp3_44100_128"}, timeout=120)
        if r.ok:
            break
        print(f'{who}: voice {vid} failed ({r.status_code}): {r.text[:200]}')
        if 'voice' not in r.text.lower() or 'quota' in r.text.lower():
            r.raise_for_status()   # not about the voice (credits, key, outage): stop, don't post with the wrong voice
    else:
        if stand_in:
            return None
        r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as f:
        f.write(r.content)
    af = ['-af', f'atempo={atempo}'] if atempo != 1.0 else []
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f.name, *af, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    os.unlink(f.name)
    return np.frombuffer(raw, np.float32).copy()


def kokoro(text, voice='af_heart'):
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(f'{KOKORO_DIR}/kokoro.onnx', f'{KOKORO_DIR}/voices.bin')
    a, sr = _kokoro.create(text, voice=voice, speed=1.05 * TEMPO, lang='en-us')
    return a.astype(np.float32)


def speak(text, who, skit, dead):
    """dead: characters already on their stand-in voice, so nobody changes voice halfway through a skit"""
    if who == 'brenda':
        return kokoro(text)
    voice = voice_of(who, skit)
    if os.environ.get('GERALD_TEST_VOICES'):  # local tests without an ElevenLabs key
        return kokoro(text, voice[3] or 'am_onyx')
    if who not in dead:
        a = eleven(text, who, voice)
        if a is not None:
            return a
        dead.add(who)
        print(f'{who}: using the stand-in voice {voice[3]}')
    return kokoro(text, voice[3])


def place_sfx(l, words):
    """skit sfx name -> [(name, offset)] where offset is seconds or '@word'"""
    n = l.get('sfx')
    if not n:
        return []
    if l['who'] == 'beat':
        out = [(n, 0.0)]
        if n == 'bang':
            out = [('riser', 0.0), ('bang', 0.5)] if l.get('seconds', 1) >= 0.9 else [('bang', 0.1)]
        return out
    if n in ('vineboom', 'core', 'bang'):
        kw = [k for k in l.get('keywords', []) if k in words]
        return [(n, '@' + (kw[-1] if kw else words[-1]))]
    if n == 'whoosh':
        return [(n, -0.15)]
    return [(n, 0.0)]


def build(skit, out):
    t = 0.25; chunks = [np.zeros(int(.25 * SR), np.float32)]; tim = []; dead = set()
    lines = skit['lines']
    for i, l in enumerate(lines):
        who = l['who']
        if who == 'beat':
            a = np.zeros(int(float(l.get('seconds', 0.8)) * SR), np.float32); txt = ''; spk = 'x'
        else:
            txt = l['line']; spk = who
            a = speak(txt, who, skit, dead)
            nz = np.where(np.abs(a) > 0.01)[0]
            if len(nz):
                a = a[max(0, nz[0] - 200):nz[-1] + 300]
        d = len(a) / SR
        words = txt.split()
        wts = [len(re.sub(r'[^A-Za-z0-9]', '', w)) + 1.5 for w in words]; tot = sum(wts) or 1
        ws = []; c = t
        for w, x in zip(words, wts):
            dd = d * x / tot; ws.append([w, round(c, 3), round(c + dd, 3)]); c += dd
        hop = SR // 30
        env = [float(np.sqrt(np.mean(a[j:j + hop] ** 2))) for j in range(0, len(a), hop)]
        kw = [k for k in l.get('keywords', []) if k in words]
        tim.append(dict(i=i, start=t, end=t + d, speaker=spk, shot=l.get('shot', ''), text=txt, kw=kw,
                        sfx=place_sfx(l, words) if words or who == 'beat' else [], words=ws, env=env))
        gap = (0.12 if txt.endswith(',') else 0.25) / TEMPO
        if i == len(lines) - 1:
            gap = 0.6
        chunks += [a, np.zeros(int(gap * SR), np.float32)]; t += d + gap
    sf.write(f'{out}/voice.wav', np.concatenate(chunks), SR)
    json.dump(tim, open(f'{out}/timing.json', 'w'))
    return tim


SWEAR = re.compile(r"(fuck|shit|bitch|dick|cock|pussy|asshole|\bass\b|motherf)", re.I)


def bleep(out):
    """YouTube cut: 1 kHz beep over swears in voice_yt.wav, starred captions in timing_yt.json"""
    tim = json.load(open(f'{out}/timing.json')); a, sr = sf.read(f'{out}/voice.wav')
    a = a.astype(np.float32)
    hits = 0
    for L in tim:
        for w in L['words']:
            if SWEAR.search(w[0]):
                s, e = int((w[1] - 0.03) * sr), int((w[2] + 0.03) * sr)
                n = np.arange(max(0, e - s)); a[s:e] = 0.35 * np.sin(2 * np.pi * 1000 * n / sr)
                w[0] = SWEAR.sub(lambda m: m.group(0)[0] + '*' * (len(m.group(0)) - 1), w[0]); hits += 1
        L['kw'] = [k for k in L['kw'] if any(k == w[0] for w in L['words'])]
    json.dump(tim, open(f'{out}/timing_yt.json', 'w')); sf.write(f'{out}/voice_yt.wav', a, sr)
    return hits


def check():
    """print which ElevenLabs voices still answer (one very short test line each)"""
    for who, voice in {**EL, **ACTOR_VOICES}.items():
        for vid in voice[0]:
            r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}", params={"output_format": "mp3_44100_128"},
                              headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                              json={"text": "Hi.", "model_id": "eleven_multilingual_v2"}, timeout=60)
            print(f'VOICE {who} {vid}: {"ok" if r.ok else f"{r.status_code} {r.text[:160]}"}')


if __name__ == '__main__':
    check()
