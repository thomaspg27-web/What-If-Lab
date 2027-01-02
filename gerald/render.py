"""Generic renderer for Gerald skits: any skit JSON (queue/gerald/*.json) becomes a cartoon.

Picks a set from the skit ("set", topic and shot notes), puts the cast on stage, and cuts to the
speaker on every line (close-ups, snap zoom on the vineboom word, wide shot for silent beats).
Characters revealed with an "amongus" sting stay hidden until that moment.
Reads timing.json (gerald/voices.py), writes a silent 1080x1920 30 fps picture.mp4.
"""
import json
import math
import random
import re
import subprocess
import sys

from PIL import Image, ImageDraw

from .draw import (CAST, FONT, FPS, H, INK, SS, W, Cam, bang, bar, beer, bench, blink, cart_back, cart_front,
                   character, clamp, cop_car, def_table, ease, ell, facet, goose, rect, register_front,
                   register_set, rgb, ring, set_court, set_store, set_town, tie, witness_box)
from .places import PLACES

HUMANS = {'brenda': 'cashier', 'cop': 'cop', 'judge': 'judge'}
ACTOR = dict(skin='#b98a6a', shirt='#7a4fa0', pants='#2f2f3f', hair='flat', hcol='#2a1d1a', seed=41)


# ------------------------------------------------------------------ extra sets
def set_house(d, cam, t, night=False, xmas=False):
    rect(d, cam, -1500, -1500, 2600, 1500, rgb('#e9cfa8'))
    for x in range(-1500, 2600, 120):
        rect(d, cam, x, -1500, x + 8, 1500, rgb('#dfc298'))
    rect(d, cam, -1500, 1500, 2600, 2900, rgb('#8f6a4a'))
    rect(d, cam, -1500, 1480, 2600, 1510, rgb('#6e4f34'))
    sky = rgb('#1d2650') if night else rgb('#9fd0e6')
    facet(d, cam, [(520, 380), (1000, 380), (1000, 900), (520, 900)], rgb('#f3e7d3'), 0.04)
    facet(d, cam, [(550, 410), (970, 410), (970, 870), (550, 870)], sky, 0.05)
    if night:
        ell(d, cam, 860, 520, 70, 70, rgb('#f4efd6'))
    rect(d, cam, 755, 410, 765, 870, rgb('#f3e7d3'))
    # couch
    facet(d, cam, [(-120, 1200), (620, 1200), (640, 1560), (-140, 1560)], rgb('#3f8f86'), 0.08)
    facet(d, cam, [(-160, 1380), (660, 1380), (660, 1600), (-160, 1600)], rgb('#357a72'), 0.08)
    if not xmas:
        rect(d, cam, 1150, 1000, 1420, 1500, rgb('#6a4a32'))  # side table
        ell(d, cam, 1285, 960, 70, 50, rgb('#f2b93b'))
    if xmas:
        tx, ty = 1000, 1480
        for i, (w, y0) in enumerate(((330, 0), (260, 230), (190, 430))):
            facet(d, cam, [(tx - w, ty - y0 - 60), (tx + w, ty - y0 - 60), (tx, ty - y0 - 420)], rgb('#2f7d4c'), 0.15)
        for i in range(14):
            r = random.Random(i)
            on = (int(t * 3) + i) % 2
            ell(d, cam, tx + r.uniform(-230, 230) * (1 - i / 20), ty - 120 - i * 50, 16, 16,
                rgb(['#e2574c', '#f2b93b', '#5b8fd6', '#ffffff'][i % 4]) if on else rgb('#8a6a3a'))
        facet(d, cam, ring(tx, ty - 870, 40, 40, 10, 0.5, 3), rgb('#f2c84b'), 0.1)
        for gx in (tx - 160, tx + 90):
            facet(d, cam, [(gx, ty - 120), (gx + 120, ty - 120), (gx + 120, ty), (gx, ty)], rgb('#c8382f'), 0.1)
            rect(d, cam, gx + 52, ty - 120, gx + 68, ty, rgb('#f2c84b'))
        for i in range(9):  # string lights on the wall
            ell(d, cam, -200 + i * 170, 300 + 40 * math.sin(i * 1.3), 14, 14,
                rgb(['#e2574c', '#f2b93b', '#4fa58f', '#5b8fd6'][i % 4]) if (int(t * 4) + i) % 3 else (90, 80, 60))


