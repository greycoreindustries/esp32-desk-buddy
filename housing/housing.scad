// =====================================================================
//  DESK BUDDY HOUSING  -  "Greycore Industries" ESP32 desk buddy
//  Fully parametric OpenSCAD enclosure.  Grok / SpaceX styling:
//  tapered rounded-wedge capsule, crisp chamfers, horizontal seam line,
//  hex (or louvre) speaker grilles, optional debossed wordmark.
//
//  Tested with OpenSCAD 2021.01 (CGAL).  Newer builds work too and are
//  MUCH faster:  openscad --backend=manifold ...
//
//  HOW TO USE
//   * Edit the variables in the "MEASURE & CHANGE" block, then render
//     ONE part at a time by setting `part` (or  -D 'part="body"'):
//        part = "assembly"  | "exploded" | "section_side" | "section_top"
//               "body" | "front_bezel" | "back_plate" | "display_ring"
//               "deck_tray" | "button_plunger" | "button_cap" | "stand"
//     Printable parts are exported in their recommended print
//     orientation when `print_orient = true` (default).
//   * Coordinate system (design / "upright" frame):
//        X = left/right, Y = depth (front face at Y=0, back at +Y), Z = up
// =====================================================================

/* [Master switches] */
part            = "assembly";
print_orient    = true;     // true: printable parts are laid out in print orientation
show_electronics= true;     // placeholder blocks in assembly / section views
tilt_deg        = 12;       // face tilts back this much on the desk (10-15 looks right)
use_stand       = true;     // wedge plinth that creates the tilt (set false = flat base)
wordmark_on     = true;     // debossed wordmark on the back plate
wordmark_text   = "GREYCORE";
grille_style    = "hex";    // "hex" or "louver"
speaker_rect    = false;    // false = round speakers, true = rectangular (e.g. 70x30)

/* [General tolerances] */
fit   = 0.3;   // mm clearance added around every press/slide fit. 0.2 tight .. 0.4 loose
wall  = 2.2;   // shell wall thickness (2.0 - 2.4)

/* [Screws]  M2.5 by default (M2 also fine: set screw_d=2) */
screw_d       = 2.5;    // nominal screw diameter
use_inserts   = false;  // true = holes sized for heat-set inserts
insert_hole_d = 3.6;    // hole diameter for M2.5 heat-set insert (check your inserts!)
// derived
pilot_d = use_inserts ? insert_hole_d : screw_d*0.84;   // self-tapping pilot (2.1 for M2.5)
clear_d = screw_d + 0.4;                                // clearance hole
head_d  = screw_d*2.1;                                  // counterbore / countersink for head
boss_od = max(6.4, pilot_d + 3.6);                      // outer diameter of screw bosses

/* [GC9A01 1.28in round display] */
disp_pcb_d    = 38.5;  // round PCB diameter (some modules ~39). MEASURE
disp_active_d = 32.4;  // visible glass active-area diameter. MEASURE
disp_t        = 4.0;   // module thickness incl. glass, PCB, components. MEASURE
disp_tab_w    = 17.0;  // width of the 7-pin header tab / flex. MEASURE
disp_tab_len  = 5.0;   // how far the tab sticks out beyond the round edge. MEASURE
lip_t         = 1.4;   // bezel lip thickness in front of the glass
win_extra     = 0.8;   // window is active area + this (visible-area margin)
ring_t        = 2.0;   // thickness of the display retaining ring
// v2 printed fitment: pocket was tight. These extras enlarge only the
// pocket cuts (window, accent groove, and retaining-ring OD stay put).
disp_pocket_extra_r    = 1.0;  // added to the circular pocket radius
disp_tab_extra_side    = 3.0;  // added to each side of the header-tab pocket
disp_tab_extra_len     = 2.0;  // added to the tab pocket at the bottom (away from the circle)

/* [ESP32 DevKit (30-pin)] */
esp_l = 55;   // length (USB end to antenna end) incl. pins. MEASURE
esp_w = 28;   // width. MEASURE
esp_h = 13;   // total height with pins and dupont plugs. MEASURE
usb_dz    = 6.5;   // height of USB port centre above underside of the stack. MEASURE
plug_w    = 12;    // USB cable plug width  (micro-USB / USB-C moulded plug)
plug_h    = 7;     // USB cable plug height
usb_margin= 1.0;   // extra opening around the plug

/* [INMP441 mic] */
mic_w     = 14;    // board width (14 x 14, or ~14 x 13)
mic_l     = 14;    // board length
mic_pcb_t = 1.6;
mic_port_d= 2.6;   // pinhole diameter through the shell (2-3 mm)
mic_gasket_od = 6.4;  // foam gasket ring OD (recess in underside of top wall)
mic_gasket_t  = 0.8;  // recess depth
mic_dx = 0; mic_dy = 0;   // offset of the port from the board centre (mm) if needed
mic_x  = -11;      // mic position on the top (x)

/* [MAX98357A amp board] */
amp_w = 18; amp_l = 18; amp_t = 3;   // board outline + thickness (terminal block sticks out extra)
amp_term = 8;                         // terminal block overhang (towards the back)
amp_hole_dx = 15; amp_hole_dy = 15;   // mounting-hole spacing. MEASURE (set amp_holes=false for pocket only)
amp_holes   = true;
amp_post_h  = 3.5;                    // stand-off height (clears solder joints)

/* [Button: 12x12 tactile with stem + cap] */
btn_sw    = 12;     // switch body square
btn_sw_h  = 7.3;    // height of switch incl. stem
btn_cap_d = 12.6;   // visible cap diameter
btn_x     = 11;     // button position on top (x)
btn_shaft_d = 5.0;  // plunger shaft diameter
btn_travel  = 0.8;  // cap gap above the well floor (travel)
well_depth  = 1.2;  // recess ("docking port") depth in the top surface

