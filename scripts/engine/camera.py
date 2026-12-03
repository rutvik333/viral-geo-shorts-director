"""Tilted-plane perspective camera over a web-mercator world + camera path interpolation."""
import math
import numpy as np
from geo import merc_y, merc_inv_lat
from util import ease, clamp, lerp

F_DESIGN = 2400.0      # focal length in design pixels (1080 wide) -> perspective strength
CY_FRAC = 0.43         # principal point (where the camera target sits) as fraction of frame height


class Camera:
    def __init__(self, st, W, H):
        self.st = dict(st)
        self.W, self.H = W, H
        self.S = W / 1080.0
        self.lon, self.lat = float(st["lon"]), float(st["lat"])
        self.zoom = float(st["zoom"])
        self.pitch = float(np.clip(st.get("pitch", 0.0), 0.0, 62.0))
        self.bearing = float(st.get("bearing", 0.0))
        self.Wpx = 256.0 * (2.0 ** self.zoom) * self.S
        self.f = F_DESIGN * self.S
        self.d = self.f
        self.cx, self.cy = W / 2.0, H * CY_FRAC
        tp, tb = math.radians(self.pitch), math.radians(self.bearing)
        self.sp, self.cp = math.sin(tp), math.cos(tp)
        self.sb, self.cb = math.sin(tb), math.cos(tb)
        self.xc = (self.lon + 180.0) / 360.0
        self.yc = float(merc_y(self.lat))

    # ------------------------------------------------------------- forward
    def project_norm(self, xn, yn):
        """normalised unwrapped mercator (x 0..1 east, y 0..1 south) -> u, v, depth (arrays)."""
        X = (np.asarray(xn, np.float64) - self.xc) * self.Wpx
        Y = (np.asarray(yn, np.float64) - self.yc) * self.Wpx
        return self.project_rel(X, Y)

    def project_rel(self, X, Y):
        pr = X * self.cb + Y * self.sb
        pu = X * self.sb - Y * self.cb
        depth = self.d + pu * self.sp
        return pr, pu, depth

    def to_screen(self, pr, pu, depth):
        depth = np.maximum(depth, 1.0)
        u = self.cx + self.f * pr / depth
        v = self.cy - self.f * self.cp * pu / depth
        return u, v

    def project_lonlat(self, lon, lat):
        """lon/lat (deg, arrays or scalars) -> (u, v, scale, depth). lon wrapped to the nearest copy to camera."""
        lon = np.asarray(lon, np.float64)
        lat = np.asarray(lat, np.float64)
        dl = ((lon - self.lon + 180.0) % 360.0) - 180.0
        X = dl / 360.0 * self.Wpx
        Y = (merc_y(lat) - self.yc) * self.Wpx
        pr, pu, depth = self.project_rel(X, Y)
        u, v = self.to_screen(pr, pu, depth)
        return u, v, self.f / np.maximum(depth, 1.0), depth

    def project_ring(self, ring, ring_k=None):
        """Ring (unwrapped lon) -> screen Nx2 float polygon with near-plane clipping. Returns (pts, scale_mean)."""
        k = -round((ring.mlon - self.lon) / 360.0) if ring_k is None else ring_k
        X = (ring.lon + 360.0 * k - self.lon) / 360.0 * self.Wpx
        Y = (ring.yn - self.yc) * self.Wpx
        pr = X * self.cb + Y * self.sb
        pu = X * self.sb - Y * self.cb
        near = 40.0
        h = self.d + pu * self.sp - near
        if np.all(h >= 0):
            pass
        elif np.all(h < 0):
            return None
        else:
            pr, pu = _clip_halfplane(pr, pu, h)
            if pr is None:
                return None
        depth = self.d + pu * self.sp
        u, v = self.to_screen(pr, pu, depth)
        pts = np.column_stack([u, v])
        np.clip(pts, -3e5, 3e5, out=pts)
        return pts

    def lonlat_to_screen_scalar(self, lon, lat):
        u, v, s, dp = self.project_lonlat(np.array([lon]), np.array([lat]))
        return float(u[0]), float(v[0]), float(s[0]), float(dp[0])

    # ------------------------------------------------------------- inverse (texture sampling)
    def ground_lonlat_grid(self, step=16):
        W, H = self.W, self.H
        us = np.arange(0, W + step, step, dtype=np.float64)
        vs = np.arange(0, H + step, step, dtype=np.float64)
        uu, vv = np.meshgrid(us, vs)
        dv = self.cy - vv
        den = self.f * self.cp - dv * self.sp
        sky = den <= self.f * 0.02
        den = np.where(sky, self.f * 0.02, den)
        pu = dv * self.d / den
        depth = self.d + pu * self.sp
        pr = (uu - self.cx) * depth / self.f
        X = pu * self.sb + pr * self.cb
        Y = -pu * self.cb + pr * self.sb
        lon = self.lon + X / self.Wpx * 360.0
        yn = np.clip(self.yc + Y / self.Wpx, 0.0001, 0.9999)
        lat = merc_inv_lat(yn)
        return lon, lat, sky, depth, us, vs


