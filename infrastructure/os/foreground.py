# Cursor Bite — Foreground Window
# ============================================================
# Bring one of our own windows to the front and give it the keyboard.
#
# Windows ignores SetForegroundWindow from a process that is not in
# front. After a selection capture we are not: the copy had to go to the
# user's window. Attaching our input to the foreground thread for the
# length of the call is the documented exception.

from utils.logger import get_logger

logger = get_logger("infrastructure.os.foreground")


def take_foreground(hwnd: int) -> bool:
    """Make `hwnd`, a window of this process, the foreground window.

    Call from the thread that owns the window. Returns whether it is now
    in front; never raises.
    """
    try:
        import win32api
        import win32gui
        import win32process

        front = win32gui.GetForegroundWindow()
        if front == hwnd:
            return True

        ours = win32api.GetCurrentThreadId()
        theirs = win32process.GetWindowThreadProcessId(front)[0] if front else 0
        attached = bool(theirs) and theirs != ours
        if attached:
            win32process.AttachThreadInput(ours, theirs, True)
        try:
            win32gui.BringWindowToTop(hwnd)
            win32gui.SetForegroundWindow(hwnd)
        finally:
            if attached:
                win32process.AttachThreadInput(ours, theirs, False)
        return win32gui.GetForegroundWindow() == hwnd
    except Exception as e:
        logger.debug(f"Could not take the foreground: {type(e).__name__}")
        return False
