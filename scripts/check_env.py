#!/usr/bin/env python3
"""Run FIRST. Tells you what this machine can do and which map-quality tier you will get."""
import glob, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ok = lambda b: "OK   " if b else "MISS "


def fonts():
    out = {}
    out["Inter (captions/labels)"] = os.path.exists("/usr/share/fonts/opentype/inter/Inter-Medium.otf")
    out["Montserrat (counters)"] = bool(glob.glob("/usr/share/fonts/truetype/google-fonts/ofl/montserrat/Montserrat*.ttf"))
    out["Noto Color Emoji (flags/stickers)"] = os.path.exists("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
    try:
        r = subprocess.run(["fc-list", ":lang=hi", "family"], capture_output=True, text=True).stdout.lower()
        out["Devanagari font (Hindi captions)"] = any(k in r for k in ("devanagari", "mangal", "lohit", "hind", "mukta", "tiro"))
    except Exception:
        out["Devanagari font (Hindi captions)"] = False
    return out


def main():
    print("== viral-geo-shorts-director environment check ==")
    print(ok(shutil.which("ffmpeg")), "ffmpeg", "(libx264: %s)" % ("yes" if shutil.which("ffmpeg") and b"libx264" in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True).stdout else "NO"))
    for m in ("numpy", "cv2", "PIL", "scipy"):
        try:
            __import__(m); print(ok(True), "python:", m)
        except Exception:
            print(ok(False), "python:", m)
    for k, v in fonts().items():
        print(ok(v), k)
    geo = [p for p in glob.glob(os.path.join(ROOT, "assets", "geo", "*.geojson")) + glob.glob(os.path.join(ROOT, "assets", "geo", "*.json"))]
    img = glob.glob(os.path.join(ROOT, "assets", "imagery", "*.jpg")) + glob.glob(os.path.join(ROOT, "assets", "imagery", "*.png")) + glob.glob(os.path.join(ROOT, "assets", "imagery", "*.tif"))
    print(ok(bool(geo)), "REAL country borders (assets/geo/countries.geojson):", [os.path.basename(g) for g in geo] or "none")
    print(ok(bool(img)), "REAL satellite image (assets/imagery/world.jpg):", [os.path.basename(g) for g in img] or "none")
    tier = 1 if (geo and img) else 2 if geo else 0
    print()
    if tier == 1:
        print("MAP QUALITY: TIER 1 - real satellite imagery + real borders (best, matches the reference videos).")
    elif tier == 2:
        print("MAP QUALITY: TIER 2 - real borders + procedural satellite-look terrain (colourful, good; add world.jpg for the photoreal look).")
    else:
        print("MAP QUALITY: NO REAL GEO DATA - only the synthetic test world exists. Do NOT deliver a final video on it.")
        print("  -> see references/05_assets_and_fallbacks.md : get the two free files (1 min) or use the fallback ladder.")
    sys.exit(0 if tier else 2)


if __name__ == "__main__":
    main()
