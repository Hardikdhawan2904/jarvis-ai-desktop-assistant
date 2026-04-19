"""
JARVIS Face Authentication Window
Futuristic login / signup UI using PyQt5 + face_recognition + OpenCV.
"""

import logging
import pickle
import threading
import time
from pathlib import Path

import cv2
import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread, QRect
from PyQt5.QtGui import (
    QColor, QFont, QImage, QPainter, QPen, QPixmap,
    QLinearGradient, QBrush,
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QFrame, QStackedWidget,
    QGraphicsDropShadowEffect, QSizePolicy, QMessageBox,
)

from config import (
    FACE_MODELS_PATH, FACE_TOLERANCE, GESTURE_CAMERA_INDEX, UI,
)

logger = logging.getLogger(__name__)

try:
    import face_recognition
    _FR_AVAILABLE = True
except ImportError:
    _FR_AVAILABLE = False
    logger.warning("face_recognition not installed.")


# ─── helpers ──────────────────────────────────────────────────────────────────

def _qss_btn(bg: str, hover: str, text: str = "white") -> str:
    return f"""
        QPushButton {{
            background: {bg};
            color: {text};
            border: none;
            border-radius: 8px;
            padding: 12px 28px;
            font-size: 14px;
            font-weight: bold;
            letter-spacing: 1px;
        }}
        QPushButton:hover {{ background: {hover}; }}
        QPushButton:disabled {{ background: #1a2a3a; color: #3a5a7a; }}
    """


def _shadow(widget, colour="#00d4ff", blur=20):
    ef = QGraphicsDropShadowEffect()
    ef.setBlurRadius(blur)
    ef.setColor(QColor(colour))
    ef.setOffset(0, 0)
    widget.setGraphicsEffect(ef)


# ─── Camera thread ────────────────────────────────────────────────────────────


class CameraThread(QThread):
    """Continuously grabs frames and emits them + any detected face encoding."""

    frame_ready   = pyqtSignal(QImage)
    face_detected = pyqtSignal(bool, object)   # (found, encoding|None)

    def __init__(self, camera_index: int = GESTURE_CAMERA_INDEX):
        super().__init__()
        self._camera_index = camera_index
        self._running      = False
        self._detect       = True

    def run(self):
        cap = cv2.VideoCapture(self._camera_index)
        self._running = True
        while self._running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            frame = cv2.flip(frame, 1)

            # ── face detection ─────────────────────────────────────────────
            if _FR_AVAILABLE and self._detect:
                small  = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
                rgb    = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                locs   = face_recognition.face_locations(rgb)
                encs   = face_recognition.face_encodings(rgb, locs)

                # draw box on original frame
                for (top, right, bottom, left) in locs:
                    t, r, b, l = top*2, right*2, bottom*2, left*2
                    cv2.rectangle(frame, (l, t), (r, b), (0, 212, 255), 2)
                    # corner decorations
                    sz = 15
                    for cx, cy, dx, dy in [(l,t,1,1),(r,t,-1,1),(l,b,1,-1),(r,b,-1,-1)]:
                        cv2.line(frame, (cx, cy), (cx+dx*sz, cy), (0, 255, 200), 3)
                        cv2.line(frame, (cx, cy), (cx, cy+dy*sz), (0, 255, 200), 3)

                self.face_detected.emit(len(encs) > 0, encs[0] if encs else None)
            else:
                self.face_detected.emit(False, None)

            # ── convert to QImage ──────────────────────────────────────────
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch  = rgb_frame.shape
            qi = QImage(rgb_frame.data, w, h, ch * w, QImage.Format_RGB888)
            self.frame_ready.emit(qi.copy())

            time.sleep(0.03)   # ~30 fps

        cap.release()

    def stop(self):
        self._running = False
        self.wait()


# ─── Camera widget ────────────────────────────────────────────────────────────


