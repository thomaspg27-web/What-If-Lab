"""Map engine: renders a fast satellite-map explainer track straight to a silent MP4.

The camera flies from place to place over a satellite Earth, countries light up with a
coloured fill and glowing border, short labels pop in at the top and picture cards pop in
mid-screen. Each scene of the script may carry:

  "map":   {"focus": "Brazil" | "Pacific Ocean" | "World" | [lon, lat] | [lon, lat, zoom],
            "highlight": ["Brazil", "Peru"], "color": "purple"}
  "label": "BRAZIL"            (1-3 words shown at the top)
  "card":  "<image prompt>"    (a picture that pops in; generated elsewhere)

Map data: real satellite imagery (Sentinel-2 cloudless 2016 by EOX, CC BY 4.0, with NASA Blue
Marble as fallback) fetched for each scene, plus Natural Earth countries (public domain).
Turn off with video.satellite: false (then the bundled Blue Marble texture is used).
"""
import json
import math
import os
import time
import io
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP_DIR = os.path.join(ROOT, "assets", "map")
FONT = os.path.join(ROOT, "assets", "fonts", "Poppins-ExtraBold.ttf")
FPS = 30

COLORS = {
    "purple": (150, 70, 255), "red": (255, 60, 60), "blue": (40, 140, 255),
    "green": (40, 220, 120), "orange": (255, 150, 30), "yellow": (255, 215, 40),
    "teal": (30, 220, 220), "pink": (255, 80, 180), "white": (240, 240, 240),
}
PALETTE = ["purple", "orange", "teal", "red", "green", "pink", "blue", "yellow"]

# Real satellite imagery, fetched per video (WMS in plain lon/lat, so no reprojection needed)
SAT_SOURCES = [
    ("Sentinel-2 cloudless 2016 by EOX IT Services (CC BY 4.0, contains modified Copernicus Sentinel data 2016)",
     "https://tiles.maps.eox.at/wms", {"layers": "s2cloudless"}),
    ("NASA Blue Marble (public domain)",
     "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi", {"layers": "BlueMarble_NextGeneration"}),
]
SATELLITE = True   # set from config video.satellite
CREDIT = ""        # filled once satellite imagery is used, for the description
ZMAX = 600.0       # deepest zoom (360/zoom degrees across the frame); ~0.6 km across at 600


_DEAD = set()  # sources that failed once this run: don't wait on them again


def _wms(bbox, pw, ph):
    """Fetch a satellite picture of bbox (lon0, lat0, lon1, lat1) at pw x ph. Returns (PIL image, credit)."""
    import requests
    for credit, url, extra in SAT_SOURCES:
        if url in _DEAD:
            continue
        params = {"service": "WMS", "request": "GetMap", "version": "1.1.1", "styles": "", "srs": "EPSG:4326",
                  "format": "image/jpeg", "bbox": ",".join(f"{x:.5f}" for x in bbox),
                  "width": int(pw), "height": int(ph), **extra}
        t0 = time.time()
        try:
            r = requests.get(url, params=params, timeout=(10, 40),
                             headers={"User-Agent": "WhatIfLab-map/1.0 (educational videos)"})
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                print(f"    satellite: {url.split('/')[2]} {int(pw)}x{int(ph)} in {time.time() - t0:.0f} s")
                return Image.open(io.BytesIO(r.content)).convert("RGB"), credit
            print(f"    satellite: {url.split('/')[2]} said {r.status_code} {r.text[:120]!r}")
        except Exception as e:
            print(f"    satellite: {url.split('/')[2]} failed ({str(e)[:120]})")
        _DEAD.add(url)
    return None, ""


# lon, lat, zoom (zoom = 360 / degrees of longitude across the frame)
REGIONS = {
    "world": (-20, 15, 0), "earth": (-20, 15, 0), "globe": (-20, 15, 0), "space": (-20, 15, 0),
    "atlantic ocean": (-35, 15, 4.6), "atlantic": (-35, 15, 4.6),
    "pacific ocean": (-150, 5, 4.2), "pacific": (-150, 5, 4.2),
    "indian ocean": (75, -15, 5), "arctic": (0, 75, 5), "arctic ocean": (0, 75, 5),
    "north pole": (0, 80, 6), "south pole": (0, -78, 6), "antarctica": (20, -75, 4.5),
    "europe": (15, 50, 7), "africa": (20, 2, 4.8), "asia": (90, 40, 4.4),
    "north america": (-100, 45, 4.3), "south america": (-60, -18, 4.8),
    "middle east": (45, 28, 9), "caribbean": (-72, 18, 12), "mediterranean": (15, 37, 9),
    "sahara": (10, 22, 7), "himalayas": (85, 29, 12), "amazon": (-62, -5, 8),
    "equator": (-20, 0, 4.2), "oceania": (140, -20, 5),
}


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _back(x):  # ease-out with a little overshoot, for pop-ins
    x = max(0.0, min(1.0, x))
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


