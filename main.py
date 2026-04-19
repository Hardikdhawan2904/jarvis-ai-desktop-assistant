"""
JARVIS – Just A Rather Very Intelligent System
Main entry point. Wires all modules together and starts the event loop.
"""

import logging
import signal
import sys
import threading
import time
from dotenv import load_dotenv
load_dotenv()   # loads .env into os.environ before config reads them
from pathlib import Path

# ─── Bootstrap logging before importing modules ───────────────────────────────
from config import LOG_LEVEL, LOG_FILE, LOG_FORMAT, DATA_DIR, FACE_AUTH_ENABLED

DATA_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format=LOG_FORMAT,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(str(LOG_FILE), encoding="utf-8"),
    ],
)
# suppress noisy third-party debug chatter
for _noisy in ("httpcore", "httpx", "groq", "urllib3",
               "google.auth", "google.generativeai",
               "charset_normalizer", "PIL"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
logger = logging.getLogger("jarvis.main")

# ─── Module imports ───────────────────────────────────────────────────────────
from voice_engine       import VoiceEngine
from automation_module  import AutomationModule
from ai_chat_module     import AIChatModule
from utilities          import Utilities
from command_processor  import CommandProcessor
from face_authentication import FaceAuthenticator
from gesture_control    import GestureController

# ─────────────────────────────────────────────────────────────────────────────


class JARVIS:
    """
    Top-level orchestrator.

    Startup sequence
    ────────────────
    1. Face authentication (optional, skipped if FACE_AUTH_ENABLED=False)
    2. Module initialisation
    3. GUI launch (if PyQt5 available)
    4. Voice listener start
    5. Main event loop
    """

    def __init__(self, gui: bool = True):
        logger.info("=" * 60)
        logger.info("  JARVIS – Booting up …")
        logger.info("=" * 60)

        self._gui_enabled = gui
        self._running     = False
        self._window      = None
        self._app         = None

        # ── Core modules ──────────────────────────────────────────────────
        self._auto      = AutomationModule()
        self._ai        = AIChatModule()
        self._util      = Utilities(reminder_callback=self._on_reminder)
        self._face_auth = FaceAuthenticator()
        self._gesture   = GestureController(screenshot_callback=self._auto.take_screenshot)

        # voice engine receives commands via callback
        self._voice = VoiceEngine(command_callback=self._on_voice_command)

        # command processor wires everything together
        self._processor = CommandProcessor(
            automation   = self._auto,
            utilities    = self._util,
            ai_chat      = self._ai,
            voice_engine = self._voice,
            gesture      = self._gesture,
        )

    # ─── Lifecycle ────────────────────────────────────────────────────────────

    def run(self):
        signal.signal(signal.SIGINT,  lambda *_: self.shutdown())
        signal.signal(signal.SIGTERM, lambda *_: self.shutdown())

        # ── 1. Create QApplication first (needed for auth window) ─────────
        from PyQt5.QtWidgets import QApplication
        self._app = QApplication.instance() or QApplication(sys.argv)

        if self._gui_enabled and not args_no_face_auth:
            # ── 2. Show face login/signup window ─────────────────────────
            self._show_auth_window()
            # exec_ blocks here until auth completes or window is closed
            self._app.exec_()
            if not self._running:
                return   # user closed the window without authenticating
        else:
            self._speak_and_log("JARVIS online. All systems are ready.")
            self._running = True
            self._launch_main_window()
            self._start_services()
            self._app.exec_()

    def _show_auth_window(self):
        from auth_window import AuthWindow
        self._auth_win = AuthWindow()
        self._auth_win.auth_complete.connect(self._on_auth_complete)
        self._auth_win.show()

        # if user closes auth window without logging in → exit
        self._auth_win.destroyed.connect(lambda: (
            self.shutdown() if not self._running else None
        ))

    def _on_auth_complete(self, name: str):
        logger.info("Authentication successful: %s", name)
        self._running = True
        self._speak_and_log(f"Welcome, {name}. All systems online.")
        self._launch_main_window()
        self._start_services()

    def _launch_main_window(self):
        from ui_dashboard import create_app
        try:
            _, self._window = create_app()
            self._window.set_text_command_handler(self._on_text_command)
            self._window.set_mic_handler(self._voice.recognizer.listen_once)
        except Exception as exc:
            logger.error("GUI error: %s", exc)
            self._window = None

    def _start_services(self):
        self._voice.start()
        self._log_system("Voice recognition active. Say 'Jarvis' followed by a command.")

    def shutdown(self):
        logger.info("Shutting down JARVIS …")
        self._running = False
        self._voice.stop()
        self._gesture.stop()
        if self._app:
            self._app.quit()

    # ─── GUI ──────────────────────────────────────────────────────────────────

    # ─── Command Handling ─────────────────────────────────────────────────────

    def _on_voice_command(self, text: str):
        """Called from the speech recognition thread."""
        if self._window:
            self._window.show_command(text)
            self._window.set_listening(True)
        self._dispatch(text)
        if self._window:
            self._window.set_listening(False)

    def _on_text_command(self, text: str):
        """Called from the GUI thread when the user types a command."""
        if self._window:
            self._window.show_command(text)
        threading.Thread(target=self._dispatch, args=(text,), daemon=True).start()

    def _dispatch(self, text: str):
        response = self._processor.process(text)
        if response == "__EXIT__":
            self._speak_and_log("Goodbye. JARVIS signing off.")
            self.shutdown()
            return
        self._speak_and_log(response)

    # ─── Utilities ────────────────────────────────────────────────────────────

    def _speak_and_log(self, text: str):
        logger.info("JARVIS: %s", text)
        if self._window:
            self._window.show_response(text)
        self._voice.speak(text)

    def _log_system(self, text: str):
        logger.info("[SYS] %s", text)
        if self._window:
            self._window.show_system(text)

    def _on_reminder(self, reminder_text: str):
        msg = f"Reminder: {reminder_text}"
        self._speak_and_log(msg)

    # ── Convenience class methods ─────────────────────────────────────────────

    @classmethod
    def enroll_face(cls, name: str):
        """Run face enrolment as a standalone task (no voice / GUI)."""
        auth = FaceAuthenticator()
        result = auth.enroll_user(name)
        print(result)

    @classmethod
    def start_gesture_only(cls):
        """Launch only the gesture controller (for testing)."""
        gc = GestureController()
        gc.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            gc.stop()


# ─────────────────────────────────────────────────────────────────────────────


def _parse_args():
    import argparse
    p = argparse.ArgumentParser(description="JARVIS AI Desktop Assistant")
    p.add_argument("--no-gui",       action="store_true", help="Run without GUI")
    p.add_argument("--no-face-auth", action="store_true", help="Skip face authentication")
    p.add_argument("--enroll",       metavar="NAME",      help="Enroll a new face")
    p.add_argument("--gesture-test", action="store_true", help="Test gesture control only")
    return p.parse_args()


if __name__ == "__main__":
    args = _parse_args()

    if args.enroll:
        JARVIS.enroll_face(args.enroll)
        sys.exit(0)

    if args.gesture_test:
        JARVIS.start_gesture_only()
        sys.exit(0)

    # expose flag as module-level so JARVIS.run() can read it
    args_no_face_auth = args.no_face_auth

    jarvis = JARVIS(gui=not args.no_gui)
    jarvis.run()
