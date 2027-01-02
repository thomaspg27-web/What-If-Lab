#!/usr/bin/env python3
"""Drawing kit for the Gerald cartoons: low-poly 2D characters, the goose, sets and props.
Hand-made shot functions from the first skits (g_/c_/t_/k_/q_) are kept; gerald/render.py adds
the generic shots used for every new skit."""
import json, math, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SS = 1080, 1920, 30, 2
import os
FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fonts', 'Poppins-ExtraBold.ttf')
FONT = ImageFont.truetype(FONT_PATH, 104)
SMALL = ImageFont.truetype(FONT_PATH, 70)
LIGHT = math.atan2(-1, -0.6)
INK = (40, 28, 30)


def rgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mul(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x); return x * x * (3 - 2 * x)


class Cam:
    def __init__(s, cx, cy, z, shake=(0, 0)):
        s.cx, s.cy, s.z, s.sh = cx, cy, z, shake

    def P(s, x, y):
        return (((x - s.cx) * s.z + W / 2 + s.sh[0]) * SS, ((y - s.cy) * s.z + H / 2 + s.sh[1]) * SS)

    def L(s, v):
        return v * s.z * SS


def facet(d, cam, pts, col, shade=0.11):
    """Low-poly look: fan triangles from an off-centre point, each shaded by its facing."""
    n = len(pts)
    cx = sum(p[0] for p in pts) / n; cy = sum(p[1] for p in pts) / n
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
        k = 1 + shade * math.cos(math.atan2(my, mx) - LIGHT)
        d.polygon([cam.P(cx, cy), cam.P(*a), cam.P(*b)], fill=mul(col, k))


