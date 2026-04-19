"""
JARVIS Gesture Control Module
Hand-gesture mouse control via OpenCV + MediaPipe Tasks API (≥0.10.30).
"""

import logging
import math
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional, Callable

import cv2
import numpy as np
import pyautogui

from config import (
    GESTURE_CAMERA_INDEX, PINCH_THRESHOLD,
    SCROLL_SENSITIVITY, MODELS_DIR,
)

logger = logging.getLogger(__name__)
pyautogui.FAILSAFE = True

# ─── MediaPipe Tasks API ──────────────────────────────────────────────────────

_MODEL_URL  = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)
_MODEL_PATH = MODELS_DIR / "hand_landmarker.task"

try:
    import mediapipe as mp
    from mediapipe.tasks import python as _mp_python
    from mediapipe.tasks.python import vision as _mp_vision
    _MP_AVAILABLE = True
    logger.info("MediaPipe Tasks API loaded (version %s).", mp.__version__)
except ImportError as _e:
    _MP_AVAILABLE = False
    logger.warning("mediapipe not installed – gesture control disabled: %s", _e)


# ─── Landmark indices (MediaPipe 21-point hand model) ─────────────────────────
_WRIST       = 0
_THUMB_TIP   = 4
_INDEX_MCP   = 5
_INDEX_TIP   = 8
_MIDDLE_MCP  = 9
_MIDDLE_TIP  = 12
_RING_TIP    = 16
_PINKY_TIP   = 20

# Connections for manual drawing (pairs of landmark indices)
_HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),
    (0,5),(5,6),(6,7),(7,8),
    (0,9),(9,10),(10,11),(11,12),
    (0,13),(13,14),(14,15),(15,16),
    (0,17),(17,18),(18,19),(19,20),
    (5,9),(9,13),(13,17),
]


# ─────────────────────────────────────────────────────────────────────────────


def _ensure_model() -> bool:
    """Download the hand-landmarker model if it is not already present."""
    if _MODEL_PATH.exists():
        return True
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading hand landmarker model → %s", _MODEL_PATH)
    try:
        urllib.request.urlretrieve(_MODEL_URL, _MODEL_PATH)
        logger.info("Model downloaded successfully.")
        return True
    except Exception as exc:
        logger.error("Failed to download model: %s", exc)
        return False


def _dist(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _draw_landmarks(frame, landmarks):
    """Draw hand skeleton on frame without needing mp.solutions.drawing_utils."""
    h, w = frame.shape[:2]
    pts  = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]
    for a, b in _HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], (0, 220, 220), 1)
    for x, y in pts:
        cv2.circle(frame, (x, y), 4, (0, 255, 255), -1)


# ─────────────────────────────────────────────────────────────────────────────


class SmoothCursor:
    """Exponential moving-average cursor smoother."""

    def __init__(self, alpha: float = 0.35):
        self._a = alpha
        self._x: Optional[float] = None
        self._y: Optional[float] = None

    def update(self, x: float, y: float) -> tuple[float, float]:
        if self._x is None:
            self._x, self._y = x, y
        else:
            self._x = self._a * x + (1 - self._a) * self._x
            self._y = self._a * y + (1 - self._a) * self._y
        return self._x, self._y


# ─────────────────────────────────────────────────────────────────────────────


