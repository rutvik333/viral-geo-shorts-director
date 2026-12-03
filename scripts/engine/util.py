"""Shared helpers: easing, colours, fonts, text/emoji sprites, sprite blitting."""
import math, os, glob
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

# ----------------------------------------------------------------------------- colours
def hex2bgr(h, default=(255, 255, 255)):
    if h is None:
        return default
    if isinstance(h, (list, tuple)):
        return (int(h[2]), int(h[1]), int(h[0]))
    h = str(h).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))
    except Exception:
        return default

def bgr2rgb(c):
    return (c[2], c[1], c[0])

def lerp(a, b, t):
    return a + (b - a) * t

def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x

def smoothstep(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)

# ----------------------------------------------------------------------------- easing
def _out_back_raw(x, s):
    x = x - 1.0
    return 1.0 + (s + 1.0) * x ** 3 + s * x ** 2

def _solve_overshoot(target=1.14):
    lo, hi = 0.5, 6.0
    xs = np.linspace(0, 1, 400)
    for _ in range(40):
        mid = (lo + hi) / 2
        if max(_out_back_raw(x, mid) for x in xs) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

_S_POP = _solve_overshoot(1.14)

def pop_scale(t, dur=0.24):
    """Elastic scale overshoot 0 -> 1.14 -> 1.0 (ease-out-back) over `dur` seconds."""
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    return max(0.0, _out_back_raw(t / dur, _S_POP))

def pop_fade(t, dur=0.10):
    return clamp(t / dur)

def ease(name, x):
    x = clamp(x)
    if name == "linear":
        return x
    if name == "outExpo":
        return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
    if name == "inOutSine":
        return -(math.cos(math.pi * x) - 1) / 2
    if name == "outCubic":
        return 1 - (1 - x) ** 3
    if name == "outBack":
        return _out_back_raw(x, 1.2)
    # inOutCubic default
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2

# ----------------------------------------------------------------------------- fonts
_INTER = "/usr/share/fonts/opentype/inter/Inter-%s.otf"
_MONT = "/usr/share/fonts/truetype/google-fonts/ofl/montserrat/Montserrat[wght].ttf"
_EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
_FONT_CACHE = {}

def _find_font(key):
    key = key.lower()
    if key.startswith("inter"):
        w = {"inter-medium": "Medium", "inter-regular": "Regular", "inter-semibold": "SemiBold", "inter-bold": "Bold",
             "inter-extrabold": "ExtraBold", "inter-black": "Black"}.get(key, "Bold")
        p = _INTER % w
        if os.path.exists(p):
            return p, None
    if key.startswith("mont"):
        wt = {"mont-bold": 700, "mont-extrabold": 800, "mont-black": 900, "mont-semibold": 600}.get(key, 800)
        if os.path.exists(_MONT):
            return _MONT, wt
    # fallbacks
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        if os.path.exists(p):
            return p, None
    return None, None

def get_font(key, size):
    size = max(6, int(round(size)))
    k = (key, size)
    if k in _FONT_CACHE:
        return _FONT_CACHE[k]
    path, wt = _find_font(key)
    try:
        f = ImageFont.truetype(path, size) if path else ImageFont.load_default()
        if wt is not None:
            try:
                f.set_variation_by_axes([wt])
            except Exception:
                pass
    except Exception:
        f = ImageFont.load_default()
    _FONT_CACHE[k] = f
    return f

# ----------------------------------------------------------------------------- sprites (premultiplied float32 BGRA)
def pil_to_sprite(im):
    """PIL RGBA -> premultiplied float32 BGRA in 0..1."""
    a = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
    rgb = a[..., :3] * a[..., 3:4]
    return np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], a[..., 3]]).astype(np.float32)

def sprite_from_bgra_u8(arr):
    a = arr.astype(np.float32) / 255.0
    a[..., :3] *= a[..., 3:4]
    return a

_TEXT_CACHE = {}