class World:
    def __init__(self, w=1080, h=1920):
        self.w, self.h = w, h
        self.aspect = h / w
        self.zmin = 360 * self.aspect / 172.0
        tex = Image.open(os.path.join(MAP_DIR, "earth.jpg")).convert("RGB")
        self.details = []
        if SATELLITE:
            sat, credit = _wms((-180, -90, 180, 90), 4096, 2048)
            if sat is not None:
                tex = sat
                self._credit(credit)
                print(f"    satellite: world map from {credit.split(' (')[0]}")
        self.tw, self.th = tex.size
        wide = Image.new("RGB", (self.tw * 3, self.th))
        for k in range(3):
            wide.paste(tex, (k * self.tw, 0))
        self.tex = wide
        self.countries = []
        for c in json.load(open(os.path.join(MAP_DIR, "countries.json"))):
            polys = c["coords"] if c["type"] == "MultiPolygon" else [c["coords"]]
            rings = []
            for poly in polys:
                ring = poly[0]
                lons = [p[0] for p in ring]
                lats = [p[1] for p in ring]
                rings.append((ring, (min(lons), min(lats), max(lons), max(lats))))
            self.countries.append({"name": c["name"], "names": set(c["names"]), "rings": rings})
        self.font_cache = {}

    def _credit(self, c):
        global CREDIT
        if c and c not in CREDIT:
            CREDIT = (CREDIT + "; " if CREDIT else "Satellite imagery: ") + c

    def add_detail(self, lon, lat, z):
        """Fetch a sharp satellite patch around a scene's camera (covers drift, push-in and card drop)."""
        if not SATELLITE or z < 3.0:
            return
        vw = 360.0 / z
        vh = vw * self.aspect
        pad = 1.9
        lon0, lon1 = lon - vw * pad / 2, lon + vw * pad / 2
        lat0, lat1 = max(-90.0, lat - vh * pad / 2 - 0.12 * vh), min(90.0, lat + vh * pad / 2)
        ppd = 1.25 * self.w / vw  # patch pixels per degree, a bit sharper than the screen
        pw, ph = (lon1 - lon0) * ppd, (lat1 - lat0) * ppd
        k = min(1.0, 4096 / max(pw, ph))
        for d in self.details:  # an earlier patch already covers this view as sharply
            b = d["bbox"]
            if b[0] <= lon0 and b[2] >= lon1 and b[1] <= lat0 and b[3] >= lat1 and d["ppd"] >= 0.95 * ppd * k:
                return
        pw, ph = max(64, pw * k), max(64, ph * k)
        img, credit = _wms((lon0, lat0, lon1, lat1), pw, ph)
        if img is None:
            return
        self._credit(credit)
        mask = Image.new("L", img.size, 0)
        fx, fy = int(img.size[0] * 0.07), int(img.size[1] * 0.07)
        ImageDraw.Draw(mask).rectangle((fx, fy, img.size[0] - fx, img.size[1] - fy), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(max(fx, fy) / 2.5))
        self.details.append({"bbox": (lon0, lat0, lon1, lat1), "img": img, "mask": mask,
                             "ppd": img.size[0] / (lon1 - lon0)})
        print(f"    satellite: sharp patch {img.size[0]}x{img.size[1]} around {lon:.2f}, {lat:.2f}")

    # ---------- lookups ----------
    def country(self, name):
        n = str(name).strip().lower()
        for c in self.countries:
            if n in c["names"]:
                return c
        for c in self.countries:
            if any(n == x or (len(n) > 4 and n in x) for x in c["names"]):
                return c
        return None

    def zoom_for(self, lon_span, lat_span, pad=1.45):
        z = 360 / max(lon_span * pad, lat_span * pad / self.aspect, 1e-6)
        return max(self.zmin, min(ZMAX, z))

    def resolve(self, m, prev=None):
        """Scene map spec -> (lon, lat, zoom)."""
        focus = (m or {}).get("focus") or ((m or {}).get("highlight") or [None])[0] or "world"
        if isinstance(focus, (list, tuple)) and len(focus) >= 2:
            z = float(focus[2]) if len(focus) > 2 else (prev[2] if prev else 6.0)
            return float(focus[0]), float(focus[1]), max(self.zmin, min(ZMAX, z))
        key = str(focus).strip().lower()
        if key in REGIONS:
            lon, lat, z = REGIONS[key]
            return lon, lat, max(self.zmin, z or self.zmin)
        c = self.country(key)
        if c:
            ring, (a, b, cc, d) = max(c["rings"], key=lambda r: (r[1][2] - r[1][0]) * (r[1][3] - r[1][1]))
            return (a + cc) / 2, (b + d) / 2, self.zoom_for(cc - a, d - b)
        print(f"    map: unknown place '{focus}', showing the world")
        lon, lat, _ = REGIONS["world"]
        return lon, lat, self.zmin

    # ---------- drawing ----------
    def view(self, lon, lat, z, drop=0.0):
        vw = 360.0 / z
        vh = vw * self.aspect
        lat += drop * vh  # drop > 0 moves the focus point down the screen
        half = vh / 2
        lat = max(-90 + half, min(90 - half, lat)) if half < 90 else 0
        return lon, lat, vw, vh

    def base(self, lon, lat, vw, vh):
        px = self.tw / 360.0
        cx = (lon + 180) * px + self.tw
        cy = (90 - lat) * px
        box = (cx - vw * px / 2, cy - vh * px / 2, cx + vw * px / 2, cy + vh * px / 2)
        best, inside = None, False
        for d in sorted(self.details, key=lambda d: -d["ppd"]):  # sharpest first
            bb = d["bbox"]
            mid = (bb[0] + bb[2]) / 2
            l = lon + min((-360, 0, 360), key=lambda k: abs(lon + k - mid))
            x0, x1, y0, y1 = l - vw / 2, l + vw / 2, lat - vh / 2, lat + vh / 2
            if x1 < bb[0] or x0 > bb[2] or y1 < bb[1] or y0 > bb[3]:
                continue
            sx = d["img"].size[0] / (bb[2] - bb[0])
            sy = d["img"].size[1] / (bb[3] - bb[1])
            pbox = ((x0 - bb[0]) * sx, (bb[3] - y1) * sy, (x1 - bb[0]) * sx, (bb[3] - y0) * sy)
            fx, fy = 0.07 * (bb[2] - bb[0]), 0.07 * (bb[3] - bb[1])  # feathered edge of the patch
            if x0 >= bb[0] + fx and x1 <= bb[2] - fx and y0 >= bb[1] + fy and y1 <= bb[3] - fy:
                return d["img"].transform((self.w, self.h), Image.EXTENT, pbox, Image.BILINEAR)
            if best is None:
                best = (d, pbox)
        img = self.tex.transform((self.w, self.h), Image.EXTENT, box, Image.BILINEAR)
        if best is not None:  # camera on its way in or out: blend the patch over the world map
            d, pbox = best
            pi = d["img"].transform((self.w, self.h), Image.EXTENT, pbox, Image.BILINEAR)
            pm = d["mask"].transform((self.w, self.h), Image.EXTENT, pbox, Image.BILINEAR)
            img = Image.composite(pi, img, pm)
        return img

    def project(self, ring, bbox, lon, lat, vw, vh):
        mid = (bbox[0] + bbox[2]) / 2
        shift = min((-360, 0, 360), key=lambda k: abs(mid + k - lon))
        x0 = (bbox[0] + shift - lon) / vw * self.w + self.w / 2
        x1 = (bbox[2] + shift - lon) / vw * self.w + self.w / 2
        y0 = (lat - bbox[3]) / vh * self.h + self.h / 2
        y1 = (lat - bbox[1]) / vh * self.h + self.h / 2
        if x1 < -50 or x0 > self.w + 50 or y1 < -50 or y0 > self.h + 50:
            return None
        sx, sy = self.w / vw, self.h / vh
        ox, oy = self.w / 2 - (lon - shift) * sx, self.h / 2 + lat * sy
        return [(p[0] * sx + ox, oy - p[1] * sy) for p in ring]

    def font(self, size):
        if size not in self.font_cache:
            self.font_cache[size] = ImageFont.truetype(FONT, size)
        return self.font_cache[size]

    def frame(self, cam, highlights, alpha, label, label_t, card, card_t, drop=0.0):
        lon, lat, vw, vh = self.view(*cam, drop=drop)
        img = self.base(lon, lat, vw, vh)
        ov = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        width_px = max(1, int(2 * min(1.0, 8 / (360 / vw))) + 1)
        for c in self.countries:  # faint borders everywhere
            for ring, bb in c["rings"]:
                pts = self.project(ring, bb, lon, lat, vw, vh)
                if pts and len(pts) > 2:
                    d.line(pts + [pts[0]], fill=(255, 255, 255, 55), width=width_px)
        if highlights and alpha > 0:
            mask = Image.new("L", (self.w, self.h), 0)
            md = ImageDraw.Draw(mask)
            shapes = []
            for c, col in highlights:
                for ring, bb in c["rings"]:
                    pts = self.project(ring, bb, lon, lat, vw, vh)
                    if pts and len(pts) > 2:
                        md.polygon(pts, fill=255)
                        shapes.append((pts, col))
            dim = Image.blend(img, Image.new("RGB", img.size, (5, 10, 30)), 0.45 * alpha)
            img = Image.composite(img, dim, mask)
            glow = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            for pts, col in shapes:
                gd.polygon(pts, fill=col + (int(95 * alpha),))
                gd.line(pts + [pts[0]], fill=col + (int(230 * alpha),), width=16)
            glow = glow.filter(ImageFilter.GaussianBlur(5))
            for pts, col in shapes:
                ImageDraw.Draw(glow).line(pts + [pts[0]], fill=(255, 255, 255, int(255 * alpha)), width=4)
            ov = Image.alpha_composite(ov, glow)
        img = Image.alpha_composite(img.convert("RGBA"), ov)
        if card is not None and card_t is not None:
            img = self._card(img, card, card_t)
        if label and label_t is not None:
            img = self._label(img, label, label_t)
        return img.convert("RGB")

    def _card(self, img, card, t):
        s = _back(t / 0.28) if t >= 0 else 0
        if s <= 0.02:
            return img
        cw = int(card.width * s)
        ch = int(card.height * s)
        if cw < 4:
            return img
        c = card.resize((cw, ch), Image.BILINEAR)
        x = self.w // 2 - cw // 2
        y = int(self.h * 0.335) - ch // 2
        img.alpha_composite(c, (x, y))
        return img

    def _label(self, img, text, t):
        s = _back(t / 0.25) if t >= 0 else 0
        if s <= 0.02:
            return img
        d = ImageDraw.Draw(img)
        base = 104
        while base > 48 and d.textlength(text, font=self.font(base)) > self.w * 0.86:
            base -= 4
        size = max(8, int(base * s))
        f = self.font(size)
        tw = d.textlength(text, font=f)
        d.text((self.w / 2 - tw / 2, int(self.h * 0.105)), text, font=f, fill=(255, 216, 32),
               stroke_width=max(1, int(9 * s)), stroke_fill=(0, 0, 0))
        return img


