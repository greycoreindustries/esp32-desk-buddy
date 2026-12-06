// Streaming helpers shared by audio.cpp (producer, core 1) and net.cpp
// (consumer, core 0). Plain C so tools/test_stream_util.c can test it on a PC.
//
//  * PcmRing: single-producer / single-consumer byte ring. The producer never
//    blocks: when the consumer falls behind, the oldest audio is overwritten.
//    The consumer detects that (before and after copying) so it can either
//    skip ahead (before the upload is connected) or report an overrun.
//  * su_chunk_frame / su_chunk_end: HTTP/1.1 "Transfer-Encoding: chunked".
//  * su_wav_header: 44-byte PCM WAV header; use 0xFFFFFFFF as the data size
//    for a stream of unknown length (what ffmpeg itself writes to pipes).
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SU_RING_SLACK 4096u    // consumer stays this far from the overwrite point when it skips ahead

typedef struct {
  uint8_t* buf;
  uint32_t n;       // ring size in bytes (even)
  uint32_t hp;      // producer-private total bytes written
  uint32_t head;    // published total (atomic)
  uint32_t tail;    // consumer-private total bytes consumed
  uint32_t lost;    // bytes the consumer skipped (producer lapped it before connect)
} PcmRing;

static inline void ring_reset(PcmRing* r) {   // only while no consumer is running
  r->hp = 0; r->tail = 0; r->lost = 0;
  __atomic_store_n(&r->head, 0u, __ATOMIC_RELEASE);
}
static inline void ring_init(PcmRing* r, uint8_t* buf, uint32_t n) {
  r->buf = buf; r->n = n & ~1u; ring_reset(r);
}
// producer ---------------------------------------------------------------
static inline void ring_push16(PcmRing* r, int16_t v) {
  uint32_t pos = r->hp % r->n;               // hp and n are even, so the 2 bytes never straddle the end
  memcpy(r->buf + pos, &v, 2);
  r->hp += 2;
}
static inline void ring_publish(PcmRing* r) { __atomic_store_n(&r->head, r->hp, __ATOMIC_RELEASE); }
// consumer ---------------------------------------------------------------
static inline uint32_t ring_available(PcmRing* r) {
  uint32_t a = __atomic_load_n(&r->head, __ATOMIC_ACQUIRE) - r->tail;
  return a > r->n ? r->n : a;
}
// Copies up to maxn bytes into dst. Returns 0 = ok (*got may be 0), -1 = the
// producer overwrote data we had not read yet (only when !allowSkip).
static inline int ring_read(PcmRing* r, uint8_t* dst, uint32_t maxn, int allowSkip, uint32_t* got) {
  *got = 0;
  uint32_t h = __atomic_load_n(&r->head, __ATOMIC_ACQUIRE);
  uint32_t t = r->tail;
  uint32_t avail = h - t;
  if (avail > r->n - SU_RING_SLACK) {
    if (allowSkip) { uint32_t nt = h - (r->n - SU_RING_SLACK); r->lost += nt - t; t = nt; r->tail = t; avail = h - t; }
    else if (avail > r->n) return -1;
  }
  uint32_t n = avail < maxn ? avail : maxn;
  n &= ~1u;
  if (!n) return 0;
  uint32_t pos = t % r->n, first = r->n - pos;
  if (first > n) first = n;
  memcpy(dst, r->buf + pos, first);
  if (n > first) memcpy(dst + first, r->buf, n - first);
  uint32_t h2 = __atomic_load_n(&r->head, __ATOMIC_ACQUIRE);
  if (h2 - t > r->n) {                       // producer lapped us while copying: bytes may be torn
    if (allowSkip) { r->lost += n; r->tail = t + n; return 0; }
    return -1;
  }
  r->tail = t + n; *got = n;
  return 0;
}

// HTTP chunked encoding -------------------------------------------------
#define SU_CHUNK_HDR 10u   // room before the payload for "FFFFFFFF\r\n"
// Payload (n bytes) sits at buf[SU_CHUNK_HDR]; buf needs SU_CHUNK_HDR + n + 2 (+5 for su_chunk_end) bytes.
// Writes the size line in front and CRLF behind; returns the start of the framed chunk.
static inline uint8_t* su_chunk_frame(uint8_t* buf, uint32_t n, uint32_t* total) {
  char hex[8]; int hl = 0;
  uint32_t v = n;
  do { hex[hl++] = "0123456789ABCDEF"[v & 15]; v >>= 4; } while (v);
  uint8_t* s = buf + SU_CHUNK_HDR - (hl + 2);
  for (int i = 0; i < hl; i++) s[i] = (uint8_t)hex[hl - 1 - i];
  s[hl] = '\r'; s[hl + 1] = '\n';
  buf[SU_CHUNK_HDR + n] = '\r'; buf[SU_CHUNK_HDR + n + 1] = '\n';
  *total = (uint32_t)(hl + 2) + n + 2;
  return s;
}
// Appends the terminating zero-length chunk after a framed chunk; returns new total.
static inline uint32_t su_chunk_end(uint8_t* framedStart, uint32_t total) {
  memcpy(framedStart + total, "0\r\n\r\n", 5);
  return total + 5;
}

// 44-byte PCM mono 16-bit WAV header. dataBytes == 0xFFFFFFFF -> unknown length.
static inline void su_wav_header(uint8_t* h, uint32_t sampleRate, uint32_t dataBytes) {
  uint32_t riff = dataBytes == 0xFFFFFFFFu ? 0xFFFFFFFFu : 36u + dataBytes;
  uint32_t byteRate = sampleRate * 2;
#define SU_W32(o, v) do { uint32_t x_ = (v); h[o] = x_; h[o + 1] = x_ >> 8; h[o + 2] = x_ >> 16; h[o + 3] = x_ >> 24; } while (0)
#define SU_W16(o, v) do { uint16_t x_ = (v); h[o] = x_; h[o + 1] = x_ >> 8; } while (0)
  memcpy(h, "RIFF", 4); SU_W32(4, riff); memcpy(h + 8, "WAVEfmt ", 8);
  SU_W32(16, 16); SU_W16(20, 1); SU_W16(22, 1); SU_W32(24, sampleRate); SU_W32(28, byteRate);
  SU_W16(32, 2); SU_W16(34, 16); memcpy(h + 36, "data", 4); SU_W32(40, dataBytes);
#undef SU_W32
#undef SU_W16
}

#ifdef __cplusplus
}
#endif
