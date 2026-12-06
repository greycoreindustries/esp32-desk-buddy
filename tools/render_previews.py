#!/usr/bin/env python3
"""Render preview GIFs/PNGs of the Desk Buddy faces.

This is a straight Python port of src/face.cpp (faceDraw) and the animation
logic in src/main.cpp loop(), so the previews match the device. Rendered at
3x and downsampled (the firmware uses anti-aliased scanlines for the Grok
ball and capsules, and LovyanGFX fillSmooth* for the CRT face).

    pip install pillow
    python3 tools/render_previews.py        # writes previews/*.gif, *.png
                                            # and /workspace/deskbuddy-face-preview.png
"""
import math, os, random
from PIL import Image, ImageDraw, ImageFont
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "previews")
SS = 3                      # supersampling factor
FPS = 15

def font(path, px):
    for p in path:
        if os.path.exists(p): return ImageFont.truetype(p, px * SS)
    return ImageFont.load_default()
SANS = ["/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
BOLD = ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
F_TEXT, F_BOLD, F_SMALL = font(SANS, 16), font(BOLD, 16), font(SANS, 13)   # FreeSans9pt7b, FreeSansBold9pt7b, Font2

TEXT_TOP, TEXT_BOTTOM, TEXT_WRAP_W, TEXT_LINE_H = 104, 208, 164, 21

BOTS = [
    dict(id="grokbot",  name="Grok Bot",          style=0, primary=0x2B91FF, accent=0xB3DEFF),
    dict(id="greycore", name="Greycore Content",  style=1, primary=0xFFB000, accent=0xFF7A00),
]

EYE_RX  = (0.1017,  0.5716)
EYE_RY  = (-0.3296, -0.5494)
EYE_LEN = (0.5510,  0.5526)
EYE_WID = (0.2585,  0.1757)
EYE_ANG = math.radians(54.5)
BALL_R  = 108.0

def clamp(v, a, b): return a if v < a else b if v > b else v
def lerp(a, b, t): return a + (b - a) * t
def col_scale(c, k):
    k = clamp(k, 0, 1); return (int(((c >> 16) & 255) * k) << 16) | (int(((c >> 8) & 255) * k) << 8) | int((c & 255) * k)
def col_lerp(a, b, t):
    t = clamp(t, 0, 1); ch = lambda s: int(lerp((a >> s) & 255, (b >> s) & 255, t)) & 255
    return (ch(16) << 16) | (ch(8) << 8) | ch(0)
def col_desat(c, t):
    t = clamp(t, 0, 1)
    r, g, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
    m = (r * 77 + g * 150 + b * 29) >> 8
    return col_lerp(c, (m << 16) | (m << 8) | m, t)
def rgb(c): return ((c >> 16) & 255, (c >> 8) & 255, c & 255)

class Canvas:
    """Tiny subset of the LovyanGFX API, in 240x240 device coordinates."""
    def __init__(self):
        self.im = Image.new("RGB", (240 * SS, 240 * SS), (0, 0, 0)); self.d = ImageDraw.Draw(self.im); self.clip = None
    def S(self, v): return v * SS
    def fillSmoothRoundRect(self, x, y, w, h, r, c):
        if w <= 0 or h <= 0: return
        r = max(0, min(r, w / 2, h / 2))
        self.d.rounded_rectangle([self.S(x), self.S(y), self.S(x + w) - 1, self.S(y + h) - 1], radius=self.S(r), fill=rgb(c))
    def drawRoundRect(self, x, y, w, h, r, c):
        self.d.rounded_rectangle([self.S(x), self.S(y), self.S(x + w) - 1, self.S(y + h) - 1], radius=self.S(r), outline=rgb(c), width=SS)
    def fillSmoothCircle(self, x, y, r, c):
        self.d.ellipse([self.S(x - r), self.S(y - r), self.S(x + r), self.S(y + r)], fill=rgb(c))
    fillCircle = fillSmoothCircle
    def fillArc(self, x, y, r0, r1, a0, a1, c):
        if r1 <= 0: return
        self.d.arc([self.S(x - r1), self.S(y - r1), self.S(x + r1), self.S(y + r1)], a0, a1, fill=rgb(c), width=max(1, int(self.S(r1 - r0 + 1))))
    def drawLine(self, x0, y0, x1, y1, c, w=1):
        self.d.line([self.S(x0), self.S(y0), self.S(x1), self.S(y1)], fill=rgb(c), width=SS * w)
    def drawFastHLine(self, x, y, w, c):
        self.d.rectangle([self.S(x), self.S(y), self.S(x + w) - 1, self.S(y + 1) - 1], fill=rgb(c))
    def fillRect(self, x, y, w, h, c):
        self.d.rectangle([self.S(x), self.S(y), self.S(x + w) - 1, self.S(y + h) - 1], fill=rgb(c))
    def drawTriangle(self, *p, c):
        pts = [(self.S(p[i]), self.S(p[i + 1])) for i in range(0, 6, 2)]
        self.d.polygon(pts, outline=rgb(c), width=SS * 2)
    def drawString(self, s, x, y, fnt, c, anchor="mm"):
        self.d.text((self.S(x), self.S(y)), s, font=fnt, fill=rgb(c), anchor=anchor)
    def textWidth(self, s, fnt=F_TEXT): return self.d.textlength(s, font=fnt) / SS

    def fillCircleAA(self, cx, cy, R, c):
        """Port of fillCircleAA(): coverage-based disc at SS resolution."""
        if R <= 0.2: return
        arr = np.array(self.im)
        cr, cg, cb = rgb(c)
        H, W = arr.shape[0], arr.shape[1]
        # pixel size in device units is 1/SS
        # Work in SS pixel space; circle in device coords * SS
        scx, scy, sR = cx * SS, cy * SS, R * SS
        y0 = max(0, int(math.floor(scy - sR - 1)))
        y1 = min(H - 1, int(math.ceil(scy + sR + 1)))
        x0 = max(0, int(math.floor(scx - sR - 1)))
        x1 = min(W - 1, int(math.ceil(scx + sR + 1)))
        if x1 < x0 or y1 < y0: return
        ys = np.arange(y0, y1 + 1, dtype=np.float32) + 0.5
        xs = np.arange(x0, x1 + 1, dtype=np.float32) + 0.5
        dy = ys - scy
        dx = xs - scx
        d = np.sqrt(dx[None, :] ** 2 + dy[:, None] ** 2)
        cov = np.clip(sR + 0.5 - d, 0, 1)
        region = arr[y0:y1 + 1, x0:x1 + 1]
        a = cov[..., None]
        color = np.array([cr, cg, cb], dtype=np.float32)
        region[:] = np.clip(region.astype(np.float32) * (1 - a) + color * a, 0, 255).astype(np.uint8)
        self.im = Image.fromarray(arr)
        self.d = ImageDraw.Draw(self.im)

    def fillCapsule(self, cx, cy, length, width, ang, c):
        """Port of fillCapsule(): distance-to-segment, blended at SS resolution."""
        rad = width * 0.5
        if rad < 0.4 or length < 0.4: return
        ext = max(0.0, length * 0.5 - rad)
        ca, sa = math.cos(ang), math.sin(ang)
        ax, ay = ca * ext, sa * ext
        x1, y1, x2, y2 = cx - ax, cy - ay, cx + ax, cy + ay
        arr = np.array(self.im)
        cr, cg, cb = rgb(c)
        H, W = arr.shape[0], arr.shape[1]
        pad = rad + 1.5
        xa = max(0, int(math.floor((cx - abs(ax) - pad) * SS)))
        xb = min(W - 1, int(math.ceil((cx + abs(ax) + pad) * SS)))
        ya = max(0, int(math.floor((cy - abs(ay) - pad) * SS)))
        yb = min(H - 1, int(math.ceil((cy + abs(ay) + pad) * SS)))
        if xb < xa or yb < ya: return
        ys = (np.arange(ya, yb + 1, dtype=np.float32) + 0.5) / SS
        xs = (np.arange(xa, xb + 1, dtype=np.float32) + 0.5) / SS
        px = xs[None, :]
        py = ys[:, None]
        vx, vy = x2 - x1, y2 - y1
        v2 = vx * vx + vy * vy
        if v2 < 1e-6: v2 = 1e-6
        t = np.clip(((px - x1) * vx + (py - y1) * vy) / v2, 0, 1)
        dx = px - (x1 + t * vx)
        dy = py - (y1 + t * vy)
        d = np.sqrt(dx * dx + dy * dy)
        cov = np.clip(rad + 0.5 - d, 0, 1)
        region = arr[ya:yb + 1, xa:xb + 1]
        a = cov[..., None]
        color = np.array([cr, cg, cb], dtype=np.float32)
        region[:] = np.clip(region.astype(np.float32) * (1 - a) + color * a, 0, 255).astype(np.uint8)
        self.im = Image.fromarray(arr)
        self.d = ImageDraw.Draw(self.im)

    def final(self, bezel=True):
        im = self.im.resize((240, 240), Image.LANCZOS)
        if bezel:   # round mask: show the panel as the round screen it is
            mask = Image.new("L", (240 * SS, 240 * SS), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, 240 * SS - 1, 240 * SS - 1], fill=255)
            mask = mask.resize((240, 240), Image.LANCZOS)
            bg = Image.new("RGB", (240, 240), (26, 26, 28))
            im = Image.composite(im, bg, mask)
        return im

