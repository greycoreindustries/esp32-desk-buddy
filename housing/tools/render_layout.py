#!/usr/bin/env python3
"""Print-layout overview: every part in print orientation on a virtual bed (labels = part names)."""
import pyvista as pv, numpy as np, math
pv.OFF_SCREEN=True
S='/workspace/desk-buddy-housing/stl'
cols={'body':'#5a6069','front_bezel':'#33363c','back_plate':'#6a707a','stand':'#42464d','deck_tray':'#7b838c',
      'display_ring':'#aab2ba','button_cap':'#d4dae0','button_plunger':'#aab2ba'}
pos={'body':(-62,62),'front_bezel':(62,62),'back_plate':(-62,-62),'stand':(62,-62),
     'deck_tray':(-62,-140),'display_ring':(-8,-140),'button_cap':(30,-140),'button_plunger':(52,-140)}
p=pv.Plotter(off_screen=True,window_size=(2000,1500))
p.set_background('#0a0b0e',top='#14161b')
pts=[];lab=[]
for n,(x,y) in pos.items():
    m=pv.read(f'{S}/{n}.stl').compute_normals(split_vertices=True,feature_angle=32)
    m=m.translate((x,y,0),inplace=False)
    p.add_mesh(m,color=cols[n],smooth_shading=True,diffuse=0.9,ambient=0.28,specular=0.2,specular_power=20)
    b=m.bounds; pts.append((x,b[2]-7,0)); lab.append(n)
bed=pv.Plane(center=(0,-10,-0.1),direction=(0,0,1),i_size=300,j_size=330)
p.add_mesh(bed,color='#101216',diffuse=0.4,ambient=0.2,show_edges=False)
grid=pv.Plane(center=(0,-10,-0.05),direction=(0,0,1),i_size=300,j_size=330,i_resolution=12,j_resolution=13)
p.add_mesh(grid,style='wireframe',color='#23262c',line_width=1)
p.add_point_labels(np.array(pts),lab,font_size=22,text_color='#c8d0d8',shape=None,show_points=False,always_visible=True)
p.remove_all_lights()
for pos_,i,c in (((-200,-300,350),1.1,'#fff3e4'),((260,-80,200),0.7,'#bcd7ff'),((0,300,300),0.7,'white'),((0,0,500),0.5,'white')):
    l=pv.Light(position=pos_,focal_point=(0,-10,0),intensity=i,color=c); l.positional=False; p.add_light(l)
p.camera_position=[(0,-520,640),(0,-10,10),(0,1,0)]
p.camera.view_angle=24
p.screenshot('/workspace/desk-buddy-housing/png/raw_print_layout.png')
