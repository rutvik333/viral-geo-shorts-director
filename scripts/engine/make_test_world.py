#!/usr/bin/env python3
"""Generate a SYNTHETIC world (hand-drawn blob countries + a few rough real-ish shapes) so the engine can be tested
without downloading real data.  Output: assets/geo/test_world/{countries.geojson, admin1.geojson, imagery.jpg}

The shapes are NOT accurate - never use this world for a published video."""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SK = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(SK, "assets", "geo", "test_world")


def blob(cx, cy, rx, ry, seed, rough=0.12, n=90):
    rng = np.random.default_rng(seed)
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = np.ones(n)
    for k in range(2, 9):
        r += rng.normal(0, rough / k ** 0.8) * np.cos(k * th + rng.uniform(0, 6.28))
    return [[round(cx + rx * r[i] * math.cos(th[i]), 3), round(cy + ry * r[i] * math.sin(th[i]), 3)] for i in range(n)] + [[0, 0]]


def close(ring):
    return ring + [ring[0]]


US = [(-124.7, 48.4), (-123.0, 48.9), (-95.2, 49.0), (-89.5, 48.0), (-84.8, 46.5), (-82.5, 45.3), (-83.0, 42.0), (-79.0, 43.3),
      (-75.0, 44.9), (-71.5, 45.0), (-69.2, 47.4), (-67.0, 44.8), (-70.0, 43.7), (-70.8, 42.0), (-74.0, 40.6), (-75.5, 38.0),
      (-76.0, 36.9), (-75.5, 35.3), (-78.5, 33.8), (-81.0, 31.5), (-80.0, 26.8), (-80.4, 25.2), (-81.8, 26.1), (-82.8, 28.0),
      (-84.0, 30.1), (-86.5, 30.4), (-89.5, 30.2), (-89.4, 29.0), (-91.0, 29.2), (-94.0, 29.6), (-97.2, 27.6), (-97.2, 25.9),
      (-99.1, 26.4), (-100.7, 29.2), (-102.4, 29.8), (-104.5, 29.6), (-106.5, 31.8), (-108.2, 31.8), (-111.0, 31.3),
      (-114.8, 32.5), (-117.1, 32.5), (-118.5, 34.0), (-120.6, 34.5), (-122.5, 37.5), (-124.2, 40.3), (-124.5, 43.0), (-124.0, 46.2)]
MEXICO = [(-117.1, 32.5), (-114.8, 32.5), (-111.0, 31.3), (-108.2, 31.8), (-106.5, 31.8), (-104.5, 29.6), (-102.4, 29.8),
          (-100.7, 29.2), (-99.1, 26.4), (-97.2, 25.9), (-97.8, 22.0), (-96.0, 19.0), (-94.5, 18.2), (-91.0, 18.7), (-90.4, 21.0),
          (-87.0, 21.5), (-87.5, 18.5), (-89.1, 17.8), (-91.4, 17.8), (-92.2, 14.5), (-94.5, 16.2), (-97.0, 15.9), (-101.0, 17.3),
          (-105.5, 20.0), (-105.3, 22.5), (-109.0, 25.5), (-112.5, 29.0), (-114.7, 31.8)]
CANADA = [(-141, 69.6), (-125, 70), (-110, 69), (-85, 69), (-75, 62), (-65, 60), (-60, 55), (-56, 50), (-60, 46.5), (-64, 46),
          (-67.0, 44.8), (-69.2, 47.4), (-71.5, 45.0), (-75.0, 44.9), (-79.0, 43.3), (-83.0, 42.0), (-82.5, 45.3), (-84.8, 46.5),
          (-89.5, 48.0), (-95.2, 49.0), (-123.0, 48.9), (-124.7, 48.4), (-127, 50.5), (-131, 54.5), (-136, 59), (-141, 60.3)]