def crt_flicker(t, s):
    n = (int(t * 30.0) * 2654435761) & 0xFFFFFFFF
    n ^= n >> 13; n = (n * 0x5bd1e995) & 0xFFFFFFFF; n ^= n >> 15
    dip = 0.22 if n % 29 == 0 else 0.0
    return 1.0 - s * (dip + 0.035 * (0.5 + 0.5 * math.sin(t * 13.0)))

def face_draw(c, f):
    """Port of faceDraw() in src/face.cpp (yoff = 0, whole screen)."""
    st = clamp(f["style"], 0, 1)
    k = 1.0 - 0.45 * f["compact"]; fy = 120.0 - 62.0 * f["compact"]
    TX = lambda x: 120.0 + (x - 120.0) * k
    TY = lambda y: fy + (y - 120.0) * k
    t = f["t"]; primary, accent = f["primary"], f["accent"]
    fl = crt_flicker(t, st); P = col_scale(primary, fl); cy = 120

    if st < 0.99:
        breath = 2.4 * math.sin(t * 1.55)
        pulse = f["listen"] * (3.0 + 7.0 * f["level"])
        ballR = BALL_R + breath + pulse
        ballC = col_scale(col_desat(primary, 0.78 * f["sleep"]),
                          (1.0 - 0.42 * f["sleep"]) * (1.0 - st))
        c.fillCircleAA(120.0, cy, ballR, ballC)
        if f["think"] > 0.01:
            a0 = math.fmod(t * 140.0, 360.0)
            rr0, rr1 = ballR - 3.5, ballR + 2.5
            c.fillArc(120, cy, rr0, rr1, a0 - 40, a0, col_scale(accent, 0.40 * f["think"] * (1.0 - st)))
            c.fillArc(120, cy, rr0, rr1, a0, a0 + 95, col_scale(accent, 0.95 * f["think"] * (1.0 - st)))
        if f["listen"] > 0.01:
            th = 2.5 + f["level"] * 7.0 + 1.2 * math.sin(t * 6)
            c.fillArc(120, cy, ballR + 1, ballR + 1 + th, 0, 360,
                      col_scale(accent, f["listen"] * (0.45 + 0.50 * f["level"]) * (1.0 - st)))
        opn = clamp(f["eyeOpen"] * (1.0 - 0.88 * f["sleep"]), 0, 1)
        bounce = 0
        if f["compact"] > 0.05 or f["textAlpha"] > 0.05:
            bounce = 2.4 * math.sin(t * 10.0) * max(f["compact"], f["textAlpha"])
        eyeC = col_lerp(0x000000, ballC, st)
        for i in range(2):
            rx, ry = EYE_RX[i] * ballR, EYE_RY[i] * ballR
            if f["think"] > 0.01:
                ang0 = math.atan2(ry, rx)
                rad = math.hypot(rx, ry) * (1.0 - 0.08 * f["think"])
                a = ang0 + f["think"] * 0.22 * math.sin(t * 0.95)  # ~±12.6°
                rx, ry = math.cos(a) * rad, math.sin(a) * rad
            lookK = 1.0 - f["think"]
            ex = 120.0 + rx + f["lookX"] * 10.0 * lookK
            ey = cy + ry + f["lookY"] * 8.0 * lookK + bounce
            length = EYE_LEN[i] * ballR * (1.0 + 0.08 * f["widen"])
            wid = EYE_WID[i] * ballR * (1.0 + 0.20 * f["widen"])
            wid = max(wid * opn, 3.2)
            c.fillCapsule(ex, ey, length, wid, EYE_ANG, eyeC)

    if st > 0.01:
        tc = col_scale(primary, 0.32 * st)
        for i in range(48):
            a = math.radians(i * 7.5); r0 = 113; r1 = 103 if i % 4 == 0 else 108
            c.drawLine(120 + math.cos(a) * r0, cy + math.sin(a) * r0, 120 + math.cos(a) * r1, cy + math.sin(a) * r1, tc)
    if f["listen"] > 0.01 and st > 0.01:
        c.fillArc(120, cy, 117, 119, 0, 360, col_scale(accent, 0.22 * f["listen"] * st))
        th = 3 + f["level"] * 10 + 1.5 * math.sin(t * 6)
        c.fillArc(120, cy, 119 - th, 119, 0, 360, col_scale(accent, f["listen"] * (0.55 + 0.45 * f["level"]) * st))
    if f["think"] > 0.01 and st > 0.01:
        a0 = math.fmod(t * 300.0, 360.0)
        c.fillArc(120, cy, 111, 117, a0 - 50, a0, col_scale(accent, 0.35 * f["think"] * st))
        c.fillArc(120, cy, 111, 117, a0, a0 + 80, col_scale(accent, f["think"] * st))

    gap = lerp(44, 47, st); ey = lerp(104, 102, st) + 6 * f["sleep"]
    bw, bh = lerp(40, 60, st), lerp(60, 30, st)
    w = bw * (1 + 0.08 * f["widen"]); h = bh * (1 + 0.22 * f["widen"]); r = lerp(18, 6, st)
    opn = clamp(f["eyeOpen"] * (1 - 0.88 * f["sleep"]), 0, 1)
    hh = max(h * opn, 4); lx, ly = f["lookX"] * 9, f["lookY"] * 7

    if st > 0.01:
        vw, vh = (2 * gap + bw + 30) * k, (bh + 28) * k
        vx, vy = TX(120) - vw / 2, TY(ey) - vh / 2
        c.fillSmoothRoundRect(vx, vy, vw, vh, 14 * k, col_scale(primary, 0.09 * st))
        oc = col_scale(primary, 0.55 * st)
        c.drawRoundRect(vx, vy, vw, vh, 14 * k, oc); c.drawRoundRect(vx + 1, vy + 1, vw - 2, vh - 2, 13 * k, oc)
        sweep = math.fmod(t / 2.5, 1.0)
        c.drawFastHLine(vx + 6, vy + 3 + sweep * (vh - 6), vw - 12, col_scale(primary, 0.28 * st))
        c.fillCircle(vx + 9 * k, TY(ey), 3 * k, col_scale(primary, 0.45 * st))
        c.fillCircle(vx + vw - 9 * k, TY(ey), 3 * k, col_scale(primary, 0.45 * st))

    if st > 0.15:
        for side in (-1, 1):
            ex, eyc = 120 + side * gap + lx, ey + ly
            ww, eh = w * k, hh * k; rr = min(r * k, eh / 2)
            x0, y0 = TX(ex) - ww / 2, TY(eyc) - eh / 2
            c.fillSmoothRoundRect(x0, y0, ww, eh, rr, col_scale(P, st))
            lc = col_lerp(P, col_scale(primary, 0.25), st); off = int(t * 12) % 3
            yy = y0 + off
            while yy < y0 + eh:
                c.drawFastHLine(x0 + rr * 0.3, int(yy), ww - rr * 0.6, lc); yy += 3

    my = 120 + 52; cs = clamp(2 * st - 1, 0, 1); mode = f["mouthMode"]
    if cs > 0:
        N, bwid, bgap = 9, 7, 4; total = N * bwid + (N - 1) * bgap
        for i in range(N):
            bright = 1.0
            if mode == "talk": bh2 = 4 + 26 * f["mouth"] * (0.35 + 0.65 * abs(math.sin(t * (7 + i * 1.3) + i * 2.1)))
            elif mode == "listen": bh2 = 4 + 22 * f["level"] * (0.5 + 0.5 * math.sin(t * 9 + i))
            elif mode == "think":
                lit = int(t * 10) % (2 * N - 2); lit = 2 * N - 2 - lit if lit >= N else lit
                bh2, bright = (10, 1.0) if i == lit else (4, 0.35)
            elif mode == "sleep": continue
            else: bh2, bright = 3, 0.8
            x = 120 - total / 2 + i * (bwid + bgap); bhk = bh2 * k * cs
            c.fillRect(TX(x), TY(my) - bhk / 2, max(1, bwid * k), max(1, bhk), col_scale(P, cs * bright))

    if f["sleep"] > 0.5:
        if st > 0.4:
            for i in range(3):
                drift = math.fmod(t * 0.5 + i * 0.33, 1.0)
                c.drawString("z", 166 + i * 11, 74 - i * 13 - drift * 10, F_BOLD, col_scale(primary, 0.6 * f["sleep"]))
        ink = col_lerp(0x0A1628, primary, st) if st < 0.5 else col_scale(primary, 0.75)
        if f["icon"] == "wifi":
            ic = ink
            for i in (1, 2, 3): c.fillArc(120, 210, 6 * i - 2, 6 * i + 1, 225, 315, ic)
            c.fillCircle(120, 209, 2, ic)
            c.drawLine(106, 186, 134, 212, 0xFF4D4D, 3)
        elif f["icon"] == "alert":
            c.drawTriangle(120, 184, 106, 210, 134, 210, c=0xFF4D4D)
            c.fillRect(119, 192, 3, 10, 0xFF4D4D); c.fillRect(119, 204, 3, 3, 0xFF4D4D)

    ink = col_lerp(0x0A1628, primary, st)
    if f.get("banner") and f["bannerAlpha"] > 0.01 and f["compact"] < 0.5:
        c.drawString(f["banner"], 120, 214, F_BOLD, col_scale(ink, f["bannerAlpha"]))
    if f.get("toast") and f["compact"] < 0.5:
        c.drawString(f["toast"], 120, 164 if f["icon"] != "none" else 214, F_SMALL, col_scale(ink, 0.90))

    lines = f.get("lines")
    if lines and f["textAlpha"] > 0.01:
        if st < 0.7:
            scrim = col_scale(col_lerp(primary, 0x071018, 0.78), (1.0 - st) * f["textAlpha"])
            c.fillSmoothRoundRect(28, TEXT_TOP - 2, 184, TEXT_BOTTOM - TEXT_TOP + 4, 16, scrim)
        layer = Canvas()
        tcol = col_lerp(0xFFFFFF, col_lerp(primary, 0xFFFFFF, 0.45), st)
        for i, ln in enumerate(lines):
            y = TEXT_TOP + 4 + i * TEXT_LINE_H - f["scrollY"]
            if y < TEXT_TOP - TEXT_LINE_H or y > TEXT_BOTTOM: continue
            edge = min((y - TEXT_TOP + 4) / 14.0, (TEXT_BOTTOM - (y + 14)) / 14.0)
            layer.drawString(ln, 120, y, F_TEXT, col_scale(tcol, f["textAlpha"] * clamp(edge, 0, 1)), anchor="mt")
        box = (26 * SS, TEXT_TOP * SS, 214 * SS, TEXT_BOTTOM * SS)
        region = layer.im.crop(box); mask = region.convert("L").point(lambda v: 255 if v > 0 else 0)
        c.im.paste(region, box[:2], mask)

