#!/usr/bin/env python3
"""Compile src/anim.h with a PC C++ compiler and compare its poses with anim_sim.py.
   python3 tools/check_anim_parity.py   (needs g++/clang++ or `pip install ziglang`)"""
import os, subprocess, sys, shutil, math
sys.path.insert(0, os.path.dirname(__file__))
import anim_sim as A
here = os.path.dirname(os.path.abspath(__file__))
cxx = shutil.which("g++") or shutil.which("clang++")
cmd = [cxx] if cxx else [sys.executable, "-m", "ziglang", "c++"]
subprocess.check_call(cmd + ["-O1", "-std=c++11", os.path.join(here, "parity_dump.cpp"), "-o", "/tmp/parity_dump"])
rows = [list(map(float, l.split())) for l in subprocess.check_output(["/tmp/parity_dump"], text=True).splitlines()]
an = A.Anim(); an.begin(777); dt = A.F(0.0337); t = 0.0; worst = 0.0; worst_at = None
for i, r in enumerate(rows):
    t = A.F(t + dt)
    ph = 0 if t < 60 else 1 if t < 66 else 3 if t < 71 else 0 if t < 100 else 2 if t < 103 else 0
    if i == 1958: an.on_reply()
    idle = ph == 0; an.update(dt, idle, ph == 1, idle, not idle); p = an.pose
    mine = [p.ox, p.oy, p.scale * 100, p.stretch * 100, p.stretchAng * 10, p.eye[0][0] * 100, p.eye[0][3] * 100, p.eye[1][2] * 100, p.jolt * 10, 1 if p.dotsOn else 0, p.gx * 100, p.dotSpread * 100, p.notif * 100, len(p.trail), p.swirlR, p.swirlA, p.yaw * 100, p.pitch * 100]
    ref = [r[1], r[2], r[3] * 100, r[4] * 100, r[5] * 10, r[6] * 100, r[7] * 100, r[8] * 100, r[9] * 10, r[10], r[11] * 100, r[12] * 100, r[13] * 100, r[14], r[15], r[16], r[17] * 100, r[18] * 100]
    mine[4] = math.sin(2 * p.stretchAng) * 10; ref[4] = math.sin(2 * r[5]) * 10   # ellipse angle is only defined modulo pi
    d = max(abs(a - b) for a, b in zip(mine, ref))
    if d > worst: worst, worst_at = d, (round(t, 2), mine, ref)
print("frames", len(rows), "max diff (px / 0.01 units):", round(worst, 3))
if worst > 1.5: print("DIVERGES at", worst_at); sys.exit(1)
print("parity OK")
