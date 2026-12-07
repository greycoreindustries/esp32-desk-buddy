"""Python port of src/anim.h (update 9 v2): same xorshift RNG, same constants, same
order of operations. render_previews.py drives it; tools/check_anim_parity.py compares
it against the C++ header on a PC.

Credit: motion style inspired by Benji Taylor's animation work
(https://github.com/benjitaylor, https://x.com/benjitaylor/status/2093784094060736634, https://benji.org).
No code from him is used.
"""
import math, struct

def F(x):
    """round to float32 like the firmware does for clocks / schedule times (keeps event timing identical)"""
    return struct.unpack('f', struct.pack('f', x))[0]

BALL_R = 108.0; SAFE_R = 118.5; REST = 0.62; DOT_RC = 10.5; DOT_RS = 7.0; DOT_GAP = 27.0
COMET_S = 0.075; SWIRL_R0 = 54.0; TRAIL_N = 6
(EX_NEUTRAL, EX_SURPRISED, EX_HAPPY, EX_SAD, EX_CONFUSED, EX_SLIT, EX_SUSPECT, EX_ANGRY) = range(8)
(B_NONE, B_COMET, B_SUSPECT, B_SURPRISE, B_SHRINKPOP, B_SWIRL, B_ANGRY, B_CONFUSED, B_HAPPY, B_SAD, B_LOOK, B_COUNT) = range(12)
TH_OFF, TH_SHRINK, TH_DOTS, TH_MERGE = range(4)
D = math.pi / 180.0
HALF_PI = 1.5707963; TWO_PI = 6.2831853

# Facing-the-user eye centres. Two vertical pills, symmetric, slightly above centre.
EYE_RX = (-0.24,  0.24)
EYE_RY = (-0.08, -0.08)
YAW_MAX = 0.85; PITCH_MAX = 0.90; EYE_LIMIT = 0.96
# Head-turn targets, radians. pitch > 0 looks down; yaw > 0 looks right.
TURN_YAW   = (0, -0.70, 0.70,  0,    0,    -0.50,  0.50, -0.50,  0.50)
TURN_PITCH = (0,  0,    0,    -0.75, 0.80, -0.48, -0.48,  0.52,  0.52)

def _eye_basis(nx, ny, nz, yaw, pitch, ang):
    cp, sp, cy, sy = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
    x2 = nx * cy + (-ny * sp + nz * cp) * sy
    y2 = ny * cp + nz * sp
    z2 = -nx * sy + (-ny * sp + nz * cp) * cy
    rx, ry, rz = cy, 0.0, -sy
    ux, uy, uz = -sy * sp, cp, -cy * sp
    ndr = x2 * rx + y2 * ry + z2 * rz
    ndu = x2 * ux + y2 * uy + z2 * uz
    trx, try_, trz = rx - x2 * ndr, ry - y2 * ndr, rz - z2 * ndr
    tux, tuy, tuz = ux - x2 * ndu, uy - y2 * ndu, uz - z2 * ndu
    tlen = math.sqrt(trx * trx + try_ * try_ + trz * trz)
    if tlen < 1e-5: return 1.0, 1.0, ang
    trx, try_, trz = trx / tlen, try_ / tlen, trz / tlen
    td = trx * tux + try_ * tuy + trz * tuz
    tux, tuy, tuz = tux - trx * td, tuy - try_ * td, tuz - trz * td
    ulen = math.sqrt(tux * tux + tuy * tuy + tuz * tuz)
    if ulen > 1e-5: tux, tuy, tuz = tux / ulen, tuy / ulen, tuz / ulen
    ca, sa = math.cos(ang), math.sin(ang)
    ax, ay = ca * trx + sa * tux, ca * try_ + sa * tuy
    bx, by = -sa * trx + ca * tux, -sa * try_ + ca * tuy
    sl = math.sqrt(ax * ax + ay * ay)
    sw = math.sqrt(bx * bx + by * by)
    oa = math.atan2(ay, ax) if sl > 1e-5 else ang
    return sl, sw, oa

