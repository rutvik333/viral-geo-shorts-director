# 05 - Map data, flags, icons, fonts - and the fallback ladder

## Why this file exists
The look in the references needs **(a) country/state polygons and (b) satellite imagery**. Those are free public datasets but they are not shipped inside this ZIP
(and the Claude workspace usually has no internet for the shell). Without them the engine only has a synthetic toy world - fine for testing, **never for a final video**.

## What the engine auto-detects (first hit wins)
1. `assets/geo/countries.geojson` (Natural Earth admin-0, 50m recommended; also `ne_50m_admin_0_countries.geojson`, `ne_110m_...`), `assets/geo/admin1.geojson` (states/provinces, optional).
2. `assets/imagery/world.jpg|png|tif` - an **equirectangular** world picture (2:1). Best: NASA Blue Marble (Next Generation with topography & bathymetry). Good: Natural Earth `NE1_50M_SR_W` (10800x5400 natural-colour shaded relief). The engine downsizes to <= 8192x4096 and grades it.
3. No imagery but polygons present -> **Tier 2**: the engine builds a procedural satellite-look (bathymetry gradient, biome colours by latitude, noise-based hillshade). Looks colourful and natural enough for a Short; use it if Tier 1 is impossible.
`python3 scripts/check_env.py` prints which tier you will get. **Final videos need Tier 1 or 2.**

## Fallback ladder (do these in order, silently, until check_env says Tier 1/2)
1. **Look inside the skill**: `assets/geo`, `assets/imagery` (the user may have dropped files in the ZIP).
2. **Look for user uploads**: `find /mnt/user-data -iname "*countries*" -o -iname "*admin*" -o -iname "*world*" -o -iname "*blue*marble*" -o -iname "ne_*"`; import with
   `python3 scripts/fetch_assets.py --local <paths>` (handles .geojson/.json, .zip, .tif/.jpg/.png).
3. **Try the network**: `python3 scripts/fetch_assets.py` (hosts: raw.githubusercontent.com, naturalearth.s3.amazonaws.com). Works on plans/environments where those domains are allowed. Do not retry with other commands if the proxy refuses.
4. **Small-subject topics only** (an island, a strait, an enclave, a line, a mountain range): author the few needed polygons yourself as `geo.custom` polygons (30-150 vertices of real coordinates you are sure about, from searched sources) and use a procedural base map. Large-country outlines must never be hand-drawn.
5. **Ask the user - the single permitted question** (Hindi, <= 4 lines): "Map ke liye 2 free files chahiye (ek baar): (1) Natural Earth countries GeoJSON `ne_50m_admin_0_countries.geojson` - naturalearthdata.com ya github.com/nvkelso/natural-earth-vector/geojson, (2) Blue Marble / Natural Earth `NE1_50M_SR_W` world image (jpg/tif) - visibleearth.nasa.gov ya naturalearthdata.com. Chat me attach kar do. Phir skill ZIP ke `assets/` folder me daal dena to dobara nahi maangunga."
   Then import with `fetch_assets.py --local`, continue the build without further questions.
Tell the user (one line at the end) which tier was used. Never silently deliver Tier-3/synthetic output as final.

## Flags
Hero flags come from **Noto Color Emoji** (regional-indicator pair from the ISO-2 code; installed at `/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf`). The engine upsizes + sharpens them. Better: if a flag PNG/SVG is available (user upload) pass `fill.flag_image`.
Rules: real colours only, never recolour; flag-fill for hero countries (first 3 s and key islands/enclaves); flag stickers with eyes only for humour beats. Check every flag against the country in the sentence (a wrong flag is a fact error). Disputed/de-facto entities: neutral colour fill, no flag.

## Icons & stickers
Emoji (Noto Color Emoji) cover pins and stickers: castle, scale/gavel, scroll, church, lock, skull, crown, passport, shield, soldier, plane, train, ship, car, mountain, water drop, cloud, wheat, oil, police, bear, fire, snow, city, clock, rocket, hiker, people (names in `layers.py: ICON_EMOJI`; you can also pass the emoji character directly).
Landmark stickers (Statue of Liberty, Eiffel tower, Taj Mahal, Big Ben...) use their emoji with a white sticker border. For real character cut-outs the user must supply PNGs with transparency - never download or draw copyrighted characters (film characters, cartoon mascots). Pop-culture gags are done with generic stickers (emoji of a clock + two people, a DeLorean-like car emoji) and a speech bubble instead.
Material Design icons are installed (`/usr/local/lib/python3.13/dist-packages/material/templates/.icons/material/*.svg`, 7000+) but are monochrome; use only if an emoji does not exist (rasterise via Playwright Chromium).

## Fonts (installed here, verified)
Inter (static OTF in `/usr/share/fonts/opentype/inter/`), Montserrat variable, Fira Sans, DejaVu, Liberation, Noto Sans CJK, Noto Color Emoji. **No Roboto, no Devanagari font** -> Hindi videos: captions in Hinglish Roman letters; labels English.
If `check_env.py` reports a Devanagari font, Devanagari captions are allowed - but then set the caption font explicitly in the engine (`util.get_font`).

## Imagery tips
- Deep zooms (>= zoom 8) on 8192-px imagery are blurry (~5 km/px). For island/town dives use Mode B (Dark Focus) with glowing vector shapes + flag fills + stickers (this is what hides the lack of hi-res imagery) or a hi-res crop supplied by the user.
- Keep one imagery file for the whole video so lighting stays consistent.
