"""
JARVIS Voice Engine
Handles speech-to-text recognition and text-to-speech output.
"""

import logging
import platform
import queue
import subprocess
import threading
import time

import speech_recognition as sr

from config import (
    WAKE_WORD, SPEECH_TIMEOUT, PHRASE_TIME_LIMIT,
    TTS_RATE, TTS_VOLUME, VOICE_GENDER, MIC_INDEX,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────


class TextToSpeech:
    """
    Thread-safe TTS using Windows SAPI via PowerShell.
    Runs in a subprocess so it never conflicts with the PyQt5 event loop.
    """

    def __init__(self):
        self._queue:  queue.Queue = queue.Queue()
        self._running = True
        self._thread  = threading.Thread(target=self._worker, daemon=True, name="TTS")
        self._thread.start()
        # SAPI rate: -10 (slow) to +10 (fast); map TTS_RATE (wpm) roughly
        self._sapi_rate = max(-5, min(10, int((TTS_RATE - 150) / 15)))

    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _clean_for_speech(text: str) -> str:
        """Strip markdown and truncate long AI responses before speaking."""
        import re
        # remove markdown bold/italic
        text = re.sub(r"\*{1,3}(.+?)\*{1,3}", r"\1", text)
        # remove markdown headers
        text = re.sub(r"#{1,6}\s*", "", text)
        # remove bullet/numbered list markers
        text = re.sub(r"^\s*[\*\-•]\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)
        # collapse whitespace
        text = re.sub(r"\s+", " ", text).strip()
        # truncate to ~400 chars (about 30 seconds of speech) — show full in GUI
        if len(text) > 400:
            text = text[:400].rsplit(" ", 1)[0] + " … and more."
        return text

    def _speak_windows(self, text: str):
        """Speak via Windows SAPI through PowerShell — works from any thread."""
        text = self._clean_for_speech(text)
        safe = text.replace("'", " ").replace('"', " ").replace("\n", " ")
        # dynamic timeout: ~150 wpm + buffer
        word_count = len(safe.split())
        timeout    = max(15, int(word_count / 2.5) + 5)
        script = (
            f"Add-Type -AssemblyName System.Speech; "
            f"$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Rate = {self._sapi_rate}; "
            f"$s.Volume = {int(TTS_VOLUME * 100)}; "
            f"$s.Speak('{safe}');"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                timeout=timeout,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired:
            logger.warning("TTS timed out — response was too long.")
        except Exception as exc:
            logger.error("TTS subprocess error: %s", exc)

    def _worker(self):
        while self._running:
            try:
                text = self._queue.get(timeout=0.2)
                if platform.system() == "Windows":
                    self._speak_windows(text)
                else:
                    # Linux/macOS fallback
                    try:
                        import pyttsx3
                        engine = pyttsx3.init()
                        engine.say(text)
                        engine.runAndWait()
                    except Exception as exc:
                        logger.error("pyttsx3 error: %s", exc)
                self._queue.task_done()
            except queue.Empty:
                continue

    # ──────────────────────────────────────────────────────────────────────────

    def speak(self, text: str):
        """Queue text for speaking (non-blocking)."""
        logger.info("JARVIS says: %s", text)
        self._queue.put(text)

    def speak_sync(self, text: str):
        """Speak and block until done."""
        self.speak(text)
        self._queue.join()

    def shutdown(self):
        self._running = False
        self._thread.join(timeout=3)


# ─────────────────────────────────────────────────────────────────────────────


class SpeechRecognizer:
    """Continuous microphone listener — emits commands via callback."""

    def __init__(self, command_callback, mic_index: int = MIC_INDEX):
        self._recognizer       = sr.Recognizer()
        self._mic_index        = mic_index
        self._command_callback = command_callback
        self._listening        = False
        self._thread: threading.Thread | None = None
        self._calibrate()

    # ──────────────────────────────────────────────────────────────────────────

    def _make_mic(self) -> sr.Microphone:
        return sr.Microphone(device_index=self._mic_index)

    def _calibrate(self):
        logger.info("Calibrating microphone (index %d) …", self._mic_index)
        try:
            with self._make_mic() as source:
                # dynamic threshold — auto-adjusts to ambient noise
                self._recognizer.dynamic_energy_threshold = True
                self._recognizer.dynamic_energy_adjustment_damping = 0.15
                self._recognizer.adjust_for_ambient_noise(source, duration=1.5)
                # floor: never go below 200 so random noise isn't triggered
                self._recognizer.energy_threshold = max(self._recognizer.energy_threshold, 200)
                self._recognizer.pause_threshold       = 0.8   # seconds of silence = end of phrase
                self._recognizer.non_speaking_duration = 0.5
            logger.info("Calibration done. Energy threshold: %.0f",
                        self._recognizer.energy_threshold)
        except Exception as exc:
            logger.error("Mic calibration failed: %s", exc)

    def _transcribe(self, audio: sr.AudioData) -> str | None:
        try:
            text = self._recognizer.recognize_google(audio, language="en-IN")
            logger.debug("Heard: %s", text)
            # ignore very short noise transcriptions (1 word, < 3 chars)
            words = text.strip().split()
            if len(words) == 1 and len(words[0]) < 4:
                return None
            return text.lower().strip()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as exc:
            logger.error("Google STT unavailable: %s", exc)
            return None

    def _listen_loop(self):
        logger.info("Listening for wake word '%s' …", WAKE_WORD)
        consecutive_errors = 0
        while self._listening:
            try:
                with self._make_mic() as source:
                    audio = self._recognizer.listen(
                        source,
                        timeout=SPEECH_TIMEOUT,
                        phrase_time_limit=PHRASE_TIME_LIMIT,
                    )
                consecutive_errors = 0   # reset on success
                text = self._transcribe(audio)
                if not text:
                    continue
                logger.info("Transcribed: %s", text)

                if WAKE_WORD in text:
                    command = text.replace(WAKE_WORD, "").strip()
                    if command:
                        self._command_callback(command)
                    else:
                        self._command_callback("__wake__")

            except sr.WaitTimeoutError:
                continue
            except OSError:
                # microphone disconnected — wait and retry
                consecutive_errors += 1
                logger.warning("Microphone error — retrying (%d)…", consecutive_errors)
                time.sleep(min(consecutive_errors * 0.5, 3))
            except Exception as exc:
                consecutive_errors += 1
                logger.error("Listen loop error: %s", exc)
                # exponential back-off up to 5 sec on repeated network failures
                time.sleep(min(consecutive_errors * 0.5, 5))

    # ──────────────────────────────────────────────────────────────────────────

    def start(self):
        if self._listening:
            return
        self._listening = True
        self._thread = threading.Thread(target=self._listen_loop,
                                        daemon=True, name="SpeechListener")
        self._thread.start()

    def stop(self):
        self._listening = False
        if self._thread:
            self._thread.join(timeout=3)

    def listen_once(self, prompt_tts: "TextToSpeech | None" = None) -> str | None:
        """Single-shot blocking listen used after a bare wake word."""
        if prompt_tts:
            prompt_tts.speak("Yes?")
        try:
            with self._make_mic() as source:
                audio = self._recognizer.listen(
                    source, timeout=6, phrase_time_limit=PHRASE_TIME_LIMIT
                )
            return self._transcribe(audio)
        except sr.WaitTimeoutError:
            return None
        except Exception as exc:
            logger.error("listen_once error: %s", exc)
            return None


# ─────────────────────────────────────────────────────────────────────────────


class VoiceEngine:
    """Top-level facade — combines TTS + Speech Recognition."""

    def __init__(self, command_callback):
        self.tts        = TextToSpeech()
        self.recognizer = SpeechRecognizer(self._on_recognition)
        self._user_cb   = command_callback

    # ──────────────────────────────────────────────────────────────────────────

    def _on_recognition(self, text: str):
        if text == "__wake__":
            followup = self.recognizer.listen_once(self.tts)
            if followup:
                self._user_cb(followup)
            else:
                self.tts.speak("I didn't catch that. Please try again.")
        else:
            self._user_cb(text)

    def speak(self, text: str):
        self.tts.speak(text)

    def speak_sync(self, text: str):
        self.tts.speak_sync(text)

    def start(self):
        self.recognizer.start()

    def stop(self):
        self.recognizer.stop()
        self.tts.shutdown()
