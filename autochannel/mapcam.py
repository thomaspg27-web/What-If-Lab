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
FONT = os.path.join(ROOT, "assets", "fonts", "Montserrat-SemiBold.ttf")
FPS = 30

COLORS = {
    "purple": (150, 70, 255), "red": (255, 60, 60), "blue": (40, 140, 255),
    "green": (40, 220, 120), "orange": (255, 150, 30), "yellow": (255, 215, 40),
    "teal": (30, 220, 220), "pink": (255, 80, 180), "white": (240, 240, 240),
}
PALETTE = ["purple", "orange", "teal", "red", "green", "pink", "blue", "yellow"]

# Real satellite imagery, fetched per video (WMS in plain lon/lat, so no reprojection needed).
# Wide views: NASA's cloud-free Blue Marble with a real cloud layer from a recent day (VIIRS),
# so it looks like an actual photo from orbit. Close-ups: Sentinel-2 at 10 m.
GIBS = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
EOX = "https://tiles.maps.eox.at/wms"
CR_NASA = "NASA Worldview / GIBS (public domain)"
CR_S2 = "Sentinel-2 cloudless 2016 by EOX IT Services (CC BY 4.0, contains modified Copernicus Sentinel data 2016)"
SATELLITE = True   # set from config video.satellite
CLOUDS = True      # set from config video.satellite_clouds
CLOSE_Z = 22.0     # from this zoom in, use Sentinel-2 (sharp, no clouds)
CREDIT = ""        # filled once satellite imagery is used, for the description
GLOBE3D = False    # 3D CesiumJS globe (Earth-Studio look) instead of the flat map; set from config video.globe3d
ROUTES = True      # glowing travel lines between consecutive places (owner 2026-12-16, mult.dev look)
ZMAX = 600.0       # deepest zoom (360/zoom degrees across the frame); ~0.6 km across at 600

_DEAD = set()  # sources that failed once this run: don't wait on them again


def _get(url, layer, bbox, pw, ph, fmt="image/jpeg", time_=None):
    import requests
    if url + layer in _DEAD:
        return None
    params = {"service": "WMS", "request": "GetMap", "version": "1.1.1", "styles": "", "srs": "EPSG:4326",
              "format": fmt, "bbox": ",".join(f"{x:.5f}" for x in bbox), "layers": layer,
              "width": int(pw), "height": int(ph)}
    if fmt == "image/png":
        params["transparent"] = "true"
    if time_:
        params["time"] = time_
    t0 = time.time()
    try:
        r = requests.get(url, params=params, timeout=(10, 60),
                         headers={"User-Agent": "WhatIfLab-map/1.0 (educational videos)"})
        if r.ok and r.headers.get("content-type", "").startswith("image"):
            print(f"    satellite: {layer} {int(pw)}x{int(ph)} in {time.time() - t0:.0f} s")
            return Image.open(io.BytesIO(r.content))
        print(f"    satellite: {layer} said {r.status_code} {r.text[:120]!r}")
    except Exception as e:
        print(f"    satellite: {layer} failed ({str(e)[:120]})")
    _DEAD.add(url + layer)
    return None


def _clouds(bbox, pw, ph):
    """Real clouds from a recent day (VIIRS true colour, transparent where the satellite didn't pass)."""
    import datetime
    for back in (1, 2):
        day = (datetime.datetime.utcnow() - datetime.timedelta(days=back)).strftime("%Y-%m-%d")
        im = _get(GIBS, "VIIRS_NOAA20_CorrectedReflectance_TrueColor", bbox, pw, ph, "image/png", day)
        if im is not None:
            return im.convert("RGBA")
    return None


