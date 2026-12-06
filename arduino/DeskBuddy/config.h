// =====================================================================
//  config.h  - pins, bots, timing. Safe to commit (no secrets here).
// =====================================================================
#pragma once

// Set by tools/export_arduino_ide.py so net.cpp uses the generated
// cert_bundle C array instead of PlatformIO's embed_files symbol.
#ifndef DESKBUDDY_ARDUINO_IDE
#define DESKBUDDY_ARDUINO_IDE 1
#endif
#include <stdint.h>

#if __has_include("secrets.h")
  #include "secrets.h"
#else
  #warning "secrets.h not found - using secrets.example.h placeholders. Copy secrets.example.h to secrets.h in the same folder and fill in your keys."
  #include "secrets.example.h"
#endif

// Replaces PlatformIO's -DCORE_DEBUG_LEVEL=1 (Error). In the Arduino IDE,
// also set Tools → Core Debug Level → Error; the IDE applies that flag
// before any sketch header, so this only takes effect if it was unset.
#ifndef CORE_DEBUG_LEVEL
#define CORE_DEBUG_LEVEL 1
#endif

// ---------------- Pins (ESP32-WROOM-32 / WROVER safe) -----------------
// GC9A01 240x240 round display on VSPI
#define PIN_TFT_SCLK   18
#define PIN_TFT_MOSI   23
#define PIN_TFT_CS      5
#define PIN_TFT_DC     21
#define PIN_TFT_RST     4
#define PIN_TFT_BL     -1    // -1 = module has no BL pin (backlight always on). Set to 22 if yours has one.
// INMP441 I2S MEMS microphone (L/R pin -> GND = left channel)
#define PIN_MIC_SCK    26   // BCLK
#define PIN_MIC_WS     25   // LRCLK / WS
#define PIN_MIC_SD     33   // data out of the mic
// Momentary button between GPIO and GND (internal pull-up)
#define PIN_BUTTON     27

// ---------------- Device ----------------------------------------------
#define DEVICE_NAME       "desk-buddy"
#define WIFI_AP_NAME      "DeskBuddy-Setup"   // setup portal access point
#define TFT_BRIGHTNESS    200                 // 0-255
#define SPI_FREQ_HZ       40000000

// ---------------- Audio -----------------------------------------------
#define MIC_SAMPLE_RATE   16000
#define MIC_MAX_SECONDS   30         // streamed while you hold: limited by time, not RAM
#define MIC_GAIN_SHIFT    13         // 32-bit I2S sample >> this = 16-bit PCM (lower = louder)
// The mic fills a small ring buffer; the net task uploads it live over TLS (stream_util.h).
#define STREAM_RING_BYTES        (24 * 1024)  // no PSRAM: 1.5 s at 8 kHz. Covers the TLS connect while you start talking
#define STREAM_RING_BYTES_PSRAM  (64 * 1024)  // with PSRAM: 2 s at 16 kHz
#define STT_WAV_STREAM_SIZE      0xFFFFFFFFu  // WAV "data size" for a stream of unknown length (0x7FFFFFFF also works)
#define REC_SAMPLE_RATE   (psramFound() ? MIC_SAMPLE_RATE : MIC_SAMPLE_RATE / 2) // 8 kHz without PSRAM doubles record time; Whisper handles it fine

// ---------------- Button timing (ms) ----------------------------------
#define BTN_DEBOUNCE_MS   25
#define BTN_HOLD_MS       400   // hold longer than this = talk
#define BTN_DOUBLE_MS     320   // second click within this = double click
#define BTN_BOOT_SETUP_MS 2000  // hold this long at power-on = WiFi setup portal

// ---------------- Reply polling (ms) ----------------------------------
#define POLL_FAST_MS      2500   // while waiting for a reply
#define POLL_SLOW_MS      20000  // otherwise (bots can message any time)
#define REPLY_WAIT_MS     180000 // stop "thinking" after 3 min without reply
#define REPLY_HOLD_MS     20000  // after a reply finishes scrolling, keep it on screen this long

// ---------------- Bots ------------------------------------------------
enum FaceStyle : uint8_t {
  FACE_MINIMAL = 0,   // solid blue ball + slanted capsule eyes (Grok Bot)
  FACE_CRT     = 1,   // retro-future scanline visor (Greycore Content)
};

struct BotConfig {
  const char* id;          // must equal the ntfy Title the bot replies with
  const char* name;        // shown on screen when switching
  const char* webhookUrl;  // Grok Bot routine webhook
  const char* senderKey;   // Bearer token (from secrets.h)
  FaceStyle   style;
  uint32_t    primary;     // 0xRRGGBB  main face colour
  uint32_t    accent;      // 0xRRGGBB  rings, spinner, highlights
};

#ifndef GROKBOT_ACCENT
#define GROKBOT_ACCENT 0xB3DEFF   // light rim / halo on the #2B91FF ball
#endif

// Add more bots here: {id, name, webhook URL, key, style, primary, accent}
static const BotConfig BOTS[] = {
  { "grokbot",  "Grok Bot",
    GROKBOT_WEBHOOK_URL,
    GROKBOT_SENDER_KEY,  FACE_MINIMAL, 0x2B91FF, GROKBOT_ACCENT },
  { "greycore", "Greycore Content",
    GREYCORE_WEBHOOK_URL,
    GREYCORE_SENDER_KEY, FACE_CRT,     0xFFB000, 0xFF7A00 },
};
static const int NUM_BOTS = sizeof(BOTS) / sizeof(BOTS[0]);
