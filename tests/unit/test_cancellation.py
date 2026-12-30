# Closing the panel, or starting something else, must really stop the run.

import threading
import time

import pytest
import requests
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import QApplication

from app.controller import Controller
from domain.exceptions import ActionCancelled
from domain.models import ActionKind
from infrastructure.ai import ollama as ol
from utils.threading import run_async


def spin(until, timeout=5.0):
    end = time.time() + timeout
    while not until() and time.time() < end:
        QApplication.processEvents()
        time.sleep(0.005)
    assert until(), "timed out"


class FakeStream:
    """An Ollama streaming response that records being closed."""

    status_code = 200

    def __init__(self, lines, gate=None):
        self.lines, self.gate, self.closed, self.sent = lines, gate, False, 0

    def iter_lines(self):
        for line in self.lines:
            if self.gate is not None and self.sent == 1:
                self.gate.wait(5)
            self.sent += 1
            yield line

    def close(self):
        self.closed = True


@pytest.fixture()
def provider():
    p = ol.OllamaAIProvider()
    p._validated = p._available = True
    p._models = ["llama3.2"]
    return p


def test_closing_the_panel_mid_run_frees_the_app_and_drops_the_answer():
    c = Controller()
    panel = c._get_panel()
    generation = c._next_generation()
    c._set_busy(True)
    panel.show_loading("Explain")

    panel.dismiss(force=True)

    assert c._busy is False, "a new action would be ignored"
    assert not c._is_current(generation), "the old answer would pop back up"


def test_closing_a_finished_panel_changes_nothing():
    c = Controller()
    panel = c._get_panel()
    generation = c._next_generation()
    panel.show_result("Explain", "done")
    panel.dismiss(force=True)
    assert c._is_current(generation)


def test_cancelling_hangs_up_on_the_model(clean_settings, provider, monkeypatch):
    """Not just hidden: the HTTP stream closes, so Ollama stops working."""
    gate = threading.Event()
    stream = FakeStream([b'{"response":"tok"}'] * 50, gate)
    monkeypatch.setattr(ol.requests, "post", lambda *a, **k: stream)

    c = Controller()
    c.pipeline._ai_provider_override = provider
    c._pre_captured_text = "some selected text"
    c._begin(ActionKind.EXPLAIN)
    spin(lambda: stream.sent >= 1)

    c._get_panel().dismiss(force=True)
    gate.set()

    spin(lambda: stream.closed)
    assert stream.sent < 50


def test_provider_lets_cancellation_through_and_closes(provider, monkeypatch):
    stream = FakeStream([b'{"response":"a"}', b'{"response":"b"}'])
    monkeypatch.setattr(ol.requests, "post", lambda *a, **k: stream)

    def stop(_token):
        raise ActionCancelled("stop")

    with pytest.raises(ActionCancelled):
        provider.generate_stream("p", on_token=stop)
    assert stream.closed and stream.sent == 1


def test_an_error_mid_stream_is_reported_not_swallowed(provider, monkeypatch):
    stream = FakeStream([b'{"response":"half an ans"}', b'{"error":"out of memory"}'])
    monkeypatch.setattr(ol.requests, "post", lambda *a, **k: stream)
    result = provider.generate_stream("p", on_token=lambda t: None)
    assert result.success is False
    assert "out of memory" in result.error


def test_ollama_started_after_a_failure_is_found_without_a_recheck(monkeypatch):
    p = ol.OllamaAIProvider()

    def refused(*a, **k):
        raise requests.ConnectionError()

    class Up:
        status_code = 200

        @staticmethod
        def json():
            return {"models": [{"name": "llama3.2:latest"}]}

    monkeypatch.setattr(ol.requests, "get", refused)
    assert p.is_available() is False
    monkeypatch.setattr(ol.requests, "get", lambda *a, **k: Up())
    assert p.is_available() is True


def test_results_arrive_on_the_ui_thread():
    """The whole threading model rests on this."""
    seen = {}
    run_async(
        lambda: seen.setdefault("worker", QThread.currentThread()),
        on_result=lambda _r: seen.setdefault("callback", QThread.currentThread()),
    )
    spin(lambda: "callback" in seen)
    assert seen["callback"] is QApplication.instance().thread()
    assert seen["worker"] is not seen["callback"]
