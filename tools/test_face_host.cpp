// Host check of the real src/face.cpp drawing code (ellipse, bent capsule, dots) using tools/hostgfx stubs.
//   zig c++ -std=c++11 -Itools/hostgfx -Isrc tools/test_face_host.cpp src/face.cpp -o /tmp/face_host
// Writes /tmp/face_host_<n>.ppm; tools/compare_face_host.py diffs them against the Python preview renderer.
#include <cstdio>
#include "face.h"
static void dump(LGFX_Sprite& s, int n) { char p[64]; sprintf(p, "/tmp/face_host_%d.ppm", n); FILE* f = fopen(p, "wb"); fprintf(f, "P6 %d %d 255\n", s.w, s.h);
  for (int i = 0; i < s.w * s.h; i++) { uint16_t c = s.px[i]; fputc((c >> 11) << 3, f); fputc(((c >> 5) & 63) << 2, f); fputc((c & 31) << 3, f); } fclose(f); }
int main() {
  LGFX_Sprite spr(240, 240);
  for (int n = 0; n < 16; n++) {
    FaceFrame f; f.t = 0.5f;
    Pose& p = f.pose;
    int e = n < 5 ? n : 0;
    for (int i = 0; i < 2; i++) p.eye[i] = EXPR_EYES[e][i];
    if (n == 5) { p.scale = 0.36f; p.ox = 45; p.oy = -50; p.stretch = 1.25f; p.stretchAng = -0.9f; }
    if (n == 6) { p.dotsOn = true; p.dotSpread = 1; p.dotsT = 0.4f; }
    if (n == 7) { p.scale = 0.9f; p.ox = -6; p.oy = 4; p.stretch = 1.12f; p.stretchAng = 1.57f; p.eye[0] = EXPR_EYES[EX_HAPPY][0]; p.eye[1] = EXPR_EYES[EX_HAPPY][1]; }
    if (n == 8) { p.scale = 0.075f; p.ox = 60; p.oy = -70; p.stretch = 1.6f; p.stretchAng = -0.8f; p.trailN = 5;
                  for (int i = 0; i < 5; i++) { p.trail[i].x = 60 - 9 * i; p.trail[i].y = -70 + 6 * i; p.trail[i].a = 1.0f - 0.2f * i; } }
    if (n == 9) { p.dotsOn = true; p.dotMode = 1; p.swirlR = 30; p.swirlA = 1.0f; }
    if (n == 10) { p.scale = 1.0f; p.notif = 1.0f; p.eye[0] = EXPR_EYES[EX_HAPPY][0]; p.eye[1] = EXPR_EYES[EX_HAPPY][1]; }
    if (n == 5) p.scale = 0.36f;
    if (n == 11) { p.pitch = -0.75f; }
    if (n == 12) { p.pitch =  0.80f; }
    if (n == 13) { p.yaw = -0.70f; }
    if (n == 14) { p.yaw = -0.50f; p.pitch = -0.48f; }
    if (n == 15) { p.yaw = -0.50f; p.pitch =  0.52f; }
    faceDraw(spr, 0, f); dump(spr, n);
  }
}
