"""
JARVIS Command Processor
Routes natural language commands to the correct module.
Route order matters — more specific patterns must come before catch-alls.
"""

import logging
import re
from dataclasses import dataclass
from typing import Callable, Optional

logger = logging.getLogger(__name__)


@dataclass
class CommandRoute:
    patterns:  list[str]
    handler:   Callable[..., str]
    extract:   Optional[str] = None


class CommandProcessor:

    def __init__(self, automation, utilities, ai_chat, voice_engine, gesture=None):
        self._auto    = automation
        self._util    = utilities
        self._ai      = ai_chat
        self._voice   = voice_engine
        self._gesture = gesture
        self._routes: list[CommandRoute] = []
        self._register_routes()

    # ─────────────────────────────────────────────────────────────────────────

    def _register_routes(self):
        a = self._auto
        u = self._util

        # known websites (checked before generic app opener)
        _sites = (
            r"whatsapp web|whatsapp|youtube|gmail|github|reddit|twitter|"
            r"linkedin|netflix|amazon|wikipedia|google maps|google drive|"
            r"google meet|google|instagram|facebook|chatgpt|stackoverflow|"
            r"spotify|maps|translate|drive|meet|claude|gemini|perplexity|"
            r"notion|calendar|google calendar"
        )
        # known desktop apps
        _apps = (
            r"chrome|google chrome|firefox|vscode|vs code|notepad|"
            r"calculator|paint|word|excel|powerpoint|ppt|spotify|"
            r"vlc|discord|whatsapp|telegram|zoom|teams|slack|"
            r"file explorer|explorer|outlook"
        )
        _folders = r"downloads|documents|desktop|pictures|music|videos|home"
        _browsers = r"chrome|browser|google chrome|firefox"

        routes = [
            # ── Greetings ─────────────────────────────────────────────────────
            CommandRoute([r"\bhello\b|\bhi\b|\bhey\b"],
                         lambda: "Hello! How can I assist you?"),
            CommandRoute([r"thank(?:s| you)"],
                         lambda: "You are welcome."),
            CommandRoute([r"who are you|what are you|introduce yourself"],
                         lambda: "I am JARVIS, your personal AI desktop assistant, at your service."),
            CommandRoute([r"\bbye\b|\bgoodbye\b|\bexit\b|\bquit\b|stop jarvis"],
                         self._handle_exit),

            # ── Gesture (before any open/start) ───────────────────────────────
            CommandRoute([r"start gesture|enable gesture|gesture mode|gesture control on|gesture on"],
                         lambda: self._start_gesture()),
            CommandRoute([r"stop gesture|disable gesture|gesture control off|gesture off"],
                         lambda: self._stop_gesture()),

            # ── Screenshot ────────────────────────────────────────────────────
            CommandRoute([r"(?:take|capture)\s+(?:a\s+)?screenshot|screenshot"],
                         lambda: a.take_screenshot()),

            # ── "open X in/on chrome" — must come before website & app routes ─
            CommandRoute(
                [rf"(?:open|go to|launch)\s+(?P<site>[\w\s]+?)\s+(?:in|on)\s+(?:{_browsers})"],
                lambda site: self._open_in_browser(site.strip()), "site",
            ),
            CommandRoute(
                [rf"search\s+(?:for\s+)?(?P<query>.+?)\s+(?:in|on)\s+(?:{_browsers})"],
                lambda query: self._search_in_browser(query.strip()), "query",
            ),

            # ── Folders (before apps so "open downloads" doesn't hit explorer) ─
            CommandRoute(
                [rf"(?:open|go to|navigate to)\b.*?\b(?P<folder>{_folders})(?:\s+folder)?"],
                lambda folder: a.open_folder(folder), "folder",
            ),

            # ── Known websites (before generic app catch-all) ─────────────────
            CommandRoute(
                [rf"(?:open|go to|launch|visit|show)\b.*?\b(?P<site>{_sites})\b"],
                lambda site: a.open_website(site), "site",
            ),
            CommandRoute(
                [r"(?:open|go to|visit)\s+(?P<url>https?://\S+|\w[\w-]+\.\w{2,}\S*)"],
                lambda url: a.open_website(url), "url",
            ),

            # ── Known desktop apps ────────────────────────────────────────────
            CommandRoute(
                [rf"(?:open|launch|start)\b.*?\b(?P<app>{_apps})\b"],
                lambda app: a.open_application(
                    app.replace("google chrome", "chrome")
                       .replace("vs code", "vscode")
                       .replace("file explorer", "explorer")
                       .replace("ppt", "powerpoint")
                ), "app",
            ),

            # ── Close app ─────────────────────────────────────────────────────
            CommandRoute(
                [r"(?:close|quit|kill)\b.*?\b(?P<app>\w+)"],
                lambda app: a.close_application(app), "app",
            ),

            # ── Search ────────────────────────────────────────────────────────
            CommandRoute(
                [r"search\b.*?youtube\b.*?(?:for\s+)?(?P<query>.+)",
                 r"(?:find|look up)\b.*?youtube\b.*?(?:for\s+)?(?P<query>.+)"],
                lambda query: a.search_youtube(query), "query",
            ),
            CommandRoute(
                [r"search\b(?:\s+(?:google|web|internet)\b)?(?:\s+for\b)?\s+(?P<query>.+)",
                 r"(?:google|look up|find)\s+(?P<query>.+)"],
                lambda query: a.search_google(query), "query",
            ),

            # ── Music ─────────────────────────────────────────────────────────
            CommandRoute(
                [r"play\s+(?:some\s+)?(?:music|songs?|audio)\s*(?P<q>.*)",
                 r"(?:play|put on)\s+(?P<q>.+?)\s+(?:music|song|on youtube)"],
                lambda q: a.play_music(q.strip()), "q",
            ),
            CommandRoute(
                [r"(?:play|start playing)\s+(?P<q>.+)"],
                lambda q: a.play_music(q), "q",
            ),

            # ── Volume ────────────────────────────────────────────────────────
            CommandRoute([r"volume up|increase volume|louder|turn up"],      lambda: a.volume_up()),
            CommandRoute([r"volume down|decrease volume|quieter|turn down"], lambda: a.volume_down()),
            CommandRoute([r"\bmute\b|silence|no sound"],                     lambda: a.mute_volume()),

            # ── System power ──────────────────────────────────────────────────
            CommandRoute([r"lock\b.*?\b(?:screen|computer|pc|system)"],      lambda: a.lock_screen()),
            CommandRoute([r"\bshutdown\b|\bshut down\b|\bpower off\b"],      lambda: a.shutdown()),
            CommandRoute([r"\brestart\b|\breboot\b"],                        lambda: a.restart()),
            CommandRoute([r"cancel shutdown|abort shutdown"],                lambda: a.cancel_shutdown()),
            CommandRoute([r"\bsleep\b|\bhibernate\b"],                       lambda: a.sleep()),

            # ── System info ───────────────────────────────────────────────────
            CommandRoute([r"system info|cpu|ram usage|battery|memory usage"], lambda: a.get_system_info()),
            CommandRoute([r"(?:my\s+)?ip address|what is my ip"],            lambda: a.get_ip_address()),

            # ── Clipboard ─────────────────────────────────────────────────────
            CommandRoute([r"\bcopy\b"],                                      lambda: a.copy_to_clipboard()),
            CommandRoute([r"\bpaste\b"],                                     lambda: a.paste_from_clipboard()),
            CommandRoute([r"clipboard content|read clipboard"],              lambda: a.get_clipboard_text()),

            # ── Weather ───────────────────────────────────────────────────────
            CommandRoute(
                [r"(?:weather|temperature|how(?:'s| is) (?:the )?weather)(?:\s+in\s+(?P<city>.+))?"],
                lambda city=None: u.weather.get_weather(city.strip() if city else ""), "city",
            ),
            CommandRoute(
                [r"forecast(?:\s+(?:for|in)\s+(?P<city>.+))?"],
                lambda city=None: u.weather.get_forecast(city.strip() if city else ""), "city",
            ),

            # ── News ──────────────────────────────────────────────────────────
            CommandRoute([r"\bnews\b|headlines|top stories|what(?:'s| is) happening"],
                         lambda: u.news.get_headlines()),

            # ── Time / Date ───────────────────────────────────────────────────
            CommandRoute([r"what(?:'s| is) (?:the )?time|current time|tell (?:me )?the time"],
                         lambda: u.time_svc.get_time()),
            CommandRoute([r"what(?:'s| is) (?:the )?date|today(?:'s)? date"],
                         lambda: u.time_svc.get_date()),
            CommandRoute([r"what day is (?:it|today)|what(?:'s| is) today"],
                         lambda: u.time_svc.get_day()),
            CommandRoute([r"time and date|date and time"],
                         lambda: u.time_svc.get_datetime()),

            # ── Reminders ─────────────────────────────────────────────────────
            CommandRoute(
                [r"remind me to (?P<text>.+?) in (?P<when>\d+\s*(?:second|minute|hour|day)s?)"],
                lambda text, when: u.reminders.add(text, when), None,
            ),
            CommandRoute([r"(?:list|show) (?:my\s+)?reminders"],             lambda: u.reminders.list_reminders()),
            CommandRoute([r"clear reminders"],                               lambda: u.reminders.clear_all()),

            # ── Notes ─────────────────────────────────────────────────────────
            CommandRoute(
                [r"(?:take a?\s+)?note\s*:?\s*(?P<content>.+)",
                 r"(?:write down|remember|save)\s+(?P<content>.+)"],
                lambda content: u.notes.add_note(content), "content",
            ),
            CommandRoute([r"(?:show|read|list) (?:my\s+)?notes?"],           lambda: u.notes.read_notes()),
            CommandRoute([r"clear (?:all\s+)?notes"],                        lambda: u.notes.clear_notes()),

            # ── To-Do ─────────────────────────────────────────────────────────
            CommandRoute(
                [r"(?:add\s+)?(?:to[ -]?do|task)\s*:?\s*(?P<task>.+)",
                 r"todo\s*:?\s*(?P<task>.+)"],
                lambda task: u.todos.add_task(task), "task",
            ),
            CommandRoute([r"(?:list|show) (?:my\s+)?(?:tasks?|to[ -]?dos?)"], lambda: u.todos.list_tasks()),
            CommandRoute([r"clear (?:done|completed) tasks?"],               lambda: u.todos.clear_done()),

            # ── AI memory ─────────────────────────────────────────────────────
            CommandRoute([r"clear (?:chat|conversation|ai) (?:history|memory)"],
                         lambda: self._ai.clear_memory()),

            # ── Generic app opener (catch-all — LAST) ─────────────────────────
            CommandRoute(
                [r"(?:open|launch|start)\s+(?:my\s+)?(?P<app>[a-z][a-z0-9\s]{1,30})$"],
                lambda app: a.open_application(app.strip()), "app",
            ),
        ]

        self._routes = routes

    # ─── Helpers ──────────────────────────────────────────────────────────────

    def _start_gesture(self) -> str:
        if not self._gesture:
            return "Gesture controller is not available."
        if self._gesture._running:
            return "Gesture control is already active."
        self._gesture.start()
        return "Gesture control activated. Show your hand to the camera."

    def _stop_gesture(self) -> str:
        if not self._gesture:
            return "Gesture controller is not available."
        self._gesture.stop()
        return "Gesture control stopped."

    def _open_in_browser(self, site: str) -> str:
        self._auto._active_context = "browser"
        return self._auto.open_website(site)

    def _search_in_browser(self, query: str) -> str:
        self._auto._active_context = "browser"
        return self._auto.search_google(query)

    # ─── Greeting prefix stripper ─────────────────────────────────────────────

    _GREETING_PREFIX = re.compile(
        r"^(?:hey|hi|hello|ok|okay|please|can you|could you|jarvis)[,\s]+"
    )

    # ─── Dispatch ─────────────────────────────────────────────────────────────

    def process(self, text: str) -> str:
        text = text.lower().strip()

        stripped = self._GREETING_PREFIX.sub("", text).strip()
        if stripped and stripped != text:
            text = stripped

        logger.info("Processing: '%s'", text)

        for route in self._routes:
            for pattern in route.patterns:
                m = re.search(pattern, text)
                if m:
                    try:
                        if route.extract:
                            value = m.group(route.extract) if route.extract in m.groupdict() else ""
                            return route.handler(value) or "Done."
                        elif m.groupdict():
                            kwargs = {k: v for k, v in m.groupdict().items() if v is not None}
                            return route.handler(**kwargs) if kwargs else route.handler()
                        else:
                            return route.handler()
                    except Exception as exc:
                        logger.exception("Handler error for '%s': %s", text, exc)
                        return f"Sorry, something went wrong: {exc}"

        logger.info("No local match — forwarding to AI.")
        return self._ai.ask(text)

    def _handle_exit(self) -> str:
        return "__EXIT__"
