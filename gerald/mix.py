"""Voice + sound effects + quiet music bed -> final mp4."""
import json
import os
import subprocess

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
SFX = {'bang': 'bang.wav', 'fahh': 'fahh.mp3', 'core': 'core.mp3', 'whoosh': 'whoosh.mp3', 'riser': 'riser.wav',
       'vineboom': 'vineboom.wav', 'amongus': 'amongus.wav'}
GAIN = {'bang': -2, 'fahh': -4, 'core': -4, 'whoosh': -6, 'riser': -8, 'vineboom': -3, 'amongus': -6}
MUSIC = os.path.join(ROOT, 'music', 'sneaky-snitch.mp3')  # Kevin MacLeod, CC BY 4.0 (credit in description)


def mix(tim, voice, picture, out, music_db=-22):
    D = tim[-1]['end'] + 0.7

    def at(L, o):
        if isinstance(o, str):
            return next((a for w, a, b in L['words'] if w == o[1:]), L['start'])
        return L['start'] + o
    ev = [(max(0, at(L, o)), n) for L in tim for n, o in L['sfx'] if n in SFX]
    inp = ['-i', voice, '-stream_loop', '-1', '-i', MUSIC]
    f = ['[0:a]aresample=48000,volume=2dB[v]',
         f'[1:a]aresample=48000,atrim=0:{D},volume={music_db}dB,afade=t=out:st={D - 1.2}:d=1.2[m]']
    lab = ['[v]', '[m]']
    for i, (t, n) in enumerate(ev):
        inp += ['-i', os.path.join(ROOT, 'sfx', 'gerald', SFX[n])]
        f.append(f'[{i + 2}:a]aresample=48000,aformat=channel_layouts=stereo,volume={GAIN[n]}dB,'
                 f'adelay={int(t * 1000)}|{int(t * 1000)}[s{i}]'); lab.append(f'[s{i}]')
    f.append(''.join(lab) + f'amix=inputs={len(lab)}:normalize=0:duration=longest,atrim=0:{D},alimiter=limit=0.9[a]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inp, '-i', picture, '-filter_complex', ';'.join(f),
                    '-map', f'{len(ev) + 2}:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-shortest', out], check=True)
