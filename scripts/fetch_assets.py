#!/usr/bin/env python3
"""Try to download the real map data into assets/ (works only where the network allows these hosts).

  fetch_assets.py            # countries + states + satellite-style imagery
  fetch_assets.py --local PATH [PATH ...]    # import files the user uploaded (geojson/json, zip, tif/jpg/png)

Hosts used: raw.githubusercontent.com (Natural Earth vector), naturalearth.s3.amazonaws.com (Natural Earth raster).
Exit code 0 = at least countries.geojson exists afterwards.
"""
import argparse, glob, os, shutil, subprocess, sys, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GEO = os.path.join(ROOT, "assets", "geo")
IMG = os.path.join(ROOT, "assets", "imagery")
os.makedirs(GEO, exist_ok=True)
os.makedirs(IMG, exist_ok=True)

NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
COUNTRIES = [NE + "ne_50m_admin_0_countries.geojson", NE + "ne_110m_admin_0_countries.geojson"]
ADMIN1 = [NE + "ne_50m_admin_1_states_provinces.geojson", NE + "ne_10m_admin_1_states_provinces.geojson"]
IMAGERY = ["https://naturalearth.s3.amazonaws.com/50m_raster/NE1_50M_SR_W.zip",
           "https://naturalearth.s3.amazonaws.com/50m_raster/HYP_50M_SR_W.zip"]


def get(url, dest):
    try:
        r = subprocess.run(["curl", "-fsSL", "--max-time", "240", "-o", dest, url], capture_output=True, text=True)
        if r.returncode == 0 and os.path.getsize(dest) > 10000:
            return True
        msg = (r.stderr or "").strip().splitlines()[-1:] or ["failed"]
        print("  x", url.split("/")[-1], "->", msg[0][:120])
    except Exception as e:
        print("  x", url, e)
    if os.path.exists(dest):
        os.remove(dest)
    return False


def first_ok(urls, dest):
    for u in urls:
        print("  trying", u)
        if get(u, dest):
            return True
    return False


def to_jpg(src, dst):
    os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = str(2 ** 40)
    import cv2
    im = cv2.imread(src, cv2.IMREAD_COLOR)
    if im is None:
        return False
    h, w = im.shape[:2]
    if w > 8192:
        im = cv2.resize(im, (8192, 4096), interpolation=cv2.INTER_AREA)
    cv2.imwrite(dst, im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return True


def import_local(paths):
    for p in paths:
        b = os.path.basename(p).lower()
        if zipfile.is_zipfile(p):
            tmp = os.path.join(ROOT, ".tmp_unzip")
            shutil.rmtree(tmp, ignore_errors=True)
            with zipfile.ZipFile(p) as z:
                z.extractall(tmp)
            import_local([os.path.join(d, f) for d, _, fs in os.walk(tmp) for f in fs])
            shutil.rmtree(tmp, ignore_errors=True)
        elif b.endswith((".geojson", ".json")):
            low = b
            if "admin_1" in low or "state" in low or "admin1" in low or "province" in low:
                shutil.copy(p, os.path.join(GEO, "admin1.geojson")); print("admin1 <-", p)
            else:
                shutil.copy(p, os.path.join(GEO, "countries.geojson")); print("countries <-", p)
        elif b.endswith((".tif", ".tiff", ".jpg", ".jpeg", ".png")):
            if to_jpg(p, os.path.join(IMG, "world.jpg")):
                print("imagery <-", p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", nargs="+")
    a = ap.parse_args()
    if a.local:
        import_local(a.local)
    else:
        if not os.path.exists(os.path.join(GEO, "countries.geojson")):
            print("[1/3] country borders")
            first_ok(COUNTRIES, os.path.join(GEO, "countries.geojson"))
        if not os.path.exists(os.path.join(GEO, "admin1.geojson")):
            print("[2/3] states / provinces (optional)")
            first_ok(ADMIN1, os.path.join(GEO, "admin1.geojson"))
        if not glob.glob(os.path.join(IMG, "world.*")):
            print("[3/3] satellite-style world image")
            z = os.path.join(IMG, "_dl.zip")
            if first_ok(IMAGERY, z):
                import_local([z])
                os.remove(z)
    ok = os.path.exists(os.path.join(GEO, "countries.geojson"))
    print("\nRESULT: countries=%s admin1=%s imagery=%s" % (ok, os.path.exists(os.path.join(GEO, "admin1.geojson")), bool(glob.glob(os.path.join(IMG, "world.*")))))
    if not ok:
        print("Network refused the hosts. Ask the user to upload the files named in references/05_assets_and_fallbacks.md, then run: fetch_assets.py --local <files>")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
