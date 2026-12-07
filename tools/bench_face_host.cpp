// Relative render cost on a PC (not ESP32 time): zig c++ -O2 -std=c++11 -Itools/hostgfx -Isrc tools/bench_face_host.cpp src/face.cpp -o /tmp/bench
#include <cstdio>
#include <chrono>
#include "face.h"
int main() {
  LGFX_Sprite spr(240, 80);
  struct Case { const char* name; float scale, stretch, ang; int eye; bool dots, trail; } cs[] = {
    {"v1 idle: full ball 1.00", 1.00f, 1, 0, 0, false, false}, {"v2 rest 0.62", 0.62f, 1, 0, 0, false, false}, {"v2 rest, happy arcs", 0.62f, 1, 0, 2, false, false},
    {"v2 surprise stretch 1.2", 0.62f, 1.2f, 1.57f, 1, false, false}, {"v2 comet head + trail", 0.075f, 1.6f, 0.8f, 0, false, true}, {"v2 loading dots", 0.1f, 1, 0, 0, true, false} };
  for (auto& c : cs) {
    FaceFrame f; f.t = 0.7f; Pose& p = f.pose; p.scale = c.scale; p.stretch = c.stretch; p.stretchAng = c.ang; p.dotsOn = c.dots; p.dotSpread = 1;
    for (int i = 0; i < 2; i++) p.eye[i] = EXPR_EYES[c.eye][i];
    if (c.trail) { p.ox = 40; p.oy = -50; p.trailN = 6; for (int i = 0; i < 6; i++) { p.trail[i].x = 40 - 8 * i; p.trail[i].y = -50 + 5 * i; p.trail[i].a = 1 - 0.16f * i; } }
    int top, bot; faceExtent(f, top, bot); int bands = 0; for (int y = 0; y < 240; y += 80) if (!(y + 80 <= top || y > bot)) bands++;
    auto t0 = std::chrono::steady_clock::now();
    for (int k = 0; k < 2000; k++) for (int y = 0; y < 240; y += 80) { if (y + 80 <= top || y > bot) continue; faceDraw(spr, y, f); }
    double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count() / 2000;
    printf("%-28s bands pushed %d/3, draw cost %.1f us/frame (PC)\n", c.name, bands, us);
  }
}
