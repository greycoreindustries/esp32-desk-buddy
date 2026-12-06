#include "net.h"
#include "audio.h"
#include "config.h"
#include "stream_util.h"
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <time.h>

#if defined(DESKBUDDY_ARDUINO_IDE)
// Arduino IDE cannot embed data/cert/x509_crt_bundle.bin; use the generated
// C array (see tools/export_arduino_ide.py) so HTTPS stays verified.
#include "cert_bundle.h"
#else
// Mozilla CA bundle embedded by platformio.ini (board_build.embed_files)
extern const uint8_t rootca_crt_bundle_start[] asm("_binary_data_cert_x509_crt_bundle_bin_start");
#endif

enum JobType : uint8_t { JOB_STREAM, JOB_TEXT };
struct Job { JobType type; int bot; char* text; };

static QueueHandle_t g_jobs, g_events;
static volatile bool g_busy = false;
static String g_since;                 // ntfy "since" cursor (message id or unix time)
static uint32_t g_awaitUntil = 0;      // poll fast until this millis()

static void post(NetEventType t, const char* bot = "", const char* text = nullptr) {
  NetEvent e{}; e.type = t;
  strlcpy(e.bot, bot ? bot : "", sizeof(e.bot));
  e.text = text ? strdup(text) : nullptr;
  if (xQueueSend(g_events, &e, 0) != pdTRUE && e.text) free(e.text);
}

static bool isPlaceholder(const char* s) { return !s || !*s || strncmp(s, "PASTE_", 6) == 0; }