def project_eye(nx, ny, yaw, pitch, ang):
    """Mirror of animProjectEye() in anim.h. Returns (x, y, sLen, sWid, ang, vis)."""
    r2 = nx * nx + ny * ny
    if r2 > 0.96:
        s = 0.9798 / math.sqrt(r2); nx *= s; ny *= s; r2 = nx * nx + ny * ny
    nz = math.sqrt(max(0.0, 1.0 - r2))
    cp, sp, cy, sy = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
    x1, y1, z1 = nx, ny * cp + nz * sp, -ny * sp + nz * cp
    x2 = x1 * cy + z1 * sy
    y2 = y1
    z2 = -x1 * sy + z1 * cy
    vis = z2 > 0.12
    sl0, sw0, a0 = _eye_basis(nx, ny, nz, 0, 0, ang)
    sl1, sw1, a1 = _eye_basis(nx, ny, nz, yaw, pitch, ang)
    sLen = sl1 / sl0 if sl0 > 1e-4 else 1.0
    sWid = sw1 / sw0 if sw0 > 1e-4 else 1.0
    if sLen < 0.22: sLen = 0.22
    if sWid < 0.22: sWid = 0.22
    oang = ang + (a1 - a0)
    if not vis: sLen = sWid = 0.0
    return x2, y2, sLen, sWid, oang, vis

def capsule_reach(cx, cy, L, W, ang):
    rad = W * 0.5
    ext = max(0.0, L * 0.5 - rad)
    ca, sa = math.cos(ang), math.sin(ang)
    r = math.sqrt(cx * cx + cy * cy) + rad
    for s in (-1, 1):
        px = cx + s * ext * ca; py = cy + s * ext * sa
        d = math.sqrt(px * px + py * py) + rad
        if d > r: r = d
    return r

def fit_eye_in_ball(cx, cy, length, wid, ang, limit=EYE_LIMIT):
    """Mirror of animFitEyeInBall(). Returns (cx, cy, length, wid)."""
    if capsule_reach(cx, cy, length, wid, ang) <= limit:
        return cx, cy, length, wid
    cr = math.sqrt(cx * cx + cy * cy)
    rad = wid * 0.5
    maxC = limit - rad - 0.01
    if maxC < 0.15: maxC = 0.15
    if cr > maxC and cr > 1e-5:
        s = maxC / cr; cx *= s; cy *= s
    if capsule_reach(cx, cy, length, wid, ang) <= limit:
        return cx, cy, length, wid
    lo, hi = min(wid, length), length
    if capsule_reach(cx, cy, lo, wid, ang) > limit:
        wlo, whi = 0.04, wid
        for _ in range(10):
            mid = 0.5 * (wlo + whi)
            if capsule_reach(cx, cy, min(lo, mid * 2.0), mid, ang) <= limit: wlo = mid
            else: whi = mid
        return cx, cy, min(lo, wlo * 2.0), wlo
    for _ in range(10):
        mid = 0.5 * (lo + hi)
        if capsule_reach(cx, cy, mid, wid, ang) <= limit: lo = mid
        else: hi = mid
    return cx, cy, lo, wid

# len wid ang bend dx dy
EXPR_EYES = [
    [(0.4400, 0.2200, 84.0 * D, 0.00, 0.00, 0.00), (0.4400, 0.2200, 96.0 * D, 0.00, 0.00, 0.00)],
    [(0.3600, 0.3400, 90.0 * D, 0.00, 0.00, -0.04), (0.3600, 0.3400, 90.0 * D, 0.00, 0.00, -0.04)],
    [(0.4000, 0.2200, -8.0 * D, 0.85, 0.00, -0.02), (0.4000, 0.2200, 8.0 * D, 0.85, 0.00, -0.02)],
    [(0.4200, 0.2100, -28.0 * D, 0.60, 0.00, 0.04), (0.4200, 0.2100, 28.0 * D, 0.60, 0.00, 0.04)],
    [(0.4000, 0.2400, 40.0 * D, 0.00, 0.00, 0.00), (0.4000, 0.1800, -62.0 * D, 0.00, 0.02, 0.02)],
    [(0.4000, 0.1000, 0.0 * D, 0.00, 0.00, 0.02), (0.4000, 0.1000, 0.0 * D, 0.00, 0.00, 0.02)],
    [(0.4000, 0.1200, 8.0 * D, 0.30, 0.00, 0.02), (0.4000, 0.1200, -8.0 * D, 0.30, 0.00, 0.02)],
    [(0.4000, 0.2400, 32.0 * D, 0.00, 0.00, 0.00), (0.4000, 0.2400, -32.0 * D, 0.00, 0.00, 0.00)],
]

def clamp(v, a, b): return a if v < a else (b if v > b else v)

