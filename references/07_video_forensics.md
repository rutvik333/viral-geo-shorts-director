# 07 - Video forensics: what the two reference Shorts actually do (240x426 downloads, ~60 s each, 30 fps, 9:16)

Method: frames every 1 s and every 0.25 s around transitions, colour sampling, optical-flow, audio spectrograms. Use this as the "taste" benchmark.
Reference A ("Why do 80 % of Americans live east of this line?") and Reference B ("The US and Russia are only 2.4 miles apart").

## Global observations
- Base map = **real satellite photography with relief** at every zoom (Blue-Marble-like at continent level, high-res aerial imagery at island/town level). Camera is a **tilted perspective camera**, not a flat top-down map.
- Aspect 9:16; subject occupies roughly the 14-70 % band, captions at y~80.5 %: 11-12 px high at 240 px width => about 46-50 px at 1080.
- Captions: white, medium-weight grotesque, soft shadow, 3-5 words, fade in/out between chunks (opacity dips to ~40 % at chunk change). No coloured highlight on the current word.
- Loudness of the downloads ~ -21 LUFS, voice-forward; quiet gaps are almost silent => **no continuous music bed**; only SFX under the voice (spectrogram shows sparse low-level tonal sweeps/whooshes in pauses, e.g. B 7-12 s).
- Camera: continuous. Fly-to 1-2 s then slow drift during holds; scale changes happen by zoom-through, not by cuts. Hard cuts essentially absent; the few "cuts" are dissolves/flash match-cuts.
- Colour: the same four accents everywhere: cyan (#2EC8F5 / #55ECFA), orange (#F4980E), coral red (#FD613C / #FF686B), gold (#FFC21A / #FFF917). Flags always in true colours.

## Reference A - timeline (population / rain-shadow explainer)
| t (s) | What is on screen | Camera | Notable technique |
|---|---|---|---|
| 0-2 | US map already lit, white **people row** + counter "80 %" growing; neon-blue border draws round the USA | pan over the continent, tilt ~40 deg | start in motion; border trace with blue glow |
| 2-4 | cyan vertical divider (100th-meridian-like) draws; east zone green-teal tint, "80 %" cyan + people row | slow push-in | split-by-line |
| 4-9 | west zone turns orange, "20 %" orange counter + 2 people | settles, drift | colour semantics (cool majority / warm minority) |
| 9-13 | California then Oregon/Washington fill **yellow**, state names pop (white bold + dark outline) | fly west, bearing roll | state sequence on spoken names |
| 13-24 | west splits further: 11 % yellow (coast), 9 % orange (interior), each with a capsule "30,000,000"; **Statue of Liberty sticker + "New York"** label at 25 s | wide pull-back to show whole US | three-way split, sticker landmark |
| 24-30 | all overlays fade; camera flies to the Rockies; **golden textured polygon** with curved "Rocky Mountains" label + smaller "Cascade Range" | big tilt, sweeping pan along the range | terrain polygon, label slides with camera |
| 30-39 | white **clouds** with shadows drift in from the Pacific ("Pacific Ocean" label on brightened water), hit the range and stop | camera rolls to follow clouds | cause-and-effect animation |
| 39-41 | east of the range a **dark band** (rain shadow) fades in; spoken "rain shadow" | lock | highlight by darkening |
| 41-51 | clouds + wind streaks come from the **Gulf of Mexico (brightened turquoise, curved label)** and move north-west, stop at the cyan line | pan south then back north | second cause with a different source |
| 51-60 | west zone orange; **prohibition pins** (water drop with red slash) pop staggered, then "dry soil" pins; camera pulls back | slow pull-back, drift | pin scatter, warning SFX |
Takeaway: ~14 distinct beats / 60 s, each with 2-4 simultaneous animated elements; never an empty frame.

## Reference B - timeline (US-Russia Diomede / date line)
| t (s) | What is on screen | Camera | Notable technique |
|---|---|---|---|
| 0-2 | US map filled with **waving US flag**, Greenland white; caption "Not all Americans know" | pan from USA toward Atlantic | flag-fill polygon |
| 2-5 | **Russia flag-fill** appears across the Atlantic; magenta->violet **laser line** shoots US->Russia | globe-scale pan, tilt | laser line + two flags |
| 5-9 | stylised **pastel turquoise** Bering map, Russia coral / Alaska periwinkle, dashed rays converge, **white starburst** at the gap | top-down, flat | Mode C + flash match-cut |
| 9-12 | flash dissolves into **Dark Focus**, red Russia + cyan Alaska glowing; "Bering Strait" label fades in **curved and tilted**, wind streaks over the strait | fly-in | mode change by dissolve |
| 12-18 | zoom-through to two tiny islands, white outline glow, "Diomede Islands" label with leader stems; measure arrow "2.4 mi (3.8 km)" | dive, scale x20 | zoom ladder, measure arrow |
| 18-22 | flat blue/violet territory tint with huge "RUSSIA" / "USA" labels and dashed border running between the islands | dark->tinted | big-name labels |
| 22-30 | "Little Diomede belongs to the USA" - **flag inside the island**; aerial photo of the town **Diomede** with leader label + population pill (76 -> 82) | continuous dive to town level | counter in a pill |
| 30-36 | Big Diomede (Russia flag-fill), 3 person icons in teal circles, **"COMRADE!" speech bubble** | slight orbit | character humour beat |
| 36-41 | measure arrow between the two shores, rotated "2.4 mi (3.8 km)" | tight, lateral | |
| 41-49 | **winter variant** - ice-white imagery, red dashed border, black **hiker silhouette** walking across | top-down, ice | seasonal swap |
| 49-55 | pull-out to the date line: vertical white "International Date Line" text, line glows | zoom out | |
| 55-60 | dark focus, **time cards** "Monday 09:00 pm" / "Sunday 12:00 am", curved white arrow crosses line, **time-travel duo sticker** (white border) | slow push | final gag + loop |
Takeaway: scale ladder (globe -> strait -> islands -> town) = the story; each rung gets a different overlay; two humour beats; Mode switches carry meaning (stylised = concept, dark = precision, satellite = reality).

## Common shot grammar extracted
1. Hook shot already animated. 2. Stat/people counters. 3. Split by line. 4. State/region name sequence. 5. Terrain polygon + curved label. 6. Process animation (clouds/shadow). 7. Pin scatter. 8. Zoom-ladder dive with leader callouts. 9. Measure arrow. 10. Humour sticker/bubble. 11. Date/time cards. 12. Pull-out finale.
Use these as the vocabulary when you break any new topic into shots.