ALASKA = [(-141, 69.6), (-141, 60.3), (-136, 59), (-140, 59.8), (-148, 60), (-152, 59), (-158, 56.5), (-164, 54.5), (-160, 58),
          (-165, 60.5), (-166, 62.5), (-161, 64.5), (-168.1, 65.6), (-163, 67), (-166, 68.8), (-156, 71.3)]
RUSSIA = [(27, 60), (30, 70), (40, 68), (60, 69), (80, 73), (105, 77), (140, 72), (160, 70), (170, 70), (180, 68.5), (180, 64.5),
          (172, 64.3), (170, 60), (164, 60), (162, 57), (156, 51), (155, 57), (143, 59), (137, 54), (141, 52), (135, 43), (131, 43),
          (131, 47), (120, 53), (110, 50), (98, 51), (88, 49), (80, 51), (70, 55), (60, 51), (50, 51), (47, 45), (40, 44),
          (37, 47), (31, 52), (28, 56)]
CHUKOTKA = [(-180, 68.5), (-176, 69.0), (-170.5, 66.2), (-171.5, 65.6), (-178, 64.6), (-180, 64.5)]

# (iso2, iso3, name, cx, cy, rx, ry)
BLOBS = [
    ("GB", "GBR", "United Kingdom", -2.5, 54, 2.2, 4), ("FR", "FRA", "France", 2.5, 46.6, 5, 3.6), ("DE", "DEU", "Germany", 10.3, 51, 3, 3.2),
    ("ES", "ESP", "Spain", -3.7, 40, 5, 3.2), ("IT", "ITA", "Italy", 12.6, 42.5, 2.3, 4.5), ("UA", "UKR", "Ukraine", 31, 49, 8, 2.8),
    ("TR", "TUR", "Turkey", 35, 39, 8, 2.2), ("EG", "EGY", "Egypt", 30, 26.5, 5, 4.5), ("NG", "NGA", "Nigeria", 8, 9.5, 5, 4),
    ("ZA", "ZAF", "South Africa", 24.5, -29, 7, 4), ("DZ", "DZA", "Algeria", 3, 28, 10, 6), ("CD", "COD", "Dem. Rep. Congo", 23, -3, 9, 8),
    ("ET", "ETH", "Ethiopia", 40, 8, 6, 5), ("BR", "BRA", "Brazil", -52, -11, 13, 11), ("AR", "ARG", "Argentina", -65, -37, 6, 13),
    ("CO", "COL", "Colombia", -73, 4, 5, 6), ("PE", "PER", "Peru", -75, -10, 5, 7), ("CN", "CHN", "China", 103, 35, 18, 10),
    ("IN", "IND", "India", 79, 22, 8, 10), ("JP", "JPN", "Japan", 138, 37, 3, 5), ("AU", "AUS", "Australia", 134, -25, 18, 9),
    ("ID", "IDN", "Indonesia", 115, -2, 14, 3.5), ("KZ", "KAZ", "Kazakhstan", 67, 48, 13, 4.5), ("SA", "SAU", "Saudi Arabia", 45, 24, 9, 6),
    ("IR", "IRN", "Iran", 54, 32, 8, 5), ("MN", "MNG", "Mongolia", 103, 47, 10, 3.2), ("GL", "GRL", "Greenland", -42, 73, 12, 9),
    ("NO", "NOR", "Norway", 10, 63, 4, 7), ("SE", "SWE", "Sweden", 16, 62, 3.5, 7), ("PK", "PAK", "Pakistan", 69, 30, 5, 6),
    ("NZ", "NZL", "New Zealand", 172, -42, 4, 5), ("CU", "CUB", "Cuba", -79, 21.8, 5, 1.3),
]
WORLD_ONLY_HINT = "SYNTHETIC test world - not geographically accurate"


def feature(props, polys):
    if len(polys) == 1:
        g = {"type": "Polygon", "coordinates": [close([list(p) for p in polys[0]])]}
    else:
        g = {"type": "MultiPolygon", "coordinates": [[close([list(p) for p in pl])] for pl in polys]}
    return {"type": "Feature", "properties": props, "geometry": g}