/* [Speakers - two, one per side] */
spk_d        = 40;    // round speaker outside (frame) diameter. MEASURE
spk_depth    = 20;    // total depth, face to magnet. MEASURE
spk_rim_t    = 3;     // thickness of the front frame rim (what the clip lips hold). MEASURE
spk_rect_len = 70;    // rectangular option: long side (placed vertically)
spk_rect_w   = 30;    // rectangular option: short side
lip_over     = 1.6;   // how far the retaining lips overlap the speaker rim
lip_w        = 1.6;   // lip thickness

/* [Grille] */
hex_a     = 3.4;      // hex hole size across flats
hex_wall  = 1.3;      // web between hex holes
louver_h  = 2.4;      // louver slot height
louver_p  = 5.0;      // louver pitch
grille_scale = 0.80;  // grille diameter as fraction of the speaker diameter

/* [Body shape] */
bay_in    = 44;       // inner width of the central electronics bay
H_min     = 70;       // minimum body height (auto-grows for big speakers)
Db        = 78;       // depth at the floor (outer, rear face)
rear_slope_deg = 23;  // back slopes forward as it rises (wedge). 0 = straight
c1        = 3.0;      // front chamfer
c2        = 2.4;      // rear chamfer
Rc_max    = 16;       // front-view corner radius
plate_t   = 3.0;      // back plate thickness
seam_z    = 11;       // height of the horizontal seam line
seam_w    = 0.6;      // seam groove width/depth

/* [Stand] */
base_min  = 4.0;      // minimum plinth thickness at its thin end

// ------------------------------------------------------------------
//                       DERIVED  (don't edit)
// ------------------------------------------------------------------
$fn = 40;
eps = 0.01;
spk_z = speaker_rect ? spk_rect_len : spk_d;      // speaker extent in Z
spk_y = speaker_rect ? spk_rect_w   : spk_d;      // speaker extent in Y
pod_in = spk_depth + fit + lip_w + 2.0;           // inner width of each speaker pod
W  = bay_in + 2*(pod_in + 2*wall);
H  = max(H_min, spk_z + 2*(wall + lip_over + 3));
Rc = min(Rc_max, (H - spk_z)/2 + (speaker_rect ? 0 : 1));   // keeps the flat inner wall at least as tall as the speaker
bt = lip_t + disp_t + fit;                        // front bezel thickness
zc = H/2 + 6;                                     // display centre height
th = rear_slope_deg; k = tan(th); cth = cos(th); sth = sin(th);
ysh_plate = plate_t / cth;
function Pout(z) = Db - k*z;                      // rear (outer) plane y at height z
function Pb(z)   = Db - ysh_plate - k*z;          // body/plate joint plane
wire_zone = 12;                                   // free space behind the display for header + wires
yd0       = bt + wire_zone;                       // front of deck tray
esp_z0    = wall + 1.5;                           // ESP32 underside height (sits on rails)
esp_top   = esp_z0 + esp_h;
deck_bot  = esp_top + 0.8;
deck_t    = 2.2;
deck_top  = deck_bot + deck_t;
esp_y1    = Pb(esp_top) - 1.0;                    // USB end of ESP32
esp_y0    = esp_y1 - esp_l;
z_top_in  = H - wall;                             // underside of top wall
y_mb      = (yd0 + Pb(z_top_in))/2;               // mic/button y on top
spk_zc    = H/2;
spk_y0    = bt + 0.5;                             // front edge of speaker (against bezel)
spk_yc    = spk_y0 + spk_y/2;
x_in      = W/2 - wall;                           // inner face of outer side wall
bx        = bay_in/2 - 2.4;                       // screw boss x
zbot_b    = wall + 2.4;  ztop_b = H - wall - 2.4; // screw boss heights
ring_ang  = [50, 90, 130];                        // ring screw ears (deg, 270 = tab side)
ring_r    = 23;
tray_w    = bay_in - 2*fit;
usb_cz    = esp_z0 + usb_dz;
cap_h     = 2.0;
well_d    = btn_cap_d + 2.4;
zfl_top   = z_top_in - 1.5;                       // plunger flange top (underside of sleeve slab)
fl_t      = 1.5; fl_d = btn_sw - 0.8;
well_floor= H - well_depth;
cap_sock  = 1.2;
cap_bot   = well_floor + btn_travel;
shaft_top = cap_bot + cap_sock;
plinth_tan= tan(tilt_deg);
btn_zl    = zfl_top - fl_t - 0.3 - btn_sw_h - 0.2;     // pocket floor (top of the lips) under the switch

echo(str("OUTER W x H x Db = ", W, " x ", H, " x ", Db, "  (top depth ", Pout(H), ")"));
echo(str("bezel thickness bt=", bt, "  display centre z=", zc, "  ESP32 y=", esp_y0, "..", esp_y1, "  USB centre z=", usb_cz,
         "  tray y=", yd0, "..", tray_y1(), "  mic/button y=", y_mb, "  speaker centre (y,z)=", spk_yc, ",", spk_zc));
echo(str("display pocket d=", disp_pcb_d + 2*fit + 2*disp_pocket_extra_r,
         " r=", (disp_pcb_d + 2*fit)/2 + disp_pocket_extra_r,
         "  tab pocket w=", disp_tab_w + 2*fit + 2*disp_tab_extra_side,
         "  tab below centre=", disp_pcb_d/2 + disp_tab_len + fit + disp_tab_extra_len));