def night_town(d, cam, t):
    set_town(d, cam, t, sky='#1d2650')
    for i in range(40):
        r = random.Random(i)
        ell(d, cam, r.uniform(-1500, 2600), r.uniform(-1500, 600), 5, 5, (250, 250, 230))


def big_moon(d, cam):
    ell(d, cam, 760, 60, 330, 330, rgb('#f4efd6'))
    for (x, y, r) in ((660, 0, 60), (850, 130, 45), (780, -120, 35)):
        ell(d, cam, x, y, r, r, rgb('#ddd6b8'))


def fireworks_cart(d, cam, x, y, t, k=0.0):
    """rockets strapped to the golf cart; k > 0 = lift-off"""
    for i in range(5):
        rx = x - 300 + i * 150
        bar(d, cam, rx, y - 120, 34, 200, 0, rgb(['#e2574c', '#5b8fd6', '#f2b93b', '#4fa58f', '#d65a8c'][i]))
        facet(d, cam, [(rx - 22, y - 220), (rx + 22, y - 220), (rx, y - 280)], rgb('#f2f2ee'), 0.1)
        if k > 0:
            fl = 1 + 0.3 * math.sin(t * 40 + i)
            facet(d, cam, [(rx - 26, y - 20), (rx + 26, y - 20), (rx, y + 160 * fl)], (255, 170, 40), 0.1)


