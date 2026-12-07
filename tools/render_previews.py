#!/usr/bin/env python3
"""Render preview GIFs/PNGs of the Desk Buddy faces.

Update 9: the Grok face is driven by src/anim.h (ported in tools/anim_sim.py):
roaming / hops / expressions while idle, shrink -> dots -> pop while thinking.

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
import anim_sim as A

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


    def fillEllipseAA(self, cx, cy, a, b, ang, c):
        """Coverage-based rotated ellipse (long axis a along ang) at SS resolution."""
        if a <= 0.2 or b <= 0.2: return
        arr = np.array(self.im); H, W = arr.shape[0], arr.shape[1]
        hh = math.sqrt(a * a * math.sin(ang) ** 2 + b * b * math.cos(ang) ** 2); hw = math.sqrt(a * a * math.cos(ang) ** 2 + b * b * math.sin(ang) ** 2)
        x0 = max(0, int((cx - hw - 2) * SS)); x1 = min(W - 1, int((cx + hw + 2) * SS) + 1)
        y0 = max(0, int((cy - hh - 2) * SS)); y1 = min(H - 1, int((cy + hh + 2) * SS) + 1)
        if x1 < x0 or y1 < y0: return
        xs = ((np.arange(x0, x1 + 1, dtype=np.float32) + 0.5) / SS - cx)[None, :]
        ys = ((np.arange(y0, y1 + 1, dtype=np.float32) + 0.5) / SS - cy)[:, None]
        ca, sa = math.cos(ang), math.sin(ang)
        u = (xs * ca + ys * sa) / a; v = (-xs * sa + ys * ca) / b
        # signed distance approximation: (|p|-1)/|grad|, in device px, then scaled to SS pixels
        q = np.sqrt(u * u + v * v)
        gx = (u * ca / a - v * sa / b); gy = (u * sa / a + v * ca / b)
        g = np.sqrt(gx * gx + gy * gy) / np.maximum(q, 1e-6)
        d = (q - 1.0) / np.maximum(g, 1e-6)           # >0 outside, device px
        cov = np.clip(0.5 - d * SS, 0, 1)
        rgbc = np.array(rgb(c), dtype=np.float32)
        region = arr[y0:y1 + 1, x0:x1 + 1]; al = cov[..., None]
        region[:] = np.clip(region.astype(np.float32) * (1 - al) + rgbc * al, 0, 255).astype(np.uint8)
        self.im = Image.fromarray(arr); self.d = ImageDraw.Draw(self.im)

    def fillBentCapsule(self, cx, cy, length, width, ang, bend, c):
        """Port of fillBentCapsule(): ^-shaped pill, apex at (cx, cy)."""
        h = abs(bend); rad = width * 0.5; arc_len = length - width
        if h < 0.04 or arc_len < 0.5: return self.fillCapsule(cx, cy, length, width, ang, c)
        Ra = arc_len / (2.0 * h); sg = 1.0 if bend > 0 else -1.0
        nx, ny = -math.sin(ang) * sg, math.cos(ang) * sg
        Cx, Cy = cx + nx * Ra, cy + ny * Ra; ux, uy = -nx, -ny
        ch, sh = math.cos(h), math.sin(h)
        pxu, pyu = ux * ch - uy * sh, ux * sh + uy * ch; mxu, myu = ux * ch + uy * sh, -ux * sh + uy * ch
        pts = []
        for i in range(-2, 3):
            a = h * i * 0.5; ca, sa = math.cos(a), math.sin(a)
            pts.append((Cx + Ra * (ux * ca - uy * sa), Cy + Ra * (ux * sa + uy * ca)))
        pad = rad + 1.5
        arr = np.array(self.im); H, W = arr.shape[0], arr.shape[1]
        xa = max(0, int(math.floor((min(p[0] for p in pts) - pad) * SS))); xb = min(W - 1, int(math.ceil((max(p[0] for p in pts) + pad) * SS)))
        ya = max(0, int(math.floor((min(p[1] for p in pts) - pad) * SS))); yb = min(H - 1, int(math.ceil((max(p[1] for p in pts) + pad) * SS)))
        if xb < xa or yb < ya: return
        px = ((np.arange(xa, xb + 1, dtype=np.float32) + 0.5) / SS)[None, :]; py = ((np.arange(ya, yb + 1, dtype=np.float32) + 0.5) / SS)[:, None]
        qx, qy = px - Cx, py - Cy
        wedge = (mxu * qy - myu * qx >= 0) & (qx * pyu - qy * pxu >= 0)
        d_arc = np.abs(np.sqrt(qx * qx + qy * qy) - Ra)
        e1x, e1y, e2x, e2y = Cx + Ra * pxu, Cy + Ra * pyu, Cx + Ra * mxu, Cy + Ra * myu
        d_end = np.sqrt(np.minimum((px - e1x) ** 2 + (py - e1y) ** 2, (px - e2x) ** 2 + (py - e2y) ** 2))
        d = np.where(wedge, d_arc, d_end)
        cov = np.clip(rad + 0.5 - d, 0, 1)
        region = arr[ya:yb + 1, xa:xb + 1]; al = cov[..., None]
        region[:] = np.clip(region.astype(np.float32) * (1 - al) + np.array(rgb(c), dtype=np.float32) * al, 0, 255).astype(np.uint8)
        self.im = Image.fromarray(arr); self.d = ImageDraw.Draw(self.im)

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

    pz = f["pose"]
    if st < 0.99:
        breath = 2.4 * math.sin(t * 1.55) * pz.scale
        pulse = f["listen"] * (3.0 + 7.0 * f["level"])
        ballR = BALL_R * pz.scale + breath + pulse
        bx, by = 120.0 + pz.ox, cy + pz.oy
        ballC = col_scale(col_desat(primary, 0.78 * f["sleep"]),
                          (1.0 - 0.42 * f["sleep"]) * (1.0 - st))
        n_tr = len(pz.trail)
        for i in range(n_tr - 1, -1, -1):
            u = i / (n_tr - 1) if n_tr > 1 else 0.0
            tcol = col_lerp(0x39E6FF, 0x2B91FF, u * 2.0) if u < 0.5 else col_lerp(0x2B91FF, 0xD23CFF, (u - 0.5) * 2.0)
            tx_, ty_, a_ = pz.trail[i]
            c.fillCircleAA(120.0 + tx_, cy + ty_, max(2.0, ballR * (0.40 + 0.50 * a_)), col_scale(tcol, (0.20 + 0.65 * a_) * (1.0 - st)))
        if pz.dotsOn and pz.dotMode == 1:
            for i in range(3):
                a_ = pz.swirlA + i * 2.0943951
                c.fillCircleAA(bx + math.cos(a_) * pz.swirlR, by + math.sin(a_) * pz.swirlR, A.DOT_RS + 1.5, ballC)
        elif pz.dotsOn:
            for i in range(3):
                bump = A.dot_bump(pz.dotsT, i)
                r_ = (A.DOT_RC if i == 1 else A.DOT_RS) + 3.0 * bump
                bright = (0.78 if i == 1 else 0.45) + (0.22 if i == 1 else 0.40) * bump
                c.fillCircleAA(bx + (i - 1) * A.DOT_GAP * pz.dotSpread, by - 5.0 * bump, r_, col_scale(ballC, bright))
        else:
            sa = pz.stretchAng
            cs_, sn_ = math.cos(sa), math.sin(sa)
            if abs(pz.stretch - 1.0) < 0.004: c.fillCircleAA(bx, by, ballR, ballC)
            else: c.fillEllipseAA(bx, by, ballR * pz.stretch, ballR / pz.stretch, sa, ballC)
            if ballR > 18.0:
                hx, hy, hr = -0.40 * ballR, -0.45 * ballR, 0.16 * ballR
                if abs(pz.stretch - 1.0) >= 0.004:
                    u = hx * cs_ + hy * sn_; v = -hx * sn_ + hy * cs_
                    u *= pz.stretch; v /= pz.stretch
                    hx = u * cs_ - v * sn_; hy = u * sn_ + v * cs_
                c.fillCircleAA(bx + hx, by + hy, hr, col_lerp(ballC, 0xD8EEFF, 0.10))
            if f["listen"] > 0.01:
                th = 2.5 + f["level"] * 7.0 + 1.2 * math.sin(t * 6)
                c.fillArc(int(bx), int(by), ballR + 1, ballR + 1 + th, 0, 360,
                          col_scale(accent, f["listen"] * (0.45 + 0.50 * f["level"]) * (1.0 - st)))
            opn = clamp(f["eyeOpen"] * (1.0 - 0.88 * f["sleep"]), 0, 1)
            bounce = 0
            if f["compact"] > 0.05 or f["textAlpha"] > 0.05:
                bounce = 2.4 * math.sin(t * 10.0) * max(f["compact"], f["textAlpha"])
            eyeC = col_lerp(0x000000, ballC, st)
            if ballR > 14.0:
                for i in range(2):
                    e = pz.eye[i]
                    nx = A.EYE_RX[i] + e[4] + f["lookX"] * 0.090
                    ny = A.EYE_RY[i] + e[5] + f["lookY"] * 0.074 + (bounce / ballR if ballR > 1.0 else 0)
                    px_, py_, sLen, sWid, ang, vis = A.project_eye(nx, ny, pz.yaw, pz.pitch, e[2])
                    if not vis: continue
                    ulen = e[0] * sLen * (1.0 + 0.08 * f["widen"])
                    uwid = e[1] * sWid * (1.0 + 0.20 * f["widen"])
                    px_, py_, ulen, uwid = A.fit_eye_in_ball(px_, py_, ulen, uwid, ang, A.EYE_LIMIT)
                    ex, ey = px_ * ballR, py_ * ballR
                    length = ulen * ballR
                    wid = max(uwid * ballR * opn, 3.2)
                    if abs(pz.stretch - 1.0) >= 0.004:
                        u = ex * cs_ + ey * sn_; v = -ex * sn_ + ey * cs_
                        u *= pz.stretch; v /= pz.stretch
                        ex = u * cs_ - v * sn_; ey = u * sn_ + v * cs_
                        dxa, dya = math.cos(ang), math.sin(ang)
                        du = (dxa * cs_ + dya * sn_) * pz.stretch; dv = (-dxa * sn_ + dya * cs_) / pz.stretch
                        lf = math.sqrt(du * du + dv * dv); ang = math.atan2(dv, du) + sa; length *= lf; wid /= lf
                    c.fillBentCapsule(bx + ex, by + ey, length, wid, ang, e[3], eyeC)
        if pz.notif > 0.02:
            d_ = max(0.97 * ballR, 20.0) * 0.7071; nr = 11.0 * pz.notif
            c.fillCircleAA(bx + d_, by - d_, nr + 3.0, 0x000000)
            c.fillCircleAA(bx + d_, by - d_, nr, 0x00E5FF)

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
    w = bw * (1 + 0.08 * f["widen"]); h = bh * (1 + 0.22 * f["widen"]) * (1.0 - 0.28 * min(1.0, abs(pz.jolt))); r = lerp(18, 6, st)
    opn = clamp(f["eyeOpen"] * (1 - 0.88 * f["sleep"]), 0, 1)
    hh = max(h * opn, 4); lx, ly = f["lookX"] * 9 + pz.jolt * 4.0, f["lookY"] * 7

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
        ink = col_lerp(col_lerp(0xA9D2FF, 0x0A1628, clamp((pz.scale - 0.55) / 0.25, 0, 1)), primary, st) if st < 0.5 else col_scale(primary, 0.75)
        if f["icon"] == "wifi":
            ic = ink
            for i in (1, 2, 3): c.fillArc(120, 210, 6 * i - 2, 6 * i + 1, 225, 315, ic)
            c.fillCircle(120, 209, 2, ic)
            c.drawLine(106, 186, 134, 212, 0xFF4D4D, 3)
        elif f["icon"] == "alert":
            c.drawTriangle(120, 184, 106, 210, 134, 210, c=0xFF4D4D)
            c.fillRect(119, 192, 3, 10, 0xFF4D4D); c.fillRect(119, 204, 3, 3, 0xFF4D4D)

    on_ball = clamp((pz.scale - 0.55) / 0.25, 0, 1)
    ink = col_lerp(col_lerp(0xA9D2FF, 0x0A1628, on_ball), primary, st)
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
        self.toast = ""; self.wifi = True; self.hold_calm = False; self.level_fn = lambda t: 0
        self.anim = A.Anim(); self.anim.begin(0x9E3779B1 ^ seed)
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
        self.anim.on_reply()
    def frame(self, dt, draw=True):
        self.now += dt; now = self.now; s = self.state; a = self.a
        sleepy = (not self.wifi) or s == "error"
        a["widen"] = approach(a["widen"], s == "listen", 10, dt); a["listen"] = approach(a["listen"], s == "listen", 8, dt)
        a["think"] = approach(a["think"], s == "think", 6, dt); a["compact"] = approach(a["compact"], s == "talk", 5, dt)
        a["sleep"] = approach(a["sleep"], sleepy and s not in ("talk", "listen"), 3, dt)
        a["text"] = approach(a["text"], s == "talk" and a["compact"] > 0.6 and self.anim.text_ready(), 6, dt)
        calm = s == "idle" and self.style() < 0.01 and a["sleep"] < 0.05 and self.wifi and now >= self.bannerUntil and not self.lines
        plain_idle = s == "idle" and a["sleep"] < 0.05
        self.anim.update(dt, calm and not self.hold_calm, s == "think" and self.style() < 0.5, plain_idle, not plain_idle)
        if now > self.nextGlance:
            gx = [0, -1, 1, 0.5, -0.6, 0]; gy = [0, 0.2, -0.2, 0.6, -0.4, 0]; i = self.rng.randrange(6)
            self.lookT = [gx[i], gy[i]]; self.nextGlance = now + 1.5 + self.rng.random() * 3.5
        tx, ty = self.lookT
        if s == "think": tx, ty = 0.0, 0.0
        if s == "idle" and self.anim.pose.gaze: tx, ty = self.anim.pose.gx, self.anim.pose.gy
        if s in ("listen", "talk"): tx, ty = 0, (-0.15 if s == "listen" else 0)
        self.look = [approach(self.look[0], tx, 9, dt), approach(self.look[1], ty, 9, dt)]
        if now > self.nextBlink:
            self.blinkStart = now
            self.nextBlink = now + 0.28 if self.rng.random() < 0.22 else now + 2.5 + self.rng.random() * 3.0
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
                 textAlpha=0, pose=self.anim.pose)
        if not self.wifi and s != "talk": f["toast"] = "No WiFi"
        if self.lines:
            f["lines"] = self.lines; f["textAlpha"] = a["text"]
            f["scrollY"] = 0 if now < self.talkStart + 1.5 else min((now - self.talkStart - 1.5) * 22.0, self.max_scroll())
        if not draw: return None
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

# ---------------------------------------------------------------------------
# Update 9 v2 preview: scripted tour of the Grok Bot behaviours
# (motion style inspired by Benji Taylor, see anim.h)
# ---------------------------------------------------------------------------
def make_face2_preview(out_gif="/workspace/deskbuddy-face2-preview.gif", out_png="/workspace/deskbuddy-face2-preview.png", gif_fps=15):
    sim = Sim(0, seed=11); sim.level_fn = lambda t: speech_level(t)
    sim.nextBlink = 99; sim.bannerUntil = 0
    an = sim.anim
    dt = 1.0 / 30.0; frames = []; marks = {}; label = [""]; tick = [0]
    cap_f = ImageFont.truetype(BOLD[1] if os.path.exists(BOLD[1]) else BOLD[0], 12)
    def snap(name=None, text=None):
        """advance one 30 fps firmware frame; keep every 2nd frame for the 15 fps GIF"""
        if text is not None: label[0] = text
        tick[0] += 1; want = tick[0] % 2 == 0 or name
        img = sim.frame(dt, draw=bool(want))
        if not want: return
        cap = Image.new("RGB", (240, 22), (18, 18, 20)); ImageDraw.Draw(cap).text((120, 11), label[0], font=cap_f, fill=(190, 200, 215), anchor="mm")
        full = Image.new("RGB", (240, 262)); full.paste(img, (0, 0)); full.paste(cap, (0, 240))
        if tick[0] % 2 == 0: frames.append(full)
        if name and name not in marks: marks[name] = full
    def freeze():
        an.nextFlicker = 1e9; an.nextBehavior = 1e9; an.nextComet = 1e9; an.nextTurn = 1e9
    def idle(secs, text=None, name=None):
        for i in range(int(secs * 30)):
            freeze(); snap(name if i == int(secs * 30) - 1 else None, text)
    def hold_head(name, text, yaw, pitch, secs=1.05):
        freeze(); an.turning = 0; an.yawT = yaw; an.pitchT = pitch
        for i in range(int(secs * 30)):
            freeze(); snap(name if i == int(secs * 30) - 1 else None, text)
    def run(kind, text, probes, limit=9.0):
        """trigger a behaviour and run it to the end; probes = [(name, predicate)] snapshot the first frame where predicate holds"""
        sim.state = "idle"; freeze(); an.trigger(kind); label[0] = text
        left = list(probes)
        for _ in range(int(limit * 30)):
            freeze()
            nm = None
            for n, pr in left:
                if pr(): nm = n; left.remove((n, pr)); break
            snap(nm)
            if an.behavior == A.B_NONE: break
        idle(0.6)
    an.yawT = an.pitchT = 0.0; an.turning = 0; freeze()
    idle(2.0, "rest: facing the user, ~56% width, slow bob", "Facing the user (yaw = pitch = 0)")
    sim.nextBlink = 99
    hold_head("Look up", "head turns up (eyes near the top, tilt inward)", 0.0, -0.75)
    hold_head("Look down", "head turns down (eyes near the bottom)", 0.0, 0.80)
    hold_head("Look left", "head turns left", -0.70, 0.0)
    hold_head("Look right", "head turns right", 0.70, 0.0)
    hold_head("Look up-left", "head turns up-left", -0.50, -0.48)
    hold_head("Look down-left", "head turns down-left", -0.50, 0.52)
    hold_head("Facing the user (yaw = pitch = 0)", "springs back to face the user", 0.0, 0.0, 0.9)
    run(A.B_COMET, "comet: dot > figure-eight / loop with trail > stop > pop", [
        ("Comet: shrinks to a dot", lambda: an.stage == 0 and an.sc.x < 0.2),
        ("Comet: racing with fading trail", lambda: an.stage == 1 and an.stageT > 0.55 and len(an.pose.trail) >= 5),
        ("Comet: abrupt stop, slit eyes", lambda: an.stage == 2 and an.stageT > 0.14 and an.pose.scale > 0.35),
        ("Comet: pop, spring overshoot", lambda: an.stage == 2 and an.stageT > 0.2 and an.sc.x > 0.70)])
    run(A.B_SUSPECT, "suspicious: slit eyes, glide left / right", [
        ("Suspicious: slits, glides left", lambda: an.bt > 0.95), ("Suspicious: glides right", lambda: an.bt > 2.0)])
    run(A.B_SURPRISE, "surprise: stretch-pop, spring back", [("Surprise stretch-pop (tall/narrow)", lambda: an.bt > 0.08 and an.pose.stretch > 1.15)])
    run(A.B_SHRINKPOP, "shrink to a dot, spring up, settle", [("Shrink-pop: overshoot ~1.2x", lambda: an.bt > 0.55 and an.sc.x > 0.70)])
    run(A.B_SWIRL, "swirl-in: three dots spiral in, bounce", [
        ("Swirl-in (three dots)", lambda: an.stage == 2 and an.sr.x < 30), ("Swirl-in: merge + bounce", lambda: an.stage == 3 and an.sc.x > 0.70)])
    run(A.B_ANGRY, "angry / focused: egg body, wedge eyes", [("Angry / focused", lambda: an.bt > 1.0)])
    run(A.B_CONFUSED, "confused / derp: \\ / eyes", [("Confused / derp (\\ /)", lambda: an.bt > 0.9)])
    run(A.B_HAPPY, "happy: ^ ^ eyes, hops", [("Happy hop (^ ^)", lambda: an.bt > 0.62)])
    # thinking: ball -> loading dots -> centre springs up with the reply, notification dot, then text
    sim.state = "think"; sim.toast = "Thinking..."; label[0] = "think: ball > loading dots (centre bigger)"
    for i in range(int(3.0 * 30)):
        freeze()
        snap("Thinking: loading dots" if an.th == A.TH_DOTS and an.dotT > 0.55 else None)
    sim.reply(SAMPLE["grokbot"], Canvas()); sim.toast = ""; label[0] = "reply: dots merge, springs up, cyan dot, then text"
    for i in range(int(4.6 * 30)):
        freeze()
        nm = None
        if an.th == A.TH_OFF and an.sc.x > 0.55 and an.pose.notif > 0.8 and an.sc.v > 0 and an.sc.x < 0.95: nm = "Reply: pop-up, cyan dot, ball -5%"
        elif i > 3.4 * 30: nm = "Reply text (unchanged)"
        snap(nm)
    sim.state = "idle"; sim.lines = []; sim.toast = ""
    idle(1.2, "back to rest")
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=40) for f in frames]
    pal[0].save(out_gif, save_all=True, append_images=pal[1:], duration=int(1000 / gif_fps), loop=0, optimize=True, disposal=1)
    print("wrote", out_gif, len(frames), "frames,", round(os.path.getsize(out_gif) / 1e6, 2), "MB")
    order = ["Facing the user (yaw = pitch = 0)", "Look up", "Look down", "Look left", "Look right", "Look up-left",
             "Look down-left", "Comet: shrinks to a dot", "Comet: racing with fading trail", "Comet: abrupt stop, slit eyes",
             "Comet: pop, spring overshoot", "Suspicious: slits, glides left", "Suspicious: glides right", "Surprise stretch-pop (tall/narrow)",
             "Shrink-pop: overshoot ~1.2x", "Swirl-in (three dots)", "Swirl-in: merge + bounce", "Angry / focused",
             "Confused / derp (\\ /)", "Happy hop (^ ^)", "Thinking: loading dots", "Reply: pop-up, cyan dot, ball -5%", "Reply text (unchanged)"]
    cols = 6; rows = (len(order) + cols - 1) // cols; cw, ch, pad = 240, 262, 12
    sheet = Image.new("RGB", (pad + cols * (cw + pad), 46 + rows * (ch + 8 + pad)), (14, 14, 16)); d = ImageDraw.Draw(sheet)
    tf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18); lf = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    d.text((pad, 14), "Grok Bot desk buddy - update 9 v2: head turns + spring behaviours (preview of the firmware; motion style inspired by Benji Taylor)", font=tf, fill=(235, 238, 245))
    for i, name in enumerate(order):
        r, c = divmod(i, cols); x = pad + c * (cw + pad); y = 46 + r * (ch + 8 + pad)
        im = marks.get(name)
        if im is None: d.text((x, y), "(missing) " + name, font=lf, fill=(255, 90, 90)); continue
        sheet.paste(im.crop((0, 0, 240, 240)), (x, y)); d.text((x + cw // 2, y + 246), name, font=lf, fill=(180, 190, 205), anchor="mt")
    sheet.save(out_png); print("wrote", out_png, "missing:", [n for n in order if n not in marks])
    return marks

if __name__ == "__main__" and len(__import__("sys").argv) > 1 and __import__("sys").argv[1] == "face2":
    make_face2_preview(); raise SystemExit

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