assert(esp_y0 > bt + 1.5, "Db too small: ESP32 would hit the display zone. Increase Db.");

// ------------------------------------------------------------------
//                       HELPERS
// ------------------------------------------------------------------
module sil(w, h, r, z0=0) {           // rounded rectangle in (x,z), bottom at z0
  translate([0, z0 + h/2]) hull() for (sx=[-1,1], sy=[-1,1])
    translate([sx*(w/2-r), sy*(h/2-r)]) circle(r=r, $fn=48);
}
module slab_y(y, w, h, r, z0=0) {
  translate([0, y, 0]) rotate([90,0,0]) linear_extrude(eps) sil(w,h,r,z0);
}
module slab_plane(ysh, w, h, r, z0=0) {  // slab lying on the sloped rear plane (shifted ysh forward)
  multmatrix([[1,0,0,0],[0,1,-k,Db-ysh],[0,0,1,0],[0,0,0,1]])
    rotate([90,0,0]) linear_extrude(eps) sil(w,h,r,z0);
}
module yext(y0, y1) {                 // extrude a 2D (x,z) shape along Y from y0 to y1
  translate([0, y1, 0]) rotate([90,0,0]) linear_extrude(y1-y0) children();
}
module ycyl(x, z, y0, y1, d, fn=32) {
  translate([x, y0, z]) rotate([-90,0,0]) cylinder(d=d, h=y1-y0, $fn=fn);
}
module zcyl(x, y, z0, z1, d, fn=32) {
  translate([x, y, z0]) cylinder(d=d, h=z1-z0, $fn=fn);
}
module tear2d(d) {                    // teardrop: point towards +Y (print-up) for horizontal holes
  r = d/2;
  union() { circle(r=r, $fn=28);
    polygon([[-r*0.7071, r*0.7071],[r*0.7071, r*0.7071],[0, r*1.4142]]); }
}
module zhole_tear(x, y, z0, z1, d) {  // vertical (Z) hole, teardrop for printing front-down
  translate([x, y, z0]) linear_extrude(z1-z0) tear2d(d);
}
module region_front(yy)  { translate([-300, -500, -100]) cube([600, 500+yy, 600]); }
module region_between(ya, ysh) intersection() {
  translate([-300, ya, -100]) cube([600, 600, 600]);
  multmatrix([[1,0,0,0],[0,1,-k,Db-ysh],[0,0,1,0],[0,0,0,1]]) translate([-300,-600,-100]) cube([600,600,600]);
}
module region_behind(ysh)
  multmatrix([[1,0,0,0],[0,1,-k,Db-ysh],[0,0,1,0],[0,0,0,1]]) translate([-300,0,-100]) cube([600,600,600]);

// at a point on the sloped rear plane; local +Z points INTO the body along -normal
module at_plane(x, z0, ysh=0) {
  translate([x, Db - ysh - k*z0, z0]) rotate([90+th, 0, 0]) children();
}

// ------------------------------------------------------------------
//                       OUTER SHELL (convex)
// ------------------------------------------------------------------
module outer(inset=0) {
  hull() {
    slab_y(inset, W-2*c1-2*inset, H-2*c1-2*inset, max(Rc-c1-inset,0.5), c1+inset);
    slab_y(c1+inset, W-2*inset, H-2*inset, Rc-inset, inset);
    slab_plane(c2/cth + inset/cth, W-2*inset, H-2*inset, Rc-inset, inset);
    slab_plane(inset/cth, W-2*c2-2*inset, H-2*c2-2*inset, max(Rc-c2-inset,0.5), c2+inset);
  }
}
module env_body() intersection() { outer(); region_between(bt, ysh_plate); }

module cavity() hull() {
  slab_y(bt-0.5, W-2*wall, H-2*wall, Rc-wall, wall);
  slab_plane(ysh_plate-4, W-2*wall, H-2*wall, Rc-wall, wall);
}
module seam_cut() intersection() {
  translate([-300, -50, seam_z]) cube([600, 400, seam_w]);
  difference() { outer(-0.2); outer(seam_w); }
}

// ------------------------------------------------------------------
//                       SCREW BOSSES
// ------------------------------------------------------------------
// Boss with a 45-degree "foot" fused to the walls so it prints without supports
module boss_front(x, z, len=10) {      // grows straight off the print bed: no foot needed
  ycyl(x, z, bt-0.2, bt+len, boss_od, 28);
}
module boss_rear(x, z0, len=13) {   // axis along the plane normal; 45-deg foot fused to the walls
  sx = sign(x); sz = (z0 < H/2) ? 1 : -1;
  cx = sx*bay_in/2 + sx*0.5; cz = ((z0 < H/2) ? wall : H - wall) - sz*0.5;
  at_plane(x, z0, ysh_plate) translate([0,0,-3]) cylinder(d=boss_od, h=len+3, $fn=28);
  endy = Db - ysh_plate - k*z0 - len*cth;
  hull() {
    translate([cx, endy - 7.5, cz]) cube([1,1,1], center=true);
    at_plane(x, z0, ysh_plate) translate([0,0,len]) cylinder(d=boss_od, h=0.01, $fn=28);
  }
}

