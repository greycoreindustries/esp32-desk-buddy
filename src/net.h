// Network task (runs on core 0 so the face keeps animating):
//  - speech-to-text upload, webhook POST to the selected bot
//  - polls the ntfy reply topic and hands replies to the UI
#pragma once
#include <Arduino.h>
#include "audio.h"

enum NetEventType : uint8_t { EV_WIFI_DOWN, EV_WIFI_UP, EV_HEARD, EV_SENT, EV_REPLY, EV_ERROR };
struct NetEvent {
  NetEventType type;
  char bot[24];      // bot id (EV_REPLY: from the ntfy Title)
  char* text;        // heap string, receiver must free() (may be nullptr)
};

void netBegin();
// Live speech upload: netStreamBegin() when the hold starts (the net task opens the
// TLS connection and drains the audio ring while you talk), netStreamFinish() on
// release (send the rest, read the transcript, forward it to the bot),
// netStreamAbort() to drop it (clip too short, or an error already showed).
bool netStreamBegin(int botIndex);
void netStreamFinish();
void netStreamAbort();
bool netSendText(int botIndex, const char* text);
bool netPollEvent(NetEvent& ev);   // non-blocking, call from loop()
bool netBusy();
