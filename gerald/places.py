"""Extra places for Gerald skits. A skit picks one with "place": "office" (see PLACES at the bottom).

Each place has a back (behind the cast) and a front (furniture that hides their legs), plus where people stand.
"""
import math

from .draw import FONT, bar, ell, facet, rect, rgb, ring, set_town


def text(d, cam, x, y, s, size, col):
    d.text(cam.P(x, y), s, font=FONT.font_variant(size=max(8, int(cam.L(size)))), fill=rgb(col), anchor='mm')


def room(d, cam, wall, stripe, floor, skirting):
    rect(d, cam, -1500, -1500, 2600, 1500, rgb(wall))
    for x in range(-1500, 2600, 160):
        rect(d, cam, x, -1500, x + 6, 1500, rgb(stripe))
    rect(d, cam, -1500, 1500, 2600, 2900, rgb(floor))
    rect(d, cam, -1500, 1475, 2600, 1505, rgb(skirting))


def sign(d, cam, words, x=540, y=530, bg='#2c3e70', fg='#ffffff', size=90):
    w = max(300, len(words) * size * 0.68 + 90)
    facet(d, cam, [(x - w / 2, y - 80), (x + w / 2, y - 80), (x + w / 2, y + 80), (x - w / 2, y + 80)], rgb(bg), 0.04)
    text(d, cam, x, y, words, size, fg)


def plant(d, cam, x, y):
    facet(d, cam, [(x - 60, y - 120), (x + 60, y - 120), (x + 42, y), (x - 42, y)], rgb('#c9714a'), 0.1)
    for i in range(7):
        a = math.pi * (0.1 + 0.8 * i / 6)
        bar(d, cam, x - 75 * math.cos(a), y - 130 - 95 * math.sin(a), 210, 34, math.pi + a, rgb('#3f8f5a' if i % 2 else '#4fa56b'))


# ------------------------------------------------------------------ office
def office_back(d, cam, t, words):
    room(d, cam, '#cfd9e2', '#c4cfd9', '#7f8a99', '#aab5c1')
    sign(d, cam, words or 'HUMAN RESOURCES', size=70)
    for x in (-60, 860):   # certificates and a cat poster
        facet(d, cam, [(x, 560), (x + 260, 560), (x + 260, 800), (x, 800)], rgb('#ffffff'), 0.02)
        rect(d, cam, x + 40, 620, x + 220, 640, rgb('#8fa3b4')); rect(d, cam, x + 40, 670, x + 190, 685, rgb('#c4cfd9'))
    plant(d, cam, 60, 1500)
    facet(d, cam, [(170, 1290), (430, 1290), (430, 1560), (170, 1560)], rgb('#3f6f8f'), 0.06)   # visitor chair


def office_front(d, cam, t):
    rect(d, cam, 185, 1555, 420, 1590, rgb('#355f7b'))
    for x in (200, 385):
        rect(d, cam, x, 1590, x + 20, 1760, rgb('#3b3f4a'))
    facet(d, cam, [(560, 1500), (1500, 1500), (1500, 1900), (590, 1900)], rgb('#a5744c'), 0.06)
    rect(d, cam, 535, 1475, 1520, 1515, rgb('#8a5c3a'))
    facet(d, cam, [(600, 1440), (750, 1440), (765, 1475), (590, 1475)], rgb('#f7f6f0'), 0.02)   # the CV


# ------------------------------------------------------------------ restaurant
def restaurant_back(d, cam, t, words):
    room(d, cam, '#7b2f3a', '#712a34', '#4a3230', '#c9a14f')
    sign(d, cam, words or 'CHEZ MARCEL', bg='#33181d', fg='#e8c25a', size=80)
    for x in (80, 1000):
        rect(d, cam, x - 4, 480, x + 4, 620, rgb('#c9a14f'))
        facet(d, cam, [(x - 45, 620), (x + 45, 620), (x + 75, 720), (x - 75, 720)], rgb('#f6dc9a'), 0.05)
    facet(d, cam, [(140, 1150), (460, 1150), (460, 1600), (140, 1600)], rgb('#3a2226'), 0.08)