// ------------------------------------------------------------------
//                       BODY
// ------------------------------------------------------------------
module sleeve_wedge(x0, x1, y1, ydep, zlow) {
  // hanging block from the top wall with a 45 deg front ramp. profile zlow..z_top_in
  hull() {
    translate([x0, y1, z_top_in-0.2]) cube([x1-x0, 0.2, 0.4]);
    translate([x0, y1+ydep, zlow]) cube([x1-x0, 300, z_top_in+0.4-zlow]);
  }
}
module internals() {
  // ---- divider walls (speaker chambers) -------------------------
  for (s=[-1,1]) translate([s*(bay_in/2 + wall/2) - wall/2, bt, 0]) cube([wall, 300, H]);
  // ---- deck-tray ledges (lower: carry tray, upper: pin it down) ---
  for (s=[-1,1]) {
    yext(bt, 300) translate([s*(bay_in/2) - (s>0? 2.6:0), 0]) translate([0, deck_bot-1.6]) square([2.6, 1.6+0.01]);
    yext(bt, 300) translate([s*(bay_in/2) - (s>0? 2.6:0), 0]) translate([0, deck_top+0.4]) square([2.6, 1.6]);
    // tray front stop (45-deg ramp in front, vertical face behind)
    translate([s*(bay_in/2) - (s>0? 2.6:0), 0, 0]) rotate([90,0,90]) linear_extrude(2.6)
      polygon([[yd0-3.2, deck_bot],[yd0, deck_bot],[yd0, deck_bot+3.2]]);
  }
  // ---- ESP32 side rails + front stops -----------------------------
  for (s=[-1,1]) {
    xr = s*(esp_w/2 + fit);
    yext(bt, 300) translate([s>0 ? xr : xr-1.8, wall-0.3]) square([1.8, esp_z0 + 4 - wall + 0.3]);
    // front stop wedge (45-deg slope, vertical rear face)
    translate([s>0 ? xr-6 : xr, 0, 0]) rotate([90,0,90]) linear_extrude(6)
      polygon([[esp_y0-5.8, wall-0.3],[esp_y0-0.5, wall-0.3],[esp_y0-0.5, esp_z0+3.2]]);
  }
  // ---- speaker retaining lips (both pods) --------------------------
  for (s=[-1,1]) {
    xl = s*x_in - s*(spk_rim_t + fit + lip_w) ;   // x of the lip's inner face (towards bay)
    x0 = (s>0) ? xl : xl;   // placeholder
    xa = s*(x_in - spk_rim_t - fit);
    xb = s*(x_in - spk_rim_t - fit - lip_w);
    // top fin: from roof down to overlap the rim
    yext(bt, 300) translate([min(xa,xb), spk_zc + spk_z/2 - lip_over]) square([lip_w, (H-wall+0.5) - (spk_zc + spk_z/2 - lip_over)]);
    // bottom fin
    yext(bt, 300) translate([min(xa,xb), wall-0.5]) square([lip_w, (spk_zc - spk_z/2 + lip_over) - (wall-0.5)]);
  }
  // ---- mic sleeve: C-channel, open at the rear -----------------------
  { mw = mic_w + 2*fit; ml = mic_l + 2*fit;
    mex = 1.6; mzl = z_top_in - 0.2 - mic_pcb_t - 0.3 - 1.4;  // bottom of lips
    sleeve_wedge(mic_x - mw/2 - mex, mic_x + mw/2 + mex, y_mb - ml/2 - 1.6, 4, mzl); }
  // ---- button sleeve --------------------------------------------------
  { bw = btn_sw + 2*fit; bex = 1.6;
    sleeve_wedge(btn_x - bw/2 - bex, btn_x + bw/2 + bex, y_mb - bw/2 - 1.6, z_top_in - (btn_zl-1.6) + 0.4, btn_zl - 1.6); }
  // ---- screw bosses ------------------------------------------------------
  for (sx=[-1,1], zz=[zbot_b, ztop_b]) { boss_front(sx*bx, zz, 10); boss_rear(sx*bx, zz, 13); }
  // ---- diamond posts for the stand screws (floor, in the pods) --------
  for (p = stand_posts()) hull() {
    translate([p[0], p[1], wall-0.3]) rotate(0) cylinder(d=7, h=0.1, $fn=4);
    translate([p[0], p[1], wall+7.5]) cylinder(d=7, h=0.1, $fn=4);
  }
}
function stand_posts() = [ for (sx=[-1,1], yy=[bt+14, Pb(8)-8]) [sx*(bay_in/2 + wall + pod_in/2), yy] ];