// Google Trust Services roots (GTS Root R4 + R1, valid to 2036) for api.groq.com.
// The ESP32 core 2.0.x bundle check fails on Groq's cross-signed chain, so
// trust these roots directly; verification stays on.
static const char GTS_ROOTS[] =
"-----BEGIN CERTIFICATE-----\n"
"MIICCTCCAY6gAwIBAgINAgPlwGjvYxqccpBQUjAKBggqhkjOPQQDAzBHMQswCQYD\n"
"VQQGEwJVUzEiMCAGA1UEChMZR29vZ2xlIFRydXN0IFNlcnZpY2VzIExMQzEUMBIG\n"
"A1UEAxMLR1RTIFJvb3QgUjQwHhcNMTYwNjIyMDAwMDAwWhcNMzYwNjIyMDAwMDAw\n"
"WjBHMQswCQYDVQQGEwJVUzEiMCAGA1UEChMZR29vZ2xlIFRydXN0IFNlcnZpY2Vz\n"
"IExMQzEUMBIGA1UEAxMLR1RTIFJvb3QgUjQwdjAQBgcqhkjOPQIBBgUrgQQAIgNi\n"
"AATzdHOnaItgrkO4NcWBMHtLSZ37wWHO5t5GvWvVYRg1rkDdc/eJkTBa6zzuhXyi\n"
"QHY7qca4R9gq55KRanPpsXI5nymfopjTX15YhmUPoYRlBtHci8nHc8iMai/lxKvR\n"
"HYqjQjBAMA4GA1UdDwEB/wQEAwIBhjAPBgNVHRMBAf8EBTADAQH/MB0GA1UdDgQW\n"
"BBSATNbrdP9JNqPV2Py1PsVq8JQdjDAKBggqhkjOPQQDAwNpADBmAjEA6ED/g94D\n"
"9J+uHXqnLrmvT/aDHQ4thQEd0dlq7A/Cr8deVl5c1RxYIigL9zC2L7F8AjEA8GE8\n"
"p/SgguMh1YQdc4acLa/KNJvxn7kjNuK8YAOdgLOaVsjh4rsUecrNIdSUtUlD\n"
"-----END CERTIFICATE-----\n"
"-----BEGIN CERTIFICATE-----\n"
"MIIFVzCCAz+gAwIBAgINAgPlk28xsBNJiGuiFzANBgkqhkiG9w0BAQwFADBHMQsw\n"
"CQYDVQQGEwJVUzEiMCAGA1UEChMZR29vZ2xlIFRydXN0IFNlcnZpY2VzIExMQzEU\n"
"MBIGA1UEAxMLR1RTIFJvb3QgUjEwHhcNMTYwNjIyMDAwMDAwWhcNMzYwNjIyMDAw\n"
"MDAwWjBHMQswCQYDVQQGEwJVUzEiMCAGA1UEChMZR29vZ2xlIFRydXN0IFNlcnZp\n"
"Y2VzIExMQzEUMBIGA1UEAxMLR1RTIFJvb3QgUjEwggIiMA0GCSqGSIb3DQEBAQUA\n"
"A4ICDwAwggIKAoICAQC2EQKLHuOhd5s73L+UPreVp0A8of2C+X0yBoJx9vaMf/vo\n"
"27xqLpeXo4xL+Sv2sfnOhB2x+cWX3u+58qPpvBKJXqeqUqv4IyfLpLGcY9vXmX7w\n"
"Cl7raKb0xlpHDU0QM+NOsROjyBhsS+z8CZDfnWQpJSMHobTSPS5g4M/SCYe7zUjw\n"
"TcLCeoiKu7rPWRnWr4+wB7CeMfGCwcDfLqZtbBkOtdh+JhpFAz2weaSUKK0Pfybl\n"
"qAj+lug8aJRT7oM6iCsVlgmy4HqMLnXWnOunVmSPlk9orj2XwoSPwLxAwAtcvfaH\n"
"szVsrBhQf4TgTM2S0yDpM7xSma8ytSmzJSq0SPly4cpk9+aCEI3oncKKiPo4Zor8\n"
"Y/kB+Xj9e1x3+naH+uzfsQ55lVe0vSbv1gHR6xYKu44LtcXFilWr06zqkUspzBmk\n"
"MiVOKvFlRNACzqrOSbTqn3yDsEB750Orp2yjj32JgfpMpf/VjsPOS+C12LOORc92\n"
"wO1AK/1TD7Cn1TsNsYqiA94xrcx36m97PtbfkSIS5r762DL8EGMUUXLeXdYWk70p\n"
"aDPvOmbsB4om3xPXV2V4J95eSRQAogB/mqghtqmxlbCluQ0WEdrHbEg8QOB+DVrN\n"
"VjzRlwW5y0vtOUucxD/SVRNuJLDWcfr0wbrM7Rv1/oFB2ACYPTrIrnqYNxgFlQID\n"
"AQABo0IwQDAOBgNVHQ8BAf8EBAMCAYYwDwYDVR0TAQH/BAUwAwEB/zAdBgNVHQ4E\n"
"FgQU5K8rJnEaK0gnhS9SZizv8IkTcT4wDQYJKoZIhvcNAQEMBQADggIBAJ+qQibb\n"
"C5u+/x6Wki4+omVKapi6Ist9wTrYggoGxval3sBOh2Z5ofmmWJyq+bXmYOfg6LEe\n"
"QkEzCzc9zolwFcq1JKjPa7XSQCGYzyI0zzvFIoTgxQ6KfF2I5DUkzps+GlQebtuy\n"
"h6f88/qBVRRiClmpIgUxPoLW7ttXNLwzldMXG+gnoot7TiYaelpkttGsN/H9oPM4\n"
"7HLwEXWdyzRSjeZ2axfG34arJ45JK3VmgRAhpuo+9K4l/3wV3s6MJT/KYnAK9y8J\n"
"ZgfIPxz88NtFMN9iiMG1D53Dn0reWVlHxYciNuaCp+0KueIHoI17eko8cdLiA6Ef\n"
"MgfdG+RCzgwARWGAtQsgWSl4vflVy2PFPEz0tv/bal8xa5meLMFrUKTX5hgUvYU/\n"
"Z6tGn6D/Qqc6f1zLXbBwHSs09dR2CQzreExZBfMzQsNhFRAbd03OIozUhfJFfbdT\n"
"6u9AWpQKXCBfTkBdYiJ23//OYb2MI3jSNwLgjt7RETeJ9r/tSQdirpLsQBqvFAnZ\n"
"0E6yove+7u7Y/9waLd64NnHi/Hm3lCXRSHNboTXns5lndcEZOitHTtNCjv0xyBZm\n"
"2tIMPNuzjsmhDYAPexZ3FL//2wmUspO8IFgV6dtxQ/PeEMMA3KgqlbbC1j+Qa3bb\n"
"bP6MvPJwNQzcmRk13NfIRmPVNnGuV/u3gm3c\n"
"-----END CERTIFICATE-----\n";

