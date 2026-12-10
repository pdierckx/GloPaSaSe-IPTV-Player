"""Background mode: a tray icon that keeps the app (and so the recording scheduler) running
after its windows are closed, one running copy at a time, and start with Windows.

- `BackgroundController` (made by main()) owns the tray icon and a command queue: the tray
  menu and a second start of the app put "open" / "exit" in it; the main thread acts on
  them (Tk may only be used from that thread). The tray is shown while the setting
  "background" in app_settings.json is on, or when the app was started with --background.
- `InstanceLock`: a listening socket on 127.0.0.1 marks the running copy. A second start
  sends it "open" (it shows its start screen) and exits, so two schedulers never record
  the same programme twice.
- Start with Windows: a value in HKCU\\...\\Run that starts pythonw with --background
  (no console, straight to the tray).
"""
import json
import os
import queue
import socket
import sys
import threading

from i18n import T

APP_NAME = "GloPaSaSe IPTV-Player"
SETTINGS_FILE = "app_settings.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
INSTANCE_PORT = 47653
HELLO = b"glopasase\n"


# ---------------------------------------------------------------- settings
def _settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def keep_in_tray():
    """Setting: closing the windows leaves the app running in the tray."""
    return bool(_settings().get("background", False))


def set_keep_in_tray(enabled):
    data = _settings()
    data["background"] = bool(enabled)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    if not enabled and autostart_enabled():
        set_autostart(False)                 # starting into a tray that is switched off makes no sense
    if CONTROLLER:
        CONTROLLER.update_tray()


# ---------------------------------------------------------------- start with Windows
def script_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "IPTV_Player.py")


def autostart_command():
    """pythonw (no console window) next to the running python, with --background."""
    exe = sys.executable
    pythonw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pythonw):
        exe = pythonw
    return f'"{exe}" "{script_path()}" --background'


def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


# ---------------------------------------------------------------- one running copy
class InstanceLock:
    """Held by the running copy; on_message(text) is called (from a worker thread) when
    another start of the app sends it something."""

    def __init__(self, on_message):
        self.on_message = on_message
        self.server = None

    def acquire(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            server.bind(("127.0.0.1", INSTANCE_PORT))
        except OSError:
            server.close()
            return False
        server.listen(5)
        self.server = server
        threading.Thread(target=self._serve, name="InstanceLock", daemon=True).start()
        return True

    def _serve(self):
        while self.server:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            with conn:
                try:
                    conn.settimeout(2)
                    text = conn.recv(256).decode("utf-8", "ignore").strip()
                    conn.sendall(HELLO)
                except OSError:
                    continue
            if text:
                self.on_message(text)

    def release(self):
        server, self.server = self.server, None
        if server:
            server.close()


def signal_running_copy(message="open"):
    """Ask the running copy to show itself. False if the port holds something else."""
    try:
        with socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2) as conn:
            conn.sendall(message.encode() + b"\n")
            return conn.recv(64) == HELLO
    except OSError:
        return False


# ---------------------------------------------------------------- tray icon
def tray_image(size=64):
    from PIL import Image, ImageDraw
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((2, 8, size - 3, size - 9), radius=10, fill=(0, 131, 143, 255))
    s = size / 64
    draw.polygon([(25 * s, 20 * s), (25 * s, 44 * s), (45 * s, 32 * s)], fill=(255, 255, 255, 255))
    return image


class BackgroundController:
    def __init__(self, scheduler, force_tray=False):
        self.scheduler = scheduler
        self.force_tray = force_tray         # started with --background: always show the tray
        self.commands = queue.Queue()
        self.icon = None
        self.told_still_running = False

    # ---- tray ----
    def tray_wanted(self):
        return self.force_tray or keep_in_tray()

    def update_tray(self):
        if self.tray_wanted() and self.icon is None:
            self._start_tray()
        elif not self.tray_wanted() and self.icon is not None:
            self.stop_tray()

    def _start_tray(self):
        import pystray

        def exit_text(item):
            count = len(self.scheduler.active_recordings()) if self.scheduler else 0
            return T("Exit (stops the recording in progress)") if count else T("Exit")

        menu = pystray.Menu(
            pystray.MenuItem(T("Open {app}", app="GloPaSaSe"), lambda: self.commands.put("open"), default=True),
            pystray.MenuItem(T("Recordings folder"), lambda: self.commands.put("recordings")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(exit_text, lambda: self.commands.put("exit")),
        )
        self.icon = pystray.Icon("glopasase", tray_image(), APP_NAME, menu)
        threading.Thread(target=self.icon.run, name="TrayIcon", daemon=True).start()

    def stop_tray(self):
        icon, self.icon = self.icon, None
        if icon:
            try:
                icon.stop()
            except Exception:
                pass

    def notify(self, title, message):
        """Windows notification from the tray icon (no-op without tray)."""
        if self.icon:
            try:
                self.icon.notify(message, T(title))
            except Exception:
                pass

    def tell_still_running(self):
        """Once per run, when the windows close but the app stays in the tray."""
        if not self.told_still_running:
            self.told_still_running = True
            self.notify(APP_NAME, T("Still running in the tray, so scheduled recordings happen. "
                                    "Right-click the icon to exit."))

    # ---- commands for windows that are open (polled on the Tk thread) ----
    def watch(self, window, on_exit):
        """Poll the command queue from `window`'s Tk loop: "open" brings its windows to the
        front, "exit" calls on_exit (which should end that mainloop)."""
        def poll():
            try:
                while True:
                    command = self.commands.get_nowait()
                    if command == "exit":
                        self.exit_requested = True
                        on_exit()
                        return
                    if command == "open":
                        show_windows(window)
                    elif command == "recordings":
                        open_recordings()
            except queue.Empty:
                pass
            try:
                window.after(300, poll)
            except Exception:
                pass
        window.after(300, poll)

    exit_requested = False


def show_windows(window):
    """Bring the visible windows of this Tk app to the front."""
    try:
        targets = [window] + [w for w in window.winfo_children() if w.winfo_class() in ("Toplevel", "CTkToplevel")]
        for w in targets:
            if w.winfo_viewable():
                w.deiconify()
                w.lift()
                w.attributes("-topmost", True)
                w.after(300, lambda w=w: w.winfo_exists() and w.attributes("-topmost", False))
        targets[-1].focus_force()
    except Exception:
        pass


def open_recordings():
    folder = os.path.join(os.getcwd(), "Recordings")
    os.makedirs(folder, exist_ok=True)
    os.startfile(folder)


CONTROLLER = None        # the BackgroundController of the running app (set by main())
