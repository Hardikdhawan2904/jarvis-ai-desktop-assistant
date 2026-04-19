"""
JARVIS Futuristic GUI Dashboard
Dark-themed HUD with animated elements, system stats, and a command log.
"""

import logging
import math
import sys
import time
from datetime import datetime

import psutil
from PyQt5.QtCore import (
    Qt, QTimer, QPoint, pyqtSignal, QRect, QSize,
    QPropertyAnimation, QEasingCurve,
)
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QFont, QBrush,
    QLinearGradient, QRadialGradient, QPainterPath,
)
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QTextEdit, QPushButton, QFrame, QSizePolicy, QLineEdit,
    QGraphicsDropShadowEffect,
)

from config import UI

logger = logging.getLogger(__name__)


def _qc(hex_: str, alpha: int = 255) -> QColor:
    c = QColor(hex_)
    c.setAlpha(alpha)
    return c


# ─────────────────────────────────────────────────────────────────────────────


class HUDRing(QWidget):
    """
    Layered animated HUD ring.
    - Outer arc: rotating double-arc sweep
    - Middle ring: dashed orbit ring
    - Inner ring: solid, colour-shifts on listening
    - Core: glowing dot with status text
    - Pulse waves radiate outward when listening
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._angle      = 0.0
        self._angle2     = 0.0
        self._pulse_r    = 0.0
        self._pulse_a    = 0
        self._listening  = False
        self._glow       = 0.0
        self._glow_dir   = 1
        self._tick_n     = 0
        self.setMinimumSize(260, 260)
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(16)

    def set_listening(self, v: bool):
        self._listening = v
        if not v:
            self._pulse_r = 0.0

    def _tick(self):
        self._angle  = (self._angle  + 1.2) % 360
        self._angle2 = (self._angle2 - 0.7) % 360
        self._tick_n += 1

        self._glow += 0.03 * self._glow_dir
        if self._glow >= 1.0:
            self._glow_dir = -1
        elif self._glow <= 0.0:
            self._glow_dir = 1

        if self._listening:
            self._pulse_r += 1.8
            self._pulse_a = max(0, 200 - int(self._pulse_r * 2.0))
            if self._pulse_r > 100:
                self._pulse_r = 0.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        W, H = self.width(), self.height()
        cx, cy = W // 2, H // 2
        R = min(cx, cy) - 14

        # ── background disc ───────────────────────────────────────────────
        bg = QRadialGradient(cx, cy, R)
        bg.setColorAt(0.0, QColor(8, 12, 40, 220))
        bg.setColorAt(0.6, QColor(4, 6, 22, 180))
        bg.setColorAt(1.0, QColor(2, 2, 10, 100))
        p.setBrush(QBrush(bg))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - R, cy - R, 2*R, 2*R)

        # ── pulse wave (listening only) ───────────────────────────────────
        if self._listening and self._pulse_r > 0:
            pr = int(R * 0.55 + self._pulse_r)
            col = QColor(0, 212, 255, self._pulse_a)
            p.setPen(QPen(col, 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(cx - pr, cy - pr, 2*pr, 2*pr)

        # ── outer rotating arcs ───────────────────────────────────────────
        p.setBrush(Qt.NoBrush)
        outer_col = _qc(UI["accent_cyan"])
        pen = QPen(outer_col, 2.5)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        a = int(-self._angle * 16)
        p.drawArc(cx-R, cy-R, 2*R, 2*R, a,          100*16)
        p.drawArc(cx-R, cy-R, 2*R, 2*R, a + 180*16,  60*16)

        # second arc layer (counter-rotating)
        pen2 = QPen(_qc(UI["accent_blue"], 160), 1.5, Qt.DashLine)
        p.setPen(pen2)
        a2 = int(-self._angle2 * 16)
        p.drawArc(cx-R, cy-R, 2*R, 2*R, a2, 80*16)

        # ── middle dashed ring ────────────────────────────────────────────
        r2 = int(R * 0.76)
        p.setPen(QPen(_qc(UI["accent_blue"], 100), 1, Qt.DashLine))
        p.drawEllipse(cx-r2, cy-r2, 2*r2, 2*r2)

        # ── tick marks on middle ring ─────────────────────────────────────
        p.setPen(QPen(_qc(UI["accent_cyan"], 120), 1))
        for deg in range(0, 360, 30):
            rad = math.radians(deg)
            x1  = cx + (r2 - 4) * math.cos(rad)
            y1  = cy + (r2 - 4) * math.sin(rad)
            x2  = cx + (r2 + 4) * math.cos(rad)
            y2  = cy + (r2 + 4) * math.sin(rad)
            p.drawLine(int(x1), int(y1), int(x2), int(y2))

        # ── inner ring (colour-shifts while listening) ────────────────────
        r3 = int(R * 0.52)
        if self._listening:
            alpha = int(180 + 60 * self._glow)
            inner_col = QColor(0, 212, 255, alpha)
        else:
            inner_col = _qc(UI["accent_blue"], 180)
        p.setPen(QPen(inner_col, 2))
        p.drawEllipse(cx-r3, cy-r3, 2*r3, 2*r3)

        # ── glowing core ──────────────────────────────────────────────────
        dot_r = int(R * 0.10)
        glow_r = int(dot_r * (1.8 + 0.4 * self._glow))
        glow = QRadialGradient(cx, cy, glow_r)
        glow_a = int(120 + 60 * self._glow)
        glow.setColorAt(0.0, QColor(0, 212, 255, glow_a))
        glow.setColorAt(1.0, QColor(0, 212, 255, 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - glow_r, cy - glow_r, 2*glow_r, 2*glow_r)

        p.setBrush(QBrush(_qc(UI["accent_cyan"])))
        p.drawEllipse(cx - dot_r, cy - dot_r, 2*dot_r, 2*dot_r)

        # ── status text ───────────────────────────────────────────────────
        label = "LISTENING" if self._listening else "JARVIS"
        col   = UI["accent_cyan"] if self._listening else UI["text_primary"]
        p.setPen(_qc(col))
        p.setFont(QFont(UI["font_family"], 10, QFont.Bold))
        p.drawText(QRect(cx-R, cy+dot_r+4, 2*R, 22), Qt.AlignCenter, label)


# ─────────────────────────────────────────────────────────────────────────────


class StatBar(QWidget):
    """Single labelled progress bar."""

    def __init__(self, label: str, colour: str, parent=None):
        super().__init__(parent)
        self._label  = label
        self._colour = colour
        self._value  = 0.0
        self.setFixedHeight(36)

    def set_value(self, v: float):
        self._value = max(0.0, min(100.0, v))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()

        lw = 36
        p.setPen(_qc(UI["text_secondary"]))
        p.setFont(QFont(UI["font_family"], 8))
        p.drawText(0, 0, lw, H, Qt.AlignVCenter | Qt.AlignLeft, self._label)

        bx, by = lw + 4, H // 2 - 4
        bw, bh = W - lw - 8, 8

        # track
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 30, 55))
        p.drawRoundedRect(bx, by, bw, bh, 4, 4)

        # fill with gradient
        fw = max(0, int(bw * self._value / 100))
        if fw > 0:
            grad = QLinearGradient(bx, 0, bx + bw, 0)
            base = QColor(self._colour)
            bright = base.lighter(140)
            grad.setColorAt(0.0, base)
            grad.setColorAt(1.0, bright)
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(bx, by, fw, bh, 4, 4)

        # value text
        p.setPen(_qc(self._colour))
        p.setFont(QFont(UI["font_family"], 8, QFont.Bold))
        p.drawText(bx + bw + 4, 0, 36, H, Qt.AlignVCenter | Qt.AlignLeft,
                   f"{self._value:.0f}%")


class SystemPanel(QWidget):
    """CPU / RAM / Battery bars updated every 2 s."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        self._cpu_bar = StatBar("CPU", UI["accent_cyan"])
        self._ram_bar = StatBar("RAM", UI["accent_blue"])
        self._bat_bar = StatBar("BAT", UI["accent_green"])

        for bar in (self._cpu_bar, self._ram_bar, self._bat_bar):
            layout.addWidget(bar)

        t = QTimer(self)
        t.timeout.connect(self._refresh)
        t.start(2000)
        self._refresh()

    def _refresh(self):
        self._cpu_bar.set_value(psutil.cpu_percent())
        self._ram_bar.set_value(psutil.virtual_memory().percent)
        bat = psutil.sensors_battery()
        self._bat_bar.set_value(bat.percent if bat else 100)