class CameraWidget(QLabel):
    """Displays the live webcam feed with a futuristic overlay."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(400, 300)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(f"background: #050510; border: 2px solid {UI['accent_blue']}; border-radius: 10px;")
        self._status = "Initialising camera …"
        self._has_face = False

    def update_frame(self, image: QImage):
        pix = QPixmap.fromImage(image).scaled(
            self.width(), self.height(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.setPixmap(pix)

    def set_face_detected(self, detected: bool):
        self._has_face = detected
        colour = UI["accent_green"] if detected else UI["accent_blue"]
        self.setStyleSheet(f"background:#050510; border:2px solid {colour}; border-radius:10px;")

    def set_status(self, text: str):
        self._status = text
        if not self.pixmap():
            self.setText(text)


# ─── Face database helpers ────────────────────────────────────────────────────


def _load_db() -> dict:
    p = Path(FACE_MODELS_PATH)
    if p.exists():
        try:
            return pickle.loads(p.read_bytes())
        except Exception:
            pass
    return {"encodings": [], "names": []}


def _save_db(data: dict):
    p = Path(FACE_MODELS_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(pickle.dumps(data))


def _user_exists(name: str) -> bool:
    db = _load_db()
    return name.lower() in [n.lower() for n in db["names"]]


# ─── Welcome screen ───────────────────────────────────────────────────────────


class WelcomeScreen(QWidget):
    go_login  = pyqtSignal()
    go_signup = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(28)

        # logo
        logo = QLabel("⬡  J A R V I S")
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet(f"color:{UI['accent_cyan']}; font-size:36px; font-weight:bold; letter-spacing:10px;")
        _shadow(logo)
        lay.addWidget(logo)

        sub = QLabel("Just A Rather Very Intelligent System")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet(f"color:{UI['text_secondary']}; font-size:12px; letter-spacing:3px;")
        lay.addWidget(sub)

        lay.addSpacing(20)

        desc = QLabel("Secure face-recognition access control")
        desc.setAlignment(Qt.AlignCenter)
        desc.setStyleSheet(f"color:{UI['text_secondary']}; font-size:11px;")
        lay.addWidget(desc)

        lay.addSpacing(10)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(20)

        btn_login = QPushButton("🔓  LOGIN")
        btn_login.setStyleSheet(_qss_btn(UI["accent_blue"], UI["accent_cyan"], "white"))
        btn_login.setFixedWidth(180)
        btn_login.clicked.connect(self.go_login)
        _shadow(btn_login, UI["accent_blue"])

        btn_signup = QPushButton("✚  SIGN UP")
        btn_signup.setStyleSheet(_qss_btn("#1a3a2a", UI["accent_green"], UI["accent_green"]))
        btn_signup.setFixedWidth(180)
        btn_signup.clicked.connect(self.go_signup)

        btn_row.addWidget(btn_login)
        btn_row.addWidget(btn_signup)
        lay.addLayout(btn_row)


# ─── Login screen ─────────────────────────────────────────────────────────────


class LoginScreen(QWidget):
    login_success = pyqtSignal(str)   # emits the verified name
    go_back       = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._camera   = CameraThread()
        self._scanning = False
        self._db       = _load_db()
        self._build()
        self._camera.frame_ready.connect(self._cam_widget.update_frame)
        self._camera.face_detected.connect(self._on_face)
        self._camera.start()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(16)

        title = QLabel("FACE LOGIN")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"color:{UI['accent_cyan']}; font-size:22px; font-weight:bold; letter-spacing:6px;")
        lay.addWidget(title)

        self._cam_widget = CameraWidget()
        lay.addWidget(self._cam_widget, alignment=Qt.AlignCenter)

        self._status = QLabel("Position your face in front of the camera")
        self._status.setAlignment(Qt.AlignCenter)
        self._status.setStyleSheet(f"color:{UI['text_secondary']}; font-size:12px;")
        lay.addWidget(self._status)

        self._scan_btn = QPushButton("🔍  SCAN MY FACE")
        self._scan_btn.setStyleSheet(_qss_btn(UI["accent_blue"], UI["accent_cyan"]))
        self._scan_btn.setFixedWidth(220)
        self._scan_btn.clicked.connect(self._do_scan)
        lay.addWidget(self._scan_btn, alignment=Qt.AlignCenter)

        back = QPushButton("← Back")
        back.setStyleSheet(_qss_btn("#0a0a20", "#1a2a4a", UI["text_secondary"]))
        back.setFixedWidth(100)
        back.clicked.connect(self._go_back)
        lay.addWidget(back, alignment=Qt.AlignCenter)

        self._current_enc = None

    def _on_face(self, detected: bool, enc):
        self._cam_widget.set_face_detected(detected)
        if detected:
            self._current_enc = enc
            self._status.setText("Face detected ✓ — click Scan to verify")
            self._status.setStyleSheet(f"color:{UI['accent_green']}; font-size:12px;")
        else:
            self._current_enc = None
            self._status.setText("No face detected — look at the camera")
            self._status.setStyleSheet(f"color:{UI['text_secondary']}; font-size:12px;")

    def _do_scan(self):
        if not _FR_AVAILABLE:
            self._show_error("face_recognition library not installed.")
            return
        if not self._db["encodings"]:
            self._show_error("No users enrolled yet.\nPlease sign up first.")
            return
        if self._current_enc is None:
            self._status.setText("No face in frame — please look at the camera")
            self._status.setStyleSheet(f"color:{UI['accent_red']}; font-size:12px;")
            return

        self._scan_btn.setEnabled(False)
        self._scan_btn.setText("Scanning …")

        distances = face_recognition.face_distance(
            self._db["encodings"], self._current_enc
        )
        min_idx = int(np.argmin(distances))

        if distances[min_idx] <= FACE_TOLERANCE:
            name = self._db["names"][min_idx]
            self._status.setText(f"✓  Welcome back, {name}!")
            self._status.setStyleSheet(f"color:{UI['accent_green']}; font-size:13px; font-weight:bold;")
            QTimer.singleShot(800, lambda: self.login_success.emit(name))
        else:
            self._status.setText("✗  Face not recognised. Please try again or sign up.")
            self._status.setStyleSheet(f"color:{UI['accent_red']}; font-size:12px;")
            self._scan_btn.setEnabled(True)
            self._scan_btn.setText("🔍  SCAN MY FACE")

    def _show_error(self, msg: str):
        self._status.setText(msg)
        self._status.setStyleSheet(f"color:{UI['accent_red']}; font-size:12px;")

    def _go_back(self):
        self._camera.stop()
        self.go_back.emit()

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        self._db = _load_db()
        if not self._camera.isRunning():
            self._camera = CameraThread()
            self._camera.frame_ready.connect(self._cam_widget.update_frame)
            self._camera.face_detected.connect(self._on_face)
            self._camera.start()

    def hideEvent(self, e):  # noqa: N802
        super().hideEvent(e)
        self._camera.stop()


# ─── Signup screen ────────────────────────────────────────────────────────────


class SignupScreen(QWidget):
    signup_success = pyqtSignal(str)
    go_back        = pyqtSignal()

    _SAMPLES_NEEDED = 8

    def __init__(self):
        super().__init__()
        self._samples:  list = []
        self._camera    = CameraThread()
        self._capturing = False
        self._build()
        self._camera.frame_ready.connect(self._cam_widget.update_frame)
        self._camera.face_detected.connect(self._on_face)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(14)

        title = QLabel("CREATE ACCOUNT")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"color:{UI['accent_green']}; font-size:22px; font-weight:bold; letter-spacing:6px;")
        lay.addWidget(title)

        # name input
        name_row = QHBoxLayout()
        name_lbl = QLabel("Your Name:")
        name_lbl.setStyleSheet(f"color:{UI['text_secondary']}; font-size:12px;")
        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("Enter your name …")
        self._name_input.setFixedWidth(260)
        self._name_input.setStyleSheet(f"""
            QLineEdit {{
                background:{UI['bg_secondary']};
                color:{UI['text_primary']};
                border:1px solid {UI['accent_blue']};
                border-radius:6px;
                padding:8px 12px;
                font-size:13px;
            }}
            QLineEdit:focus {{ border-color:{UI['accent_cyan']}; }}
        """)
        name_row.addWidget(name_lbl)
        name_row.addWidget(self._name_input)
        lay.addLayout(name_row)

        self._cam_widget = CameraWidget()
        lay.addWidget(self._cam_widget, alignment=Qt.AlignCenter)

        # progress bar (sample count)
        self._progress_label = QLabel(f"Samples: 0 / {self._SAMPLES_NEEDED}")
        self._progress_label.setAlignment(Qt.AlignCenter)
        self._progress_label.setStyleSheet(f"color:{UI['text_secondary']}; font-size:11px;")
        lay.addWidget(self._progress_label)

        self._prog_bar = QFrame()
        self._prog_bar.setFixedSize(400, 8)
        self._prog_bar.setStyleSheet(f"background:#0a1a2a; border-radius:4px;")
        lay.addWidget(self._prog_bar, alignment=Qt.AlignCenter)

        self._prog_fill = QFrame(self._prog_bar)
        self._prog_fill.setFixedSize(0, 8)
        self._prog_fill.setStyleSheet(f"background:{UI['accent_green']}; border-radius:4px;")

        self._status = QLabel("Enter your name and click Start Capture")
        self._status.setAlignment(Qt.AlignCenter)
        self._status.setStyleSheet(f"color:{UI['text_secondary']}; font-size:12px;")
        lay.addWidget(self._status)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)

        self._capture_btn = QPushButton("📸  START CAPTURE")
        self._capture_btn.setStyleSheet(_qss_btn(UI["accent_green"], "#00cc66", "black"))
        self._capture_btn.setFixedWidth(200)
        self._capture_btn.clicked.connect(self._toggle_capture)

        back = QPushButton("← Back")
        back.setStyleSheet(_qss_btn("#0a0a20", "#1a2a4a", UI["text_secondary"]))
        back.setFixedWidth(100)
        back.clicked.connect(self._go_back)

        btn_row.addWidget(self._capture_btn)
        btn_row.addWidget(back)
        lay.addLayout(btn_row)

        self._current_enc = None
        self._face_present = False

    def _on_face(self, detected: bool, enc):
        self._cam_widget.set_face_detected(detected)
        self._face_present = detected
        self._current_enc  = enc
        if self._capturing and detected and enc is not None:
            self._auto_capture()

    def _toggle_capture(self):
        name = self._name_input.text().strip()
        if not name:
            self._set_status("Please enter your name first.", "red")
            return
        if _user_exists(name):
            self._set_status(f"'{name}' already registered. Use a different name.", "red")
            return
        self._capturing = not self._capturing
        if self._capturing:
            self._samples.clear()
            self._update_progress()
            self._capture_btn.setText("⏹  STOP")
            self._capture_btn.setStyleSheet(_qss_btn(UI["accent_red"], "#cc0033"))
            self._set_status("Look at the camera — capturing automatically …", "cyan")
        else:
            self._capture_btn.setText("📸  START CAPTURE")
            self._capture_btn.setStyleSheet(_qss_btn(UI["accent_green"], "#00cc66", "black"))
            self._set_status("Capture stopped.", "secondary")

    _last_capture = 0.0

    def _auto_capture(self):
        now = time.time()
        if now - self._last_capture < 0.6:   # max ~1.5 samples/sec
            return
        self._last_capture = now
        self._samples.append(self._current_enc)
        self._update_progress()

        if len(self._samples) >= self._SAMPLES_NEEDED:
            self._capturing = False
            self._finish_signup()

    def _update_progress(self):
        n    = len(self._samples)
        pct  = n / self._SAMPLES_NEEDED
        fill = int(400 * pct)
        self._prog_fill.setFixedWidth(fill)
        self._progress_label.setText(f"Samples: {n} / {self._SAMPLES_NEEDED}")

    def _finish_signup(self):
        name = self._name_input.text().strip()
        db   = _load_db()
        for enc in self._samples:
            db["encodings"].append(enc)
            db["names"].append(name)
        _save_db(db)

        self._set_status(f"✓  Account created for '{name}'!", "green")
        self._capture_btn.setEnabled(False)
        logger.info("Enrolled %d samples for '%s'", len(self._samples), name)
        QTimer.singleShot(1200, lambda: self.signup_success.emit(name))

    def _set_status(self, text: str, colour: str = "secondary"):
        colours = {
            "green":     UI["accent_green"],
            "red":       UI["accent_red"],
            "cyan":      UI["accent_cyan"],
            "secondary": UI["text_secondary"],
        }
        self._status.setText(text)
        self._status.setStyleSheet(f"color:{colours.get(colour, UI['text_secondary'])}; font-size:12px;")

    def _go_back(self):
        self._capturing = False
        self._camera.stop()
        self._samples.clear()
        self._update_progress()
        self.go_back.emit()

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        self._samples.clear()
        self._update_progress()
        self._capture_btn.setEnabled(True)
        self._capture_btn.setText("📸  START CAPTURE")
        self._capture_btn.setStyleSheet(_qss_btn(UI["accent_green"], "#00cc66", "black"))
        self._set_status("Enter your name and click Start Capture")
        if not self._camera.isRunning():
            self._camera = CameraThread()
            self._camera.frame_ready.connect(self._cam_widget.update_frame)
            self._camera.face_detected.connect(self._on_face)
            self._camera.start()

    def hideEvent(self, e):  # noqa: N802
        super().hideEvent(e)
        self._capturing = False
        self._camera.stop()


# ─── Main Auth Window ─────────────────────────────────────────────────────────


class AuthWindow(QWidget):
    """
    Stacked window: Welcome → Login or Signup → emits auth_complete(name).
    """
    auth_complete = pyqtSignal(str)   # name of verified/new user

    def __init__(self):
        super().__init__()
        self.setWindowTitle("JARVIS – Secure Access")
        self.setFixedSize(540, 620)
        self.setStyleSheet(f"""
            QWidget {{
                background: {UI['bg_primary']};
                color: {UI['text_primary']};
                font-family: {UI['font_family']};
            }}
        """)
        self._build()

    def _build(self):
        self._stack = QStackedWidget(self)
        self._stack.setGeometry(0, 0, 540, 620)

        self._welcome = WelcomeScreen()
        self._login   = LoginScreen()
        self._signup  = SignupScreen()

        self._stack.addWidget(self._welcome)   # index 0
        self._stack.addWidget(self._login)     # index 1
        self._stack.addWidget(self._signup)    # index 2

        # ── signals ────────────────────────────────────────────────────────
        self._welcome.go_login.connect(lambda: self._stack.setCurrentIndex(1))
        self._welcome.go_signup.connect(lambda: self._stack.setCurrentIndex(2))

        self._login.go_back.connect(lambda: self._stack.setCurrentIndex(0))
        self._login.login_success.connect(self._on_auth)

        self._signup.go_back.connect(lambda: self._stack.setCurrentIndex(0))
        self._signup.signup_success.connect(self._on_signup_done)

        self._stack.setCurrentIndex(0)

    def _on_auth(self, name: str):
        self.auth_complete.emit(name)
        self.close()

    def _on_signup_done(self, name: str):
        # after signup, go directly to login
        self._stack.setCurrentIndex(1)


# ─── Standalone launcher (for testing) ───────────────────────────────────────

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    win = AuthWindow()
    win.auth_complete.connect(lambda n: print(f"Authenticated: {n}"))
    win.show()
    sys.exit(app.exec_())
