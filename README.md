# Greycore Desk Buddy

A round-screen desk gadget that talks to [Grok Bot](https://cursor.com). Hold the button and speak. The ESP32 records you, turns the audio into text with Groq Whisper (or any OpenAI-compatible speech-to-text API), and posts it to the selected bot's webhook. The bot's answer comes back through an ntfy topic, and the face for that bot reads it out on the display.

**Current release: v0.9.0.** This tree is feature-complete for the current set: streaming speech-to-text up to 30 seconds, an animated roaming face with a 3D head turn, and housing v2 display-pocket fit. Spoken replies and a final housing fit check are still pending a reprint test; **v1.0** will be tagged after that.

![Desk Buddy faces](previews/deskbuddy-face2-preview.png)

![Grok Bot](previews/grokbot_face.png) ![Greycore Content](previews/greycore_face.png)

| Bot | Face | Colours |
|---|---|---|
| Grok Bot (`grokbot`) | solid `#2B91FF` ball with chunky vertical pill eyes; idle 3D head turns, blinks, and a periodic comet roam; listen / talk face the user; think morphs into loading dots | primary `#2B91FF`, accent `#B3DEFF` (configurable) |
| Greycore Content (`greycore`) | retro-future CRT visor, scanline eyes with flicker, bezel ticks, equalizer mouth | amber `#FFB000`, accent `#FF7A00` |

Each face has these states: **idle** (blinks and glances around; the blue ball also roams and turns its head), **listening** (the ball springs to face you, eyes widen, and a mic-level ring pulses around the bezel), **thinking** (loading dots on the ball, or a scanning bar on the CRT face), **talking** (the face shrinks to the top and the reply scrolls; it stays up for 20 s, or until you click), and **error / no WiFi** (a sleepy face with Zs and an icon). When you switch bots, the eyes close, the geometry and colours change into the new face, and the bot's name appears for a moment.

Previews are in `previews/`: `deskbuddy-face2-preview.png` / `.gif`, `*_face.gif` (idle, then listening, thinking and talking), `*_face.png`, `*_states.png` (all five states side by side) and `switch_morph.gif`.

A parametric 3D-printable housing (OpenSCAD + STLs) lives in [`housing/`](housing/README.md). Housing **v2** widens the display pocket; reprint `front_bezel.stl` and `display_ring.stl` only. See [Version](#version).

## Controls

| Button | Action |
|---|---|
| **Hold** (> 0.4 s) | Talk. The audio streams to speech-to-text while you hold, up to 30 s. Release to finish. |
| **Single click** | Switch to the next bot (face morph and name banner). During a reply, click dismisses the text. |
| **Double click** | Send the preset prompt (`PRESET_PROMPT`, for example "How did my Instagram do this week?"). Works without a mic or an STT key. |
| **Hold while powering on** (2 s) | Open the WiFi setup portal |

## Hardware

- ESP32 dev board (ESP32-WROOM-32 DevKit V1 or similar; a WROVER board with PSRAM also works and uses a larger stream ring)
- GC9A01 1.28" 240×240 round SPI display (most modules have no backlight pin)
- INMP441 I2S MEMS microphone
- One momentary push button

Planned, not yet wired in firmware: a MAX98357A I2S amplifier and a 4 Ω / 3 W speaker for spoken replies. The housing already has speaker grilles and an amp tray. See [Roadmap](#roadmap).

## Wiring

All pins are set in `include/config.h`. Every pin is safe on both WROOM and WROVER boards (GPIO 16 and 17 are avoided because PSRAM uses them).

**GC9A01 display**

| GC9A01 pin | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SCL / SCK | GPIO 18 |
| SDA / MOSI | GPIO 23 |
| CS | GPIO 5 |
| DC | GPIO 21 |
| RST | GPIO 4 |
| BL | Not needed. Most GC9A01 modules have no BL pin and the backlight is always on. If yours has one, wire it to GPIO 22 and set `PIN_TFT_BL 22` in `config.h` for dimming. |

**INMP441 microphone**

| INMP441 pin | ESP32 |
|---|---|
| VDD | 3V3 (not 5 V) |
| GND | GND |
| SCK (BCLK) | GPIO 26 |
| WS (LRCL) | GPIO 25 |
| SD (data) | GPIO 33 |
| L/R | GND (left channel) |

**Button**: one leg to **GPIO 27** and the other to **GND**. The firmware uses the internal pull-up, so no resistor is needed.

## Software setup

If you use **Arduino IDE 2.x** (recommended if you are flashing a dev-module board the usual way), open the sketch in `arduino/DeskBuddy/` and follow [`arduino/DeskBuddy/ARDUINO_IDE.md`](arduino/DeskBuddy/ARDUINO_IDE.md). Regenerating that folder from the PlatformIO sources: `python3 tools/export_arduino_ide.py --zip`.

### Arduino IDE 2.x — libraries and board settings

Install **esp32 by Espressif Systems** version **2.0.17** from Boards Manager, not 3.x (the 3.x core changes the I2S API and `setCACertBundle()`). Then install these exact library versions from Library Manager:

| Library | Author | Version |
|---|---|---|
| **LovyanGFX** | lovyan03 | **1.3.1** |
| **WiFiManager** | tzapu / tablatronix | **2.0.17** |
| **ArduinoJson** | Benoit Blanchon | **7.4.3** |

**Tools menu:** Board **ESP32 Dev Module**, Partition Scheme **Huge APP (3MB No OTA/1MB SPIFFS)** (required — the default 1.2 MB app partition is too small), Flash Size **4MB**, Core Debug Level **Error**. PSRAM **Disabled** on a WROOM-32; **Enabled** on a WROVER.

### PlatformIO

1. Install [PlatformIO](https://platformio.org/install), either the VS Code extension or `pip install platformio`.
2. Copy the secrets template and fill it in:
   ```bash
   cp include/secrets.example.h include/secrets.h
   ```
   `include/secrets.h` is git-ignored. Never commit it.
3. Build and flash:
   ```bash
   pio run -t upload && pio device monitor
   ```
4. **First boot**: the screen shows "WiFi setup". On your phone, join the WiFi network **`DeskBuddy-Setup`**. A portal opens (or browse to 192.168.4.1). Pick your network and enter its password. The device saves the credentials, so none are hard-coded. To change networks later, hold the button while plugging the device in.

### Filling in `secrets.h`

| Setting | Where it comes from |
|---|---|
| `GROKBOT_WEBHOOK_URL`, `GREYCORE_WEBHOOK_URL` | Grok Bot app → the bot → Routines → the desk-buddy **webhook** routine → copy the **webhook URL** |
| `GROKBOT_SENDER_KEY` | The same panel: copy the **sender key** for Grok Bot |
| `GREYCORE_SENDER_KEY` | The same steps in the **Greycore Content** bot's own webhook routine |
| `NTFY_TOPIC` | Pick a long, hard-to-guess topic name (replace the `greycore-desk-CHANGE-ME` placeholder). Use the same topic in both bots' reply routines. Anyone who knows the name can read it or post to it, so treat it like a password. |
| `STT_URL`, `STT_MODEL`, `STT_API_KEY` | Any OpenAI-compatible `/v1/audio/transcriptions` endpoint. See below. |
| `PRESET_PROMPT` | The text a double click sends |

**Speech-to-text options**
- **Groq** (the default, fast, with a free tier): `STT_URL "https://api.groq.com/openai/v1/audio/transcriptions"`, `STT_MODEL "whisper-large-v3-turbo"`. Get a key at <https://console.groq.com/keys>.
- **OpenAI Whisper**: `STT_URL "https://api.openai.com/v1/audio/transcriptions"`, `STT_MODEL "whisper-1"` (or `gpt-4o-mini-transcribe`). Get a key at <https://platform.openai.com/api-keys>.

If a key or URL is still a `PASTE_...` placeholder, the device shows "Set sender key" or "Set STT key" instead of sending anything.

## How it works

```
 [hold button] -> I2S mic -> live 16 kHz WAV stream -> STT API -> text
      text -> POST {"bot","text","device"} + Bearer key -> bot webhook (Grok Bot routine)
      bot -> POST reply (Title: <bot id>) -> ntfy.sh/<topic>
      device polls ntfy.sh/<topic>/json?poll=1&since=<last id> -> face switches to <Title> bot -> reply scrolls
```

- **Request:** `POST <webhook>` with the headers `Authorization: Bearer <sender key>` and `Content-Type: application/json`, and the body `{"bot":"grokbot","text":"...","device":"desk-buddy"}`.
- **Reply:** the device polls the ntfy topic every 2.5 s while it waits for an answer (up to 3 minutes) and every 20 s otherwise, so messages a bot sends on its own still show up. The ntfy `Title` picks the face. An unknown or missing Title keeps the current face. After the text finishes scrolling it stays on screen for 20 s (`REPLY_HOLD_MS`); a click dismisses it.
- **Networking** runs in its own FreeRTOS task on core 0, so the face keeps animating at about 30 fps while HTTPS calls are in flight.
- **TLS:** certificates are checked against an embedded Mozilla root CA bundle (`data/cert/x509_crt_bundle.bin`, or `cert_bundle.cpp` in the Arduino sketch). Groq's chain is also pinned to the GTS Root R4/R1 PEMs because Arduino-ESP32 core 2.0.17's bundle check fails on Groq's cross-signed chain. Run `tools/make_cert_bundle.sh` once in a while to refresh the Mozilla bundle.
- **Recording memory:** audio is not stored as one big buffer. The mic fills a small ring (24 KB without PSRAM, 64 KB with) and the net task uploads it over one TLS connection (HTTP/1.1 chunked multipart POST, WAV header size `0xFFFFFFFF`) while you hold the button, so length is limited by time (`MIC_MAX_SECONDS`, 30 s), not RAM. If the TLS connect takes longer than the ring holds, the oldest audio is dropped (logged as `skipped N lead bytes`).
- **Display:** LovyanGFX draws each frame into a sprite and pushes it in one go, so nothing flickers. The sprite is full-frame with PSRAM, or 240×80 bands without it. Eyes use anti-aliased `fillSmooth*` calls.
- **Text:** replies are word-wrapped to a 164 px column that fits inside the circle. They fade in and out at the edges of the window and scroll at 22 px/s. Curly quotes and dashes are turned into plain ASCII, and emoji are dropped because the built-in fonts are ASCII only.

## Face behaviours (v0.9 / update 9)

The Grok Bot ball is driven by `src/anim.h` (pure maths, no heap). Everything that moves is a damped spring (scale, position, squash & stretch, dot spread, eye-shape morphs of ~200 ms), so there are no hard cuts.

- **Rest:** ball at about 56 % of the display width (radius ~67 px), slow vertical bob, blinks (22 % double).
- **Facing the user:** two chunky vertical pill eyes (~0.22 R wide × 0.44 R tall, centres at x = ±0.24 R, y = −0.08 R), symmetric about the ball centre, slightly above centre (yaw = pitch = 0).
- **Head turns:** the eye group is projected on the sphere (yaw / pitch, same underdamped springs). Idle: occasional turns to up, down, sides and diagonals, held 0.6–2 s, with a small extra glance on top. Eyes foreshorten and tilt as they near the rim; yaw/pitch and pill length are clamped so the whole eye stays inside the ball outline. On listen, talk, and when a reply arrives the face springs to look straight at the user and stays there. Thinking may look up-ish before the dots. A small, subtle top-left highlight (drawn under the eyes) sells the sphere.
- **Comet** every ~15–30 s: shrink to a dot, race a figure-eight / wide loop to the outer edge with a short fading blue/cyan/magenta trail, stop abruptly at the centre, pop to the rest size with ~18 % spring overshoot, eyes flash as slits, settle.
- **Other behaviours** every ~6–12 s: suspicious (slit eyes, squash, glide left/right), surprise stretch-pop, shrink-pop, swirl-in (three dots spiral in and merge with a bounce), angry/focused, derp (`\ /` eyes), happy `^ ^` hops, sad, look around; plus short expression flickers.
- **Thinking:** ball morphs into three loading dots (centre larger, outer dimmer, pulsing); on reply the outer dots merge and the centre springs up. A small cyan notification dot pops at the top-right and the ball shrinks ~5 % before the text appears.
- **Listen / talk / error:** the ball springs to full size at the centre; reply text and the 20 s hold are unchanged.
- **Greycore CRT face:** occasional eye "jolt" and double blinks, otherwise unchanged.
- Bands of the 240×80 sprite with no face pixels are skipped (comet / dots push 1–2 bands instead of 3), and a `[gfx] ... avg render ms` line is printed every 30 s.

Host-side checks: `tools/render_previews.py face2`, `tools/test_anim.cpp`, `tools/check_anim_parity.py`, `tools/test_face_host.cpp`, `tools/compare_face_host.py`, `tools/bench_face_host.cpp`.

## Credits

Motion style inspired by [Benji Taylor](https://github.com/benjitaylor)'s animation work
([post](https://x.com/benjitaylor/status/2093784094060736634), [benji.org](https://benji.org)): spring-driven morphs, squash & stretch, loading dots, the "comet" run. No code from him is used (none is public); this is our own implementation in our own colours (blue ball, black cut-out eyes). Credit is in the source headers (`anim.h`, `face.cpp`), not on the screen.

## Test the reply path (no bot needed)

Replace `greycore-desk-CHANGE-ME` with the topic you put in `secrets.h`:

```bash
curl -H 'Title: grokbot'  -d 'hello from Grok Bot' ntfy.sh/greycore-desk-CHANGE-ME
curl -H 'Title: greycore' -d 'hello from Greycore Content, this one is long enough to scroll around the round screen a little.' ntfy.sh/greycore-desk-CHANGE-ME
```

The second command should switch the face to amber and scroll the text. Replies longer than about 4 KB become ntfy attachments, which the device doesn't fetch, so ask bots to keep desk replies short.

Test the webhook with a placeholder key (never paste a real key into a shared terminal history):

```bash
curl -X POST "PASTE_GROKBOT_WEBHOOK_URL_HERE" \
  -H "Authorization: Bearer $GROKBOT_SENDER_KEY" -H 'Content-Type: application/json' \
  -d '{"bot":"grokbot","text":"ping from curl","device":"desk-buddy"}'
```

## Add a bot

1. Create a webhook routine in the new bot that posts its replies to the same ntfy topic with `Title: <bot id>`.
2. Add `#define MYBOT_WEBHOOK_URL "..."` and `#define MYBOT_SENDER_KEY "..."` to `secrets.h` (and placeholders to `secrets.example.h`).
3. Add a row to `BOTS[]` in `include/config.h`:
   ```cpp
   { "mybot", "My Bot", MYBOT_WEBHOOK_URL,
     MYBOT_SENDER_KEY, FACE_MINIMAL, 0x9CFFB0 /*primary*/, 0x3DDC84 /*accent*/ },
   ```
   Either face style works with any colours. Clicking cycles through the bots in array order.
4. Optional: add the bot to `BOTS` in `tools/render_previews.py` and run `python3 tools/render_previews.py` to preview its face.

To change Grok Bot's accent colour, add `#define GROKBOT_ACCENT 0xRRGGBB` to `secrets.h` (or edit `config.h`).

## Housing

Parametric OpenSCAD enclosure in [`housing/`](housing/README.md): a 12° desk-tilt capsule with hex speaker grilles, a docking-port button on top, and a removable back plate for USB access. Eight support-free STLs and preview renders are included.

**Housing v2** (display fit): after a test fit of the printed pocket to the GC9A01 module, only the display pocket was enlarged.

- `disp_pocket_extra_r` = 1.0 mm (circular pocket radius +1 mm)
- `disp_tab_extra_side` = 3.0 mm (header-tab pocket +3 mm on each side)
- `disp_tab_extra_len` = 2.0 mm (tab pocket +2 mm at the bottom)

Reprint `front_bezel.stl` and `display_ring.stl` only. The window, accent groove, and ring outside diameter are unchanged, as are the other six STLs. Details are in [`housing/CHANGES.txt`](housing/CHANGES.txt). A final fit check on the reprint, and spoken-reply audio in the assembled housing, are still pending before v1.0.

Measure your modules (especially the speakers, display, ESP32 + wiring, INMP441, MAX98357A, and switch) before printing — the defaults are based on typical parts plus this one fit pass. A servo swivel/tilt version is deferred; this first case is fixed.

## Project layout

```
platformio.ini            board, partitions (huge_app), libraries, CA bundle embed
include/config.h          pins, timings, bot list (webhook URLs come from secrets.h)
include/display.h         LovyanGFX GC9A01 panel config
include/secrets.example.h template -> copy to secrets.h
src/anim.h                spring / morph / 3D head-turn math (no heap)
src/main.cpp              WiFi portal, button, state machine, animation
src/face.cpp/.h           procedural face renderer (mirrored by tools/render_previews.py)
src/audio.cpp/.h          INMP441 I2S capture into the stream ring
src/net.cpp/.h            streamed STT upload, webhook POST, ntfy polling (core 0 task)
src/stream_util.h         chunked multipart WAV helper
arduino/DeskBuddy/        Arduino IDE 2.x sketch (same firmware)
housing/                  OpenSCAD source, v2 STLs, and preview PNGs
previews/                 face GIFs and stills
tools/render_previews.py  Pillow port of the renderer -> previews/
tools/make_cert_bundle.sh refresh the root CA bundle
```

## Libraries

Arduino IDE (what this board is flashed with):

- Arduino-ESP32 core **2.0.17** (do not use 3.x)
- LovyanGFX **1.3.1**
- WiFiManager **2.0.17** (tzapu / tablatronix)
- ArduinoJson **7.4.3**
- Partition scheme: **Huge APP** (3 MB app, no OTA)

PlatformIO uses the `espressif32` 6.x platform (Arduino-ESP32 2.x) and the versions pinned in `platformio.ini`.

## Roadmap

- **Spoken replies** via a MAX98357A I2S amplifier and a 4 Ω / 3 W speaker. Planned pins (I2S1, kept off the mic's I2S0 and the display SPI): **BCLK GPIO 14**, **LRC GPIO 13**, **DIN GPIO 32**, **VIN 5 V**, SD/GAIN left unconnected. Waiting on the housing reprint so audio can be tested in the assembled case.
- **Servo head tilt / swivel** (SG90 on GPIO 19 and 22, separate 5 V supply) — deferred. The first printable case is fixed; a later revision can add motion.

## Troubleshooting

- **Colours look inverted or the screen is blank:** flip `c.invert` in `include/display.h`. If the image is garbled, lower `SPI_FREQ_HZ` to 27 MHz.
- **The mic ring doesn't move:** check that L/R goes to GND and SD goes to GPIO 33. If speech is too quiet, lower `MIC_GAIN_SHIFT` (12 doubles the volume). If it is clipped, raise it.
- **"STT error 401":** the STT key is wrong. **"Bot error 401/403":** the sender key is wrong or doesn't belong to that webhook.
- **"Low memory" on a long question:** this tree streams audio instead of buffering the whole clip. Make sure `src/stream_util.h` is present and that the Arduino IDE partition scheme is **Huge APP**.

## Version

**v0.9.0** (current pre-release). Feature-complete for the current set. Audio playback and housing v2 fit still need a final test on the reprint before **v1.0**.

### Changelog

#### v0.9.0

- Streaming speech-to-text (from firmware update 8): hold-to-talk uploads live over one TLS connection, up to 30 seconds, using a 24 KB ring buffer (64 KB with PSRAM). Length is limited by time, not RAM.
- Animated roaming face (firmware update 9): underdamped springs, squash and stretch, eye morphs, comet roam with a trail, loading dots, a cyan notification dot, and a 3D head yaw/pitch projection that faces the user when listening or talking. Chunky vertical pill eyes at rest.
- Housing v2 display fit: circular pocket radius +1 mm, header-tab pocket +3 mm on each side and +2 mm at the bottom (`disp_pocket_extra_r=1.0`, `disp_tab_extra_side=3.0`, `disp_tab_extra_len=2.0`). Regenerated `front_bezel.stl` and `display_ring.stl`.
- Benji Taylor motion-style credit in `anim.h` / `face.cpp` headers and in [Credits](#credits), not on the screen.

#### Initial public release (firmware update 8)

- First public tree: streaming STT, two bot faces, Wi-Fi setup portal, parametric housing v1.

## License

[MIT](LICENSE) © 2026 Greycore Industries