# ─────────────────────────────────────────────────────────────────────────────


class ClockWidget(QWidget):
    """Live clock + date display."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(50)
        t = QTimer(self)
        t.timeout.connect(self.update)
        t.start(1000)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = datetime.now()
        p.setPen(_qc(UI["accent_cyan"]))
        p.setFont(QFont(UI["font_family"], 18, QFont.Bold))
        p.drawText(self.rect(), Qt.AlignCenter,
                   now.strftime("%H:%M:%S"))
        p.setPen(_qc(UI["text_secondary"]))
        p.setFont(QFont(UI["font_family"], 9))
        p.drawText(QRect(0, 30, self.width(), 18), Qt.AlignCenter,
                   now.strftime("%A, %d %B %Y"))


# ─────────────────────────────────────────────────────────────────────────────


class CommandLog(QTextEdit):
    """Styled scrollable conversation log."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setStyleSheet(f"""
            QTextEdit {{
                background-color: {UI['bg_secondary']};
                color: {UI['text_primary']};
                border: 1px solid #1a2a4a;
                border-radius: 8px;
                font-family: 'Courier New', monospace;
                font-size: 11px;
                padding: 8px;
                selection-background-color: {UI['accent_blue']};
            }}
            QScrollBar:vertical {{
                background: {UI['bg_primary']};
                width: 6px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {UI['accent_blue']};
                border-radius: 3px;
            }}
        """)

    def _ts(self) -> str:
        return datetime.now().strftime("%H:%M:%S")

    def append_user(self, text: str):
        self.append(
            f'<span style="color:#506070;">[{self._ts()}]</span> '
            f'<span style="color:#00d4ff; font-weight:bold;">YOU </span>'
            f'<span style="color:#e0f0ff;">{text}</span>'
        )
        self._scroll()

    def append_jarvis(self, text: str):
        self.append(
            f'<span style="color:#506070;">[{self._ts()}]</span> '
            f'<span style="color:#00ff88; font-weight:bold;">JARVIS </span>'
            f'<span style="color:#b8d8f0;">{text}</span>'
        )
        self._scroll()

    def append_system(self, text: str):
        self.append(
            f'<span style="color:#506070;">[{self._ts()}] '
            f'<i>SYS: {text}</i></span>'
        )
        self._scroll()

    def _scroll(self):
        sb = self.verticalScrollBar()
        sb.setValue(sb.maximum())


# ─────────────────────────────────────────────────────────────────────────────


def _shadow(radius: int = 18, colour: str = "#00d4ff", alpha: int = 80) -> QGraphicsDropShadowEffect:
    fx = QGraphicsDropShadowEffect()
    fx.setBlurRadius(radius)
    c = QColor(colour)
    c.setAlpha(alpha)
    fx.setColor(c)
    fx.setOffset(0, 0)
    return fx


def _card(widget: QWidget, border_colour: str = "#0066ff") -> QFrame:
    """Wrap a widget in a styled card frame."""
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{
            background: {UI['bg_secondary']};
            border: 1px solid {border_colour};
            border-radius: 10px;
        }}
    """)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.addWidget(widget)
    return frame


