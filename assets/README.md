# assets/ - drop the free map data here (once) for real-looking videos

assets/geo/countries.geojson     <- Natural Earth "Admin 0 - Countries" (50m), GeoJSON
assets/geo/admin1.geojson        <- (optional) Natural Earth "Admin 1 - States, Provinces", GeoJSON
assets/imagery/world.jpg         <- equirectangular (2:1) world picture: NASA Blue Marble (best) or Natural Earth NE1_50M_SR_W

Sources: naturalearthdata.com (Downloads), github.com/nvkelso/natural-earth-vector (geojson/), visibleearth.nasa.gov (Blue Marble).
Without them the engine only knows a synthetic test world (assets/geo/test_world/) which is for testing, never for a final video.
Check: python3 scripts/check_env.py