static void secureClient(WiFiClientSecure& c) {
  c.setCACertBundle(rootca_crt_bundle_start);
  c.setTimeout(20);   // seconds
}

// Split "https://host[:port]/path" into parts
static bool splitUrl(const String& url, String& host, uint16_t& port, String& path) {
  if (!url.startsWith("https://")) return false;
  String rest = url.substring(8);
  int sl = rest.indexOf('/');
  String hp = sl < 0 ? rest : rest.substring(0, sl);
  path = sl < 0 ? "/" : rest.substring(sl);
  int co = hp.indexOf(':');
  host = co < 0 ? hp : hp.substring(0, co);
  port = co < 0 ? 443 : hp.substring(co + 1).toInt();
  return true;
}

// ---- live speech upload ---------------------------------------------
// Control flags: written by loop() on core 1, read by the net task on core 0.
static volatile bool g_sFinish = false;   // button released, send what is left
static volatile bool g_sCancel = false;   // drop the upload
enum StreamResult : uint8_t { SR_OK, SR_ERR, SR_CANCEL };

#define STREAM_CHUNK_BYTES 2048           // payload per HTTP chunk / TLS write
#define STREAM_MIN_SEND    1024           // wait for this much audio before writing (64 ms at 8 kHz)
static uint8_t g_chunkBuf[SU_CHUNK_HDR + STREAM_CHUNK_BYTES + 16];

static bool writeAll(WiFiClientSecure& c, const uint8_t* p, size_t n) {
  size_t off = 0; uint32_t t0 = millis();
  while (off < n) {
    size_t w = c.write(p + off, n - off);
    if (w == 0) { if (!c.connected() || millis() - t0 > 10000) return false; vTaskDelay(2); continue; }
    off += w; t0 = millis();
  }
  return true;
}

static void logTlsError(WiFiClientSecure& c, const char* what) {
  char e[100] = ""; c.lastError(e, sizeof(e));
  Serial.printf("[stt] %s: %s\n", what, e);
}

