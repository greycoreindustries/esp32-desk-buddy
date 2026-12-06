#!/usr/bin/env python3
"""Add vignette + small caption to raw renders -> final PNGs."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np, sys, os
base='/workspace/desk-buddy-housing/png'
caps={'hero':('DESK BUDDY HOUSING','assembled, 12\u00b0 desk tilt'),
      'back':('DESK BUDDY HOUSING','rear: wordmark, USB access, service plate'),
      'exploded':('DESK BUDDY HOUSING','exploded view'),
      'section_side':('DESK BUDDY HOUSING','section A-A (centre line)'),
      'section_top':('DESK BUDDY HOUSING','section B-B (speaker plane)'),
      'print_layout':('DESK BUDDY HOUSING','print orientation of every part')}
names={'hero':'assembled_34','back':'assembled_rear','exploded':'exploded','section_side':'cutaway_side','section_top':'cutaway_top','print_layout':'print_layout'}
f_b=ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',34)
f_r=ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',26)
for k,(t1,t2) in caps.items():
    im=Image.open(f'{base}/raw_{k}.png').convert('RGB'); W,H=im.size
    a=np.asarray(im).astype(np.float32)
    yy,xx=np.mgrid[0:H,0:W]; r=np.sqrt(((xx-W/2)/(W/2))**2+((yy-H/2)/(H/2))**2)
    v=1-0.38*np.clip(r-0.55,0,1)**1.6
    a=np.clip(a*v[...,None],0,255).astype(np.uint8)
    im=Image.fromarray(a); d=ImageDraw.Draw(im)
    d.text((70,H-120),'GREYCORE INDUSTRIES',font=f_b,fill=(235,238,242))
    d.text((70,H-76),f'{t1}  \u00b7  {t2}',font=f_r,fill=(150,158,168))
    d.rectangle([70,H-132,150,H-128],fill=(200,208,216))
    im.save(f'{base}/{names[k]}.png',optimize=True)
    print(names[k])