module grille2d() {
  gd = spk_z*grille_scale;
  gu = (speaker_rect ? spk_y : spk_d)*grille_scale;
  translate([spk_yc, spk_zc]) {
    if (grille_style == "hex") {
      s = hex_a + hex_wall; rc = hex_a/sqrt(3);
      for (i=[-14:14], j=[-14:14]) {
        p = [s*(i + j/2), s*j*sqrt(3)/2];
        ok = speaker_rect ? (abs(p[0]) < gu/2 - rc && abs(p[1]) < gd/2 - rc) : (norm(p) < gd/2 - rc);
        if (ok) translate(p) rotate(90) circle(r=rc, $fn=6);
      }
    } else {
      n = floor((gd - louver_h)/louver_p);
      for (i=[-n/2 : 1 : n/2]) {
        v = i*louver_p;
        len = speaker_rect ? gu : 2*sqrt(max(pow(gd/2,2) - pow(abs(v)+louver_h/2,2), 0)) ;
        if (len > 4) translate([0, v]) square([len, louver_h], center=true);
      }
    }
  }
}
module body_cuts() {
  // grilles through both outer side walls
  translate([x_in - 0.6, 0, 0]) rotate([90,0,90]) linear_extrude(wall + 1.2) grille2d();
  translate([-x_in - wall - 0.6, 0, 0]) rotate([90,0,90]) linear_extrude(wall + 1.2) grille2d();
  // speaker wire pass-through in the divider walls (teardrop)
  for (s=[-1,1]) translate([s*(bay_in/2 + wall/2), spk_yc, spk_zc + spk_z/2 - 8])
    rotate([0,90,0]) linear_extrude(wall+2, center=true) tear2d(7);
  // mic pinhole + gasket recess + outside chamfer
  mxp = mic_x + mic_dx; myp = y_mb + mic_dy;
  zhole_tear(mxp, myp, z_top_in-1, H+1, mic_port_d);
  translate([mxp, myp, z_top_in-0.01]) cylinder(d=mic_gasket_od, h=mic_gasket_t+0.01);
  translate([mxp, myp, H-0.5]) cylinder(d1=mic_port_d, d2=mic_port_d+1.6, h=0.51);
  // mic board slot (channel) + clearance for components (open to the rear)
  { mw = mic_w + 2*fit; ml = mic_l + 2*fit;
    mzl2 = z_top_in - 0.2 - mic_pcb_t - 0.3 - 1.4;
    translate([mic_x - mw/2, y_mb - ml/2, z_top_in - 0.2 - mic_pcb_t - 0.3 - 0.01])
      cube([mw, 200, mic_pcb_t + 0.3 + 0.2 + 0.01]);
    translate([mic_x - (mw-2*1.8)/2, y_mb - ml/2, mzl2 - 1])
      cube([mw - 2*1.8, 200, 3]); }
  // button: shaft hole, flange cavity, switch pocket, docking-port well
  { bw = btn_sw + 2*fit; zl = btn_zl;
    zhole_tear(btn_x, y_mb, zfl_top-0.5, H-well_depth+0.5, btn_shaft_d + 0.5);
    translate([btn_x - bw/2, y_mb - bw/2, zl]) cube([bw, 200, zfl_top - zl]);   // pocket (open to rear)
    translate([btn_x - (bw-2*1.7)/2, y_mb - bw/2, zl-3]) cube([bw-2*1.7, 200, 3.5]);  // leg slot between the lips
    translate([btn_x, y_mb, H - well_depth]) {
      cylinder(d=well_d, h=well_depth+1);
      translate([0,0,well_depth-0.2]) cylinder(d1=well_d, d2=well_d+1.6, h=0.21+0.0);
    }
    // concentric "docking ring" accent groove around the well
    translate([btn_x, y_mb, H-0.5]) difference() { cylinder(d=well_d+5.2, h=0.6); translate([0,0,-1]) cylinder(d=well_d+4.0, h=3); }
  }
  // pilot holes of bosses
  for (sx=[-1,1], zz=[zbot_b, ztop_b]) {
    ycyl(sx*bx, zz, bt-1, bt+10-0.01, pilot_d, 20);
    at_plane(sx*bx, zz, ysh_plate) translate([0,0,-1]) cylinder(d=pilot_d, h=1+7, $fn=20);   // 7 mm deep
  }
  // stand screw pilots (vertical, from floor underside)
  for (p = stand_posts()) translate([p[0], p[1], -1]) cylinder(d=pilot_d, h=wall+7.5, $fn=20);
  // seam groove
  seam_cut();
}

module body() {
  difference() {
    union() {
      difference() { env_body(); cavity(); }
      intersection() { env_body(); internals(); }
    }
    body_cuts();
  }
}

// ------------------------------------------------------------------
//                       FRONT BEZEL
// ------------------------------------------------------------------
module front_bezel() {
  pocket_d = disp_pcb_d + 2*fit + 2*disp_pocket_extra_r;
  tab_w    = disp_tab_w + 2*fit + 2*disp_tab_extra_side;
  tab_off  = disp_pcb_d/2 + disp_tab_len + fit + disp_tab_extra_len;
  difference() {
    union() {
      intersection() { outer(); region_front(bt); }
    }
    // window with 45-deg front chamfer
    translate([0, 0, zc]) {
      rotate([-90,0,0]) translate([0,0,-1]) cylinder(d=disp_active_d + win_extra, h=lip_t+2);
      rotate([-90,0,0]) translate([0,0,-0.01]) cylinder(d1=disp_active_d + win_extra + 2.4, d2=disp_active_d + win_extra, h=1.2);
    }
    // module pocket (open to the back) + header-tab slot (towards the bottom)
    ycyl(0, zc, lip_t, bt+0.5, pocket_d, 72);
    translate([-tab_w/2, lip_t, zc - tab_off])
      cube([tab_w, bt - lip_t + 0.5, tab_off]);
    // fine accent groove ring around the window
    translate([0, -0.01, zc]) rotate([-90,0,0]) difference() { cylinder(d=disp_pcb_d+8.4, h=0.55, $fn=96); translate([0,0,-1]) cylinder(d=disp_pcb_d+7.2, h=3, $fn=96); }
    // ring pilots
    for (a=ring_ang) ycyl(ring_r*cos(a), zc + ring_r*sin(a), bt-4.2, bt+0.5, pilot_d, 20);
    // front screws (countersunk) at the 4 corners of the bay
    for (sx=[-1,1], zz=[zbot_b, ztop_b]) {
      ycyl(sx*bx, zz, -1, bt+1, clear_d, 20);
      translate([sx*bx, -0.01, zz]) rotate([-90,0,0]) cylinder(d1=head_d, d2=clear_d, h=(head_d-clear_d)/2 + 0.01, $fn=24);
    }
    seam_cut();
  }
}