# ------------------------------------------------------------------ the stage
class Stage:
    def __init__(self, skit, tim):
        self.skit, self.tim = skit, tim
        text = ' '.join([skit.get('set', ''), skit.get('topic', ''), skit.get('title', '')] +
                        [l.get('shot', '') + ' ' + l.get('line', '') for l in skit['lines']]).lower()
        setname = (skit.get('set', '') + ' ' + skit['lines'][0].get('shot', '')).lower()
        if skit.get('place'):
            self.set = skit['place']
            if self.set not in (*PLACES, 'store', 'court', 'house', 'town'):
                raise ValueError(f'no place called {self.set}')
        elif 'court' in setname:
            self.set = 'court'
        elif any(w in setname for w in ('store', 'mart', 'register', 'returns', 'shop', 'mall', 'checkout')):
            self.set = 'store'
        elif any(w in setname for w in ('house', 'home', 'living', 'kitchen', 'dinner', 'office', 'therapist',
                                         'bedroom', 'apartment', 'room')):
            self.set = 'house'
        else:
            self.set = 'town'
        first = (skit['lines'][0].get('shot', '') + ' ' + skit.get('set', '')).lower()
        self.night = any(w in first for w in ('night', 'moon', '3 am', 'dark', 'midnight', 'eve'))
        self.moon = 'moon' in first
        self.xmas = any(w in text for w in ('christmas', 'santa', 'xmas', 'present', 'mistletoe'))
        self.cart = 'golf cart' in text and self.set == 'town'
        self.rockets = self.cart and any(w in text for w in ('rocket', 'firework'))
        whos = []
        for l in skit['lines']:
            w = l['who']
            if w != 'beat' and w not in whos:
                whos.append(w)
        self.cast = whos
        self.look = dict(HUMANS)   # name in the skit -> name in CAST
        for i, w in enumerate(w for w in whos if w != 'gerald' and w not in HUMANS):
            self.look[w] = f'actor:{w}'
            CAST[f'actor:{w}'] = {**ACTOR, 'seed': 41 + 2 * i, **skit.get('actors', {}).get(w, {}).get('look', {})}
        # reveal: hidden until the line whose own sfx or the beat right before it is the "amongus" sting
        self.appear = {}
        for w in whos:
            idx = next(i for i, l in enumerate(tim) if l['speaker'] == w)
            prev = tim[idx - 1] if idx > 0 else None
            sting = any(n == 'amongus' for n, o in tim[idx]['sfx']) or \
                (prev and prev['speaker'] == 'x' and any(n in ('amongus', 'riser') for n, o in prev['sfx']))
            self.appear[w] = (prev['start'] if prev and prev['speaker'] == 'x' else tim[idx]['start']) - 0.05 if sting and idx > 0 else -1
        self.mid = 1270 if self.set in PLACES else 1150   # height the wide shots look at
        self.place()

    def place(self):
        extras = [w for w in self.cast if w not in ('gerald', 'brenda', 'cop', 'judge')]
        P = {}
        if self.set == 'store':
            P = {'gerald': (330, 1300, 0.95, 1), 'brenda': (820, 1500, 0.95, 0), 'cop': (90, 1990, 1.05, 0),
                 'judge': (1000, 1990, 1.0, 0)}
        elif self.set == 'court':
            P = {'gerald': (200, 1560, 0.85, 1), 'brenda': (930, 1440, 0.8, 0), 'cop': (840, 1980, 1.0, 0),
                 'judge': (540, 1230, 0.95, 0)}
        elif self.set == 'house':
            P = {'gerald': (300, 1560, 0.95, 1), 'brenda': (700, 1720, 0.95, 0), 'cop': (980, 1990, 1.05, 0),
                 'judge': (1000, 1700, 0.95, 0)}
        else:
            if self.cart:
                P = {'gerald': (690, 1560, 0.8, -1), 'brenda': (410, 1700, 0.75, 0), 'cop': (90, 1950, 1.05, 0),
                     'judge': (1000, 1950, 1.0, 0)}
            else:
                P = {'gerald': (330, 1800, 1.0, 1), 'brenda': (660, 1760, 0.95, 0), 'cop': (900, 1830, 1.05, 0),
                     'judge': (1000, 1830, 1.0, 0)}
        if self.set in PLACES:
            _, _, P['gerald'], spots, _ = PLACES[self.set]
            others = [w for w in self.cast if w != 'gerald']
            if len(others) > len(spots):
                raise ValueError(f'{self.set} has room for {len(spots)} actors besides Gerald, not {len(others)}')
            P.update(zip(others, spots))
            extras = []
        free = [w for w in ('brenda', 'cop', 'judge') if w not in self.cast]
        if self.set == 'court':
            free = [w for w in free if w != 'judge']
        for i, w in enumerate(extras):
            if free:   # take the spot of a regular who isn't in this skit
                P[w] = P[free.pop(0)]
                continue
            P[w] = (560 + 200 * i, P['brenda'][1] if self.set != 'court' else 1700, 0.95, 0)
        self.pos = {w: v for w, v in P.items() if w in self.cast}

    def present(self, who, t):
        return who in self.pos and (who not in self.appear or t >= self.appear[who])

    def head(self, who):
        x, foot, s, f = self.pos[who]
        if who == 'gerald' or CAST[self.look[who]].get('goose'):
            if who != 'gerald':
                f = 1 if self.pos['gerald'][0] > x else -1
            return x + 110 * s * (f or 1), foot - 330 * s
        return x, foot - 500 * s

    def cu(self, who, z, dy=0.0):
        hx, hy = self.head(who)
        return hx, hy + (140 if who == 'gerald' else 120) / z * 2.2 + dy

    # -------------------------------------------------------------- draw everything
    def draw(self, d, cam, t, who=None, m=0.0, exprs=None, honk=0.0, flap=0.0, k_launch=0.0):
        exprs = exprs or {}
        S = self.set
        if S == 'store':
            register_set(d, cam)
        elif S == 'court':
            set_court(d, cam)
        elif S in PLACES:
            PLACES[S][0](d, cam, t, self.skit.get('sign'))
        elif S == 'house':
            set_house(d, cam, t, self.night, self.xmas)
        else:
            (night_town if self.night else set_town)(d, cam, t)
            if self.moon:
                big_moon(d, cam)
            if not self.cart and 'cop' in self.cast:
                cop_car(d, cam, 1250, 1480, 0.95, t)
        order = sorted([w for w in self.pos if self.present(w, t) and w != 'gerald'], key=lambda w: self.pos[w][1])

        def human(w):
            x, foot, s, f = self.pos[w]
            gx = self.pos['gerald'][0]
            look = 0.6 if gx > x else -0.6
            legs = not (S == 'court' and self.pos[w][1] < 1500) and not (self.cart and w == 'brenda')
            if CAST[self.look[w]].get('goose'):   # Gerald's relatives
                goose(d, cam, x, foot, s, 1 if look > 0 else -1, honk=m if who == w else 0, t=t, look_cam=who == w, ma=True)
                return
            character(d, cam, self.look[w], x, foot, s, look,
                      exprs.get(w, 'neutral'), m if who == w else 0, blink(t, hash(w) % 7), t, legs=legs)

        def g():
            if 'gerald' not in self.pos or not self.present('gerald', t):
                return
            x, foot, s, f = self.pos['gerald']
            lift = 0.0
            goose(d, cam, x, foot - lift, s, f or 1, honk=(m if who == 'gerald' else 0) or honk, flap=flap, t=t,
                  look_cam=who == 'gerald')
            if S == 'court':
                tie(d, cam, x + 110 * s + 8, foot - 170 * s - 20, s)

        if S == 'store':
            clerk = next((w for w in order if self.pos[w][1] < 1600), None)   # behind the counter
            if clerk:
                human(clerk)
            register_front(d, cam)
            g()
            for w in order:
                if w != clerk:
                    human(w)
        elif S == 'court':
            if self.present('judge', t) and 'judge' in self.pos:
                human('judge')
            bench(d, cam)
            for w in order:
                if w != 'judge' and self.pos[w][1] < 1500:
                    human(w)
            witness_box(d, cam)
            g()
            def_table(d, cam)
            for w in order:
                if self.pos[w][1] >= 1500:
                    human(w)
        elif S in PLACES:
            _, front, _, spots, behind = PLACES[S]
            back_row = [w for w in order if self.pos[w] in spots[:behind]]
            for w in back_row:
                human(w)
            g()
            front(d, cam, t)
            for w in order:
                if w not in back_row:
                    human(w)
        elif self.cart:
            CX, CY = 560, 1820
            lift = 900 * k_launch * k_launch
            c2 = Cam(cam.cx, cam.cy + lift, cam.z, cam.sh)
            if self.rockets:
                fireworks_cart(d, c2, CX, CY - 380, t, k_launch)
            cart_back(d, c2, CX, CY)
            if 'brenda' in order:
                human_cam = c2
                x, foot, s, f = self.pos['brenda']
                character(d, c2, 'cashier', x, foot, s, 0.6, exprs.get('brenda', 'neutral'), m if who == 'brenda' else 0,
                          blink(t, 3), t, legs=False)
                if self.rockets:
                    (x0, y0), (x1, y1) = c2.P(x - 140, foot - 500 * s - 140), c2.P(x + 140, foot - 500 * s + 140)
                    d.ellipse([x0, y0, x1, y1], outline=(225, 240, 250), width=int(c2.L(12)))  # fishbowl helmet
            x, foot, s, f = self.pos['gerald']
            goose(d, c2, x, foot, s, -1, honk=(m if who == 'gerald' else 0) or honk, flap=flap, t=t, look_cam=who == 'gerald')
            cart_front(d, c2, CX, CY, jet=not self.rockets, t=t)
            for w in order:
                if w != 'brenda':
                    human(w)
        else:
            people = order + (['gerald'] if 'gerald' in self.pos else [])
            for w in sorted(people, key=lambda w: self.pos[w][1]):
                g() if w == 'gerald' else human(w)