def _wms(bbox, pw, ph, close=False):
    """Like _wms_one, but a box that crosses the date line (lon < -180 or > 180) is fetched in two
    pieces and stitched, so the Pacific never shows a smeared or doubled ocean."""
    lon0, lat0, lon1, lat1 = bbox
    cut = -180.0 if lon0 < -180 else (180.0 if lon1 > 180 else None)
    if cut is None:
        return _wms_one(bbox, pw, ph, close)
    wl = int(round(pw * (cut - lon0) / (lon1 - lon0)))
    left = (lon0 + 360, lat0, 180.0, lat1) if cut == -180 else (lon0, lat0, 180.0, lat1)
    right = (-180.0, lat0, lon1, lat1) if cut == -180 else (-180.0, lat0, lon1 - 360, lat1)
    a, ca = _wms_one(left, max(16, wl), ph, close)
    b, cb = _wms_one(right, max(16, int(pw) - wl), ph, close)
    if a is None or b is None:
        return None, ""
    im = Image.new("RGB", (a.width + b.width, int(ph)))
    im.paste(a, (0, 0))
    im.paste(b, (a.width, 0))
    return im, ca or cb


def _wms_one(bbox, pw, ph, close=False):
    """Satellite picture of bbox (lon0, lat0, lon1, lat1) at pw x ph. Returns (PIL image, credit)."""
    # Owner, 2026-12-16: no credit lines anywhere, so only imagery that needs no attribution.
    # EOX Sentinel-2 cloudless is CC BY 4.0 (needs a credit), so it is no longer used. Close-ups
    # use NASA's public-domain Landsat WELD mosaic, falling back to Blue Marble.
    if close:
        im = _get(GIBS, "Landsat_WELD_CorrectedReflectance_TrueColor_Global_Annual", bbox, pw, ph)
        if im is not None:
            return im.convert("RGB"), ""
    im = _get(GIBS, "BlueMarble_NextGeneration", bbox, pw, ph)
    if im is None:
        return None, ""
    im = im.convert("RGB")
    if CLOUDS and not close:
        cl = _clouds(bbox, pw, ph)
        if cl is not None:
            # keep the real-day picture where it has data; Blue Marble fills the gaps between passes
            im = Image.composite(cl.convert("RGB"), im, cl.getchannel("A").filter(ImageFilter.GaussianBlur(3)))
    return im, ""


def grade(img):
    """Light cinematic grade so the satellite picture looks like a real orbital photo, not a flat texture."""
    from PIL import ImageEnhance
    img = ImageEnhance.Contrast(img).enhance(1.12)
    img = ImageEnhance.Color(img).enhance(1.12)
    return img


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


