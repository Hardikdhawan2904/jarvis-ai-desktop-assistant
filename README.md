<div align="center">

# ⚙️ JARVIS — AI Desktop Assistant

### *Just A Rather Very Intelligent System*

**Voice-controlled · Gesture-driven · Face-secured · AI-powered**

*Built by [Hardik Dhawan](https://github.com/hardikdhawan)*

---

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![Platform](https://img.shields.io/badge/Platform-Windows%2011-informational?style=flat-square&logo=windows)
![PyQt5](https://img.shields.io/badge/GUI-PyQt5-green?style=flat-square)
![AI](https://img.shields.io/badge/AI-Groq%20%7C%20Gemini%20%7C%20OpenAI-blueviolet?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

</div>

---

> **JARVIS** is a fully local, Iron Man-inspired desktop assistant that listens for your voice, understands natural language, automates your desktop, and answers any question — all wrapped in a futuristic animated HUD interface.

---

## ✨ Features at a Glance

| Module | What It Does |
|--------|-------------|
| 🎙️ **Voice Engine** | Wake-word detection (`Jarvis`), continuous STT via Google, natural Windows TTS — no COM conflicts |
| 🤖 **Multi-backend AI** | Groq (llama-3.1-8b) → Gemini 2.0 Flash → OpenAI → Ollama → Wikipedia fallback chain |
| 🖥️ **Desktop Automation** | Open apps & websites, control volume, screenshots, system power, file explorer |
| ✋ **Gesture Control** | MediaPipe hand-tracking — move cursor, click, scroll, right-click, screenshot with hand gestures |
| 🔐 **Face Authentication** | Webcam face-recognition login; enrol multiple users |
| 🎨 **Futuristic HUD GUI** | Animated rotating rings, live clock, CPU/RAM/battery bars, conversation log with timestamps |
| 🎤 **Mic Button** | One-click speech-to-text directly in the input box |
| 🌤️ **Smart Utilities** | Weather & forecasts, news headlines, reminders, notes, to-do list, time & date |

---

## 🗂️ Project Structure

```
jarvis/
├── main.py                 # Orchestrator — wires all modules, starts event loop
├── config.py               # All settings, API keys, paths, UI theme
├── voice_engine.py         # SpeechRecognizer + Windows SAPI TTS
├── command_processor.py    # Regex-based NLP command router
├── automation_module.py    # Apps, browser, folders, volume, power, clipboard
├── gesture_control.py      # MediaPipe Tasks API hand-tracking
├── face_authentication.py  # face_recognition webcam login
├── auth_window.py          # PyQt5 face login / signup window
├── ai_chat_module.py       # Groq / Gemini / OpenAI / Ollama / Wikipedia
├── ui_dashboard.py         # Animated PyQt5 HUD dashboard
├── utilities.py            # Weather, news, reminders, notes, todos
├── models/                 # face_encodings.pkl + hand_landmarker.task
├── data/                   # reminders.json, notes.json, todos.json, jarvis.log
├── .env                    # Your API keys (never commit this)
├── .env.example            # Template
└── requirements.txt
```

---

## 🚀 Quick Start

### 1 — System prerequisites (Windows)

```powershell
# CMake + Visual C++ Build Tools (required for dlib → face_recognition)
winget install Kitware.CMake
winget install Microsoft.VisualStudio.2022.BuildTools
```

> Restart your terminal after installing Build Tools.

### 2 — Create & activate a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3 — Install Python dependencies

```bash
pip install -r requirements.txt
```

> **dlib tip:** if `face-recognition` fails to build, try the unofficial pre-built wheel first:
> ```bash
> pip install dlib-binary
> pip install face-recognition
> ```

### 4 — Set up your API keys

```bash
copy .env.example .env
# Open .env and fill in your keys
```

| Variable | Where to Get It | Free Tier |
|----------|----------------|-----------|
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com) | ✅ Yes |
| `GEMINI_API_KEY` | [aistudio.google.com](https://aistudio.google.com) | ✅ Yes |
| `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) | 💳 Paid |
| `WEATHER_API_KEY` | [openweathermap.org/api](https://openweathermap.org/api) | ✅ Yes |
| `NEWS_API_KEY` | [newsapi.org](https://newsapi.org) | ✅ Yes |

> JARVIS works with just Groq + Gemini — OpenAI is optional.

### 5 — Enrol your face (optional)

```bash
python main.py --enroll "YourName"
```

The signup window opens automatically — it captures 8 face samples with your webcam.  
Skip face auth entirely with `--no-face-auth`.

### 6 — Run JARVIS

```bash
# Full experience (GUI + voice + face auth)
python main.py

# Skip face auth
python main.py --no-face-auth

# No GUI (terminal only)
python main.py --no-gui

# Test gesture control only
python main.py --gesture-test
```

---

## 🎙️ Voice Commands

Say **"Jarvis"** followed by any command below. You can also type commands in the GUI or click the **🎤 mic button**.

### Apps & System
```
Jarvis open Chrome / Notepad / Discord / Spotify / VS Code
Jarvis close Spotify
Jarvis open Downloads / Documents / Desktop
Jarvis take a screenshot
Jarvis lock the screen
Jarvis shutdown / restart / sleep
Jarvis cancel shutdown
Jarvis volume up / volume down / mute
Jarvis system info
Jarvis what is my IP address
```

### Web & Search
```
Jarvis open YouTube / Gmail / GitHub / Reddit / Netflix
Jarvis open Claude / ChatGPT / Gemini / Perplexity
Jarvis search Google for Python tutorials
Jarvis search YouTube for lo-fi music
Jarvis go to github.com
Jarvis open YouTube in Chrome
```

### Music
```
Jarvis play music
Jarvis play Bohemian Rhapsody
Jarvis play some jazz
```

### Time, Weather & News
```
Jarvis what time is it
Jarvis what's today's date
Jarvis what day is it
Jarvis weather in London
Jarvis weather forecast for New York
Jarvis news headlines
```

### Reminders, Notes & To-Do
```
Jarvis remind me to drink water in 30 minutes
Jarvis remind me to call mom in 2 hours
Jarvis list my reminders
Jarvis clear reminders

Jarvis note: buy groceries
Jarvis write down finish the presentation
Jarvis show my notes
Jarvis clear notes

Jarvis add task: review pull requests
Jarvis todo: go to the gym
Jarvis list tasks
Jarvis clear done tasks
```

### Gesture Control
```
Jarvis start gesture control
Jarvis stop gesture control
```

### AI Chat (anything else)
```
Jarvis what is machine learning?
Jarvis explain quantum computing in simple terms
Jarvis write a Python function to sort a list
Jarvis who was Albert Einstein?
```

### Conversational
```
Jarvis hello / hi / hey
Jarvis who are you
Jarvis thank you
Jarvis goodbye / exit / quit
Jarvis clear chat history
```

---

## ✋ Gesture Controls

> Say **"Jarvis start gesture control"** or run with `--gesture-test`.

| Gesture | Action |
|---------|--------|
| ☝️ Index finger extended | Move cursor |
| 🤏 Pinch (index + thumb close) | Left click |
| ✌️ V-sign + move hand | Scroll up / down |
| ✊ Fist | Right click |
| 🖐️ Open hand (all 5 fingers) | Take screenshot |

---

## ⚙️ Configuration

All settings live in [`config.py`](config.py):

| Setting | Default | Description |
|---------|---------|-------------|
| `WAKE_WORD` | `"jarvis"` | Change to any word |
| `MIC_INDEX` | `1` | Microphone device index |
| `FACE_AUTH_ENABLED` | `True` | Enable / disable face login |
| `FACE_TOLERANCE` | `0.50` | Face match strictness (lower = stricter) |
| `AI_BACKEND_PRIORITY` | `["groq", "gemini", ...]` | AI fallback order |
| `DEFAULT_CITY` | `"New York"` | Weather when no city specified |
| `TTS_RATE` | `175` | Speech speed (words per minute) |
| `APPS` | `{...}` | Add custom application paths |
| `WEBSITES` | `{...}` | Add custom site shortcuts |
| `UI` | `{...}` | Colours, fonts, animation FPS |

---

## 🏗️ Architecture

```
main.py  (JARVIS orchestrator)
│
├── AuthWindow (PyQt5)
│       └── FaceAuthenticator ── webcam ──▶ face_recognition
│
├── JarvisWindow (PyQt5 HUD dashboard)
│       ├── HUDRing          animated rotating arcs
│       ├── ClockWidget      live HH:MM:SS + date
│       ├── SystemPanel      CPU / RAM / Battery bars
│       ├── CommandLog       timestamped conversation log
│       └── Mic Button  ──── listen_once() ──▶ text input
│
├── VoiceEngine
│       ├── SpeechRecognizer  continuous wake-word loop
│       └── TextToSpeech      PowerShell SAPI (thread-safe)
│
├── CommandProcessor
│       └── regex routes ──▶ AutomationModule
│                       ──▶ Utilities (weather/news/reminders/notes/todos)
│                       ──▶ AIChatModule  (fallback for unknown commands)
│
├── AIChatModule
│       └── Groq → Gemini → OpenAI → Ollama → Wikipedia
│
└── GestureController
        └── MediaPipe HandLandmarker ──▶ cursor / click / scroll
```

All cross-thread communication uses `threading.Thread`, `queue.Queue`, and  
PyQt5 signals — the GUI **never blocks**.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---------|-----|
| `No module named 'pyaudio'` | Install PortAudio first via `winget`, then `pip install pyaudio` |
| `dlib` build fails | Install VS Build Tools + CMake, or use `pip install dlib-binary` |
| Microphone not detected | Set `MIC_INDEX` in `config.py` to your mic's device index |
| JARVIS not responding to voice | Check mic index; ensure Google STT internet access |
| Face auth always fails | Re-enrol with `--enroll`, use good lighting, face camera directly |
| Gesture window unresponsive | Click the gesture window, press **Q** to close |
| AI returns no response | Check API keys in `.env`; Groq & Gemini are free fallbacks |
| `Cannot find 'gesture control'` | Voice routing issue — fixed in latest `command_processor.py` |
| TTS silent / hangs | Ensure PowerShell is accessible; check Windows SAPI is installed |

---

## 📦 Key Dependencies

```
PyQt5              GUI framework
SpeechRecognition  Google STT
pyaudio            Microphone input
opencv-python      Webcam feed
mediapipe          Hand landmark detection
face-recognition   Face login
pyautogui          Desktop automation
psutil             System metrics
groq               Groq LLM client (free)
google-genai       Gemini AI client (free)
openai             OpenAI client (optional)
requests           Weather & news APIs
python-dotenv      .env key loading
```

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

<div align="center">

**Made with ❤️ by Hardik Dhawan**

*Powered by Python · Groq · Gemini · MediaPipe · OpenCV · PyQt5*

</div>
