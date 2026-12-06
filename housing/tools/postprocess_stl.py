#!/usr/bin/env python3
"""Bed-place raw print-orientation STLs (min z = 0, centred in XY), check manifoldness, estimate support need."""
import trimesh, numpy as np, glob, os, json
OUT='/workspace/desk-buddy-housing/stl'
os.makedirs(OUT, exist_ok=True)
rep={}
for f in sorted(glob.glob('/tmp/raw/*.stl')):
    n=os.path.basename(f)[:-4]
    m=trimesh.load(f)
    m.apply_translation([-(m.bounds[0][0]+m.bounds[1][0])/2, -(m.bounds[0][1]+m.bounds[1][1])/2, -m.bounds[0][2]])
    nm={'body':'body','front_bezel':'front_bezel','back_plate':'back_plate','display_ring':'display_ring','deck_tray':'deck_tray',
        'button_plunger':'button_plunger','button_cap':'button_cap','stand':'stand'}[n]
    m.export(f'{OUT}/{nm}.stl')
    # overhang estimate: faces pointing down more than 45 deg from vertical (normal.z < -0.7071), not on the bed
    nz=m.face_normals[:,2]; zmin=m.triangles[:,:,2].min(axis=1)
    over=(nz< -0.7072)&(zmin>0.25)
    area=m.area_faces[over].sum()
    # cluster overhang faces to report heights
    zs=m.triangles[over][:,:,2].mean(axis=1) if over.any() else np.array([])
    bb=m.bounds[1]-m.bounds[0]
    rep[nm]=dict(watertight=bool(m.is_watertight), winding=bool(m.is_winding_consistent), volume_cm3=round(m.volume/1000,1),
                 size=[round(float(x),1) for x in bb], overhang_mm2=round(float(area),1),
                 overhang_z=[round(float(zs.min()),1), round(float(zs.max()),1)] if len(zs) else None, faces=len(m.faces))
    print(nm, rep[nm])
json.dump(rep, open('/workspace/desk-buddy-housing/stl/_report.json','w'), indent=1)
