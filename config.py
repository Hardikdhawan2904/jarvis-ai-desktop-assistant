"""
JARVIS Configuration Settings
Central config file for all modules.
"""

import os
from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
MODELS_DIR = BASE_DIR / "models"
ASSETS_DIR = BASE_DIR / "assets"
DATA_DIR   = BASE_DIR / "data"

# ─── API Keys ─────────────────────────────────────────────────────────────────
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY", "")    # free at aistudio.google.com
GROQ_API_KEY      = os.getenv("GROQ_API_KEY", "")      # free at console.groq.com
WEATHER_API_KEY   = os.getenv("WEATHER_API_KEY", "")
NEWS_API_KEY      = os.getenv("NEWS_API_KEY", "")

# ─── AI Backend priority (first available wins) ────────────────────────────────
# Options: "gemini" | "groq" | "openai" | "ollama" | "wikipedia"
AI_BACKEND_PRIORITY = ["groq", "gemini", "openai", "ollama", "wikipedia"]

# ─── Gemini ───────────────────────────────────────────────────────────────────
GEMINI_MODEL   = "gemini-2.0-flash"   # free tier

# ─── Groq ─────────────────────────────────────────────────────────────────────
GROQ_MODEL     = "llama-3.1-8b-instant"   # free tier (current)

# ─── Ollama (local) ───────────────────────────────────────────────────────────
OLLAMA_URL     = "http://localhost:11434/api/chat"
OLLAMA_MODEL   = "llama3"             # run: ollama pull llama3

# ─── Voice Engine ─────────────────────────────────────────────────────────────
WAKE_WORD          = "jarvis"
SPEECH_TIMEOUT     = 5          # seconds to wait for speech
PHRASE_TIME_LIMIT  = 10         # max seconds per phrase
TTS_RATE           = 175        # words per minute
TTS_VOLUME         = 0.95       # 0.0 – 1.0
VOICE_GENDER       = "male"     # "male" | "female"
MIC_INDEX          = 1          # 1 = Microphone Array (Realtek) – built-in laptop mic

# ─── Face Authentication ───────────────────────────────────────────────────────
FACE_TOLERANCE         = 0.50   # lower = stricter
FACE_MODELS_PATH       = MODELS_DIR / "face_encodings.pkl"
FACE_AUTH_ENABLED      = True
FACE_AUTH_TIMEOUT      = 10     # seconds before giving up

# ─── Gesture Control ──────────────────────────────────────────────────────────
GESTURE_CAMERA_INDEX   = 0
GESTURE_SMOOTHING      = 5      # frames for cursor smoothing
PINCH_THRESHOLD        = 0.05   # normalised distance for click
SCROLL_SENSITIVITY     = 10

# ─── AI Chat ──────────────────────────────────────────────────────────────────
AI_MODEL          = "gpt-3.5-turbo"
AI_MAX_TOKENS     = 500
AI_TEMPERATURE    = 0.7
AI_SYSTEM_PROMPT  = (
    "You are JARVIS, an advanced AI assistant for voice interaction. "
    "Always respond in plain text only — no markdown, no bullet points, no asterisks, no numbered lists. "
    "Keep every response under 3 sentences and under 60 words. "
    "Be concise, clear, and conversational."
)

# ─── Utilities ────────────────────────────────────────────────────────────────
DEFAULT_CITY        = "New York"
NEWS_COUNTRY        = "us"
NEWS_CATEGORY       = "technology"
REMINDERS_FILE      = DATA_DIR / "reminders.json"
NOTES_FILE          = DATA_DIR / "notes.json"
TODO_FILE           = DATA_DIR / "todos.json"

# ─── Applications (Windows paths) ─────────────────────────────────────────────
APPS = {
    "chrome":    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "vscode":    r"C:\Users\{username}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "notepad":   "notepad.exe",
    "calculator":"calc.exe",
    "explorer":  "explorer.exe",
    "paint":     "mspaint.exe",
    "word":      r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
    "excel":     r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
    "spotify":   r"C:\Users\{username}\AppData\Roaming\Spotify\Spotify.exe",
    "vlc":       r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "discord":     r"C:\Users\{username}\AppData\Local\Discord\app.exe",
    "powerpoint":  r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
    "ppt":         r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
    "outlook":     r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
    "teams":       r"C:\Users\{username}\AppData\Local\Microsoft\Teams\Update.exe",
    "zoom":        r"C:\Users\{username}\AppData\Roaming\Zoom\bin\Zoom.exe",
}

# ─── Websites ─────────────────────────────────────────────────────────────────
WEBSITES = {
    "youtube":   "https://www.youtube.com",
    "gmail":     "https://mail.google.com",
    "github":    "https://www.github.com",
    "google":    "https://www.google.com",
    "reddit":    "https://www.reddit.com",
    "twitter":   "https://www.twitter.com",
    "linkedin":      "https://www.linkedin.com",
    "netflix":       "https://www.netflix.com",
    "amazon":        "https://www.amazon.com",
    "wikipedia":     "https://www.wikipedia.org",
    "whatsapp":      "https://web.whatsapp.com",
    "whatsapp web":  "https://web.whatsapp.com",
    "instagram":     "https://www.instagram.com",
    "facebook":      "https://www.facebook.com",
    "maps":          "https://maps.google.com",
    "google maps":   "https://maps.google.com",
    "translate":     "https://translate.google.com",
    "drive":         "https://drive.google.com",
    "google drive":  "https://drive.google.com",
    "meet":          "https://meet.google.com",
    "google meet":   "https://meet.google.com",
    "chatgpt":       "https://chat.openai.com",
    "stackoverflow": "https://stackoverflow.com",
    "spotify":       "https://open.spotify.com",
    "claude":        "https://claude.ai",
    "gemini":        "https://gemini.google.com",
    "perplexity":    "https://www.perplexity.ai",
    "notion":        "https://www.notion.so",
    "calendar":      "https://calendar.google.com",
    "google calendar": "https://calendar.google.com",
}

# ─── UI Theme ─────────────────────────────────────────────────────────────────
UI = {
    "bg_primary":     "#050510",
    "bg_secondary":   "#0a0a20",
    "accent_cyan":    "#00d4ff",
    "accent_blue":    "#0066ff",
    "accent_green":   "#00ff88",
    "accent_red":     "#ff3355",
    "text_primary":   "#e0f0ff",
    "text_secondary": "#7090b0",
    "font_family":    "Segoe UI",
    "font_size":      12,
    "border_radius":  8,
    "animation_fps":  60,
}

# ─── Logging ──────────────────────────────────────────────────────────────────
LOG_LEVEL  = "DEBUG"
LOG_FILE   = DATA_DIR / "jarvis.log"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
