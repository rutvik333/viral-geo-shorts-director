"""Basemap: real imagery (tier 1) / procedural satellite-look from polygons (tier 2) / flat (tier 3).
Texture = equirectangular BGRA uint8 (A = land mask).  Rendered per frame through the tilted camera with cv2.remap."""
import hashlib, os, sys, time, glob
import numpy as np, cv2

from util import hex2bgr, SKILL_ROOT
from geo import merc_y


def _rgb(h):
    b, g, r = hex2bgr(h)
    return np.array([b, g, r], np.float32)


# --------------------------------------------------------------------------------------------- noise
def _noise_tile(rng, ch, cw):
    n = rng.random((ch, cw)).astype(np.float32)
    return n


def fbm(h, w, cells_w, octaves, seed, persistence=0.55, ridged=False, aspect=2.0):
    """Horizontally periodic fractal noise (h,w) in ~0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    cw = float(cells_w)
    for _ in range(octaves):
        cwi = max(4, int(cw))
        chi = max(3, int(cwi / aspect))
        n = _noise_tile(rng, chi, cwi)
        tiled = np.concatenate([n, n, n], axis=1)
        rs = cv2.resize(tiled, (w * 3, h), interpolation=cv2.INTER_CUBIC)[:, w:2 * w]
        if ridged:
            rs = 1.0 - np.abs(2.0 * rs - 1.0)
            rs = rs * rs
        out += amp * rs
        tot += amp
        amp *= persistence
        cw *= 2.0
    out /= tot
    if not ridged:
        out = np.clip((out - 0.5) * 2.0 + 0.5, 0, 1)  # more contrast
    return out


def raster_land(regions, TW, TH):
    mask = np.zeros((TH, TW), np.uint8)
    sh = 3
    for reg in regions:
        for poly in reg.polys:
            for off in (-360.0, 0.0, 360.0):
                cnts = []
                for r in poly:
                    lo = r.lon + off
                    if lo.max() < -180 or lo.min() > 180:
                        continue
                    x = (lo + 180.0) / 360.0 * TW
                    y = (90.0 - r.lat) / 180.0 * TH
                    cnts.append(np.round(np.column_stack([x, y]) * (1 << sh)).astype(np.int32))
                if cnts:
                    cv2.fillPoly(mask, cnts, 255, lineType=cv2.LINE_AA, shift=sh)
    return mask


# --------------------------------------------------------------------------------------------- procedural
OCEAN_STOPS = [(0, "#35A6B9"), (4, "#2287A3"), (14, "#17607C"), (40, "#0F4560"), (110, "#0A2F46"), (260, "#0A2A3F")]


def _ocean_color(d, noise):
    xs = np.array([s[0] for s in OCEAN_STOPS], np.float32)
    cols = np.stack([_rgb(s[1]) for s in OCEAN_STOPS])
    out = np.empty(d.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(d, xs, cols[:, c])
    out *= (0.90 + 0.20 * noise)[..., None]
    return out


def build_procedural(regions, TW=8192, TH=4096, seed=7, verbose=False):
    t0 = time.time()
    hw, hh = TW // 2, TH // 2
    mask = raster_land(regions, TW, TH)
    mask_h = cv2.resize(mask, (hw, hh), interpolation=cv2.INTER_AREA)
    land_h = mask_h > 127
    if verbose:
        print("  mask %.1fs" % (time.time() - t0), file=sys.stderr)
    # --- ocean
    dist = cv2.distanceTransform((~land_h).astype(np.uint8), cv2.DIST_L2, 3).astype(np.float32)
    n_o = fbm(hh, hw, 6, 4, seed + 11, 0.55)
    ocean = _ocean_color(dist, n_o)
    # --- land
    lat = (90.0 - (np.arange(hh, dtype=np.float32) + 0.5) / hh * 180.0)[:, None]
    alat = np.abs(lat)
    elev_a = fbm(hh, hw, 10, 6, seed + 1, 0.52)
    ridge = fbm(hh, hw, 14, 5, seed + 2, 0.5, ridged=True)
    moist = fbm(hh, hw, 7, 5, seed + 3, 0.55)
    inland = cv2.distanceTransform(land_h.astype(np.uint8), cv2.DIST_L2, 3).astype(np.float32)
    cont = 1.0 - np.exp(-inland / 55.0)
    elev = np.clip(0.42 * elev_a + 0.58 * ridge * (0.35 + 0.65 * cont), 0, 1)
    elev = np.clip((elev - 0.15) / 0.7, 0, 1) * (0.25 + 0.75 * cont) + 0.0
    # biome weights
    g = lambda x: np.exp(-x * x)
    trop = g((alat - 4) / 13)
    dry = g((alat - 27) / 10)
    taiga = np.clip((alat - 52) / 14, 0, 1)
    polar = np.clip((alat - 66) / 9, 0, 1)
    polar = polar * polar * (3 - 2 * polar)
    desert = dry * np.clip((0.55 - moist) * 3.4, 0, 1)
    steppe = dry * np.clip((0.72 - moist) * 2.2, 0, 1) * (1 - desert)
    c_temp, c_trop, c_steppe = _rgb("#3E6439"), _rgb("#2A5A30"), _rgb("#7B8745")
    c_desert, c_tai, c_mount, c_snow = _rgb("#BDA06F"), _rgb("#38573F"), _rgb("#7A6A53"), _rgb("#EDF4F8")
    col = c_temp[None, None, :] * np.ones((hh, hw, 1), np.float32)
    def mix(c, w):
        nonlocal col
        col = col * (1 - w[..., None]) + c[None, None, :] * w[..., None]
    mix(c_trop, np.clip(trop * 0.85, 0, 1) * np.ones_like(moist))
    mix(c_steppe, np.clip(steppe, 0, 1))
    mix(c_desert, np.clip(desert, 0, 1))
    mix(c_tai, np.clip(taiga, 0, 1) * np.ones_like(moist))
    sm = lambda x: x * x * (3 - 2 * x)
    m_amt = sm(np.clip((elev - 0.38) / 0.28, 0, 1))
    mix(c_mount, m_amt)
    s_amt = np.maximum(sm(np.clip((elev - 0.72) / 0.16, 0, 1)), polar)
    mix(c_snow, s_amt)
    # tonal variation
    tone = fbm(hh, hw, 40, 4, seed + 5, 0.6)
    col *= (0.86 + 0.28 * tone)[..., None]
    # hillshade (light from NW)
    es = cv2.GaussianBlur(elev, (0, 0), 1.0)
    sx = cv2.Sobel(es, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    sy = cv2.Sobel(es, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    K = 38.0
    shade = (K * sx * 0.5 + K * sy * 0.5 + 0.7) / np.sqrt(1 + K * K * (sx * sx + sy * sy)) / 0.704
    mult = np.clip(1.0 + 1.9 * (shade - 1.0), 0.45, 1.55)
    col *= mult[..., None]
    # relief reads also as slight brightness with elevation
    col *= (0.92 + 0.22 * elev)[..., None]
    # bright coast fringe (beach/shelf transition)
    col = np.clip(col, 0, 255)
    land_rgb = cv2.resize(col.astype(np.uint8), (TW, TH), interpolation=cv2.INTER_CUBIC)
    ocean_rgb = cv2.resize(np.clip(ocean, 0, 255).astype(np.uint8), (TW, TH), interpolation=cv2.INTER_CUBIC)
    del col, ocean, dist, inland
    out = np.empty((TH, TW, 4), np.uint8)
    band = 512
    for r0 in range(0, TH, band):
        a = mask[r0:r0 + band].astype(np.float32)[..., None] / 255.0
        o = ocean_rgb[r0:r0 + band].astype(np.float32) * (1 - a) + land_rgb[r0:r0 + band].astype(np.float32) * a
        out[r0:r0 + band, :, :3] = np.clip(o, 0, 255).astype(np.uint8)
        out[r0:r0 + band, :, 3] = mask[r0:r0 + band]
    if verbose:
        print("  procedural basemap %dx%d built in %.1fs" % (TW, TH, time.time() - t0), file=sys.stderr)
    return out


def build_flat(TW=4096, TH=2048):
    out = np.zeros((TH, TW, 4), np.uint8)
    out[..., :3] = _rgb("#134E69").astype(np.uint8)
    for lon in range(-180, 181, 15):
        x = int((lon + 180) / 360 * (TW - 1))
        out[:, max(0, x - 1):x + 1, :3] = _rgb("#1B6485").astype(np.uint8)
    for lat in range(-75, 90, 15):
        y = int((90 - lat) / 180 * (TH - 1))
        out[max(0, y - 1):y + 1, :, :3] = _rgb("#1B6485").astype(np.uint8)
    return out


def load_imagery(path, regions, TW=8192):
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        raise IOError(path)
    h, w = im.shape[:2]
    if abs(w / h - 2.0) > 0.05:
        im = cv2.resize(im, (w, w // 2))
    h, w = im.shape[:2]
    if w > TW:
        im = cv2.resize(im, (TW, TW // 2), interpolation=cv2.INTER_AREA)
    h, w = im.shape[:2]
    if regions:
        mask = raster_land(regions, w, h)
    else:
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        blue = (hsv[..., 0] > 82) & (hsv[..., 0] < 130) & (hsv[..., 2] < 170)
        mask = np.where(blue, 0, 255).astype(np.uint8)
    return np.dstack([im, mask])


# --------------------------------------------------------------------------------------------- grading (texel level)
def grade_texture(tex, mode):
    """Return BGRA uint8 graded for mode in satellite|dark|pastel."""
    out = tex.copy()
    bgr = tex[..., :3].astype(np.float32)
    a = tex[..., 3:4].astype(np.float32) / 255.0
    lum = (bgr[..., 0] * 0.114 + bgr[..., 1] * 0.587 + bgr[..., 2] * 0.299)[..., None] / 255.0
    if mode == "satellite":
        # light saturation / contrast lift so the map reads colourful on a phone
        hsv = cv2.cvtColor(tex[..., :3], cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * 1.10, 0, 255)
        rgb = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
        rgb = np.clip((rgb - 128) * 1.06 + 128, 0, 255)
        out[..., :3] = rgb.astype(np.uint8)
    elif mode == "dark":
        ocean = _rgb("#0E1F2D")[None, None, :] * (0.82 + 0.9 * np.clip(lum - 0.12, -0.1, 0.5))
        land = _rgb("#2A2D32")[None, None, :] * (0.72 + 1.0 * np.clip(lum - 0.12, -0.1, 0.8))
        o = ocean * (1 - a) + land * a
        out[..., :3] = np.clip(o, 0, 255).astype(np.uint8)
    elif mode == "pastel":
        ocean = _rgb("#8FD4DF")[None, None, :] * (0.93 + 0.5 * np.clip(lum - 0.2, -0.1, 0.3))
        land = _rgb("#D5F1F3")[None, None, :] * (0.80 + 0.45 * np.clip(lum, 0, 1))
        o = ocean * (1 - a) + land * a
        out[..., :3] = np.clip(o, 0, 255).astype(np.uint8)
    return out


class Basemap:
    def __init__(self, geo, cfg, cache_dir, out_w, out_h, max_tex_w=8192, verbose=True):
        self.W, self.H = out_w, out_h
        self.tier = 3
        self.verbose = verbose
        self.tex = None
        self.graded = {}
        self.pyr = {}
        cfg = cfg or {}
        regions = geo.all_country_regions() if geo else []
        imagery = None
        p = cfg.get("imagery")
        cands = []
        if p:
            cands.append(p)
        cands += sorted(glob.glob(os.path.join(SKILL_ROOT, "assets", "imagery", "*.jpg")) + glob.glob(os.path.join(SKILL_ROOT, "assets", "imagery", "*.png")) + glob.glob(os.path.join(SKILL_ROOT, "assets", "imagery", "*.tif")))
        if geo and geo.test_world:
            cands = [c for c in cands]  # test world procedural only (explicit imagery still honoured)
        for c in cands:
            cp = c if os.path.isabs(c) else (os.path.join(geo.base_dir, c) if geo else c)
            if not os.path.exists(cp):
                cp2 = os.path.join(SKILL_ROOT, c)
                cp = cp2 if os.path.exists(cp2) else cp
            if os.path.exists(cp):
                imagery = cp
                break
        if imagery:
            try:
                self.tex = load_imagery(imagery, regions, max_tex_w)
                self.tier = 1
                self._log("basemap tier 1: real imagery %s" % os.path.basename(imagery))
            except Exception as e:
                print("[basemap] imagery failed (%s) -> procedural" % e, file=sys.stderr)
        if self.tex is None and regions:
            os.makedirs(cache_dir, exist_ok=True)
            key = hashlib.md5(("%s|%s|%d|%s" % (geo.countries_path, os.path.getmtime(geo.countries_path), max_tex_w, "v3")).encode()).hexdigest()[:12]
            cp = os.path.join(cache_dir, "procedural_%s.npy" % key)
            if os.path.exists(cp):
                self.tex = np.load(cp, mmap_mode="r")
                self.tex = np.ascontiguousarray(self.tex)
            else:
                self._log("building procedural satellite basemap (one-time, cached)...")
                self.tex = build_procedural(regions, max_tex_w, max_tex_w // 2, verbose=verbose)
                try:
                    np.save(cp, self.tex)
                except Exception:
                    pass
            self.tier = 2
            self._log("basemap tier 2: procedural from polygons")
        if self.tex is None:
            print("[basemap] WARNING: no imagery and no polygons -> flat tier-3 basemap", file=sys.stderr)
            self.tex = build_flat()
            self.tier = 3
        self.TH, self.TW = self.tex.shape[:2]
        self.vig = self._vignette()

    def _log(self, m):
        if self.verbose:
            print("[basemap]", m, file=sys.stderr)

    def _vignette(self):
        W, H = self.W, self.H
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H * 0.5) / (H / 2)) ** 2) / 1.2
        v = 1.0 - 0.22 * np.clip(r, 0, 1.2) ** 2.2
        return np.clip(v, 0.6, 1.0).astype(np.float32)[..., None]

    def _levels(self, mode):
        if mode not in self.pyr:
            g = grade_texture(self.tex, mode) if mode != "raw" else self.tex
            lv = [np.ascontiguousarray(g)]
            for _ in range(4):
                lv.append(cv2.pyrDown(lv[-1]))
            self.pyr[mode] = lv
        return self.pyr[mode]

    def render(self, cam, mode="satellite", haze=None):
        """Returns (BGR uint8 HxWx3, land mask uint8 HxW) for camera cam."""
        W, H = self.W, self.H
        lon, lat, sky, depth, us, vs = cam.ground_lonlat_grid(16)
        levels = self._levels(mode)
        eff = cam.Wpx * 0.85
        li = int(np.clip(np.floor(np.log2(self.TW / max(eff, 1.0))), 0, len(levels) - 1))
        tex = levels[li]
        th, tw = tex.shape[:2]
        tx = (lon + 180.0) / 360.0 * tw
        ty = np.clip((90.0 - lat) / 180.0 * th, 0, th - 1.001)
        m1 = cv2.resize(tx.astype(np.float32), (len(us) * 16, len(vs) * 16), interpolation=cv2.INTER_LINEAR)[:H, :W]
        m2 = cv2.resize(ty.astype(np.float32), (len(us) * 16, len(vs) * 16), interpolation=cv2.INTER_LINEAR)[:H, :W]
        img = cv2.remap(tex, m1, m2, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        bgr = img[..., :3]
        # far-distance haze toward horizon colour (depth grows toward the top of frame)
        d_r = cv2.resize((depth / cam.d).astype(np.float32), (len(us) * 16, len(vs) * 16), interpolation=cv2.INTER_LINEAR)[:H, :W]
        hz = np.clip((d_r - 1.55) / 2.5, 0, 0.55)[..., None]
        hc = np.array(haze if haze is not None else (60, 50, 30), np.float32)  # dark teal-ish bgr
        if hz.max() > 0.01:
            bgr = (bgr.astype(np.float32) * (1 - hz) + hc * hz).astype(np.uint8)
        return bgr, img[..., 3]

    def apply_vignette(self, frame):
        return np.clip(frame.astype(np.float32) * self.vig, 0, 255).astype(np.uint8)
