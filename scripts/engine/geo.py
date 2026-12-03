"""GeoJSON loading, region lookup, custom polygons, lon/lat clipping, mercator helpers (no shapely needed)."""
import json, math, os, sys
import numpy as np

from util import SKILL_ROOT

ISO3_TO_2 = {
    "USA": "US", "RUS": "RU", "CAN": "CA", "MEX": "MX", "BRA": "BR", "ARG": "AR", "CHN": "CN", "IND": "IN", "JPN": "JP",
    "GBR": "GB", "FRA": "FR", "DEU": "DE", "ITA": "IT", "ESP": "ES", "PRT": "PT", "NLD": "NL", "BEL": "BE", "CHE": "CH",
    "AUT": "AT", "POL": "PL", "UKR": "UA", "TUR": "TR", "EGY": "EG", "ZAF": "ZA", "NGA": "NG", "KEN": "KE", "ETH": "ET",
    "AUS": "AU", "NZL": "NZ", "IDN": "ID", "PAK": "PK", "BGD": "BD", "IRN": "IR", "IRQ": "IQ", "SAU": "SA", "ISR": "IL",
    "KOR": "KR", "PRK": "KP", "VNM": "VN", "THA": "TH", "NOR": "NO", "SWE": "SE", "FIN": "FI", "DNK": "DK", "GRC": "GR",
    "KAZ": "KZ", "UZB": "UZ", "AFG": "AF", "CUB": "CU", "COL": "CO", "PER": "PE", "CHL": "CL", "VEN": "VE", "IRL": "IE",
    "ISL": "IS", "GRL": "GL", "NPL": "NP", "LKA": "LK", "MMR": "MM", "MNG": "MN", "ARE": "AE", "DZA": "DZ", "MAR": "MA",
}

ISO2_KEYS = ["iso_a2", "iso_a2_eh", "iso2", "iso3166-1-alpha-2", "iso_3166_1_alpha_2", "wb_a2", "postal", "id2"]
ISO3_KEYS = ["adm0_a3", "iso_a3", "iso_a3_eh", "iso3", "iso3166-1-alpha-3", "shapegroup", "gu_a3", "sov_a3", "a3", "id"]
NAME_KEYS = ["name", "name_en", "name_long", "admin", "shapename", "formal_en", "brk_name", "sovereignt", "name_local"]


def merc_y(lat):
    lat = np.clip(lat, -85.0511, 85.0511)
    return 0.5 - np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)) / (2 * np.pi)


def merc_inv_lat(yn):
    return np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * yn))))


class Ring:
    """A ring with unwrapped longitudes (deg, continuous) and mercator y (0..1, 0=north)."""
    __slots__ = ("lon", "lat", "yn", "mlon")

    def __init__(self, pts):
        pts = np.asarray(pts, dtype=np.float64)[:, :2]
        if len(pts) > 1 and np.allclose(pts[0], pts[-1]):
            pts = pts[:-1]
        lon = np.degrees(np.unwrap(np.radians(pts[:, 0]))) if len(pts) > 1 else pts[:, 0]
        self.lon = lon
        self.lat = pts[:, 1]
        self.yn = merc_y(self.lat)
        self.mlon = float(lon.mean()) if len(lon) else 0.0

    def __len__(self):
        return len(self.lon)

    def subset(self, n):
        r = Ring.__new__(Ring)
        r.lon, r.lat, r.yn = self.lon[:n], self.lat[:n], self.yn[:n]
        r.mlon = self.mlon
        return r

    def area_centroid(self):
        x, y = self.lon, self.lat
        x1, y1 = np.roll(x, -1), np.roll(y, -1)
        cr = x * y1 - x1 * y
        a = cr.sum() / 2.0
        if abs(a) < 1e-9:
            return abs(a), (float(x.mean()), float(y.mean()))
        cx = ((x + x1) * cr).sum() / (6 * a)
        cy = ((y + y1) * cr).sum() / (6 * a)
        return abs(a), (float(cx), float(cy))


class Region:
    """Collection of polygons; polygon = list of Rings (first is outer, rest holes)."""

    def __init__(self, polys, name="", props=None):
        self.polys = polys
        self.name = name
        self.props = props or {}
        self._bbox = None

    def bbox(self):
        """lon_min, lat_min, lon_max, lat_max (unwrapped lon)."""
        if self._bbox is None:
            los = [r.lon.min() for p in self.polys for r in p[:1]]
            has = [r.lon.max() for p in self.polys for r in p[:1]]
            las = [r.lat.min() for p in self.polys for r in p[:1]]
            lah = [r.lat.max() for p in self.polys for r in p[:1]]
            self._bbox = (min(los), min(las), max(has), max(lah))
        return self._bbox

    def centroid(self):
        best, bc = -1, (0, 0)
        for p in self.polys:
            a, c = p[0].area_centroid()
            if a > best:
                best, bc = a, c
        return bc

    def rings(self):
        for p in self.polys:
            for r in p:
                yield r


