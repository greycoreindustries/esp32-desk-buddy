#!/usr/bin/env python3
"""Preview renderer for the Desk Buddy housing (PyVista/VTK, run under xvfb-run).
Usage: render.py <view> <out.png>   view = hero|back|exploded|section_side|section_top|print_layout
Reads group STLs exported by tools/export_groups.sh (design frame, one STL per part/electronics group)."""
import sys, os, numpy as np, pyvista as pv, math
pv.OFF_SCREEN = True
view, out = sys.argv[1], sys.argv[2]
TILT = 12.0; DB = 78.0; BASE_MIN = 4.0
src = {'section_side': '/tmp/g_side', 'section_top': '/tmp/g_top'}.get(view, '/tmp/g')

# name: (color, metallic, roughness, emissive)
MAT = {
 'body':   ('#4a4f57', 0.25, 0.55, False), 'bezel': ('#2a2d32', 0.30, 0.38, False),
 'plate':  ('#555a63', 0.25, 0.55, False), 'stand': ('#34373d', 0.20, 0.60, False),
 'tray':   ('#5b6168', 0.05, 0.70, False), 'ring':  ('#9aa3ad', 0.85, 0.35, False),
 'plunger':('#aab2ba', 0.6, 0.4, False), 'cap':   ('#c4cbd2', 0.6, 0.35, False),
 'e_disp': ('#0f2740', 0.2, 0.5, False), 'e_glass': ('#19d5ff', 0.0, 1.0, True),
 'e_tab':  ('#d4a72c', 0.6, 0.4, False), 'e_esp': ('#0c6650', 0.2, 0.5, False),
 'e_espmod':('#9aa1a9', 0.9, 0.3, False), 'e_amp': ('#6d2fa8', 0.2, 0.5, False),
 'e_ampterm':('#23a04a', 0.2, 0.5, False), 'e_mic': ('#c93a30', 0.2, 0.5, False),
 'e_sw':   ('#3a3a3a', 0.3, 0.5, False), 'e_spk': ('#6f7882', 0.7, 0.4, False),
 'e_spkmag':('#c47a1c', 0.3, 0.5, False),
}
ELEC_IN_SECTION = view in ('section_side','section_top','exploded') or True

EXPL = { # offsets (x,y,z) in design frame for the exploded view
 'bezel': (0,-46,0), 'ring': (0,-26,0), 'e_disp': (0,-14,0), 'e_glass': (0,-14,0), 'e_tab': (0,-14,0),
 'plate': (0,62,0), 'tray': (0,30,14), 'e_amp': (0,30,14), 'e_ampterm': (0,30,14),
 'e_esp': (0,34,-6), 'e_espmod': (0,34,-6),
 'stand': (0,0,-34), 'cap': (0,0,34), 'plunger': (0,0,18), 'e_sw': (0,0,-6), 'e_mic': (0,0,-12),
}
def load(n):
    f = f'{src}/{n}.stl'
    try:
        m = pv.read(f)
        if m.n_points == 0: return None
        m = m.compute_normals(split_vertices=True, feature_angle=32, auto_orient_normals=False, consistent_normals=False)
        return m
    except Exception:
        return None

def tilt_xf(m, tilt=TILT):
    if tilt == 0.0: return m
    # rotate([-tilt,0,0]) then lift so the desk plane is z=0 (matches housing.scad placed())
    a = math.radians(-tilt)
    R = np.array([[1,0,0,0],[0,math.cos(a),-math.sin(a),0],[0,math.sin(a),math.cos(a),0],[0,0,0,1]])
    T = np.eye(4); T[2,3] = DB*math.sin(math.radians(tilt)) + BASE_MIN*math.cos(math.radians(tilt))
    return m.transform(T@R, inplace=False)

def make_face():
    from PIL import Image, ImageDraw
    S = 512; im = Image.new('RGB', (S, S), (4, 6, 10)); d = ImageDraw.Draw(im)
    # GC9A01-style round screen: black field, bright blue 'buddy' ball, two slanted pill eyes (illustrative)
    d.ellipse([S*0.12, S*0.12, S*0.88, S*0.88], fill=(43, 145, 255))
    import math
    def pill(cx, cy, w, h, ang):
        pm = Image.new('L', (S, S), 0); pd = ImageDraw.Draw(pm)
        pd.rounded_rectangle([cx-w/2, cy-h/2, cx+w/2, cy+h/2], radius=w/2, fill=255)
        pm = pm.rotate(ang, center=(cx, cy), resample=Image.BICUBIC)
        im.paste((6, 10, 18), mask=pm)
    pill(S*0.55, S*0.36, S*0.075, S*0.20, 28)
    pill(S*0.71, S*0.40, S*0.075, S*0.20, 28)
    return pv.Texture(np.array(im))
