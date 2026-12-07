#pragma once
#include <Arduino.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define TFT_BLACK 0
namespace lgfx { struct IFont {}; }
namespace fonts { static lgfx::IFont FreeSans9pt7b, FreeSansBold9pt7b, Font2; }
enum class textdatum_t { middle_center, top_center };
// RGB565 sprite with the handful of calls face.cpp uses for the Grok ball
struct LGFX_Sprite {
  int w, h; std::vector<uint16_t> px;
  LGFX_Sprite(int W, int H) : w(W), h(H), px(W * H, 0) {}
  int width() const { return w; } int height() const { return h; }
  uint32_t color888(int r, int g, int b) const { return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3); }
  void startWrite() {} void endWrite() {}
  void fillScreen(uint32_t c) { for (auto& p : px) p = (uint16_t)c; }
  void writeFastHLine(int x, int y, int n, uint32_t c) { if (y < 0 || y >= h) return; for (int i = 0; i < n; i++) if (x + i >= 0 && x + i < w) px[y * w + x + i] = (uint16_t)c; }
  void fillRectAlpha(int x, int y, int rw, int rh, uint8_t a, uint32_t rgb) {
    for (int j = 0; j < rh; j++) for (int i = 0; i < rw; i++) {
      int X = x + i, Y = y + j; if (X < 0 || X >= w || Y < 0 || Y >= h) continue;
      uint16_t o = px[Y * w + X]; int orr = (o >> 11) << 3, og = ((o >> 5) & 63) << 2, ob = (o & 31) << 3;
      int r = ((rgb >> 16) & 255), g = (rgb >> 8) & 255, b = rgb & 255;
      orr += (r - orr) * a / 255; og += (g - og) * a / 255; ob += (b - ob) * a / 255;
      px[Y * w + X] = (uint16_t)color888(orr, og, ob);
    } }
  // not exercised by the Grok-face test (CRT / text / halo paths)
  void fillArc(int, int, float, float, float, float, uint32_t) {}
  void fillCircle(float, float, float, uint32_t) {}
  void fillRect(float, float, float, float, uint32_t) {}
  void fillSmoothRoundRect(float, float, float, float, float, uint32_t) {}
  void drawRoundRect(float, float, float, float, float, uint32_t) {}
  void drawFastHLine(float, float, float, uint32_t) {}
  void drawLine(float, float, float, float, uint32_t) {}
  void drawTriangle(float, float, float, float, float, float, uint32_t) {}
  void setFont(const lgfx::IFont*) {} void setTextDatum(textdatum_t) {} void setTextColor(uint32_t) {}
  void drawString(const char*, float, float) {} void setClipRect(int, int, int, int) {} void clearClipRect() {}
};
