#!/usr/bin/env python3
"""Synthesise the SFX track (no downloads) and mix it with the voiceover.

  sfx_synth.py story.sfx.json --duration 60 [--voice voice.wav] [--music geo_curious] --out final_audio.wav

* sfx.json = list of {"t": seconds, "name": whoosh|pop|tick|ping|thud|sparkle|warn|swish, "gain_db": dB}
  (render_story.py writes <out>.sfx.json automatically; edit it if you want to retime events to the real voiceover)
* voice  = normalised to ~-14 LUFS, SFX sit ~18-22 dB under the voice and are ducked while speech is loud.
* music  = optional very quiet bed (geo_curious 112 BPM / geo_tense 102 / geo_epic 92 / geo_playful 118); default none.
Output: 44.1 kHz stereo WAV, loudness-normalised to -14 LUFS / -1.5 dBTP.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np
import wave

SR = 44100


def _env(n, a=0.003, d=0.2, curve=3.0):
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-4) * curve / 3.0)
    return e


def _lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):  # tiny arrays only
        s = (1 - a) * x[i] + a * s
        y[i] = s
    return y


def _fft_filter(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = ((f >= lo) & (f <= hi)).astype(float)
    k = max(3, int(len(f) * 0.002))
    m = np.convolve(m, np.ones(k) / k, mode="same")
    return np.fft.irfft(X * m, len(x))


def _reverb(x, rng, tail=0.25, mix=0.18):
    n = int(SR * tail)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * tail / 4.5))
    ir[0] = 0
    y = np.convolve(x, ir[: n], mode="full")[: len(x) + n]
    out = np.zeros(len(y))
    out[: len(x)] += x
    out += mix * y / (np.abs(y).max() + 1e-9) * np.abs(x).max()
    return out


def sfx(name, seed=0):
    rng = np.random.default_rng(seed)
    p = 1.0 + (rng.random() - 0.5) * 0.08          # ±4 % pitch variation so repeats never sound copy-pasted
    t = lambda d: np.arange(int(SR * d)) / SR
    if name == "whoosh":
        d = 0.55
        x = rng.standard_normal(int(SR * d))
        x = _fft_filter(x, 300 * p, 3800 * p)
        tt = t(d)
        env = np.sin(np.pi * np.clip(tt / d, 0, 1)) ** 1.6
        sweep = np.sin(2 * np.pi * (180 + 900 * (tt / d) ** 2) * tt) * 0.06
        y = (x / np.abs(x).max()) * env * 0.9 + sweep * env
        return _reverb(y, rng, 0.25, 0.15) * 0.7
    if name == "swish":
        d = 0.22
        x = _fft_filter(rng.standard_normal(int(SR * d)), 1800 * p, 9000)
        env = np.sin(np.pi * np.clip(t(d) / d, 0, 1)) ** 1.2
        return x / np.abs(x).max() * env * 0.5
    if name == "pop":
        d = 0.16
        tt = t(d)
        f = (220 + 520 * np.exp(-tt * 42)) * p
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = np.sin(ph) * _env(len(tt), 0.001, 0.035, 3.6)
        click = _fft_filter(rng.standard_normal(len(tt)), 1200, 5000) * np.exp(-tt * 300) * 0.25
        y = y + click
        return _reverb(y * 0.9, rng, 0.12, 0.12)
    if name == "tick":
        d = 0.035
        tt = t(d)
        y = np.sin(2 * np.pi * 2100 * p * tt) * np.exp(-tt * 260) + _fft_filter(rng.standard_normal(len(tt)), 2500, 9000) * np.exp(-tt * 400) * 0.6
        return y * 0.55
    if name == "ping":
        d = 0.9
        tt = t(d)
        y = (np.sin(2 * np.pi * 1318 * p * tt) + 0.35 * np.sin(2 * np.pi * 2637 * p * tt)) * _env(len(tt), 0.002, 0.28, 3.2)
        return _reverb(y * 0.5, rng, 0.4, 0.25)
    if name == "thud":
        d = 0.5
        tt = t(d)
        f = (110 * np.exp(-tt * 7) + 38) * p
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(tt), 0.001, 0.16, 3.2)
        nz = _fft_filter(rng.standard_normal(len(tt)), 60, 900) * np.exp(-tt * 28) * 0.7
        return _reverb((y + nz) * 0.95, rng, 0.22, 0.1)
    if name == "sparkle":
        d = 0.7
        y = np.zeros(int(SR * d))
        for i, f in enumerate([2093, 2637, 3136, 3951, 4699, 5588]):
            s = int(SR * 0.055 * i)
            tt = t(0.35)
            b = np.sin(2 * np.pi * f * p * tt) * _env(len(tt), 0.002, 0.09, 3.2)
            y[s : s + len(b)] += b[: len(y) - s] * (0.55 - 0.05 * i)
        return _reverb(y, rng, 0.3, 0.22) * 0.8
    if name == "warn":
        d = 0.42
        y = np.zeros(int(SR * d))
        for i, f in enumerate([880, 660]):
            s = int(SR * 0.17 * i)
            tt = t(0.2)
            b = (np.sin(2 * np.pi * f * tt) + 0.2 * np.sin(2 * np.pi * 2 * f * tt)) * _env(len(tt), 0.004, 0.09, 3.2)
            y[s : s + len(b)] += b[: len(y) - s]
        return y * 0.45
    raise ValueError(name)


def build_track(events, duration, seed=11):
    n = int(SR * duration)
    out = np.zeros(n)
    for i, e in enumerate(events):
        try:
            s = sfx(e["name"], seed + i * 7)
        except ValueError:
            continue
        g = 10 ** (float(e.get("gain_db", -8)) / 20.0)
        i0 = int(e["t"] * SR)
        if i0 >= n:
            continue
        seg = s[: n - i0] * g
        out[i0 : i0 + len(seg)] += seg
    return out


BEDS = {"geo_curious": (112, [0, 4, 7, 4]), "geo_tense": (102, [0, 3, 7, 3]), "geo_epic": (92, [0, 5, 7, 5]), "geo_playful": (118, [0, 4, 9, 7])}


def build_music(mood, duration):
    bpm, notes = BEDS.get(mood, BEDS["geo_curious"])
    beat = 60.0 / bpm
    n = int(SR * duration)
    out = np.zeros(n)
    root = 196.0  # G3
    k = 0
    tpos = 0.0
    while tpos < duration:
        semi = notes[k % len(notes)]
        f = root * 2 ** (semi / 12.0)
        tt = np.arange(int(SR * 0.5)) / SR
        pluck = (np.sin(2 * np.pi * f * 2 * tt) + 0.3 * np.sin(2 * np.pi * f * 4 * tt)) * np.exp(-tt * 9)
        i0 = int(tpos * SR)
        seg = pluck[: n - i0]
        out[i0 : i0 + len(seg)] += seg * 0.5
        if k % 2 == 0:  # warm pulsing bass on every second beat
            bt = np.arange(int(SR * 0.6)) / SR
            bass = np.sin(2 * np.pi * (f / 2) * bt) * np.exp(-bt * 5)
            seg = bass[: n - i0]
            out[i0 : i0 + len(seg)] += seg * 0.6
        tpos += beat / 2
        k += 1
    pad = np.zeros(n)
    tt = np.arange(n) / SR
    for semi in (0, 7, 12):
        pad += np.sin(2 * np.pi * root * 2 ** (semi / 12.0) * tt) * 0.15
    out += pad * (0.6 + 0.4 * np.sin(2 * np.pi * tt / 8.0))
    return out / (np.abs(out).max() + 1e-9)


def write_wav(path, x, stereo=True):
    x = np.clip(x, -1, 1)
    pcm = (x * 32767).astype(np.int16)
    if stereo:
        pcm = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2 if stereo else 1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def read_wav_any(path, duration=None):
    """decode anything via ffmpeg -> mono float at SR"""
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--voice")
    ap.add_argument("--music")
    ap.add_argument("--music_db", type=float, default=-30)
    ap.add_argument("--sfx_db", type=float, default=-3, help="master SFX level offset (default -3 dB below plan levels)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ev = json.load(open(a.events))
    n = int(SR * a.duration)
    sfx_t = build_track(ev, a.duration)
    sfx_t = sfx_t * 10 ** (a.sfx_db / 20)
    voice = None
    if a.voice:
        voice = read_wav_any(a.voice)
        voice = voice[:n] if len(voice) >= n else np.concatenate([voice, np.zeros(n - len(voice))])
        # speech envelope for ducking (50 ms RMS, smoothed)
        hop = int(SR * 0.05)
        rms = np.sqrt(np.convolve(voice ** 2, np.ones(hop) / hop, mode="same"))
        env = np.clip(rms / (np.percentile(rms, 95) + 1e-9), 0, 1)
        env = np.convolve(env, np.ones(int(SR * 0.12)) / int(SR * 0.12), mode="same")
        duck = 1.0 - 0.35 * env      # SFX stay audible (reference style) but never fight the voice
        sfx_t = sfx_t * duck
    mix = sfx_t.copy() * 0.35        # SFX base level well under the voice
    if a.music:
        m = build_music(a.music, a.duration)[:n]
        g = 10 ** (a.music_db / 20)
        if voice is not None:
            m = m * (1.0 - 0.55 * env)
        mix += m * g
    tmp = tempfile.mkdtemp()
    mp = os.path.join(tmp, "mix_noVoice.wav")
    write_wav(mp, mix, True)
    if voice is not None:
        vp = os.path.join(tmp, "voice.wav")
        write_wav(vp, voice * 0.9, True)
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", vp, "-i", mp, "-filter_complex",
               "[0:a]loudnorm=I=-15:TP=-2:LRA=7[v];[v][1:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[o]",
               "-map", "[o]", "-ar", str(SR), a.out]
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", mp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), a.out]
    subprocess.check_call(cmd)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
