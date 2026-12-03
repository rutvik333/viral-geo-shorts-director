# 01 - Visual Bible (the look, extracted from the two reference Shorts)

Everything here was measured/observed from the references (see 07 for timecoded evidence). It replaces the earlier flat "map + highlight" prompt, which produced dull
grey 2D output. Target look: **a Google-Earth-style, tilted, photoreal-ish satellite world with game-like glowing overlays.**

## 1. Frame & safe zones (1080x1920, 30 fps)
- Top 0-12 %: empty (Shorts header). Main action 14-70 %. Captions centred at **y = 80.5 %** (measured in both references; sits above the Shorts description/buttons).
- Nothing important within 6 % of left/right edges (the right-hand like/share column). Labels 1-4 words.
- Something visible must change every 1.0-2.5 s (camera move, highlight, label, counter tick, pin pop). Never a still frame.

## 2. Map canvas - three modes
**A. Satellite-relief (default, ~75 % of runtime).** Photoreal Earth: deep navy-teal ocean (#0A2A3F deep -> #1B6485 -> #35A6B9 shallow shelves, bright turquoise at coasts), natural land
(forest green #3B5E38, steppe olive #7B8745, desert ochre #BDA06F / #B89B6A, mountain brown-grey #7A6A53, snow #EDF4F8), visible **hillshade relief lit from the north-west**, soft cloud-free atmosphere,
thin low-contrast coastlines. Slight saturation lift (+10 %) so it pops on phones. Edge vignette 20-22 %. Far distance fades into dark teal haze (#1E323C) toward the top of the frame.
**B. Dark Focus (only for close-ups of borders, enclaves, islands, strait zoom-ins).** Ocean #0E1F2D-#0F2431, land charcoal #2A2D32 keeping faint relief; subject polygons glow. Used for 3-8 s inside the video, then the camera climbs back to Mode A.
**C. Pastel stylised (abstract geometry beats: converging dashed rays, "if you draw a line from here to here").** Flat turquoise ocean #8FD4DF, pale land #D5F1F3, subject fills bright (red #FF686B / periwinkle #6E7BFF). Use at most once, <= 4 s, ends with a flash/starburst match-cut into Mode B or A.
Never use Mode B for a whole video. The viewer must keep seeing neighbours and natural colour.

## 3. The tilted 3D camera (the single biggest quality driver)
- Pitch 35-50 deg, perspective foreshortening (top of frame is farther/smaller). Bearing varies -8 to +12 deg between beats; roll drifts -3..+3 deg.
- Camera state per shot = `[lon, lat, zoom, pitch, bearing]` (see schema). `zoom = log2(world_px/256)`: globe 2.3, continent 4.0-4.6, country 5-5.8, region 6-7.5, strait 9-11, town 13+.
- **Fly-to**: cubic ease-in-out, log-zoom interpolation, screen-speed-constant pan (van Wijk). 0.8-1.6 s between beats.
- **Micro-drift in every hold**: +5 to +12 % zoom push-in and a 1-3 deg bearing sway across the shot so the frame breathes.
- **Zoom ladder** (signature of the reference): continent -> country -> strait -> island -> town and back up. Each rung is a new beat; transition by continuous zoom-through (not a cut).
- **Sweeps**: pan along the feature being described (mountain chain, border, meridian) while the label slides in.
- Transitions: `zoom_through` (0.55 s, camera dips out then in, motion blur), `whip` (0.22-0.3 s motion-blurred zoom-out+pan+zoom-in for distant jumps), `dissolve` (0.4 s, mode changes), `flash` (white starburst match-cut), `cut` (rare, only inside a continuous idea).
- Impact shake (14 px, 0.35 s decaying) only on stamp slams / red-X barriers / border clashes.
- Neighbour rule: whatever the subject, at least 2 neighbouring countries/seas/mountain ranges are visible in frame at natural colour (except the deliberate Mode-B close-ups).

## 4. Region highlight recipe (copy exactly)
1. **Flash-in**: polygon white at 90 % for 0.16 s, then settles.
2. **Fill**: semantic colour, 62-75 % alpha, multiplied by terrain luminance so relief shows through. Special: **flag fill** - the country's flag fills the polygon (cover-fit to bbox), 96 % opaque, with a waving-cloth shader (sine displacement ~1.2 % of height, wavelength ~bbox/3, brightness ripple +-20 %). Use for the hero country in the first 3 s and for islands/enclaves.
3. **Outline trace**: crisp white 3.5 px line drawing around the perimeter 0 -> 100 % in 0.45 s (ease-out-cubic), then stays.
4. **Neon halo**: soft coloured bloom (radius ~14 px) - cyan #4DD0FF for friendly/neutral, crimson #FD613C for danger/Russia-type subject, gold #FFD43B for mountains, violet for special.
5. Optional diagonal hatch (45 deg, 22 px pitch, 55 % white) for disputed/border zones.
6. **Dim-others** (focus dim 35-45 %) is allowed for short moments, but never grey-out the whole world.
Semantic palette: danger/primary subject #D93829 / #FD613C - secondary/maritime #2868C7 / #55ECFA (cyan on dark) - lush/Territory A #2FA84F - Territory B/desert #E68A2E / #F4980E - mountain/highway #FFD43B-#FFC21A - dividing line #2EE6FF - special/historic #8A4FBF. Terrain polygons (mountains) are **golden-yellow textured** with a darker rim, not flat.

## 5. Typography (confirmed from the frames)
| Role | Reference look | Font to use here (installed) |
|---|---|---|
| Captions | small (~46 px), white, medium weight, soft shadow, grotesque (Roboto-like) | **Inter Medium** 46 px, 3 px #0A0E14 outline + shadow |
| Map labels (cities, features) | bold grotesque (Helvetica-Bold-like), white, 2-4 px dark outline, curved along the feature | **Inter ExtraBold/Black** 54-58 px |
| Big country names (RUSSIA / USA) | huge white bold, flat shadow, sits over the polygon | **Inter Black** 92 px |
| Counters / percentages | rounded geometric heavy, bright cyan/orange/yellow gradient fill with inner white edge + neon halo | **Montserrat Black/ExtraBold** 128 px, glow in same colour |
| Pills / badges ("EAST", "250,000,000") | rounded capsule in region colour, white text | Inter Bold 38 px on capsule |
| Rubber stamp / speech bubble | all-caps heavy italic-ish / bold black on white bubble | Inter Black |
| Water / ocean names ("Pacific Ocean", "Gulf of Mexico") | thin-ish white caps, vertical or curved on the water | Inter SemiBold, letter-spacing +4 % |
| Hindi video | captions stay Roman (Hinglish) unless a Devanagari font is installed (`check_env.py`) | map labels are always English |
Readability lock: every on-map text has outline (2-4 px dark) AND soft shadow (75 %, 4 px offset, 4 px blur). Max 4 words. Never put text on a busy mid-tone without outline.

## 6. Text animation recipes (exact)
`pop` 0 -> 1.14 -> 1.0 over 0.24 s ease-out-back + 0.10 s fade-in (country names, titles) - `type` 0.04 s/char with tick SFX (years, towns, measurements) -
`glow` neon headline (hook, 0-3 s) - `counter` digits 96-128 px counting 0.65 s ease-out-cubic + pop + sub-badge - `stamp` -14 deg, 2.2x -> 1.0x in 0.14 s + shake + thud -
`leader` white dot + stem growing to the label - `curve` glyph-by-glyph along projected path, upright, centred, slides in as the camera sweeps -
`captions` word-synced 2-4 word chunks, 12 px slide-up + 0.12 s fade in, 0.08 s fade out.

## 7. Overlay catalogue (use exactly what the sentence needs; one visual idea per sentence)
- **Counter + people row**: giant % (cyan 80 %, orange 20 %, yellow 11 %, orange 9 %) with a row of person silhouettes (lit = share) and a capsule with the absolute number. People pop 0.07 s stagger.
- **Split by line**: neon-cyan meridian/divider drawing top-to-bottom, two zones tinted (east = cool green/teal tint, west = warm orange tint) with their own counters.
- **Golden terrain polygon + curved label** (Rocky Mountains, Cascade Range). Neighbouring ranges get smaller labels.
- **Clouds**: 3-D-ish white cumulus drifting in from the sea with ground shadows, white wind streaks; clouds stop/dissolve at the barrier; the area behind the barrier darkens (rain shadow) - cause-and-effect animated, not described.
- **Prohibition / info pins**: white circle, thick red ring, red slash, icon inside (water drop, wheat, sun-baked soil, police...), on a pin stem; pop in a staggered scatter (0.15 s apart) with warning SFX; or coloured info pins (castle, gavel, scroll, lock).
- **Measure arrow**: double-headed white arrow, rotated metric label ("2.4 mi") + imperial/metric pair, text upright, bold outline.
- **Leader callout**: dot on exact spot + thin stem + label ("Diomede", then a population pill "82").
- **Laser line** (magenta -> violet glow) shot across an ocean between two flagged countries for "closer than you think" hooks.
- **Dashed route** (yellow dashed with dark edge) drawing along waypoints, optional red X barrier slam; **solid transport route** with a moving pin (train/plane/ship) and optional time card.
- **Starburst flash** when two things meet (dashed rays converge on the gap, white star blooms).
- **Time/date card**: two stacked cards ("Monday 09:00 pm" / "Sunday 12:00 am") either side of a glowing vertical line, a curved white arrow crossing it, then a sticker.
- **Radar rings** (white capitals, red danger) from a city dot with sonar ping.
- **Flags with cartoon eyes** (bouncing, looking left/right, angry/smug), tiny props (sword, crown, rope) for humour beats. Flag sprites have a white sticker border + shadow.
- **Characters / stickers**: cut-out figures with a thick white sticker border and drop shadow, gently bobbing: the pop-culture duo (time-travel gag), the hiker silhouette walking across ice, a soldier icon with a "COMRADE!" bubble, landmark stickers (Statue of Liberty at New York, Eiffel tower...). Rule: character must be literally or culturally tied to the sentence; max 1 per 15 s.
- **Blueprint ranking**: deep-blue grid backdrop, silhouettes + horizontal bars sliding in 1st -> 7th, #1 gold with % pill.
- **Water highlight**: when an ocean/gulf/sea is the subject, brighten it to luminous turquoise (#35D6E8) and set its name curved on the water.
- **Winter / ice variant**: for frozen scenes switch to pale ice-blue imagery with a red dashed border line and a black hiker silhouette.

## 8. Colour discipline
Maximum 4 semantic colours per shot. Fixed meanings through the whole video (e.g. USA = flag/blue, Russia = flag/red). A flag always shows in its REAL colours and is never recoloured. Counters: cyan = majority / good, orange = minority / warning, yellow = emphasis / special.
Everything glows a little (text halo, outline bloom, line glow) but glow never washes out the terrain: bloom strength <= 1.2x.

## 9. Pacing
12-22 shots per 60-90 s (30 s videos: 6-10). Average 3.0-5.5 s per shot. Don't repeat the same shot layout > 2 times in a row. Alternate: stat reveal -> terrain/process -> character/humour -> zoom-ladder dive -> payoff.
Sentence = beat: 6-13 spoken words, one visual idea. Trigger each visual on the **spoken word** (word times from `timeline.json`), 0.05-0.15 s before it is heard so the eye leads the ear.

## 10. Sound (summary, details in 04)
Voice-forward mix. SFX: whoosh on every camera jump, woody pop on every label/flag/badge, mechanical tick on counters/typewriter, sonar ping on radar, deep thud on stamp/X/strikethrough, sparkle on laser/burst, soft warning tone on prohibition pins. Simple, short, low-passed, pitch-varied.

## 11. Opening 3 seconds
Start **in motion on an already highlighted subject** with the hook sentence and a counter/laser/flag already animating (reference: US flag-fill + counter at 0.0 s; flag + laser line at 0.0 s). No title card, no logo, no fade from black.

## 12. Ending
Zoom out to show the whole picture transformed (everything highlighted earlier is visible at once), land the last line on a punchy visual (time-traveller sticker, big number, stamp) and keep drifting - no end card. The last sentence should loop back to the hook.

## 13. Never
Flat single-colour continents - tiny labels - grey-only maps - static camera - recoloured flags - invented numbers - text on bare terrain without outline - more than 4 words per label - the same transition 3 times in a row - characters unrelated to the sentence.

## 14. Richness Checklist (run per shot before rendering; fix any "no")
1. Is the camera moving from a distinct `from` to `to` state + drift?  2. Is a neighbour/sea/mountain visible at natural colour?  3. Does the key sentence have a visual proof (counter / pin / line / arrow / polygon / flag / sticker)?
4. >= 3 different animated elements across the shot's time?  5. Does every country named in the sentence appear highlighted with its real flag colours at the moment it is spoken?  6. Is every text outlined and <= 4 words?
7. Does the first change happen <= 1.5 s after the shot starts and another every <= 2.5 s?  8. Is the transition into this shot different from the previous one?  9. Is any number on screen present in `facts.md`?
10. Does a SFX event exist for each animation event?
