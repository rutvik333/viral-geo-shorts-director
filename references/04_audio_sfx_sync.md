# 04 - Audio, timing & SFX

## The voiceover is the master clock
The user generates the voice externally (any TTS) and attaches it. Steps when it arrives:
1. Save it, probe length D (`ffprobe`). `meta.duration = D` (round up to the next 1/30 s). If the user's planned length was 60 s and D = 57.3 s or 63.8 s, nothing is asked: the animation simply follows D.
2. `python3 scripts/align_audio.py voice.ext script.txt --out timeline.json` -> sentence start/end, per-word estimates, 2-4-word caption chunks, silence list.
   It uses silence detection (works for Hindi/Hinglish/English with no speech recognition). Snap sentence starts to the nearest real pause. Spot-check 3 key words by listening
   proxy: ffmpeg `silencedetect` times vs. sentence times; if a sentence boundary looks off by > 0.3 s, shift it to the nearest detected pause by hand in `timeline.json`.
3. If the voice has been delivered as one block with little pause, use `--noise -30 --min_sil 0.12` to get more pauses.
4. Shot boundaries = sentence boundaries (or sub-sentence at commas for long sentences). Visual triggers = word times - 0.05..0.15 s (eye leads ear).
5. Captions: from `timeline.json` `captions` (2-4 words, break after punctuation, never split a number from its unit, never end a chunk on "the/a/of").
   Hindi video: captions in Hinglish (Roman letters) unless `check_env.py` reports a Devanagari font; then you may use Devanagari with that font.
6. If D differs from the script estimate, re-scale the shot plan proportionally and keep the 1.5-2.5 s change cadence; never stretch/squash the voice.

## Mix
- Voice normalised to about -15 LUFS before the sum; final master **-14 LUFS, true peak <= -1.5 dBTP** (done by `sfx_synth.py`).
- SFX sit ~18-22 dB under the voice, ducked 35 % while speech is loud. SFX are heard clearly in pauses (reference style).
- **No music bed by default** (the reference clips have none). If the user asks for music: `--music geo_curious|geo_tense|geo_epic|geo_playful --music_db -30` (112 / 102 / 92 / 118 BPM plucks + soft pad, ducked 55 % under speech).
- Never speed up, cut or pitch-shift the voice.

## SFX vocabulary (all synthesised by `scripts/sfx_synth.py`, no downloads; pitch randomised +-4 %, short, low-passed, light reverb tail)
| name | sound | triggers |
|---|---|---|
| whoosh | filtered-noise sweep 300 -> 3800 Hz, 0.55 s | camera whip / zoom-through / big fly-to / rank bars |
| swish | short airy noise, 0.22 s | dissolve, line draw, arrow, measure, cloud drift, flag swing |
| pop | pitch-dropped sine 0.16 s + click | region flash-in, label pop, flag/sticker/bubble/pin, people |
| tick | 2.1 kHz click 35 ms | counter rolling (every 50 ms), typewriter (every 2 chars) |
| ping | 1.3 kHz bell, long tail | radar rings, capital dot |
| thud | 110 -> 38 Hz sine + noise, 0.5 s | stamp slam, red X barrier, strikethrough |
| sparkle | 6-note bell arpeggio 2-5.6 kHz | laser line, starburst flash |
| warn | two soft tones 880/660 Hz | prohibition / danger pin |
`render_story.py` writes `<out>.sfx.json` automatically from the layers. Retime events to the voice if shots moved; add explicit events with `{"t":..,"name":..,"gain_db":..}`.
Rule: every animation event has exactly one SFX; two events within 40 ms of the same type merge; never more than 6 SFX per second.

## Sync verification (QA)
- Compare 5 SFX/label times against `timeline.json` word times: offset <= 0.1 s.
- Audio duration == video duration (+-0.05 s). `ffprobe` both.
- Listen-proxy: check no clipping (peak <= -1.5 dBFS), no long silence > 0.8 s without any SFX (add a swish/tick under long holds if so).