class Spring:
    __slots__ = ("x", "v", "target", "k", "z")
    def __init__(self): self.x = 0.0; self.v = 0.0; self.target = 0.0; self.k = 200.0; self.z = 0.6
    def set(self, k, z): self.k = k; self.z = z
    def step(self, h):
        a = self.k * (self.target - self.x) - 2.0 * self.z * math.sqrt(self.k) * self.v
        self.v += a * h; self.x += self.v * h

class Pose:
    def __init__(self):
        self.ox = 0.0; self.oy = 0.0; self.scale = REST; self.stretch = 1.0; self.stretchAng = 0.0
        self.dotsOn = False; self.dotMode = 0; self.dotSpread = 0.0; self.dotsT = 0.0; self.swirlR = 0.0; self.swirlA = 0.0
        self.notif = 0.0
        self.eye = [list(EXPR_EYES[0][0]), list(EXPR_EYES[0][1])]   # len wid ang bend dx dy
        self.jolt = 0.0; self.gaze = False; self.gx = 0.0; self.gy = 0.0
        self.yaw = 0.0; self.pitch = 0.0
        self.trail = []   # (x, y, alpha) newest first

def dot_bump(t, i):
    cyc = math.fmod(t, 0.9) / 0.9 - i * 0.16
    if cyc < 0: cyc += 1.0
    return math.sin(cyc * TWO_PI) if cyc < 0.5 else 0.0

WEIGHTS = [0, 0, 6, 6, 4, 4, 3, 4, 4, 2, 2]

