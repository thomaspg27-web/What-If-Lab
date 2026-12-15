"""Satellite globe slide: NASA Blue Marble globe turned to the place, country lit up, arrow + pin.

globe_slide(lat, lon, title, subtitle, w, h, country=None, tag="", brand="") -> PIL.Image
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP_DIR = os.path.join(ROOT, "assets", "map")
FONT = os.path.join(ROOT, "assets", "fonts", "Poppins-ExtraBold.ttf")
YELLOW = (255, 214, 32)
_TEX = None
_COUNTRIES = None


def _tex():
    global _TEX
    if _TEX is None:
        _TEX = np.asarray(Image.open(os.path.join(MAP_DIR, "earth.jpg")).convert("RGB"))
    return _TEX


def countries():
    global _COUNTRIES
    if _COUNTRIES is None:
        _COUNTRIES = json.load(open(os.path.join(MAP_DIR, "countries.json")))
    return _COUNTRIES


def find_country(name):
    n = str(name or "").strip().lower()
    if not n:
        return None
    for c in countries():
        if n in c["names"] or n == c["name"].lower():
            return c
    for c in countries():
        if any(len(n) > 4 and n in x for x in c["names"]):
            return c
    return None


def country_center(c):
    polys = c["coords"] if c["type"] == "MultiPolygon" else [c["coords"]]
    ring = max((p[0] for p in polys), key=len)
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    return (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def _render_globe(lat0, lon0, R, ss=2):
    """Orthographic globe image (RGBA, 2R x 2R), supersampled for smooth edges."""
    tex = _tex()
    th, tw = tex.shape[:2]
    Rs = R * ss
    y, x = np.mgrid[0:2 * Rs, 0:2 * Rs].astype(np.float64)
    nx = (x - Rs + 0.5) / Rs
    ny = -(y - Rs + 0.5) / Rs
    rho2 = nx ** 2 + ny ** 2
    inside = rho2 <= 1.0
    z = np.sqrt(np.clip(1 - rho2, 0, 1))
    p0, l0 = math.radians(lat0), math.radians(lon0)
    lat = np.arcsin(np.clip(z * math.sin(p0) + ny * math.cos(p0), -1, 1))
    lon = l0 + np.arctan2(nx, z * math.cos(p0) - ny * math.sin(p0))
    u = ((lon / (2 * math.pi) + 0.5) % 1.0) * (tw - 1)
    v = (0.5 - lat / math.pi) * (th - 1)
    rgb = tex[v.astype(int).clip(0, th - 1), u.astype(int).clip(0, tw - 1)].astype(np.float64)
    shade = 0.35 + 0.65 * (z ** 0.55)  # darker towards the edge, like a real photo from orbit
    rgb = (rgb * shade[..., None]).clip(0, 255)
    alpha = (inside * 255).astype(np.uint8)
    img = Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")
    return img.resize((2 * R, 2 * R), Image.LANCZOS)


def _project(lat, lon, lat0, lon0, R, cx, cy):
    p, l = math.radians(lat), math.radians(lon)
    p0, l0 = math.radians(lat0), math.radians(lon0)
    cosc = math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(l - l0)
    x = R * math.cos(p) * math.sin(l - l0)
    y = R * (math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(l - l0))
    return cx + x, cy - y, cosc > 0


def _stars(w, h, seed=7):
    img = Image.new("RGB", (w, h), (3, 6, 16))
    d = ImageDraw.Draw(img)
    rnd = random.Random(seed)
    for _ in range(420):
        x, y = rnd.randrange(w), rnd.randrange(h)
        b = rnd.randint(70, 230)
        r = rnd.choice([0, 0, 0, 1])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 15)))
    return img


def globe_slide(lat, lon, title, subtitle, w=1080, h=1350, country=None, tag="", brand=""):
    R = int(w * 0.43)
    cx, cy = w // 2, int(h * 0.60)
    lat0 = max(-45.0, min(45.0, lat * 0.85))  # tilt a little so the place sits above centre
    lon0 = lon
    img = _stars(w, h).convert("RGBA")
    # atmosphere glow
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - R - 26, cy - R - 26, cx + R + 26, cy + R + 26], fill=(70, 150, 255, 120))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
    img.alpha_composite(_render_globe(lat0, lon0, R), (cx - R, cy - R))

    # country lit up
    c = find_country(country) if isinstance(country, str) else country
    if c:
        ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        polys = c["coords"] if c["type"] == "MultiPolygon" else [c["coords"]]
        for poly in polys:
            pts = [_project(p[1], p[0], lat0, lon0, R, cx, cy) for p in poly[0]]
            if sum(1 for p in pts if p[2]) < len(pts) * 0.9 or len(pts) < 3:
                continue
            xy = [(p[0], p[1]) for p in pts]
            od.polygon(xy, fill=YELLOW + (95,))
            od.line(xy + [xy[0]], fill=YELLOW + (255,), width=4)
        img.alpha_composite(ov)

    # pin
    px, py, vis = _project(lat, lon, lat0, lon0, R, cx, cy)
    d = ImageDraw.Draw(img)
    for r, a in ((34, 70), (22, 130)):
        d.ellipse([px - r, py - r, px + r, py + r], outline=YELLOW + (a,), width=5)
    d.ellipse([px - 11, py - 11, px + 11, py + 11], fill=YELLOW, outline=(0, 0, 0), width=3)

    # title block at the top
    big = _font(96 if len(title) <= 14 else 74)
    tw = d.textlength(title.upper(), font=big)
    ty = int(h * 0.075)
    d.text((w / 2 - tw / 2, ty), title.upper(), font=big, fill=(255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0))
    sub = _font(48)
    sw = d.textlength(subtitle.upper(), font=sub)
    sy = ty + big.size + 18
    d.text((w / 2 - sw / 2, sy), subtitle.upper(), font=sub, fill=YELLOW, stroke_width=3, stroke_fill=(0, 0, 0))
    if tag:
        d.text((56, 44), tag, font=_font(48), fill=YELLOW, stroke_width=4, stroke_fill=(0, 0, 0))
    if brand:
        bf = _font(30)
        d.text((w - 56 - d.textlength(brand.upper(), font=bf), 56), brand.upper(), font=bf,
               fill=(220, 220, 220), stroke_width=2, stroke_fill=(0, 0, 0))

    # arrow from under the title down to the pin
    sx, sy0 = w / 2, sy + sub.size + 40
    ang = math.atan2(py - sy0, px - sx)
    stop = 46
    ex, ey = px - stop * math.cos(ang), py - stop * math.sin(ang)
    for width, col in ((22, (0, 0, 0)), (12, YELLOW)):
        d.line([(sx, sy0), (ex, ey)], fill=col, width=width)
    head = 52
    left = (ex - head * math.cos(ang - 0.5), ey - head * math.sin(ang - 0.5))
    right = (ex - head * math.cos(ang + 0.5), ey - head * math.sin(ang + 0.5))
    d.polygon([(ex + 10 * math.cos(ang), ey + 10 * math.sin(ang)), left, right], fill=YELLOW, outline=(0, 0, 0), width=4)
    return img.convert("RGB")
