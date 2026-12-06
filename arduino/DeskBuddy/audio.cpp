#include "audio.h"
#include "config.h"
#include "stream_util.h"
#include <driver/i2s.h>

static const i2s_port_t I2S_PORT = I2S_NUM_0;
static bool g_on = false;          // appending samples to the ring
static bool g_active = false;      // button-down capture session open
static bool g_full = false;        // length limit reached
static float g_level = 0;
static int32_t g_raw[512];
static float g_dc = 0;
static float g_recPeak = 0; static double g_recSq = 0; static uint32_t g_recN = 0;

// One ring buffer, allocated at boot before any TLS runs (so it never
// fragments the heap the HTTPS upload needs). Replaces the old 40 KB pool.
static PcmRing g_ring;
static uint8_t* g_ringBuf = nullptr;
static uint32_t g_maxBytes = 0;
static bool g_half = false; static float g_acc = 0;   // 16 kHz -> 8 kHz pair averaging

void audioBegin() {
  if (!g_ringBuf) {
    uint32_t want = psramFound() ? STREAM_RING_BYTES_PSRAM : STREAM_RING_BYTES;
    if (psramFound()) g_ringBuf = (uint8_t*)ps_malloc(want);
    if (!g_ringBuf) g_ringBuf = (uint8_t*)malloc(want = STREAM_RING_BYTES);
    if (g_ringBuf) ring_init(&g_ring, g_ringBuf, want);
    Serial.printf("[mic] stream ring %u bytes (%.1f s), max clip %d s\n", g_ringBuf ? (unsigned)want : 0u, want / 2.0f / REC_SAMPLE_RATE, MIC_MAX_SECONDS);
  }
  i2s_config_t cfg = {};
  cfg.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX);
  cfg.sample_rate = MIC_SAMPLE_RATE;
  cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
  cfg.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;  // read both slots; pick the live one (core 2.0.x can swap L/R)
  cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  cfg.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
  cfg.dma_buf_count = 8;
  cfg.dma_buf_len = 512;
  cfg.use_apll = false;
  i2s_pin_config_t pins = {};
  pins.mck_io_num = I2S_PIN_NO_CHANGE;
  pins.bck_io_num = PIN_MIC_SCK;
  pins.ws_io_num = PIN_MIC_WS;
  pins.data_out_num = I2S_PIN_NO_CHANGE;
  pins.data_in_num = PIN_MIC_SD;
  if (i2s_driver_install(I2S_PORT, &cfg, 0, nullptr) != ESP_OK) { Serial.println("[mic] i2s install failed"); return; }
  i2s_set_pin(I2S_PORT, &pins);
  i2s_zero_dma_buffer(I2S_PORT);
}

float audioMaxSeconds() { return g_ringBuf ? (float)MIC_MAX_SECONDS : 0.0f; }

void audioStart() {
  audioCancel();
  if (!g_ringBuf) return;
  ring_reset(&g_ring);           // safe: the net task only touches the ring while a stream job runs
  g_maxBytes = (uint32_t)MIC_MAX_SECONDS * REC_SAMPLE_RATE * 2;
  // drain stale DMA data
  size_t got; while (i2s_read(I2S_PORT, g_raw, sizeof(g_raw), &got, 0) == ESP_OK && got > 0) {}
  g_recPeak = 0; g_recSq = 0; g_recN = 0; g_half = false; g_full = false;
  g_active = true; g_on = true;
}

static int   g_slot = -1;          // which I2S slot carries the mic (0/1), auto-detected
static double g_slotE[2] = {0, 0};

void audioPump() {
  size_t got = 0;
  float peak = 0;
  bool any = false;
  while (i2s_read(I2S_PORT, g_raw, sizeof(g_raw), &got, 0) == ESP_OK && got > 0) {
    any = true;
    int n = got / 4;
    {                                       // keep tracking which slot is live (decaying energy)
      double e0 = 0, e1 = 0;
      for (int i = 0; i + 1 < n; i += 2) { e0 += fabs((double)(g_raw[i] >> 16)); e1 += fabs((double)(g_raw[i + 1] >> 16)); }
      g_slotE[0] = g_slotE[0] * 0.95 + e0; g_slotE[1] = g_slotE[1] * 0.95 + e1;
      int want = g_slotE[1] > g_slotE[0] * 1.5 ? 1 : (g_slotE[0] > g_slotE[1] * 1.5 ? 0 : (g_slot < 0 ? 0 : g_slot));
      if (want != g_slot) { g_slot = want; Serial.printf("[mic] using I2S slot %d\n", g_slot); }
    }
    for (int i = g_slot; i < n; i += 2) {
      float x = (float)(g_raw[i] >> MIC_GAIN_SHIFT);
      g_dc += (x - g_dc) * 0.001f;           // remove DC offset
      float y = x - g_dc;
      if (y > 32767) y = 32767; if (y < -32768) y = -32768;
      float a = fabsf(y) / 32768.0f; if (a > peak) peak = a;
      if (g_on) {
        if (fabsf(y) > g_recPeak) g_recPeak = fabsf(y);
        g_recSq += (double)y * y; g_recN++;
        int16_t out; bool have = false;
        if (REC_SAMPLE_RATE == MIC_SAMPLE_RATE) { out = (int16_t)y; have = true; }
        else {   // average pairs: 16 kHz -> 8 kHz
          if (!g_half) { g_acc = y; g_half = true; }
          else { g_half = false; out = (int16_t)((g_acc + y) * 0.5f); have = true; }
        }
        if (have) {
          if (g_ring.hp >= g_maxBytes) { g_on = false; g_full = true; }   // length limit
          else ring_push16(&g_ring, out);
        }
      }
    }
    if (g_ringBuf) ring_publish(&g_ring);
  }
  if (any) {
    float target = fminf(1.0f, sqrtf(peak) * 1.4f);
    g_level += (target - g_level) * (target > g_level ? 0.6f : 0.15f);
  } else {
    g_level *= 0.92f;
  }
}

uint32_t audioStop() {
  g_on = false; g_active = false; g_full = false;
  if (g_ringBuf) ring_publish(&g_ring);
  if (g_recN) Serial.printf("[mic] level: peak %.0f, rms %.0f (of 32767), slot %d, raw energy L/R %.0f / %.0f\n", g_recPeak, sqrt(g_recSq / g_recN), g_slot, g_slotE[0], g_slotE[1]);
  g_recN = 0;
  return g_ringBuf ? g_ring.hp : 0;
}
void audioCancel() { g_on = false; g_active = false; g_full = false; }
bool audioRecording() { return g_active; }
bool audioFull() { return g_active && g_full; }
float audioLevel() { return g_level; }

uint32_t audioRingAvail() { return g_ringBuf ? ring_available(&g_ring) : 0; }
int audioRingRead(uint8_t* dst, uint32_t maxBytes, bool allowSkip, uint32_t* got) {
  if (!g_ringBuf) { *got = 0; return 0; }
  return ring_read(&g_ring, dst, maxBytes, allowSkip ? 1 : 0, got);
}
uint32_t audioRingLost() { return g_ringBuf ? g_ring.lost : 0; }