class GestureController:
    """
    Background thread: reads webcam → MediaPipe hand landmarks → mouse actions.

    Gesture map
    ───────────
    Index finger up only      → move cursor
    Pinch (index ↔ thumb)     → left click
    V-sign + move up/down     → scroll
    Fist (all down)           → right click
    Open hand (all 5 up)      → screenshot
    """

    _CLICK_COOLDOWN   = 0.40   # seconds
    _GESTURE_COOLDOWN = 1.00

    def __init__(self, screenshot_callback: Optional[Callable] = None):
        self._screenshot_cb          = screenshot_callback
        self._running                = False
        self._thread: Optional[threading.Thread] = None
        self._cursor                 = SmoothCursor()
        self._screen_w, self._screen_h = pyautogui.size()
        self._last_click_time        = 0.0
        self._last_gesture_time      = 0.0
        self._prev_scroll_y: Optional[float] = None

    # ──────────────────────────────────────────────────────────────────────────

    def start(self):
        if not _MP_AVAILABLE:
            logger.error("Cannot start gesture control – mediapipe unavailable.")
            return
        if self._running:
            return
        if not _ensure_model():
            logger.error("Cannot start gesture control – model download failed.")
            return
        self._running = True
        self._thread  = threading.Thread(
            target=self._loop, daemon=True, name="GestureControl"
        )
        self._thread.start()
        logger.info("Gesture control started.")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
        logger.info("Gesture control stopped.")

    # ──────────────────────────────────────────────────────────────────────────

    def _loop(self):
        base_opts = _mp_python.BaseOptions(model_asset_path=str(_MODEL_PATH))
        options   = _mp_vision.HandLandmarkerOptions(
            base_options              = base_opts,
            running_mode              = _mp_vision.RunningMode.VIDEO,
            num_hands                 = 1,
            min_hand_detection_confidence = 0.70,
            min_hand_presence_confidence  = 0.70,
            min_tracking_confidence       = 0.70,
        )

        cap = cv2.VideoCapture(GESTURE_CAMERA_INDEX)
        if not cap.isOpened():
            logger.error("Gesture: cannot open camera %d", GESTURE_CAMERA_INDEX)
            self._running = False
            return

        with _mp_vision.HandLandmarker.create_from_options(options) as landmarker:
            while self._running:
                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.03)
                    continue

                frame = cv2.flip(frame, 1)
                rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                ts_ms = int(time.monotonic() * 1000)

                mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = landmarker.detect_for_video(mp_img, ts_ms)

                if result.hand_landmarks:
                    lm = result.hand_landmarks[0]   # first hand
                    _draw_landmarks(frame, lm)
                    self._process_landmarks(lm)

                cv2.imshow("JARVIS Gesture Control  (Q to exit)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

        cap.release()
        cv2.destroyAllWindows()
        self._running = False

    # ──────────────────────────────────────────────────────────────────────────

    def _process_landmarks(self, lm):
        fingers = self._fingers_up(lm)
        now     = time.time()

        index_tip  = lm[_INDEX_TIP]
        thumb_tip  = lm[_THUMB_TIP]
        middle_tip = lm[_MIDDLE_TIP]

        # ── cursor (index only) ─────────────────────────────────────────────
        if fingers == [0, 1, 0, 0, 0]:
            sx = np.interp(index_tip.x, [0.1, 0.9], [0, self._screen_w])
            sy = np.interp(index_tip.y, [0.1, 0.9], [0, self._screen_h])
            cx, cy = self._cursor.update(sx, sy)
            pyautogui.moveTo(int(cx), int(cy), duration=0)

        # ── pinch → left click ──────────────────────────────────────────────
        if (_dist(index_tip, thumb_tip) < PINCH_THRESHOLD
                and now - self._last_click_time > self._CLICK_COOLDOWN):
            pyautogui.click()
            self._last_click_time = now

        # ── V-sign → scroll ─────────────────────────────────────────────────
        if fingers == [0, 1, 1, 0, 0]:
            mid_y = (index_tip.y + middle_tip.y) / 2
            if self._prev_scroll_y is not None:
                dy = (self._prev_scroll_y - mid_y) * SCROLL_SENSITIVITY * 80
                if abs(dy) > 1:
                    pyautogui.scroll(int(dy))
            self._prev_scroll_y = mid_y
        else:
            self._prev_scroll_y = None

        # ── open hand → screenshot ──────────────────────────────────────────
        if fingers == [1, 1, 1, 1, 1]:
            if now - self._last_gesture_time > self._GESTURE_COOLDOWN:
                self._last_gesture_time = now
                if self._screenshot_cb:
                    threading.Thread(target=self._screenshot_cb, daemon=True).start()

        # ── fist → right click ──────────────────────────────────────────────
        if fingers == [0, 0, 0, 0, 0]:
            if now - self._last_click_time > self._CLICK_COOLDOWN:
                pyautogui.rightClick()
                self._last_click_time = now

    # ──────────────────────────────────────────────────────────────────────────

    def _fingers_up(self, lm) -> list[int]:
        """Return [thumb, index, middle, ring, pinky] — 1 = extended."""
        result = []

        # thumb: compare tip.x vs the joint before it (works for right hand mirrored)
        result.append(1 if lm[_THUMB_TIP].x < lm[_THUMB_TIP - 1].x else 0)

        for tip, mcp in [
            (_INDEX_TIP,  _INDEX_MCP),
            (_MIDDLE_TIP, _MIDDLE_MCP),
            (_RING_TIP,   13),
            (_PINKY_TIP,  17),
        ]:
            result.append(1 if lm[tip].y < lm[mcp].y else 0)

        return result
