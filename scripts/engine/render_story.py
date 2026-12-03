#!/usr/bin/env python3
"""story.json -> 1080x1920 30fps MP4 (resumable, 2 parallel workers).
  render_story.py story.json --out out.mp4 [--preview] [--audio voice.wav] [--still T --png f.png] [--sfx-json-only]
"""
import argparse, json, math, os, subprocess, sys, time, shutil
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from util import ease, clamp, lerp, text_sprite, blit, hex2bgr
from camera import Camera, interp_state, whip_state, DEFAULT_DRIFT
from geo import Geo
from basemap import Basemap
import layers as LY
import sfxplan


class Ctx:
    pass


class Renderer:
    def __init__(self, story, base_dir, W, H, verbose=True):
        self.story = story
        self.W, self.H = W, H
        meta = story.get("meta", {})
        self.fps = int(meta.get("fps", 30))
        self.duration = float(meta.get("duration", 60))
        self.geo = Geo(story.get("geo"), base_dir)
        cache = os.path.join(base_dir, ".geo_cache")
        self.basemap = Basemap(self.geo, story.get("geo"), cache, W, H, verbose=verbose)
        self.shots = sorted(story["shots"], key=lambda s: s["t0"])
        for i, sh in enumerate(self.shots):
            sh.setdefault("t1", self.shots[i + 1]["t0"] if i + 1 < len(self.shots) else self.duration)
            for L in sh.get("layers", []):
                L["_t0"] = float(L.get("t0", sh["t0"])) + float(L.get("delay", 0))
                L["_t1"] = float(L.get("t1", sh["t1"]))
        self.captions = story.get("captions", [])
        self.ctx = Ctx()
        self.ctx.W, self.ctx.H, self.ctx.S, self.ctx.geo = W, H, W / 1080.0, self.geo
        self._warned = set()

    # ------------------------------------------------------------------ camera
    def shot_at(self, t):
        cur = self.shots[0]
        for s in self.shots:
            if s["t0"] <= t + 1e-9:
                cur = s
        return cur

    def cam_state(self, sh, t):
        c = sh.get("camera", {})
        a = c.get("from") or c.get("to") or {"lon": 0, "lat": 20, "zoom": 3, "pitch": 35, "bearing": 0}
        b = c.get("to") or a
        d = max(sh["t1"] - sh["t0"], 1e-6)
        p = clamp((t - sh["t0"]) / d)
        st = interp_state(a, b, p, c.get("ease", "inOutCubic"))
        dr = dict(DEFAULT_DRIFT)
        dr.update(c.get("drift") or {})
        st["zoom"] += float(dr.get("zoom", 0)) * p
        st["bearing"] += float(dr.get("bearing", 0)) * math.sin(p * math.pi)
        # whip / zoom-through windows
        idx = self.shots.index(sh)
        tr = sh.get("transition_in", "cut")
        if idx > 0 and tr in ("whip", "zoom_through"):
            tw = 0.30 if tr == "whip" else 0.55
            if t - sh["t0"] < tw:
                pc = self.shots[idx - 1].get("camera", {})
                prev_to = pc.get("to") or pc.get("from") or a
                st = whip_state(prev_to, a, (t - sh["t0"]) / tw, 1.0 if tr == "whip" else 0.55)
        return st

    # ------------------------------------------------------------------ one sub-frame
    def draw_shot(self, sh, t, cam_override=None):
        ctx = self.ctx
        st = cam_override or self.cam_state(sh, t)
        ctx.cam = Camera(st, self.W, self.H)
        ctx.t = t
        ctx.mode = sh.get("mode", "satellite")
        bgr, _ = self.basemap.render(ctx.cam, ctx.mode)
        ctx.frame = bgr.copy()
        lays = [L for L in sh.get("layers", []) if L["_t0"] <= t < L["_t1"]]
        lays.sort(key=lambda L: L.get("z", 0))
        for L in lays:
            fn = LY.DRAWERS.get(L.get("type"))
            if not fn:
                self._warn("unknown layer type %s" % L.get("type"))
                continue
            try:
                fn(ctx, L, t - L["_t0"])
            except Exception as e:
                self._warn("layer %s(%s) failed: %r" % (L.get("id"), L.get("type"), e))
        return ctx.frame

    def _warn(self, m):
        if m not in self._warned:
            self._warned.add(m)
            print("[render] WARNING:", m, file=sys.stderr)

    # ------------------------------------------------------------------ full frame
    def render(self, t):
        sh = self.shot_at(t)
        idx = self.shots.index(sh)
        tr = sh.get("transition_in", "cut")
        lt = t - sh["t0"]
        if idx > 0 and tr in ("whip", "zoom_through") and lt < (0.30 if tr == "whip" else 0.55):
            tw = 0.30 if tr == "whip" else 0.55
            acc = None
            n = 5
            for k in range(n):
                ts = t - (k / (n - 1)) * 0.5 / self.fps
                ts = max(sh["t0"], ts)
                f = self.draw_shot(sh, ts).astype(np.float32)
                acc = f if acc is None else acc + f
            frame = (acc / n).astype(np.uint8)
        else:
            frame = self.draw_shot(sh, t)
        if idx > 0 and tr == "dissolve" and lt < 0.4:
            prev = self.shots[idx - 1]
            pf = self.draw_shot(prev, prev["t1"] - 1e-3)
            k = ease("inOutSine", lt / 0.4)
            frame = cv2.addWeighted(pf, 1 - k, frame, k, 0)
        frame = self.basemap.apply_vignette(frame)
        if tr == "flash" and idx > 0 and lt < 0.25:
            k = 1 - lt / 0.25
            frame = np.clip(frame.astype(np.float32) * (1 - 0.85 * k) + 255 * 0.85 * k, 0, 255).astype(np.uint8)
        frame = self.captions_draw(frame, t)
        frame = self.shake(frame, sh, t)
        return frame

    def captions_draw(self, frame, t):
        S = self.W / 1080.0
        for c in self.captions:
            if c["t0"] <= t < c["t1"]:
                lt = t - c["t0"]
                a_in = clamp(lt / 0.12)
                a_out = clamp((c["t1"] - t) / 0.08)
                sp, _ = text_sprite(c["text"], "inter-medium", 46 * S, "#FFFFFF", 3 * S, "#0A0E14", shadow=True)
                if sp.shape[1] > self.W * 0.92:
                    sc = self.W * 0.92 / sp.shape[1]
                else:
                    sc = 1.0
                slide = (1 - ease("outCubic", a_in)) * 12 * S
                blit(frame, sp, self.W / 2, self.H * 0.805 + slide, scale=sc, alpha=min(a_in, a_out))
                break
        return frame

    def shake(self, frame, sh, t):
        S = self.W / 1080.0
        ox = oy = 0.0
        for L in sh.get("layers", []):
            hit = None
            if L.get("type") == "stamp":
                hit = L["_t0"]
            elif L.get("type") == "line" and L.get("end_x"):
                hit = L["_t0"] + float(L.get("draw", 0.8))
            if hit is not None and 0 <= t - hit < 0.35:
                k = t - hit
                amp = 14 * S * math.exp(-k * 9)
                ox += math.sin(k * 90) * amp
                oy += math.cos(k * 77) * amp
        if abs(ox) + abs(oy) < 0.2:
            return frame
        M = np.float32([[1, 0, ox], [0, 1, oy]])
        return cv2.warpAffine(frame, M, (self.W, self.H), borderMode=cv2.BORDER_REPLICATE)


