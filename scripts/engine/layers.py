"""All layer types of the story schema. Each draw_* gets (ctx, L, lt) where lt = seconds since the layer appeared."""
import math, sys
import numpy as np, cv2
from PIL import ImageFont

from util import (hex2bgr, ease, clamp, lerp, pop_scale, pop_fade, text_sprite, emoji_sprite, flag_emoji,
                  add_sticker_border, blit, get_font)

WHITE = (255, 255, 255)

ICON_EMOJI = {
    "castle": "\U0001F3F0", "gavel": "⚖️", "scroll": "\U0001F4DC", "church": "⛪", "lock": "\U0001F512",
    "skull": "\U0001F480", "crown": "\U0001F451", "passport": "\U0001F6C2", "shield": "\U0001F6E1️", "soldier": "\U0001FA96",
    "sword": "⚔️", "plane": "✈️", "train": "\U0001F686", "ship": "\U0001F6A2", "car": "\U0001F697",
    "mountain": "\U0001F3D4️", "water": "\U0001F4A7", "cloud": "☁️", "rain": "\U0001F327️", "wheat": "\U0001F33E",
    "oil": "\U0001F6E2️", "police": "\U0001F46E", "wildlife": "\U0001F43B", "fire": "\U0001F525", "snow": "❄️",
    "city": "\U0001F3D9️", "clock": "\U0001F552", "globe": "\U0001F30D", "money": "\U0001F4B0", "rocket": "\U0001F680",
    "hiker": "\U0001F6B6", "person": "\U0001F9D1", "people": "\U0001F465", "star": "⭐", "bomb": "\U0001F4A3", "flag": "\U0001F3F4",
    "tree": "\U0001F332", "sun": "☀️", "wave": "\U0001F30A", "boat": "⛵", "tent": "⛺", "book": "\U0001F4D6",
}


def icon_char(name):
    if not name:
        return ""
    return ICON_EMOJI.get(name, name)


# ------------------------------------------------------------------------------------------- common helpers
def L_alpha(ctx, L, lt):
    """Exit fade (0.2 s before t1) unless hold."""
    if L.get("hold"):
        return 1.0
    rem = L["_t1"] - ctx.t
    return clamp(rem / 0.2) if rem < 0.2 else 1.0


def anchor_px(ctx, L, key="at", ref_key="follow_ref"):
    """Return (u, v, scale, depth) for a layer anchor; scale = perspective scale (1 at camera target)."""
    if L.get(ref_key):
        reg = ctx.geo.resolve(L[ref_key], L.get("clip"))
        if reg is not None:
            lon, lat = reg.centroid()
            if L.get("offset"):
                lon += L["offset"][0]; lat += L["offset"][1]
            return ctx.cam.lonlat_to_screen_scalar(lon, lat)
    at = L.get(key)
    if at is None:
        return ctx.W / 2, ctx.H * 0.4, 1.0, ctx.cam.d
    if isinstance(at, str):
        reg = ctx.geo.resolve(at)
        if reg is None:
            return None
        at = reg.centroid()
    if L.get("offset_px"):
        u, v, s, dp = ctx.cam.lonlat_to_screen_scalar(at[0], at[1])
        return u + L["offset_px"][0] * ctx.S, v + L["offset_px"][1] * ctx.S, s, dp
    return ctx.cam.lonlat_to_screen_scalar(at[0], at[1])


def in_frame(ctx, u, v, m=120):
    return -m <= u <= ctx.W + m and -m <= v <= ctx.H + m


def persp(ctx, s, strength=0.55):
    """Text/icon size factor that follows perspective only partly (keeps labels readable)."""
    return 1.0 + (min(max(s, 0.3), 2.5) - 1.0) * strength


def region_screen_rings(ctx, reg):
    rings = []
    for poly in reg.polys:
        for i, r in enumerate(poly):
            p = ctx.cam.project_ring(r)
            if p is not None and len(p) >= 3:
                rings.append((p, i == 0))
    return rings


def region_mask(ctx, reg):
    """uint8 mask at frame res (holes carved), plus list of outline polylines."""
    H, W = ctx.H, ctx.W
    mask = np.zeros((H, W), np.uint8)
    outl = []
    sh = 4
    for poly in reg.polys:
        outer = None
        holes = []
        for i, r in enumerate(poly):
            p = ctx.cam.project_ring(r)
            if p is None or len(p) < 3:
                continue
            if p[:, 0].max() < -50 or p[:, 0].min() > W + 50 or p[:, 1].max() < -50 or p[:, 1].min() > H + 50:
                continue
            pi = np.round(p * (1 << sh)).astype(np.int32)
            if i == 0:
                outer = pi
            else:
                holes.append(pi)
            outl.append(p)
        if outer is not None:
            cv2.fillPoly(mask, [outer], 255, lineType=cv2.LINE_AA, shift=sh)
            for h in holes:
                cv2.fillPoly(mask, [h], 0, lineType=cv2.LINE_AA, shift=sh)
    return mask, outl


def bbox_of_mask(mask):
    ys, xs = np.where(mask[::4, ::4] > 20)
    if len(xs) == 0:
        return None
    return int(xs.min() * 4), int(ys.min() * 4), int(xs.max() * 4 + 4), int(ys.max() * 4 + 4)


