#!/usr/bin/env python3
"""Diff the C++ face.cpp output (tools/test_face_host.cpp, host stubs) against render_previews.py."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import render_previews as R, anim_sim as A
from PIL import Image
def ppm(n):
    with open(f"/tmp/face_host_{n}.ppm", "rb") as f:
        f.readline(); return np.array(Image.frombytes("RGB", (240, 240), f.read()))
bad = 0; sheet = Image.new("RGB", (240 * 16, 240 * 2))
for n in range(16):
    p = A.Pose(); e = n if n < 5 else 0
    p.eye = [list(A.EXPR_EYES[e][0]), list(A.EXPR_EYES[e][1])]
    if n == 5: p.scale = .36; p.ox = 45; p.oy = -50; p.stretch = 1.25; p.stretchAng = -0.9
    if n == 6: p.dotsOn = True; p.dotSpread = 1; p.dotsT = 0.4
    if n == 7:
        p.scale = .9; p.ox = -6; p.oy = 4; p.stretch = 1.12; p.stretchAng = 1.57; p.eye = [list(A.EXPR_EYES[2][0]), list(A.EXPR_EYES[2][1])]
    if n == 8:
        p.scale = 0.075; p.ox = 60; p.oy = -70; p.stretch = 1.6; p.stretchAng = -0.8
        p.trail = [(60 - 9 * i, -70 + 6 * i, 1.0 - 0.2 * i) for i in range(5)]
    if n == 9: p.dotsOn = True; p.dotMode = 1; p.swirlR = 30; p.swirlA = 1.0
    if n == 10: p.scale = 1.0; p.notif = 1.0; p.eye = [list(A.EXPR_EYES[2][0]), list(A.EXPR_EYES[2][1])]
    if n == 11: p.pitch = -0.75
    if n == 12: p.pitch =  0.80
    if n == 13: p.yaw = -0.70
    if n == 14: p.yaw = -0.50; p.pitch = -0.48
    if n == 15: p.yaw = -0.50; p.pitch =  0.52
    f = dict(t=0.5, style=0, primary=0x2B91FF, accent=0xB3DEFF, eyeOpen=1, widen=0, lookX=0, lookY=0, compact=0, listen=0, level=0, think=0, sleep=0,
             mouth=0, mouthMode="idle", icon="none", banner=None, bannerAlpha=0, toast=None, textAlpha=0, pose=p)
    c = R.Canvas(); R.face_draw(c, f); py = np.array(c.final(bezel=False)).astype(int); cp = ppm(n).astype(int)
    d = np.abs(py - cp).max(axis=2); frac = (d > 48).mean(); mism = int((d > 48).sum())
    print(f"case {n}: pixels differing >48: {mism} ({frac*100:.2f}%), mean abs {np.abs(py-cp).mean():.2f}")
    if frac > 0.004: bad += 1
    sheet.paste(Image.fromarray(cp.astype(np.uint8)), (n * 240, 0)); sheet.paste(Image.fromarray(py.astype(np.uint8)), (n * 240, 240))
sheet.save("/tmp/face_host_compare.png"); print("FAIL" if bad else "firmware drawing matches the Python preview")
sys.exit(1 if bad else 0)