def _clip_halfplane(pr, pu, h):
    n = len(pr)
    outx, outy = [], []
    for i in range(n):
        j = (i + 1) % n
        hi, hj = h[i], h[j]
        if hi >= 0:
            outx.append(pr[i]); outy.append(pu[i])
        if (hi >= 0) != (hj >= 0):
            t = hi / (hi - hj)
            outx.append(pr[i] + (pr[j] - pr[i]) * t)
            outy.append(pu[i] + (pu[j] - pu[i]) * t)
    if len(outx) < 3:
        return None, None
    return np.array(outx), np.array(outy)


# ------------------------------------------------------------------------------------------------ camera paths
def _nearest_lon(lon, ref):
    return lon + 360.0 * round((ref - lon) / 360.0)


def interp_state(a, b, p, ease_name="inOutCubic"):
    """Fly-to interpolation between two camera dicts. p in 0..1 (raw progress)."""
    pe = ease(ease_name, p)
    z0, z1 = float(a["zoom"]), float(b["zoom"])
    z = z0 + (z1 - z0) * pe
    # position weight: keeps apparent screen speed constant when zooming (mapbox/van Wijk style)
    if abs(z1 - z0) > 1e-4:
        den = (2.0 ** (-z0) - 2.0 ** (-z1))
        s = (2.0 ** (-z0) - 2.0 ** (-z)) / den if abs(den) > 1e-12 else pe
        s = clamp(s)
    else:
        s = pe
    lon1 = _nearest_lon(float(b["lon"]), float(a["lon"]))
    lon = float(a["lon"]) + (lon1 - float(a["lon"])) * s
    ya, yb = float(merc_y(a["lat"])), float(merc_y(b["lat"]))
    lat = float(merc_inv_lat(ya + (yb - ya) * s))
    return {
        "lon": lon, "lat": lat, "zoom": z,
        "pitch": lerp(float(a.get("pitch", 0)), float(b.get("pitch", 0)), pe),
        "bearing": lerp(float(a.get("bearing", 0)), float(b.get("bearing", 0)), pe),
    }


def whip_state(a, b, p, dip_scale=1.0):
    """Whip-zoom: zoom out + pan + zoom in. p in 0..1."""
    pe = ease("inOutCubic", p)
    lon1 = _nearest_lon(float(b["lon"]), float(a["lon"]))
    ya, yb = float(merc_y(a["lat"])), float(merc_y(b["lat"]))
    zm = (float(a["zoom"]) + float(b["zoom"])) / 2.0
    dx = abs(lon1 - float(a["lon"])) / 360.0
    dy = abs(yb - ya)
    screens = math.hypot(dx, dy) * 256.0 * 2 ** zm / 1080.0
    dip = min(2.6, 0.45 + 0.42 * math.log2(1 + screens)) * dip_scale
    z = lerp(float(a["zoom"]), float(b["zoom"]), pe) - dip * math.sin(math.pi * pe)
    lon = float(a["lon"]) + (lon1 - float(a["lon"])) * pe
    lat = float(merc_inv_lat(ya + (yb - ya) * pe))
    return {"lon": lon, "lat": lat, "zoom": z,
            "pitch": lerp(float(a.get("pitch", 0)), float(b.get("pitch", 0)), pe) + 6 * math.sin(math.pi * pe),
            "bearing": lerp(float(a.get("bearing", 0)), float(b.get("bearing", 0)), pe)}


DEFAULT_DRIFT = {"zoom": 0.06, "bearing": 1.5}