def build():
    feats = []
    feats.append(feature({"NAME": "United States of America", "ISO_A2": "US", "ADM0_A3": "USA"}, [US, ALASKA]))
    feats.append(feature({"NAME": "Canada", "ISO_A2": "CA", "ADM0_A3": "CAN"}, [CANADA]))
    feats.append(feature({"NAME": "Mexico", "ISO_A2": "MX", "ADM0_A3": "MEX"}, [MEXICO]))
    feats.append(feature({"NAME": "Russia", "ISO_A2": "RU", "ADM0_A3": "RUS"}, [RUSSIA, CHUKOTKA]))
    for i, (a2, a3, nm, cx, cy, rx, ry) in enumerate(BLOBS):
        ring = blob(cx, cy, rx, ry, 100 + i)[:-1]
        feats.append(feature({"NAME": nm, "ISO_A2": a2, "ADM0_A3": a3}, [ring]))
    feats.append(feature({"NAME": "Antarctica", "ISO_A2": "AQ", "ADM0_A3": "ATA"},
                         [[(-179, -72), (-120, -74), (-90, -75), (-45, -77), (0, -70), (45, -68), (90, -66), (135, -67), (179, -70), (179, -85), (-179, -85)]]))
    admin = []
    S = lambda name, ring, iso="US": admin.append(feature({"NAME": name, "name": name, "ISO_A2": iso, "ADMIN": "United States of America", "ADM0_A3": "USA"}, [ring]))
    S("Washington", [(-124.7, 48.4), (-123, 48.9), (-117, 49), (-117, 46), (-119, 46), (-123.9, 46.2)])
    S("Oregon", [(-123.9, 46.2), (-119, 46), (-117, 46), (-117, 42), (-124.4, 42)])
    S("California", [(-124.4, 42), (-120, 42), (-120, 39), (-114.6, 35), (-114.8, 32.5), (-117.1, 32.5), (-118.5, 34), (-120.6, 34.5), (-122.5, 37.5), (-124.2, 40.3)])
    S("Texas", [(-106.5, 31.8), (-103, 32), (-103, 36.5), (-100, 36.5), (-100, 34.5), (-94.5, 33.6), (-94, 30), (-97.2, 27.6), (-97.2, 25.9), (-99.1, 26.4), (-100.7, 29.2), (-102.4, 29.8), (-104.5, 29.6)])
    S("New York", [(-79.8, 42.3), (-79, 43.3), (-75, 44.9), (-73.3, 45), (-73.4, 42), (-73.9, 40.7), (-72, 41), (-74.2, 40.5), (-75.4, 39.8), (-75, 42), (-79.7, 42)])
    S("Alaska", ALASKA)
    return {"type": "FeatureCollection", "features": feats}, {"type": "FeatureCollection", "features": admin}


def main():
    os.makedirs(OUT, exist_ok=True)
    c, a = build()
    with open(os.path.join(OUT, "countries.geojson"), "w") as f:
        json.dump(c, f)
    with open(os.path.join(OUT, "admin1.geojson"), "w") as f:
        json.dump(a, f)
    with open(os.path.join(OUT, "README.txt"), "w") as f:
        f.write(WORLD_ONLY_HINT + "\nGenerated by scripts/engine/make_test_world.py. Replace with Natural Earth data for real videos.\n")
    print("wrote", OUT)
    if "--no-imagery" not in sys.argv:
        sys.path.insert(0, HERE)
        try:
            import cv2
            from geo import GeoFile
            import basemap
            gf = GeoFile(os.path.join(OUT, "countries.geojson"))
            tex = basemap.build_procedural(gf.features, 4096, 2048, seed=7)
            cv2.imwrite(os.path.join(OUT, "imagery.jpg"), tex[..., :3], [cv2.IMWRITE_JPEG_QUALITY, 90])
            print("wrote imagery.jpg")
        except Exception as e:  # pragma: no cover
            print("imagery skipped:", e)


if __name__ == "__main__":
    main()
