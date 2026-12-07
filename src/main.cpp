// =====================================================================
//  Greycore Desk Buddy
//  ESP32 + GC9A01 round display + INMP441 mic + one button.
//  Hold = talk, click = next bot, double-click = preset prompt,
//  hold while powering on = WiFi setup portal.
// =====================================================================
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiManager.h>
#include "config.h"
#include "display.h"
#include "face.h"
#include "anim.h"
#include "audio.h"
#include "net.h"

static LGFX tft;
static LGFX_Sprite spr(&tft);
static int bandH = 240;

enum AppState { ST_IDLE, ST_LISTEN, ST_THINK, ST_TALK, ST_ERROR };
static AppState state = ST_IDLE;
static bool wifiUp = false;

static int bot = 0;
static uint32_t morphStart = 0;
static float fromStyle = 0; static uint32_t fromPrimary = 0, fromAccent = 0;
static uint32_t bannerUntil = 0;

static std::vector<String> replyLines;
static uint32_t talkStart = 0, talkEnd = 0;
static uint32_t stateSince = 0, errorUntil = 0;
static String toast;
static String pendingReply; static int pendingBot = -2;   // reply that arrived while listening (-2 = none)

// smoothed animation values
static float aWiden = 0, aListen = 0, aThink = 0, aCompact = 0, aSleep = 0, aText = 0;
static float lookX = 0, lookY = 0, lookTX = 0, lookTY = 0;
static uint32_t nextBlink = 2000, nextGlance = 3000, blinkStart = 0;
static Anim anim;                       // idle behaviours + thinking dots (anim.h)
static int prevTop = 0, prevBot = 239;  // rows drawn last frame (see render())
static uint32_t frameMsSum = 0, frameCount = 0, pushedBands = 0, statsAt = 0;

static void setState(AppState s) { state = s; stateSince = millis(); }
static float approach(float cur, float target, float rate, float dt) { return cur + (target - cur) * fminf(1.0f, rate * dt); }
static float easeInOut(float x) { return x < 0.5f ? 2 * x * x : 1 - powf(-2 * x + 2, 2) / 2; }

// ---------------- text helpers ----------------
static String asciiOnly(const char* in) {
  String out; const uint8_t* p = (const uint8_t*)in;
  while (*p) {
    if (*p < 0x80) { out += (char)*p++; continue; }
    // common UTF-8 punctuation
    if (p[0] == 0xE2 && p[1] == 0x80) {
      uint8_t c = p[2];
      if (c == 0x98 || c == 0x99) out += '\''; else if (c == 0x9C || c == 0x9D) out += '"';
      else if (c == 0x93 || c == 0x94) out += '-'; else if (c == 0xA6) out += "..."; else out += ' ';
      p += 3; continue;
    }
    int n = (*p >= 0xF0) ? 4 : (*p >= 0xE0) ? 3 : (*p >= 0xC0) ? 2 : 1;   // skip emoji etc.
    for (int i = 0; i < n && *p; i++) p++;
  }
  return out;
}

static void wrapText(const String& text, std::vector<String>& lines) {
  lines.clear();
  spr.setFont(faceTextFont());
  int start = 0;
  while (start <= (int)text.length()) {
    int nl = text.indexOf('\n', start); if (nl < 0) nl = text.length();
    String para = text.substring(start, nl); para.trim();
    String line;
    int i = 0;
    while (i < (int)para.length()) {
      int sp = para.indexOf(' ', i); if (sp < 0) sp = para.length();
      String word = para.substring(i, sp);
      String cand = line.length() ? line + " " + word : word;
      if (spr.textWidth(cand) <= TEXT_WRAP_W) line = cand;
      else {
        if (line.length()) lines.push_back(line);
        while (spr.textWidth(word) > TEXT_WRAP_W && word.length() > 1) {   // very long word
          int cut = word.length() - 1; while (cut > 1 && spr.textWidth(word.substring(0, cut)) > TEXT_WRAP_W) cut--;
          lines.push_back(word.substring(0, cut)); word = word.substring(cut);
        }
        line = word;
      }
      i = sp + 1;
    }
    if (line.length()) lines.push_back(line);
    start = nl + 1;
  }
  if (lines.empty()) lines.push_back("(empty reply)");
}