// Streams the microphone to an OpenAI-compatible /v1/audio/transcriptions endpoint
// while the button is held. Request body = multipart/form-data sent with
// "Transfer-Encoding: chunked" (length unknown), WAV header with a placeholder size.
static StreamResult streamTranscribe(String& out, String& err) {
  if (isPlaceholder(STT_API_KEY)) { err = "Set STT key"; return SR_ERR; }
  String host, path; uint16_t port;
  if (!splitUrl(STT_URL, host, port, path)) { err = "Bad STT_URL"; return SR_ERR; }
  WiFiClientSecure c; secureClient(c);
  if (host.endsWith("groq.com")) c.setCACert(GTS_ROOTS);
  uint32_t t0 = millis();
  Serial.printf("[stt] connecting to %s, %u bytes already buffered, free heap %u, largest block %u\n",
                host.c_str(), (unsigned)audioRingAvail(), ESP.getFreeHeap(), heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
  if (!c.connect(host.c_str(), port)) {
    logTlsError(c, ("connect to " + host + " failed").c_str());
    err = "STT connect failed"; return SR_ERR;
  }
  if (g_sCancel) { c.stop(); Serial.println("[stt] cancelled while connecting"); return SR_CANCEL; }
  Serial.printf("[stt] connected in %lu ms, %u bytes buffered, free heap %u, largest block %u\n",
                (unsigned long)(millis() - t0), (unsigned)audioRingAvail(), ESP.getFreeHeap(), heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));

  const String B = "----deskbuddy7f3a";
  String pre;
  pre += "--" + B + "\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n" STT_MODEL "\r\n";
  if (strlen(STT_LANGUAGE)) pre += "--" + B + "\r\nContent-Disposition: form-data; name=\"language\"\r\n\r\n" STT_LANGUAGE "\r\n";
  pre += "--" + B + "\r\nContent-Disposition: form-data; name=\"response_format\"\r\n\r\njson\r\n";
  pre += "--" + B + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"speech.wav\"\r\nContent-Type: audio/wav\r\n\r\n";
  const String post = "\r\n--" + B + "--\r\n";
  if (pre.length() + 44 > STREAM_CHUNK_BYTES) { err = "STT form too big"; c.stop(); return SR_ERR; }

  // Headers, then chunk 1 = form fields + file-part header + WAV header
  if (c.printf("POST %s HTTP/1.1\r\nHost: %s\r\nAuthorization: Bearer %s\r\nContent-Type: multipart/form-data; boundary=%s\r\n"
               "Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n", path.c_str(), host.c_str(), STT_API_KEY, B.c_str()) == 0) {
    logTlsError(c, "header write failed"); err = "Upload failed"; return SR_ERR;
  }
  {
    uint8_t* d = g_chunkBuf + SU_CHUNK_HDR; uint32_t tot;
    memcpy(d, pre.c_str(), pre.length());
    su_wav_header(d + pre.length(), REC_SAMPLE_RATE, STT_WAV_STREAM_SIZE);
    uint8_t* s = su_chunk_frame(g_chunkBuf, pre.length() + 44, &tot);
    if (!writeAll(c, s, tot)) { logTlsError(c, "first chunk write failed"); err = "Upload failed"; return SR_ERR; }
  }

  // Stream PCM from the ring until the button is released and the ring is empty
  uint32_t sent = 0, tStream = millis();
  bool allowSkip = true, early = false;   // allowSkip: if the connect took longer than the ring holds, drop the oldest audio
  for (;;) {
    if (g_sCancel) { c.stop(); Serial.println("[stt] cancelled"); return SR_CANCEL; }
    if (millis() - tStream > (uint32_t)(MIC_MAX_SECONDS + 15) * 1000UL) { c.stop(); err = "Recording too long"; return SR_ERR; }
    bool fin = g_sFinish;                 // read before the ring: audio is complete once fin is true
    uint32_t avail = audioRingAvail();
    if (avail >= STREAM_MIN_SEND || (fin && avail)) {
      uint32_t got = 0;
      if (audioRingRead(g_chunkBuf + SU_CHUNK_HDR, STREAM_CHUNK_BYTES, allowSkip, &got) != 0) {
        Serial.printf("[stt] ring overrun after %u bytes (network too slow)\n", (unsigned)sent);
        c.stop(); err = "Network too slow"; return SR_ERR;
      }
      if (got) {
        allowSkip = false;
        uint32_t tot; uint8_t* s = su_chunk_frame(g_chunkBuf, got, &tot);
        if (!writeAll(c, s, tot)) { logTlsError(c, "upload failed"); c.stop(); err = "Upload failed"; return SR_ERR; }
        sent += got;
      }
      if (!c.connected() || c.available()) { early = true; break; }   // server answered (e.g. 401) before we finished
      continue;                           // keep draining without sleeping
    }
    if (fin) break;                       // released and ring drained
    if (!c.connected() || c.available()) { early = true; break; }
    vTaskDelay(pdMS_TO_TICKS(8));
  }
  if (!early) {                           // close the file part, the multipart body, and the chunked stream
    uint8_t* d = g_chunkBuf + SU_CHUNK_HDR; uint32_t tot;
    memcpy(d, post.c_str(), post.length());
    uint8_t* s = su_chunk_frame(g_chunkBuf, post.length(), &tot);
    tot = su_chunk_end(s, tot);
    if (!writeAll(c, s, tot)) { logTlsError(c, "closing write failed"); c.stop(); err = "Upload failed"; return SR_ERR; }
  }
  Serial.printf("[stt] sent %u bytes (%.1f s) in %lu ms%s, skipped %u lead bytes, free heap %u, largest block %u\n",
                (unsigned)sent, sent / 2.0f / REC_SAMPLE_RATE, (unsigned long)(millis() - tStream), early ? " (server replied early)" : "",
                (unsigned)audioRingLost(), ESP.getFreeHeap(), heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));

  // Response
  String status = c.readStringUntil('\n');
  int code = status.length() > 12 ? status.substring(9, 12).toInt() : 0;
  bool chunked = false;
  while (c.connected() || c.available()) {
    String line = c.readStringUntil('\n');
    if (line.equalsIgnoreCase("transfer-encoding: chunked\r")) chunked = true;
    if (line == "\r" || line.length() == 0) break;
  }
  String body;
  if (chunked) {
    while (true) { String sz = c.readStringUntil('\n'); long n = strtol(sz.c_str(), nullptr, 16); if (n <= 0) break;
      while (n > 0) { char buf[256]; int r = c.readBytes(buf, n > 256 ? 256 : n); if (r <= 0) break; body.concat(buf, r); n -= r; }
      c.readStringUntil('\n'); }
  } else { body = c.readString(); }
  c.stop();
  if (code != 200) { err = "STT error " + String(code); Serial.printf("[stt] %d %s\n", code, body.c_str()); return SR_ERR; }
  JsonDocument d;
  if (deserializeJson(d, body)) { err = "STT bad JSON"; return SR_ERR; }
  out = d["text"] | "";
  out.trim();
  if (!out.length()) { err = "Didn't catch that"; return SR_ERR; }
  return SR_OK;
}