def restaurant_front(d, cam, t):
    facet(d, cam, [(40, 1500), (640, 1500), (680, 1960), (0, 1960)], rgb('#f4efe6'), 0.05)
    ell(d, cam, 340, 1500, 310, 34, rgb('#ffffff'))
    ell(d, cam, 380, 1494, 100, 14, rgb('#dfe5ea'))
    rect(d, cam, 172, 1410, 192, 1490, rgb('#f7f0dc'))
    fl = 1 + 0.15 * math.sin(t * 11)
    facet(d, cam, [(170, 1408), (194, 1408), (182, 1408 - 44 * fl)], (255, 180, 60), 0.1)


# ------------------------------------------------------------------ airplane cabin
def plane_back(d, cam, t, words):
    rect(d, cam, -1500, -1500, 2600, 2900, rgb('#dfe6ec'))
    facet(d, cam, [(-1500, 300), (2600, 300), (2600, 620), (-1500, 620)], rgb('#f3f6f8'), 0.03)   # lockers
    for x in range(-1400, 2600, 420):
        rect(d, cam, x, 310, x + 6, 610, rgb('#c6d0d9'))
        bar(d, cam, x + 210, 585, 90, 14, 0, rgb('#a9b5c0'))
    for i, x in enumerate(range(-1300, 2500, 330)):
        facet(d, cam, ring(x, 900, 96, 125, 14, 0, 1), rgb('#b9c5cf'), 0.03)
        facet(d, cam, ring(x, 900, 74, 102, 14, 0, 1), rgb('#8cc7ea'), 0.03)
        ell(d, cam, x - 30 + (t * 25 + i * 37) % 60, 940, 34, 14, rgb('#ffffff'))
    sign(d, cam, words or 'EXIT', x=540, y=700, bg='#c8382f', size=70)
    rect(d, cam, -1500, 1640, 2600, 2900, rgb('#5c6f8c'))
    facet(d, cam, [(110, 1080), (450, 1080), (470, 1620), (90, 1620)], rgb('#31588a'), 0.07)   # seat 12A
    facet(d, cam, [(160, 1010), (400, 1010), (415, 1110), (145, 1110)], rgb('#e8edf2'), 0.05)


def plane_front(d, cam, t):
    facet(d, cam, [(60, 1545), (500, 1545), (510, 1660), (50, 1660)], rgb('#294a75'), 0.06)
    for x in (30, 480):
        facet(d, cam, [(x, 1400), (x + 50, 1400), (x + 50, 1640), (x, 1640)], rgb('#8b99a8'), 0.06)


# ------------------------------------------------------------------ gym
def gym_back(d, cam, t, words):
    room(d, cam, '#3d4350', '#373d49', '#5a5f69', '#f2b93b')
    sign(d, cam, words or 'BEAST GYM', bg='#f2b93b', fg='#1d1f26', size=90)
    facet(d, cam, [(-300, 520), (1400, 520), (1400, 1120), (-300, 1120)], rgb('#8fa7b8'), 0.05)   # mirror
    for x in (60, 620, 1120):
        facet(d, cam, [(x, 520), (x + 90, 520), (x - 110, 1120), (x - 200, 1120)], rgb('#a5bac8'), 0.02)
    rect(d, cam, 480, 1200, 1500, 1225, rgb('#1d1f26')); rect(d, cam, 480, 1380, 1500, 1405, rgb('#1d1f26'))
    for r, y in enumerate((1170, 1350)):
        for i in range(6):
            x = 560 + i * 160
            bar(d, cam, x, y, 80, 14, 0, rgb('#a9b0ba'))
            for sx in (-1, 1):
                facet(d, cam, ring(x + sx * 42, y, 24, 36, 6, 0, 1), rgb(['#c8382f', '#2f6fb0', '#23252c'][(i + r) % 3]), 0.1)


def gym_front(d, cam, t):   # treadmill under Gerald
    facet(d, cam, [(40, 1560), (560, 1560), (600, 1625), (0, 1625)], rgb('#1d1f26'), 0.06)
    rect(d, cam, 0, 1625, 600, 1665, rgb('#c8382f'))
    bar(d, cam, 545, 1400, 24, 340, 0.15, rgb('#a9b0ba'))
    facet(d, cam, [(500, 1200), (640, 1200), (650, 1265), (490, 1265)], rgb('#1d1f26'), 0.08)