static float maxScroll() {
  float content = replyLines.size() * TEXT_LINE_H + 8;
  float win = TEXT_BOTTOM - TEXT_TOP;
  return content > win ? content - win : 0;
}

static void showReply(const char* text) {
  wrapText(asciiOnly(text), replyLines);
  anim.onReply();   // cyan notification dot + happy ^ ^ eyes, then the text
  talkStart = millis();
  float scrollMs = maxScroll() / 22.0f * 1000.0f;   // 22 px/s
  talkEnd = talkStart + 1500 + (uint32_t)scrollMs + REPLY_HOLD_MS;
  setState(ST_TALK);
}

// ---------------- bots ----------------
static uint32_t curPrimary(), curAccent(); static float curStyle();
static void switchBot(int to) {
  if (to == bot) { bannerUntil = millis() + 1500; return; }
  fromStyle = curStyle(); fromPrimary = curPrimary(); fromAccent = curAccent();
  bot = to; morphStart = millis(); bannerUntil = millis() + 1500;
}
static float morphT() { if (!morphStart) return 1; float t = (millis() - morphStart) / 500.0f; return t >= 1 ? 1 : easeInOut(t); }
static float curStyle() { float t = morphT(); float to = BOTS[bot].style == FACE_CRT ? 1 : 0; return t >= 1 ? to : fromStyle + (to - fromStyle) * t; }
static uint32_t curPrimary() { float t = morphT(); return t >= 1 ? BOTS[bot].primary : colLerp(fromPrimary, BOTS[bot].primary, t); }
static uint32_t curAccent() { float t = morphT(); return t >= 1 ? BOTS[bot].accent : colLerp(fromAccent, BOTS[bot].accent, t); }
static int findBot(const char* id) { for (int i = 0; i < NUM_BOTS; i++) if (!strcmp(BOTS[i].id, id)) return i; return -1; }

static void showError(const char* msg) {
  toast = msg ? msg : "Error"; errorUntil = millis() + 5000; setState(ST_ERROR);
}

// ---------------- button ----------------
static bool btnDown = false, btnRaw = false, holdActive = false;
static uint32_t btnChange = 0, btnDownAt = 0, lastRelease = 0; static int clicks = 0;

static void onHoldStart() {
  if (netBusy()) return;
  if (!wifiUp) { audioCancel(); showError("No WiFi"); return; }
  if (audioMaxSeconds() < 0.5f) { audioCancel(); showError("Low memory"); return; }
  if (!audioRecording()) audioStart();
  // Open the STT connection now and stream the mic into it while the button is held.
  if (!netStreamBegin(bot)) { audioCancel(); showError("Busy"); return; }
  replyLines.clear(); toast = ""; setState(ST_LISTEN);
}
static void onHoldEnd() {
  if (state != ST_LISTEN) { audioCancel(); netStreamAbort(); return; }   // e.g. an error already showed mid-hold
  uint32_t bytes = audioStop();
  float secs = bytes / 2.0f / REC_SAMPLE_RATE;
  Serial.printf("[mic] %.1f s recorded\n", secs);
  if (bytes < (uint32_t)REC_SAMPLE_RATE / 2) { netStreamAbort(); setState(ST_IDLE); return; }   // < 0.25 s: drop it
  netStreamFinish();
  toast = "Transcribing..."; setState(ST_THINK);
}
static void onClick() {
  // A click while a reply is up just dismisses it; click again from idle to switch bots.
  if (state == ST_TALK) { replyLines.clear(); toast = ""; setState(ST_IDLE); return; }
  replyLines.clear(); toast = ""; if (state != ST_THINK) setState(ST_IDLE); switchBot((bot + 1) % NUM_BOTS);
}
static void onDoubleClick() {
  if (netBusy()) return;
  if (!wifiUp) { showError("No WiFi"); return; }
  replyLines.clear();
  if (netSendText(bot, PRESET_PROMPT)) { toast = "Asking..."; setState(ST_THINK); }
}

