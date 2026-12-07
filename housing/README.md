# Desk Buddy housing (Greycore Industries) - parametric OpenSCAD enclosure

Rounded-wedge "capsule" shell, 12 deg desk tilt, hex speaker grilles on both sides, docking-port button on top,
debossed GREYCORE wordmark on the back plate (toggle), horizontal seam line around the body.

Files
- `housing.scad`  - everything is a variable at the top (measure and change). Pick a part with `-D 'part="body"'` etc.
- `stl/`          - print-ready STLs, already in print orientation and bed-placed (z=0). `stl/_report.json` has the mesh checks.
- `png/`          - assembled 3/4, rear, exploded, two cut-aways, print layout (placeholder electronics in contrasting colours).
- `tools/`        - scripts that regenerate the STLs and renders (need openscad, trimesh, pyvista, xvfb).

Re-export one part:  `openscad -o body.stl -D 'part="body"' housing.scad`
Parts: body, front_bezel, back_plate, display_ring, deck_tray, button_plunger, button_cap, stand
Views: assembly, exploded, section_side, section_top
Toggles: wordmark_on, wordmark_text, grille_style ("hex"|"louver"), speaker_rect (false=round, true=70x30), use_stand, tilt_deg,
         use_inserts (heat-set inserts instead of self-tapping), print_orient, show_electronics, fit, wall.

## Size (defaults)
- Housing upright (no stand): 100.6 W x 70 H x 78 D at the floor (48 deep at the top), button cap sticks up 1.6 mm
- On the desk (12 deg tilt, with stand): about 100.6 W x 79.7 D x 88 H
- Big speakers (rect 70 mm) auto-grow the body height to ~84 mm. Top-of-file `Db` controls depth.

## Parts, print orientation, supports
| part | what | orientation (STL already like this) | size mm | support |
|---|---|---|---|---|
| body | shell, speaker pods, grilles, mic/button sleeves, screw bosses, tray ledges, ESP32 rails | front rim flat on the bed, opening up (rear slope on top) | 100.6 x 70 x 69 | none needed. Mild 48-50 deg underside at 2 rear screw bosses; two small bridges (switch pocket 12.6 mm, mic pocket 14.6 mm) and 2 mm hex tops. If the pockets sag, paint supports on those two only |
| front_bezel | face plate: window, display pocket + header-tab slot, 4 countersunk screws, accent ring | front face down | 100.6 x 70 x 5.7 | none |
| display_ring | 3-ear retaining ring with a 0.5 mm spigot that preloads the display | flat | 43.5 x 44.1 x 2.5 | none |
| back_plate | service plate: USB cut-out, wordmark, speaker pressure posts, tray pads, 4 counterbored screws | outside face down (posts lean 23 deg, fine) | 100.6 x 76.3 x 20.7 | none |
| deck_tray | carries the MAX98357A amp, slides into ledges from the rear | flat | 43.4 x 47.1 x 5.7 | none |
| button_plunger | flange + shaft, goes in from below | flange down | 11.2 x 11.2 x 6 | none |
| button_cap | press-fit cap, socket opens upward | cap face down | 12.6 x 12.6 x 2 | none |
| stand | wedge plinth that creates the 12 deg tilt, 4 screw counterbores, 4 foot dimples | desk face down | 100.6 x 72.3 x 20.1 | none (5 mm counterbore bridges only) |

Estimated plastic: ~208 cm3 solid; at 3 perimeters / 15% infill roughly 130-160 g. Stand can go 8-10% infill.
Suggested: PETG or ASA, 0.2 mm layers, 0.4 nozzle. Walls are 2.2 mm (5 lines). Print a fit-test first:
front_bezel + display_ring + button parts, then body.

Mesh checks (trimesh + admesh): all 8 STLs watertight, winding consistent, single shell, zero degenerate facets.
Interference check of the assembled parts + placeholder electronics: no real collisions (only intentional contact: 0.2 mm
display preload by the ring spigot, 0.01 mm sliding-ledge overlaps).

## Hardware / screws
- 4x M2.5x14 flat/countersunk: front bezel to body (heads visible at the face corners)
- 3x M2.5x6: display ring to bezel
- 4x M2.5x8: back plate (counterbored)
- 4x M2.5x12: stand to body floor (from underneath)
- optional 4x M2x6: amp board to tray; 1 mm foam ring (OD 6.4, ID ~3) for the mic; 4x 10 mm rubber feet in the stand dimples
- Speakers slide in from the rear along lips, face the side grilles; pressure posts on the back plate keep them in. Seal the grille rim with thin foam tape.
- Not sealed airtight: wire holes in the divider walls, the 4 stand screws and the plate seam leak a little. Foam tape / hot glue closes them.

Assembly order: speakers -> ESP32 (slides on rails, USB end at the back) -> tray with amp -> mic -> switch+plunger+cap -> display into bezel,
ring on -> wire everything -> bezel on body (4 screws) -> back plate. USB cable stays reachable through the back plate for reflashing.

## Measure these before printing (defaults are guesses from typical modules)
1. Display: PCB diameter (38.5 or ~39), glass active diameter (32.4), module thickness (4.0), header tab width/length, which edge the tab is on (design puts it at the bottom).
   v2 fitment (printed pocket was tight): `disp_pocket_extra_r` = 1.0, `disp_tab_extra_side` = 3.0, `disp_tab_extra_len` = 2.0 enlarge only the bezel pocket and the ring's tab notch. Window, accent groove, and ring OD are unchanged. Reprint `front_bezel` and `display_ring` only; see CHANGES.txt.
2. ESP32: real length/width, total height with pins and dupont plugs (13), where the USB port sits vertically (`usb_dz`), which way the pins face, and your cable's plug size including strain relief (12 x 7).
3. INMP441: board size (14 x 14 or 14 x 13) and exactly where the sound port is (`mic_dx/mic_dy`). Port side must face up against the gasket.
4. MAX98357A: board size, mounting-hole spacing (`amp_hole_dx/dy` = 15 x 15 is a guess; set `amp_holes=false` to use corner locators only), terminal block overhang.
5. Tactile switch: body 12 x 12, height to top of stem (7.3), leg length.
6. Speakers: outside diameter, depth (20), thickness of the front rim (3). The lips overlap the rim by 1.6 mm, so the speaker body behind the rim must be at least ~3.5 mm smaller than the rim. If yours has mounting ears, trim them or set `spk_d` to the ear span.
7. Screws: print a 6 mm test boss to tune `screw_d` / pilot size on your printer; `fit` (0.3) may need 0.2-0.4.
8. Not yet printed or acoustically tested. Electronics in the renders are placeholder blocks. The face drawn on the display in the renders is illustrative.