// ------------------------------------------------------------------
//                       DISPLAY RETAINING RING (local coords)
// ------------------------------------------------------------------
// local: z=0 rear face, z=ring_t front face, spigot above. Tab notch at -y.
module display_ring_local() {
  sp_h = 0.5;
  // tab notch: keep the original 0.5 mm side margin, and follow the v2 tab extras
  tab_w_ring = disp_tab_w + 2*fit + 2*disp_tab_extra_side + 1;
  difference() {
    union() {
      cylinder(d=disp_pcb_d + 5, h=ring_t, $fn=96);
      translate([0,0,ring_t-0.01]) cylinder(d=disp_pcb_d - 0.6, h=sp_h+0.01, $fn=96);
      for (a=ring_ang) hull() { cylinder(d=disp_pcb_d+5, h=ring_t, $fn=96) ;
        translate([ring_r*cos(a), ring_r*sin(a), 0]) cylinder(d=boss_od, h=ring_t, $fn=28); }
    }
    translate([0,0,-1]) cylinder(d=disp_pcb_d - 6.5, h=ring_t + sp_h + 2, $fn=96);
    translate([-tab_w_ring/2, -(disp_pcb_d/2 + disp_tab_len + disp_tab_extra_len + 6), -1]) cube([tab_w_ring, disp_tab_len + disp_tab_extra_len + 6 + 7, ring_t+sp_h+2]);
    for (a=ring_ang) translate([ring_r*cos(a), ring_r*sin(a), -1]) cylinder(d=clear_d, h=ring_t+2, $fn=20);
  }
}

// ------------------------------------------------------------------
//                       BACK PLATE
// ------------------------------------------------------------------
module plate_post(x, z, yfront) {
  hull() {
    translate([x, yfront, z]) rotate([-90,0,0]) cylinder(d=3.4, h=0.1, $fn=16);
    translate([x, Pb(z)+1.4, z]) rotate([-90,0,0]) cylinder(d=3.4, h=0.1, $fn=16);
  }
}
module back_plate() {
  difference() {
    union() {
      intersection() { outer(); region_behind(ysh_plate); }
      // speaker pressure posts
      for (s=[-1,1]) {
        px = s*(x_in - spk_rim_t/2 - 0.2);
        for (dz = (speaker_rect ? [-spk_z/2+8, 0, spk_z/2-8] : [-8, 8]))
          plate_post(px, spk_zc + dz, spk_y0 + (speaker_rect ? spk_y : sqrt(pow(spk_y/2,2) - dz*dz) + spk_y/2) + 0.2);
      }
      // deck-tray retaining pads
      for (s=[-1,1]) plate_post(s*16, (deck_bot+deck_top)/2 - 0.5, tray_y1() + 0.4);
    }
    // USB cable opening
    translate([-(plug_w + 2*usb_margin + 2*fit)/2, Pb(usb_cz+6) - 8, usb_cz - (plug_h + 2*usb_margin + 2*fit)/2])
      cube([plug_w + 2*usb_margin + 2*fit, 20, plug_h + 2*usb_margin + 2*fit]);
    // screws: through hole + counterbore, normal to plate
    for (sx=[-1,1], zz=[zbot_b, ztop_b]) at_plane(sx*bx, zz, 0) {
      translate([0,0,-4]) cylinder(d=clear_d, h=4 + plate_t + 1, $fn=20);
      translate([0,0,-4]) cylinder(d=head_d, h=4 + 1.4, $fn=28);
    }
    // wordmark, debossed
    if (wordmark_on) wordmark_cut();
    seam_cut();
  }
}
module wordmark_cut() {
  z0 = H*0.42;
  multmatrix([[-1,0,0,0],[0,-sth,cth,Db - k*z0],[0,cth,sth,z0],[0,0,0,1]])
    translate([0,0,-0.6]) linear_extrude(2)
      text(wordmark_text, size=6.2, font="Liberation Sans:style=Bold", halign="center", valign="center", spacing=1.18);
}
function tray_y1() = Pb(deck_top) - 1.6;

// ------------------------------------------------------------------
//                       DECK TRAY (amp carrier) - local = design coords
// ------------------------------------------------------------------
function amp_cy() = yd0 + 4 + amp_l/2;
module deck_tray() {
  difference() {
    union() {
      translate([-tray_w/2, yd0, deck_bot]) cube([tray_w, tray_y1() - yd0, deck_t]);
      // amp posts
      if (amp_holes) for (sx=[-1,1], sy=[-1,1])
        translate([sx*amp_hole_dx/2, amp_cy()+sy*amp_hole_dy/2, deck_top-0.01]) cylinder(d=5, h=amp_post_h);
      // pocket rim corners (when no holes) -> low locating corners
      for (sx=[-1,1], sy=[-1,1])
        translate([sx*(amp_w/2 + fit + 0.8) - 0.8, amp_cy() + sy*(amp_l/2+fit+0.8) - 0.8, deck_top-0.01]) cube([1.6,1.6,amp_post_h]);
    }
    if (amp_holes) for (sx=[-1,1], sy=[-1,1])
      translate([sx*amp_hole_dx/2, amp_cy()+sy*amp_hole_dy/2, deck_top]) cylinder(d=1.8, h=amp_post_h+1, $fn=16);
    // wire passage down to the ESP32 + cable tie slot
    translate([-6, yd0 + 2.5, deck_bot-1]) cube([12, 5, deck_t+2]);
    translate([-9, amp_cy()+amp_l/2+4, deck_bot-1]) cube([2.2, 5, deck_t+2]);
    translate([ 7, amp_cy()+amp_l/2+4, deck_bot-1]) cube([2.2, 5, deck_t+2]);
  }
}