static bool sendToBot(int bi, const String& text, String& err) {
  const BotConfig& b = BOTS[bi];
  if (isPlaceholder(b.senderKey)) { err = "Set sender key"; return false; }
  if (!b.webhookUrl || !*b.webhookUrl) { err = "No webhook URL"; return false; }
  WiFiClientSecure c; secureClient(c);
  HTTPClient http;
  if (!http.begin(c, b.webhookUrl)) { err = "Webhook URL bad"; return false; }
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + b.senderKey);
  JsonDocument d; d["bot"] = b.id; d["text"] = text; d["device"] = DEVICE_NAME;
  String body; serializeJson(d, body);
  int code = http.POST(body);
  if (code < 200 || code >= 300) { Serial.printf("[hook] %d %s\n", code, http.getString().c_str()); http.end(); err = "Bot error " + String(code); return false; }
  http.end();
  return true;
}

static void pollNtfy() {
  if (!g_since.length()) {
    time_t now = time(nullptr);
    g_since = now > 1700000000 ? String((uint32_t)now) : String("30s");
  }
  String url = String(NTFY_SERVER) + "/" + NTFY_TOPIC + "/json?poll=1&since=" + g_since;
  WiFiClientSecure c; secureClient(c);
  HTTPClient http;
  http.useHTTP10(true);   // no chunked encoding -> read the stream line by line
  if (!http.begin(c, url)) return;
  int code = http.GET();
  if (code != 200) { Serial.printf("[ntfy] poll %d\n", code); http.end(); return; }
  Stream* s = http.getStreamPtr();
  while (s && (s->available() || c.connected())) {
    String line = s->readStringUntil('\n');
    if (!line.length()) break;
    vTaskDelay(1);
    JsonDocument d;
    if (deserializeJson(d, line)) continue;
    const char* id = d["id"] | "";
    if (*id) g_since = id;
    if (strcmp(d["event"] | "", "message") != 0) continue;
    const char* title = d["title"] | "";
    const char* msg = d["message"] | "";
    post(EV_REPLY, title, msg);
    g_awaitUntil = 0;
  }
  http.end();
}

