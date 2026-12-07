// Host-side check of src/anim.h:  zig c++ / g++ -O1 -std=c++11 -Wall -Isrc tools/test_anim.cpp -o /tmp/test_anim && /tmp/test_anim
// Runs ~1 h of simulated idle/think/listen/talk and asserts the pose invariants.
#include <cstdio>
#include <cstdlib>
#include "anim.h"

static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { if (fails++ < 10) { printf("FAIL t=%.2f: ", t); printf(__VA_ARGS__); printf("\n"); } } } while (0)

int main() {
  {
    const EyePose& e0 = EXPR_EYES[EX_NEUTRAL][0];
    EyeProj id = animProjectEye(ANIM_EYE_RX[0], ANIM_EYE_RY[0], 0, 0, e0.ang);
    if (fabsf(id.x - ANIM_EYE_RX[0]) > 1e-5f || fabsf(id.y - ANIM_EYE_RY[0]) > 1e-5f || fabsf(id.sLen - 1) > 1e-4f || fabsf(id.sWid - 1) > 1e-4f || fabsf(id.ang - e0.ang) > 1e-5f || !id.vis) {
      printf("FAIL: facing projection is not identity (x %.5f y %.5f sL %.5f sW %.5f ang %.5f vis %d)\n", id.x, id.y, id.sLen, id.sWid, id.ang, (int)id.vis);
      return 1;
    }
    EyeProj up = animProjectEye(ANIM_EYE_RX[0], ANIM_EYE_RY[0], 0, -0.75f, e0.ang);
    if (!(up.y < ANIM_EYE_RY[0] - 0.2f) || !up.vis) { printf("FAIL: look-up did not move eyes up (y %.3f)\n", up.y); return 1; }
    float ul = e0.len * up.sLen, uw = e0.wid * up.sWid, ux = up.x, uy = up.y;
    animFitEyeInBall(ux, uy, ul, uw, up.ang, ANIM_EYE_LIMIT);
    if (animCapsuleReach(ux, uy, ul, uw, up.ang) > ANIM_EYE_LIMIT + 0.002f) { printf("FAIL: look-up clips rim\n"); return 1; }
  }
  Anim a; a.begin(12345u);
  float t = 0, dt = 1.0f / 30.0f;
  int counts[B_COUNT] = {0}; uint8_t prev = B_NONE; float maxScale = 0, maxEdge = 0, maxStretch = 0, minRest = 9, maxRest = 0, maxTrailR = 0;
  int phase = 0; float phaseEnd = 30;   // 0 idle, 1 think, 2 listen, 3 talk
  int notifs = 0; float maxNotif = 0; float firstComet = -1;
  for (int i = 0; i < 30 * 3600; i++) {
    t += dt;
    if (t > phaseEnd) {
      phase = (phase + 1) % 4;
      phaseEnd = t + (phase == 0 ? 20 + (i % 37) : phase == 1 ? 1 + (i % 7) : phase == 2 ? 2 : 4);
      if (phase == 3) { a.onReply(); notifs++; }
    }
    bool idle = phase == 0, think = phase == 1;
    a.update(dt, idle, think, idle, !idle);
    const Pose& p = a.pose;
    if (a.behavior != prev && a.behavior != B_NONE) { counts[a.behavior]++; if (a.behavior == B_COMET && firstComet < 0) firstComet = t; }
    prev = a.behavior;
    float R = (ANIM_BALL_R + 2.4f) * p.scale;
    float mx = p.stretch > 1 ? p.stretch : 1 / p.stretch;
    float edge = sqrtf(p.ox * p.ox + p.oy * p.oy) + R * mx;
    if (p.scale > maxScale) maxScale = p.scale;
    if (mx > maxStretch) maxStretch = mx;
    if (p.notif > maxNotif) maxNotif = p.notif;
    CHECK(p.scale == p.scale && p.ox == p.ox && p.stretch == p.stretch && p.oy == p.oy, "NaN");
    CHECK(p.scale <= 1.0901f, "scale %.3f", p.scale);
    if (!p.dotsOn) { if (edge > maxEdge && p.scale < 1.0f) maxEdge = edge; if (p.scale < 1.0f) CHECK(edge <= ANIM_SAFE_R + 1.6f, "outside circle: edge %.1f scale %.2f", edge, p.scale); }
    if (p.dotsOn && p.dotMode == 1) CHECK(sqrtf(p.ox * p.ox + p.oy * p.oy) + p.swirlR + ANIM_DOT_RS + 2 <= ANIM_SAFE_R + 1.6f, "swirl outside");
    for (int k = 0; k < p.trailN; k++) { float d = sqrtf(p.trail[k].x * p.trail[k].x + p.trail[k].y * p.trail[k].y); if (d > maxTrailR) maxTrailR = d; CHECK(d + 8 <= ANIM_SAFE_R + 1.6f + 6, "trail outside %.1f", d); }
    if (idle && a.behavior == B_NONE && a.th == TH_OFF && t - phaseEnd < -5 && phaseEnd - t > 0 && !p.trailN && a.clock > 3) {
      float rest = p.scale; if (a.nf.x < 0.05f && fabsf(a.sc.v) < 0.05f && fabsf(a.sc.x - ANIM_REST) < 0.02f) { if (rest < minRest) minRest = rest; if (rest > maxRest) maxRest = rest; }
    }
    if (phase == 3 && t > phaseEnd - 3.0f) CHECK(a.textReady() && fabsf(p.ox) < 2 && fabsf(p.oy) < 2 && p.scale > 0.9f && fabsf(p.yaw) < 0.05f && fabsf(p.pitch) < 0.05f, "talk not facing: ox %.1f sc %.2f yaw %.3f pitch %.3f th %d", p.ox, p.scale, p.yaw, p.pitch, a.th);
    if (phase == 2 && t > phaseEnd - 1.0f) CHECK(fabsf(p.ox) < 2 && fabsf(p.oy) < 2 && p.scale > 0.9f && fabsf(p.yaw) < 0.05f && fabsf(p.pitch) < 0.05f, "listen not facing: ox %.1f sc %.2f yaw %.3f pitch %.3f", p.ox, p.scale, p.yaw, p.pitch);
    if (phase == 1 && a.th == TH_DOTS && a.thT > 0.4f) CHECK(p.dotsOn && p.dotSpread > 0.9f, "dots not out");
    if (phase == 1 && a.th == TH_SHRINK && a.thT > 0.12f) CHECK(p.pitch < -0.10f, "think shrink not looking up: pitch %.3f", p.pitch);
    if (!p.dotsOn && p.scale > 0.2f) {
      for (int ei = 0; ei < 2; ei++) {
        EyeProj pr = animProjectEye(ANIM_EYE_RX[ei] + p.eye[ei].dx, ANIM_EYE_RY[ei] + p.eye[ei].dy, p.yaw, p.pitch, p.eye[ei].ang);
        if (!pr.vis) continue;
        float ux = pr.x, uy = pr.y, ul = p.eye[ei].len * pr.sLen, uw = p.eye[ei].wid * pr.sWid;
        animFitEyeInBall(ux, uy, ul, uw, pr.ang, ANIM_EYE_LIMIT);
        float reach = animCapsuleReach(ux, uy, ul, uw, pr.ang);
        CHECK(reach <= ANIM_EYE_LIMIT + 0.002f, "eye %d clips rim: reach %.3f yaw %.2f pitch %.2f", ei, reach, p.yaw, p.pitch);
        float R = ANIM_BALL_R * p.scale;
        float dist = sqrtf((p.ox + ux * R) * (p.ox + ux * R) + (p.oy + uy * R) * (p.oy + uy * R));
        CHECK(dist + 4.0f <= ANIM_SAFE_R + 1.6f, "eye %d outside screen: dist %.1f", ei, dist);
      }
    }
  }
  printf("behaviours: comet %d suspect %d surprise %d shrinkpop %d swirl %d angry %d confused %d happy %d sad %d look %d, replies %d\n", counts[B_COMET], counts[B_SUSPECT], counts[B_SURPRISE], counts[B_SHRINKPOP], counts[B_SWIRL], counts[B_ANGRY], counts[B_CONFUSED], counts[B_HAPPY], counts[B_SAD], counts[B_LOOK], notifs);
  printf("max scale %.3f (rest %.3f..%.3f), max edge %.1f, max stretch %.2f, max trail radius %.1f, max notif %.2f, first comet at %.1f s\n", maxScale, minRest, maxRest, maxEdge, maxStretch, maxTrailR, maxNotif, firstComet);
  {   // continuous idle for 30 min: how often does each kind of behaviour start?
    Anim b; b.begin(4242u); float tt = 0; int comets = 0, others = 0, flick = 0, turns = 0; float lastC = 0, lastO = 0, sumC = 0, sumO = 0; uint8_t pv = B_NONE; float pe = -1; uint8_t pturn = 0;
    for (int i = 0; i < 30 * 1800; i++) {
      tt += dt; b.update(dt, true, false, true, false);
      if (b.turning && !pturn) turns++;
      pturn = b.turning;
      if (b.behavior != pv && b.behavior != B_NONE) {
        if (b.behavior == B_COMET) { if (comets) sumC += tt - lastC; lastC = tt; comets++; } else { if (others) sumO += tt - lastO; lastO = tt; others++; }
      }
      pv = b.behavior;
      if (b.behavior == B_NONE && b.exprUntil > b.clock && b.exprUntil != pe) { flick++; pe = b.exprUntil; }
    }
    printf("30 min idle: %d comets (every %.1f s), %d other behaviours (every %.1f s), %d expression flickers, %d head turns\n", comets, sumC / (comets - 1), others, sumO / (others - 1), flick, turns);
  }
  printf(fails ? "FAILED (%d)\n" : "OK\n", fails);
  return fails != 0;
}