def text_sprite(text, font="inter-bold", size=48, fill="#FFFFFF", stroke=0, stroke_color="#0A0E14",
                shadow=True, glow=None, glow_radius=10, glow_strength=1.0, squeeze=1.0):
    """Render text -> (sprite, (anchor_x, anchor_y)) cached. Sprite is premultiplied float32 BGRA."""
    key = (text, font, int(size), str(fill), stroke, str(stroke_color), shadow, str(glow), glow_radius, glow_strength, squeeze)
    if key in _TEXT_CACHE:
        return _TEXT_CACHE[key]
    f = get_font(font, size)
    pad = int(max(8, stroke + glow_radius * 2.2 + (size * 0.12 if shadow else 0) + 6))
    tmp = Image.new("L", (4, 4))
    d = ImageDraw.Draw(tmp)
    l, t, r, b = d.textbbox((0, 0), text, font=f, stroke_width=int(stroke))
    w, h = int(r - l) + 2 * pad, int(b - t) + 2 * pad
    fillc = hex2bgr(fill)
    # layers
    fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(fg)
    ox, oy = pad - l, pad - t
    if stroke > 0:
        dd.text((ox, oy), text, font=f, fill=bgr2rgb(fillc) + (255,), stroke_width=int(stroke), stroke_fill=bgr2rgb(hex2bgr(stroke_color)) + (255,))
    else:
        dd.text((ox, oy), text, font=f, fill=bgr2rgb(fillc) + (255,))
    fg_sp = pil_to_sprite(fg)
    if squeeze != 1.0:
        nw = max(2, int(w * squeeze))
        fg_sp = cv2.resize(fg_sp, (nw, h), interpolation=cv2.INTER_AREA)
        w = nw
    out = np.zeros((h, w, 4), np.float32)
    if shadow:
        a = fg_sp[..., 3].copy()
        k = max(3, int(size * 0.09)) | 1
        sh = cv2.GaussianBlur(a, (k * 2 + 1, k * 2 + 1), k * 0.55)
        dy = max(2, int(size * 0.07))
        M = np.float32([[1, 0, 0], [0, 1, dy]])
        sh = cv2.warpAffine(sh, M, (w, h))
        out[..., 3] = np.clip(sh * 0.75, 0, 1)  # black shadow premult: rgb=0
    if glow:
        a = fg_sp[..., 3].copy()
        g = cv2.GaussianBlur(a, (0, 0), max(1.0, glow_radius * 0.5))
        gc = np.array(hex2bgr(glow), np.float32) / 255.0
        ga = np.clip(g * glow_strength * 1.6, 0, 1)
        # glow is additive-ish: add premult colour
        out[..., :3] += gc[None, None, :] * ga[..., None]
        out[..., 3] = np.clip(out[..., 3] + ga * 0.9, 0, 1)
    # composite fg over (shadow/glow)
    fa = fg_sp[..., 3:4]
    out[..., :3] = fg_sp[..., :3] + out[..., :3] * (1 - fa)
    out[..., 3] = np.clip(fg_sp[..., 3] + out[..., 3] * (1 - fg_sp[..., 3]), 0, 1)
    res = (out, (w / 2.0, h / 2.0))
    if len(_TEXT_CACHE) > 600:
        _TEXT_CACHE.clear()
    _TEXT_CACHE[key] = res
    return res

_EMOJI_CACHE = {}

def emoji_sprite(ch, size=128):
    """Colour emoji (or flag from regional-indicators) -> premultiplied sprite scaled to ~size px height."""
    k = (ch, size)
    if k in _EMOJI_CACHE:
        return _EMOJI_CACHE[k]
    try:
        f = ImageFont.truetype(_EMOJI, 109)
        im = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
        bb = im.getbbox()
        if bb:
            im = im.crop(bb)
        sp = pil_to_sprite(im)
    except Exception:
        sp = np.zeros((32, 32, 4), np.float32)
    h = sp.shape[0]
    sc = size / float(max(h, 1))
    if abs(sc - 1) > 0.02:
        sp = cv2.resize(sp, (max(2, int(sp.shape[1] * sc)), max(2, int(h * sc))), interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
    res = (sp, (sp.shape[1] / 2.0, sp.shape[0] / 2.0))
    _EMOJI_CACHE[k] = res
    return res

def flag_emoji(iso2):
    iso2 = (iso2 or "").upper()
    if len(iso2) != 2 or not iso2.isalpha():
        return "\U0001F3F3"
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in iso2)

def add_sticker_border(sp, px=6, color=(1, 1, 1), shadow=True):
    """Add white sticker border (and drop shadow) around a sprite."""
    h, w = sp.shape[:2]
    pad = px + 10
    big = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
    big[pad:pad + h, pad:pad + w] = sp
    a = (big[..., 3] > 0.05).astype(np.float32)
    k = np.ones((px * 2 + 1, px * 2 + 1), np.uint8)
    d = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (px * 2 + 1, px * 2 + 1)))
    d = cv2.GaussianBlur(d, (0, 0), 0.8)
    out = np.zeros_like(big)
    if shadow:
        sh = cv2.GaussianBlur(d, (0, 0), 5)
        sh = cv2.warpAffine(sh, np.float32([[1, 0, 3], [0, 1, 6]]), (big.shape[1], big.shape[0]))
        out[..., 3] = sh * 0.5
    border = np.dstack([d * color[0], d * color[1], d * color[2], d])
    out = border + out * (1 - d[..., None])
    out = big + out * (1 - big[..., 3:4])
    return out, (out.shape[1] / 2.0, out.shape[0] / 2.0)

