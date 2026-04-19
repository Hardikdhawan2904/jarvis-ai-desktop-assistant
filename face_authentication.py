"""
JARVIS Face Authentication Module
Authorises users via real-time webcam face recognition.
"""

import logging
import pickle
import threading
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from config import (
    FACE_TOLERANCE, FACE_MODELS_PATH,
    FACE_AUTH_ENABLED, FACE_AUTH_TIMEOUT,
    GESTURE_CAMERA_INDEX,
)

logger = logging.getLogger(__name__)


# ─── Try to import face_recognition (optional heavy dependency) ───────────────

try:
    import face_recognition
    _FACE_LIB_AVAILABLE = True
except ImportError:
    _FACE_LIB_AVAILABLE = False
    logger.warning("face_recognition not installed – face auth will be skipped.")


# ─────────────────────────────────────────────────────────────────────────────


class FaceAuthenticator:
    """
    Manages an authorised face database and performs live verification
    via the webcam.
    """

    def __init__(self):
        self._encodings: list[np.ndarray] = []
        self._names:     list[str]        = []
        self._lock = threading.Lock()
        self._load_encodings()

    # ── Encoding Database ─────────────────────────────────────────────────────

    def _load_encodings(self):
        path = Path(FACE_MODELS_PATH)
        if path.exists():
            try:
                data = pickle.loads(path.read_bytes())
                self._encodings = data.get("encodings", [])
                self._names     = data.get("names", [])
                logger.info("Loaded %d face encoding(s).", len(self._encodings))
            except Exception as exc:
                logger.error("Failed to load face encodings: %s", exc)
        else:
            logger.info("No face encoding database found at %s.", path)

    def _save_encodings(self):
        path = Path(FACE_MODELS_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"encodings": self._encodings, "names": self._names}
        path.write_bytes(pickle.dumps(data))
        logger.info("Face encoding database saved.")

    # ──────────────────────────────────────────────────────────────────────────

    def enroll_user(self, name: str, camera_index: int = GESTURE_CAMERA_INDEX) -> str:
        """
        Interactively capture and register a new authorised face.
        Returns a status message.
        """
        if not _FACE_LIB_AVAILABLE:
            return "face_recognition library not available."

        logger.info("Enrolling face for '%s' …", name)
        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            return "Could not access webcam."

        samples: list[np.ndarray] = []
        window = "JARVIS Face Enrolment – press SPACE to capture, Q to finish"

        while len(samples) < 5:
            ret, frame = cap.read()
            if not ret:
                break
            rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            locs  = face_recognition.face_locations(rgb)
            encs  = face_recognition.face_encodings(rgb, locs)

            display = frame.copy()
            cv2.putText(display, f"Captured: {len(samples)}/5 – SPACE to snap, Q to quit",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            for (top, right, bottom, left) in locs:
                cv2.rectangle(display, (left, top), (right, bottom), (0, 255, 0), 2)

            cv2.imshow(window, display)
            key = cv2.waitKey(1) & 0xFF
            if key == ord(" ") and encs:
                samples.append(encs[0])
                logger.info("Sample %d captured.", len(samples))
            elif key == ord("q"):
                break

        cap.release()
        cv2.destroyAllWindows()

        if not samples:
            return "No face captured. Enrolment cancelled."

        with self._lock:
            for enc in samples:
                self._encodings.append(enc)
                self._names.append(name)
            self._save_encodings()

        return f"Enrolled {len(samples)} samples for '{name}'."

    # ── Verification ──────────────────────────────────────────────────────────

    def verify(self, camera_index: int = GESTURE_CAMERA_INDEX) -> tuple[bool, str]:
        """
        Attempt to identify an authorised face via webcam.
        Returns (authorised, name).
        """
        if not FACE_AUTH_ENABLED:
            return True, "auth_disabled"

        if not _FACE_LIB_AVAILABLE:
            logger.warning("Skipping face auth – library unavailable.")
            return True, "auth_skipped"

        if not self._encodings:
            logger.warning("No enrolled faces – skipping auth.")
            return True, "no_enrolled_faces"

        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            logger.error("Webcam unavailable for face auth.")
            return False, ""

        deadline = time.time() + FACE_AUTH_TIMEOUT
        result   = (False, "")

        while time.time() < deadline:
            ret, frame = cap.read()
            if not ret:
                continue

            small  = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
            rgb    = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            locs   = face_recognition.face_locations(rgb)
            encs   = face_recognition.face_encodings(rgb, locs)

            for enc in encs:
                with self._lock:
                    distances = face_recognition.face_distance(self._encodings, enc)
                if len(distances) == 0:
                    continue
                min_idx = int(np.argmin(distances))
                if distances[min_idx] <= FACE_TOLERANCE:
                    name = self._names[min_idx]
                    logger.info("Face verified: %s (distance %.3f)", name, distances[min_idx])
                    result = (True, name)
                    cap.release()
                    return result

        cap.release()
        logger.warning("Face authentication timed out.")
        return False, ""

    # ── Remove User ───────────────────────────────────────────────────────────

    def remove_user(self, name: str) -> str:
        with self._lock:
            indices = [i for i, n in enumerate(self._names) if n == name]
            if not indices:
                return f"No face data found for '{name}'."
            for i in sorted(indices, reverse=True):
                del self._encodings[i]
                del self._names[i]
            self._save_encodings()
        return f"Removed {len(indices)} face sample(s) for '{name}'."

    def list_users(self) -> list[str]:
        return sorted(set(self._names))