def glow_add(frame, layer_mask_f, color_bgr, radius, strength=1.0):
    """Additive glow of a float mask (HxW 0..1): blur at 1/4 res, upsample, add colour."""
    H, W = frame.shape[:2]
    sm = cv2.resize(layer_mask_f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    k = max(1.0, radius / 4.0)
    g = cv2.GaussianBlur(sm, (0, 0), k)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    col = np.array(color_bgr, np.float32)[None, None, :]
    out = frame.astype(np.float32) + col * (g * strength * 1.8)[..., None]
    frame[:] = np.clip(out, 0, 255).astype(np.uint8)


def draw_polyline(img, pts, color, width, aa=True):
    if len(pts) < 2:
        return
    sh = 3
    pi = np.round(np.asarray(pts) * (1 << sh)).astype(np.int32)
    cv2.polylines(img, [pi], False, color, max(1, int(round(width))), cv2.LINE_AA if aa else cv2.LINE_8, shift=sh)


def partial_polyline(pts, frac):
    pts = np.asarray(pts, np.float64)
    if frac >= 1:
        return pts
    seg = np.hypot(*(pts[1:] - pts[:-1]).T)
    tot = seg.sum()
    if tot <= 0 or frac <= 0:
        return pts[:1]
    target = tot * frac
    c = np.cumsum(seg)
    i = int(np.searchsorted(c, target))
    i = min(i, len(seg) - 1)
    prev = c[i - 1] if i > 0 else 0.0
    f = (target - prev) / max(seg[i], 1e-9)
    tip = pts[i] + (pts[i + 1] - pts[i]) * f
    return np.vstack([pts[:i + 1], tip])


_FLAGIMG = {}


def _flag_rgb(fill, flag):
    """float32 BGR 0..1 flag picture: user-supplied image (fill.flag_image) else Noto emoji flag, upscaled + sharpened."""
    key = (flag, fill.get("flag_image"))
    if key in _FLAGIMG:
        return _FLAGIMG[key]
    img = None
    if fill.get("flag_image"):
        im = cv2.imread(fill["flag_image"], cv2.IMREAD_COLOR)
        if im is not None:
            img = im.astype(np.float32) / 255.0
    if img is None:
        sp, _ = emoji_sprite(flag_emoji(flag), size=300)
        img = np.clip(sp[..., :3] / np.maximum(sp[..., 3:4], 0.02), 0, 1)
        img = cv2.resize(img, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        bl = cv2.GaussianBlur(img, (0, 0), 3.0)
        img = np.clip(img + (img - bl) * 1.4, 0, 1)
    _FLAGIMG[key] = img
    return img


# ------------------------------------------------------------------------------------------- region
def draw_region(ctx, L, lt):
    reg = ctx.geo.resolve(L.get("ref"), L.get("clip"))
    if reg is None:
        return
    mask, outl = region_mask(ctx, reg)
    if mask.max() == 0:
        return
    fill = L.get("fill") or {}
    out = L.get("outline") or {}
    a_fade = L_alpha(ctx, L, lt)
    in_p = ease("outCubic", lt / float(L.get("in_dur", 0.3)))
    mf = (mask.astype(np.float32) / 255.0)[..., None] if False else mask.astype(np.float32) / 255.0
    frame = ctx.frame
    # dim others (focus) ---------------------------------------------------------------------------
    dim = L.get("dim_others")
    if dim:
        d = float(dim) if not isinstance(dim, bool) else 0.45
        k = 1.0 - d * in_p * a_fade * (1.0 - mf)
        frame[:] = np.clip(frame.astype(np.float32) * k[..., None], 0, 255).astype(np.uint8)
    # fill -----------------------------------------------------------------------------------------
    color = hex2bgr(fill.get("color", "#D93829"))
    alpha = float(fill.get("alpha", 0.68)) * in_p * a_fade
    flag = fill.get("flag")
    bb = bbox_of_mask(mask)
    if flag and bb:
        x0, y0, x1, y1 = bb
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(ctx.W, x1), min(ctx.H, y1)
        bw, bh = x1 - x0, y1 - y0
        if bw > 4 and bh > 4:
            rgb = _flag_rgb(fill, flag)
            fl = cv2.resize(rgb, (bw, bh), interpolation=cv2.INTER_AREA if bw < rgb.shape[1] else cv2.INTER_LINEAR)
            xs = np.arange(bw, dtype=np.float32)[None, :].repeat(bh, 0)
            ys = np.arange(bh, dtype=np.float32)[:, None].repeat(bw, 1)
            lam = max(60.0, bw / 3.2)
            ph = 2 * math.pi * xs / lam - ctx.t * 3.4
            amp = max(2.0, bh * 0.012)
            mapy = ys + amp * np.sin(ph)
            fl = cv2.remap(fl, xs, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            shade = 1.0 + 0.20 * np.cos(ph) + 0.06 * np.sin(ph * 2.1 + ys / 40.0)
            fl = np.clip(fl * shade[..., None], 0, 1) * 255.0
            roi = frame[y0:y1, x0:x1].astype(np.float32)
            m = (mf[y0:y1, x0:x1] * float(fill.get("flag_alpha", 0.96)) * in_p * a_fade)[..., None]
            frame[y0:y1, x0:x1] = np.clip(roi * (1 - m) + fl * m, 0, 255).astype(np.uint8)
    elif alpha > 0.01 and fill.get("color", "x") is not None:
        base = frame.astype(np.float32)
        lum = (base[..., 0] * 0.114 + base[..., 1] * 0.587 + base[..., 2] * 0.299) / 255.0
        tint = np.array(color, np.float32)[None, None, :] * (0.62 + 0.75 * lum[..., None])  # keep relief visible
        m = (mf * alpha)[..., None]
        frame[:] = np.clip(base * (1 - m) + tint * m, 0, 255).astype(np.uint8)
    # hatch ----------------------------------------------------------------------------------------
    if fill.get("hatch"):
        yy, xx = np.mgrid[0:ctx.H, 0:ctx.W]
        per = 22 * ctx.S
        stripe = (((xx + yy) % per) < per * 0.28).astype(np.float32)
        hm = (stripe * mf * 0.55 * in_p * a_fade)[..., None]
        frame[:] = np.clip(frame.astype(np.float32) * (1 - hm) + 255.0 * hm, 0, 255).astype(np.uint8)
    # flash ----------------------------------------------------------------------------------------
    if L.get("flash", True) and lt < 0.16 and not L.get("no_flash"):
        fa = (1.0 - lt / 0.16) * 0.9
        frame[:] = np.clip(frame.astype(np.float32) * (1 - mf[..., None] * fa) + 255.0 * mf[..., None] * fa, 0, 255).astype(np.uint8)
    # outline trace + glow -------------------------------------------------------------------------
    if out is not False:
        ocol = hex2bgr(out.get("color", "#FFFFFF"))
        w = float(out.get("width", 3.5)) * ctx.S
        trace = float(out.get("trace", 0.45))
        prog = 1.0 if trace <= 0 else clamp(lt / trace)
        prog = ease("outCubic", prog)
        glow_col = out.get("glow")
        lay = np.zeros((ctx.H, ctx.W, 3), np.uint8)
        gm = np.zeros((ctx.H, ctx.W), np.float32)
        for p in outl:
            if len(p) < 3:
                continue
            closed = np.vstack([p, p[:1]])
            pp = partial_polyline(closed, prog)
            draw_polyline(lay, pp, (255, 255, 255), w)
            if glow_col:
                tmp = np.zeros((ctx.H, ctx.W), np.uint8)
                draw_polyline(tmp, pp, 255, w * 2.2)
                gm = np.maximum(gm, tmp.astype(np.float32) / 255.0)
        la = (lay.max(axis=2).astype(np.float32) / 255.0) * a_fade
        if glow_col:
            glow_add(frame, gm * a_fade, hex2bgr(glow_col), 14 * ctx.S, float(out.get("glow_strength", 1.0)))
        oc = np.array(ocol, np.float32)[None, None, :]
        frame[:] = np.clip(frame.astype(np.float32) * (1 - la[..., None]) + oc * la[..., None], 0, 255).astype(np.uint8)
    # optional label on region ---------------------------------------------------------------------
    if L.get("label"):
        lab = dict(L["label"]) if isinstance(L["label"], dict) else {"text": str(L["label"])}
        lab.setdefault("follow_ref", L.get("ref"))
        lab.setdefault("clip", L.get("clip"))
        lab["_t1"] = L["_t1"]
        draw_label(ctx, lab, max(0.0, lt - float(lab.get("delay", 0.2))))


# ------------------------------------------------------------------------------------------- label
def _label_params(L):
    st = L.get("style", "pop")
    base = {"pop": ("inter-extrabold", 54, "#FFFFFF", 4, None),
            "type": ("inter-bold", 46, "#FFFFFF", 3, None),
            "glow": ("mont-extrabold", 84, "#FFFFFF", 0, "#4DD0FF"),
            "outline": ("inter-black", 58, "#FFFFFF", 5, None),
            "big_name": ("inter-black", 92, "#FFFFFF", 0, None)}[st if st in ("pop", "type", "glow", "outline", "big_name") else "pop"]
    return base


def draw_label(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None:
        return
    u, v, s, dp = a
    if not in_frame(ctx, u, v, 400) and not L.get("curve_along"):
        return
    font, size, fill, stroke, glow = _label_params(L)
    size = float(L.get("size", size)) * ctx.S * persp(ctx, s, 0.45)
    fill = L.get("color", fill)
    text = str(L.get("text", ""))
    st = L.get("style", "pop")
    a_f = L_alpha(ctx, L, lt)
    if st == "type":
        n = int(lt / 0.04)
        shown = text[:max(0, min(len(text), n))]
        if not shown:
            return
        txt = shown
        sc = 1.0
        al = a_f
    else:
        txt = text
        sc = pop_scale(lt)
        al = pop_fade(lt) * a_f
    if L.get("pill"):
        pill = L["pill"] if isinstance(L["pill"], dict) else {}
        pcol = hex2bgr(pill.get("color", L.get("pill_color", "#2868C7")))
        sp, an = text_sprite(txt or " ", font, size, fill, 0, "#0A0E14", shadow=False)
        h, w = sp.shape[:2]
        pad = int(size * 0.35)
        pw, ph = w + pad, int(size * 1.35)
        bg = np.zeros((ph + 16, pw + 16, 4), np.float32)
        cv2.rectangle(bg, (8, 8), (pw + 8, ph + 8), (1, 1, 1, 1), -1)
        r = ph // 2
        rr = np.zeros((ph + 16, pw + 16), np.uint8)
        cv2.rectangle(rr, (8 + r, 8), (pw + 8 - r, ph + 8), 255, -1)
        cv2.circle(rr, (8 + r, 8 + r), r, 255, -1, cv2.LINE_AA)
        cv2.circle(rr, (pw + 8 - r, 8 + r), r, 255, -1, cv2.LINE_AA)
        a_m = rr.astype(np.float32) / 255.0
        ring = cv2.dilate(rr, np.ones((5, 5), np.uint8)).astype(np.float32) / 255.0 - a_m
        pc = np.array(pcol, np.float32) / 255.0
        bg = np.dstack([pc[0] * a_m + ring, pc[1] * a_m + ring, pc[2] * a_m + ring, np.clip(a_m + ring, 0, 1)]).astype(np.float32)
        blit(ctx.frame, bg, u, v, scale=sc, alpha=al)
        blit(ctx.frame, sp, u, v, scale=sc, alpha=al)
        return
    if L.get("curve_along"):
        pts = [ctx.cam.lonlat_to_screen_scalar(p[0], p[1])[:2] for p in L["curve_along"]]
        draw_curved_text(ctx, txt, np.array(pts, np.float64), font, size, fill, stroke, al, sc)
        return
    sp, an = text_sprite(txt, font, size, fill, stroke * ctx.S if stroke else 0, "#0A0E14", shadow=True, glow=L.get("glow", glow), glow_radius=int(14 * ctx.S))
    ang = float(L.get("angle", 0))
    if L.get("leader"):
        stem = float(L.get("stem", 70)) * ctx.S * clamp(lt / 0.25)
        cv2.line(ctx.frame, (int(u), int(v)), (int(u), int(v - stem)), (255, 255, 255), max(2, int(3 * ctx.S)), cv2.LINE_AA)
        cv2.circle(ctx.frame, (int(u), int(v)), int(8 * ctx.S), (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(ctx.frame, (int(u), int(v)), int(8 * ctx.S), (30, 30, 30), max(1, int(2 * ctx.S)), cv2.LINE_AA)
        v = v - stem - sp.shape[0] * 0.35
    blit(ctx.frame, sp, u, v, scale=sc, angle=ang, alpha=al)


def draw_curved_text(ctx, text, pts, font, size, fill, stroke, alpha, sc):
    """Glyph-by-glyph text laid along a screen polyline (upright, centred)."""
    if len(pts) < 2:
        return
    seg = np.hypot(*(pts[1:] - pts[:-1]).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    tot = cum[-1]
    f = get_font(font, size)
    adv = [f.getlength(ch) + size * 0.04 for ch in text]
    wtot = sum(adv) * sc
    if tot < 4:
        return
    # orientation: make text read left->right
    if pts[-1][0] < pts[0][0]:
        pts = pts[::-1]
        cum = np.concatenate([[0], np.cumsum(np.hypot(*(pts[1:] - pts[:-1]).T))])
    start = max(0.0, (tot - wtot) / 2.0)
    x = start
    for ch, w in zip(text, adv):
        if ch != " ":
            mid = x + w * sc / 2
            i = int(np.clip(np.searchsorted(cum, mid) - 1, 0, len(pts) - 2))
            t = (mid - cum[i]) / max(cum[i + 1] - cum[i], 1e-6)
            p = pts[i] + (pts[i + 1] - pts[i]) * t
            d = pts[min(i + 1, len(pts) - 1)] - pts[i]
            ang = math.degrees(math.atan2(d[1], d[0]))
            sp, _ = text_sprite(ch, font, size, fill, stroke * ctx.S if stroke else 3 * ctx.S, "#0A0E14", shadow=True)
            blit(ctx.frame, sp, p[0], p[1], scale=sc, angle=ang, alpha=alpha)
        x += w * sc


# ------------------------------------------------------------------------------------------- line
def _densify(pts, step_deg=1.0):
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / step_deg))
        for i in range(1, n + 1):
            out.append([a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n])
    return np.array(out)


def draw_line(ctx, L, lt):
    pts = L.get("pts") or []
    if len(pts) < 2:
        return
    d = _densify(np.array(pts, np.float64), float(L.get("step", 0.5)))
    u, v, s, dp = ctx.cam.project_lonlat(d[:, 0], d[:, 1])
    sp = np.column_stack([u, v])
    draw_t = float(L.get("draw", 0.8))
    p = ease("inOutCubic", clamp(lt / draw_t)) if draw_t > 0 else 1.0
    st = L.get("style", "solid")
    a_f = L_alpha(ctx, L, lt)
    col = hex2bgr(L.get("color", {"laser": "#E84FD0", "meridian": "#4DD0FF", "glow": "#4DD0FF", "dashed": "#FFD43B"}.get(st, "#FFFFFF")))
    w = float(L.get("width", {"dashed": 9, "laser": 7, "meridian": 7, "glow": 8}.get(st, 6))) * ctx.S
    part = partial_polyline(sp, p)
    frame = ctx.frame
    if st in ("glow", "meridian", "laser"):
        gm = np.zeros((ctx.H, ctx.W), np.uint8)
        draw_polyline(gm, part, 255, w * 2.6)
        gcol = col
        if st == "laser":
            gcol = hex2bgr(L.get("glow", "#8A4FFF"))
        glow_add(frame, gm.astype(np.float32) / 255.0 * a_f, gcol, 18 * ctx.S, 1.1)
        core = np.zeros((ctx.H, ctx.W, 3), np.uint8)
        if st == "laser" and len(part) > 2:
            # gradient: magenta -> violet-blue along length
            n = len(part)
            c0, c1 = np.array(col, np.float32), np.array(hex2bgr(L.get("color2", "#6A5CFF")), np.float32)
            for i in range(n - 1):
                c = c0 + (c1 - c0) * (i / max(1, n - 2))
                cv2.line(core, tuple(np.round(part[i]).astype(int)), tuple(np.round(part[i + 1]).astype(int)), tuple(int(x) for x in c), max(1, int(w * 0.8)), cv2.LINE_AA)
        else:
            draw_polyline(core, part, col, w * 0.9)
            draw_polyline(core, part, (255, 255, 255), w * 0.35)
        m = (core.max(axis=2) > 0).astype(np.float32) * a_f
        m = cv2.GaussianBlur(m, (0, 0), 0.8)[..., None]
        frame[:] = np.clip(frame.astype(np.float32) * (1 - m) + core.astype(np.float32) * m, 0, 255).astype(np.uint8)
    elif st == "dashed":
        lay = np.zeros((ctx.H, ctx.W, 3), np.uint8)
        edge = np.zeros((ctx.H, ctx.W), np.uint8)
        per = 34 * ctx.S
        seglen = np.hypot(*(part[1:] - part[:-1]).T) if len(part) > 1 else np.array([0])
        cum = np.concatenate([[0], np.cumsum(seglen)])
        tot = cum[-1]
        pos = 0.0
        while pos < tot:
            i0 = np.searchsorted(cum, pos) - 1
            e = min(pos + per * 0.58, tot)
            seg = [np.array(_pt_at(part, cum, pos)), np.array(_pt_at(part, cum, e))]
            cv2.line(edge, tuple(np.round(seg[0]).astype(int)), tuple(np.round(seg[1]).astype(int)), 255, int(w + 6 * ctx.S), cv2.LINE_AA)
            cv2.line(lay, tuple(np.round(seg[0]).astype(int)), tuple(np.round(seg[1]).astype(int)), col, int(w), cv2.LINE_AA)
            pos += per
        em = (edge.astype(np.float32) / 255.0 * 0.7 * a_f)[..., None]
        frame[:] = np.clip(frame.astype(np.float32) * (1 - em), 0, 255).astype(np.uint8)
        m = (lay.max(axis=2) > 0).astype(np.float32)[..., None] * a_f
        frame[:] = np.clip(frame.astype(np.float32) * (1 - m) + lay.astype(np.float32) * m, 0, 255).astype(np.uint8)
    else:  # solid / tape / border
        lay = np.zeros((ctx.H, ctx.W, 3), np.uint8)
        draw_polyline(lay, part, (10, 10, 10), w + 5 * ctx.S)
        m0 = (lay.max(axis=2) > 0).astype(np.float32)[..., None] * 0.55 * a_f
        frame[:] = np.clip(frame.astype(np.float32) * (1 - m0), 0, 255).astype(np.uint8)
        lay[:] = 0
        draw_polyline(lay, part, col, w)
        m = (lay.max(axis=2) > 0).astype(np.float32)[..., None] * a_f
        frame[:] = np.clip(frame.astype(np.float32) * (1 - m) + lay.astype(np.float32) * m, 0, 255).astype(np.uint8)
    # end X barrier ------------------------------------------------------------------------------
    if L.get("end_x") and p >= 1.0:
        tip = sp[-1]
        k = pop_scale(lt - draw_t) * 40 * ctx.S
        cv2.line(frame, (int(tip[0] - k), int(tip[1] - k)), (int(tip[0] + k), int(tip[1] + k)), (40, 40, 230), int(12 * ctx.S), cv2.LINE_AA)
        cv2.line(frame, (int(tip[0] - k), int(tip[1] + k)), (int(tip[0] + k), int(tip[1] - k)), (40, 40, 230), int(12 * ctx.S), cv2.LINE_AA)
    # travelling icon ------------------------------------------------------------------------------
    if L.get("travel_icon") and len(part) >= 1:
        e, _ = emoji_sprite(icon_char(L["travel_icon"]), size=int(86 * ctx.S))
        spb, _ = add_sticker_border(e, int(5 * ctx.S))
        blit(ctx.frame, spb, part[-1][0], part[-1][1], alpha=a_f)


def _pt_at(pts, cum, d):
    i = int(np.clip(np.searchsorted(cum, d) - 1, 0, len(pts) - 2))
    t = (d - cum[i]) / max(cum[i + 1] - cum[i], 1e-9)
    return pts[i] + (pts[i + 1] - pts[i]) * np.clip(t, 0, 1)


# ------------------------------------------------------------------------------------------- counter / people
def _person_sprite(h, color_bgr, alpha=1.0):
    w = int(h * 0.62)
    sp = np.zeros((h, w, 4), np.float32)
    m = np.zeros((h, w), np.uint8)
    cv2.circle(m, (w // 2, int(h * 0.2)), int(h * 0.17), 255, -1, cv2.LINE_AA)
    body = np.array([[w * 0.1, h], [w * 0.1, h * 0.55], [w * 0.28, h * 0.4], [w * 0.72, h * 0.4], [w * 0.9, h * 0.55], [w * 0.9, h]], np.float32)
    cv2.fillPoly(m, [np.round(body * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    a = m.astype(np.float32) / 255.0 * alpha
    c = np.array(color_bgr, np.float32) / 255.0
    sp[..., 0], sp[..., 1], sp[..., 2], sp[..., 3] = c[0] * a, c[1] * a, c[2] * a, a
    return sp


def draw_people(ctx, L, lt, at_px=None):
    count = int(L.get("count", 10))
    lit = int(L.get("lit", count))
    size = float(L.get("size", 74)) * ctx.S
    col = hex2bgr(L.get("color", "#4DD0FF"))
    dim = hex2bgr(L.get("dim_color", "#7A8A99"))
    stg = float(L.get("stagger", 0.07))
    if at_px is None:
        a = anchor_px(ctx, L)
        if a is None:
            return
        u, v = a[0], a[1]
    else:
        u, v = at_px
    per_row = int(L.get("per_row", 10))
    rows = math.ceil(count / per_row)
    sw = size * 0.74
    a_f = L_alpha(ctx, L, lt)
    for i in range(count):
        t_i = lt - i * stg
        if t_i <= 0:
            continue
        r, c = divmod(i, per_row)
        n_in_row = min(per_row, count - r * per_row)
        x = u + (c - (n_in_row - 1) / 2.0) * sw
        y = v + (r - (rows - 1) / 2.0) * size * 1.12
        sp = _person_sprite(int(size), col if i < lit else dim, 1.0 if i < lit else 0.85)
        blit(ctx.frame, sp, x, y, scale=pop_scale(t_i, 0.18), alpha=a_f)


def draw_counter(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None:
        return
    u, v = a[0], a[1]
    dur = float(L.get("dur", 0.65))
    p = ease("outCubic", clamp(lt / dur))
    val = lerp(float(L.get("from", 0)), float(L.get("to", 100)), p)
    dec = int(L.get("decimals", 0))
    txt = (("%." + str(dec) + "f") % val) + str(L.get("suffix", ""))
    if L.get("thousands"):
        txt = format(int(round(val)), ",") + str(L.get("suffix", ""))
    col = L.get("color", "#2EC8F5")
    size = float(L.get("size", 128)) * ctx.S
    sp, an = text_sprite(txt, "mont-black", size, col, 0, "#0A0E14", shadow=True, glow=col, glow_radius=int(16 * ctx.S), glow_strength=0.8)
    a_f = L_alpha(ctx, L, lt)
    blit(ctx.frame, sp, u, v, scale=pop_scale(lt, 0.3), alpha=pop_fade(lt) * a_f)
    y2 = v + sp.shape[0] * 0.5 + 10 * ctx.S
    if L.get("people"):
        pp = dict(L["people"]); pp.setdefault("color", col); pp.setdefault("size", 60); pp["_t1"] = L["_t1"]
        draw_people(ctx, pp, max(0.0, lt - 0.25), at_px=(u, y2 + float(pp.get("size", 60)) * ctx.S * 0.7))
        y2 += float(pp.get("size", 60)) * ctx.S * 1.4
    if L.get("badge"):
        bt = L["badge"]
        draw_label(ctx, {"text": bt, "style": "pop", "pill": {"color": col if len(col) == 7 else "#2868C7"}, "size": 38, "at": None,
                         "_t1": L["_t1"], "hold": L.get("hold")}, max(0, lt - 0.2)) if False else _badge(ctx, bt, u, y2 + 38 * ctx.S, col, max(0.0, lt - 0.2), a_f)


def _badge(ctx, text, u, v, color, lt, a_f):
    sp, _ = text_sprite(text, "inter-bold", 38 * ctx.S, "#FFFFFF", 0, "#0A0E14", shadow=False)
    h, w = sp.shape[:2]
    pw, ph = w + 14, int(h * 0.95)
    bg = np.zeros((ph, pw, 4), np.float32)
    m = np.zeros((ph, pw), np.uint8)
    r = ph // 2
    cv2.rectangle(m, (r, 0), (pw - r, ph - 1), 255, -1)
    cv2.circle(m, (r, r), r - 1, 255, -1, cv2.LINE_AA)
    cv2.circle(m, (pw - r, r), r - 1, 255, -1, cv2.LINE_AA)
    c = np.array(hex2bgr(color), np.float32) / 255.0
    a = m.astype(np.float32) / 255.0
    bg = np.dstack([c[0] * a, c[1] * a, c[2] * a, a])
    blit(ctx.frame, bg, u, v, scale=pop_scale(lt), alpha=pop_fade(lt) * a_f)
    blit(ctx.frame, sp, u, v, scale=pop_scale(lt), alpha=pop_fade(lt) * a_f)


# ------------------------------------------------------------------------------------------- pins
def draw_pin(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None or not in_frame(ctx, a[0], a[1], 200):
        return
    u, v, s, dp = a
    kind = L.get("kind", "info")
    size = float(L.get("size", 96)) * ctx.S * persp(ctx, s, 0.35)
    a_f = L_alpha(ctx, L, lt)
    sc = pop_scale(lt)
    R = int(size / 2)
    pad = 24
    cv = np.zeros((2 * R + 2 * pad, 2 * R + 2 * pad, 4), np.float32)
    cx = cy = R + pad
    mk = np.zeros(cv.shape[:2], np.uint8)
    cv2.circle(mk, (cx, cy), R, 255, -1, cv2.LINE_AA)
    a_m = mk.astype(np.float32) / 255.0
    base = (1, 1, 1) if kind in ("prohibit", "danger") else tuple(c / 255.0 for c in hex2bgr(L.get("color", "#2868C7")))
    cv[..., :3] = np.dstack([a_m * base[0], a_m * base[1], a_m * base[2]])
    cv[..., 3] = a_m
    ring = hex2bgr(L.get("ring_color", "#D93829" if kind in ("prohibit", "danger") else "#FFFFFF"))
    rw = max(3, int(R * (0.18 if kind in ("prohibit", "danger") else 0.07)))
    ring_m = np.zeros(cv.shape[:2], np.uint8)
    cv2.circle(ring_m, (cx, cy), R, 255, rw, cv2.LINE_AA)
    rm = ring_m.astype(np.float32) / 255.0
    rc = np.array(ring, np.float32) / 255.0
    for k in range(3):
        cv[..., k] = cv[..., k] * (1 - rm) + rc[k] * rm
    cv[..., 3] = np.clip(cv[..., 3] + rm, 0, 1)
    ic = icon_char(L.get("icon", "star"))
    if ic:
        e, _ = emoji_sprite(ic, size=int(R * 1.05))
        eh, ew = e.shape[:2]
        y0, x0 = cy - eh // 2, cx - ew // 2
        roi = cv[y0:y0 + eh, x0:x0 + ew]
        roi[:] = e + roi * (1 - e[..., 3:4])
    if kind in ("prohibit", "danger"):
        sl = np.zeros(cv.shape[:2], np.uint8)
        d = int(R * 0.72)
        cv2.line(sl, (cx - d, cy + d), (cx + d, cy - d), 255, rw, cv2.LINE_AA)
        sm = sl.astype(np.float32) / 255.0
        for k in range(3):
            cv[..., k] = cv[..., k] * (1 - sm) + rc[k] * sm
        cv[..., 3] = np.clip(cv[..., 3] + sm, 0, 1)
    # stem + shadow
    stem_h = int(R * 0.8)
    cv2.line(ctx.frame, (int(u), int(v)), (int(u), int(v - stem_h * min(1, sc))), (255, 255, 255), max(2, int(3 * ctx.S)), cv2.LINE_AA)
    blit(ctx.frame, add_sticker_border(cv, 0, shadow=True)[0], u, v - stem_h - R, scale=sc, alpha=pop_fade(lt) * a_f)
    if L.get("text"):
        sp, _ = text_sprite(str(L["text"]), "inter-extrabold", 40 * ctx.S, "#FFFFFF", 3 * ctx.S, "#0A0E14")
        blit(ctx.frame, sp, u, v - stem_h - 2 * R - 26 * ctx.S, scale=pop_scale(lt - 0.08), alpha=pop_fade(lt - 0.08) * a_f)


# ------------------------------------------------------------------------------------------- measure / arrow
def _arrowhead(img, p, d, size, color):
    d = d / (np.hypot(*d) + 1e-9)
    n = np.array([-d[1], d[0]])
    pts = np.array([p, p - d * size + n * size * 0.5, p - d * size - n * size * 0.5])
    cv2.fillPoly(img, [np.round(pts * 16).astype(np.int32)], color, cv2.LINE_AA, 4)


def draw_measure(ctx, L, lt):
    ua, va, *_ = ctx.cam.lonlat_to_screen_scalar(*L["a"])
    ub, vb, *_ = ctx.cam.lonlat_to_screen_scalar(*L["b"])
    p = ease("outCubic", clamp(lt / 0.5))
    col = hex2bgr(L.get("color", "#FFFFFF"))
    a_f = L_alpha(ctx, L, lt)
    A, B = np.array([ua, va]), np.array([ub, vb])
    E = A + (B - A) * p
    lay = np.zeros((ctx.H, ctx.W, 3), np.uint8)
    w = max(3, int(float(L.get("width", 7)) * ctx.S))
    cv2.line(lay, tuple(np.round(A).astype(int)), tuple(np.round(E).astype(int)), (0, 0, 0), w + 4, cv2.LINE_AA)
    cv2.line(lay, tuple(np.round(A).astype(int)), tuple(np.round(E).astype(int)), col, w, cv2.LINE_AA)
    d = B - A
    hs = 30 * ctx.S
    _arrowhead(lay, E, d, hs, col)
    _arrowhead(lay, A, -d, hs, col)
    m = (lay.max(axis=2) > 0).astype(np.float32)[..., None] * a_f
    ctx.frame[:] = np.clip(ctx.frame.astype(np.float32) * (1 - m) + lay.astype(np.float32) * m, 0, 255).astype(np.uint8)
    ang = math.degrees(math.atan2(d[1], d[0]))
    if ang > 90: ang -= 180
    if ang < -90: ang += 180
    mid = (A + B) / 2
    nrm = np.array([-d[1], d[0]]) / (np.hypot(*d) + 1e-9)
    off = nrm * 52 * ctx.S * (-1 if nrm[1] > 0 else 1)
    sp, _ = text_sprite(str(L.get("text", "")), "inter-black", float(L.get("size", 58)) * ctx.S, "#FFFFFF", 4 * ctx.S, "#0A0E14")
    blit(ctx.frame, sp, mid[0] + off[0], mid[1] + off[1], scale=pop_scale(lt - 0.25), angle=ang, alpha=pop_fade(lt - 0.25) * a_f)
    if L.get("text2"):
        sp2, _ = text_sprite(str(L["text2"]), "inter-bold", 40 * ctx.S, "#FFD43B", 3 * ctx.S, "#0A0E14")
        blit(ctx.frame, sp2, mid[0] - off[0] * 0.9, mid[1] - off[1] * 0.9, scale=pop_scale(lt - 0.4), angle=ang, alpha=pop_fade(lt - 0.4) * a_f)


def draw_arrow(ctx, L, lt):
    a = ctx.cam.lonlat_to_screen_scalar(*L["from"])
    b = ctx.cam.lonlat_to_screen_scalar(*L["to"])
    P0, P2 = np.array(a[:2]), np.array(b[:2])
    d = P2 - P0
    n = np.array([-d[1], d[0]]) / (np.hypot(*d) + 1e-9)
    P1 = (P0 + P2) / 2 + n * float(L.get("bend", 0.25)) * np.hypot(*d)
    ts = np.linspace(0, 1, 40)
    curve = ((1 - ts) ** 2)[:, None] * P0 + (2 * (1 - ts) * ts)[:, None] * P1 + (ts ** 2)[:, None] * P2
    p = ease("outCubic", clamp(lt / 0.6))
    part = partial_polyline(curve, p)
    col = hex2bgr(L.get("color", "#FFFFFF"))
    w = float(L.get("width", 7)) * ctx.S
    lay = np.zeros((ctx.H, ctx.W, 3), np.uint8)
    draw_polyline(lay, part, (0, 0, 0), w + 5 * ctx.S)
    draw_polyline(lay, part, col, w)
    if p > 0.85 and len(part) > 2:
        _arrowhead(lay, part[-1], part[-1] - part[-3], 34 * ctx.S, col)
    m = (lay.max(axis=2) > 0).astype(np.float32)[..., None] * L_alpha(ctx, L, lt)
    ctx.frame[:] = np.clip(ctx.frame.astype(np.float32) * (1 - m) + lay.astype(np.float32) * m, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------------------------------- flag / sticker / bubble / stamp
def _eyes(sp, scale=1.0, look=(0.0, 0.0), mood="normal"):
    h, w = sp.shape[:2]
    pad = 40
    big = np.zeros((h + pad, w, 4), np.float32)
    big[pad:] = sp
    r = int(min(w, h) * 0.17)
    for ex in (0.32, 0.68):
        cx, cy = int(w * ex), int(pad + h * 0.45)
        cv2.circle(big, (cx, cy), r, (1, 1, 1, 1), -1, cv2.LINE_AA)
        cv2.circle(big, (cx, cy), r, (0.1, 0.1, 0.1, 1), max(2, r // 7), cv2.LINE_AA)
        cv2.circle(big, (int(cx + look[0] * r * 0.45), int(cy + look[1] * r * 0.45)), int(r * 0.45), (0.05, 0.05, 0.05, 1), -1, cv2.LINE_AA)
    if mood == "angry":
        for ex, sgn in ((0.32, 1), (0.68, -1)):
            cx, cy = int(w * ex), int(pad + h * 0.45)
            cv2.line(big, (cx - r, cy - r - 4 * sgn), (cx + r, cy - r + 8 * sgn), (0.1, 0.1, 0.1, 1), max(3, r // 4), cv2.LINE_AA)
    return big


def draw_flag(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None or not in_frame(ctx, a[0], a[1], 300):
        return
    u, v, s, dp = a
    size = float(L.get("size", 170)) * ctx.S * persp(ctx, s, 0.4)
    e, _ = emoji_sprite(flag_emoji(L.get("iso", "")), size=int(size))
    if L.get("eyes"):
        e = _eyes(e, look=tuple(L.get("look", (math.sin(ctx.t * 2.0), 0.0))), mood=L.get("mood", "normal"))
    sp, _ = add_sticker_border(e, int(5 * ctx.S))
    bob = math.sin(ctx.t * 4.0 + L.get("phase", 0)) * 6 * ctx.S if L.get("bob", True) else 0
    blit(ctx.frame, sp, u, v + bob, scale=pop_scale(lt), angle=math.sin(ctx.t * 3.0) * 2.5, alpha=pop_fade(lt) * L_alpha(ctx, L, lt))
    if L.get("crown"):
        c, _ = emoji_sprite(icon_char("crown"), size=int(size * 0.5))
        blit(ctx.frame, c, u, v - sp.shape[0] * 0.5 + 6 * ctx.S + bob, scale=pop_scale(lt - 0.1), alpha=L_alpha(ctx, L, lt))
    if L.get("prop"):
        pc, _ = emoji_sprite(icon_char(L["prop"]), size=int(size * 0.6))
        blit(ctx.frame, pc, u + sp.shape[1] * 0.5, v + bob, scale=pop_scale(lt - 0.15), angle=math.sin(ctx.t * 6) * 14, alpha=L_alpha(ctx, L, lt))


def draw_sticker(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None or not in_frame(ctx, a[0], a[1], 300):
        return
    u, v, s, dp = a
    size = float(L.get("size", 220)) * ctx.S * persp(ctx, s, 0.3)
    ch = L.get("emoji") or icon_char(L.get("icon", "person"))
    e, _ = emoji_sprite(ch, size=int(size))
    sp, _ = add_sticker_border(e, int(7 * ctx.S))
    bob = math.sin(ctx.t * 3.6) * 8 * ctx.S if L.get("bob", True) else 0
    sc = pop_scale(lt) * (-1 if False else 1)
    blit(ctx.frame, sp, u, v + bob, scale=sc, sx=sc * (-1 if L.get("flip") else 1), angle=float(L.get("angle", 0)) + math.sin(ctx.t * 2.2) * 2, alpha=pop_fade(lt) * L_alpha(ctx, L, lt))


def draw_bubble(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None:
        return
    u, v = a[0], a[1]
    sp, _ = text_sprite(str(L.get("text", "")), "inter-black", float(L.get("size", 54)) * ctx.S, "#101418", 0, "#000", shadow=False)
    h, w = sp.shape[:2]
    pw, ph = w + 30, h + 14
    bg = np.zeros((ph + 40, pw + 20, 4), np.float32)
    m = np.zeros(bg.shape[:2], np.uint8)
    r = int(ph * 0.4)
    cv2.rectangle(m, (10 + r, 6), (10 + pw - r, 6 + ph), 255, -1)
    cv2.rectangle(m, (10, 6 + r), (10 + pw, 6 + ph - r), 255, -1)
    for cx, cy in ((10 + r, 6 + r), (10 + pw - r, 6 + r), (10 + r, 6 + ph - r), (10 + pw - r, 6 + ph - r)):
        cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    tail = np.array([[pw * 0.3, ph + 4], [pw * 0.22, ph + 34], [pw * 0.46, ph + 4]], np.float32) + np.array([10, 6], np.float32)
    cv2.fillPoly(m, [np.round(tail * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    a_m = m.astype(np.float32) / 255.0
    bg = np.dstack([a_m * 0.98, a_m * 0.98, a_m * 0.98, a_m])
    bg, _ = add_sticker_border(bg, 0, shadow=True)
    sc = pop_scale(lt)
    al = pop_fade(lt) * L_alpha(ctx, L, lt)
    blit(ctx.frame, bg, u, v, scale=sc, alpha=al)
    blit(ctx.frame, sp, u, v - 14 * ctx.S, scale=sc, alpha=al)


def draw_stamp(ctx, L, lt):
    a = anchor_px(ctx, L)
    u, v = (a[0], a[1]) if a else (ctx.W / 2, ctx.H * 0.4)
    col = L.get("color", "#D93829")
    sp, _ = text_sprite(str(L.get("text", "FAILED")).upper(), "inter-black", float(L.get("size", 110)) * ctx.S, col, 0, "#000", shadow=False)
    h, w = sp.shape[:2]
    bg = np.zeros((h + 24, w + 24, 4), np.float32)
    c = np.array(hex2bgr(col), np.float32) / 255.0
    for off, th in ((6, 7), (20, 4)):
        m = np.zeros(bg.shape[:2], np.uint8)
        cv2.rectangle(m, (off, off), (bg.shape[1] - off, bg.shape[0] - off), 255, max(2, int(th * ctx.S)), cv2.LINE_AA)
        mm = m.astype(np.float32) / 255.0
        bg[..., :3] += np.dstack([mm * c[0], mm * c[1], mm * c[2]])
        bg[..., 3] += mm
    bg = np.clip(bg, 0, 1)
    sc = lerp(2.2, 1.0, ease("outCubic", clamp(lt / 0.14))) if lt > 0 else 0
    al = clamp(lt / 0.05) * L_alpha(ctx, L, lt)
    ang = float(L.get("angle", -14))
    blit(ctx.frame, bg, u, v, scale=sc, angle=ang, alpha=al)
    blit(ctx.frame, sp, u, v, scale=sc, angle=ang, alpha=al)


def draw_radar(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None or not in_frame(ctx, a[0], a[1], 300):
        return
    lon, lat = (L["at"] if not isinstance(L.get("at"), str) else ctx.geo.resolve(L["at"]).centroid())
    col = hex2bgr(L.get("color", "#FFFFFF"))
    period = float(L.get("period", 1.2))
    nr = int(L.get("rings", 3))
    rad_deg = float(L.get("radius_deg", 2.5))
    lay = np.zeros((ctx.H, ctx.W), np.float32)
    for k in range(nr):
        ph = ((lt / period) - k / nr) % 1.0
        if lt < k * period / nr:
            continue
        r = rad_deg * ph
        th = np.linspace(0, 2 * math.pi, 60)
        pts_lon = lon + r * np.cos(th) / max(math.cos(math.radians(lat)), 0.2)
        pts_lat = lat + r * np.sin(th)
        u, v, *_ = ctx.cam.project_lonlat(pts_lon, pts_lat)
        tmp = np.zeros((ctx.H, ctx.W), np.uint8)
        draw_polyline(tmp, np.column_stack([u, v]), 255, max(2, 5 * ctx.S * (1 - ph) + 1))
        lay = np.maximum(lay, tmp.astype(np.float32) / 255.0 * (1 - ph))
    m = (lay * L_alpha(ctx, L, lt))[..., None]
    c = np.array(col, np.float32)[None, None, :]
    ctx.frame[:] = np.clip(ctx.frame.astype(np.float32) * (1 - m * 0.8) + c * m * 0.8, 0, 255).astype(np.uint8)
    cv2.circle(ctx.frame, (int(a[0]), int(a[1])), int(9 * ctx.S), col, -1, cv2.LINE_AA)
    cv2.circle(ctx.frame, (int(a[0]), int(a[1])), int(9 * ctx.S), (255, 255, 255), max(1, int(2 * ctx.S)), cv2.LINE_AA)


def draw_burst(ctx, L, lt):
    a = anchor_px(ctx, L)
    if a is None:
        return
    u, v = a[0], a[1]
    col = hex2bgr(L.get("color", "#FFFFFF"))
    size = float(L.get("size", 160)) * ctx.S
    k = pop_scale(lt, 0.3) * (1.0 - 0.15 * clamp(lt / 1.0)) * L_alpha(ctx, L, lt)
    lay = np.zeros((ctx.H, ctx.W), np.float32)
    cv2.circle(lay, (int(u), int(v)), int(size * 0.35 * k), 1.0, -1, cv2.LINE_AA)
    for i in range(12):
        ang = i * math.pi / 6 + lt * 0.5
        ln = size * (1.0 if i % 2 == 0 else 0.6) * k
        cv2.line(lay, (int(u), int(v)), (int(u + ln * math.cos(ang)), int(v + ln * math.sin(ang))), 1.0, max(2, int(5 * ctx.S)), cv2.LINE_AA)
    glow_add(ctx.frame, lay, col, 26 * ctx.S, 1.2)
    cv2.circle(ctx.frame, (int(u), int(v)), int(size * 0.22 * k), (255, 255, 255), -1, cv2.LINE_AA)


def draw_clouds(ctx, L, lt):
    n = int(L.get("count", 5))
    f, t_ = L["from"], L["to"]
    dur = max(0.1, L["_t1"] - L["_t0"])
    p = clamp(lt / dur)
    rng = np.random.default_rng(int(L.get("seed", 3)))
    for i in range(n):
        off = rng.random(2)
        lon = lerp(f[0], t_[0], p) + (off[0] - 0.5) * float(L.get("spread", 6.0))
        lat = lerp(f[1], t_[1], p) + (off[1] - 0.5) * float(L.get("spread", 6.0)) * 0.6
        ba = L.get("blocked_at")
        fade = 1.0
        if ba is not None and lon > ba:
            fade = clamp(1 - (lon - ba) / 2.0)
        u, v, s, dp = ctx.cam.lonlat_to_screen_scalar(lon, lat)
        if not in_frame(ctx, u, v, 300):
            continue
        size = (260 + 140 * rng.random()) * ctx.S * persp(ctx, s, 0.6)
        cl = _cloud_sprite(int(size), int(rng.integers(0, 1000)))
        sh = np.zeros_like(cl)
        sh[..., 3] = cl[..., 3] * 0.45
        blit(ctx.frame, sh, u + 40 * ctx.S, v + 70 * ctx.S, alpha=fade * 0.7 * clamp(lt / 0.6) * L_alpha(ctx, L, lt))
        blit(ctx.frame, cl, u, v - 20 * ctx.S, alpha=fade * 0.92 * clamp(lt / 0.6) * L_alpha(ctx, L, lt))


_CLOUD = {}


def _cloud_sprite(size, seed):
    k = (size // 20, seed)
    if k in _CLOUD:
        return _CLOUD[k]
    rng = np.random.default_rng(seed)
    S = size
    m = np.zeros((S, S), np.float32)
    for _ in range(14):
        cx, cy = float(np.clip(rng.normal(S / 2, S * 0.14), S * 0.28, S * 0.72)), float(np.clip(rng.normal(S / 2, S * 0.06), S * 0.42, S * 0.58))
        cv2.circle(m, (int(cx), int(cy)), int(S * (0.07 + 0.07 * rng.random())), 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), S * 0.035)
    m = np.clip(m * 1.4, 0, 1)
    shade = 0.82 + 0.18 * np.linspace(0, 1, S)[::-1][:, None] * np.ones((1, S), np.float32)
    sp = np.dstack([m * shade, m * shade, m * shade, m]).astype(np.float32)
    _CLOUD[k] = sp
    return sp


def draw_timecard(ctx, L, lt):
    a = anchor_px(ctx, L)
    u, v = (a[0], a[1]) if a else (ctx.W / 2, ctx.H * 0.3)
    al = L_alpha(ctx, L, lt)
    for side, sgn in (("left", -1), ("right", 1)):
        d = L.get(side)
        if not d:
            continue
        x = u + sgn * float(L.get("gap", 250)) * ctx.S
        tl = lt - (0 if side == "left" else 0.2)
        sp1, _ = text_sprite(str(d.get("title", "")), "inter-black", float(d.get("size", 66)) * ctx.S, d.get("color", "#FFFFFF"), 4 * ctx.S, "#0A0E14")
        sp2, _ = text_sprite(str(d.get("sub", "")), "inter-bold", 54 * ctx.S, "#FFD43B", 4 * ctx.S, "#0A0E14")
        blit(ctx.frame, sp1, x, v, scale=pop_scale(tl), alpha=pop_fade(tl) * al)
        blit(ctx.frame, sp2, x, v + sp1.shape[0] * 0.8, scale=pop_scale(tl - 0.1), alpha=pop_fade(tl - 0.1) * al)
    if L.get("arrow"):
        k = clamp((lt - 0.3) / 0.3)
        cv2.arrowedLine(ctx.frame, (int(u - 60 * ctx.S * k), int(v + 20 * ctx.S)), (int(u + 60 * ctx.S * k), int(v + 20 * ctx.S)), (255, 255, 255), int(8 * ctx.S), cv2.LINE_AA, tipLength=0.4)


def draw_rank(ctx, L, lt):
    items = L.get("items", [])
    H, W = ctx.H, ctx.W
    bg = np.zeros((H, W, 3), np.float32)
    bg[:] = np.array(hex2bgr("#0B2A5B"), np.float32)
    for x in range(0, W, int(60 * ctx.S)):
        bg[:, x:x + 1] += 14
    for y in range(0, H, int(60 * ctx.S)):
        bg[y:y + 1, :] += 14
    k = clamp(lt / 0.25)
    ctx.frame[:] = np.clip(ctx.frame.astype(np.float32) * (1 - k) + bg * k, 0, 255).astype(np.uint8)
    mx = max([float(i.get("value", 0)) for i in items] + [1e-9])
    top = H * 0.2
    gap = (H * 0.5) / max(1, len(items))
    for n, it in enumerate(items):
        tl = lt - 0.3 - n * 0.25
        if tl <= 0:
            continue
        p = ease("outCubic", clamp(tl / 0.6))
        y = top + n * gap
        wbar = (W * 0.6) * float(it.get("value", 0)) / mx * p
        col = hex2bgr("#FFD43B" if n == 0 else it.get("color", "#4DD0FF"))
        cv2.rectangle(ctx.frame, (int(W * 0.3), int(y)), (int(W * 0.3 + wbar), int(y + gap * 0.6)), col, -1)
        sp, _ = text_sprite(str(it.get("name", "")), "inter-extrabold", 46 * ctx.S, "#FFFFFF", 3 * ctx.S, "#0A0E14")
        blit(ctx.frame, sp, W * 0.15, y + gap * 0.3, scale=pop_scale(tl))
        if it.get("flag"):
            e, _ = emoji_sprite(flag_emoji(it["flag"]), size=int(70 * ctx.S))
            blit(ctx.frame, e, W * 0.07, y + gap * 0.3, scale=pop_scale(tl))
        vs, _ = text_sprite("%s" % it.get("label", it.get("value")), "mont-extrabold", 44 * ctx.S, "#FFFFFF", 3 * ctx.S, "#0A0E14")
        blit(ctx.frame, vs, W * 0.3 + wbar + vs.shape[1] * 0.5 + 10, y + gap * 0.3, scale=pop_scale(tl - 0.3), alpha=pop_fade(tl - 0.3))


DRAWERS = {
    "region": draw_region, "line": draw_line, "label": draw_label, "counter": draw_counter, "people": draw_people,
    "pin": draw_pin, "measure": draw_measure, "arrow": draw_arrow, "flag": draw_flag, "sticker": draw_sticker,
    "bubble": draw_bubble, "stamp": draw_stamp, "radar": draw_radar, "clouds": draw_clouds, "timecard": draw_timecard,
    "burst": draw_burst, "rank": draw_rank,
}