def _trace(pts, k):
    """The first fraction k of a polyline's length (for borders that draw themselves)."""
    if k >= 1:
        return pts
    segs = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
    goal = sum(segs) * k
    out, run = [pts[0]], 0.0
    for i, sl in enumerate(segs):
        if run + sl >= goal:
            f = (goal - run) / sl if sl else 0
            out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
            return out
        run += sl
        out.append(pts[i + 1])
    return out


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
            sat, credit = _wms((-180, -90, 180, 90), 8192, 4096)
            if sat is not None:
                tex = grade(sat)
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
        img, credit = _wms((lon0, lat0, lon1, lat1), pw, ph, close=z >= CLOSE_Z)
        if img is None:
            return
        self._credit(credit)
        img = grade(img)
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

    def frame(self, cam, highlights, alpha, label, label_t, card=None, card_t=None, drop=0.0,
              fx=None, fx_t=None, fx_dur=3.0, route=None):
        lon, lat, vw, vh = self.view(*cam, drop=drop)
        img = self.base(lon, lat, vw, vh)
        if highlights and alpha > 0:
            img = self._highlight(img, highlights, alpha, lon, lat, vw, vh, label_t or 0)
        if route:  # (from, to, progress, alpha): glowing travel line between places
            from . import mapfx
            try:
                img = mapfx.route(self, (lon, lat, vw, vh), route[0], route[1], route[2], img, route[3])
            except Exception as e:  # never lose a video over a decoration
                print(f"    route line skipped: {e}")
        if fx and fx_t is not None:
            from . import mapfx
            img = mapfx.draw(self, fx, (lon, lat, vw, vh), fx_t, fx_dur, img)
        img = img.convert("RGBA")
        img = Image.alpha_composite(img, self._vignette())
        if card is not None and card_t is not None:
            img = self._card(img, card, card_t)
        if label and label_t is not None:
            img = self._label(img, label, label_t)
        return img.convert("RGB")

    def _vignette(self):
        if getattr(self, "_vig", None) is None:
            small = Image.new("L", (108, 192), 0)
            d = ImageDraw.Draw(small)
            for i in range(40):
                f = i / 40
                d.ellipse((-30 + 60 * f, -40 + 70 * f, 138 - 60 * f, 232 - 70 * f), fill=int(120 * (1 - f) ** 2))
            a = small.filter(ImageFilter.GaussianBlur(8)).resize((self.w, self.h), Image.BILINEAR)
            self._vig = Image.merge("RGBA", (Image.new("L", a.size, 0),) * 3 + (a,))
        return self._vig

    def _highlight(self, img, highlights, alpha, lon, lat, vw, vh, t):
        """Spotlight: the rest of the world dims, the place keeps its real colours with a soft tint,
        and a glowing border draws itself around it."""
        mask = Image.new("L", (self.w, self.h), 0)
        md = ImageDraw.Draw(mask)
        shapes = []
        for c, col in highlights:
            for ring, bb in c["rings"]:
                pts = self.project(ring, bb, lon, lat, vw, vh)
                if pts and len(pts) > 2:
                    md.polygon(pts, fill=255)
                    shapes.append((pts, col))
        if not shapes:
            return img
        soft = mask.filter(ImageFilter.GaussianBlur(3))
        dim = Image.blend(img, Image.new("RGB", img.size, (4, 8, 20)), 0.55 * alpha)
        img = Image.composite(img, dim, soft)
        draw_k = max(0.0, min(1.0, t / 0.7))  # border traces itself around the shape
        pulse = 0.85 + 0.15 * math.sin(t * 3.2)
        tint = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        td = ImageDraw.Draw(tint)
        glow = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        line = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(line)
        for pts, col in shapes:
            td.polygon(pts, fill=col + (int(42 * alpha),))
            part = _trace(pts + [pts[0]], draw_k)
            if len(part) > 1:
                gd.line(part, fill=col + (int(200 * alpha * pulse),), width=22, joint="curve")
                ld.line(part, fill=(255, 255, 255, int(240 * alpha)), width=3, joint="curve")
        glow = glow.filter(ImageFilter.GaussianBlur(9))
        out = Image.alpha_composite(img.convert("RGBA"), tint)
        out = Image.alpha_composite(out, glow)
        out = Image.alpha_composite(out, line.filter(ImageFilter.GaussianBlur(0.6)))
        return out.convert("RGB")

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


