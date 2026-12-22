"""Make one Gerald skit: python -m gerald.make queue/gerald/020-x.json out/020-x [--stills]

Writes <out>/ig/video.mp4 (uncut, Instagram + TikTok) and <out>/yt/video.mp4 (bleeped YouTube cut).
"""
import json
import os
import sys

from . import mix, voices
from .render import Renderer


def make(path, out, stills=False):
    skit = json.load(open(path))
    os.makedirs(out, exist_ok=True)
    tim = voices.build(skit, out)
    if stills:
        os.makedirs(f'{out}/stills', exist_ok=True)
        Renderer(skit, tim).stills(f'{out}/stills')
        return
    for kind in ('ig', 'yt'):
        os.makedirs(f'{out}/{kind}', exist_ok=True)
    Renderer(skit, tim).video(f'{out}/picture.mp4')
    mix.mix(tim, f'{out}/voice.wav', f'{out}/picture.mp4', f'{out}/ig/video.mp4')
    if voices.bleep(out):
        tyt = json.load(open(f'{out}/timing_yt.json'))
        Renderer(skit, tyt).video(f'{out}/picture_yt.mp4')
        mix.mix(tyt, f'{out}/voice_yt.wav', f'{out}/picture_yt.mp4', f'{out}/yt/video.mp4')
    else:
        import shutil
        shutil.copy(f'{out}/ig/video.mp4', f'{out}/yt/video.mp4')
    return skit


if __name__ == '__main__':
    make(sys.argv[1], sys.argv[2], '--stills' in sys.argv)