class Anim:
    def __init__(self):
        self.pose = Pose()
        self.px, self.py, self.sc, self.sq, self.ds, self.sr, self.nf = (Spring() for _ in range(7))
        self.yw, self.pt = Spring(), Spring()
        self.es = [Spring() for _ in range(12)]
        self.jx = 0.0; self.jv = 0.0; self.clock = 0.0; self.restT = REST; self.rng = 2463534242
        self.behavior = B_NONE; self.stage = 0; self.lastBehavior = B_NONE; self.stageT = 0.0; self.bt = 0.0
        self.nextBehavior = 5.0; self.nextComet = 14.0; self.nextFlicker = 8.0; self.nextJolt = 6.0
        self.nextTurn = 3.0; self.turnUntil = 0.0; self.yawT = 0.0; self.pitchT = 0.0; self.turning = 0
        self.posTX = 0.0; self.posTY = 0.0; self.scaleT = REST; self.sqT = 0.0
        self.pK = 260.0; self.pZ = 0.58; self.scK = 220.0; self.scZ = 0.46; self.kStr = 1.0 / 900.0; self.maxStr = 0.28
        self.gxT = 0.0; self.gyT = 0.0; self.gazeT = 0.0; self.dwellT = 0.0
        self.pathA = 90.0; self.psi = 0.0; self.mir = 1.0; self.pathType = 0
        self.swirlOn = False; self.swirlA0 = 0.0
        self.hopped = [False] * 4; self.didA = False; self.didB = False
        self.exprCur = EX_NEUTRAL; self.exprUntil = 0.0; self.replyHappyUntil = 0.0; self.notifUntil = 0.0
        self.lastDirAng = 0.0; self.bobW = 0.0
        self.trx = [0.0] * 8; self.try_ = [0.0] * 8; self.trt = [0.0] * 8; self.trHead = 0; self.trCount = 0; self.trAcc = 0.0
        self.th = TH_OFF; self.thT = 0.0; self.dotT = 0.0

    def rnd(self):
        r = self.rng
        r ^= (r << 13) & 0xFFFFFFFF; r ^= r >> 17; r ^= (r << 5) & 0xFFFFFFFF
        self.rng = r & 0xFFFFFFFF; return self.rng
    def rf(self): return (self.rnd() >> 8) * (1.0 / 16777216.0)
    def ri(self, n): return int(self.rf() * n)

    def begin(self, seed):
        self.rng = seed if seed else 2463534242
        for _ in range(4): self.rnd()
        for e in range(2):
            for j in range(6):
                s = self.es[e * 6 + j]; s.x = s.target = EXPR_EYES[EX_NEUTRAL][e][j]
        self.sc.x = self.sc.target = REST; self.sc.set(220.0, 0.46)
        self.px.set(260.0, 0.58); self.py.set(260.0, 0.58)
        self.sq.set(300.0, 0.32); self.ds.set(300.0, 0.55); self.sr.set(30.0, 1.0); self.nf.set(330.0, 0.45)
        self.yw.set(240.0, 0.58); self.pt.set(240.0, 0.58)
        self.nextBehavior = F(4.0 + self.rf() * 3.0); self.nextComet = F(12.0 + self.rf() * 8.0)
        self.nextFlicker = F(7.0 + self.rf() * 4.0); self.nextJolt = F(4.0 + self.rf() * 6.0)
        self.nextTurn = F(2.0 + self.rf() * 2.5); self.turnUntil = 0.0; self.turning = 0; self.yawT = self.pitchT = 0.0

    def set_expr(self, e, hold): self.exprCur = e; self.exprUntil = F(self.clock + hold)
    def on_reply(self): self.replyHappyUntil = F(self.clock + 1.25); self.notifUntil = F(self.clock + 0.55)
    def text_ready(self): return self.th == TH_OFF and self.sc.x > 0.9 and self.clock >= self.notifUntil - 0.08
    def trigger(self, b): self.start_behavior(b)

    def update(self, dt, idleOK, thinking, idleAny, full):
        self.clock = F(self.clock + dt)
        self.restT = 1.0 if full else REST
        if self.behavior != B_NONE and not idleOK: self.abort_behavior()
        if not idleOK:
            if self.nextBehavior < self.clock + 4.0: self.nextBehavior = F(self.clock + 4.0 + self.rf() * 3.0)
            if self.nextComet < self.clock + 8.0: self.nextComet = F(self.clock + 8.0 + self.rf() * 4.0)
            if self.nextFlicker < self.clock + 3.0: self.nextFlicker = F(self.clock + 3.0 + self.rf() * 3.0)
            if self.nextTurn < self.clock + 2.0: self.nextTurn = F(self.clock + 2.0 + self.rf() * 2.0)
        self.update_think(dt, thinking)
        if idleOK and self.th == TH_OFF:
            if self.behavior != B_NONE: self.step_behavior(dt)
            else:
                if self.clock >= self.nextComet: self.start_behavior(B_COMET)
                elif self.clock >= self.nextBehavior: self.start_behavior(self.pick())
                elif self.clock >= self.nextFlicker:
                    r = self.ri(10)
                    self.set_expr(EX_SURPRISED if r < 4 else EX_HAPPY if r < 8 else EX_CONFUSED, 0.35 + self.rf() * 0.25)
                    self.sc.v += 0.35
                    self.nextFlicker = F(self.clock + 7.0 + self.rf() * 6.0)
                    if self.nextFlicker < self.nextBehavior and self.nextBehavior - self.nextFlicker < 1.0:
                        self.nextFlicker = F(self.nextBehavior + 1.0)
                self.step_head_turn()
        if idleAny and self.clock >= self.nextJolt:
            sgn = -1.0 if self.rf() < 0.5 else 1.0
            mag = 16.0 + self.rf() * 8.0
            self.jv += sgn * mag; self.nextJolt = F(self.clock + 6.0 + self.rf() * 8.0)
        fast = (not idleOK) or self.th != TH_OFF
        if self.behavior == B_NONE:
            self.posTX = self.posTY = 0.0; self.scaleT = self.restT; self.sqT = 0.0; self.pose.gaze = False
            self.pK = 320.0 if fast else 260.0; self.pZ = 0.85 if fast else 0.58
            self.scK = 260.0 if full else 220.0; self.scZ = 0.55 if full else 0.46
            self.kStr = 1.0 / 900.0; self.maxStr = 0.28
        if self.th != TH_OFF:
            self.posTX = self.posTY = 0.0; self.scaleT = DOT_RC / BALL_R; self.pK = 320.0; self.pZ = 0.85; self.scK = 330.0; self.scZ = 0.75; self.sqT = 0.0
        self.px.target = self.posTX; self.py.target = self.posTY; self.sc.target = self.scaleT; self.sq.target = self.sqT
        self.px.set(self.pK, self.pZ); self.py.set(self.pK, self.pZ); self.sc.set(self.scK, self.scZ); self.sq.set(300.0, 0.32)
        self.ds.target = 1.0 if self.th == TH_DOTS else 0.0; self.ds.set(300.0, 0.55)
        self.nf.target = 1.0 if self.clock < self.notifUntil else 0.0; self.nf.set(330.0, 0.45)
        self.sr.set(30.0, 1.0)
        bobT = 1.0 if (idleOK and self.behavior == B_NONE and self.th == TH_OFF and not full) else 0.0
        self.bobW += (bobT - self.bobW) * (1.0 if 6.0 * dt > 1.0 else 6.0 * dt)
        if (not idleOK) or self.th != TH_OFF:
            self.yawT = 0.0
            self.pitchT = -0.34 if (thinking and self.th in (TH_OFF, TH_SHRINK, TH_DOTS)) else 0.0
            self.turning = 0
        self.yawT = clamp(self.yawT, -YAW_MAX, YAW_MAX)
        self.pitchT = clamp(self.pitchT, -PITCH_MAX, PITCH_MAX)
        self.yw.target = self.yawT; self.pt.target = self.pitchT
        yk, yz = (360.0, 0.80) if fast else (240.0, 0.58)
        self.yw.set(yk, yz); self.pt.set(yk, yz)
        ex = self.exprCur
        if self.clock >= self.exprUntil: ex = EX_NEUTRAL
        if self.clock < self.replyHappyUntil: ex = EX_HAPPY
        for e in range(2):
            for j in range(6):
                s = self.es[e * 6 + j]; s.target = EXPR_EYES[ex][e][j]; s.set(300.0, 0.7)
        rem = dt
        while rem > 1e-5:
            h = 0.008 if rem > 0.008 else rem; rem -= h
            self.px.step(h); self.py.step(h); self.sc.step(h); self.sq.step(h); self.ds.step(h); self.sr.step(h); self.nf.step(h)
            self.yw.step(h); self.pt.step(h)
            for s in self.es: s.step(h)
            ja = 300.0 * (0 - self.jx) - 2.0 * 0.25 * math.sqrt(300.0) * self.jv; self.jv += ja * h; self.jx += self.jv * h
        if self.behavior == B_COMET and self.stage == 1:
            self.trAcc += dt
            if self.trAcc >= 0.03:
                self.trAcc -= 0.03
                self.trHead = (self.trHead + 1) & 7
                self.trx[self.trHead] = self.px.x; self.try_[self.trHead] = self.py.x; self.trt[self.trHead] = self.clock
                if self.trCount < 8: self.trCount += 1
        self.derive_pose()

    def pick(self):
        for tries in range(4):
            r = self.rf() * 35.0; b = B_SUSPECT
            for i in range(B_SUSPECT, B_COUNT):
                if r < WEIGHTS[i]: b = i; break
                r -= WEIGHTS[i]
            if b != self.lastBehavior or tries == 3: return b
        return B_SUSPECT

    def start_behavior(self, b):
        self.behavior = b; self.lastBehavior = b; self.stage = 0; self.stageT = 0.0; self.bt = 0.0
        self.hopped = [False] * 4; self.didA = self.didB = False
        self.gazeT = 0.0; self.pose.gaze = False; self.gxT = self.gyT = 0.0
        self.yawT = self.pitchT = 0.0; self.turning = 0
        if b == B_COMET:
            self.pathType = 0 if self.rf() < 0.5 else 1; self.psi = self.rf() * TWO_PI; self.mir = -1.0 if self.rf() < 0.5 else 1.0
            self.pathA = 88.0 + self.rf() * 8.0
            self.scaleT = COMET_S; self.scK = 330.0; self.scZ = 0.75
        elif b == B_SUSPECT: self.set_expr(EX_SUSPECT, 2.7); self.sqT = 0.08; self.lastDirAng = 0.0
        elif b == B_SURPRISE:
            self.set_expr(EX_SURPRISED, 1.1); self.sq.v += 4.5; self.lastDirAng = HALF_PI; self.sc.v += 0.5; self.py.v -= 60.0; self.pitchT = -0.16
        elif b == B_SHRINKPOP: self.scaleT = self.restT * 0.1; self.scK = 330.0; self.scZ = 0.8
        elif b == B_SWIRL: self.scaleT = DOT_RC / BALL_R; self.scK = 330.0; self.scZ = 0.75
        elif b == B_ANGRY: self.set_expr(EX_ANGRY, 1.9); self.sqT = 0.07; self.lastDirAng = HALF_PI
        elif b == B_CONFUSED: self.set_expr(EX_CONFUSED, 1.7)
        elif b == B_HAPPY: self.set_expr(EX_HAPPY, 1.4); self.pitchT = -0.08
        elif b == B_SAD: self.set_expr(EX_SAD, 1.6); self.scaleT = self.restT * 0.95; self.posTY = 5.0; self.pitchT = 0.42

    def abort_behavior(self):
        self.behavior = B_NONE; self.exprUntil = 0.0; self.swirlOn = False
        self.yawT = self.pitchT = 0.0; self.turning = 0

    def end_behavior(self):
        wasComet = self.behavior == B_COMET
        self.behavior = B_NONE; self.pose.gaze = False; self.swirlOn = False
        self.yawT = self.pitchT = 0.0; self.turning = 0
        self.nextTurn = F(self.clock + 1.0 + self.rf() * 2.0)
        self.nextBehavior = F(self.clock + 3.5 + self.rf() * 5.0)
        if wasComet:
            self.nextComet = F(self.clock + 11.0 + self.rf() * 13.0)
            if self.nextBehavior < self.clock + 4.0: self.nextBehavior = F(self.clock + 4.0)
        elif self.nextComet < self.clock + 4.0: self.nextComet = F(self.clock + 4.0)
        if self.nextFlicker < self.clock + 2.0: self.nextFlicker = F(self.clock + 2.0 + self.rf() * 2.0)

    def arrived(self, tx, ty, tol):
        dx = self.px.x - tx; dy = self.py.x - ty
        return dx * dx + dy * dy < tol * tol and self.px.v * self.px.v + self.py.v * self.py.v < 60.0 * 60.0
    def goto_stage(self, s): self.stage = s; self.stageT = 0.0

    def gaze_wander(self, dt, period, amp):
        self.gazeT = F(self.gazeT - dt)
        if self.gazeT <= 0:
            self.gazeT = period
            i = 1 + self.ri(8)
            self.yawT = TURN_YAW[i]; self.pitchT = TURN_PITCH[i]
            self.gxT = (self.rf() * 2 - 1) * amp; self.gyT = (self.rf() * 2 - 1) * amp * 0.6

    def pick_turn(self):
        i = 1 + self.ri(8)
        self.yawT = TURN_YAW[i]; self.pitchT = TURN_PITCH[i]
        hold = 0.6 + self.rf() * 1.4
        self.turnUntil = F(self.clock + hold)
        self.turning = 1

    def step_head_turn(self):
        if self.turning:
            if self.clock >= self.turnUntil:
                if self.rf() < 0.40: self.pick_turn()
                else:
                    self.turning = 0; self.yawT = 0.0; self.pitchT = 0.0
                    self.nextTurn = F(self.clock + 0.8 + self.rf() * 1.6)
        elif self.clock >= self.nextTurn:
            self.pick_turn()

    def comet_point(self, phi):
        if self.pathType == 0:
            lx = self.pathA * math.sin(phi); ly = self.mir * 0.55 * self.pathA * math.sin(phi) * math.cos(phi) * 2.0
        else:
            r = self.pathA * math.sin(phi * 0.5); lx = r * math.cos(self.mir * phi); ly = r * math.sin(self.mir * phi)
        c = math.cos(self.psi); s = math.sin(self.psi)
        return lx * c - ly * s, lx * s + ly * c

    def step_behavior(self, dt):
        self.bt = F(self.bt + dt); self.stageT = F(self.stageT + dt); b = self.behavior
        if b == B_COMET:
            if self.stage == 0:
                if (self.stageT > 0.12 and self.sc.x < 0.12) or self.stageT > 0.45:
                    self.kStr = 1.0 / 420.0; self.maxStr = 0.85; self.pK = 700.0; self.pZ = 0.85; self.goto_stage(1)
            elif self.stage == 1:
                phi = TWO_PI * (self.stageT / 1.9)
                if phi > TWO_PI: phi = TWO_PI
                self.posTX, self.posTY = self.comet_point(phi)
                if self.stageT >= 1.9:
                    self.posTX = self.posTY = 0.0; self.pK = 520.0; self.pZ = 0.5; self.scaleT = self.restT; self.scK = 200.0; self.scZ = 0.42
                    self.set_expr(EX_SLIT, 0.30); self.sq.v -= 3.0; self.kStr = 1.0 / 900.0; self.maxStr = 0.28
                    self.goto_stage(2)
            else:
                if (self.stageT > 0.35 and self.arrived(0, 0, 2.0) and abs(self.sc.x - self.restT) < 0.03) or self.stageT > 1.8: self.end_behavior()
        elif b == B_SUSPECT:
            self.pose.gaze = True
            if self.bt > 0.25 and not self.didA: self.didA = True; self.yawT = -0.55; self.pitchT = 0.10; self.posTX = -14.0; self.gxT = -0.55
            if self.bt > 1.30 and not self.didB: self.didB = True; self.yawT = 0.38; self.pitchT = 0.10; self.posTX = 14.0; self.gxT = 0.50
            if self.bt > 2.35 and self.posTX != 0: self.posTX = 0.0; self.yawT = 0.0; self.pitchT = 0.0; self.gxT = 0.0; self.sqT = 0.0
            if self.bt > 3.1: self.end_behavior()
        elif b == B_SURPRISE:
            if self.bt > 1.6: self.end_behavior()
        elif b == B_SHRINKPOP:
            if self.bt > 0.5: self.scaleT = self.restT; self.scK = 220.0; self.scZ = 0.44
            if self.bt > 0.7 and ((abs(self.sc.x - self.restT) < 0.02 and abs(self.sc.v) < 0.05) or self.bt > 2.2): self.end_behavior()
        elif b == B_SWIRL:
            if self.stage == 0:
                if (self.stageT > 0.12 and self.sc.x < 0.14) or self.stageT > 0.4:
                    self.swirlOn = True; self.swirlA0 = self.rf() * TWO_PI; self.sr.x = 0.0; self.sr.v = 0.0; self.sr.target = SWIRL_R0
                    self.sr.k = 260.0; self.sr.z = 0.45; self.goto_stage(1)
            elif self.stage == 1:
                self.sr.k = 260.0; self.sr.z = 0.45
                if self.stageT > 0.3: self.sr.target = 0.0; self.goto_stage(2)
            elif self.stage == 2:
                self.sr.k = 30.0; self.sr.z = 1.0
                if self.sr.x < 4.0:
                    self.swirlOn = False; self.sc.x = DOT_RC / BALL_R; self.sc.v = 0.0; self.scaleT = self.restT; self.scK = 200.0; self.scZ = 0.4; self.goto_stage(3)
            else:
                if (self.stageT > 0.4 and abs(self.sc.x - self.restT) < 0.02 and abs(self.sc.v) < 0.05) or self.stageT > 2.0: self.end_behavior()
        elif b == B_ANGRY:
            self.posTX = 3.5 * math.sin(self.bt * 28.0) if (self.bt > 0.3 and self.bt < 1.3) else 0.0
            if self.bt > 2.3: self.end_behavior()
        elif b == B_CONFUSED:
            self.yawT = math.sin(self.bt * 5.5) * 0.38; self.pitchT = 0.06
            self.gxT = math.sin(self.bt * 5.5) * 0.45; self.gyT = 0.0; self.pose.gaze = True
            self.posTX = math.sin(self.bt * 5.5) * 5.0 if self.bt < 1.5 else 0.0
            if self.bt > 2.1: self.end_behavior()
        elif b == B_HAPPY:
            for i, ht in enumerate((0.15, 0.60, 1.00)):
                if not self.hopped[i] and self.bt > ht:
                    self.hopped[i] = True; self.py.v -= 170.0; self.px.v += 40.0 if i == 1 else -40.0; self.sq.v += 1.5; self.lastDirAng = HALF_PI
            if self.bt > 1.9: self.end_behavior()
        elif b == B_SAD:
            self.gxT = 0.0; self.gyT = 0.35; self.pose.gaze = True; self.pitchT = 0.42
            if self.bt > 1.6: self.scaleT = self.restT; self.posTY = 0.0; self.gyT = 0.0; self.pitchT = 0.0
            if self.bt > 2.3: self.end_behavior()
        elif b == B_LOOK:
            self.pose.gaze = True
            if self.bt < 2.4:
                self.gaze_wander(dt, 0.90, 0.45); self.posTX = self.yawT * 12.0; self.posTY = self.pitchT * 12.0
            else:
                self.posTX = self.posTY = 0.0; self.gxT = self.gyT = 0.0; self.yawT = self.pitchT = 0.0
            if self.bt > 3.0: self.end_behavior()

    def update_think(self, dt, wanted):
        dotS = DOT_RC / BALL_R
        self.thT = F(self.thT + dt)
        if self.th in (TH_DOTS, TH_MERGE): self.dotT = F(self.dotT + dt)
        th = self.th
        if th == TH_OFF:
            if wanted: self.th = TH_SHRINK; self.thT = 0.0
        elif th == TH_SHRINK:
            if not wanted: self.th = TH_OFF
            elif (self.thT > 0.1 and self.sc.x < dotS * 1.5) or self.thT > 0.45:
                self.th = TH_DOTS; self.thT = 0.0; self.dotT = 0.0; self.ds.x = 0.0; self.ds.v = 0.0
        elif th == TH_DOTS:
            if not wanted: self.th = TH_MERGE; self.thT = 0.0
        elif th == TH_MERGE:
            if wanted: self.th = TH_DOTS; self.thT = 0.0
            elif self.ds.x < 0.12 or self.thT > 0.35: self.th = TH_OFF; self.sc.x = dotS; self.sc.v = 0.4

    def derive_pose(self):
        p = self.pose
        for e in range(2):
            d = p.eye[e]
            d[0] = self.es[e * 6].x; d[1] = self.es[e * 6 + 1].x; d[2] = self.es[e * 6 + 2].x
            d[3] = clamp(self.es[e * 6 + 3].x, -1.3, 1.3); d[4] = self.es[e * 6 + 4].x; d[5] = self.es[e * 6 + 5].x
        p.jolt = self.jx
        nfv = clamp(self.nf.x, 0, 1.4); p.notif = nfv
        scl = self.sc.x * (1.0 - 0.05 * clamp(nfv, 0, 1))
        p.scale = clamp(scl, 0.04, 1.09)
        vx, vy = self.px.v, self.py.v; sp = math.sqrt(vx * vx + vy * vy)
        if sp > 40.0: self.lastDirAng = math.atan2(vy, vx)
        along = 1.0 + clamp(sp * self.kStr, 0, self.maxStr) + self.sq.x
        along = clamp(along, 0.7, 1.85 if p.scale < 0.15 else 1.34)
        rbase = (BALL_R + 2.4) * p.scale
        mx = along if along > 1 else 1.0 / along
        lim = (SAFE_R + 1.5) / rbase
        if mx > lim and lim > 1.0: along = lim if along > 1 else 1.0 / lim
        elif lim <= 1.0: along = 1.0
        p.stretch = along; p.stretchAng = self.lastDirAng
        ox = self.px.x; oy = self.py.x + self.bobW * 3.0 * math.sin(self.clock * 1.7)
        rmax = rbase * (along if along > 1 else 1.0 / along)
        dist = math.sqrt(ox * ox + oy * oy); allow = SAFE_R - rmax
        if allow < 0: allow = 0.0
        if dist > allow:
            k = allow / dist if dist > 1e-4 else 0.0; ox *= k; oy *= k
        p.ox = ox; p.oy = oy
        p.dotsOn = self.th in (TH_DOTS, TH_MERGE) or self.swirlOn
        p.dotMode = 1 if self.swirlOn else 0
        p.dotsT = self.dotT; p.dotSpread = self.ds.x
        p.swirlR = self.sr.x
        p.swirlA = self.swirlA0 + TWO_PI * 1.5 * (1.0 - clamp(self.sr.x / SWIRL_R0, 0, 1))
        p.gaze = p.gaze and self.behavior != B_NONE
        p.gx = self.gxT; p.gy = self.gyT
        if self.yw.x > YAW_MAX: self.yw.x = YAW_MAX; self.yw.v = 0.0 if self.yw.v > 0 else self.yw.v
        if self.yw.x < -YAW_MAX: self.yw.x = -YAW_MAX; self.yw.v = 0.0 if self.yw.v < 0 else self.yw.v
        if self.pt.x > PITCH_MAX: self.pt.x = PITCH_MAX; self.pt.v = 0.0 if self.pt.v > 0 else self.pt.v
        if self.pt.x < -PITCH_MAX: self.pt.x = -PITCH_MAX; self.pt.v = 0.0 if self.pt.v < 0 else self.pt.v
        p.yaw = self.yw.x; p.pitch = self.pt.x
        tr = []
        for i in range(self.trCount):
            if len(tr) >= TRAIL_N: break
            k = (self.trHead - i) & 7
            a = 1.0 - (self.clock - self.trt[k]) / 0.21
            if a <= 0.03: break
            tr.append((self.trx[k], self.try_[k], a))
        p.trail = tr