// ------------------------------------------------------------------
//                       BUTTON PARTS
// ------------------------------------------------------------------
// plunger: local z=0 = bottom of flange.  Shaft top at z = (shaft_top - zfl_top + fl_t)
module button_plunger() {
  union() {
    cylinder(d=fl_d, h=fl_t, $fn=48);
    cylinder(d=btn_shaft_d, h=fl_t + (shaft_top - zfl_top), $fn=32);
  }
}
// cap: local z=0 = underside, cap_sock deep press-fit socket for the plunger shaft. Chamfered top.
module button_cap() {
  difference() {
    union() {
      cylinder(d=btn_cap_d, h=cap_h - 0.5, $fn=64);
      translate([0,0,cap_h-0.5]) cylinder(d1=btn_cap_d, d2=btn_cap_d-1.0, h=0.5, $fn=64);
    }
    translate([0,0,-0.01]) cylinder(d=btn_shaft_d - 0.05, h=cap_sock+0.01, $fn=32);   // press fit: shaft is +0.05 oversize in effect
    // shallow concentric ring on top (launch-button look)
    translate([0,0,cap_h-0.3]) difference() { cylinder(d=btn_cap_d-3.4, h=1, $fn=64); translate([0,0,-1]) cylinder(d=btn_cap_d-4.4, h=3, $fn=64); }
  }
}

// ------------------------------------------------------------------
//                       STAND (wedge plinth) - design coords
// ------------------------------------------------------------------
function zb(y) = -base_min - (Db - y)*plinth_tan;      // plinth underside z at y
module sheared_plan(y0, y1, w, r, ysh_z, zoff) {
  // rounded plan shape (x,y) at height z = zb(y)+zoff
  multmatrix([[1,0,0,0],[0,1,0,0],[0,plinth_tan,1,-base_min - Db*plinth_tan + zoff],[0,0,0,1]])
    linear_extrude(eps) translate([0,(y0+y1)/2]) hull() for(sx=[-1,1],sy=[-1,1]) translate([sx*(w/2-r), sy*((y1-y0)/2-r)]) circle(r=r,$fn=40);
}
module stand() {
  pr = 12; cch = 2.0;
  difference() {
    hull() {
      translate([0,0,-eps]) linear_extrude(eps) translate([0,(Db-8)/2]) hull() for(sx=[-1,1],sy=[-1,1]) translate([sx*(W/2-pr), sy*((Db-8)/2-pr)]) circle(r=pr, $fn=40);
      sheared_plan(cch, Db-8-cch, W-2*cch, pr, 0, 0);
      sheared_plan(0, Db-8, W, pr, 0, cch);
    }
    for (p = stand_posts()) {
      translate([p[0], p[1], zb(p[1]) - 1]) cylinder(d=clear_d, h=-zb(p[1]) + 1 + 0.1, $fn=20);
      translate([p[0], p[1], zb(p[1]) - 1]) cylinder(d=head_d, h=-zb(p[1]) - 3, $fn=28);
    }
    // rubber-foot dimples
    for (sx=[-1,1], yy=[14, Db-22]) translate([sx*(W/2-16), yy, zb(yy)-0.01]) cylinder(d=10, h=1.0, $fn=32);
  }
}

// ------------------------------------------------------------------
//                       ELECTRONICS PLACEHOLDERS
// ------------------------------------------------------------------
module electronics(g="all") {
  // g = which placeholder group ("all" for everything). Groups let the render script colour them.
  // display
  if (g=="all"||g=="e_disp")  color("#0d1c2b") translate([0, lip_t, zc]) rotate([-90,0,0]) cylinder(d=disp_pcb_d, h=disp_t, $fn=64);
  if (g=="all"||g=="e_glass") color("#12d4ff") translate([0, lip_t-0.05, zc]) rotate([-90,0,0]) cylinder(d=disp_active_d, h=0.4, $fn=64);
  if (g=="all"||g=="e_tab")   color("#c9a227") translate([-disp_tab_w/2, lip_t+disp_t-1.2, zc - disp_pcb_d/2 - disp_tab_len]) cube([disp_tab_w, 1.2, disp_tab_len+3]);
  // ESP32 (bounding block + header strips + shield + USB)
  if (g=="all"||g=="e_esp") {
    color("#0b5d4b") translate([-esp_w/2, esp_y0, esp_z0]) cube([esp_w, esp_l, esp_h-5]);
    color("#171717") translate([-esp_w/2-0.3, esp_y0+4, esp_z0]) cube([2.6, esp_l-8, esp_h-1]);
    color("#171717") translate([esp_w/2-2.3, esp_y0+4, esp_z0]) cube([2.6, esp_l-8, esp_h-1]);
  }
  if (g=="all"||g=="e_espmod") {
    color("#bfc5cc") translate([-9, esp_y0+esp_l-26, esp_z0+esp_h-5]) cube([18, 25.5, 3.2]);
    color("#bfc5cc") translate([-4, esp_y1-6, esp_z0+usb_dz-2.5]) cube([8, 6+0.8, 5]);
  }
  // amp
  if (g=="all"||g=="e_amp") {
    color("#6b2fa0") translate([-amp_w/2, amp_cy()-amp_l/2, deck_top+amp_post_h]) cube([amp_w, amp_l, 1.6]);
    color("#1e1e1e") translate([-3, amp_cy()-3, deck_top+amp_post_h+1.6]) cube([6,6,1]);
  }
  if (g=="all"||g=="e_ampterm") color("#2c9a4a") translate([-5, amp_cy()+amp_l/2-1, deck_top+amp_post_h]) cube([10, amp_term, 8]);
  // mic
  if (g=="all"||g=="e_mic") {
    color("#c0392b") translate([mic_x-mic_w/2, y_mb-mic_l/2, z_top_in-0.2-mic_pcb_t]) cube([mic_w, mic_l, mic_pcb_t]);
    color("#222") translate([mic_x, y_mb, z_top_in-0.2-mic_pcb_t-1]) cylinder(d=4.2, h=1.01, $fn=24);
  }
  // tactile switch
  if (g=="all"||g=="e_sw") {
    color("#2b2b2b") translate([btn_x-btn_sw/2, y_mb-btn_sw/2, zfl_top-fl_t-0.3-btn_sw_h+2.5]) cube([btn_sw, btn_sw, btn_sw_h-2.5]);
    color("#e0e0e0") translate([btn_x, y_mb, zfl_top-fl_t-0.3-2.5]) cylinder(d=3.6, h=2.5, $fn=24);
  }
  // speakers
  for (s=[-1,1]) translate([s*x_in, spk_yc, spk_zc]) rotate([0,-s*90,0]) {
    if (g=="all"||g=="e_spk") {
      if (!speaker_rect) {
        color("#9aa3ad") cylinder(d=spk_d, h=spk_rim_t, $fn=64);
        color("#2a2a2a") translate([0,0,spk_rim_t]) cylinder(d=spk_d-10, h=spk_depth-spk_rim_t-6, $fn=64);
      } else {
        color("#9aa3ad") translate([-spk_rect_len/2, -spk_rect_w/2, 0]) cube([spk_rect_len, spk_rect_w, spk_rim_t]);
        color("#2a2a2a") translate([-spk_rect_len/2+2, -spk_rect_w/2+2, spk_rim_t]) cube([spk_rect_len-4, spk_rect_w-4, spk_depth-spk_rim_t-5]);
      }
    }
    if (g=="all"||g=="e_spkmag") {
      if (!speaker_rect) color("#d98a1f") translate([0,0,spk_depth-8]) cylinder(d=spk_d*0.62, h=8, $fn=48);
      else color("#d98a1f") translate([-spk_rect_len/2+10, -6, spk_depth-8]) cube([spk_rect_len-20, 12, 8]);
    }
  }
}

