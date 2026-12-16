"""Animated effects drawn right on the satellite map, anchored to real places.

A scene can carry  "fx": {"type": "...", "at": [lon, lat], "to": [lon, lat], "color": "red"}
  wave   - a glowing band of water sweeping from "at" towards "to" (El Nino warm water, tsunamis)
  heat   - warm glow spreading over an area, pulsing (heatwaves, warm oceans, fires)
  wind   - streaks of air flowing from "at" towards "to" (jet stream, trade winds, dust)
  quake  - shock rings bursting out from "at" (earthquakes, explosions, impacts)
  storm  - a spinning cloud spiral at "at" (cyclones, hurricanes); "spin": "cw"/"ccw"
  lava   - glowing vent with rising embers at "at" (eruptions)
  ice    - frosty cold creeping over an area (ice, cold snaps, glaciers)
  rain   - falling streaks over an area (monsoons, floods)
Everything is drawn on a half-size layer and blurred a little, so it reads as light, not clip-art.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

FX_COLORS = {
    "wave": (255, 120, 40), "heat": (255, 90, 30), "wind": (235, 245, 255), "quake": (255, 230, 120),
    "storm": (245, 250, 255), "lava": (255, 110, 20), "ice": (190, 235, 255), "rain": (170, 210, 255),
}
NAMED = {"red": (255, 60, 50), "orange": (255, 140, 30), "yellow": (255, 220, 60), "blue": (60, 160, 255),
         "cyan": (90, 230, 255), "white": (245, 245, 245), "green": (60, 230, 130), "purple": (170, 90, 255)}


def _rng(seed):
    r = random.Random(seed)
    return r


def draw(world, fx, view, t, dur, base):
    """Return the frame with the effect on it. view = (lon, lat, vw, vh) of this frame, t = seconds into
    the effect, dur = how long it lasts. Fades in over 0.4 s and holds."""
    if not fx or t < 0:
        return base
    kind = str(fx.get("type", "")).lower()
    fn = {"wave": _wave, "heat": _heat, "wind": _wind, "quake": _quake, "storm": _storm,
          "lava": _lava, "ice": _ice, "rain": _rain}.get(kind)
    if fn is None:
        return base
    lon, lat, vw, vh = view
    W, H = world.w // 2, world.h // 2

    def xy(p):  # lon/lat -> layer pixels (half size)
        dl = ((p[0] - lon + 180) % 360) - 180
        return (dl / vw * world.w + world.w / 2) / 2, ((lat - p[1]) / vh * world.h + world.h / 2) / 2

    col = NAMED.get(str(fx.get("color", "")).lower(), FX_COLORS[kind])
    a = min(1.0, t / 0.4)
    at = fx.get("at") or [lon, lat]
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = fn(layer, xy, fx, at, col, t, dur, W, H, vw)
    layer = layer.filter(ImageFilter.GaussianBlur(1.2))
    if glow is not None:
        layer = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10)), layer)
    if a < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
    layer = layer.resize((world.w, world.h), Image.BILINEAR)
    out = base.convert("RGBA")
    if kind in ("heat", "lava", "wave", "quake"):  # light adds up: screen-like blend
        add = Image.new("RGBA", out.size, (0, 0, 0, 0))
        add.alpha_composite(layer)
        out = Image.alpha_composite(out, add)
    else:
        out = Image.alpha_composite(out, layer)
    return out


def _wave(layer, xy, fx, at, col, t, dur, W, H, vw):
    """A warm band sweeping across: bright leading edge, soft wake, ripples."""
    to = fx.get("to") or [at[0] + 60, at[1]]
    x0, y0 = xy(at)
    x1, y1 = xy(to)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    k = min(1.0, t / max(1.0, dur * 0.85))
    k = k * k * (3 - 2 * k)
    head = k * L
    width = max(W, H) * 0.55
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    d = ImageDraw.Draw(layer)
    # wake: filled band from start to head, fading backwards
    steps = 26
    for i in range(steps):
        f0, f1 = i / steps, (i + 1) / steps
        s0, s1 = head * f0, head * f1
        alpha = int(30 + 110 * f1 ** 2)
        poly = [(x0 + ux * s0 + nx * width / 2, y0 + uy * s0 + ny * width / 2),
                (x0 + ux * s1 + nx * width / 2, y0 + uy * s1 + ny * width / 2),
                (x0 + ux * s1 - nx * width / 2, y0 + uy * s1 - ny * width / 2),
                (x0 + ux * s0 - nx * width / 2, y0 + uy * s0 - ny * width / 2)]
        gd.polygon(poly, fill=col + (alpha,))
    # crest lines: wavy bright lines at and behind the head
    for j in range(5):
        s = head - j * 18
        if s < 0:
            continue
        pts = []
        for i in range(41):
            v = (i / 40 - 0.5) * width
            wob = 6 * math.sin(i * 0.7 + t * 6 + j)
            pts.append((x0 + ux * (s + wob) + nx * v, y0 + uy * (s + wob) + ny * v))
        d.line(pts, fill=(255, 245, 220, max(40, 230 - j * 45)), width=3 if j == 0 else 2)
    return glow


def _heat(layer, xy, fx, at, col, t, dur, W, H, vw):
    cx, cy = xy(at)
    r = (fx.get("radius_deg") or 25) / vw * W * 2
    grow = 0.55 + 0.45 * min(1.0, t / 1.2)
    pulse = 1 + 0.06 * math.sin(t * 4)
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(10, 0, -1):
        rr = r * grow * pulse * i / 10
        gd.ellipse((cx - rr, cy - rr * 0.7, cx + rr, cy + rr * 0.7), fill=col + (int(26 + 9 * (10 - i)),))
    d = ImageDraw.Draw(layer)
    rnd = _rng(7)
    for i in range(60):  # shimmer specks
        ang = rnd.random() * 6.283
        rad = (rnd.random() ** 0.5) * r * grow
        x, y = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.7
        yy = y - ((t * 30 + i * 13) % 40)
        d.ellipse((x - 1.5, yy - 1.5, x + 1.5, yy + 1.5), fill=(255, 230, 180, 140))
    return glow


def _wind(layer, xy, fx, at, col, t, dur, W, H, vw):
    to = fx.get("to") or [at[0] + 40, at[1]]
    x0, y0 = xy(at)
    x1, y1 = xy(to)
    L = math.hypot(x1 - x0, y1 - y0) or 1
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    d = ImageDraw.Draw(layer)
    rnd = _rng(11)
    span = max(W, H) * 0.5
    speed = 260
    for i in range(90):
        off = (rnd.random() - 0.5) * span
        phase = rnd.random() * (L + 200)
        pos = (phase + t * speed * (0.7 + 0.6 * rnd.random())) % (L + 200) - 100
        ln = 40 + 60 * rnd.random()
        pts = []
        for k in range(8):
            s = pos - ln * k / 7
            bend = 10 * math.sin((s / 80) + i)
            pts.append((x0 + ux * s + nx * (off + bend), y0 + uy * s + ny * (off + bend)))
        a = int(170 * (0.4 + 0.6 * rnd.random()))
        d.line(pts, fill=col + (a,), width=2)
    return None


def _quake(layer, xy, fx, at, col, t, dur, W, H, vw):
    cx, cy = xy(at)
    d = ImageDraw.Draw(layer)
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), fill=col + (220,))
    period = 0.9
    for j in range(4):
        tt = t - j * period / 4
        if tt < 0:
            continue
        k = (tt % period) / period
        r = 12 + k * max(W, H) * 0.35
        a = int(255 * (1 - k) ** 1.5)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col + (a,), width=4)
        d.ellipse((cx - r * 0.96, cy - r * 0.96, cx + r * 0.96, cy + r * 0.96), outline=(255, 255, 255, a // 2), width=2)
    d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=(255, 255, 255, 255))
    return glow


def _storm(layer, xy, fx, at, col, t, dur, W, H, vw):
    cx, cy = xy(at)
    R = (fx.get("radius_deg") or 6) / vw * W * 2
    R = max(60, min(R, W * 0.45))
    spin = -1 if str(fx.get("spin", "ccw")).lower() == "cw" else 1  # ccw = northern hemisphere
    rot = spin * t * 1.6
    d = ImageDraw.Draw(layer)
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(255, 255, 255, 55))
    for arm in range(4):
        pts = []
        for i in range(60):
            f = i / 59
            ang = rot + arm * math.pi / 2 - spin * f * 3.6
            r = R * (0.12 + f)
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        for wdt, a in ((14, 70), (7, 150), (3, 230)):
            d.line(pts, fill=col + (a,), width=wdt)
    d.ellipse((cx - R * 0.08, cy - R * 0.08, cx + R * 0.08, cy + R * 0.08), fill=(20, 30, 45, 220))  # the eye
    return glow


def _lava(layer, xy, fx, at, col, t, dur, W, H, vw):
    cx, cy = xy(at)
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    pulse = 1 + 0.15 * math.sin(t * 7)
    for i, (r, a) in enumerate(((90, 60), (55, 120), (28, 220))):
        rr = r * pulse
        gd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col + (a,))
    d = ImageDraw.Draw(layer)
    rnd = _rng(5)
    for i in range(70):  # embers shooting up and falling back
        life = 1.4 * (0.6 + 0.8 * rnd.random())
        tt = (t + rnd.random() * life) % life
        vx = (rnd.random() - 0.5) * 120
        vy = -(160 + rnd.random() * 220)
        x = cx + vx * tt
        y = cy + vy * tt + 0.5 * 320 * tt * tt
        a = int(255 * (1 - tt / life))
        d.ellipse((x - 2.2, y - 2.2, x + 2.2, y + 2.2), fill=(255, 200 - int(120 * tt / life), 60, a))
    d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(255, 245, 200, 255))
    return glow


def _ice(layer, xy, fx, at, col, t, dur, W, H, vw):
    cx, cy = xy(at)
    r = (fx.get("radius_deg") or 25) / vw * W * 2 * min(1.0, 0.3 + t / 1.5)
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(8, 0, -1):
        rr = r * i / 8
        gd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col + (int(22 + 10 * (8 - i)),))
    d = ImageDraw.Draw(layer)
    rnd = _rng(3)
    for i in range(40):  # frost cracks
        ang = rnd.random() * 6.283
        r0 = r * rnd.random() * 0.9
        x, y = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0
        pts = [(x, y)]
        for k in range(4):
            ang += (rnd.random() - 0.5) * 1.2
            x += math.cos(ang) * 10
            y += math.sin(ang) * 10
            pts.append((x, y))
        d.line(pts, fill=(235, 250, 255, 170), width=1)
    return glow


def _rain(layer, xy, fx, at, col, t, dur, W, H, vw):
    cx, cy = xy(at)
    d = ImageDraw.Draw(layer)
    rnd = _rng(9)
    span = max(W, H) * 0.45
    for i in range(160):
        x = cx + (rnd.random() - 0.5) * span
        y0 = cy - span / 2 + ((rnd.random() * span + t * 520) % span)
        d.line([(x, y0), (x - 4, y0 + 18)], fill=col + (int(120 + 100 * rnd.random()),), width=1)
    return None
