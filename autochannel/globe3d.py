"""3D globe frames (owner 2026-12-16: Google-Earth-Studio look, but fully automated and free).

CesiumJS (open source) runs in headless Chromium; Python drives the camera frame by frame:
    g = Globe(w, h); g.frame(lon, lat, z, route=..., highlights=...) -> PIL image; g.close()
z is the same zoom as the flat map (360/z degrees across), so the existing camera paths work.
Imagery: Sentinel-2 cloudless 2016 by EOX (CC BY 4.0) over NASA Blue Marble; terrain: AWS open
elevation tiles. CREDIT_LINE is drawn small in a corner of the video, never in captions.
"""
import base64
import functools
import http.server
import io
import math
import os
import shutil
import subprocess
import tarfile
import tempfile
import threading
import urllib.request

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE_DIR = os.path.join(ROOT, "globe3d")
CESIUM_VERSION = "1.124.0"
CREDIT_LINE = "Sentinel-2 cloudless 2016 by EOX (contains modified Copernicus data) · NASA · AWS Terrain Tiles"


def ensure_cesium():
    """Download the CesiumJS build once (npm tarball) into globe3d/cesium."""
    dst = os.path.join(PAGE_DIR, "cesium")
    if os.path.exists(os.path.join(dst, "Cesium.js")):
        return dst
    url = f"https://registry.npmjs.org/cesium/-/cesium-{CESIUM_VERSION}.tgz"
    tmp = tempfile.mkdtemp()
    tgz = os.path.join(tmp, "c.tgz")
    urllib.request.urlretrieve(url, tgz)
    with tarfile.open(tgz) as t:
        members = [m for m in t.getmembers() if m.name.startswith("package/Build/Cesium/")]
        t.extractall(tmp, members=members, filter="data")
    shutil.move(os.path.join(tmp, "package", "Build", "Cesium"), dst)
    return dst


def _serve(directory):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=directory)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Globe:
    def __init__(self, w=1080, h=1920, scale=0.75, offline=False, settle_ms=150):
        from playwright.sync_api import sync_playwright
        ensure_cesium()
        self.w, self.h, self.settle_ms = w, h, settle_ms
        self.rw, self.rh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
        self.srv = _serve(PAGE_DIR)
        self.pw = sync_playwright().start()
        exe = os.environ.get("GLOBE_CHROMIUM") or None
        self.browser = self.pw.chromium.launch(executable_path=exe, args=[
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
            "--enable-webgl", "--disable-dev-shm-usage"])
        self.page = self.browser.new_page(viewport={"width": self.rw, "height": self.rh})
        port = self.srv.server_address[1]
        offline = offline or os.environ.get("GLOBE_OFFLINE") == "1"
        self.page.goto(f"http://127.0.0.1:{port}/index.html" + ("?offline=1" if offline else ""))
        self.page.wait_for_function("window.G !== undefined", timeout=60000)
        self.page.evaluate("G.init()")
        self.first = True

    def _range(self, lat, z):
        """Camera distance (m) that shows about 360/z degrees across the (portrait) frame."""
        vw = 360.0 / max(z, 1e-6)
        km = vw * 111.32 * max(0.25, math.cos(math.radians(lat)))
        half_fov = math.atan(math.tan(math.radians(30)) * self.rw / self.rh)  # Cesium fov=60 on the long side
        return min(1.33e7, max(1500.0, km * 500.0 / math.tan(half_fov)))

    @staticmethod
    def _pitch(z):
        """Straight down for the whole planet, tilting to an Earth-Studio angle as we get close."""
        k = max(0.0, min(1.0, (math.log(max(z, 1.0)) - math.log(2.0)) / (math.log(60.0) - math.log(2.0))))
        return -90.0 + 42.0 * k

    def frame(self, lon, lat, z, route=None, highlights=None, wait=None):
        self.page.evaluate("([lon, lat, r, p]) => G.cam(lon, lat, r, p, 0)",
                           [lon, lat, self._range(lat, z), self._pitch(z)])
        if route:
            a, b, prog, alpha, rgb = route
            self.page.evaluate("([a, b, p, al, c]) => G.route(a, b, p, al, c)",
                               [list(a), list(b), prog, alpha, list(rgb)])
        else:
            self.page.evaluate("G.route(null)")
        self.page.evaluate("(h) => G.highlight(h)", highlights or [])
        budget = wait if wait is not None else self.settle_ms * (4 if self.first else 1)
        self.page.evaluate(f"G.settle({budget})")
        self.first = False
        data = self.page.evaluate("G.grab()")
        img = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1]))).convert("RGB")
        if img.size != (self.w, self.h):
            img = img.resize((self.w, self.h), Image.LANCZOS)
        return img

    def errors(self):
        return self.page.evaluate("window.__errors")

    def close(self):
        for f in (self.browser.close, self.pw.stop, self.srv.shutdown):
            try:
                f()
            except Exception:
                pass
