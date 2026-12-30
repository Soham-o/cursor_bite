# The menu must own the keyboard once the selection has been read. Copying
# the selection needs the user's window in front; when focus was not handed
# back, pressing "3" for Explain typed a 3 over the user's selected text.

import sys
from types import SimpleNamespace

import pytest

from app.controller import Controller
from domain.models import ProcessingResult


class FakeMenu:
    def __init__(self, is_open=True):
        self.is_open, self.focused = is_open, 0

    def take_keyboard(self):
        self.focused += 1

    def update_context(self, *_):
        pass


@pytest.mark.parametrize("data", ["some selected text", None])
def test_menu_takes_the_keyboard_after_the_capture(data):
    controller = Controller()
    controller._menu = FakeMenu()
    result = ProcessingResult(success=bool(data), data=data)
    controller._on_selection_captured(controller._capture_generation, result)
    assert controller._menu.focused == 1


def test_menu_takes_the_keyboard_when_the_capture_fails():
    controller = Controller()
    controller._menu = FakeMenu()
    controller._on_selection_capture_failed(controller._capture_generation, RuntimeError())
    assert controller._menu.focused == 1


def test_a_closed_menu_does_not_steal_focus():
    controller = Controller()
    controller._menu = FakeMenu(is_open=False)
    controller._on_selection_captured(controller._capture_generation, ProcessingResult(success=False))
    assert controller._menu.focused == 0


def test_foreground_is_taken_through_the_window_that_has_it(monkeypatch):
    """Windows refuses SetForegroundWindow from a background process unless its
    input is attached to the foreground thread. It must always be detached."""
    from infrastructure.os.foreground import take_foreground

    state = {"front": 1, "attached": False}
    calls = []

    def attach(_a, _b, on):
        state["attached"] = on
        calls.append(on)

    def set_front(hwnd):
        if state["attached"]:
            state["front"] = hwnd

    monkeypatch.setitem(sys.modules, "win32gui", SimpleNamespace(
        GetForegroundWindow=lambda: state["front"], SetForegroundWindow=set_front, BringWindowToTop=lambda _h: None))
    monkeypatch.setitem(sys.modules, "win32process", SimpleNamespace(
        GetWindowThreadProcessId=lambda h: (h * 10, 0), AttachThreadInput=attach))
    monkeypatch.setitem(sys.modules, "win32api", SimpleNamespace(GetCurrentThreadId=lambda: 20))
    assert take_foreground(2) is True
    assert calls == [True, False]
