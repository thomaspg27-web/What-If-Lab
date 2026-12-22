"""Voices + timing for a Gerald skit.

ElevenLabs voices for Gerald, the cop, the judge and one-off extras; Kokoro af_heart for Brenda.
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
EL = {  # who: (voice id, ElevenLabs speed, extra ffmpeg atempo)
    'gerald': ('EAyUyHQWSSlaki2H3H3d', 1.2, 1.1),   # "Gerald - VA" (owner's pick)
    'cop': ('pNInz6obpgDQGcFmaJgB', 1.1, 1.0),      # Adam - Dominant, Firm
    'judge': ('pqHfZKP75CvOlQylNhV4', 1.1, 1.25),   # Bill
    'extra': ('pqHfZKP75CvOlQylNhV4', 1.0, 1.0),
}
KOKORO_DIR = os.environ.get('KOKORO_DIR', 'tts')
_kokoro = None


def eleven(text, who):
    vid, speed, atempo = EL.get(who, EL['extra'])
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                      headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                      json={"text": text, "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.4,
                                               "use_speaker_boost": True, "speed": speed}},
                      params={"output_format": "mp3_44100_128"}, timeout=120)
    r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as f:
        f.write(r.content)
    af = ['-af', f'atempo={atempo}'] if atempo != 1.0 else []
    if who not in EL:  # one-off character: a bit deeper so he doesn't sound like the judge
        af = ['-af', 'asetrate=44100*0.9,aresample=44100,atempo=1.05']
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f.name, *af, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    os.unlink(f.name)
    return np.frombuffer(raw, np.float32).copy()


def brenda(text):
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(f'{KOKORO_DIR}/kokoro.onnx', f'{KOKORO_DIR}/voices.bin')
    a, sr = _kokoro.create(text, voice='af_heart', speed=1.05 * TEMPO, lang='en-us')
    return a.astype(np.float32)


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
    t = 0.25; chunks = [np.zeros(int(.25 * SR), np.float32)]; tim = []
    lines = skit['lines']
    for i, l in enumerate(lines):
        who = l['who']
        if who == 'beat':
            a = np.zeros(int(float(l.get('seconds', 0.8)) * SR), np.float32); txt = ''; spk = 'x'
        else:
            txt = l['line']; spk = who
            if who == 'brenda':
                a = brenda(txt)
            elif os.environ.get('GERALD_TEST_VOICES'):  # local tests without an ElevenLabs key
                a = brenda(txt)
            else:
                a = eleven(txt, who)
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