def ring(cx, cy, rx, ry, n=9, jit=0.0, seed=1, rot=0.0):
    r = random.Random(seed)
    return [(cx + rx * (1 + r.uniform(-jit, jit)) * math.cos(rot + 2 * math.pi * i / n),
             cy + ry * (1 + r.uniform(-jit, jit)) * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def ell(d, cam, x, y, rx, ry, col):
    (x0, y0), (x1, y1) = cam.P(x - rx, y - ry), cam.P(x + rx, y + ry)
    d.ellipse([x0, y0, x1, y1], fill=col)


def bar(d, cam, x, y, w, h, ang, col):
    c, s = math.cos(ang), math.sin(ang)
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    d.polygon([cam.P(x + px * c - py * s, y + px * s + py * c) for px, py in pts], fill=col)


def rect(d, cam, x0, y0, x1, y1, col):
    d.rectangle([cam.P(x0, y0), cam.P(x1, y1)], fill=col)


# ------------------------------------------------------------------ cast
CAST = {
    'me':     dict(skin='#c98b62', shirt='#e8a33d', pants='#3c3f5c', hair='curly', hcol='#2a1d1a', seed=3),
    'roomie': dict(skin='#8d5a3b', shirt='#4fa58f', pants='#2f3448', hair='flat', hcol='#1d1514', seed=7),
    'recep':  dict(skin='#e0a882', shirt='#d65a8c', pants='#3a3550', hair='bun', hcol='#5a3424', seed=11),
    'hyg':    dict(skin='#b7774f', shirt='#6fa7d8', pants='#6fa7d8', hair='cap', hcol='#6fa7d8', seed=5),
}


def character(d, cam, who, x, foot, s=1.0, look=0.0, expr='neutral', m=0.0, blink=False, t=0.0,
              brows='both', arm=None, tool=False, sneeze=0.0, bib=False, legs=True):
    c = CAST[who]; skin, shirt = rgb(c['skin']), rgb(c['shirt'])
    S = lambda v: v * s
    bob = -math.sin(t * 14) * 5 * m + math.sin(t * 1.7 + c['seed']) * 3
    # legs + shoes
    if legs:
        for sx in (-1, 1):
            rect(d, cam, x + S(sx * 55 - 32), foot - S(175), x + S(sx * 55 + 32), foot - S(20), rgb(c['pants']))
            ell(d, cam, x + S(sx * 58), foot - S(18), S(48), S(22), INK)
    # torso
    ty = foot - S(170)
    torso = [(x - S(118), ty - S(205)), (x - S(60), ty - S(240)), (x + S(60), ty - S(240)), (x + S(118), ty - S(205)),
             (x + S(105), ty), (x - S(105), ty)]
    # arms (behind hands drawn after torso)
    hx0, hy0 = x - S(150), ty - S(40)
    hx1, hy1 = x + S(150), ty - S(40)
    if arm == 'raise':
        hx1, hy1 = x + S(150 + 40 * look), ty - S(330)
    if arm == 'brow':
        hx1, hy1 = x + S(95), ty - S(400)
    if arm == 'point':
        hx1, hy1 = x + S(160), ty - S(300)
    for (sx, hx, hy) in ((-1, hx0, hy0), (1, hx1, hy1)):
        shx, shy = x + S(sx * 105), ty - S(205)
        ang = math.atan2(hy - shy, hx - shx); ln = math.hypot(hx - shx, hy - shy)
        bar(d, cam, (shx + hx) / 2, (shy + hy) / 2, ln, S(58), ang, mul(shirt, 0.9))
    facet(d, cam, torso, shirt)
    if c.get('badge'):
        facet(d, cam, ring(x - S(55), ty - S(160), S(18), S(20), 6, 0, 1), rgb('#e8c25a'), 0.1)
    if c.get('vest'):
        for sx in (-1, 1):
            facet(d, cam, [(x + sx * S(118), ty - S(205)), (x + sx * S(40), ty - S(235)), (x + sx * S(30), ty), (x + sx * S(105), ty)], rgb(c['vest']), 0.1)
    if c.get('suit'):  # white shirt and tie under the jacket
        facet(d, cam, [(x - S(48), ty - S(240)), (x + S(48), ty - S(240)), (x, ty - S(90))], (245, 245, 240), 0.03)
        tie(d, cam, x, ty - S(215), 1.4 * s, c.get('tie', '#c8382f'))
    if c.get('apron'):
        facet(d, cam, [(x - S(66), ty - S(185)), (x + S(66), ty - S(185)), (x + S(86), ty - S(5)), (x - S(86), ty - S(5))], rgb(c['apron']), 0.05)
    if bib:
        facet(d, cam, [(x - S(80), ty - S(225)), (x + S(80), ty - S(225)), (x + S(70), ty - S(90)), (x - S(70), ty - S(90))], rgb('#9ed3e6'), 0.06)
    # neck + head
    hcx, hcy = x + S(look * 10) + S(sneeze * 18), ty - S(330) + S(bob) + S(sneeze * 30)
    rect(d, cam, x - S(28), ty - S(270), x + S(28), ty - S(215), mul(skin, 0.85))
    for sx in (-1, 1):
        ell(d, cam, hcx + S(sx * 106), hcy + S(5), S(22), S(26), mul(skin, 0.92))
    facet(d, cam, ring(hcx, hcy, S(108), S(122), 10, 0.05, c['seed'], 0.3), skin)
    hc = rgb(c['hcol'])
    if c['hair'] == 'curly':
        for i in range(9):
            a = math.pi + math.pi * i / 8
            facet(d, cam, ring(hcx + S(95 * math.cos(a)), hcy - S(55) + S(70 * math.sin(a)), S(42), S(36), 6, 0.1, i), hc, 0.2)
    elif c['hair'] == 'flat':
        d.polygon([cam.P(hcx - S(112), hcy - S(40)), cam.P(hcx - S(104), hcy - S(130)), cam.P(hcx + S(104), hcy - S(130)), cam.P(hcx + S(112), hcy - S(40)),
                   cam.P(hcx + S(80), hcy - S(100)), cam.P(hcx - S(80), hcy - S(100))], fill=hc)
        facet(d, cam, [(hcx - S(104), hcy - S(130)), (hcx + S(104), hcy - S(130)), (hcx + S(90), hcy - S(100)), (hcx - S(90), hcy - S(100))], hc, 0.25)
    elif c['hair'] == 'bun':
        facet(d, cam, ring(hcx, hcy - S(150), S(48), S(42), 7, 0.1, 2), hc)
        d.polygon([cam.P(hcx - S(115), hcy + S(10)), cam.P(hcx - S(100), hcy - S(105)), cam.P(hcx, hcy - S(128)), cam.P(hcx + S(100), hcy - S(105)),
                   cam.P(hcx + S(115), hcy + S(10)), cam.P(hcx + S(70), hcy - S(80)), cam.P(hcx - S(70), hcy - S(80))], fill=hc)
        facet(d, cam, [(hcx - S(100), hcy - S(105)), (hcx, hcy - S(128)), (hcx + S(100), hcy - S(105)), (hcx, hcy - S(85))], hc, 0.25)
    elif c['hair'] == 'bald':
        for sx in (-1, 1):
            facet(d, cam, ring(hcx + sx * S(100), hcy - S(20), S(22), S(40), 6, 0.1, 3), hc, 0.15)
    elif c['hair'] in ('long', 'bob'):
        end = S(190 if c['hair'] == 'long' else 95)
        for sx in (-1, 1):
            facet(d, cam, [(hcx + sx * S(82), hcy - S(95)), (hcx + sx * S(122), hcy - S(70)), (hcx + sx * S(134), hcy + end), (hcx + sx * S(88), hcy + end)], hc, 0.15)
        facet(d, cam, [(hcx - S(122), hcy - S(50)), (hcx - S(85), hcy - S(135)), (hcx + S(85), hcy - S(135)), (hcx + S(122), hcy - S(50)), (hcx + S(20), hcy - S(88))], hc, 0.15)
    elif c['hair'] == 'cap':
        facet(d, cam, [(hcx - S(112), hcy - S(50)), (hcx - S(90), hcy - S(125)), (hcx + S(90), hcy - S(125)), (hcx + S(112), hcy - S(50))], hc, 0.12)
    if c.get('mask'):  # burglar: knit ski mask with an eye slot
        facet(d, cam, ring(hcx, hcy, S(120), S(134), 12, 0.02, 5), hc, 0.1)
        facet(d, cam, ring(hcx + S(look * 12), hcy - S(16), S(92), S(48), 10, 0.0, 5), skin, 0.05)
        facet(d, cam, ring(hcx + S(look * 12), hcy + S(74), S(50), S(30), 9, 0.0, 5), skin, 0.05)
    if c.get('beard'):
        facet(d, cam, [(hcx - S(106), hcy + S(12)), (hcx - S(60), hcy + S(44)), (hcx + S(60), hcy + S(44)), (hcx + S(106), hcy + S(12)),
                       (hcx + S(78), hcy + S(118)), (hcx, hcy + S(150)), (hcx - S(78), hcy + S(118))], hc, 0.12)
    # face
    big = 1.25 if expr == 'shock' else 1.0
    ex, ey = S(44), hcy - S(18)
    for sx in (-1, 1):
        exx = hcx + sx * ex + S(look * 12)
        if blink and expr != 'shock':
            bar(d, cam, exx, ey, S(56), S(8), 0, INK)
        else:
            ell(d, cam, exx, ey, S(31 * big), S(37 * big), (250, 250, 248))
            pr = S(15 if expr != 'shock' else 10)
            ell(d, cam, exx + S(look * 11), ey + S(4), pr, pr, INK)
        if expr == 'deadpan' and not blink:
            rect(d, cam, exx - S(33), ey - S(40), exx + S(33), ey - S(8), skin)  # heavy lids
    # brows
    bang = {'neutral': 0.0, 'sus': 0.0, 'angry': 0.32, 'shock': -0.12, 'panic': -0.35, 'happy': -0.1, 'deadpan': 0.0, 'sheepish': -0.3}[expr]
    by = ey - S(56 if expr not in ('shock', 'panic') else 72)
    for sx in (-1, 1):
        bx = hcx + sx * ex + S(look * 12)
        if brows == 'missing_left' and sx == -1:
            continue
        if brows == 'sharpie' and sx == -1:
            pts = [(bx - S(40), by + S(20)), (bx - S(10), by - S(10)), (bx + S(15), by + S(10)), (bx + S(42), by - S(14))]
            for p, q in zip(pts, pts[1:]):
                ang = math.atan2(q[1] - p[1], q[0] - p[0])
                bar(d, cam, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, math.hypot(q[0] - p[0], q[1] - p[1]) + S(10), S(17), ang, (12, 12, 14))
            continue
        a = bang * -sx
        if expr == 'sus' and sx == 1:
            a, yy = -0.2, by - S(16)
        else:
            yy = by
        bar(d, cam, bx, yy, S(64), S(17), a, mul(rgb(c['hcol']) if c['hair'] != 'cap' else (40, 28, 26), 1))
    extra_face(d, cam, who, hcx, hcy, s, skin) if c.get('glasses') else None
    # nose
    facet(d, cam, ring(hcx + S(look * 16), hcy + S(22), S(26), S(23), 7, 0.08, 4), mul(skin, 0.86))
    if c.get('mustache'):
        extra_face(d, cam, who, hcx, hcy, s, skin)
    # mouth
    mx, my = hcx + S(look * 12), hcy + S(68)
    if m > 0.06:
        hh = S(6 + 40 * m)
        ell(d, cam, mx, my + hh / 2 - S(4), S(30 + 6 * m), hh / 2 + S(3), (70, 24, 30))
        rect(d, cam, mx - S(20), my - S(4), mx + S(20), my + S(4), (250, 248, 240))
    elif expr == 'shock':
        ell(d, cam, mx, my + S(8), S(16), S(20), (70, 24, 30))
    elif expr in ('happy', 'sheepish'):
        d.arc([cam.P(mx - S(30), my - S(26)), cam.P(mx + S(30), my + S(12))], 20, 160, fill=(70, 24, 30), width=int(cam.L(S(7))))
    elif expr in ('angry', 'sus', 'panic'):
        d.arc([cam.P(mx - S(26), my + S(2)), cam.P(mx + S(26), my + S(30))], 200, 340, fill=(70, 24, 30), width=int(cam.L(S(7))))
    else:
        bar(d, cam, mx, my, S(44), S(7), 0, (70, 24, 30))
    if c.get('hat'):
        hat(d, cam, c['hat'], hcx, hcy, s, rgb(c.get('hatcol', '#ffffff')))
    # hands (+ props)
    for (hx, hy) in ((hx0, hy0), (hx1, hy1)):
        facet(d, cam, ring(hx, hy, S(30), S(30), 7, 0.1, 9), skin, 0.12)
    if tool:
        bar(d, cam, hx1 + S(20), hy1 - S(70), S(18), S(130), 0.25, (190, 196, 205))
        ell(d, cam, hx1 + S(36), hy1 - S(136), S(14 + 8 * abs(math.sin(t * 30))), S(14 + 8 * abs(math.sin(t * 30))), (255, 70, 60))
    if arm == 'brow':
        bar(d, cam, hx1 - S(30), hy1 - S(40), S(24), S(110), -0.6, (20, 20, 22))
        bar(d, cam, hx1 - S(60), hy1 - S(84), S(16), S(30), -0.6, (235, 235, 235))
    if sneeze > 0.3:
        for i in range(12):
            a = -0.6 + 1.2 * i / 11; r = S(140 + 220 * sneeze)
            ell(d, cam, hcx + S(40) + r * math.cos(a), hcy + S(60) + r * math.sin(a) * 0.6, S(9), S(9), (200, 230, 240))


def hat(d, cam, kind, hx, hy, s, col):
    """hx, hy = middle of the head"""
    S = lambda v: v * s
    if kind == 'chef':
        for i, dx in enumerate((-62, 0, 62)):
            facet(d, cam, ring(hx + S(dx), hy - S(235 if dx else 255), S(66), S(58), 9, 0.04, i + 1), col, 0.06)
        facet(d, cam, [(hx - S(98), hy - S(215)), (hx + S(98), hy - S(215)), (hx + S(102), hy - S(88)), (hx - S(102), hy - S(88))], col, 0.06)
    elif kind == 'pilot':
        facet(d, cam, [(hx - S(104), hy - S(95)), (hx - S(150), hy - S(185)), (hx, hy - S(225)), (hx + S(150), hy - S(185)), (hx + S(104), hy - S(95))], col, 0.08)
        facet(d, cam, [(hx - S(112), hy - S(105)), (hx + S(112), hy - S(105)), (hx + S(118), hy - S(68)), (hx - S(118), hy - S(68))], INK, 0.05)
        facet(d, cam, ring(hx, hy - S(145), S(26), S(26), 6, 0, 1), rgb('#e8c25a'), 0.1)
    elif kind == 'headband':
        facet(d, cam, [(hx - S(112), hy - S(98)), (hx + S(112), hy - S(98)), (hx + S(114), hy - S(66)), (hx - S(114), hy - S(66))], col, 0.05)
    elif kind == 'flatcap':
        facet(d, cam, [(hx - S(124), hy - S(66)), (hx - S(108), hy - S(135)), (hx + S(10), hy - S(165)), (hx + S(112), hy - S(125)), (hx + S(150), hy - S(62))], col, 0.12)
    elif kind == 'visor':
        facet(d, cam, [(hx - S(112), hy - S(105)), (hx + S(112), hy - S(105)), (hx + S(150), hy - S(58)), (hx - S(150), hy - S(58))], col, 0.08)
    elif kind == 'veil':
        for sx in (-1, 1):
            facet(d, cam, [(hx + sx * S(70), hy - S(130)), (hx + sx * S(125), hy - S(80)), (hx + sx * S(175), hy + S(300)), (hx + sx * S(112), hy + S(300))], col, 0.04)
        for i in range(5):
            facet(d, cam, ring(hx + S(-80 + 40 * i), hy - S(134), S(26), S(24), 6, 0.1, i), col, 0.08)
    elif kind == 'bandage':
        bar(d, cam, hx, hy - S(88), S(226), S(44), -0.12, (245, 243, 236))
        facet(d, cam, ring(hx - S(60), hy - S(92), S(17), S(14), 6, 0.1, 2), rgb('#d9785f'), 0.05)
    else:
        raise ValueError(f'no hat called {kind}')


# ------------------------------------------------------------------ sets
def set_apt(d, cam):
    rect(d, cam, -900, -900, 2000, 1500, rgb('#e8c1ad'))
    rect(d, cam, -900, 1500, 2000, 2900, rgb('#b6865f'))
    facet(d, cam, [(560, 300), (960, 300), (960, 760), (560, 760)], rgb('#f3e7d3'), 0.04)
    facet(d, cam, [(590, 330), (930, 330), (930, 730), (590, 730)], rgb('#9fd0e6'), 0.05)
    rect(d, cam, 755, 330, 765, 730, rgb('#f3e7d3'))
    facet(d, cam, [(40, 520), (330, 520), (330, 1500), (40, 1500)], rgb('#6a8f9a'), 0.05)
    ell(d, cam, 290, 1030, 14, 14, rgb('#e8c25a'))
    facet(d, cam, [(-200, 1150), (500, 1150), (520, 1500), (-220, 1500)], rgb('#3f8f86'), 0.08)


def set_dentist(d, cam):
    rect(d, cam, -900, -900, 2000, 1500, rgb('#cfe5d8'))
    rect(d, cam, -900, 1500, 2000, 2900, rgb('#9aa7b8'))
    facet(d, cam, [(260, 250), (820, 250), (820, 420), (260, 420)], rgb('#ffffff'), 0.03)
    d.text(cam.P(540, 335), 'DENTAL', font=ImageFont.truetype(FONT_PATH, int(cam.L(100))),
           fill=rgb('#2f7d8c'), anchor='mm')
    ell(d, cam, 540, 545, 70, 70, rgb('#ffffff'))
    facet(d, cam, [(510, 500), (570, 500), (585, 560), (555, 600), (540, 575), (525, 600), (495, 560)], rgb('#cfe5d8'), 0.0)


def counter(d, cam):
    facet(d, cam, [(560, 1180), (1160, 1180), (1160, 1520), (560, 1520)], rgb('#f0e2c6'), 0.06)
    rect(d, cam, 560, 1180, 1160, 1215, rgb('#d9c49e'))


def set_chair(d, cam):
    rect(d, cam, -900, -900, 2000, 1500, rgb('#d6e3f0'))
    rect(d, cam, -900, 1500, 2000, 2900, rgb('#8fa3b4'))
    bar(d, cam, 640, 260, 600, 26, 0.25, rgb('#b0b8c4'))
    ell(d, cam, 380, 220, 90, 60, rgb('#fff6c8'))
    facet(d, cam, [(170, 760), (530, 760), (560, 1520), (140, 1520)], rgb('#d26c8c'), 0.1)


def chair_front(d, cam):
    facet(d, cam, [(120, 1220), (600, 1220), (620, 1420), (100, 1420)], rgb('#d26c8c'), 0.1)
    rect(d, cam, 320, 1420, 400, 1600, rgb('#8b95a3'))


def set_bath(d, cam):
    rect(d, cam, -900, -900, 2000, 2900, rgb('#e5eef0'))
    for x in range(-900, 2000, 120):
        rect(d, cam, x, -900, x + 4, 2900, rgb('#c9d6da'))
    for y in range(-900, 2900, 120):
        rect(d, cam, -900, y, 2000, y + 4, rgb('#c9d6da'))


def mirror_frame(d, cam):
    for (a, b, c_, e) in ((-900, -900, 2000, 170), (-900, 1640, 2000, 2900), (-900, -900, 40, 2900), (1040, -900, 2000, 2900)):
        rect(d, cam, a, b, c_, e, rgb('#e5eef0'))
    for (a, b, c_, e) in ((40, 170, 1040, 200), (40, 1610, 1040, 1640), (40, 170, 70, 1640), (1010, 170, 1040, 1640)):
        rect(d, cam, a, b, c_, e, rgb('#b6a28a'))
    facet(d, cam, [(-100, 1640), (1180, 1640), (1180, 1900), (-100, 1900)], rgb('#f6f6f2'), 0.04)


# ------------------------------------------------------------------ shots
def env_at(L, t):
    i = int((t - L['start']) * 30)
    return clamp(L['env'][i] / 0.12) if 0 <= i < len(L['env']) else 0.0


def blink(t, seed):
    return ((t + seed * 0.37) % 3.3) < 0.12


# ------------------------------------------------------------------ goose story
CAST['uncle'] = dict(skin='#d79a72', shirt='#b8463c', pants='#4a5a78', hair='bald', hcol='#6b4a3a', seed=13, mustache=True)
CAST['mgr'] = dict(skin='#a86d48', shirt='#f2f2ee', pants='#30364a', hair='flat', hcol='#221816', seed=17, glasses=True, vest='#c8382f')


def goose(d, cam, x, y, s=1.0, face=1, peck=0.0, honk=0.0, flap=0.0, t=0.0, look_cam=False, ma=False):
    """y = feet. face 1 = looking right."""
    S = lambda v: v * s
    f = face
    wob = math.sin(t * 9) * 4
    for sx in (-1, 1):
        bar(d, cam, x + S(sx * 22), y - S(40), S(10), S(80), 0, rgb('#e89a2c'))
        facet(d, cam, [(x + S(sx * 22 - 28), y), (x + S(sx * 22 + 28), y), (x + S(sx * 22 + 10 * f), y - S(14))], rgb('#e89a2c'), 0.1)
    body = ring(x - S(10 * f), y - S(130), S(120), S(78), 9, 0.04, 21, 0.2)
    facet(d, cam, body, rgb('#f4f1ea'), 0.12)
    # wing (flaps)
    wa = -0.25 - flap * 1.1 * abs(math.sin(t * 25))
    wcx, wcy = x - S(30 * f), y - S(140)
    wing = [(wcx + S(70 * f), wcy - S(10)), (wcx - S(90 * f) * math.cos(wa), wcy + S(90) * math.sin(wa) - S(10)), (wcx - S(40 * f), wcy + S(45))]
    facet(d, cam, wing, rgb('#d9d4ca'), 0.15)
    # tail
    facet(d, cam, [(x - S(115 * f), y - S(150)), (x - S(170 * f), y - S(195)), (x - S(110 * f), y - S(110))], rgb('#cfc9bd'), 0.1)
    # neck
    nb = (x + S(70 * f), y - S(170))
    hx = x + S((110 + 60 * peck) * f); hy = y - S(330) + S(230 * peck) + S(wob * 0.5)
    ang = math.atan2(hy - nb[1], hx - nb[0])
    bar(d, cam, (nb[0] + hx) / 2, (nb[1] + hy) / 2, math.hypot(hx - nb[0], hy - nb[1]) + S(20), S(46), ang, rgb('#2b2a2e'))
    bar(d, cam, nb[0] + (hx - nb[0]) * 0.75, nb[1] + (hy - nb[1]) * 0.75, S(52), S(16), ang + math.pi / 2, (250, 250, 250))
    facet(d, cam, ring(hx, hy, S(44), S(38), 8, 0.05, 23), rgb('#2b2a2e'), 0.15)
    # beak (upper + lower opens on honk)
    bx = hx + S(36 * f)
    facet(d, cam, [(bx, hy - S(12)), (bx + S(62 * f), hy + S(2) - S(6 * honk)), (bx, hy + S(6))], rgb('#ef8a1f'), 0.08)
    facet(d, cam, [(bx, hy + S(6)), (bx + S(52 * f), hy + S(10) + S(26 * honk)), (bx, hy + S(16))], rgb('#d8731a'), 0.08)
    # eye: menacing
    ex = hx + (S(0) if look_cam else S(14 * f))
    ell(d, cam, ex, hy - S(8), S(13), S(13), (250, 250, 245))
    ell(d, cam, ex + (0 if look_cam else S(3 * f)), hy - S(7), S(7), S(7), (10, 10, 10))
    if not ma:
        bar(d, cam, ex, hy - S(24), S(30), S(7), 0.35 * f, (15, 15, 15))  # angry brow line
        return
    # Gerald's mother: grey curls, glasses, pearls
    for i in range(7):
        a = math.pi * (0.95 + 1.1 * i / 6)
        facet(d, cam, ring(hx + S(42 * math.cos(a)), hy - S(12) + S(38 * math.sin(a)), S(21), S(20), 7, 0.1, i), rgb('#c9c6d2'), 0.15)
    for gx in (ex - S(3 * f), ex + S(36 * f)):
        d.ellipse([cam.P(gx - S(19), hy - S(27)), cam.P(gx + S(19), hy + S(11))], outline=rgb('#d65a8c'), width=max(1, int(cam.L(S(5)))))
    for i in range(6):
        ell(d, cam, nb[0] - S(30) + S(12 * i) + S(6 * f), nb[1] + S(2) + S(12 * math.sin(math.pi * i / 5)), S(9), S(9), (250, 246, 236))


def cart(d, cam, x, y, s=1.0, front=True):
    S = lambda v: v * s
    g = rgb('#8a97a8')
    if not front:
        facet(d, cam, [(x - S(170), y - S(330)), (x + S(170), y - S(330)), (x + S(140), y - S(130)), (x - S(140), y - S(130))], rgb('#cdd5df'), 0.03)
        return
    for i in range(7):
        xx = x - S(170) + S(340) * i / 6
        bar(d, cam, xx - S(30) * (i / 6 - 0.5), y - S(230), S(8), S(200), 0, g)
    for j in range(4):
        yy = y - S(330) + S(200) * j / 3
        bar(d, cam, x, yy, S(340 - 60 * j / 3), S(8), 0, g)
    bar(d, cam, x - S(150), y - S(70), S(8), S(130), 0.2, g); bar(d, cam, x + S(150), y - S(70), S(8), S(130), -0.2, g)
    bar(d, cam, x, y - S(130), S(300), S(10), 0, g)
    for sx in (-1, 1):
        ell(d, cam, x + S(sx * 130), y - S(10), S(22), S(22), (40, 40, 44))


def set_store(d, cam):
    rect(d, cam, -900, -900, 2000, 1500, rgb('#f1ead9'))
    rect(d, cam, -900, 1500, 2000, 2900, rgb('#c9c2b4'))
    for x in range(-900, 2000, 140):
        rect(d, cam, x, 1500, x + 4, 2900, rgb('#b9b2a4'))
    cols = ['#e2574c', '#f2b93b', '#4fa58f', '#5b8fd6', '#d65a8c', '#f08a3c']
    for sx0 in (-700, 1150):
        rect(d, cam, sx0, 300, sx0 + 600, 1500, rgb('#d9d2c3'))
        for row in range(5):
            yy = 380 + row * 220
            rect(d, cam, sx0, yy + 150, sx0 + 600, yy + 170, rgb('#a89f8d'))
            for k in range(6):
                c = rgb(cols[(row * 3 + k + (sx0 > 0)) % 6])
                facet(d, cam, [(sx0 + 15 + k * 98, yy + 40), (sx0 + 95 + k * 98, yy + 40), (sx0 + 95 + k * 98, yy + 150), (sx0 + 15 + k * 98, yy + 150)], c, 0.08)
    facet(d, cam, [(-100, 1000), (1180, 1000), (1180, 1500), (-100, 1500)], rgb('#e4dccb'), 0.02)
    facet(d, cam, [(140, 120), (940, 120), (940, 300), (140, 300)], rgb('#2f7d4c'), 0.04)
    d.text(cam.P(540, 210), 'FRESH MART', font=FONT.font_variant(size=int(cam.L(95))), fill=(255, 255, 255), anchor='mm')


def set_entrance(d, cam, open_=0.0):
    rect(d, cam, -900, -900, 2000, 1500, rgb('#c8b49a'))
    rect(d, cam, -900, 1500, 2000, 2900, rgb('#9c9a94'))
    facet(d, cam, [(140, 250), (940, 250), (940, 430), (140, 430)], rgb('#2f7d4c'), 0.04)
    d.text(cam.P(540, 340), 'FRESH MART', font=FONT.font_variant(size=int(cam.L(95))), fill=(255, 255, 255), anchor='mm')
    rect(d, cam, 140, 470, 940, 1500, rgb('#3b4b52'))
    rect(d, cam, 170, 500, 910, 1500, rgb('#f1ead9'))


def doors_front(d, cam, open_):
    w = 370 * (1 - open_)
    for (a, b) in ((170, 170 + w), (910 - w, 910)):
        if b - a > 4:
            rect(d, cam, a, 500, b, 1500, (170, 210, 225))
            rect(d, cam, a, 500, a + 10, 1500, rgb('#5c6b72')); rect(d, cam, b - 10, 500, b, 1500, rgb('#5c6b72'))


def sample_table(d, cam, n):
    facet(d, cam, [(260, 1180), (900, 1180), (900, 1240), (260, 1240)], rgb('#eeeeea'), 0.03)
    rect(d, cam, 300, 1240, 320, 1520, (120, 120, 125)); rect(d, cam, 840, 1240, 860, 1520, (120, 120, 125))
    for i in range(n):
        ell(d, cam, 420 + i * 60, 1160, 22, 14, rgb('#e8b45a'))
        bar(d, cam, 420 + i * 60, 1128, 4, 40, 0, (230, 210, 170))
    d.text(cam.P(580, 1300), 'FREE SAMPLES', font=FONT.font_variant(size=int(cam.L(40))), fill=rgb('#c8382f'), anchor='mm')


def tv(d, cam, x, y, poop=0.0, w=520, h=320):
    facet(d, cam, [(x - w / 2, y - h), (x + w / 2, y - h), (x + w / 2, y), (x - w / 2, y)], (30, 30, 34), 0.05)
    facet(d, cam, [(x - w / 2 + 18, y - h + 18), (x + w / 2 - 18, y - h + 18), (x + w / 2 - 18, y - 18), (x - w / 2 + 18, y - 18)], rgb('#3d7fd0'), 0.18)
    if poop > 0:
        for i, (dx, r) in enumerate(((0, 44), (0, 32), (0, 20))):
            if poop > i / 3:
                facet(d, cam, ring(x + 60 + dx, y - h - 20 - i * 34, r * 1.3, r, 7, 0.1, 30 + i), rgb('#6b4a2a'), 0.15)


def extra_face(d, cam, who, hcx, hcy, s, skin):
    c = CAST[who]; S = lambda v: v * s
    if c.get('mustache'):
        facet(d, cam, [(hcx - S(55), hcy + S(52)), (hcx, hcy + S(38)), (hcx + S(55), hcy + S(52)), (hcx + S(40), hcy + S(62)), (hcx - S(40), hcy + S(62))], rgb('#5a3a2a'), 0.15)
    if c.get('glasses'):
        for sx in (-1, 1):
            d.rectangle([cam.P(hcx + sx * S(44) - S(38), hcy - S(58)), cam.P(hcx + sx * S(44) + S(38), hcy + S(20))], outline=(20, 20, 20), width=int(cam.L(S(9))))
        bar(d, cam, hcx, hcy - S(24), S(20), S(8), 0, (20, 20, 20))


CAST['cashier'] = dict(skin='#e0a882', shirt='#6aa84f', pants='#3a3550', hair='bun', hcol='#7a3a24', seed=19, vest='#2f6b3a')


def gy(foot, s, z, at=820):
    return foot - 330 * s + (960 - at) / z


def wtime(L, word):
    for w, a, b in L['words']:
        if w == word:
            return a
    return L['end']


def gun(d, cam, x, y, s=1.0, f=1):
    S = lambda v: v * s
    g = (45, 47, 52)
    facet(d, cam, [(x, y - S(20)), (x + S(150 * f), y - S(20)), (x + S(150 * f), y + S(15)), (x, y + S(15))], g, 0.1)
    facet(d, cam, [(x + S(5 * f), y + S(15)), (x + S(45 * f), y + S(15)), (x + S(30 * f), y + S(85)), (x - S(10 * f), y + S(80))], g, 0.1)


def bang(d, cam, x, y, k):
    pts = []
    for i in range(16):
        r = (120 if i % 2 == 0 else 50) * (0.6 + 0.6 * k)
        a = 2 * math.pi * i / 16
        pts.append(cam.P(x + r * math.cos(a), y + r * math.sin(a)))
    d.polygon(pts, fill=(255, 214, 10))


def register_set(d, cam):
    set_store(d, cam)
    facet(d, cam, [(-200, 1250), (1300, 1250), (1300, 1600), (-200, 1600)], rgb('#3c4a5a'), 0.04)
    rect(d, cam, -200, 1250, 1300, 1280, rgb('#2a3440'))


def register_front(d, cam):
    facet(d, cam, [(-200, 1280), (1300, 1280), (1300, 1700), (-200, 1700)], rgb('#566778'), 0.04)
    facet(d, cam, [(1100, 1100), (1300, 1100), (1320, 1250), (1080, 1250)], rgb('#2a2d33'), 0.1)
    facet(d, cam, [(1115, 1115), (1285, 1115), (1285, 1180), (1115, 1180)], rgb('#7fe3a0'), 0.05)


def beer(d, cam, x, y, s=1.0):
    S = lambda v: v * s
    facet(d, cam, [(x - S(130), y - S(120)), (x + S(130), y - S(120)), (x + S(130), y), (x - S(130), y)], rgb('#2f6fd6'), 0.08)
    rect(d, cam, x - S(130), y - S(80), x + S(130), y - S(50), (255, 255, 255))
    d.text(cam.P(x, y - S(65)), '30 PACK', font=FONT.font_variant(size=max(8, int(cam.L(S(26))))), fill=rgb('#2f6fd6'), anchor='mm')


def gshot(d, L, t, p, m):
    sid = L['shot']; push = 1 + 0.05 * p
    if sid == 'g_uncle_cu':
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        cam = Cam(540, fy(1900, 1.25, 2.3), 2.3 * push, sh); set_entrance(d, cam); doors_front(d, cam, 0)
        character(d, cam, 'uncle', 540, 1900, 1.25, 0.0, 'angry', 0, blink(t, 1), t)
    elif sid == 'g_goose_open':
        z = 2.5 + 0.5 * ease(p)
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        cam = Cam(600, gy(1700, 1.0, z), z, sh); set_entrance(d, cam); doors_front(d, cam, 0)
        goose(d, cam, 520, 1700, 1.0, 1, 0, honk=0.5 * abs(math.sin(t * 6)), t=t, look_cam=True)
    elif sid == 'g_goose_reveal':
        hit = t >= wtime(L, 'goose.')
        z = 3.4 if hit else 2.5
        cam = Cam(600, gy(1700, 1.0, z), z, (math.sin(t * 70) * 10, 0) if hit else (0, 0)); set_entrance(d, cam); doors_front(d, cam, 0)
        goose(d, cam, 520, 1700, 1.0, 1, 0, honk=0.9 if hit else 0, t=t, look_cam=hit)
    elif sid == 'g_doors_gerald':
        if t < wtime(L, 'he'):
            q = clamp(p * 1.8)
            cam = Cam(500, 1350, 1.8); op = ease(q * 2)
            set_entrance(d, cam)
            character(d, cam, 'uncle', 380 + 160 * q, 1760, 0.95, 0.5, 'neutral', 0, blink(t, 1), t)
            goose(d, cam, 140 + 200 * q, 1790, 0.7, 1, peck=0.3 * abs(math.sin(t * 5)), t=t)
            doors_front(d, cam, op)
        else:
            cam = Cam(690, gy(1580, 0.75, 2.3, 760), 2.3 * push); set_store(d, cam)
            cart(d, cam, 690, 1800, 1.0, front=False)
            goose(d, cam, 690, 1580, 0.75, 1, t=t, look_cam=True)
            cart(d, cam, 690, 1800, 1.0)
            facet(d, cam, [(580, 1560), (800, 1560), (800, 1640), (580, 1640)], (255, 255, 255), 0.02)
            d.text(cam.P(690, 1600), 'GERALD', font=FONT.font_variant(size=int(cam.L(38))), fill=rgb('#c8382f'), anchor='mm')
    elif sid == 'g_register':
        cam = Cam(540, 1080, 1.2 * push); register_set(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.6, 'neutral', 0, blink(t, 3), t)
        register_front(d, cam)
        goose(d, cam, 300, 1300, 0.95, 1, t=t)
        beer(d, cam, 360, 1290, 1.0)
    elif sid == 'g_cashier_two':
        cam = Cam(600, 1000, 1.7 * push); register_set(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.6, 'sus', 0, blink(t, 3), t)
        register_front(d, cam)
        goose(d, cam, 330, 1300, 0.95, 1, t=t)
        beer(d, cam, 390, 1290, 1.0)
    elif sid == 'g_cashier_cu':
        late = t >= wtime(L, "You're")
        cam = Cam(820, fy(1500, 0.95, 2.6 if not late else 3.1), (2.6 if not late else 3.1) * push); register_set(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.4, 'angry' if late else 'sus', m, blink(t, 3), t)
        register_front(d, cam)
    elif sid == 'g_shoot':
        tg, ts = wtime(L, 'gun'), wtime(L, 'shoots')
        if t < ts:
            # gun reveal: close on Gerald, gun rises
            k = ease((t - tg + 0.2) / 0.3)
            cam = Cam(420, gy(1300, 0.95, 2.4, 760), 2.4 * push); register_set(d, cam)
            goose(d, cam, 330, 1300, 0.95, 1, t=t, look_cam=True)
            if k > 0:
                gun(d, cam, 420, 1170 + 120 * (1 - k), 0.9, 1)
            register_front(d, cam)
        else:
            k = clamp((t - ts) / 0.35)
            sh = (math.sin(t * 80) * 22 * (1 - k), math.cos(t * 70) * 14 * (1 - k))
            cam = Cam(560, 1050, 1.5, sh); register_set(d, cam)
            if k < 0.5:
                character(d, cam, 'cashier', 820 + 120 * k, 1500, 0.95, -0.4, 'shock', 0, False, t)
            else:  # knocked back behind counter, legs up (slapstick)
                for sx in (-1, 1):
                    bar(d, cam, 900 + sx * 40, 1160, 50, 240, sx * 0.25, rgb(CAST['cashier']['pants']))
                    ell(d, cam, 900 + sx * 70, 1040, 40, 24, INK)
            register_front(d, cam)
            goose(d, cam, 330, 1300, 0.95, 1, t=t)
            beer(d, cam, 360, 1290, 1.0)
            gun(d, cam, 420, 1170, 0.9, 1)
            if k < 0.6:
                bang(d, cam, 590, 1170, k)
                d.text(cam.P(590, 1000), 'BANG!', font=FONT.font_variant(size=int(cam.L(90))), fill=(255, 255, 255), anchor='mm',
                       stroke_width=int(cam.L(8)), stroke_fill=(0, 0, 0))
    elif sid == 'g_banned':
        cam = Cam(540, fy(1900, 1.2, 1.7, 760), 1.7 * push); set_entrance(d, cam); doors_front(d, cam, 0)
        facet(d, cam, [(560, 1000), (840, 1000), (840, 1300), (560, 1300)], (255, 255, 255), 0.02)
        d.text(cam.P(700, 1060), 'BANNED', font=FONT.font_variant(size=int(cam.L(52))), fill=rgb('#c8382f'), anchor='mm')
        goose(d, cam, 690, 1290, 0.32, 1, t=0, look_cam=True)
        character(d, cam, 'uncle', 400, 1900, 1.2, 0.3, 'deadpan', 0, blink(t, 1), t)
    elif sid == 'g_outro':
        z = 2.4 + 1.0 * ease(p)
        cam = Cam(560, gy(1600, 1.0, z), z); set_store(d, cam)
        goose(d, cam, 480, 1600, 1.0, 1, t=t, look_cam=True)
        gun(d, cam, 560, 1480, 1.0, 1)
    return cam


def magnum_box(d, cam, x0=1000, y0=850, k=1.0):
    facet(d, cam, [(x0, y0), (x0 + 220, y0), (x0 + 220, y0 + 150), (x0, y0 + 150)], (22, 22, 24), 0.12)
    rect(d, cam, x0, y0 + 40, x0 + 220, y0 + 50, (212, 175, 55))
    d.text(cam.P(x0 + 110, y0 + 90), 'XXL', font=FONT.font_variant(size=max(8, int(cam.L(60)))), fill=(212, 175, 55), anchor='mm')
    facet(d, cam, [(x0 + 20, y0 - 75), (x0 + 200, y0 - 75), (x0 + 200, y0 - 5), (x0 + 20, y0 - 5)], (255, 236, 120), 0.03)
    for i, line in enumerate(('DO NOT GIVE', 'TO GOOSE')):
        d.text(cam.P(x0 + 110, y0 - 58 + i * 32), line, font=FONT.font_variant(size=max(8, int(cam.L(24)))), fill=(200, 40, 40), anchor='mm')


def cregister(d, cam):
    register_set(d, cam)
    magnum_box(d, cam)


def cshot(d, L, t, p, m):
    sid = L['shot']; push = 1 + 0.05 * p
    if sid == 'c_walkin':
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        cam = Cam(480, 1420, 2.0 * push, sh); set_entrance(d, cam)
        x = 150 + 520 * p
        goose(d, cam, x, 1760 - abs(math.sin(t * 9)) * 18, 0.95, 1, honk=m, t=t, look_cam=p > 0.7)
        doors_front(d, cam, ease(p * 2.5))
    elif sid == 'c_gerald_cu':
        cam = Cam(600, gy(1700, 1.0, 3.0), 3.0 * push); set_store(d, cam)
        goose(d, cam, 520, 1700, 1.0, 1, honk=m, t=t, look_cam=True)
    elif sid == 'c_counter':
        cam = Cam(600, 1080, 1.2 * push); cregister(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.6, 'neutral', 0, blink(t, 3), t)
        register_front(d, cam)
        goose(d, cam, 80 + 250 * ease(p * 1.5), 1300 - abs(math.sin(t * 9)) * 12 * (1 - ease(p * 1.5)), 0.95, 1, honk=m, t=t)
    elif sid == 'c_cashier_cu':
        cam = Cam(820, fy(1500, 0.95, 2.7), 2.7 * push); cregister(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.4, 'neutral', m, blink(t, 3), t)
        register_front(d, cam)
    elif sid == 'c_gerald_mad':
        z = 3.0 if p < 0.5 else 3.6
        cam = Cam(450, gy(1300, 0.95, z), z, (math.sin(t * 55) * 9, math.cos(t * 47) * 5)); cregister(d, cam)
        goose(d, cam, 330, 1300, 0.95, 1, honk=m, flap=0.6, t=t, look_cam=True)
        register_front(d, cam)
    elif sid == 'c_cashier_smirk':
        cam = Cam(820, fy(1500, 0.95, 2.7), 2.7 * push); cregister(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.4, 'happy', m, blink(t, 3), t)
        register_front(d, cam)
    elif sid == 'c_jokes':
        z = 3.2 + 0.8 * ease(p)
        cam = Cam(450, gy(1300, 0.95, z), z); cregister(d, cam)
        goose(d, cam, 330, 1300, 0.95, 1, honk=m, t=t, look_cam=True)
        register_front(d, cam)
    elif sid == 'c_attack':
        cam = Cam(720, 1020, 1.9, (math.sin(t * 70) * 16, math.cos(t * 61) * 10)); cregister(d, cam)
        character(d, cam, 'cashier', 840 + 20 * math.sin(t * 20), 1500, 0.95, -0.3, 'panic', m, False, t, arm='raise')
        register_front(d, cam)
        goose(d, cam, 600 + 40 * math.sin(t * 13), 1250 - 60 * abs(math.sin(t * 11)), 0.95, 1, peck=0.5 * abs(math.sin(t * 17)), honk=1.0, flap=1.0, t=t)
        r = random.Random(int(t * 30))
        for i in range(14):
            fx, fy_ = 700 + r.uniform(-260, 260), 950 + r.uniform(-260, 200)
            bar(d, cam, fx, fy_, 46, 16, r.uniform(0, 3.14), (245, 243, 236))
    elif sid == 'c_sees':
        z = 3.0 + 1.0 * ease(p)
        cam = Cam(250, gy(1300, 0.95, z), z); cregister(d, cam)
        goose(d, cam, 330, 1300, 0.95, -1, honk=m, t=t)
        register_front(d, cam)
    elif sid == 'c_box':
        z = 2.6 + 0.6 * ease(p)
        cam = Cam(1110, 880, z); cregister(d, cam)
    elif sid == 'c_lock':
        if p < 0.5:
            cam = Cam(445, 1300 - 330 * 0.95 + 20, 5.0); cregister(d, cam)
            goose(d, cam, 330, 1300, 0.95, 1, t=t, look_cam=True)
        else:
            cam = Cam(820, 1500 - 500 * 0.95 - 20, 4.2); cregister(d, cam)
            character(d, cam, 'cashier', 820, 1500, 0.95, -0.6, 'sus', 0, False, t)
    elif sid == 'c_mybad':
        cam = Cam(820, fy(1500, 0.95, 2.9), 2.9 * push); cregister(d, cam)
        character(d, cam, 'cashier', 820, 1500, 0.95, -0.4, 'sheepish', m, blink(t, 3), t)
        register_front(d, cam)
    return cam


CAST['cop'] = dict(skin='#e8b48c', shirt='#2c3e70', pants='#24304f', hair='cap', hcol='#1f2a4a', seed=29, mustache=True, badge=True)


def set_town(d, cam, t, sky='#a9d8ee'):
    rect(d, cam, -1500, -1500, 2600, 1250, rgb(sky))
    cols = ['#d98c5f', '#c95b4f', '#e8c27a', '#7fa8c9', '#9bc48a', '#d6a3c2', '#b9885c']
    x = -1500; i = 0
    while x < 2600:
        w = 260 + (i * 97) % 180; h = 500 + (i * 173) % 450
        c = rgb(cols[i % len(cols)])
        facet(d, cam, [(x, 1250 - h), (x + w, 1250 - h), (x + w, 1250), (x, 1250)], c, 0.06)
        for wy in range(1250 - h + 60, 1150, 130):
            for wx in range(x + 40, x + w - 60, 90):
                rect(d, cam, wx, wy, wx + 50, wy + 70, (250, 240, 200) if (wx + wy) % 3 else (120, 150, 180))
        if i == 4:
            facet(d, cam, [(x + 20, 1250 - h - 90), (x + w - 20, 1250 - h - 90), (x + w - 20, 1250 - h), (x + 20, 1250 - h)], (255, 255, 255), 0.02)
            d.text(cam.P(x + w / 2, 1250 - h - 45), 'DONUTS', font=FONT.font_variant(size=max(8, int(cam.L(60)))), fill=rgb('#d65a8c'), anchor='mm')
        x += w + 20; i += 1
    rect(d, cam, -1500, 1250, 2600, 1360, rgb('#c9c3b5'))
    rect(d, cam, -1500, 1360, 2600, 2900, rgb('#4b4f57'))
    for xx in range(-1500, 2600, 260):
        rect(d, cam, xx, 1660, xx + 140, 1680, rgb('#f2c84b'))


def cop_car(d, cam, x, y, s, t):
    S = lambda v: v * s
    facet(d, cam, [(x - S(330), y - S(160)), (x + S(330), y - S(160)), (x + S(340), y - S(40)), (x - S(340), y - S(40))], (30, 30, 34), 0.08)
    facet(d, cam, [(x - S(200), y - S(160)), (x - S(140), y - S(290)), (x + S(150), y - S(290)), (x + S(220), y - S(160))], (245, 245, 245), 0.06)
    rect(d, cam, x - S(120), y - S(270), x + S(130), y - S(175), (150, 190, 215))
    on = int(t * 6) % 2
    rect(d, cam, x - S(90), y - S(325), x, y - S(290), (255, 50, 50) if on else (120, 30, 30))
    rect(d, cam, x, y - S(325), x + S(90), y - S(290), (60, 90, 255) if not on else (30, 40, 120))
    d.text(cam.P(x, y - S(100)), 'POLICE', font=FONT.font_variant(size=max(8, int(cam.L(S(60))))), fill=(255, 255, 255), anchor='mm')
    for sx in (-1, 1):
        ell(d, cam, x + S(sx * 220), y - S(30), S(55), S(55), (20, 20, 22))
        ell(d, cam, x + S(sx * 220), y - S(30), S(24), S(24), (160, 160, 165))


def cart_back(d, cam, x, y):
    for px in (x - 300, x + 280):
        rect(d, cam, px, y - 760, px + 22, y - 200, (40, 40, 44))
    facet(d, cam, [(x - 260, y - 420), (x - 40, y - 420), (x - 40, y - 250), (x - 260, y - 250)], rgb('#c9a66b'), 0.08)  # back seat back
    facet(d, cam, [(x + 20, y - 420), (x + 240, y - 420), (x + 240, y - 250), (x + 20, y - 250)], rgb('#c9a66b'), 0.08)  # front seat back


def cart_front(d, cam, x, y, jet=False, t=0.0):
    facet(d, cam, [(x - 340, y - 270), (x + 330, y - 270), (x + 380, y - 120), (x + 360, y - 60), (x - 340, y - 60)], (245, 245, 240), 0.08)
    rect(d, cam, x - 340, y - 175, x + 360, y - 160, rgb('#2f7d4c'))
    bar(d, cam, x + 300, y - 380, 18, 200, -0.5, (40, 40, 44))
    ell(d, cam, x + 250, y - 460, 50, 18, (40, 40, 44))
    for sx in (-1, 1):
        ell(d, cam, x + sx * 230, y - 50, 62, 62, (20, 20, 22)); ell(d, cam, x + sx * 230, y - 50, 26, 26, (170, 170, 175))
    if jet:
        facet(d, cam, ring(x - 420, y - 200, 110, 70, 8, 0.02, 3), (130, 136, 146), 0.15)
        ell(d, cam, x - 520, y - 200, 40, 60, (40, 40, 44))
        fl = 1 + 0.3 * math.sin(t * 40)
        facet(d, cam, [(x - 530, y - 245), (x - 530 - 260 * fl, y - 200), (x - 530, y - 155)], (255, 150, 40), 0.1)
        facet(d, cam, [(x - 530, y - 225), (x - 530 - 140 * fl, y - 200), (x - 530, y - 175)], (255, 230, 120), 0.05)
    facet(d, cam, [(x - 340, y - 800), (x + 330, y - 800), (x + 350, y - 740), (x - 360, y - 740)], (250, 250, 250), 0.05)


CX, CY = 560, 1820  # golf cart base


def town_scene(d, cam, t, m_g=0.0, m_cop=0.0, m_b=0.0, brenda=False, cop_expr='neutral', g_look=False, b_expr='sheepish', cop=True):
    set_town(d, cam, t)
    cop_car(d, cam, 1000, 1480, 0.95, t)
    cart_back(d, cam, CX, CY)
    if brenda:
        character(d, cam, 'cashier', CX - 150, CY - 120, 0.75, 0.6, b_expr, m_b, blink(t, 3), t, arm='raise', legs=False)
        ell(d, cam, CX - 150 + 115, CY - 120 - 170 - 330 * 0.75 + 220, 22, 36, rgb('#2f6fd6'))
    goose(d, cam, CX + 130, CY - 260, 0.8, -1, honk=m_g, t=t, look_cam=g_look)
    cart_front(d, cam, CX, CY, jet=True, t=t)
    if cop:
        character(d, cam, 'cop', 90, 1950, 1.05, 0.7, cop_expr, m_cop, blink(t, 4), t)


GH = (CX + 130 - 105 * 0.8, CY - 260 - 330 * 0.8)  # goose head approx (facing left)


def tshot(d, L, t, p, m):
    sid = L['shot']; push = 1 + 0.05 * p
    if sid == 't_wide':
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        cam = Cam(560, 1380, 0.8 * push, sh); town_scene(d, cam, t, m_cop=m)
    elif sid in ('t_gerald', 't_gerald_smug'):
        z = 2.8 if sid == 't_gerald' else 3.0 + 0.8 * ease(p)
        cam = Cam(GH[0] - 20, GH[1] + 140 / z, z * push); town_scene(d, cam, t, m_g=m, g_look=True)
    elif sid == 't_gerald_jet':
        if t < next((a for w, a, b in L['words'] if w == 'jet'), 99):
            cam = Cam(GH[0] - 20, GH[1] + 140 / 2.8, 2.8 * push); town_scene(d, cam, t, m_g=m, g_look=True)
        else:
            cam = Cam(CX - 420, CY - 260, 2.0, (math.sin(t * 60) * 8, 0)); town_scene(d, cam, t, m_g=m, cop=False)
    elif sid in ('t_cop', 't_cop_mad', 't_cop_punch'):
        z = {'t_cop': 2.6, 't_cop_mad': 2.9, 't_cop_punch': 3.6}[sid]
        expr = {'t_cop': 'sus', 't_cop_mad': 'angry', 't_cop_punch': 'angry'}[sid]
        cam = Cam(160, fy(1950, 1.05, z), z * (push if sid != 't_cop_punch' else 1)); town_scene(d, cam, t, m_cop=m, cop_expr=expr)
    elif sid == 't_lock':
        if p < 0.5:
            cam = Cam(GH[0] - 10, GH[1] + 15, 5.5); town_scene(d, cam, t, g_look=True)
        else:
            cam = Cam(100, 1950 - 500 * 1.05 - 20, 4.4); town_scene(d, cam, t, cop_expr='sus')
    elif sid == 't_reveal':
        cam = Cam(CX - 150, CY - 120 - 500 * 0.75 + 120, 2.4 * (1 + 0.2 * ease(p))); town_scene(d, cam, t, brenda=True, b_expr='sheepish')
    elif sid == 't_reveal2':
        cam = Cam(400, 1450, 1.2); town_scene(d, cam, t, m_cop=m, brenda=True, cop_expr='shock')
    elif sid == 't_brenda':
        z = 2.8 + 0.4 * ease(p)
        cam = Cam(CX - 150, CY - 120 - 500 * 0.75 + 120 / z * 2, z); town_scene(d, cam, t, m_b=m, brenda=True, b_expr='happy')
    return cam


CAST['judge'] = dict(skin='#c99068', shirt='#1d1d22', pants='#1d1d22', hair='bald', hcol='#e6e6e6', seed=37, glasses=True)
JB = (540, 1230)  # judge foot
GD = (200, 1560)  # gerald foot (standing on chair behind defense table)
BW = (930, 1440)  # brenda foot (witness stand)
CP = (840, 1980)  # cop foot (foreground right)


def set_court(d, cam):
    rect(d, cam, -1500, -1500, 2600, 1450, rgb('#8a5a3a'))
    for x in range(-1500, 2600, 180):
        facet(d, cam, [(x + 10, 300), (x + 170, 300), (x + 170, 1440), (x + 10, 1440)], rgb('#9b6a46'), 0.05)
    rect(d, cam, -1500, 1450, 2600, 2900, rgb('#6e4a32'))
    facet(d, cam, ring(540, 520, 150, 150, 16, 0, 1), rgb('#d9b44a'), 0.08)
    facet(d, cam, ring(540, 520, 115, 115, 16, 0, 2), rgb('#8a5a3a'), 0.05)
    d.text(cam.P(540, 520), 'COURT', font=FONT.font_variant(size=max(8, int(cam.L(46)))), fill=rgb('#d9b44a'), anchor='mm')
    for fx, col in ((170, '#c8382f'), (910, '#2c3e70')):
        rect(d, cam, fx, 300, fx + 10, 1100, (60, 50, 40))
        facet(d, cam, [(fx + 10, 320), (fx + 150, 340), (fx + 150, 520), (fx + 10, 500)], rgb(col), 0.1)


def bench(d, cam):
    facet(d, cam, [(260, 950), (820, 950), (820, 1450), (260, 1450)], rgb('#5e3b24'), 0.06)
    rect(d, cam, 240, 930, 840, 975, rgb('#4a2d1a'))


def witness_box(d, cam):
    facet(d, cam, [(800, 1180), (1120, 1180), (1120, 1470), (800, 1470)], rgb('#5e3b24'), 0.06)
    rect(d, cam, 790, 1165, 1130, 1195, rgb('#4a2d1a'))


def def_table(d, cam):
    facet(d, cam, [(-200, 1580), (520, 1580), (520, 1900), (-200, 1900)], rgb('#6b4228'), 0.06)
    rect(d, cam, -210, 1560, 530, 1600, rgb('#4a2d1a'))
    facet(d, cam, [(330, 1540), (470, 1540), (480, 1565), (320, 1565)], (245, 245, 240), 0.02)


def tie(d, cam, x, y, s, col='#c8382f'):
    facet(d, cam, [(x - 14 * s, y), (x + 14 * s, y), (x + 8 * s, y + 60 * s), (x, y + 75 * s), (x - 8 * s, y + 60 * s)], rgb(col), 0.1)


def court(d, cam, t, m=0.0, who=None, g_look=True, judge_expr='angry', b_expr='angry', cop_expr='angry', gavel=0.0, beer_k=0.0, honk=None):
    set_court(d, cam)
    character(d, cam, 'judge', JB[0], JB[1], 0.95, 0.0, judge_expr, m if who == 'judge' else 0, blink(t, 6), t,
              arm='raise' if gavel > 0 else None, legs=False)
    if gavel > 0:
        hx, hy = JB[0] + 150 * 0.95, JB[1] - 170 * 0.95 - 330 * 0.95 + 80 * gavel
        bar(d, cam, hx, hy - 40, 14, 110, 0.0, rgb('#4a2d1a')); bar(d, cam, hx, hy - 95, 70, 34, 0.0, rgb('#4a2d1a'))
    bench(d, cam)
    character(d, cam, 'cashier', BW[0], BW[1], 0.8, -0.6, b_expr, m if who == 'brenda' else 0, blink(t, 3), t, legs=False)
    witness_box(d, cam)
    gm = (m if who == 'gerald' else 0) if honk is None else honk
    goose(d, cam, GD[0], GD[1], 0.85, 1, honk=gm, t=t, look_cam=g_look)
    tie(d, cam, GD[0] + 110 * 0.85 + 8, GD[1] - 170 * 0.85 - 20, 0.85)
    if beer_k > 0:
        beer(d, cam, GD[0] + 230, GD[1] - 200 * beer_k + 40, 0.9)
    def_table(d, cam)
    if who != 'brenda':
        character(d, cam, 'cop', CP[0], CP[1], 1.0, -0.6, cop_expr, m if who == 'cop' else 0, blink(t, 4), t)


def gcam(z, dx=0):
    hx, hy = GD[0] + 110 * 0.85, GD[1] - 330 * 0.85
    return hx + dx, hy + 140 / z


def kshot(d, L, t, p, m):
    sid = L['shot']; push = 1 + 0.05 * p
    if sid == 'k_open':
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        if p < 0.3:
            cam = Cam(540, 1300, 0.95 * (1 + 0.1 * p), sh)
        elif p < 0.7:
            cam = Cam(JB[0], fy(JB[1], 0.95, 2.4), 2.4)
        else:
            z = 2.6; cam = Cam(*gcam(z), z)
        court(d, cam, t, m, 'judge', judge_expr='angry', g_look=False)
    elif sid in ('k_gerald', 'k_gerald2', 'k_gerald_smug'):
        z = {'k_gerald': 2.8, 'k_gerald2': 2.6, 'k_gerald_smug': 3.4}[sid]
        cam = Cam(*gcam(z), z * push); court(d, cam, t, m, 'gerald')
    elif sid in ('k_judge', 'k_judge2', 'k_end'):
        z = {'k_judge': 2.6, 'k_judge2': 3.0, 'k_end': 2.4 + 0.6 * ease(p)}[sid]
        ex = 'deadpan' if sid == 'k_end' else ('sus' if sid == 'k_judge2' else 'angry')
        cam = Cam(JB[0], fy(JB[1], 0.95, z), z * (push if sid != 'k_end' else 1)); court(d, cam, t, m, 'judge', judge_expr=ex, beer_k=1.0 if sid == 'k_end' else 0)
    elif sid in ('k_brenda', 'k_brenda2'):
        z = 2.7
        cam = Cam(BW[0], fy(BW[1], 0.8, z), z * push, (math.sin(t * 50) * 6, 0) if sid == 'k_brenda' else (0, 0))
        court(d, cam, t, m, 'brenda', b_expr='angry' if sid == 'k_brenda' else 'sheepish')
    elif sid in ('k_cop', 'k_cop_shock'):
        z = 2.4 if sid == 'k_cop' else 3.2
        cam = Cam(CP[0] - 20, fy(CP[1], 1.0, z), z * push); court(d, cam, t, m, 'cop', cop_expr='angry' if sid == 'k_cop' else 'shock')
    elif sid == 'k_gavel':
        k = abs(math.sin(t * 9)) if p < 0.5 else 0.0
        sh = (0, math.sin(t * 50) * 10) if p < 0.45 else (0, 0)
        if p < 0.45:
            cam = Cam(JB[0] + 60, fy(JB[1], 0.95, 2.0), 2.0, sh)
        else:
            cam = Cam(JB[0], fy(JB[1], 0.95, 2.7), 2.7)
        court(d, cam, t, m, 'judge', gavel=max(0.01, k))
    elif sid in ('k_beer', 'k_beer2'):
        z = 2.0 if sid == 'k_beer' else 2.4
        bk = ease(p * 1.2) if sid == 'k_beer' else 1.0
        cam = Cam(GD[0] + 170, GD[1] - 230, z * push); court(d, cam, t, m, 'gerald', beer_k=bk)
    elif sid == 'k_stare':
        cam = Cam(540, 1300, 0.95); court(d, cam, t, beer_k=1.0, judge_expr='shock', b_expr='shock', cop_expr='shock')
    return cam



def phone(d, cam, x, y, s=1.0):
    facet(d, cam, [(x - 28 * s, y - 50 * s), (x + 28 * s, y - 50 * s), (x + 28 * s, y + 50 * s), (x - 28 * s, y + 50 * s)], (25, 25, 30), 0.05)
    rect(d, cam, x - 22 * s, y - 42 * s, x + 22 * s, y + 40 * s, rgb('#ff6b3d'))


def falling(d, cam, t, k, seed=5):
    """products tumbling off the shelves, k = 0..1 progress"""
    cols = ['#e2574c', '#f2b93b', '#4fa58f', '#5b8fd6', '#d65a8c', '#f08a3c']
    r = random.Random(seed)
    for i in range(26):
        x0 = r.choice((r.uniform(-650, -150), r.uniform(1150, 1700))); y0 = r.uniform(380, 1250)
        dl = r.uniform(0, 0.5); kk = clamp((k - dl) / 0.5)
        if kk <= 0:
            continue
        x = x0 + (540 - x0) * 0.35 * kk + r.uniform(-60, 60) * kk; y = y0 + 900 * kk * kk
        a = r.uniform(0, 6) * kk
        bar(d, cam, x, y, 80, 110, a, rgb(cols[i % 6]))


def pile(d, cam, x, top, seed=9):
    cols = ['#e2574c', '#f2b93b', '#4fa58f', '#5b8fd6', '#d65a8c', '#f08a3c', '#2f6fd6']
    r = random.Random(seed)
    for row in range(6):
        yy = top + row * 95
        for i in range(7 + row):
            xx = x - (300 + row * 60) + i * 95 + r.uniform(-20, 20)
            bar(d, cam, xx, yy + r.uniform(-15, 15), 100, 110, r.uniform(-0.5, 0.5), rgb(cols[r.randrange(7)]))
    d.text(cam.P(x + 160, top + 140), '30 PACK', font=FONT.font_variant(size=max(8, int(cam.L(30)))), fill=(255, 255, 255), anchor='mm')


QG = (330, 1300); QB = (820, 1500); QC = (80, 1990)


def qscene(d, cam, t, who=None, m=0.0, b_expr='neutral', g_look=True, cop=False, cop_expr='angry', hop=0.0, flap=0.0,
           ph=False, fall=0.0, gdx=0.0, beer_g=True):
    register_set(d, cam)
    if fall > 0:
        falling(d, cam, t, fall)
    character(d, cam, 'cashier', QB[0], QB[1], 0.95, -0.5, b_expr, m if who == 'brenda' else 0, blink(t, 3), t)
    register_front(d, cam)
    gy_ = QG[1] - hop
    goose(d, cam, QG[0] + gdx, gy_, 0.95, 1, honk=m if who == 'gerald' else 0, flap=flap, t=t, look_cam=g_look)
    if beer_g:
        beer(d, cam, QG[0] + gdx + 230, QG[1] - 10, 0.9)
    if ph:
        phone(d, cam, QG[0] + 170, QG[1] - 330, 1.3)
    if cop:
        character(d, cam, 'cop', QC[0], QC[1], 1.05, 0.6, cop_expr, m if who == 'cop' else 0, blink(t, 4), t)


def qshot(d, L, t, p, m):
    sid = L['shot']; push = 1 + 0.05 * p
    gz = lambda z: Cam(QG[0] + 110, gy(QG[1], 0.95, z), z * push)
    if sid == 'q_wide':
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        cam = Cam(560, 1020, 1.3 * push, sh); qscene(d, cam, t, 'brenda', m, 'sus', g_look=False)
    elif sid == 'q_gerald':
        cam = gz(2.9); qscene(d, cam, t, 'gerald', m)
    elif sid == 'q_gerald_phone':
        cam = Cam(QG[0] + 160, gy(QG[1], 0.95, 2.4), 2.4 * push); qscene(d, cam, t, 'gerald', m, ph=True)
    elif sid in ('q_brenda_sus', 'q_brenda_flat'):
        z = 2.7 if sid == 'q_brenda_sus' else 3.3
        cam = Cam(QB[0], fy(QB[1], 0.95, z), z * push)
        qscene(d, cam, t, 'brenda', m, 'sus' if sid == 'q_brenda_sus' else 'deadpan')
    elif sid == 'q_jump':
        hop = abs(math.sin(t * 13)) * 90
        cam = Cam(560, 1020, 1.35, (math.sin(t * 50) * 6, math.cos(t * 43) * 4)); qscene(d, cam, t, hop=hop, flap=1.0, b_expr='deadpan', g_look=False)
    elif sid == 'q_gerald_flap':
        cam = Cam(QG[0] + 110, gy(QG[1], 0.95, 2.8), 2.8 * push, (math.sin(t * 40) * 5, 0)); qscene(d, cam, t, 'gerald', m, flap=0.7)
    elif sid == 'q_cop':
        sh = (math.sin(t * 60) * 12 * clamp(1 - (t - L['start']) / 0.3), 0)
        cam = Cam(QC[0] + 60, fy(QC[1], 1.05, 2.5), 2.5 * push, sh); qscene(d, cam, t, 'cop', m, cop=True)
    elif sid == 'q_gerald_smug':
        z = 3.0 + 0.9 * ease(p)
        cam = gz(z); qscene(d, cam, t, 'gerald', m)
    elif sid == 'q_quake':
        k = ease(p * 1.3); amp = 26 * (0.4 + k)
        cam = Cam(540, 1150, 1.05, (math.sin(t * 70) * amp, math.cos(t * 57) * amp * 0.6))
        if p < 0.5:
            qscene(d, cam, t, b_expr='shock', cop=True, cop_expr='shock', fall=p * 2, flap=1.0, g_look=False)
        else:
            qscene(d, cam, t, b_expr='shock', cop=False, fall=1.0, flap=1.0, g_look=False)
            character(d, cam, 'cop', QC[0], QC[1], 1.05, 0.0, 'shock', 0, False, t)
            pile(d, cam, QC[0], QC[1] - 330)
            if p < 0.75:
                bang(d, cam, QC[0] + 120, QC[1] - 600, (p - 0.5) * 4)
    elif sid == 'q_buried':
        cam = Cam(QC[0] + 80, QC[1] - 520, 2.4 * push, (math.sin(t * 30) * 4, 0)); qscene(d, cam, t, b_expr='shock', fall=1.0, g_look=False)
        character(d, cam, 'cop', QC[0], QC[1], 1.05, 0.3, 'panic', m, blink(t, 4), t)
        pile(d, cam, QC[0], QC[1] - 330)
    elif sid == 'q_leave':
        cam = Cam(560, 1250, 1.05 * (1 + 0.08 * p))
        register_set(d, cam); falling(d, cam, t, 1.0); register_front(d, cam)
        character(d, cam, 'cop', QC[0], QC[1], 1.05, 0.3, 'panic', 0, False, t)
        pile(d, cam, QC[0], QC[1] - 330)
        wx = 260 * ease(p)
        character(d, cam, 'cashier', 720 + wx, 1900, 0.95, -0.2 if p < 0.7 else -0.6, 'happy', m, blink(t, 3), t, arm='raise')
        beer(d, cam, 720 + wx + 150, 1900 - 170 * 0.95 - 340, 0.8)
        goose(d, cam, 380 + wx, 1930 - abs(math.sin(t * 9)) * 14, 0.95, 1, t=t, look_cam=p > 0.6)
        beer(d, cam, 380 + wx + 60, 1920, 1.0)
    return cam


def fy(foot, s, z, at=820):
    return foot - 500 * s + (960 - at) / z


def shot(d, L, t, p):
    """p = progress through the shot 0..1, t = absolute time."""
    sid = L['shot']; m = env_at(L, t)
    push = 1 + 0.05 * p
    if sid == 'apt_roomie_cu':
        sh = (math.sin(t * 60) * 14 * clamp(1 - t / 0.35), 0) if t < 0.35 else (0, 0)
        cam = Cam(640, fy(1900, 1.25, 2.3), 2.3 * push, sh); set_apt(d, cam)
        character(d, cam, 'me', 120, 1900, 1.25, 0.5, 'sus', 0, blink(t, 1), t)
        character(d, cam, 'roomie', 640, 1900, 1.25, -0.2, 'sheepish', 0, blink(t, 2), t, 'missing_left')
    elif sid == 'apt_me_cu':
        cam = Cam(420, fy(1900, 1.25, 2.4), 2.4 * push); set_apt(d, cam)
        character(d, cam, 'roomie', 900, 1900, 1.25, -0.6, 'sheepish', 0, blink(t, 2), t, 'missing_left')
        character(d, cam, 'me', 420, 1900, 1.25, 0.2, 'sus', m, blink(t, 1), t)
    elif sid in ('dentist_wide', 'dentist_recep_two'):
        z, cx, cy = (1.0, 540, 1050) if sid == 'dentist_wide' else (1.7, 660, fy(1700, 1.0, 1.7, 760))
        cam = Cam(cx, cy, z * push); set_dentist(d, cam)
        character(d, cam, 'recep', 860, 1560, 1.0, -0.6, 'happy', 0, blink(t, 3), t)
        counter(d, cam)
        walk = clamp(p * 1.6) if sid == 'dentist_wide' else 1
        character(d, cam, 'roomie', 120 + 180 * walk, 1700, 1.0, 0.4, 'sheepish', 0, blink(t, 2), t, 'missing_left')
        character(d, cam, 'me', 300 + 180 * walk, 1740, 1.05, 0.6, 'neutral', m, blink(t, 1), t)
    elif sid == 'recep_cu':
        cam = Cam(860, fy(1560, 1.0, 2.8), 2.8 * push); set_dentist(d, cam)
        character(d, cam, 'recep', 860, 1560, 1.0, -0.3, 'happy', m, blink(t, 3), t, arm='point')
        counter(d, cam)
    elif sid == 'me_shock_cu':
        z = 3.4 if p > 0.25 else 2.7
        cam = Cam(480, fy(1740, 1.05, z), z); set_dentist(d, cam)
        character(d, cam, 'me', 480, 1740, 1.05, 0.0, 'shock', m, False, t)
    elif sid == 'chair_sneeze':
        cam = Cam(520, fy(1560, 1.0, 1.25, 700), 1.25 * push); set_chair(d, cam)
        sn = ease((p - 0.45) / 0.15) * (1 - ease((p - 0.8) / 0.2))
        character(d, cam, 'roomie', 350, 1560, 1.0, 0.3, 'shock' if sn > 0.3 else 'neutral', 0, blink(t, 2), t, bib=True, sneeze=sn, legs=False)
        chair_front(d, cam)
        character(d, cam, 'hyg', 800, 1700, 1.05, -0.6, 'shock' if sn > 0.3 else 'neutral', 0, blink(t, 5), t, arm='raise', tool=True)
    elif sid == 'hyg_cu':
        cam = Cam(760, fy(1700, 1.05, 2.4), 2.4 * push, (math.sin(t * 45) * 6, 0)); set_chair(d, cam)
        character(d, cam, 'roomie', 350, 1560, 1.0, 0.4, 'shock', 0, False, t, 'missing_left', bib=True, legs=False)
        chair_front(d, cam)
        character(d, cam, 'hyg', 800, 1700, 1.05, -0.5, 'panic', 0, blink(t, 5), t, arm='raise', tool=True)
    elif sid in ('mirror_wide', 'mirror_cu'):
        z = 1.5 if sid == 'mirror_wide' else 2.5
        cy = fy(1980, 1.2, z, 760 if sid == 'mirror_wide' else 820)
        cam = Cam(540, cy, z * push); set_bath(d, cam)
        br = 'missing_left' if (sid == 'mirror_wide') else 'sharpie'
        character(d, cam, 'roomie', 540, 1980, 1.2, 0.0, 'deadpan', 0, blink(t, 2), t, br, arm='brow')
        mirror_frame(d, cam)
    elif sid in ('roomie_deadpan', 'roomie_deadpan2'):
        z = 2.5 if sid == 'roomie_deadpan' else 3.4
        cam = Cam(600, fy(1900, 1.25, z), z * push); set_apt(d, cam)
        character(d, cam, 'roomie', 600, 1900, 1.25, 0.0, 'deadpan', 0, False, t, 'sharpie')
    elif sid.startswith('q_'):
        return qshot(d, L, t, p, m)
    elif sid.startswith('k_'):
        return kshot(d, L, t, p, m)
    elif sid.startswith('t_'):
        return tshot(d, L, t, p, m)
    elif sid.startswith('c_'):
        return cshot(d, L, t, p, m)
    elif sid.startswith('g_'):
        return gshot(d, L, t, p, m)
    elif sid == 'me_outro':
        cam = Cam(520, fy(1900, 1.25, 2.0), 2.0 * push); set_apt(d, cam)
        character(d, cam, 'me', 520, 1900, 1.25, 0.0, 'happy', m, blink(t, 1), t, arm='point')
    return cam