def _geom_to_polys(g):
    t = g.get("type")
    out = []
    if t == "Polygon":
        out.append([Ring(r) for r in g["coordinates"] if len(r) >= 3])
    elif t == "MultiPolygon":
        for poly in g["coordinates"]:
            out.append([Ring(r) for r in poly if len(r) >= 3])
    elif t == "GeometryCollection":
        for gg in g.get("geometries", []):
            out += _geom_to_polys(gg)
    return [p for p in out if p]


def _props_lc(props):
    return {str(k).lower(): v for k, v in (props or {}).items()}


def _norm(s):
    return str(s).strip().lower()


class GeoFile:
    def __init__(self, path):
        self.path = path
        with open(path, "r", encoding="utf-8") as f:
            gj = json.load(f)
        feats = gj.get("features", []) if gj.get("type") == "FeatureCollection" else [gj]
        self.features = []
        self.by_iso2, self.by_iso3, self.by_name = {}, {}, {}
        for ft in feats:
            g = ft.get("geometry")
            if not g:
                continue
            polys = _geom_to_polys(g)
            if not polys:
                continue
            pl = _props_lc(ft.get("properties"))
            if "id" in ft:
                pl.setdefault("id", ft["id"])
            name = ""
            for k in NAME_KEYS:
                if pl.get(k) not in (None, "", "-99"):
                    name = str(pl[k])
                    break
            reg = Region(polys, name, pl)
            self.features.append(reg)
            for k in ISO2_KEYS:
                v = pl.get(k)
                if isinstance(v, str) and len(v) == 2 and v.isalpha():
                    self.by_iso2.setdefault(v.upper(), []).append(reg)
            for k in ISO3_KEYS:
                v = pl.get(k)
                if isinstance(v, str) and len(v) == 3 and v.isalpha():
                    v = v.upper()
                    self.by_iso3.setdefault(v, []).append(reg)
                    if v in ISO3_TO_2:
                        self.by_iso2.setdefault(ISO3_TO_2[v], []).append(reg)
            for k in NAME_KEYS:
                v = pl.get(k)
                if isinstance(v, str) and v and v != "-99":
                    self.by_name.setdefault(_norm(v), []).append(reg)

    def find(self, key, country=None):
        if key is None:
            return None
        k = str(key)
        res = None
        if len(k) == 2 and k.upper() in self.by_iso2 and country is None:
            res = self.by_iso2[k.upper()]
        elif len(k) == 3 and k.upper() in self.by_iso3 and country is None:
            res = self.by_iso3[k.upper()]
        if res is None:
            res = self.by_name.get(_norm(k))
        if res and country is not None:
            c = str(country).upper()
            sel = []
            for r in res:
                p = r.props
                vals = [str(p.get(x, "")).upper() for x in ("iso_a2", "adm0_a3", "admin", "iso", "country", "sov_a3", "geonunit")]
                if c in vals or ISO3_TO_2.get(c) in vals:
                    sel.append(r)
            res = sel or res
        if not res:
            return None
        seen, uniq = set(), []
        for r in res:
            if id(r) not in seen:
                seen.add(id(r))
                uniq.append(r)
        polys = [p for r in uniq for p in r.polys]
        return Region(polys, uniq[0].name, uniq[0].props)


def _rect_clip_ring(pts, xmin, xmax, ymin, ymax):
    """Sutherland-Hodgman against an axis-aligned rect, pts Nx2 (lon,lat)."""
    def clip(poly, inside, inter):
        out = []
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            ia, ib = inside(a), inside(b)
            if ia and ib:
                out.append(b)
            elif ia and not ib:
                out.append(inter(a, b))
            elif (not ia) and ib:
                out.append(inter(a, b))
                out.append(b)
        return out
    poly = [tuple(p) for p in pts]
    def ix(xv):
        return lambda a, b: (xv, a[1] + (b[1] - a[1]) * (xv - a[0]) / ((b[0] - a[0]) or 1e-12))
    def iy(yv):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (yv - a[1]) / ((b[1] - a[1]) or 1e-12), yv)
    if xmin is not None and poly:
        poly = clip(poly, lambda p: p[0] >= xmin, ix(xmin))
    if xmax is not None and poly:
        poly = clip(poly, lambda p: p[0] <= xmax, ix(xmax))
    if ymin is not None and poly:
        poly = clip(poly, lambda p: p[1] >= ymin, iy(ymin))
    if ymax is not None and poly:
        poly = clip(poly, lambda p: p[1] <= ymax, iy(ymax))
    return np.array(poly) if len(poly) >= 3 else None