def wrap_text(text, c):
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.strip().split(" "):
            cand = (line + " " + word) if line else word
            if c.textWidth(cand) <= TEXT_WRAP_W: line = cand
            else:
                if line: lines.append(line)
                line = word
        if line: lines.append(line)
    return lines or ["(empty reply)"]

def approach(cur, target, rate, dt): return cur + (target - cur) * min(1.0, rate * dt)
def ease(x): return 2 * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 2 / 2

class Sim:
    """Mirror of the animation part of loop() in src/main.cpp."""
    def __init__(self, bot, seed=7):
        self.rng = random.Random(seed); self.bot = bot; self.state = "idle"; self.now = 0
        self.a = dict(widen=0, listen=0, think=0, compact=0, sleep=0, text=0)
        self.look = [0, 0]; self.lookT = [0, 0]; self.nextBlink = 1.2; self.nextGlance = 2.0; self.blinkStart = -9
        self.morph = None; self.bannerUntil = 1.5; self.lines = []; self.talkStart = 0; self.talkEnd = 0
        self.toast = ""; self.wifi = True; self.level_fn = lambda t: 0
    def switch(self, to):
        self.morph = dict(start=self.now, fs=self.style(), fp=self.primary(), fa=self.accent()); self.bot = to; self.bannerUntil = self.now + 1.5
    def mt(self):
        if not self.morph: return 1
        x = (self.now - self.morph["start"]) / 0.5; return 1 if x >= 1 else ease(x)
    def style(self):
        to = BOTS[self.bot]["style"]; t = self.mt(); return to if t >= 1 else lerp(self.morph["fs"], to, t)
    def primary(self):
        t = self.mt(); return BOTS[self.bot]["primary"] if t >= 1 else col_lerp(self.morph["fp"], BOTS[self.bot]["primary"], t)
    def accent(self):
        t = self.mt(); return BOTS[self.bot]["accent"] if t >= 1 else col_lerp(self.morph["fa"], BOTS[self.bot]["accent"], t)
    def max_scroll(self):
        content = len(self.lines) * TEXT_LINE_H + 8; win = TEXT_BOTTOM - TEXT_TOP; return max(0, content - win)
    def reply(self, text, c):
        self.lines = wrap_text(text, c); self.talkStart = self.now
        self.talkEnd = self.now + 1.5 + self.max_scroll() / 22.0 + 20.0; self.state = "talk"  # REPLY_HOLD_MS
    def frame(self, dt):
        self.now += dt; now = self.now; s = self.state; a = self.a
        sleepy = (not self.wifi) or s == "error"
        a["widen"] = approach(a["widen"], s == "listen", 10, dt); a["listen"] = approach(a["listen"], s == "listen", 8, dt)
        a["think"] = approach(a["think"], s == "think", 6, dt); a["compact"] = approach(a["compact"], s == "talk", 5, dt)
        a["sleep"] = approach(a["sleep"], sleepy and s not in ("talk", "listen"), 3, dt)
        a["text"] = approach(a["text"], s == "talk" and a["compact"] > 0.6, 6, dt)
        if now > self.nextGlance:
            gx = [0, -1, 1, 0.5, -0.6, 0]; gy = [0, 0.2, -0.2, 0.6, -0.4, 0]; i = self.rng.randrange(6)
            self.lookT = [gx[i], gy[i]]; self.nextGlance = now + 1.5 + self.rng.random() * 3.5
        tx, ty = self.lookT
        if s == "think": tx, ty = 0.55, -0.7
        if s in ("listen", "talk"): tx, ty = 0, (-0.15 if s == "listen" else 0)
        self.look = [approach(self.look[0], tx, 9, dt), approach(self.look[1], ty, 9, dt)]
        if now > self.nextBlink: self.blinkStart = now; self.nextBlink = now + 2.5 + self.rng.random() * 3.0
        opn = 1.0; bt = now - self.blinkStart
        if bt < 0.16: opn = abs(bt - 0.08) / 0.08
        m = self.mt()
        if m < 1: opn *= 1 - 0.9 * math.sin(m * math.pi)
        if s == "think": opn *= 0.85
        talking = s == "talk" and now + (20.0 - 1.0) < self.talkEnd; tt = now - self.talkStart
        level = self.level_fn(now) if s == "listen" else 0
        f = dict(t=now, style=self.style(), primary=self.primary(), accent=self.accent(), eyeOpen=opn,
                 widen=a["widen"], lookX=self.look[0], lookY=self.look[1], compact=a["compact"],
                 listen=a["listen"], level=level, think=a["think"], sleep=a["sleep"],
                 mouth=(0.5 + 0.5 * math.sin(tt * 18)) * (0.6 + 0.4 * math.sin(tt * 5.3)) if talking else 0,
                 mouthMode="listen" if s == "listen" else "think" if s == "think" else "talk" if talking else "sleep" if a["sleep"] > 0.5 else "idle",
                 icon=("wifi" if not self.wifi else "alert") if a["sleep"] > 0.5 else "none",
                 banner=BOTS[self.bot]["name"] if now < self.bannerUntil else None,
                 bannerAlpha=min(1, (self.bannerUntil - now) / 0.4), toast=self.toast if s in ("think", "error") else None,
                 textAlpha=0)
        if not self.wifi and s != "talk": f["toast"] = "No WiFi"
        if self.lines:
            f["lines"] = self.lines; f["textAlpha"] = a["text"]
            f["scrollY"] = 0 if now < self.talkStart + 1.5 else min((now - self.talkStart - 1.5) * 22.0, self.max_scroll())
        c = Canvas(); face_draw(c, f); return c.final()

