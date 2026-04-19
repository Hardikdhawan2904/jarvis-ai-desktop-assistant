"""
JARVIS Smart Utilities
Weather, news, time/date, reminders, notes, and to-do list.
"""

import json
import logging
import datetime
import threading
import time
from pathlib import Path
from typing import Optional

import requests

from config import (
    WEATHER_API_KEY, NEWS_API_KEY, DEFAULT_CITY,
    NEWS_COUNTRY, NEWS_CATEGORY,
    REMINDERS_FILE, NOTES_FILE, TODO_FILE,
)

logger = logging.getLogger(__name__)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _load_json(path: Path, default) -> object:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Failed to load %s: %s", path, exc)
    return default


def _save_json(path: Path, data: object):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    except Exception as exc:
        logger.error("Failed to save %s: %s", path, exc)


# ─────────────────────────────────────────────────────────────────────────────


class WeatherService:
    _BASE = "https://api.openweathermap.org/data/2.5/weather"

    def get_weather(self, city: str = DEFAULT_CITY) -> str:
        import os
        key = os.getenv("WEATHER_API_KEY", "") or WEATHER_API_KEY
        if not key:
            return "Weather API key not configured. Set WEATHER_API_KEY environment variable."
        try:
            resp = requests.get(
                self._BASE,
                params={"q": city, "appid": key, "units": "metric"},
                timeout=5,
            )
            if resp.status_code == 200:
                d     = resp.json()
                temp  = d["main"]["temp"]
                desc  = d["weather"][0]["description"]
                humid = d["main"]["humidity"]
                wind  = d["wind"]["speed"]
                return (
                    f"In {city}, it is currently {temp:.0f}°C with {desc}. "
                    f"Humidity is {humid}% and wind speed is {wind} m/s."
                )
            elif resp.status_code == 401:
                return "Invalid weather API key."
            elif resp.status_code == 404:
                return f"City '{city}' not found."
            else:
                return f"Weather service returned code {resp.status_code}."
        except requests.Timeout:
            return "Weather request timed out."
        except Exception as exc:
            logger.error("Weather error: %s", exc)
            return "Could not fetch weather data."

    def get_forecast(self, city: str = DEFAULT_CITY, days: int = 3) -> str:
        if not WEATHER_API_KEY:
            return "Weather API key not configured."
        try:
            resp = requests.get(
                "https://api.openweathermap.org/data/2.5/forecast",
                params={"q": city, "appid": WEATHER_API_KEY, "units": "metric", "cnt": days * 8},
                timeout=5,
            )
            if resp.status_code == 200:
                items = resp.json()["list"]
                daily: dict[str, list] = {}
                for item in items:
                    date = item["dt_txt"].split(" ")[0]
                    daily.setdefault(date, []).append(item["main"]["temp"])
                lines = []
                for date, temps in list(daily.items())[:days]:
                    avg = sum(temps) / len(temps)
                    lines.append(f"{date}: avg {avg:.0f}°C")
                return f"Forecast for {city}: " + "; ".join(lines)
            return "Could not fetch forecast."
        except Exception as exc:
            logger.error("Forecast error: %s", exc)
            return "Forecast unavailable."


# ─────────────────────────────────────────────────────────────────────────────


class NewsService:
    _BASE = "https://newsapi.org/v2/top-headlines"

    def get_headlines(self, category: str = NEWS_CATEGORY, count: int = 5) -> str:
        import os
        key = os.getenv("NEWS_API_KEY", "") or NEWS_API_KEY
        if not key:
            return "News API key not configured. Set NEWS_API_KEY environment variable."
        try:
            resp = requests.get(
                self._BASE,
                params={
                    "country":  NEWS_COUNTRY,
                    "category": category,
                    "pageSize": count,
                    "apiKey":   key,
                },
                timeout=5,
            )
            if resp.status_code == 200:
                articles = resp.json().get("articles", [])
                if not articles:
                    return "No headlines found."
                lines = [f"{i+1}. {a['title']}" for i, a in enumerate(articles)]
                return "Here are today's top headlines: " + ". ".join(lines)
            return f"News service error {resp.status_code}."
        except Exception as exc:
            logger.error("News error: %s", exc)
            return "Could not fetch news."


# ─────────────────────────────────────────────────────────────────────────────


class TimeService:

    def get_time(self) -> str:
        now  = datetime.datetime.now()
        hour = now.strftime("%I").lstrip("0")
        return f"The current time is {hour}:{now.strftime('%M %p')}."

    def get_date(self) -> str:
        now = datetime.datetime.now()
        return f"Today is {now.strftime('%A, %B %d, %Y')}."

    def get_day(self) -> str:
        return f"Today is {datetime.datetime.now().strftime('%A')}."

    def get_datetime(self) -> str:
        now = datetime.datetime.now()
        return f"It is {now.strftime('%A, %B %d, %Y')} and the time is {now.strftime('%I:%M %p')}."


# ─────────────────────────────────────────────────────────────────────────────


