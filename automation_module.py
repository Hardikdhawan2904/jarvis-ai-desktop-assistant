"""
JARVIS Desktop Automation Module
Controls applications, system functions, and OS-level actions.
"""

import logging
import os
import subprocess
import webbrowser
import datetime
import platform
import shutil

import pyautogui
import psutil

from config import APPS, WEBSITES

logger = logging.getLogger(__name__)

pyautogui.FAILSAFE = True   # move mouse to corner to abort


# ─────────────────────────────────────────────────────────────────────────────


class AutomationModule:
    """Provides all desktop automation capabilities."""

    def __init__(self):
        self._os = platform.system()   # "Windows" | "Darwin" | "Linux"
        logger.info("AutomationModule initialised on %s", self._os)

    # ── Application Control ───────────────────────────────────────────────────

    def open_application(self, name: str) -> str:
        key = name.lower().strip()

        # resolve username placeholders
        username = os.getenv("USERNAME") or os.getenv("USER", "user")

        if key in APPS:
            path = APPS[key].replace("{username}", username)
            if os.path.exists(path):
                subprocess.Popen([path])
                logger.info("Opened application: %s", path)
                self._set_context(key)
                return f"Opening {name}."

        # universal Windows launcher — uses Start menu / shell association
        if self._os == "Windows":
            result = self._windows_open(name, key, username)
            self._set_context(key)
            return result

        exe = shutil.which(key) or shutil.which(key + ".exe")
        if exe:
            subprocess.Popen([exe])
            return f"Opening {name}."
        return f"I couldn't find {name} on your system."

    def _windows_open(self, display_name: str, key: str, username: str) -> str:
        """
        Try multiple strategies to open an app on Windows:
        1. PATH lookup
        2. Microsoft Store / WindowsApps folder
        3. Common install locations
        4. Windows shell 'start' command (searches Start menu)
        """
        # 1. PATH
        exe = shutil.which(key) or shutil.which(key + ".exe")
        if exe:
            subprocess.Popen([exe])
            return f"Opening {display_name}."

        # 2. WindowsApps (Microsoft Store apps e.g. WhatsApp)
        store_root = os.path.join("C:\\Users", username, "AppData", "Local",
                                  "Microsoft", "WindowsApps")
        for candidate in [key, key.replace(" ", ""), key.capitalize()]:
            for ext in [".exe", ""]:
                p = os.path.join(store_root, candidate + ext)
                if os.path.exists(p):
                    subprocess.Popen([p])
                    return f"Opening {display_name}."

        # 3. Common Program Files locations
        search_dirs = [
            rf"C:\Program Files\{display_name}",
            rf"C:\Program Files (x86)\{display_name}",
            os.path.join("C:\\Users", username, "AppData", "Local", display_name),
            os.path.join("C:\\Users", username, "AppData", "Roaming", display_name),
        ]
        for d in search_dirs:
            if os.path.isdir(d):
                for f in os.listdir(d):
                    if f.lower().endswith(".exe"):
                        subprocess.Popen([os.path.join(d, f)])
                        return f"Opening {display_name}."

        # 4. Windows shell 'start' — searches Start menu and registered apps
        try:
            subprocess.Popen(f'start "" "{key}"', shell=True)
            return f"Opening {display_name}."
        except Exception as exc:
            logger.error("Windows shell open failed for %s: %s", key, exc)
            return f"I couldn't find {display_name}. Make sure it's installed."

    def close_application(self, name: str) -> str:
        name_lower = name.lower()
        closed = []
        for proc in psutil.process_iter(["pid", "name"]):
            if name_lower in proc.info["name"].lower():
                proc.terminate()
                closed.append(proc.info["name"])
        if closed:
            return f"Closed {', '.join(closed)}."
        return f"No running process found for {name}."

    # ── Context tracking ──────────────────────────────────────────────────────
    # Tracks what was last opened so contextual commands route correctly.
    _active_context: str = "none"   # "browser" | "explorer" | "none"
    _browser_exe:    str = ""

    _BROWSER_APPS = {"chrome", "firefox", "edge", "brave", "opera"}
    _EXPLORER_APPS = {"explorer", "file explorer"}

    def _set_context(self, app_key: str):
        if app_key in self._BROWSER_APPS:
            self._active_context = "browser"
            self._browser_exe    = APPS.get(app_key, "chrome")
        elif app_key in self._EXPLORER_APPS:
            self._active_context = "explorer"
        else:
            self._active_context = "none"

    def _open_url_in_browser(self, url: str):
        """Open URL in the currently active browser or default browser."""
        username = os.getenv("USERNAME") or os.getenv("USER", "user")
        exe = APPS.get("chrome", "").replace("{username}", username)
        if os.path.exists(exe):
            subprocess.Popen([exe, url])
        else:
            webbrowser.open(url)

    def _navigate_explorer(self, path: str):
        """Navigate the open File Explorer window to a path using pyautogui."""
        import time
        # Focus File Explorer window
        subprocess.Popen(["explorer.exe", path])
        time.sleep(0.5)

    # ── Web / Browser ─────────────────────────────────────────────────────────

    def open_website(self, name_or_url: str) -> str:
        key = name_or_url.lower().strip()
        url = WEBSITES.get(key, name_or_url if name_or_url.startswith("http") else f"https://{name_or_url}")
        if self._active_context == "browser":
            self._open_url_in_browser(url)
        else:
            webbrowser.open(url)
        logger.info("Opened website: %s", url)
        return f"Opening {name_or_url}."

    def search_google(self, query: str) -> str:
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        if self._active_context == "browser":
            self._open_url_in_browser(url)
        else:
            webbrowser.open(url)
        return f"Searching Google for: {query}"

    def search_youtube(self, query: str) -> str:
        url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        if self._active_context == "browser":
            self._open_url_in_browser(url)
        else:
            webbrowser.open(url)
        return f"Searching YouTube for: {query}"

    # ── File / Folder ─────────────────────────────────────────────────────────

    def open_folder(self, path: str) -> str:
        home   = os.path.expanduser("~")
        common = {
            "downloads": os.path.join(home, "Downloads"),
            "documents": os.path.join(home, "Documents"),
            "desktop":   self._get_desktop(),
            "pictures":  os.path.join(home, "Pictures"),
            "music":     os.path.join(home, "Music"),
            "videos":    os.path.join(home, "Videos"),
        }
        target = common.get(path.lower(), os.path.expanduser(path) if "~" in path else path)

        try:
            # Always open folder in File Explorer and update context
            subprocess.Popen(["explorer.exe", target])
            self._active_context = "explorer"
            return f"Opening {path}."
        except Exception as exc:
            logger.error("Failed to open folder %s: %s", target, exc)
            return f"Could not open {path}."

    def _get_desktop(self) -> str:
        """Finds Desktop even when it lives inside OneDrive."""
        home = os.path.expanduser("~")
        candidates = [
            os.path.join(home, "Desktop"),
            os.path.join(home, "OneDrive", "Desktop"),
            os.path.join(home, "OneDrive - Personal", "Desktop"),
        ]
        for p in candidates:
            if os.path.isdir(p):
                return p
        # fallback: create Desktop in home
        os.makedirs(os.path.join(home, "Desktop"), exist_ok=True)
        return os.path.join(home, "Desktop")

    def take_screenshot(self) -> str:
        ts       = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self._get_desktop(), f"jarvis_screenshot_{ts}.png")
        pyautogui.screenshot().save(filename)
        logger.info("Screenshot saved: %s", filename)
        return f"Screenshot saved to Desktop as jarvis_screenshot_{ts}.png"

    # ── Media ─────────────────────────────────────────────────────────────────

    def play_music(self, query: str = "") -> str:
        if query:
            return self.search_youtube(f"{query} music")
        music_dir = os.path.join(os.path.expanduser("~"), "Music")
        if os.path.isdir(music_dir):
            files = [f for f in os.listdir(music_dir) if f.endswith((".mp3", ".wav", ".flac"))]
            if files:
                path = os.path.join(music_dir, files[0])
                if self._os == "Windows":
                    os.startfile(path)
                return f"Playing {files[0]}."
        return self.open_website("youtube")

    def volume_up(self, steps: int = 5) -> str:
        if self._os == "Windows":
            for _ in range(steps):
                pyautogui.press("volumeup")
        return f"Volume increased."

    def volume_down(self, steps: int = 5) -> str:
        if self._os == "Windows":
            for _ in range(steps):
                pyautogui.press("volumedown")
        return f"Volume decreased."

    def mute_volume(self) -> str:
        pyautogui.press("volumemute")
        return "Volume muted."

    def set_volume(self, level: int) -> str:
        """Set system volume to a percentage (Windows only via nircmd)."""
        if self._os == "Windows":
            nircmd = shutil.which("nircmd")
            if nircmd:
                val = int(65535 * level / 100)
                subprocess.run([nircmd, "setsysvolume", str(val)])
                return f"Volume set to {level}%."
        return "Volume control not available on this system."

    # ── System Power ──────────────────────────────────────────────────────────

    def lock_screen(self) -> str:
        if self._os == "Windows":
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])
        elif self._os == "Darwin":
            subprocess.run(["pmset", "displaysleepnow"])
        else:
            subprocess.run(["xdg-screensaver", "lock"])
        return "Screen locked."

    def shutdown(self) -> str:
        if self._os == "Windows":
            subprocess.run(["shutdown", "/s", "/t", "10"])
            return "Shutting down in 10 seconds."
        elif self._os == "Darwin":
            subprocess.run(["sudo", "shutdown", "-h", "+1"])
            return "Shutting down in 1 minute."
        else:
            subprocess.run(["shutdown", "-h", "+1"])
            return "Shutting down in 1 minute."

    def restart(self) -> str:
        if self._os == "Windows":
            subprocess.run(["shutdown", "/r", "/t", "10"])
            return "Restarting in 10 seconds."
        return "Restart not implemented for this OS."

    def cancel_shutdown(self) -> str:
        if self._os == "Windows":
            subprocess.run(["shutdown", "/a"])
            return "Shutdown cancelled."
        return "Cannot cancel shutdown on this OS."

    def sleep(self) -> str:
        if self._os == "Windows":
            subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        elif self._os == "Darwin":
            subprocess.run(["pmset", "sleepnow"])
        else:
            subprocess.run(["systemctl", "suspend"])
        return "Going to sleep."

    # ── Mouse / Keyboard ──────────────────────────────────────────────────────

    def type_text(self, text: str) -> str:
        pyautogui.typewrite(text, interval=0.05)
        return f"Typed: {text}"

    def press_key(self, key: str) -> str:
        pyautogui.press(key)
        return f"Pressed {key}."

    def hotkey(self, *keys: str) -> str:
        pyautogui.hotkey(*keys)
        return f"Pressed {'+ '.join(keys)}."

    def copy_to_clipboard(self) -> str:
        pyautogui.hotkey("ctrl", "c")
        return "Copied selection."

    def paste_from_clipboard(self) -> str:
        pyautogui.hotkey("ctrl", "v")
        return "Pasted."

    # ── System Info ───────────────────────────────────────────────────────────

    def get_system_info(self) -> str:
        cpu  = psutil.cpu_percent(interval=0.5)
        ram  = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        bat  = psutil.sensors_battery()

        info = (
            f"CPU usage is {cpu:.0f} percent. "
            f"RAM usage is {ram.percent:.0f} percent with "
            f"{ram.available / 1e9:.1f} gigabytes free. "
            f"Disk usage is {disk.percent:.0f} percent. "
        )
        if bat:
            info += f"Battery is at {bat.percent:.0f} percent"
            info += " and charging." if bat.power_plugged else " and not charging."
        return info

    def get_ip_address(self) -> str:
        import socket
        try:
            hostname = socket.gethostname()
            ip       = socket.gethostbyname(hostname)
            return f"Your IP address is {ip}."
        except Exception:
            return "Could not determine IP address."

    # ── Clipboard Manager ─────────────────────────────────────────────────────

    def get_clipboard_text(self) -> str:
        try:
            import pyperclip
            text = pyperclip.paste()
            return text if text else "Clipboard is empty."
        except ImportError:
            return "pyperclip not installed."
