# 06 - Blueprint authoring, rendering & QA

## 1. From script to story.json (Stage 6 step 3)
1. Take `timeline.json` sentences. For each sentence decide ONE visual idea (see shot grammar in 07, vocabulary in 01 §7). Long sentences may split at commas into 2 sub-beats.
2. Pick camera framing: subject + >= 2 neighbours. Compute `[lon, lat, zoom, pitch, bearing]` from the subject bbox: centre = bbox centre (shift lat +1..2 deg north so the subject sits in the 30-60 % band when pitched); zoom so the subject spans ~60-80 % of the width (zoom ~ log2(1080*0.7 / (256 * lon_span/360))).
3. Alternate pitch 36-48, bearing +-3..10; make `to` = `from` + a purposeful move (toward the next subject, along the feature) AND keep `drift`. Zoom jumps > 1.2 between consecutive shots use `transition_in: "zoom_through"`; distant jumps `"whip"`; mode changes `"dissolve"` or `"flash"`.
4. Layers: trigger times = word times (minus 0.1 s). Every named country -> a `region` layer with `fill.flag` (hero) or semantic colour; first mention only gets the flash-in; later mentions re-use a light outline pulse.
5. Add a counter/measure/pin/line for each number. Add 2-4 humour/character beats (flag with eyes, sticker, bubble, stamp) where the sentence supports it.
6. Captions array from `timeline.json` (merge/split to keep 2-4 words).
7. `meta.duration` = audio length. Last shot ends exactly at the duration.
Template to start from: `scripts/engine/examples/demo_story.json`.

## 2. Preview loop (cheap)
```
cd <skill>/scripts/engine
python3 render_story.py story.json --still 3.4 --png /scratch/f.png      # one full-res (1080x1920) frame at t=3.4 s
python3 render_story.py story.json --preview --out /scratch/prev.mp4      # 540x960, ~8-17 fps per worker
```
Then build a contact sheet (every 2 s, 270x480 each) and look at it with the Read tool. Fix before the final render. Budget: 1 preview render + 1 final.

## 3. Final render
`python3 render_story.py story.json --out final.mp4 --audio mix.wav` -> 1080x1920, 30 fps, H.264 CRF 17 veryfast, yuv420p, +faststart, AAC 192k.
- Renders in 5-second segments with 2 parallel workers into `final_parts/`; **resumable** (re-run the same command if the shell times out; finished segments are skipped).
- Speed measured on the 2-core sandbox: ~3.7 fps overall at 1080x1920 (2 workers) => a 30 s Short ~ 4 min, 60 s ~ 8 min, 90 s ~ 12-13 min. Use `timeout 570` per Bash call and repeat the SAME command until it prints `done`.
- Never lower the resolution for the final. For a quick look only, use `--preview`.

## 4. QA checklist (all must pass)
- Contact sheet every 2 s: no clipped/overlapping text, labels readable, neighbours visible, no empty/grey frames, colours match the palette, flags correct, glow not blown out.
- Transition frames (first/last 3 frames of each): no black frames, no pops except the intended flash.
- Every number on screen exists in `facts.md`; spelling of every place name checked.
- Captions in sync (+-0.15 s) with `timeline.json`; none longer than 4 words; none outside 74-86 % band.
- `ffprobe`: 1080x1920, 30 fps, duration == audio +-0.05 s, audio AAC.
- Loudness: ebur128 integrated ~ -14 LUFS, peak <= -1.5 dBTP.
- Cadence: a visible change at least every 2.5 s (scan the contact sheet: adjacent frames must differ).
- No more than 90 s. Output file < 100 MB (CRF 17 at 60 s is ~ 40-70 MB).
If anything fails: fix `story.json` and re-render only the affected 5-second segments (delete those `seg_XXXX.mp4` files).

## 5. Delivery message (Hindi, 3 lines max)
What it is (title, length, resolution), which map quality tier, and the sources list (`facts.md` URLs). Offer one next step.

## 6. Known engine limits (be honest in the QA notes, work around them)
- Deep zoom (>= 9) over 8k imagery is soft -> use Dark Focus vector shapes + stickers.
- Hand-authored polygons are straight-sided at low vertex counts; give mountains 25-60 vertices and enable outline glow.
- Emoji flags are ~136 px sources (upscaled and sharpened); pass `fill.flag_image` when a crisp flag file exists.
- Clouds/rain-shadow are stylised sprites, not volumetric.
- Text is Roman (Inter/Montserrat); no Devanagari font installed.
