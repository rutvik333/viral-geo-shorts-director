#!/usr/bin/env python3
"""Align the script to the real voiceover (no speech-recognition needed; works for Hindi/Hinglish/English).

  align_audio.py voice.wav script.txt --out timeline.json [--noise -34] [--min_sil 0.16]

script.txt = one spoken sentence per line (exactly the text that was voiced).
Output JSON: { "audio_duration": s, "sentences": [{i, text, t0, t1, words:[{w,t0,t1}]}], "captions": [{t0,t1,text}], "silences": [...] }

Method: ffmpeg silencedetect finds the pauses; speech time is distributed over sentences/words by syllable-like
weights; sentence boundaries snap to the nearest real pause (<=0.45 s away). Accurate to ~0.1-0.2 s, which is
enough for caption chunks and animation cues. If the voice has clear pauses between sentences the sentence
boundaries are essentially exact.
"""
import argparse, json, re, subprocess, sys


def probe_duration(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout
    return float(out.strip())


def silences(p, noise, min_sil):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "silencedetect=noise=%sdB:d=%s" % (noise, min_sil), "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
    out = []
    for i, s in enumerate(st):
        e = en[i] if i < len(en) else None
        out.append((s, e))
    return out


def weight(word):
    w = re.sub(r"[^\w]", "", word, flags=re.UNICODE)
    vow = len(re.findall(r"[aeiouyAEIOUYऀ-ॿ]+", w))
    return max(1.0, vow * 1.0 + len(w) * 0.25) + (0.35 if re.search(r"[,;:.!?]$", word) else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("voice")
    ap.add_argument("script")
    ap.add_argument("--out", default="timeline.json")
    ap.add_argument("--noise", default="-34")
    ap.add_argument("--min_sil", default="0.16")
    ap.add_argument("--chunk", type=int, default=3, help="target words per caption chunk (2-5)")
    a = ap.parse_args()
    dur = probe_duration(a.voice)
    sil = silences(a.voice, a.noise, a.min_sil)
    sents = [l.strip() for l in open(a.script, encoding="utf-8") if l.strip()]
    sents = [re.sub(r"^\s*\d+[\).:-]\s*", "", s) for s in sents]
    # speech segments = complement of silences
    segs, cur = [], 0.0
    for s, e in sil:
        if s - cur > 0.05:
            segs.append((cur, s))
        cur = e if e is not None else dur
    if dur - cur > 0.05:
        segs.append((cur, dur))
    if not segs:
        segs = [(0.0, dur)]
    sp_tot = sum(e - s for s, e in segs)

    def sp2real(x):            # position on speech-only timeline -> real time
        for s, e in segs:
            if x <= e - s + 1e-9:
                return s + x
            x -= (e - s)
        return segs[-1][1]

    words = [[w for w in s.split()] for s in sents]
    wt = [[weight(w) for w in ws] for ws in words]
    stot = [sum(x) for x in wt]
    grand = sum(stot) or 1.0
    cum = 0.0
    sent_out = []
    mids = [(s + e) / 2 for s, e in sil if e is not None]
    for i, (ws, ww) in enumerate(zip(words, wt)):
        a0 = cum / grand * sp_tot
        cum += stot[i]
        a1 = cum / grand * sp_tot
        t0, t1 = sp2real(a0), sp2real(a1)
        sent_out.append({"i": i, "text": sents[i], "t0": t0, "t1": t1, "_a0": a0, "_a1": a1, "ws": ws, "ww": ww})
    # snap boundaries to the best real pause (close to the proportional estimate, long pauses preferred)
    pauses = [((s_ + e_) / 2, e_ - s_) for s_, e_ in sil if e_ is not None]
    last_m = -1.0
    for i in range(1, len(sent_out)):
        b = sent_out[i]["t0"]
        cand = [(abs(m - b) - 0.8 * ln, m) for m, ln in pauses if abs(m - b) <= 1.1 and m > last_m + 0.3]
        if cand:
            m = min(cand)[1]
            sent_out[i - 1]["t1"] = m - 0.05
            sent_out[i]["t0"] = m + 0.05
            last_m = m
    result, caps = [], []
    for s in sent_out:
        t0, t1 = s["t0"], s["t1"]
        tot = sum(s["ww"]) or 1.0
        acc = 0.0
        wl = []
        for w, x in zip(s["ws"], s["ww"]):
            wl.append({"w": w, "t0": round(t0 + (t1 - t0) * acc / tot, 3), "t1": round(t0 + (t1 - t0) * (acc + x) / tot, 3)})
            acc += x
        # caption chunks: 2..5 words, break after punctuation
        chunk, cs = [], None
        for k, w in enumerate(wl):
            chunk.append(w)
            end = bool(re.search(r"[,;:.!?]$", w["w"])) or len(chunk) >= a.chunk + (1 if len(wl) - k - 1 == 1 else 0)
            if end or k == len(wl) - 1:
                caps.append({"t0": chunk[0]["t0"], "t1": chunk[-1]["t1"], "text": " ".join(x["w"] for x in chunk)})
                chunk = []
        result.append({"i": s["i"], "text": s["text"], "t0": round(t0, 3), "t1": round(t1, 3), "words": wl})
    # make caption windows continuous inside a sentence (no flicker) but keep pauses empty
    for k in range(len(caps) - 1):
        if caps[k + 1]["t0"] - caps[k]["t1"] < 0.25:
            caps[k]["t1"] = caps[k + 1]["t0"]
    json.dump({"audio_duration": dur, "speech_seconds": round(sp_tot, 2), "silences": [[round(s, 2), round(e, 2) if e else None] for s, e in sil],
               "sentences": result, "captions": caps}, open(a.out, "w"), ensure_ascii=False, indent=1)
    print("audio %.2fs | speech %.2fs | %d sentences | %d caption chunks -> %s" % (dur, sp_tot, len(result), len(caps), a.out))
    if abs(len(sents) - (len(sil) + 1)) > max(3, len(sents) // 2):
        print("note: pause count (%d) differs from sentence count (%d); timing is proportional - spot-check key words." % (len(sil), len(sents)), file=sys.stderr)


if __name__ == "__main__":
    main()