def speech_level(t):
    env = max(0, math.sin(t * 2.1)) ** 0.6 * (0.55 + 0.45 * math.sin(t * 11.0) * math.sin(t * 3.7))
    return clamp(env + 0.08 * math.sin(t * 37), 0, 1)

SAMPLE = {
    "grokbot": "Sample reply: this is how an answer looks on the round screen. Text wraps to fit inside the circle and scrolls up when it runs longer than a few lines.",
    "greycore": "Sample reply from Greycore Content: answers wrap to fit the circle and scroll up while the visor talks, then the face returns to idle.",
}

def run(bi):
    sim = Sim(bi); frames = []; dt = 1.0 / FPS; c = Canvas()
    sim.level_fn = lambda t: speech_level(t)
    def seg(state, secs, toast=""):
        sim.state = state; sim.toast = toast
        for _ in range(int(secs * FPS)): frames.append(sim.frame(dt))
    seg("idle", 7)
    seg("listen", 6.5)
    seg("think", 6.5, "Thinking...")
    sim.reply(SAMPLE[BOTS[bi]["id"]], c)
    for _ in range(int(8 * FPS)): frames.append(sim.frame(dt))
    return frames, sim

def still(bi, state="idle", t=3.3):
    sim = Sim(bi); sim.nextBlink = 99; sim.nextGlance = 99; sim.bannerUntil = 0
    sim.state = state; sim.level_fn = lambda t: 0.6
    img = None
    for _ in range(int(t * FPS)): img = sim.frame(1.0 / FPS)
    return img