FACE = make_face()
p = pv.Plotter(off_screen=True, window_size=(2000, 1500))
p.set_background('#0a0b0e', top='#14161b')
names = list(MAT.keys())
ex = view == 'exploded'
for n in names:
    m = load(n)
    if m is None: continue
    if ex and n in ('e_spk','e_spkmag'):
        parts = m.split_bodies()
        for b in parts:
            sx = 1 if b.center[0] > 0 else -1
            bb = b.translate((sx*52, 0, 0), inplace=False)
            bb = tilt_xf(bb, TILT)
            col, met, rou, emi = MAT[n]
            p.add_mesh(bb, color=col, smooth_shading=True, diffuse=0.7, ambient=0.1, specular=0.15+0.6*met, specular_power=12+60*(1-rou))
        continue
    if ex and n in EXPL:
        m = m.translate(EXPL[n], inplace=False)
    m = tilt_xf(m, TILT if view != 'section_top' else 0.0)
    col, met, rou, emi = MAT[n]
    if emi:
        gm = load('e_glass') if False else m
        pts = np.asarray(m.points)
        # planar UV in the design frame (x,z) of the untilted glass: undo explode/tilt by using the original mesh
        om = load(n)
        if ex: om = om.translate(EXPL[n], inplace=False)
        cx, cz = 0.0, float(om.bounds[4] + om.bounds[5]) / 2.0
        op = np.asarray(om.points)
        uv = np.c_[(op[:,0]-cx)/32.4 + 0.5, (op[:,2]-cz)/32.4 + 0.5]
        m.active_texture_coordinates = uv
        p.add_mesh(m, texture=FACE, ambient=1.0, diffuse=0.0, specular=0.0, smooth_shading=False)
    else:
        el = n.startswith('e_')
        p.add_mesh(m, color=col, smooth_shading=True, diffuse=0.7 if el else 0.9, ambient=0.10 if el else 0.28,
                   specular=0.12 + 0.35*met, specular_power=12 + 60*(1-rou))

# desk surface (soft dark disc)
disc = pv.Disc(center=(0, 40, -0.05), inner=0, outer=900, normal=(0,0,1), c_res=160, r_res=1)
p.add_mesh(disc, color='#090a0c', diffuse=0.35, ambient=0.05, specular=0.08, smooth_shading=False)

p.remove_all_lights()
if view == 'section_top':
    for m_ in list(p.renderer.actors.values()):
        try: m_.prop.ambient = min(m_.prop.ambient, 0.2)
        except Exception: pass
def L(pos, i, col='white'):
    l = pv.Light(position=pos, focal_point=(0,35,35), intensity=i, color=col); l.positional=False; p.add_light(l)
L((-220,-260,300), 1.15 if view != 'section_top' else 0.9, '#fff3e4')   # key (front-left, warm)
L((260,-120,160), 0.8 if view != 'section_top' else 0.55, '#bcd7ff')    # fill (right, cool)
L((0,320,260), 0.9 if view != 'section_top' else 0.5, '#ffffff')       # rim from behind
L((0,-300,40), 0.45, '#ffffff')
L((0,0,500), 0.4 if view != 'section_top' else 0.7, '#ffffff')

cams = {
 'hero':         [(120,-250,170), (0,38,38), (0,0,1)],
 'back':         [(-150,300,190), (0,38,38), (0,0,1)],
 'exploded':     [(380,-330,230), (0,40,28), (0,0,1)],
 'section_side': [(330,35,60), (0,38,38), (0,0,1)],
 'section_top':  [(0,35,420), (0,38,0), (0,1,0)],
}
# long-lens look: back the camera off by K and narrow the field of view to keep the framing
K = 1.7
pos, foc, up = cams[view]
pos = tuple(np.array(foc) + (np.array(pos) - np.array(foc)) * K)
p.camera_position = [pos, foc, up]
Z = {'hero':1.2,'back':1.2,'exploded':1.12,'section_side':1.3,'section_top':1.4}[view]
p.camera.view_angle = 2*math.degrees(math.atan(math.tan(math.radians(13))/(K*Z)))
try:
    p.enable_anti_aliasing('ssaa')
except Exception: pass
p.screenshot(out)
print('wrote', out)