static void buttonUpdate() {
  bool raw = digitalRead(PIN_BUTTON) == LOW;
  uint32_t now = millis();
  if (raw != btnRaw) { btnRaw = raw; btnChange = now; }
  if (now - btnChange >= BTN_DEBOUNCE_MS && raw != btnDown) {
    btnDown = raw;
    if (btnDown) { btnDownAt = now; if (!netBusy()) audioStart(); }   // pre-roll: capture from the press
    else {
      if (holdActive) { holdActive = false; onHoldEnd(); }
      else { audioCancel(); clicks++; lastRelease = now; }
    }
  }
  if (btnDown && !holdActive && now - btnDownAt > BTN_HOLD_MS) { holdActive = true; clicks = 0; onHoldStart(); }
  if (holdActive && audioFull()) { holdActive = false; onHoldEnd(); }   // max length reached
  if (!btnDown && clicks && now - lastRelease > BTN_DOUBLE_MS) {
    if (clicks >= 2) onDoubleClick(); else onClick();
    clicks = 0;
  }
}

// ---------------- rendering ----------------
static void render(FaceFrame& f) {
  // Only bands that hold (or held) face pixels are redrawn and pushed: a small roaming
  // ball or the thinking dots leave the other bands black, which saves SPI time.
  int top, bot;
  faceExtent(f, top, bot);
  int lo = top < prevTop ? top : prevTop, hi = bot > prevBot ? bot : prevBot;
  prevTop = top; prevBot = bot;
  for (int y = 0; y < 240; y += bandH) {
    if (y + bandH <= lo || y > hi) continue;
    faceDraw(spr, y, f);
    spr.pushSprite(0, y);
    pushedBands++;
  }
}

static void allocSprite() {
  spr.setColorDepth(16);
  spr.setPsram(false);   // internal RAM is much faster to push
  const int tries[] = {240, 120, 80, 60, 40};
  for (int h : tries) {
    // without PSRAM, leave heap for audio + TLS: use bands of at most 80 rows
    if (!psramFound() && h > 80) continue;
    if (spr.createSprite(240, h)) { bandH = h; Serial.printf("[gfx] sprite 240x%d\n", h); return; }
  }
}

static void staticScreen(const char* l1, const char* l2) {
  tft.fillScreen(TFT_BLACK);
  tft.setTextDatum(textdatum_t::middle_center);
  tft.setTextColor(tft.color888(0xFF, 0xB0, 0x00));
  tft.setFont(&fonts::FreeSansBold9pt7b); tft.drawString(l1, 120, 105);
  tft.setFont(&fonts::Font2); tft.drawString(l2, 120, 135);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  tft.init(); tft.setBrightness(TFT_BRIGHTNESS); tft.fillScreen(TFT_BLACK);
  allocSprite();

  // Hold the button at power-on for the WiFi setup portal
  bool portal = false;
  delay(50);
  Serial.printf("[wifi] button at boot: %s\n", digitalRead(PIN_BUTTON) == LOW ? "PRESSED" : "released");
  if (digitalRead(PIN_BUTTON) == LOW) {
    staticScreen("Keep holding...", "for WiFi setup");
    uint32_t t0 = millis();
    while (digitalRead(PIN_BUTTON) == LOW && millis() - t0 < BTN_BOOT_SETUP_MS) delay(10);
    portal = millis() - t0 >= BTN_BOOT_SETUP_MS;
  }
  WiFi.mode(WIFI_STA);
  WiFiManager wm;
  wm.setDebugOutput(true, WM_DEBUG_VERBOSE);
  Serial.printf("[wifi] saved network: '%s'\n", wm.getWiFiSSID(true).c_str());
  wm.setConfigPortalTimeout(300);
  wm.setConnectTimeout(20);
  if (portal) {
    staticScreen("WiFi setup", "Join " WIFI_AP_NAME);
    wm.startConfigPortal(WIFI_AP_NAME);
  } else {
    staticScreen("Connecting...", "");
    wm.setAPCallback([](WiFiManager*) { staticScreen("WiFi setup", "Join " WIFI_AP_NAME); });
    wm.autoConnect(WIFI_AP_NAME);   // opens the portal only if no saved network works
  }
  WiFi.setAutoReconnect(true);
  wifiUp = WiFi.status() == WL_CONNECTED;
  Serial.printf("[wifi] status %d (%s), ip %s\n", (int)WiFi.status(), wifiUp ? "connected" : "NOT connected", WiFi.localIP().toString().c_str());
  while (digitalRead(PIN_BUTTON) == LOW) delay(10);   // ignore the boot hold

  anim.begin(esp_random());
  audioBegin();
  netBegin();
  bannerUntil = millis() + 1500;
  Serial.printf("[boot] heap %u, psram %s, max rec %.1f s\n", ESP.getFreeHeap(), psramFound() ? "yes" : "no", audioMaxSeconds());
}

