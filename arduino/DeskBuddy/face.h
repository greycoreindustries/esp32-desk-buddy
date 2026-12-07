// Procedural face renderer (motion style inspired by Benji Taylor, see anim.h). Pure drawing: given a FaceFrame, draw one band
// of the 240x240 screen into a sprite. previews/render_previews.py mirrors
// this file line for line, so keep them in sync when you change a face.
#pragma once
#include <Arduino.h>
#include <vector>
#include "display.h"
#include "anim.h"

enum MouthMode : uint8_t { MOUTH_IDLE, MOUTH_LISTEN, MOUTH_THINK, MOUTH_TALK, MOUTH_SLEEP };
enum FaceIcon  : uint8_t { ICON_NONE, ICON_WIFI, ICON_ALERT };

struct FaceFrame {
  float t = 0;            // seconds since boot
  float style = 0;        // 0 = Grok blue-ball face, 1 = CRT visor (blends during a morph)
  uint32_t primary = 0x2B91FF, accent = 0xB3DEFF;  // 0xRRGGBB, already blended
  float eyeOpen = 1;      // 0..1 (blinks)
  float widen = 0;        // 0..1 listening
  float lookX = 0, lookY = 0;  // -1..1 glance
  float compact = 0;      // 0..1 face shrinks to the top while text is shown
  float mouth = 0;        // 0..1 talking openness
  float listen = 0;       // 0..1 mic ring weight
  float level = 0;        // 0..1 mic level
  float think = 0;        // 0..1 spinner weight
  float sleep = 0;        // 0..1 sleepy/error face
  MouthMode mouthMode = MOUTH_IDLE;
  FaceIcon icon = ICON_NONE;
  const char* banner = nullptr; float bannerAlpha = 0;   // bot name after a switch
  const char* toast = nullptr;                           // short status line
  const std::vector<String>* lines = nullptr;            // wrapped reply text
  float scrollY = 0; float textAlpha = 0;
  Pose pose;              // ball position / scale / squash, eye shapes, head yaw/pitch, typing dots (anim.h)
};

// Text window used for replies (fits inside the circle)
#define TEXT_TOP     104
#define TEXT_BOTTOM  208
#define TEXT_WRAP_W  164
#define TEXT_LINE_H  21

void faceDraw(LGFX_Sprite& s, int yoff, const FaceFrame& f);
void faceExtent(const FaceFrame& f, int& top, int& bot);   // rows faceDraw can touch
const lgfx::IFont* faceTextFont();
uint32_t colLerp(uint32_t a, uint32_t b, float t);
uint32_t colScale(uint32_t c, float k);