# ----------------------------------------------------------------------------- blit
def blit(frame, sp, cx, cy, scale=1.0, angle=0.0, alpha=1.0, anchor=None, sx=None, sy=None, additive=False):
    """Composite premultiplied float32 BGRA sprite onto uint8 BGR frame, centred (or anchored) at (cx, cy).
    angle in degrees (clockwise on screen)."""
    if alpha <= 0.003 or sp is None:
        return
    sxx = (sx if sx is not None else scale)
    syy = (sy if sy is not None else scale)
    if sxx <= 0.01 or syy <= 0.01:
        return
    h, w = sp.shape[:2]
    ax, ay = anchor if anchor is not None else (w / 2.0, h / 2.0)
    H, W = frame.shape[:2]
    th = math.radians(angle)
    c, s = math.cos(th), math.sin(th)
    # forward matrix: p' = R * S * (p - a) + c
    M = np.array([[c * sxx, -s * syy, 0], [s * sxx, c * syy, 0]], np.float64)
    M[:, 2] = np.array([cx, cy]) - M[:, :2] @ np.array([ax, ay])
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float64)
    dst = corners @ M[:, :2].T + M[:, 2]
    x0, y0 = int(math.floor(dst[:, 0].min())) - 1, int(math.floor(dst[:, 1].min())) - 1
    x1, y1 = int(math.ceil(dst[:, 0].max())) + 1, int(math.ceil(dst[:, 1].max())) + 1
    x0c, y0c, x1c, y1c = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    M2 = M.copy()
    M2[0, 2] -= x0c
    M2[1, 2] -= y0c
    bw, bh = x1c - x0c, y1c - y0c
    if abs(sxx - 1) < 1e-3 and abs(syy - 1) < 1e-3 and abs(angle) < 1e-3 and abs(M2[0, 2] - round(M2[0, 2])) < 1e-3:
        ix, iy = int(round(-M2[0, 2])), int(round(-M2[1, 2]))
        # direct slice
        wrp = np.zeros((bh, bw, 4), np.float32)
        sx0, sy0 = max(0, ix), max(0, iy)
        sx1, sy1 = min(w, ix + bw), min(h, iy + bh)
        if sx1 > sx0 and sy1 > sy0:
            wrp[sy0 - iy:sy1 - iy, sx0 - ix:sx1 - ix] = sp[sy0:sy1, sx0:sx1]
    else:
        interp = cv2.INTER_AREA if (sxx < 0.6 and syy < 0.6) else cv2.INTER_LINEAR
        if interp == cv2.INTER_AREA:
            interp = cv2.INTER_LINEAR
        wrp = cv2.warpAffine(sp, M2, (bw, bh), flags=interp, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    roi = frame[y0c:y1c, x0c:x1c].astype(np.float32)
    a = wrp[..., 3:4] * alpha
    if additive:
        roi = roi + wrp[..., :3] * 255.0 * alpha
    else:
        roi = roi * (1 - a) + wrp[..., :3] * 255.0 * alpha
    frame[y0c:y1c, x0c:x1c] = np.clip(roi, 0, 255).astype(np.uint8)

def blend_roi(frame, roi, new_bgr_f32, alpha_f32):
    """frame[roi] = frame*(1-alpha)+new*alpha ; alpha float32 HxW (0..1), new float32 HxWx3 or color triple."""
    x0, y0, x1, y1 = roi
    base = frame[y0:y1, x0:x1].astype(np.float32)
    a = alpha_f32[..., None] if alpha_f32.ndim == 2 else alpha_f32
    new = new_bgr_f32 if isinstance(new_bgr_f32, np.ndarray) else np.array(new_bgr_f32, np.float32)[None, None, :]
    frame[y0:y1, x0:x1] = np.clip(base * (1 - a) + new * a, 0, 255).astype(np.uint8)

def add_roi(frame, roi, add_bgr, amount_f32):
    x0, y0, x1, y1 = roi
    base = frame[y0:y1, x0:x1].astype(np.float32)
    col = np.array(add_bgr, np.float32)[None, None, :]
    frame[y0:y1, x0:x1] = np.clip(base + col * amount_f32[..., None], 0, 255).astype(np.uint8)

def luma(bgr_f32):
    return bgr_f32[..., 0] * 0.114 + bgr_f32[..., 1] * 0.587 + bgr_f32[..., 2] * 0.299