// ------------------------------------------------------------------
//                       ASSEMBLY (design frame)
// ------------------------------------------------------------------
c_body  = "#2b2e33";   // graphite
c_bezel = "#17191c";   // near-black
c_plate = "#3a3e44";
c_steel = "#c3cad2";   // steel accent
c_ring  = "#8e969f";

module display_ring_asm() {
  translate([0, bt+ring_t, zc]) multmatrix([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]]) display_ring_local();
}
module parts_asm(ex=0) {   // ex = explode factor (0 = assembled)
  color(c_body)  body();
  color(c_bezel) translate([0, -40*ex, 0]) front_bezel();
  color(c_ring)  translate([0, -22*ex, 0]) display_ring_asm();
  color(c_plate) translate([0, 55*ex, 0]) back_plate();
  color(c_ring)  translate([0, 30*ex, 12*ex]) deck_tray();
  color(c_steel) translate([btn_x, y_mb, zfl_top-fl_t]) translate([0,0,0]) button_plunger();
  color(c_steel) translate([btn_x, y_mb, cap_bot]) translate([0,0,28*ex]) button_cap();
  if (use_stand) color("#202226") translate([0,0,-30*ex]) stand();
}
module assembly_design(ex=0) {
  parts_asm(ex);
  if (show_electronics) electronics();
}
module placed(ex=0) {
  tl = use_stand ? tilt_deg : 0;
  translate([0,0, use_stand ? Db*sin(tl) + base_min*cos(tl) : 0])
    rotate([-tl,0,0]) children();
}

// ------------------------------------------------------------------
//                       PART SELECTOR
// ------------------------------------------------------------------
module sect_cut(plane) {   // keep the half we want to look at
  if (plane == "side") difference() { children(); translate([0,-500,-500]) cube([1000,1000,1000]); }
  else difference() { children(); translate([-500,-500, spk_zc]) cube([1000,1000,1000]); }
}

module g_geom(g) {
  if (g=="body") body();
  else if (g=="bezel") front_bezel();
  else if (g=="plate") back_plate();
  else if (g=="tray") deck_tray();
  else if (g=="ring") display_ring_asm();
  else if (g=="plunger") translate([btn_x, y_mb, zfl_top-fl_t]) button_plunger();
  else if (g=="cap") translate([btn_x, y_mb, cap_bot]) button_cap();
  else if (g=="stand") stand();
  else electronics(g);
}
grp = "body"; sect = "";     // used by part="group": design-frame export of one group (render pipeline)
if (part == "group") {
  if (sect == "side") difference() { g_geom(grp); translate([0,-500,-500]) cube([1000,1000,1000]); }
  else if (sect == "top") difference() { g_geom(grp); translate([-500,-500, spk_zc]) cube([1000,1000,1000]); }
  else g_geom(grp);
}
else if (part == "assembly")       placed() assembly_design(0);
else if (part == "exploded")  placed() assembly_design(1.0);
else if (part == "section_side") placed() sect_cut("side") assembly_design(0);
else if (part == "section_top")  placed() sect_cut("top")  assembly_design(0);
else if (part == "body")      { if (print_orient) rotate([90,0,0]) translate([0,-bt,0]) body(); else body(); }
else if (part == "front_bezel") { if (print_orient) rotate([90,0,0]) front_bezel(); else front_bezel(); }
else if (part == "back_plate") { if (print_orient) rotate([-90-th,0,0]) back_plate(); else back_plate(); }
else if (part == "display_ring") display_ring_local();
else if (part == "deck_tray") { if (print_orient) translate([0,0,-deck_bot]) deck_tray(); else deck_tray(); }
else if (part == "button_plunger") button_plunger();
else if (part == "button_cap") { if (print_orient) rotate([180,0,0]) button_cap(); else button_cap(); }
else if (part == "stand") { if (print_orient) rotate([-tilt_deg,0,0]) stand(); else stand(); }
