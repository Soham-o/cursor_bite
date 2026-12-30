"""End-to-end run of the real app on real Windows, recorded.

Starts `python main.py` exactly as a user would, opens Notepad, and drives
both with real keystrokes: hotkey -> radial menu -> action -> result. Nothing
is mocked. Saves screenshots, a GIF, and report.json, and exits non-zero if a
step did not happen or the user's clipboard was not given back.

    python scripts/windows_demo.py OUT_DIR

Needs an interactive desktop, and Ollama with the model named in config.json
for the AI steps. It types into whatever window has focus, so run it in CI or
a VM rather than on a desktop in use. See .github/workflows/windows-demo.yml.
"""

import json
import os
import subprocess
import sys
import threading
import time

import mss
import win32api
import win32clipboard
import win32con
import win32gui
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(os.path.expanduser("~"), ".cursor_bite", "cursor_bite.log")
TEXT = (
    "Photosynthesis is the process by which green plants use sunlight to turn "
    "carbon dioxide and water into glucose, releasing oxygen as a by-product."
)
SPANISH = "La reunión del equipo es mañana a las diez de la mañana en la oficina."
GIF_FPS = 5


def press(*keys):
    codes = [win32api.VkKeyScan(k) & 0xFF if isinstance(k, str) else k for k in keys]
    for code in codes:
        win32api.keybd_event(code, 0, 0, 0)
        time.sleep(0.03)
    for code in reversed(codes):
        win32api.keybd_event(code, 0, win32con.KEYEVENTF_KEYUP, 0)
        time.sleep(0.03)


def grab():
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


class Recorder(threading.Thread):
    """Collects frames while `on`."""

    def __init__(self):
        super().__init__(daemon=True)
        self.frames, self.on = [], False

    def run(self):
        while True:
            if self.on:
                self.frames.append(grab())
            time.sleep(1 / GIF_FPS)


def set_clipboard(text):
    win32clipboard.OpenClipboard()
    win32clipboard.EmptyClipboard()
    win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
    win32clipboard.CloseClipboard()


def get_clipboard():
    win32clipboard.OpenClipboard()
    try:
        return win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
    except TypeError:
        return None
    finally:
        win32clipboard.CloseClipboard()


def log_text():
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def wait_log(needle, start, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if needle in log_text()[start:]:
            return True
        time.sleep(0.1)
    return False


def notepad(text):
    path = os.path.join(os.environ["TEMP"], "Notes.txt")
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(text)
    process = subprocess.Popen(["notepad.exe", path])
    hwnd = 0
    for _ in range(100):
        time.sleep(0.1)
        hwnd = win32gui.FindWindow("Notepad", None)
        if hwnd:
            break
    win32gui.MoveWindow(hwnd, 60, 60, 860, 520, True)
    time.sleep(0.5)
    focus(hwnd)
    return process, hwnd


def focus(hwnd):
    # Click into the text, as a user would.
    left, top, _, _ = win32gui.GetWindowRect(hwnd)
    before = win32api.GetCursorPos()
    win32api.SetCursorPos((left + 300, top + 300))
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.4)
    win32api.SetCursorPos(before)
    press(win32con.VK_CONTROL, "a")
    time.sleep(0.3)


