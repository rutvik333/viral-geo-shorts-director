# Engine notes (additions / behaviour beyond 03_story_schema.md)
- Layer timing: `t0` absolute seconds (default shot start) + optional `delay`; `t1` default = shot end. Exit fade 0.2 s unless `"hold": true`.
- `region`: `fill.flag` = ISO-2 (waving flag fill), `fill.flag_image` = path to a crisp flag image, `fill.alpha`, `fill.hatch`, `outline{color,width,trace,glow,glow_strength}`, `outline:false` to disable, `flash` (default true, `no_flash` to disable),
  `dim_others` (true or 0..1), `clip{lon:[a,b],lat:[a,b]}`, `label` (object or string, drawn at the region centroid), `in_dur`.
- `label.style`: pop | type | glow | outline | big_name; extras `pill` (true or {color}), `leader` + `stem`, `curve_along` (list of [lon,lat]), `angle`, `offset_px`, `follow_ref`.
- `counter`: `thousands:true` for 250,000,000-style numbers; `badge` text pill; `people{count,lit,size,per_row}`.
- `line.style`: solid | dashed | glow | meridian | laser (`color`,`color2`,`glow`) ; `end_x:true` slams a red X + camera shake; `travel_icon` emoji name.
- `pin.kind`: info | danger | prohibit; `icon` = name from layers.ICON_EMOJI or an emoji character.
- `flag`: `eyes`, `mood` (normal|angry), `look`, `crown`, `prop`; `sticker`: `emoji`|`icon`, `flip`, `angle`; `bubble`, `stamp` (-14 deg, slam + shake), `radar` (`radius_deg`), `burst`, `clouds` (`from`,`to`,`count`,`spread`,`blocked_at`,`seed`), `timecard`, `rank`.
- `at` accepts [lon,lat] or a region ref string ("RU") = its centroid.
- Unknown refs/layers never crash: they are skipped with a warning.
- Camera: `camera.from/to` states `{lon,lat,zoom,pitch,bearing}`; `drift{zoom,bearing}` defaults to +0.06 zoom, 1.5 deg sway. `transition_in`: cut | whip (0.3 s) | zoom_through (0.55 s) | dissolve (0.4 s) | flash (0.25 s).
- Output: segments in `<out>_parts/` (resumable), `<out>.sfx.json` written on every run. `--still T --png f.png`, `--preview` (540x960), `--workers N`, `--seg SECONDS`, `--sfx-json-only`.
- Basemap cache: `<story dir>/.geo_cache/` (procedural tier-2 texture, built once ~5 s).