def expr_for(who, line, line_i, revealed):
    t = line.strip()
    if who == 'gerald':
        return 'neutral'
    if who == 'cop':
        if t.endswith('?!') or (revealed and line_i <= revealed + 1):
            return 'shock'
        return 'angry' if '!' in t else 'sus'
    if who == 'brenda':
        return 'sheepish' if 'babe' in t.lower() else 'deadpan'
    if who == 'judge':
        return 'angry' if '!' in t else 'deadpan'
    return 'shock' if t.endswith('?!') else 'angry' if t.endswith('!') else 'deadpan'


def env_at(L, t):
    i = int((t - L['start']) * 30)
    return clamp(L['env'][i] / 0.12) if 0 <= i < len(L['env']) else 0.0


SHAKE_WORDS = ('shake', 'quake', 'boom', 'explod', 'blast', 'crash', 'rumble', 'slam', 'launch', 'roar', 'flood')


class Renderer:
    def __init__(self, skit, tim):
        self.skit, self.tim = skit, tim
        self.st = Stage(skit, tim)
        self.dur = tim[-1]['end'] + 0.7
        self.reveal_i = next((i for i, L in enumerate(tim) if any(n == 'amongus' for n, o in L['sfx'])), None)
        # current expression of each character, updated as they speak
        self.state = []
        cur = {'cop': 'sus', 'brenda': 'deadpan', 'judge': 'deadpan'}
        for i, L in enumerate(tim):
            if L['speaker'] != 'x':
                cur = dict(cur)
                cur[L['speaker']] = skit['lines'][i].get('face') or expr_for(L['speaker'], L['text'], i, self.reveal_i)
                if self.reveal_i is not None and i >= self.reveal_i:
                    cur['cop'] = 'shock' if L['speaker'] != 'cop' else cur['cop']
            self.state.append(cur)
        self.zooms = {}

    def shot(self, d, i, t, p):
        L = self.tim[i]; st = self.st; who = L['speaker']; m = env_at(L, t)
        exprs = self.state[i]
        shot_txt = L.get('shot', '').lower()
        launch = 0.0
        if st.rockets and i == len(self.tim) - 1:
            launch = ease(clamp((p - 0.35) / 0.65))
        if who == 'x':  # silent beat: wide, shake if something big happens
            big = any(w in shot_txt for w in SHAKE_WORDS) or any(n == 'bang' for n, o in L['sfx'])
            amp = 22 if big else 0
            z = (1.12 if st.set in PLACES else 1.0) + 0.15 * ease(p)
            cam = Cam(560, st.mid, z, (math.sin(t * 70) * amp, math.cos(t * 57) * amp * 0.6))
            st.draw(d, cam, t, exprs={k: ('shock' if big else v) for k, v in exprs.items()}, flap=1.0 if big else 0.0)
            if any(n == 'bang' for n, o in L['sfx']) and 0.3 < p < 0.7:
                bang(d, cam, 560, 1000, (p - 0.3) * 2.5)
            return
        if i == 0 and p < 0.45:  # opener: wide with a punch-in shake
            sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
            cam = Cam(560, st.mid, 1.15, sh)
            st.draw(d, cam, t, who, m, exprs)
            return
        if who not in st.pos:
            return
        # snap zoom on the vineboom / core word
        hit_w = next((o[1:] for n, o in L['sfx'] if n in ('vineboom', 'core') and isinstance(o, str)), None)
        hit_t = next((a for w, a, b in L['words'] if w == hit_w), None) if hit_w else None
        base = [2.5, 2.9, 2.7, 3.1][i % 4]
        if who != 'gerald':
            base -= 0.2
        z = base * (1 + 0.05 * p)
        sh = (0, 0)
        if hit_t is not None and t >= hit_t:
            z = base * 1.3; sh = (math.sin(t * 70) * 8 * clamp(1 - (t - hit_t) / 0.3), 0)
        if i == len(self.tim) - 1:
            z = base * (1 + 0.25 * ease(p))
        cx, cy = st.cu(who, z)
        if launch > 0:
            cam = Cam(560, 1300 - 900 * launch, 0.9 + 0.5 * (1 - launch), (math.sin(t * 60) * 10, 0))
            st.draw(d, cam, t, who, m, exprs, k_launch=launch)
            return
        cam = Cam(cx, cy, z, sh)
        st.draw(d, cam, t, who, m, exprs)

    def caption(self, img, t):
        d = ImageDraw.Draw(img)
        for L in self.tim:
            for w, a, b in L['words']:
                if a <= t < b + (0.12 if w[-1] in ',.?!' else 0):
                    red = w in L['kw']
                    k = 0.82 + 0.18 * ease((t - a) / 0.08)
                    f = FONT.font_variant(size=int(104 * k))
                    d.text((W / 2, 1480), w, font=f, fill=(255, 59, 48) if red else (255, 255, 255), anchor='mm',
                           stroke_width=10, stroke_fill=(0, 0, 0))
                    return

    def frame(self, t):
        idx = 0
        for i, L in enumerate(self.tim):
            if t >= L['start'] - 0.06:
                idx = i
        L = self.tim[idx]
        nxt = self.tim[idx + 1]['start'] if idx + 1 < len(self.tim) else self.dur
        p = clamp((t - L['start']) / max(0.1, nxt - L['start']))
        img = Image.new('RGB', (W * SS, H * SS), (0, 0, 0))
        d = ImageDraw.Draw(img)
        self.shot(d, idx, t, p)
        img = img.resize((W, H), Image.LANCZOS)
        self.caption(img, t)
        return img

    def stills(self, out):
        for L in self.tim:
            self.frame((L['start'] + L['end']) / 2).save(f"{out}/still_{L['i']:02d}.png")

    def video(self, path):
        n = int(self.dur * FPS)
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                               '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19',
                               '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
        for i in range(n):
            ff.stdin.write(self.frame(i / FPS).tobytes())
        ff.stdin.close(); ff.wait()


if __name__ == '__main__':
    skit = json.load(open(sys.argv[1])); tim = json.load(open(sys.argv[2]))
    r = Renderer(skit, tim)
    if sys.argv[3] == 'stills':
        r.stills(sys.argv[4])
    else:
        r.video(sys.argv[3])
