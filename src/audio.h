// INMP441 capture for streaming STT: 16-bit mono PCM goes into a small ring
// buffer (audioPump, core 1); the net task drains it onto the open TLS
// connection while the button is still held (core 0). No clip is stored, so
// recording length is limited by time (MIC_MAX_SECONDS), not by RAM.
#pragma once
#include <Arduino.h>

void audioBegin();
void audioStart();                       // begin capturing into the ring (resets it)
void audioPump();                        // call every loop; reads I2S, fills the ring, updates level
uint32_t audioStop();                    // stop capturing; returns total PCM bytes captured
void audioCancel();                      // stop capturing, discard
bool audioRecording();                   // between audioStart() and audioStop()/audioCancel()
bool audioFull();                        // hit the length limit (capture stopped by itself)
float audioLevel();                      // 0..1 smoothed mic level
float audioMaxSeconds();                 // 0 if the ring could not be allocated

// Consumer side (net task). See stream_util.h for the semantics.
uint32_t audioRingAvail();
int audioRingRead(uint8_t* dst, uint32_t maxBytes, bool allowSkip, uint32_t* got);   // 0 ok, -1 overrun
uint32_t audioRingLost();                // bytes skipped because the upload was not connected in time
