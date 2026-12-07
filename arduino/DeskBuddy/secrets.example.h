// =====================================================================
//  secrets.example.h  ->  copy to secrets.h in the same folder and fill it in.
//  secrets.h is git-ignored. Never commit real keys.
//  PlatformIO: include/secrets.h    Arduino IDE: DeskBuddy/secrets.h
// =====================================================================
#pragma once

// ---- Grok Bot webhook URLs ------------------------------------------
// In the Grok Bot app: open the bot -> Routines -> the "desk buddy"
// webhook routine -> copy the *webhook URL* and paste it here.
#define GROKBOT_WEBHOOK_URL  "PASTE_GROKBOT_WEBHOOK_URL_HERE"
#define GREYCORE_WEBHOOK_URL "PASTE_GREYCORE_WEBHOOK_URL_HERE"

// ---- Grok Bot webhook sender keys -----------------------------------
// Same routine panel: copy the *sender key* and paste it here.
#define GROKBOT_SENDER_KEY   "PASTE_GROKBOT_SENDER_KEY_HERE"
#define GREYCORE_SENDER_KEY  "PASTE_GREYCORE_SENDER_KEY_HERE"

// ---- Reply channel (ntfy) -------------------------------------------
// Pick a long, hard-to-guess topic name and use the same one in both
// bots' reply routines (they post with a Title header equal to the bot id).
// Treat the topic name like a password: anyone who knows it can read it.
#define NTFY_SERVER  "https://ntfy.sh"
#define NTFY_TOPIC   "greycore-desk-CHANGE-ME"

// ---- Speech-to-text (any OpenAI-compatible /v1/audio/transcriptions) -
// Option A: Groq (fast, generous free tier)
//   STT_URL   "https://api.groq.com/openai/v1/audio/transcriptions"
//   STT_MODEL "whisper-large-v3-turbo"
//   key from https://console.groq.com/keys
// Option B: OpenAI Whisper
//   STT_URL   "https://api.openai.com/v1/audio/transcriptions"
//   STT_MODEL "whisper-1"   (or "gpt-4o-mini-transcribe")
//   key from https://platform.openai.com/api-keys
#define STT_URL      "https://api.groq.com/openai/v1/audio/transcriptions"
#define STT_MODEL    "whisper-large-v3-turbo"
#define STT_API_KEY  "PASTE_STT_API_KEY_HERE"
#define STT_LANGUAGE "en"   // "" = auto-detect

// ---- Double-click preset prompt (works without a mic or STT key) -----
#define PRESET_PROMPT "How did my Instagram do this week?"