# ------------------------------------------------------------------ church
def church_back(d, cam, t, words):
    room(d, cam, '#e9e2d3', '#dfd6c4', '#8d5b45', '#c9b891')
    cols = ['#d6564c', '#f2b93b', '#4f8fd0', '#4fa56b', '#9a6bc0']
    for k, x in enumerate((-120, 540, 1200)):
        facet(d, cam, [(x - 130, 1000), (x - 130, 420), (x, 250), (x + 130, 420), (x + 130, 1000)], rgb('#b7a67f'), 0.03)
        for r in range(4):
            for c in range(2):
                x0, y0 = x - 112 + c * 116, 430 + r * 142
                facet(d, cam, [(x0, y0), (x0 + 108, y0), (x0 + 108, y0 + 134), (x0, y0 + 134)], rgb(cols[(r * 2 + c + k) % 5]), 0.16)
        facet(d, cam, [(x - 105, 418), (x, 280), (x + 105, 418)], rgb(cols[k]), 0.12)
    for x in (230, 850):
        for i in range(9):
            a = i * 0.7
            facet(d, cam, ring(x + 62 * math.cos(a), 1120 + 48 * math.sin(a), 34, 32, 7, 0.1, i), rgb(['#ffffff', '#f4b8c8', '#f7dde4'][i % 3]), 0.08)
        rect(d, cam, x - 14, 1170, x + 14, 1500, rgb('#f7f3ea'))
    facet(d, cam, [(380, 1500), (700, 1500), (980, 2900), (100, 2900)], rgb('#b23a48'), 0.03)


def church_front(d, cam, t):   # the pew Gerald is standing on
    facet(d, cam, [(-200, 1660), (520, 1660), (520, 1960), (-200, 1960)], rgb('#6b4228'), 0.06)
    rect(d, cam, -220, 1630, 540, 1672, rgb('#4a2d1a'))


# ------------------------------------------------------------------ a car on the move
def car_back(d, cam, t, words):
    from .draw import Cam
    set_town(d, Cam(cam.cx + min(1300, t * 42), cam.cy, cam.z, cam.sh), t)
    for x in (330, 600):
        facet(d, cam, [(x - 130, 1330), (x + 60, 1330), (x + 70, 1700), (x - 120, 1700)], rgb('#3b2f2a'), 0.07)


def car_front(d, cam, t):
    red = rgb('#c8382f')
    facet(d, cam, [(110, 1560), (760, 1560), (800, 1620), (1240, 1650), (1280, 1740), (1270, 1880), (60, 1880), (50, 1640)], red, 0.05)
    rect(d, cam, 60, 1745, 1275, 1762, rgb('#f2f2ee'))
    text(d, cam, 450, 1690, 'STUDENT DRIVER', 62, '#f2c84b')
    bar(d, cam, 775, 1480, 14, 210, -0.42, (40, 40, 44))
    ell(d, cam, 725, 1545, 16, 56, (40, 40, 44))
    ell(d, cam, 1262, 1700, 20, 30, (255, 240, 180))
    for x in (290, 1050):
        ell(d, cam, x, 1885, 92, 92, (24, 24, 27)); ell(d, cam, x, 1885, 44, 44, (170, 170, 175))
        for i in range(5):
            a = t * 9 + i * 2 * math.pi / 5
            bar(d, cam, x + 24 * math.cos(a), 1885 + 24 * math.sin(a), 44, 9, a, (90, 90, 96))


G = (300, 1560, 0.95, 1)   # where Gerald sits: x, feet, size, facing right
# name: (back, front, Gerald, [where the other actors stand, in order of their first line], how many are behind the front)
PLACES = {
    'office': (office_back, office_front, G, [(850, 1790, 0.95, 0), (610, 1990, 1.0, 0), (1010, 2010, 1.0, 0)], 1),
    'restaurant': (restaurant_back, restaurant_front, G, [(800, 1800, 0.95, 0), (1000, 1960, 1.0, 0), (560, 1700, 0.9, 0)], 0),
    'plane': (plane_back, plane_front, G, [(760, 1800, 0.95, 0), (985, 1960, 1.0, 0), (570, 1700, 0.9, 0)], 0),
    'gym': (gym_back, gym_front, G, [(790, 1800, 0.98, 0), (1000, 1960, 0.92, 0), (600, 1700, 0.9, 0)], 0),
    'church': (church_back, church_front, (210, 1650, 0.95, 1), [(540, 1640, 0.9, 0), (770, 1830, 0.95, 0), (1010, 1930, 1.0, 0)], 0),
    'car': (car_back, car_front, (610, 1740, 0.85, 1), [(320, 1880, 0.85, 0), (1010, 1810, 0.85, 0)], 2),
}