def save_gif(frames, path):
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=128) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=int(1000 / FPS), loop=0, optimize=True, disposal=1)

def make_user_preview():
    """2x2 grid of Grok Bot states for the user: idle, listening, thinking, talking."""
    labels = [("idle", "Idle"), ("listen", "Listening"), ("think", "Thinking"), ("talk", "Talking")]
    imgs = []
    for st, _ in labels:
        sim = Sim(0); sim.nextBlink = 99; sim.bannerUntil = 0; sim.level_fn = lambda t: 0.7
        if st == "talk":
            sim.reply(SAMPLE["grokbot"], Canvas())
        else:
            sim.state = st
            if st == "think": sim.toast = "Thinking..."
        img = None
        for _ in range(int(2.4 * FPS)):
            img = sim.frame(1.0 / FPS)
        imgs.append(img)
    pad, gap, caption = 28, 20, 32
    cell = 240
    cols, rows = 2, 2
    W = pad * 2 + cols * cell + (cols - 1) * gap
    H = pad + 36 + rows * (cell + caption) + (rows - 1) * gap + 8
    sheet = Image.new("RGB", (W, H), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    try:
        title_f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        cap_f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
    except Exception:
        title_f = cap_f = ImageFont.load_default()
    d.text((W // 2, 16), "Grok Bot  ·  desk buddy face", font=title_f, fill=(230, 230, 232), anchor="mt")
    for i, ((_, label), img) in enumerate(zip(labels, imgs)):
        r, c = divmod(i, 2)
        x = pad + c * (cell + gap)
        y = pad + 36 + r * (cell + caption + gap)
        sheet.paste(img, (x, y))
        d.text((x + cell // 2, y + cell + 8), label, font=cap_f, fill=(180, 186, 196), anchor="mt")
    path = "/workspace/deskbuddy-face-preview.png"
    sheet.save(path)
    print("wrote", path)
    return path

def main():
    os.makedirs(OUT, exist_ok=True)
    for bi, b in enumerate(BOTS):
        frames, _ = run(bi)
        save_gif(frames, os.path.join(OUT, f"{b['id']}_face.gif"))
        still(bi).save(os.path.join(OUT, f"{b['id']}_face.png"))
        # contact sheet of every state, for quick review
        sheet = Image.new("RGB", (240 * 5 + 40, 240 + 20), (26, 26, 28))
        for j, st in enumerate(["idle", "listen", "think", "talk", "error"]):
            sim = Sim(bi); sim.nextBlink = 99; sim.bannerUntil = 0; sim.level_fn = lambda t: 0.7
            if st == "talk": sim.reply(SAMPLE[b["id"]], Canvas())
            else: sim.state = st
            if st == "error": sim.wifi = False
            img = None
            for _ in range(int(2.4 * FPS)): img = sim.frame(1.0 / FPS)
            sheet.paste(img, (10 + j * 245, 10))
        sheet.save(os.path.join(OUT, f"{b['id']}_states.png"))
        print("wrote", b["id"])
    # bot switch morph demo: Grok Bot -> Greycore Content -> Grok Bot
    sim = Sim(0); frames = []
    for i in range(int(7.5 * FPS)):
        if i == int(1.5 * FPS): sim.switch(1)
        if i == int(5.0 * FPS): sim.switch(0)
        frames.append(sim.frame(1.0 / FPS))
    save_gif(frames, os.path.join(OUT, "switch_morph.gif"))
    print("wrote switch_morph")
    make_user_preview()

if __name__ == "__main__":
    main()