static void netTask(void*) {
  bool wasUp = WiFi.status() == WL_CONNECTED;
  uint32_t lastPoll = 0, lastRetry = 0;
  if (wasUp) post(EV_WIFI_UP);
  for (;;) {
    bool up = WiFi.status() == WL_CONNECTED;
    if (up != wasUp) { post(up ? EV_WIFI_UP : EV_WIFI_DOWN); wasUp = up; }
    if (!up) {
      if (millis() - lastRetry > 10000) { WiFi.reconnect(); lastRetry = millis(); }
      Job j; if (xQueueReceive(g_jobs, &j, pdMS_TO_TICKS(200)) == pdTRUE) {
        free(j.text); post(EV_ERROR, "", "No WiFi"); g_busy = false;
      }
      continue;
    }
    Job j;
    if (xQueueReceive(g_jobs, &j, pdMS_TO_TICKS(100)) == pdTRUE) {
      String text, err;
      bool ok = true, cancelled = false;
      if (j.type == JOB_STREAM) {
        StreamResult r = streamTranscribe(text, err);
        ok = r == SR_OK; cancelled = r == SR_CANCEL;
        if (ok) post(EV_HEARD, BOTS[j.bot].id, text.c_str());
      } else { text = j.text; free(j.text); }
      if (!cancelled) {
        if (ok) ok = sendToBot(j.bot, text, err);
        if (ok) { post(EV_SENT, BOTS[j.bot].id); g_awaitUntil = millis() + REPLY_WAIT_MS; lastPoll = 0; }
        else post(EV_ERROR, BOTS[j.bot].id, err.c_str());
      }
      Serial.printf("[net] done, free heap %u, largest block %u\n", ESP.getFreeHeap(), heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
      g_busy = false;
    }
    vTaskDelay(1);
    uint32_t interval = (g_awaitUntil && millis() < g_awaitUntil) ? POLL_FAST_MS : POLL_SLOW_MS;
    // never poll while recording: the clip needs that RAM, and TLS for STT needs a big free block afterwards
    if (!audioRecording() && uxQueueMessagesWaiting(g_jobs) == 0 &&
        (lastPoll == 0 || millis() - lastPoll > interval)) { pollNtfy(); lastPoll = millis(); }
  }
}

void netBegin() {
  g_jobs = xQueueCreate(2, sizeof(Job));
  g_events = xQueueCreate(8, sizeof(NetEvent));
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  // TLS handshakes can keep the net task busy for seconds; don't let the
  // core-0 idle watchdog reboot the board over it.
  disableCore0WDT();
  xTaskCreatePinnedToCore(netTask, "net", 16384, nullptr, 1, nullptr, 0);
}

bool netStreamBegin(int bot) {
  if (g_busy) return false;
  g_sFinish = false; g_sCancel = false;
  Job j{JOB_STREAM, bot, nullptr};
  if (xQueueSend(g_jobs, &j, 0) != pdTRUE) return false;
  g_busy = true; return true;
}
void netStreamFinish() { g_sFinish = true; }
void netStreamAbort() { g_sCancel = true; }
bool netSendText(int bot, const char* text) {
  Job j{JOB_TEXT, bot, strdup(text)};
  if (xQueueSend(g_jobs, &j, 0) != pdTRUE) { free(j.text); return false; }
  g_busy = true; return true;
}
bool netPollEvent(NetEvent& ev) { return xQueueReceive(g_events, &ev, 0) == pdTRUE; }
bool netBusy() { return g_busy; }
