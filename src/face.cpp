#include "face.h"
#include <math.h>

static inline float clampf(float v, float a, float b) { return v < a ? a : (v > b ? b : v); }
static inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }

uint32_t colScale(uint32_t c, float k) {
  k = clampf(k, 0, 1);
  uint8_t r = ((c >> 16) & 0xFF) * k, g = ((c >> 8) & 0xFF) * k, b = (c & 0xFF) * k;
  return ((uint32_t)r << 16) | ((uint32_t)g << 8) | b;
}
uint32_t colLerp(uint32_t a, uint32_t b, float t) {
  t = clampf(t, 0, 1);
  auto ch = [&](int sh) { return (uint32_t)lerpf((a >> sh) & 0xFF, (b >> sh) & 0xFF, t) & 0xFF; };
  return (ch(16) << 16) | (ch(8) << 8) | ch(0);
}
static uint32_t colDesat(uint32_t c, float t) {
  t = clampf(t, 0, 1);
  uint8_t r = (c >> 16) & 0xFF, g = (c >> 8) & 0xFF, b = c & 0xFF;
  uint8_t m = (uint8_t)((r * 77 + g * 150 + b * 29) >> 8);
  return colLerp(c, ((uint32_t)m << 16) | ((uint32_t)m << 8) | m, t);
}
static inline uint32_t c565(LGFX_Sprite& s, uint32_t c) {
  return s.color888((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF);
}
const lgfx::IFont* faceTextFont() { return &fonts::FreeSans9pt7b; }

// Cheap deterministic hash -> CRT flicker
static float crtFlicker(float t, float s) {
  uint32_t n = (uint32_t)(t * 30.0f) * 2654435761u;
  n ^= n >> 13; n *= 0x5bd1e995; n ^= n >> 15;
  float dip = (n % 29 == 0) ? 0.22f : 0.0f;
  return 1.0f - s * (dip + 0.035f * (0.5f + 0.5f * sinf(t * 13.0f)));
}

// Anti-aliased filled circle in sprite space. Scanlines + 2 edge pixels,
// so a 240x80 band stays cheap and the breathing radius can be fractional.
static void fillCircleAA(LGFX_Sprite& s, float cx, float cy, float R, uint32_t rgb) {
  if (R <= 0.2f) return;
  const uint32_t solid = c565(s, rgb);
  const int W = s.width(), H = s.height();
  int y0 = (int)floorf(cy - R - 1.0f), y1 = (int)ceilf(cy + R + 1.0f);
  if (y0 < 0) y0 = 0;
  if (y1 > H - 1) y1 = H - 1;
  s.startWrite();
  for (int y = y0; y <= y1; y++) {
    float dy = (y + 0.5f) - cy;
    float inner = R * R - dy * dy;
    if (inner <= 0.0f) {
      if (R + 0.6f > fabsf(dy)) {
        float cov = clampf(R + 0.5f - fabsf(dy), 0, 1);
        if (cov > 0) {
          int x = (int)floorf(cx);
          if (x >= 0 && x < W) s.fillRectAlpha(x, y, 1, 1, (uint8_t)(cov * 255), rgb);
        }
      }
      continue;
    }
    float half = sqrtf(inner);
    float xL = cx - half, xR = cx + half;
    int iL = (int)ceilf(xL);
    int iR = (int)floorf(xR) - 1;
    if (iL < 0) iL = 0;
    if (iR > W - 1) iR = W - 1;
    if (iR >= iL) s.writeFastHLine(iL, y, iR - iL + 1, solid);
    int pL = iL - 1;
    if (pL >= 0 && pL < W) {
      float cov = clampf((pL + 1.0f) - xL, 0, 1);
      if (cov > 0) s.fillRectAlpha(pL, y, 1, 1, (uint8_t)(cov * 255), rgb);
    }
    int pR = iR + 1;
    if (pR >= 0 && pR < W) {
      float cov = clampf(xR - (float)pR, 0, 1);
      if (cov > 0) s.fillRectAlpha(pR, y, 1, 1, (uint8_t)(cov * 255), rgb);
    }
  }
  s.endWrite();
}

// Rotated rounded-pill (capsule). Distance-to-segment, sprite-clipped.
// Used for the Grok Bot avatar eyes; bbox is small (~70x60).
static void fillCapsule(LGFX_Sprite& s, float cx, float cy, float length, float width,
                        float ang, uint32_t rgb) {
  float rad = width * 0.5f;
  if (rad < 0.4f || length < 0.4f) return;
  float ext = fmaxf(0.0f, length * 0.5f - rad);
  float ca = cosf(ang), sa = sinf(ang);
  float ax = ca * ext, ay = sa * ext;
  float x1 = cx - ax, y1 = cy - ay, x2 = cx + ax, y2 = cy + ay;
  float vx = x2 - x1, vy = y2 - y1;
  float v2 = vx * vx + vy * vy;
  if (v2 < 1e-6f) v2 = 1e-6f;
  float hw = fabsf(ax) + rad + 1.5f, hh = fabsf(ay) + rad + 1.5f;
  const int W = s.width(), H = s.height();
  int xa = (int)floorf(cx - hw), xb = (int)ceilf(cx + hw);
  int ya = (int)floorf(cy - hh), yb = (int)ceilf(cy + hh);
  if (xa < 0) xa = 0;
  if (ya < 0) ya = 0;
  if (xb > W - 1) xb = W - 1;
  if (yb > H - 1) yb = H - 1;
  if (xb < xa || yb < ya) return;
  const uint32_t solid = c565(s, rgb);
  s.startWrite();
  for (int y = ya; y <= yb; y++) {
    float py = y + 0.5f;
    int runX = -1, runW = 0;
    auto flush = [&]() {
      if (runW > 0) { s.writeFastHLine(runX, y, runW, solid); runX = -1; runW = 0; }
    };
    for (int x = xa; x <= xb; x++) {
      float px = x + 0.5f;
      float t = ((px - x1) * vx + (py - y1) * vy) / v2;
      t = clampf(t, 0, 1);
      float dx = px - (x1 + t * vx), dy = py - (y1 + t * vy);
      float d = sqrtf(dx * dx + dy * dy);
      float cov = clampf(rad + 0.5f - d, 0, 1);
      if (cov >= 0.997f) {
        if (runW && x == runX + runW) runW++;
        else { flush(); runX = x; runW = 1; }
      } else {
        flush();
        if (cov > 0.004f) s.fillRectAlpha(x, y, 1, 1, (uint8_t)(cov * 255), rgb);
      }
    }
    flush();
  }
  s.endWrite();
}

// App-avatar eye layout, normalized to the ball radius. Left = inner/larger,
// right = outer/thinner. Angle is ~35° off vertical (screen-space, y down).
static const float EYE_RX[2]  = { 0.1017f,  0.5716f };
static const float EYE_RY[2]  = { -0.3296f, -0.5494f };
static const float EYE_LEN[2] = { 0.5510f,  0.5526f };
static const float EYE_WID[2] = { 0.2585f,  0.1757f };
static const float EYE_ANG    = 54.5f * DEG_TO_RAD;
static const float BALL_R     = 108.0f;

void faceDraw(LGFX_Sprite& s, int yoff, const FaceFrame& f) {
  s.fillScreen(TFT_BLACK);
  const float st = clampf(f.style, 0, 1);
  const float k  = 1.0f - 0.45f * f.compact;          // face scale (CRT / morph)
  const float fy = 120.0f - 62.0f * f.compact;        // face centre y
  auto TX = [&](float x) { return 120.0f + (x - 120.0f) * k; };
  auto TY = [&](float y) { return fy + (y - 120.0f) * k - yoff; };
  const float fl = crtFlicker(f.t, st);
  const uint32_t P = colScale(f.primary, fl);
  const int cy = 120 - yoff;

  // ---- Grok Bot: solid blue ball + slanted capsule eyes (matches the app avatar)
  // Compact is ignored so the ball stays large and reply text sits on the blue.
  float ballR = 0;
  if (st < 0.99f) {
    float breath = 2.4f * sinf(f.t * 1.55f);
    float pulse  = f.listen * (3.0f + 7.0f * f.level);
    ballR = BALL_R + breath + pulse;
    uint32_t ballC = colScale(colDesat(f.primary, 0.78f * f.sleep),
                              (1.0f - 0.42f * f.sleep) * (1.0f - st));
    fillCircleAA(s, 120.0f, (float)cy, ballR, ballC);

    // Soft rotating rim highlight while thinking (sits on the ball's edge)
    if (f.think > 0.01f) {
      float a0 = fmodf(f.t * 140.0f, 360.0f);
      float rr0 = ballR - 3.5f, rr1 = ballR + 2.5f;
      s.fillArc(120, cy, rr0, rr1, a0 - 40, a0,
                c565(s, colScale(f.accent, 0.40f * f.think * (1.0f - st))));
      s.fillArc(120, cy, rr0, rr1, a0, a0 + 95,
                c565(s, colScale(f.accent, 0.95f * f.think * (1.0f - st))));
    }

    // Listening halo just outside the ball (in addition to the radius pulse)
    if (f.listen > 0.01f) {
      float th = 2.5f + f.level * 7.0f + 1.2f * sinf(f.t * 6);
      s.fillArc(120, cy, ballR + 1, ballR + 1 + th, 0, 360,
                c565(s, colScale(f.accent, f.listen * (0.45f + 0.50f * f.level) * (1.0f - st))));
    }

    float open = clampf(f.eyeOpen * (1.0f - 0.88f * f.sleep), 0, 1);
    float bounce = 0;
    if (f.compact > 0.05f || f.textAlpha > 0.05f)
      bounce = 2.4f * sinf(f.t * 10.0f) * fmaxf(f.compact, f.textAlpha);
    // Eyes fade into the ball during a morph to the CRT face.
    uint32_t eyeC = colLerp(0x000000, ballC, st);

    for (int i = 0; i < 2; i++) {
      float rx = EYE_RX[i] * ballR;
      float ry = EYE_RY[i] * ballR;
      if (f.think > 0.01f) {
        // Tight swivel around the rest pose so both eyes stay well inside
        // the ball and clear of the "Thinking..." label at the bottom.
        float ang0 = atan2f(ry, rx);
        float rad  = sqrtf(rx * rx + ry * ry) * (1.0f - 0.08f * f.think);
        float a    = ang0 + f.think * 0.22f * sinf(f.t * 0.95f);  // ~±12.6°
        rx = cosf(a) * rad;
        ry = sinf(a) * rad;
      }
      // Don't let a glance push the eyes outward while they are swiveling.
      float lookK = 1.0f - f.think;
      float ex = 120.0f + rx + f.lookX * 10.0f * lookK;
      float ey = (float)cy + ry + f.lookY * 8.0f * lookK + bounce;
      float len = EYE_LEN[i] * ballR * (1.0f + 0.08f * f.widen);
      // Blink squashes the pill along its short axis (eyelids close on the slant).
      float wid = EYE_WID[i] * ballR * (1.0f + 0.20f * f.widen);
      wid = fmaxf(wid * open, 3.2f);
      fillCapsule(s, ex, ey, len, wid, EYE_ANG, eyeC);
    }
  }

  // 1) CRT bezel ticks
  if (st > 0.01f) {
    uint32_t tc = colScale(f.primary, 0.32f * st);
    for (int i = 0; i < 48; i++) {
      float a = i * 7.5f * DEG_TO_RAD;
      float r0 = 113, r1 = (i % 4 == 0) ? 103 : 108;
      s.drawLine(120 + cosf(a) * r0, cy + sinf(a) * r0, 120 + cosf(a) * r1, cy + sinf(a) * r1, c565(s, tc));
    }
  }

  // 2) Listening ring (mic level) — CRT / morph only; Grok has its own halo above
  if (f.listen > 0.01f && st > 0.01f) {
    s.fillArc(120, cy, 117, 119, 0, 360, c565(s, colScale(f.accent, 0.22f * f.listen * st)));
    float th = 3 + f.level * 10 + 1.5f * sinf(f.t * 6);
    uint32_t rc = colScale(f.accent, f.listen * (0.55f + 0.45f * f.level) * st);
    s.fillArc(120, cy, 119 - th, 119, 0, 360, c565(s, rc));
  }

  // 3) Thinking spinner arc — CRT / morph only; Grok has a rim highlight above
  if (f.think > 0.01f && st > 0.01f) {
    float a0 = fmodf(f.t * 300.0f, 360.0f);
    s.fillArc(120, cy, 111, 117, a0 - 50, a0, c565(s, colScale(f.accent, 0.35f * f.think * st)));
    s.fillArc(120, cy, 111, 117, a0, a0 + 80, c565(s, colScale(f.accent, f.think * st)));
  }

  // 4) Eyes (CRT visor). The old vertical-pill Grok eyes are gone; style 0
  //    is drawn as the blue ball above. During a morph the visor fades in.
  const float gap = lerpf(44, 47, st);
  const float ey  = lerpf(104, 102, st) + 6 * f.sleep;
  const float bw  = lerpf(40, 60, st), bh = lerpf(60, 30, st);
  const float w   = bw * (1 + 0.08f * f.widen);
  const float h   = bh * (1 + 0.22f * f.widen);
  const float r   = lerpf(18, 6, st);
  const float open = clampf(f.eyeOpen * (1 - 0.88f * f.sleep), 0, 1);
  const float hh  = fmaxf(h * open, 4);
  const float lx  = f.lookX * 9, ly = f.lookY * 7;

  // CRT visor behind the eyes
  if (st > 0.01f) {
    float vw = (2 * gap + bw + 30) * k, vh = (bh + 28) * k;
    float vx = TX(120) - vw / 2, vy = TY(ey) - vh / 2;
    s.fillSmoothRoundRect(vx, vy, vw, vh, 14 * k, c565(s, colScale(f.primary, 0.09f * st)));
    uint32_t oc = c565(s, colScale(f.primary, 0.55f * st));
    s.drawRoundRect(vx, vy, vw, vh, 14 * k, oc);
    s.drawRoundRect(vx + 1, vy + 1, vw - 2, vh - 2, 13 * k, oc);
    float sweep = fmodf(f.t / 2.5f, 1.0f);
    s.drawFastHLine(vx + 6, vy + 3 + sweep * (vh - 6), vw - 12, c565(s, colScale(f.primary, 0.28f * st)));
    s.fillCircle(vx + 9 * k, TY(ey), 3 * k, c565(s, colScale(f.primary, 0.45f * st)));
    s.fillCircle(vx + vw - 9 * k, TY(ey), 3 * k, c565(s, colScale(f.primary, 0.45f * st)));
  }

  if (st > 0.15f) {
    for (int side = -1; side <= 1; side += 2) {
      float ex = 120 + side * gap + lx, eyc = ey + ly;
      float ww = w * k, eh = hh * k, rr = fminf(r * k, eh / 2);
      float x0 = TX(ex) - ww / 2, y0 = TY(eyc) - eh / 2;
      s.fillSmoothRoundRect(x0, y0, ww, eh, rr, c565(s, colScale(P, st)));
      if (st > 0.02f) {   // scanlines
        uint32_t lc = c565(s, colLerp(P, colScale(f.primary, 0.25f), st));
        int off = (int)(f.t * 12) % 3;
        for (float yy = y0 + off; yy < y0 + eh; yy += 3)
          s.drawFastHLine(x0 + rr * 0.3f, yy, ww - rr * 0.6f, lc);
      }
    }
  }

  // 5) Mouth — CRT equalizer only. The Grok Bot avatar has no mouth.
  const float my = 120 + 52;
  const float cs = clampf(2 * st - 1, 0, 1);   // CRT mouth weight
  if (cs > 0) {
    const int N = 9; const float bwid = 7, bgap = 4;
    float total = N * bwid + (N - 1) * bgap;
    for (int i = 0; i < N; i++) {
      float bh2 = 3; float bright = 1.0f;
      switch (f.mouthMode) {
        case MOUTH_TALK:   bh2 = 4 + 26 * f.mouth * (0.35f + 0.65f * fabsf(sinf(f.t * (7 + i * 1.3f) + i * 2.1f))); break;
        case MOUTH_LISTEN: bh2 = 4 + 22 * f.level * (0.5f + 0.5f * sinf(f.t * 9 + i)); break;
        case MOUTH_THINK: { int lit = (int)(f.t * 10) % (2 * N - 2); if (lit >= N) lit = 2 * N - 2 - lit;
                            bh2 = (i == lit) ? 10 : 4; bright = (i == lit) ? 1.0f : 0.35f; } break;
        case MOUTH_SLEEP:  bh2 = 0; break;
        default:           bh2 = 3; bright = 0.8f; break;
      }
      float x = 120 - total / 2 + i * (bwid + bgap);
      float bhk = bh2 * k * cs;
      if (bhk <= 0) continue;
      s.fillRect(TX(x), TY(my) - bhk / 2, fmaxf(1, bwid * k), fmaxf(1, bhk), c565(s, colScale(P, cs * bright)));
    }
  }

  // 6) Sleepy extras: drifting Zs (CRT only) + status icon
  if (f.sleep > 0.5f) {
    if (st > 0.4f) {
      s.setFont(&fonts::FreeSansBold9pt7b);
      s.setTextDatum(textdatum_t::middle_center);
      s.setTextColor(c565(s, colScale(f.primary, 0.6f * f.sleep)));
      for (int i = 0; i < 3; i++) {
        float drift = fmodf(f.t * 0.5f + i * 0.33f, 1.0f);
        s.drawString("z", 166 + i * 11, 74 - i * 13 - drift * 10 - yoff);
      }
    }
    // On the blue ball, icons need a dark ink so they don't disappear into the fill.
    uint32_t ink = (st < 0.5f) ? colLerp(0x0A1628, f.primary, st) : colScale(f.primary, 0.75f);
    if (f.icon == ICON_WIFI) {
      uint32_t ic = c565(s, ink);
      for (int i = 1; i <= 3; i++) s.fillArc(120, 210 - yoff, 6 * i - 2, 6 * i + 1, 225, 315, ic);
      s.fillCircle(120, 209 - yoff, 2, ic);
      uint32_t red = c565(s, 0xFF4D4D);
      for (int d = -1; d <= 1; d++) s.drawLine(106 + d, 186 - yoff, 134 + d, 212 - yoff, red);
    } else if (f.icon == ICON_ALERT) {
      uint32_t ic = c565(s, 0xFF4D4D);
      s.drawTriangle(120, 184 - yoff, 106, 210 - yoff, 134, 210 - yoff, ic);
      s.drawTriangle(120, 186 - yoff, 108, 209 - yoff, 132, 209 - yoff, ic);
      s.fillRect(119, 192 - yoff, 3, 10, ic);
      s.fillRect(119, 204 - yoff, 3, 3, ic);
    }
  }

  // 7) Banner (bot name) and toast
  // On the blue ball, dark ink; on the CRT face, the primary colour.
  const uint32_t ink = colLerp(0x0A1628, f.primary, st);
  if (f.banner && f.bannerAlpha > 0.01f && f.compact < 0.5f) {
    s.setFont(&fonts::FreeSansBold9pt7b);
    s.setTextDatum(textdatum_t::middle_center);
    s.setTextColor(c565(s, colScale(ink, f.bannerAlpha)));
    s.drawString(f.banner, 120, 214 - yoff);
  }
  if (f.toast && f.compact < 0.5f) {
    s.setFont(&fonts::Font2);
    s.setTextDatum(textdatum_t::middle_center);
    s.setTextColor(c565(s, colScale(ink, 0.90f)));
    s.drawString(f.toast, 120, (f.icon != ICON_NONE ? 164 : 214) - yoff);
  }

  // 8) Reply text, word-wrapped to the circle, scrolling
  if (f.lines && f.textAlpha > 0.01f) {
    // Dark navy scrim on the blue ball; white text goes on top for contrast.
    if (st < 0.7f) {
      uint32_t scrim = colLerp(f.primary, 0x071018, 0.78f);
      scrim = colScale(scrim, (1.0f - st) * f.textAlpha);
      s.fillSmoothRoundRect(28, TEXT_TOP - 2 - yoff, 184, TEXT_BOTTOM - TEXT_TOP + 4, 16,
                            c565(s, scrim));
    }
    s.setClipRect(26, TEXT_TOP - yoff, 188, TEXT_BOTTOM - TEXT_TOP);
    s.setFont(faceTextFont());
    s.setTextDatum(textdatum_t::top_center);
    // White on the navy scrim; pale primary-tinted text on the CRT face
    const uint32_t tc = colLerp(0xFFFFFF, colLerp(f.primary, 0xFFFFFF, 0.45f), st);
    for (size_t i = 0; i < f.lines->size(); i++) {
      float y = TEXT_TOP + 4 + i * TEXT_LINE_H - f.scrollY;
      if (y < TEXT_TOP - TEXT_LINE_H || y > TEXT_BOTTOM) continue;
      // fade lines in/out at the edges of the window instead of hard-cutting them
      float edge = fminf((y - TEXT_TOP + 4) / 14.0f, (TEXT_BOTTOM - (y + 14)) / 14.0f);
      s.setTextColor(c565(s, colScale(tc, f.textAlpha * clampf(edge, 0, 1))));
      s.drawString((*f.lines)[i].c_str(), 120, y - yoff);
    }
    s.clearClipRect();
  }
}