class ReminderService:
    """Simple file-backed reminder system with a background alarm thread."""

    def __init__(self, alert_callback=None):
        self._reminders: list[dict] = _load_json(REMINDERS_FILE, [])
        self._callback   = alert_callback
        self._lock       = threading.Lock()
        self._thread     = threading.Thread(target=self._check_loop, daemon=True)
        self._thread.start()

    def add(self, text: str, when: str) -> str:
        """when is a natural-time string like '5 minutes', '2 hours', 'tomorrow 9am'."""
        target = self._parse_time(when)
        if not target:
            return f"Couldn't parse '{when}' as a time."
        with self._lock:
            entry = {"text": text, "at": target.isoformat(), "done": False}
            self._reminders.append(entry)
            _save_json(REMINDERS_FILE, self._reminders)
        return f"Reminder set: '{text}' at {target.strftime('%I:%M %p')}."

    def list_reminders(self) -> str:
        with self._lock:
            pending = [r for r in self._reminders if not r["done"]]
        if not pending:
            return "No pending reminders."
        lines = [f"• {r['text']} at {r['at']}" for r in pending]
        return "Pending reminders: " + "; ".join(lines)

    def clear_all(self) -> str:
        with self._lock:
            self._reminders.clear()
            _save_json(REMINDERS_FILE, self._reminders)
        return "All reminders cleared."

    # ──────────────────────────────────────────────────────────────────────────

    def _parse_time(self, text: str) -> Optional[datetime.datetime]:
        now   = datetime.datetime.now()
        text  = text.lower().strip()
        try:
            # "5 minutes" / "2 hours" / "30 seconds"
            import re
            m = re.match(r"(\d+)\s*(second|minute|hour|day)s?", text)
            if m:
                amount = int(m.group(1))
                unit   = m.group(2)
                delta  = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}[unit]
                return now + datetime.timedelta(seconds=amount * delta)
            # simple HH:MM
            m = re.match(r"(\d{1,2}):(\d{2})", text)
            if m:
                return now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0)
        except Exception:
            pass
        return None

    def _check_loop(self):
        while True:
            now = datetime.datetime.now()
            with self._lock:
                for r in self._reminders:
                    if r["done"]:
                        continue
                    at = datetime.datetime.fromisoformat(r["at"])
                    if now >= at:
                        r["done"] = True
                        if self._callback:
                            self._callback(r["text"])
                        logger.info("Reminder triggered: %s", r["text"])
                _save_json(REMINDERS_FILE, self._reminders)
            time.sleep(15)


# ─────────────────────────────────────────────────────────────────────────────


class NotesService:

    def __init__(self):
        self._notes: list[dict] = _load_json(NOTES_FILE, [])

    def add_note(self, content: str) -> str:
        entry = {"id": len(self._notes) + 1, "content": content,
                 "created": datetime.datetime.now().isoformat()}
        self._notes.append(entry)
        _save_json(NOTES_FILE, self._notes)
        return f"Note saved: '{content}'"

    def read_notes(self) -> str:
        if not self._notes:
            return "No notes saved."
        lines = [f"{n['id']}. {n['content']}" for n in self._notes[-5:]]
        return "Your recent notes: " + "; ".join(lines)

    def delete_note(self, note_id: int) -> str:
        self._notes = [n for n in self._notes if n["id"] != note_id]
        _save_json(NOTES_FILE, self._notes)
        return f"Note {note_id} deleted."

    def clear_notes(self) -> str:
        self._notes.clear()
        _save_json(NOTES_FILE, self._notes)
        return "All notes cleared."


# ─────────────────────────────────────────────────────────────────────────────


class TodoService:

    def __init__(self):
        self._todos: list[dict] = _load_json(TODO_FILE, [])

    def add_task(self, task: str) -> str:
        entry = {"id": len(self._todos) + 1, "task": task, "done": False,
                 "created": datetime.datetime.now().isoformat()}
        self._todos.append(entry)
        _save_json(TODO_FILE, self._todos)
        return f"Task added: '{task}'"

    def complete_task(self, task_id: int) -> str:
        for t in self._todos:
            if t["id"] == task_id:
                t["done"] = True
                _save_json(TODO_FILE, self._todos)
                return f"Task {task_id} marked as complete."
        return f"Task {task_id} not found."

    def list_tasks(self, show_done: bool = False) -> str:
        items = self._todos if show_done else [t for t in self._todos if not t["done"]]
        if not items:
            return "No pending tasks." if not show_done else "No tasks."
        lines = [f"{'✓' if t['done'] else '○'} {t['id']}. {t['task']}" for t in items]
        return "To-do list: " + "; ".join(lines)

    def clear_done(self) -> str:
        self._todos = [t for t in self._todos if not t["done"]]
        _save_json(TODO_FILE, self._todos)
        return "Completed tasks cleared."


# ─────────────────────────────────────────────────────────────────────────────


class Utilities:
    """Aggregated utility facade."""

    def __init__(self, reminder_callback=None):
        self.weather   = WeatherService()
        self.news      = NewsService()
        self.time_svc  = TimeService()
        self.reminders = ReminderService(alert_callback=reminder_callback)
        self.notes     = NotesService()
        self.todos     = TodoService()