def _hero(path, w, h):
    """Photo cover-cropped to the full frame, a little larger for the push-in, with dark top and
    bottom so the label and captions stay readable."""
    im = Image.open(path).convert("RGB")
    W, H = int(w * 1.12), int(h * 1.12)
    sc = max(W / im.width, H / im.height)
    im = im.resize((max(W, int(im.width * sc)), max(H, int(im.height * sc))), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H))
    grad = Image.new("L", (1, H))
    for yy in range(H):
        f = yy / H
        a = 150 * max(0.0, 1 - f / 0.22) + 170 * max(0.0, (f - 0.62) / 0.38)
        grad.putpixel((0, yy), int(min(200, a)))
    return Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, grad.resize((W, H)))


def make_card(path, w=700):
    """Picture -> rounded card with white border and shadow (RGBA)."""
    im = Image.open(path).convert("RGB")
    side = min(im.size)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2,
                  (im.width + side) // 2, (im.height + side) // 2)).resize((w, int(w * 0.8)))
    border, r = 12, 38
    cw, ch = im.width + 2 * border, im.height + 2 * border
    card = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
    sh = Image.new("L", card.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle((26, 30, cw + 14, ch + 18), r, fill=150)
    card.putalpha(sh.filter(ImageFilter.GaussianBlur(12)))
    card = Image.merge("RGBA", (Image.new("L", card.size, 0),) * 3 + (card.getchannel("A"),))
    frame = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle((0, 0, cw - 1, ch - 1), r, fill=(255, 255, 255, 255))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r - border, fill=255)
    frame.paste(im, (border, border), m)
    card.alpha_composite(frame, (20, 20))
    return card