def main(out):
    os.makedirs(out, exist_ok=True)
    report, recorder = {"steps": {}}, Recorder()
    recorder.start()

    def shot(name):
        grab().save(os.path.join(out, f"{name}.png"))

    def step(name, ok):
        report["steps"][name] = bool(ok)
        print(("ok   " if ok else "FAIL ") + name, flush=True)
        if not ok:
            shot(f"failed-{name}")

    app = subprocess.Popen([sys.executable, os.path.join(ROOT, "main.py")], cwd=ROOT)
    step("app starts and registers the hotkey", wait_log("Global hotkey registered", 0, 60))
    time.sleep(6)  # let the "ready" notification go away

    press(win32con.VK_LWIN, "d")  # clear other windows off the desktop
    time.sleep(1)
    note, hwnd = notepad(TEXT)
    original = "what the user had copied earlier"
    set_clipboard(original)
    win32api.SetCursorPos((470, 300))

    def run(key, action, timeout, record=False, menu_shot=None):
        """Hotkey, wait for the menu, choose `key`, wait for the outcome."""
        start = len(log_text())
        recorder.on = record
        time.sleep(1.2 if record else 0)
        press(win32con.VK_CONTROL, win32con.VK_MENU, "b")
        time.sleep(1.6)
        if menu_shot:
            shot(menu_shot)
        press(key)
        ok = wait_log(f"Action selected: {action}", start, 10)
        return start, ok

    # 1. Explain, with a real local model streaming its answer
    start, ok = run("3", "explain", 0, record=True, menu_shot="radial-menu")
    step("hotkey opens the menu and a key picks an action", ok)
    menu = Image.open(os.path.join(out, "radial-menu.png")).convert("L").crop((390, 220, 550, 380))
    step("the menu is drawn on the first press", sum(p < 60 for p in menu.getdata()) > 0.3 * 160 * 160)
    ok = ok and wait_log("Pipeline completed: explain", start, 240)
    time.sleep(2.5)
    recorder.on = False
    step("Explain answers from the local model", ok)
    shot("result-explain")
    step("clipboard is given back", get_clipboard() == original)
    press(win32con.VK_ESCAPE)
    time.sleep(0.6)

    # 2. Search asks first, and declining sends nothing
    focus(hwnd)
    start, ok = run("4", "search_web", 0)
    time.sleep(2.5)
    shot("consent-dialog")
    press(win32con.VK_ESCAPE)
    step("Search Web asks first, and Esc means nothing is sent",
         ok and wait_log("External action declined by user", start, 10)
         and "Web search initiated" not in log_text()[start:])
    time.sleep(0.8)
    press(win32con.VK_ESCAPE)
    time.sleep(0.6)

    # 3. OCR on a dragged region
    focus(hwnd)
    press(win32con.VK_RIGHT)  # clear the highlight so OCR sees plain text
    start, ok = run("6", "capture_text", 0)
    ok = ok and wait_log("Region selection started", start, 20)
    time.sleep(0.6)
    left, top, right, _ = win32gui.GetWindowRect(hwnd)
    win32api.SetCursorPos((left + 10, top + 50))
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    for i in range(1, 21):
        win32api.SetCursorPos((left + 10 + (right - left - 40) * i // 20, top + 50 + 110 * i // 20))
        time.sleep(0.02)
        if i == 16:
            shot("ocr-select")
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    ok = ok and wait_log("Pipeline completed: capture_text", start, 60)
    time.sleep(0.8)
    shot("result-ocr")
    step("Capture Text reads a dragged region", ok)
    press(win32con.VK_ESCAPE)
    time.sleep(0.6)

    # 4. Read Aloud (a CI machine has voices but may have no audio device)
    focus(hwnd)
    start, ok = run("9", "read_aloud", 0)
    report["read_aloud_started"] = wait_log("Pipeline completed: read_aloud", start, 20)
    press(win32con.VK_ESCAPE)
    time.sleep(0.6)

    # 5. Translate, if the es->en pack is installed
    note.terminate()
    time.sleep(0.5)
    note, hwnd = notepad(SPANISH)
    win32api.SetCursorPos((470, 300))
    start, ok = run("1", "translate", 0)
    step("Translate turns Spanish into English offline", ok and wait_log("Pipeline completed: translate", start, 180))
    time.sleep(0.8)
    shot("result-translate")
    press(win32con.VK_ESCAPE)
    time.sleep(0.6)

    # 6. Settings
    focus(hwnd)
    start, ok = run("5", "settings", 0)
    ok = ok and wait_log("Settings window opened", start, 20)
    time.sleep(2)
    shot("settings")
    step("Settings opens", ok)

    with open(os.path.join(os.environ["TEMP"], "Notes.txt"), encoding="utf-8-sig") as f:
        step("no shortcut key was typed into the document",
             f.read() == SPANISH and not win32gui.GetWindowText(hwnd).startswith("*"))

    log = log_text()
    step("the log holds none of the user's text",
         not any(s in log for s in ("Photosynthesis", "reunión", original)))
    note.terminate()
    app.terminate()

    frames = [f.convert("RGB") for f in recorder.frames]
    if frames:
        box = (0, 0, min(1000, frames[0].width), min(680, frames[0].height))
        small = [f.crop(box).resize((800, 544), Image.LANCZOS) for f in frames]
        # Long pauses (the model loading) are shortened by dropping repeats.
        kept, repeats = [small[0]], 0
        for f in small[1:]:
            repeats = repeats + 1 if f.tobytes() == kept[-1].tobytes() else 0
            if repeats < 4:
                kept.append(f)
        kept += [kept[-1]] * (GIF_FPS * 2)
        palette = [f.quantize(96, dither=Image.Dither.NONE) for f in kept]
        palette[0].save(os.path.join(out, "demo.gif"), save_all=True, append_images=palette[1:],
                        duration=1000 // GIF_FPS, loop=0, optimize=True)
        report["gif_frames"] = [len(frames), len(kept)]
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(out, "cursor_bite.log"), "w", encoding="utf-8") as f:
        f.write(log)
    print(json.dumps(report, indent=2))
    return 0 if all(report["steps"].values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "demo-out"))