# ─────────────────────────────────────────────────────────────────────────────


class JarvisWindow(QMainWindow):
    sig_command  = pyqtSignal(str)
    sig_response = pyqtSignal(str)
    sig_system   = pyqtSignal(str)
    sig_listen   = pyqtSignal(bool)
    sig_mic_text = pyqtSignal(str)   # transcribed text from mic button

    def __init__(self):
        super().__init__()
        self._text_command_handler = None
        self._mic_handler = None      # set by main.py
        self._setup_window()
        self._build_ui()
        self._connect_signals()

    def _setup_window(self):
        self.setWindowTitle("JARVIS  –  AI Desktop Assistant")
        self.setMinimumSize(900, 640)
        self.resize(1100, 720)
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background-color: {UI['bg_primary']};
                color: {UI['text_primary']};
                font-family: {UI['font_family']};
            }}
        """)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        # ── LEFT PANEL ───────────────────────────────────────────────────
        left = QVBoxLayout()
        left.setSpacing(10)

        # HUD ring
        self.hud = HUDRing()
        self.hud.setGraphicsEffect(_shadow(30, UI["accent_cyan"], 70))
        left.addWidget(self.hud, alignment=Qt.AlignHCenter)

        # status badge
        self._status = QLabel("STANDBY")
        self._status.setAlignment(Qt.AlignCenter)
        self._status.setStyleSheet(
            f"color: {UI['accent_blue']}; font-size: 11px; "
            f"font-weight: bold; letter-spacing: 4px; padding: 2px 0;"
        )
        left.addWidget(self._status)

        # divider
        div = QFrame(); div.setFrameShape(QFrame.HLine)
        div.setStyleSheet(f"color: {UI['accent_blue']}; opacity: 0.3;")
        left.addWidget(div)

        # clock
        self._clock = ClockWidget()
        left.addWidget(self._clock)

        # divider
        div2 = QFrame(); div2.setFrameShape(QFrame.HLine)
        div2.setStyleSheet(f"color: {UI['accent_blue']}; opacity: 0.3;")
        left.addWidget(div2)

        # system stats
        stat_lbl = QLabel("SYSTEM  METRICS")
        stat_lbl.setAlignment(Qt.AlignCenter)
        stat_lbl.setStyleSheet(
            f"color: {UI['text_secondary']}; font-size: 9px; letter-spacing: 3px; padding-top:4px;"
        )
        left.addWidget(stat_lbl)
        self.sys_panel = SystemPanel()
        left.addWidget(self.sys_panel)

        left.addStretch()

        # made-by credit
        credit = QLabel("made by Hardik Dhawan")
        credit.setAlignment(Qt.AlignCenter)
        credit.setStyleSheet(
            f"color: {UI['text_secondary']}; font-size: 8px; "
            f"letter-spacing: 1px; padding-bottom: 2px;"
        )
        left.addWidget(credit)

        # quick-action buttons
        for label, cmd in [("SCREENSHOT", "take screenshot"),
                           ("SYSTEM INFO", "system info"),
                           ("CLEAR CHAT",  "clear chat history")]:
            btn = self._make_quick_btn(label, cmd)
            left.addWidget(btn)

        left_frame = QFrame()
        left_frame.setLayout(left)
        left_frame.setStyleSheet(f"""
            QFrame {{
                background: {UI['bg_secondary']};
                border: 1px solid #112244;
                border-radius: 12px;
            }}
        """)
        left_frame.setFixedWidth(272)
        left_frame.setContentsMargins(8, 10, 8, 10)
        left_frame.setGraphicsEffect(_shadow(20, UI["accent_blue"], 50))
        root.addWidget(left_frame)

        # ── RIGHT PANEL ──────────────────────────────────────────────────
        right = QVBoxLayout()
        right.setSpacing(10)

        # header
        hdr = QHBoxLayout()
        title = QLabel("J  A  R  V  I  S")
        title.setStyleSheet(
            f"color: {UI['accent_cyan']}; font-size: 24px; font-weight: bold; letter-spacing: 10px;"
        )
        hdr.addWidget(title)
        hdr.addStretch()
        subtitle = QLabel("Just A Rather Very Intelligent System")
        subtitle.setStyleSheet(
            f"color: {UI['text_secondary']}; font-size: 9px; letter-spacing: 2px;"
        )
        hdr.addWidget(subtitle, alignment=Qt.AlignBottom)
        right.addLayout(hdr)

        # thin accent line under header
        accent_line = QFrame()
        accent_line.setFixedHeight(2)
        accent_line.setStyleSheet(f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                                   f"stop:0 {UI['accent_blue']}, stop:0.5 {UI['accent_cyan']}, stop:1 {UI['bg_primary']});")
        right.addWidget(accent_line)

        # command log
        self.log = CommandLog()
        self.log.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        right.addWidget(self.log)

        # input row
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("  Type a command and press Enter …")
        self.text_input.setFixedHeight(40)
        self.text_input.setStyleSheet(f"""
            QLineEdit {{
                background: {UI['bg_secondary']};
                color: {UI['text_primary']};
                border: 1px solid #1a3060;
                border-radius: 8px;
                padding: 0 14px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {UI['accent_cyan']};
                background: #0d1530;
            }}
        """)
        self.text_input.returnPressed.connect(self._on_submit)
        input_row.addWidget(self.text_input)

        # mic button
        self._mic_btn = QPushButton("🎤")
        self._mic_btn.setFixedSize(40, 40)
        self._mic_btn.setToolTip("Click to speak")
        self._mic_btn.setStyleSheet(f"""
            QPushButton {{
                background: {UI['bg_secondary']};
                color: {UI['accent_cyan']};
                border: 1px solid #1a3060;
                border-radius: 8px;
                font-size: 16px;
            }}
            QPushButton:hover {{
                background: #0d1530;
                border-color: {UI['accent_cyan']};
            }}
            QPushButton:disabled {{
                color: {UI['accent_red']};
                border-color: {UI['accent_red']};
            }}
        """)
        self._mic_btn.clicked.connect(self._on_mic_click)
        input_row.addWidget(self._mic_btn)

        send = QPushButton("▶  SEND")
        send.setFixedSize(100, 40)
        send.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {UI['accent_blue']}, stop:1 #003399);
                color: white;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                font-size: 11px;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {UI['accent_cyan']}, stop:1 {UI['accent_blue']});
                color: #000a1a;
            }}
            QPushButton:pressed {{ background: {UI['accent_blue']}; }}
        """)
        send.setGraphicsEffect(_shadow(12, UI["accent_cyan"], 60))
        send.clicked.connect(self._on_submit)
        input_row.addWidget(send)

        right.addLayout(input_row)
        root.addLayout(right)

        self.log.append_system("JARVIS initialised — all systems nominal.")

    def _make_quick_btn(self, label: str, command: str) -> QPushButton:
        btn = QPushButton(label)
        btn.setFixedHeight(30)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {UI['text_secondary']};
                border: 1px solid #1a2a4a;
                border-radius: 6px;
                font-size: 9px;
                letter-spacing: 2px;
            }}
            QPushButton:hover {{
                background: #0d1e3a;
                color: {UI['accent_cyan']};
                border-color: {UI['accent_cyan']};
            }}
        """)
        btn.clicked.connect(lambda: self._quick_command(command))
        return btn

    def _quick_command(self, cmd: str):
        if self._text_command_handler:
            self.log.append_user(cmd)
            self._text_command_handler(cmd)

    def _connect_signals(self):
        self.sig_command.connect(self.log.append_user)
        self.sig_response.connect(self.log.append_jarvis)
        self.sig_system.connect(self.log.append_system)
        self.sig_listen.connect(self._on_listen)
        self.sig_mic_text.connect(self._on_mic_result)

    def _on_mic_click(self):
        if not self._mic_handler:
            return
        self._mic_btn.setEnabled(False)
        self._mic_btn.setText("⏳")
        self.sig_listen.emit(True)
        import threading
        threading.Thread(target=self._mic_worker, daemon=True).start()

    def _mic_worker(self):
        try:
            text = self._mic_handler()
        except Exception:
            text = None
        self.sig_mic_text.emit(text or "")

    def _on_mic_result(self, text: str):
        self._mic_btn.setEnabled(True)
        self._mic_btn.setText("🎤")
        self.sig_listen.emit(False)
        if text:
            self.text_input.setText(text)
            self.text_input.setFocus()
        else:
            self.log.append_system("Mic: nothing heard — try again.")

    def _on_submit(self):
        text = self.text_input.text().strip()
        if not text:
            return
        self.text_input.clear()
        if self._text_command_handler:
            self._text_command_handler(text)

    def _on_listen(self, v: bool):
        self.hud.set_listening(v)
        if v:
            self._status.setText("LISTENING …")
            self._status.setStyleSheet(
                f"color: {UI['accent_cyan']}; font-size: 11px; "
                f"font-weight: bold; letter-spacing: 4px; padding: 2px 0;"
            )
        else:
            self._status.setText("STANDBY")
            self._status.setStyleSheet(
                f"color: {UI['accent_blue']}; font-size: 11px; "
                f"font-weight: bold; letter-spacing: 4px; padding: 2px 0;"
            )

    # ── Public thread-safe API ────────────────────────────────────────────────

    def set_text_command_handler(self, fn):
        self._text_command_handler = fn

    def set_mic_handler(self, fn):
        """fn() should block until speech is captured and return transcribed str or None."""
        self._mic_handler = fn

    def show_command(self, text: str):
        self.sig_command.emit(text)

    def show_response(self, text: str):
        self.sig_response.emit(text)

    def show_system(self, text: str):
        self.sig_system.emit(text)

    def set_listening(self, v: bool):
        self.sig_listen.emit(v)


# ─────────────────────────────────────────────────────────────────────────────


def create_app() -> tuple[QApplication, JarvisWindow]:
    app    = QApplication.instance() or QApplication(sys.argv)
    window = JarvisWindow()
    window.show()
    return app, window