def render(scenes, spans, out_path, card_paths=None, w=1080, h=1920, fps=FPS):
    """Render the map track. Returns the times (s) when something pops in, for whooshes."""
    world = World(w, h)
    card_paths = card_paths or [None] * len(scenes)
    cams, hls, cards = [], [], []
    prev = None
    for i, s in enumerate(scenes):
        m = s.get("map") or {}
        cam = world.resolve(m, prev)
        cams.append(cam)
        world.add_detail(*cam)
        prev = cam
        col = COLORS.get(str(m.get("color", "")).lower(), COLORS[PALETTE[i % len(PALETTE)]])
        hl = []
        for name in (m.get("highlight") or []):
            c = world.country(name)
            if c:
                hl.append((c, col))
        hls.append(hl)
        p = card_paths[i] if i < len(card_paths) else None
        cards.append(make_card(p) if p and os.path.exists(p) and not p.endswith(".mp4") else None)

    total = spans[-1][1] if spans else 10
    n = int(total * fps)
    pops = []
    for i, (st, en) in enumerate(spans):
        if i:
            pops.append((st, "whoosh"))
        if cards[i] is not None and i:
            pops.append((st + 0.35, "pop"))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset",
                           "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path],
                          stdin=subprocess.PIPE)
    space = cams[0] if cams else (0, 0, world.zmin)  # no slow flight in from space: start on the place
    hero = None  # scene 1 with a photo: the photo fills the screen from frame 1 (strong hook)
    if card_paths and card_paths[0] and os.path.exists(card_paths[0]) and not card_paths[0].endswith(".mp4"):
        hero = _hero(card_paths[0], w, h)
    si = 0
    for f in range(n):
        t = f / fps
        while si < len(spans) - 1 and t >= spans[si][1]:
            si += 1
        st, en = spans[si]
        dur = max(0.5, en - st)
        tau = t - st
        q = cams[si]
        p = cams[si - 1] if si else space
        T = min(1.2 if si == 0 else 0.9, 0.45 * dur)
        if tau < T:
            e = _ease(tau / T)
            dlon = ((q[0] - p[0] + 180) % 360) - 180
            dist = math.hypot(dlon, q[1] - p[1])
            lz = (1 - e) * math.log(p[2]) + e * math.log(q[2])
            dip = 0.0
            if dist > 15:
                zmid = max(world.zmin, min(p[2], q[2]) / (1 + dist / 50))
                dip = max(0.0, math.log(min(p[2], q[2]) / zmid))
            cam = (p[0] + dlon * e, p[1] + (q[1] - p[1]) * e,
                   max(world.zmin, math.exp(lz - dip * math.sin(math.pi * e))))
        else:
            k = (tau - T) / max(0.1, dur - T)
            cam = (q[0], q[1], q[2] * (1 + 0.07 * k))
        alpha = _ease((tau - T * 0.6) / 0.35) if hls[si] else 0
        label = (scenes[si].get("label") or "").upper()[:24]
        label_t = tau - T * 0.5
        card_t = tau - 0.35 if cards[si] is not None else None
        if card_t is not None and en - t < 0.12:
            card_t = None
        drop = 0.10 * (_ease(tau / 0.6) if cards[si] is not None else 0)
        if si and cards[si - 1] is not None and cards[si] is not None:
            drop = 0.10
        if si == 0 and hero is not None:
            z = 1.0 + 0.10 * (tau / dur)  # slow push-in
            hw, hh = int(w / z), int(h / z)
            x0, y0 = (hero.width - hw) // 2, (hero.height - hh) // 2
            img = hero.crop((x0, y0, x0 + hw, y0 + hh)).resize((w, h), Image.BILINEAR)
            if label:
                img = world._label(img.convert("RGBA"), label, tau).convert("RGB")
        else:
            img = world.frame(cam, hls[si], alpha, label, label_t, cards[si], card_t, drop)
        ff.stdin.write(img.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed while rendering the map track")
    return pops
