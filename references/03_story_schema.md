# story.json — engine schema (v1)

`scripts/engine/render_story.py story.json --out out.mp4 [--preview] [--audio voice.wav]`
renders a 1080x1920 / 30 fps MP4. Every animated value is a pure function of time `t`
(deterministic, no glitches). All times are **absolute seconds from video start**.
All coordinates are **[lon, lat]** in degrees. Unknown keys are ignored; missing keys use the defaults shown.

```jsonc
{
  "meta": {
    "title": "Why 80% of Americans live east of this line",
    "lang": "en",                       // "en" | "hi"  (hi => captions in Hinglish unless a Devanagari font exists)
    "duration": 60.0,                   // MUST equal the voiceover length (audio is master clock)
    "fps": 30, "width": 1080, "height": 1920,
    "mood": "geo_curious"               // geo_curious | geo_tense | geo_epic | geo_playful (music/SFX flavour)
  },

  "geo": {                              // where polygons come from (all optional, engine auto-discovers assets/)
    "countries": "assets/geo/countries.geojson",
    "admin1":    "assets/geo/admin1.geojson",
    "imagery":   "assets/imagery/world.jpg",         // equirectangular satellite image (Blue Marble)
    "relief":    null,                                // optional grayscale equirect hillshade/DEM
    "custom": {                         // hand-authored polygons (mountain ranges, strips, zones). key -> polygon(s)
      "rockies": { "polygon": [[-125,49],[-114,52],[-105,48]], "color": "#FFC21A" }
    }
  },

  "captions": [                         // 2-5 words each, word-synced to the voiceover (see 04_audio_sfx_sync.md)
    { "t0": 0.00, "t1": 1.60, "text": "Why do 80% of all Americans" }
  ],

  "shots": [
    {
      "id": 1, "t0": 0.0, "t1": 4.2,
      "mode": "satellite",              // satellite | dark | pastel   (see 01_visual_bible.md §2)
      "camera": {
        "from": { "lon": -98, "lat": 40, "zoom": 4.2, "pitch": 38, "bearing": 0 },
        "to":   { "lon": -98, "lat": 41, "zoom": 4.5, "pitch": 40, "bearing": -3 },
        "ease": "inOutCubic",           // linear | inOutCubic | outExpo | inOutSine
        "drift": { "zoom": 0.06, "bearing": 2 }   // extra slow push-in/roll across the shot (never static)
      },
      "transition_in": "cut",           // cut | whip | dissolve | zoom_through | flash
      "layers": [ /* see below */ ]
    }
  ],

  "sfx": "auto"                         // "auto" = engine derives SFX list from layer events; or an explicit list:
                                        // [{ "t": 1.2, "name": "pop", "gain_db": -6 }]
}
```

Zoom scale (at 1080 px width): `world_width_px = 256 * 2^zoom`. Whole globe ≈ 2.3 · continent (USA, India) ≈ 4.0–4.6 ·
medium country ≈ 5.0–5.8 · region/state ≈ 6–7.5 · strait/island group ≈ 9–11 · town ≈ 13+ (needs hi-res imagery;
otherwise use `dark` mode vector scene). `pitch` 0 = top-down, 35–50 = the cinematic tilted look of the references. `bearing` in degrees.

## Layers (all share: `id`, `t0`, `t1` (default = shot end), `z` draw order, `delay`)

| `type` | purpose | key fields |
|---|---|---|
| `region` | highlight a country / state / custom polygon | `ref`, `fill{color,alpha,flag,hatch,texture}`, `outline{color,width,trace,glow}`, `flash`, `clip{lon:[a,b],lat:[a,b]}`, `dim_others` |
| `line` | route / meridian / border / laser | `pts`, `style` (solid \| dashed \| glow \| laser \| meridian \| tape), `color`, `width`, `draw` (seconds to draw), `travel_icon`, `end_x` |
| `label` | map text | `text`, `at` or `follow_ref`, `style` (pop \| type \| glow \| outline \| big_name), `size`, `color`, `leader`, `curve_along`, `pill` |
| `counter` | big animated number | `from`,`to`,`suffix`,`decimals`,`at`,`color`,`dur`,`badge`,`people{count,lit}` |
| `people` | silhouette cluster | `at`,`count`,`lit`,`color`,`stagger`,`size` |
| `pin` | circular icon pin | `at`,`kind` (info \| danger \| prohibit),`icon`,`color`,`text`,`ring_color` |
| `measure` | double-headed distance arrow | `a`,`b`,`text`,`text2`,`color` |
| `arrow` | curved bezier arrow | `from`,`to`,`bend`,`color`,`width` |
| `flag` | flag sprite (cartoon eyes optional) | `iso`,`at`,`size`,`eyes`,`prop`,`crown` |
| `sticker` | emoji / icon / character cut-out with white sticker border | `emoji` or `icon`,`at`,`size`,`bob` |
| `bubble` | speech bubble | `text`,`at`,`tail`,`style` |
| `stamp` | rubber stamp slam | `text`,`at`,`angle`,`color`,`shake` |
| `radar` | pulsing concentric rings on a point | `at`,`color`,`rings`,`period` |
| `clouds` | 3D-ish clouds with ground shadows | `from`,`to`,`count`,`blocked_at` (clouds stop / dissolve at x) |
| `timecard` | stacked time / date label pair (date-line scene) | `left{title,sub}`,`right{title,sub}`,`at`,`arrow` |
| `burst` | star-burst / flash at a point | `at`,`color`,`size` |
| `rank` | blueprint ranking bars | `items[{name,value,color,flag}]` |

Anything not listed is not supported: compose it from the above instead of inventing keys.

### `ref` formats
`"US"` or `{"iso":"US"}` — country · `{"iso":"US","admin1":"California"}` — state/province · `{"custom":"rockies"}` — polygon from `geo.custom` ·
`{"union":["RU","US"]}` — union · `{"bbox":[w,s,e,n]}`.

### Animation vocabulary (field `anim` on any layer; defaults come from the layer type)
`pop` (0→1.14→1 over 0.24 s, ease-out-back) · `type` (0.04 s/char) · `fade` · `slide_up` · `wipe` · `count` · `draw` (0→100 % stroke) ·
`slam` (2.2→1 in 0.14 s + camera shake) · `bob` (idle sine float) · `pulse`.
Each layer also gets an automatic exit (`out`: fade 0.2 s) unless `"hold": true`.

### Events → SFX (when `"sfx":"auto"`)
region flash → `pop` · label pop/pin → `pop` · counter → `tick` loop · type → `tick` per 2 chars · shot whip/zoom_through → `whoosh`
· radar → `ping` · stamp/slam/strike → `thud` · laser/burst → `sparkle` · prohibit pin / danger → `warn` · measure arrow → `swish`.

### Minimal valid example
See `scripts/engine/examples/demo_story.json` (synthetic world; renders in < 1 min at `--preview`).
See also scripts\/engine\/SCHEMA_NOTES.md for extra keys (flag_image, thousands, curve_along, end_x, ...).
