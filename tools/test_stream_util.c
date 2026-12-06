// Host test for stream_util.h: ring integrity under a racing producer,
// overrun detection, chunk framing and WAV header. Build: gcc -O2 -pthread
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <unistd.h>
#include "stream_util.h"

static PcmRing R; static uint8_t store[24 * 1024];
static volatile int prodDone;
static int fails;
#define CHECK(c, ...) do { if (!(c)) { printf("FAIL: " __VA_ARGS__); printf("\n"); fails++; } } while (0)

typedef struct { uint32_t samples; uint32_t perBatch; int usleepEvery; } ProdArg;
static void* producer(void* p) {
  ProdArg* a = p; uint16_t v = 0;
  for (uint32_t i = 0; i < a->samples; i++) {
    ring_push16(&R, (int16_t)v++);
    if ((i % a->perBatch) == a->perBatch - 1) { ring_publish(&R); if (a->usleepEvery) usleep(a->usleepEvery); }
  }
  ring_publish(&R); prodDone = 1; return NULL;
}

// consumer: verifies the stream is a gap-free counter, except for allowed skip at the start
static int run_stream(uint32_t samples, int consumerDelayUs, int skipFirstMs, uint32_t* lostOut, uint32_t* gotOut) {
  ring_init(&R, store, sizeof store); prodDone = 0;
  ProdArg a = { samples, 128, 100 };   // 128 samples (256 B) per batch, 100 us apart -> ~2.5 MB/s, way faster than real 16 KB/s
  pthread_t th; pthread_create(&th, NULL, producer, &a);
  if (skipFirstMs) usleep(skipFirstMs * 1000);           // "connect in progress": consumer not reading yet
  uint8_t buf[2048]; uint32_t total = 0; int allowSkip = 1; int bad = 0; int havePrev = 0; uint16_t prev = 0;
  for (;;) {
    int done = prodDone;
    uint32_t got;
    int rc = ring_read(&R, buf, sizeof buf, allowSkip, &got);
    if (rc) { bad = -1; break; }
    if (got) {
      allowSkip = 0;
      for (uint32_t i = 0; i < got; i += 2) {
        uint16_t v = buf[i] | (buf[i + 1] << 8);
        if (havePrev && (uint16_t)(prev + 1) != v) { bad = -2; }
        prev = v; havePrev = 1;
      }
      total += got;
      if (consumerDelayUs) usleep(consumerDelayUs);
    } else if (done && ring_available(&R) == 0) break;
  }
  pthread_join(th, NULL);
  *lostOut = R.lost; *gotOut = total;
  return bad;
}

int main(void) {
  uint32_t lost, got;
  // 1. fast consumer: every byte, in order, nothing lost
  int r = run_stream(200000, 0, 0, &lost, &got);
  CHECK(r == 0 && lost == 0 && got == 400000, "fast consumer r=%d lost=%u got=%u", r, lost, got);
  printf("1 fast consumer: ok=%d got=%u lost=%u\n", r == 0, got, lost);
  // 2. consumer starts late (connect in progress): leading data skipped, rest contiguous
  r = run_stream(200000, 0, 150, &lost, &got);
  CHECK(r == 0 && lost > 0 && lost + got == 400000, "late start r=%d lost=%u got=%u", r, lost, got);
  printf("2 late start: ok=%d got=%u lost(skipped lead)=%u total=%u\n", r == 0, got, lost, lost + got);
  // 3. consumer much too slow mid-stream: overrun must be reported, never torn data
  r = run_stream(400000, 3000, 0, &lost, &got);
  CHECK(r == -1, "slow consumer should overrun, r=%d", r);
  printf("3 slow consumer: overrun reported=%d (got %u bytes first)\n", r == -1, got);
  // 4. wrap-around single-threaded exactness
  ring_init(&R, store, 16); uint8_t b[16]; uint32_t g;
  for (int i = 0; i < 6; i++) ring_push16(&R, (int16_t)(100 + i)); ring_publish(&R);   // 12 bytes
  ring_read(&R, b, 8, 0, &g);                                    // consume 4 samples
  for (int i = 6; i < 10; i++) ring_push16(&R, (int16_t)(100 + i)); ring_publish(&R);   // wraps
  ring_read(&R, b, 16, 0, &g);
  int ok = g == 12; for (uint32_t i = 0; ok && i < g / 2; i++) ok = ((int16_t*)b)[i] == 104 + (int)i;
  CHECK(ok, "wrap read g=%u", g); printf("4 wrap-around: ok=%d\n", ok);
  // 5. chunk framing (sizes 1, 15, 16, 255, 2048)
  static uint8_t cb[SU_CHUNK_HDR + 2048 + 16];
  uint32_t sizes[] = {1, 15, 16, 255, 2048};
  for (int s = 0; s < 5; s++) {
    uint32_t n = sizes[s]; for (uint32_t i = 0; i < n; i++) cb[SU_CHUNK_HDR + i] = (uint8_t)(i * 7);
    uint32_t tot; uint8_t* st = su_chunk_frame(cb, n, &tot);
    char hdr[16]; snprintf(hdr, sizeof hdr, "%X\r\n", n);
    int good = memcmp(st, hdr, strlen(hdr)) == 0 && tot == strlen(hdr) + n + 2 && st[tot - 2] == '\r' && st[tot - 1] == '\n' && st[strlen(hdr)] == 0;
    good = good && !memcmp(st + strlen(hdr), cb + SU_CHUNK_HDR, n);
    CHECK(good, "frame %u", n);
  }
  { uint32_t tot; uint8_t* st = su_chunk_frame(cb, 3, &tot); tot = su_chunk_end(st, tot);
    CHECK(!memcmp(st + tot - 5, "0\r\n\r\n", 5), "terminator"); }
  printf("5 chunk framing: checked\n");
  // 6. dump a complete chunked body to a file for the python/ffmpeg verifier
  FILE* f = fopen("c_body.bin", "wb");
  const char* pre = "--B\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\nm\r\n--B\r\nContent-Disposition: form-data; name=\"file\"; filename=\"speech.wav\"\r\nContent-Type: audio/wav\r\n\r\n";
  static uint8_t big[SU_CHUNK_HDR + 2048 + 16]; uint32_t tot; uint8_t* st;
  memcpy(big + SU_CHUNK_HDR, pre, strlen(pre)); su_wav_header(big + SU_CHUNK_HDR + strlen(pre), 8000, 0xFFFFFFFFu);
  st = su_chunk_frame(big, strlen(pre) + 44, &tot); fwrite(st, 1, tot, f);
  FILE* g2 = fopen("c_pcm.raw", "wb");
  for (int c = 0; c < 40; c++) {                            // 40 chunks of 1000 bytes of a 440 Hz tone
    for (int i = 0; i < 500; i++) { int k = c * 500 + i; int16_t v = (int16_t)(8000 * __builtin_sin(2 * 3.14159265358979 * 440 * k / 8000.0)); memcpy(big + SU_CHUNK_HDR + 2 * i, &v, 2); }
    fwrite(big + SU_CHUNK_HDR, 1, 1000, g2);
    st = su_chunk_frame(big, 1000, &tot); fwrite(st, 1, tot, f);
  }
  const char* post = "\r\n--B--\r\n"; memcpy(big + SU_CHUNK_HDR, post, strlen(post));
  st = su_chunk_frame(big, strlen(post), &tot); tot = su_chunk_end(st, tot); fwrite(st, 1, tot, f);
  fclose(f); fclose(g2);
  printf(fails ? "RESULT: %d FAILURES\n" : "RESULT: all passed\n", fails);
  return fails != 0;
}