def _cutaway(mapimg, photo, t, left, w, h, world, label):
    """Full-screen photo revealed from the centre in a soft growing circle, slow push-in,
    then it dissolves back to the map just before the scene ends."""
    rk = _ease(t / 0.45)
    out_k = 1.0 - _ease((0.35 - left) / 0.35) if left < 0.35 else 1.0
    z = 1.0 + 0.06 * min(1.0, t / 3.0)
    cw, ch = int(photo.width / z), int(photo.height / z)
    x0, y0 = (photo.width - cw) // 2, (photo.height - ch) // 2
    img = photo.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.BILINEAR)
    if rk < 1 or out_k < 1:
        m = Image.new("L", (w // 4, h // 4), 0)
        r = rk * math.hypot(w, h) / 8 + 1
        cx, cy = w // 8, h // 8
        ImageDraw.Draw(m).ellipse((cx - r, cy - r, cx + r, cy + r), fill=int(255 * out_k))
        m = m.filter(ImageFilter.GaussianBlur(6)).resize((w, h), Image.BILINEAR)
        img = Image.composite(img, mapimg, m)
    if label:
        img = world._label(img.convert("RGBA"), label, 1.0).convert("RGB")
    return img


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
    global SATELLITE
    globe = None
    if GLOBE3D:
        try:
            from . import globe3d
            globe = globe3d.Globe(w, h)
            print("    3D globe: CesiumJS ready")
        except Exception as e:  # never lose a video: fall back to the flat satellite map
            print(f"    3D globe unavailable ({str(e)[:160]}); using the flat map")
            globe = None
    sat_was = SATELLITE
    if globe is not None:
        SATELLITE = False  # the globe streams its own imagery; skip the flat-map downloads
    try:
        return _render(scenes, spans, out_path, card_paths, w, h, fps, globe)
    finally:
        SATELLITE = sat_was
        if globe is not None:
            globe.close()


def _globe_frame(world, globe, cam, hls, alpha, route, label, label_t, wait=None, reuse=False):
    """One 3D globe frame with the same overlays as the flat map (label, vignette, credit)."""
    hl = []
    if hls and alpha > 0:
        for c, col in hls:
            rings = [[[round(p[0], 3), round(p[1], 3)] for p in ring[::max(1, len(ring) // 400)]]
                     for ring, bb in c["rings"] if (bb[2] - bb[0]) * (bb[3] - bb[1]) > 0.02]
            hl.append({"rings": rings, "rgb": list(col[:3]), "alpha": alpha})
    rt = None
    if route:
        rt = (route[0], route[1], route[2], route[3], (255, 214, 60))
    if reuse and getattr(globe, "_last", None) is not None:
        raw = globe._last  # 3D drawn at 15 fps (CPU-only renderer); text and photos still move at 30
    else:
        raw = grade(globe.frame(cam[0], cam[1], cam[2], route=rt, highlights=hl, wait=wait))
        globe._last = raw
    img = raw.convert("RGBA")
    img = Image.alpha_composite(img, world._vignette())
    if label and label_t is not None:
        img = world._label(img, label, label_t)
    img = _globe_credit(world, img)
    return img.convert("RGB")


def _globe_credit(world, img):
    """Small licence line in the bottom corner (CC BY imagery must be credited where it is shown)."""
    from . import globe3d
    if getattr(world, "_gcredit", None) is None:
        f = ImageFont.truetype(FONT, max(14, int(world.w * 0.016)))
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        text = globe3d.CREDIT_LINE
        tw = d.textlength(text, font=f)
        x, y = world.w - tw - int(world.w * 0.02), int(world.h * 0.985) - f.size
        d.text((x, y), text, font=f, fill=(255, 255, 255, 150), stroke_width=1, stroke_fill=(0, 0, 0, 120))
        world._gcredit = layer
    return Image.alpha_composite(img.convert("RGBA"), world._gcredit)


def _render(scenes, spans, out_path, card_paths, w, h, fps, globe):
    world = World(w, h)
    card_paths = card_paths or [None] * len(scenes)
    cams, hls, cards = [], [], []
    prev = None
    for i, s in enumerate(scenes):
        m = s.get("map") or {}
        cam = world.resolve(m, prev)
        cams.append(cam)
        if globe is None:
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
        # photos are full-screen cutaways revealed from the map (no more pop-in cards)
        cards.append(_hero(p, w, h) if i and p and os.path.exists(p) and not p.endswith(".mp4") else None)

    if globe is not None:  # warm the tile cache at every place the camera will stop
        t0 = time.time()
        for c in cams:
            try:
                globe.frame(c[0], c[1], c[2], wait=8000)
            except Exception as e:
                print(f"    3D globe warm-up skipped a place: {str(e)[:80]}")
        print(f"    3D globe: warmed {len(cams)} places in {time.time() - t0:.0f} s")
    total = spans[-1][1] if spans else 10
    n = int(total * fps)
    pops = []
    for i, (st, en) in enumerate(spans):
        if i:
            pops.append((st, "whoosh"))
        if cards[i] is not None and i:
            pops.append((st + max(1.1, 0.45 * (en - st)), "pop"))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset",
                           "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path],
                          stdin=subprocess.PIPE)
    space = cams[0] if cams else (0, 0, world.zmin)  # no slow flight in from space: start on the place
    hero = None  # scene 1 with a photo: the photo fills the screen from frame 1 (strong hook)
    if card_paths and card_paths[0] and os.path.exists(card_paths[0]) and not card_paths[0].endswith(".mp4"):
        hero = _hero(card_paths[0], w, h)
    si = 0
    _t0 = time.time()
    for f in range(n):
        t = f / fps
        while si < len(spans) - 1 and t >= spans[si][1]:
            si += 1
        st, en = spans[si]
        dur = max(0.5, en - st)
        tau = t - st
        q = cams[si]
        p = cams[si - 1] if si else space
        early = st < 6.0  # owner 2026-12-16: 90% must still be watching at 6 s, so the opening moves fast
        T = min(0.6 if early else (1.2 if si == 0 else 0.9), 0.45 * dur)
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
        fx = (scenes[si].get("map") or {}).get("fx") or scenes[si].get("fx")
        fx_t = tau - T * 0.7 if fx else None
        if early:  # first 6 s: the real photo lands almost at once, a new picture every ~1.5 s
            photo_at = T + 0.15 if cards[si] is not None and dur >= 1.2 else None
        else:
            photo_at = max(T + 0.7, 0.45 * dur) if cards[si] is not None and dur >= 2.2 else None
        if si == 0 and hero is not None:
            z = 1.0 + 0.18 * (tau / dur)  # quicker push-in so frame 1 is already moving
            hw, hh = int(w / z), int(h / z)
            x0, y0 = (hero.width - hw) // 2, (hero.height - hh) // 2
            img = hero.crop((x0, y0, x0 + hw, y0 + hh)).resize((w, h), Image.BILINEAR)
            if label:
                img = world._label(img.convert("RGBA"), label, tau).convert("RGB")
        else:
            rt = None
            if si > 0 and ROUTES and (scenes[si].get("map") or {}).get("route", True) is not False:
                pa = (scenes[si].get("map") or {}).get("route_from") or p[:2]
                dl = ((q[0] - pa[0] + 180) % 360) - 180
                if 1.5 < math.hypot(dl, q[1] - pa[1]) < 200:
                    prog = _ease(min(1.0, tau / max(0.3, T * 1.25)))
                    fade = min(1.0, (en - t) / 0.35)
                    rt = (tuple(pa), (q[0], q[1]), prog, max(0.0, fade))
            covered = (photo_at is not None and tau >= photo_at + 0.5 and (en - t) > 0.4)
            if globe is not None and covered:  # the full-screen photo hides the map: skip the 3D render
                img = Image.new("RGB", (w, h))
            elif globe is not None:
                img = _globe_frame(world, globe, cam, hls[si], alpha, rt, label, label_t,
                                   wait=2500 if tau < 1.5 / fps else None,
                                   reuse=(f % 2 == 1 and tau >= 1.5 / fps))
            else:
                img = world.frame(cam, hls[si], alpha, label, label_t, fx=fx, fx_t=fx_t, fx_dur=dur - T, route=rt)
            if photo_at is not None and tau >= photo_at:
                img = _cutaway(img, cards[si], tau - photo_at, en - t, w, h, world, label)
        ff.stdin.write(img.tobytes())
        if globe is not None and f % 150 == 149:
            print(f"    3D globe: frame {f + 1}/{n}, {time.time() - _t0:.0f} s so far", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed while rendering the map track")
    return pops