void loop() {
  static uint32_t lastFrame = 0;
  uint32_t now = millis();
  audioPump();
  buttonUpdate();

  NetEvent ev;
  while (netPollEvent(ev)) {
    switch (ev.type) {
      case EV_WIFI_UP:   wifiUp = true;  if (state == ST_ERROR) setState(ST_IDLE); break;
      case EV_WIFI_DOWN: wifiUp = false; break;
      case EV_HEARD:     toast = "Sending..."; Serial.printf("[stt] heard: %s\n", ev.text ? ev.text : ""); break;
      case EV_SENT:      toast = "Thinking..."; if (state != ST_TALK) setState(ST_THINK); break;
      case EV_REPLY: {
        int b = findBot(ev.bot);
        if (state != ST_LISTEN && b >= 0 && b != bot) switchBot(b);
        if (state != ST_LISTEN) showReply(ev.text ? ev.text : "");
        else { pendingReply = ev.text ? ev.text : ""; pendingBot = b; }
      } break;
      case EV_ERROR:     showError(ev.text); break;
    }
    free(ev.text);
  }
  if (state == ST_THINK && !netBusy() && now - stateSince > REPLY_WAIT_MS) showError("No reply yet");
  if (pendingBot != -2 && state != ST_LISTEN && !netBusy()) {
    if (pendingBot >= 0 && pendingBot != bot) switchBot(pendingBot);
    showReply(pendingReply.c_str()); pendingReply = ""; pendingBot = -2;
  }
  if (state == ST_TALK && now > talkEnd) { replyLines.clear(); setState(ST_IDLE); }
  if (state == ST_ERROR && now > errorUntil) { toast = ""; setState(ST_IDLE); }

  if (now - lastFrame < 33) return;   // ~30 fps
  float dt = (now - lastFrame) / 1000.0f; if (dt > 0.1f) dt = 0.1f;
  lastFrame = now;

  bool sleepy = !wifiUp || state == ST_ERROR;
  aWiden   = approach(aWiden,   state == ST_LISTEN, 10, dt);
  aListen  = approach(aListen,  state == ST_LISTEN, 8, dt);
  aThink   = approach(aThink,   state == ST_THINK, 6, dt);
  aCompact = approach(aCompact, state == ST_TALK, 5, dt);
  aSleep   = approach(aSleep,   sleepy && state != ST_TALK && state != ST_LISTEN, 3, dt);
  aText    = approach(aText,    state == ST_TALK && aCompact > 0.6f && anim.textReady(), 6, dt);

  // behaviours only while idle on the settled Grok face with nothing else on screen
  bool calm = state == ST_IDLE && curStyle() < 0.01f && aSleep < 0.05f && wifiUp && now >= bannerUntil && replyLines.empty();
  anim.update(dt, calm, state == ST_THINK && curStyle() < 0.5f, state == ST_IDLE && aSleep < 0.05f,
              !(state == ST_IDLE && aSleep < 0.05f));   // full-size ball for everything but plain idle

  // glance + blink
  if (now > nextGlance) {
    static const float gx[] = {0, -1, 1, 0.5f, -0.6f, 0}, gy[] = {0, 0.2f, -0.2f, 0.6f, -0.4f, 0};
    int i = random(6); lookTX = gx[i]; lookTY = gy[i];
    nextGlance = now + 1500 + random(3500);
  }
  float tx = lookTX, ty = lookTY;
  if (state == ST_THINK) { tx = 0; ty = 0; }          // head pitch (anim.h) does the look-up
  if (state == ST_IDLE && anim.pose.gaze) { tx = anim.pose.gx; ty = anim.pose.gy; }
  if (state == ST_LISTEN || state == ST_TALK) { tx = 0; ty = state == ST_LISTEN ? -0.15f : 0; }
  lookX = approach(lookX, tx, 9, dt); lookY = approach(lookY, ty, 9, dt);
  if (now > nextBlink) {
    blinkStart = now;
    nextBlink = random(100) < 22 ? now + 280 : now + 2500 + random(3000);   // sometimes a double blink
  }
  float open = 1;
  uint32_t bt = now - blinkStart; if (bt < 160) open = fabsf(bt - 80) / 80.0f;
  float mt = morphT(); if (mt < 1) open *= 1 - 0.9f * sinf(mt * PI);
  if (state == ST_THINK) open *= 0.85f;

  FaceFrame f;
  f.t = now / 1000.0f;
  f.style = curStyle(); f.primary = curPrimary(); f.accent = curAccent();
  f.eyeOpen = open; f.widen = aWiden; f.lookX = lookX; f.lookY = lookY;
  f.compact = aCompact; f.listen = aListen; f.level = audioLevel(); f.think = aThink; f.sleep = aSleep;
  bool talking = state == ST_TALK && now + (REPLY_HOLD_MS - 1000) < talkEnd;
  float tt = (now - talkStart) / 1000.0f;
  f.mouth = talking ? (0.5f + 0.5f * sinf(tt * 18)) * (0.6f + 0.4f * sinf(tt * 5.3f)) : 0;
  f.mouthMode = state == ST_LISTEN ? MOUTH_LISTEN : state == ST_THINK ? MOUTH_THINK : talking ? MOUTH_TALK
              : aSleep > 0.5f ? MOUTH_SLEEP : MOUTH_IDLE;
  f.icon = aSleep > 0.5f ? (!wifiUp ? ICON_WIFI : ICON_ALERT) : ICON_NONE;
  if (now < bannerUntil) { f.banner = BOTS[bot].name; f.bannerAlpha = fminf(1, (bannerUntil - now) / 400.0f); }
  if (toast.length() && (state == ST_THINK || state == ST_ERROR)) f.toast = toast.c_str();
  if (!wifiUp && state != ST_TALK) f.toast = "No WiFi";
  if (!replyLines.empty()) {
    f.lines = &replyLines; f.textAlpha = aText;
    float sc = (now - talkStart - 1500) / 1000.0f * 22.0f;
    f.scrollY = now < talkStart + 1500 ? 0 : fminf(sc, maxScroll());
  }
  f.pose = anim.pose;
  uint32_t t0 = millis();
  render(f);
  frameMsSum += millis() - t0; frameCount++;
  if (now - statsAt > 30000) {   // cheap Serial heartbeat so frame cost can be checked on the real board
    statsAt = now;
    if (frameCount) Serial.printf("[gfx] %u frames, avg render %.1f ms, bands pushed/frame %.1f of %d\n", (unsigned)frameCount, (float)frameMsSum / frameCount, (float)pushedBands / frameCount, (240 + bandH - 1) / bandH);
    frameMsSum = frameCount = pushedBands = 0;
  }
}
