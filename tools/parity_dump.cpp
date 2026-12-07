// Dumps poses for a scripted scenario; compared with anim_sim.py by check_anim_parity.py
#include <cstdio>
#include "../src/anim.h"
int main() {
  Anim a; a.begin(777u);
  const float dt = 0.0337f; float t = 0;
  for (int i = 0; i < 4500; i++) {
    t += dt;
    int ph = t < 60 ? 0 : t < 66 ? 1 : t < 71 ? 3 : t < 100 ? 0 : t < 103 ? 2 : 0;   // idle, think, talk, idle, listen, idle
    if (i == 1958) a.onReply();
    bool idle = ph == 0; a.update(dt, idle, ph == 1, idle, !idle);
    const Pose& p = a.pose;
    printf("%.4f %.3f %.3f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %d %.4f %.4f %.4f %d %.3f %.3f %.4f %.4f\n", t, p.ox, p.oy, p.scale, p.stretch, p.stretchAng, p.eye[0].len, p.eye[0].bend, p.eye[1].ang, p.jolt, p.dotsOn ? 1 : 0, p.gx, p.dotSpread, p.notif, (int)p.trailN, p.swirlR, p.swirlA, p.yaw, p.pitch);
  }
}