def clip_region(reg, lon=None, lat=None):
    """Clip region polygons to lon/lat ranges (values may be None)."""
    xmin, xmax = (lon if lon else (None, None))
    ymin, ymax = (lat if lat else (None, None))
    polys = []
    for poly in reg.polys:
        rings = []
        for i, r in enumerate(poly):
            pts = np.column_stack([r.lon, r.lat])
            # unwrapped lon may be offset by 360 vs. the requested range: shift to match
            if xmin is not None and xmax is not None:
                mid = (xmin + xmax) / 2
                k = round((mid - r.mlon) / 360.0)
                pts = pts.copy()
                pts[:, 0] += 360 * k
            c = _rect_clip_ring(pts, xmin, xmax, ymin, ymax)
            if c is not None:
                rings.append(Ring(c))
            elif i == 0:
                break
        if rings and len(rings[0]) >= 3:
            polys.append(rings)
    return Region(polys, reg.name, reg.props) if polys else None


def poly_from_lonlat(pts):
    return Region([[Ring(pts)]], "custom")


class Geo:
    def __init__(self, cfg, base_dir):
        cfg = cfg or {}
        self.base_dir = base_dir
        self.warnings = []
        self.countries = self.admin1 = None
        self.custom = {}
        self.cfg = cfg
        self.test_world = False
        cpath = self._discover(cfg.get("countries"), ["countries.geojson", "countries.json", "ne_50m_admin_0_countries.geojson", "ne_110m_admin_0_countries.geojson", "ne_10m_admin_0_countries.geojson"])
        apath = self._discover(cfg.get("admin1"), ["admin1.geojson", "states.geojson", "ne_50m_admin_1_states_provinces.geojson", "ne_10m_admin_1_states_provinces.geojson"], test_ok=False)
        tw = os.path.join(SKILL_ROOT, "assets", "geo", "test_world")
        if cpath is None and os.path.exists(os.path.join(tw, "countries.geojson")):
            cpath = os.path.join(tw, "countries.geojson")
            self.test_world = True
            self.warn("no real country polygons found -> using SYNTHETIC test world (run assets setup for real maps)")
        if apath is None and self.test_world and os.path.exists(os.path.join(tw, "admin1.geojson")):
            apath = os.path.join(tw, "admin1.geojson")
        self.countries_path, self.admin1_path = cpath, apath
        if cpath:
            self.countries = GeoFile(cpath)
        if apath:
            self.admin1 = GeoFile(apath)
        for k, v in (cfg.get("custom") or {}).items():
            polys = []
            if "polygons" in v:
                for pp in v["polygons"]:
                    polys.append([Ring(pp)])
            elif "polygon" in v:
                polys.append([Ring(v["polygon"])])
            if polys:
                self.custom[k] = Region(polys, k, v)
        self._cache = {}

    def warn(self, msg):
        if msg not in self.warnings:
            self.warnings.append(msg)
            print("[geo] WARNING:", msg, file=sys.stderr)

    def _discover(self, explicit, names, test_ok=True):
        cands = []
        if explicit:
            cands.append(explicit)
        env = os.environ.get("GEO_ASSETS")
        dirs = [self.base_dir, os.path.join(self.base_dir, "assets", "geo")]
        if env:
            dirs.append(env)
        dirs += [os.path.join(SKILL_ROOT, "assets", "geo")]
        for d in dirs:
            for n in names:
                cands.append(os.path.join(d, n))
        for c in cands:
            p = c if os.path.isabs(c) else os.path.join(self.base_dir, c)
            if os.path.exists(p):
                return p
            p2 = os.path.join(SKILL_ROOT, c)
            if not os.path.isabs(c) and os.path.exists(p2):
                return p2
        return None

    def resolve(self, ref, clip=None):
        """ref -> Region (cached) or None."""
        key = json.dumps([ref, clip], sort_keys=True, default=str)
        if key in self._cache:
            return self._cache[key]
        reg = self._resolve(ref)
        if reg is not None and clip:
            reg = clip_region(reg, clip.get("lon"), clip.get("lat"))
        if reg is None:
            self.warn("region ref not found: %s" % (ref,))
        self._cache[key] = reg
        return reg

    def _resolve(self, ref):
        if ref is None:
            return None
        if isinstance(ref, str):
            if ref.startswith("custom:"):
                return self.custom.get(ref[7:])
            if self.countries:
                r = self.countries.find(ref)
                if r:
                    return r
            if self.admin1:
                r = self.admin1.find(ref)
                if r:
                    return r
            return self.custom.get(ref)
        if isinstance(ref, dict):
            if "custom" in ref:
                return self.custom.get(ref["custom"])
            if "polygon" in ref:
                return poly_from_lonlat(ref["polygon"])
            if "bbox" in ref:
                w, s, e, n = ref["bbox"]
                return poly_from_lonlat([[w, s], [e, s], [e, n], [w, n]])
            if "union" in ref:
                polys = []
                for u in ref["union"]:
                    r = self._resolve(u)
                    if r:
                        polys += r.polys
                return Region(polys, "union") if polys else None
            if "admin1" in ref:
                if self.admin1:
                    return self.admin1.find(ref["admin1"], country=ref.get("iso") or ref.get("country"))
                return None
            if "iso" in ref and self.countries:
                return self.countries.find(ref["iso"])
            if "name" in ref and self.countries:
                return self.countries.find(ref["name"])
        return None

    def all_country_regions(self):
        return self.countries.features if self.countries else []