# --------------------------------------------------------------------------------------------- orchestration
_R = None


def _seg_worker(args):
    seg_path, f0, f1, fps, W, H, crf, preset = args
    tmp = seg_path + ".tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H), "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-crf", str(crf), "-preset", preset, "-pix_fmt", "yuv420p", "-g", str(fps * 2), "-movflags", "+faststart", tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_start = time.time()
    for i in range(f0, f1):
        fr = _R.render(i / float(fps))
        p.stdin.write(np.ascontiguousarray(fr).tobytes())
    p.stdin.close()
    rc = p.wait()
    if rc != 0:
        raise RuntimeError("ffmpeg failed for " + seg_path)
    os.replace(tmp, seg_path)
    return seg_path, (f1 - f0) / max(time.time() - t_start, 1e-6)


def main():
    global _R
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--out", default="out.mp4")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--audio")
    ap.add_argument("--still", type=float)
    ap.add_argument("--png")
    ap.add_argument("--sfx-json-only", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seg", type=float, default=5.0)
    ap.add_argument("--fps", type=int)
    a = ap.parse_args()
    story = json.load(open(a.story))
    base = os.path.dirname(os.path.abspath(a.story))
    meta = story.setdefault("meta", {})
    if a.fps:
        meta["fps"] = a.fps
    if a.sfx_json_only or True:
        sj = os.path.splitext(a.out)[0] + ".sfx.json"
        with open(sj, "w") as f:
            json.dump(sfxplan.plan(story), f, indent=1)
        if a.sfx_json_only:
            print(sj)
            return
    W, H = (540, 960) if a.preview else (int(meta.get("width", 1080)), int(meta.get("height", 1920)))
    _R = Renderer(story, base, W, H)
    fps = _R.fps
    if a.still is not None:
        fr = _R.render(a.still)
        cv2.imwrite(a.png or "still.png", fr)
        print("wrote", a.png or "still.png")
        return
    total = int(round(_R.duration * fps))
    parts_dir = os.path.splitext(a.out)[0] + "_parts" + ("_prev" if a.preview else "")
    os.makedirs(parts_dir, exist_ok=True)
    segf = max(1, int(a.seg * fps))
    jobs, segs = [], []
    crf, preset = (24, "ultrafast") if a.preview else (17, "veryfast")
    for k, f0 in enumerate(range(0, total, segf)):
        f1 = min(total, f0 + segf)
        sp = os.path.join(parts_dir, "seg_%04d.mp4" % k)
        segs.append(sp)
        if not os.path.exists(sp):
            jobs.append((sp, f0, f1, fps, W, H, crf, preset))
    print("[render] %dx%d %dfps %d frames, %d segments to render (%d cached)" % (W, H, fps, total, len(jobs), len(segs) - len(jobs)), file=sys.stderr)
    t0 = time.time()
    if jobs:
        import multiprocessing as mp
        ctxm = mp.get_context("fork")
        with ctxm.Pool(max(1, a.workers)) as pool:
            for i, (p, f) in enumerate(pool.imap_unordered(_seg_worker, jobs)):
                print("[render] %d/%d %s  %.1f fps  elapsed %.0fs" % (i + 1, len(jobs), os.path.basename(p), f, time.time() - t0), file=sys.stderr)
    lst = os.path.join(parts_dir, "list.txt")
    with open(lst, "w") as f:
        for s in segs:
            f.write("file '%s'\n" % os.path.abspath(s))
    tmp = a.out + ".tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst]
    if a.audio:
        cmd += ["-i", a.audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % _R.duration]
    else:
        cmd += ["-c", "copy"]
    cmd += ["-movflags", "+faststart", tmp]
    subprocess.check_call(cmd)
    os.replace(tmp, a.out)
    print("[render] done ->", a.out, file=sys.stderr)


if __name__ == "__main__":
    main()
