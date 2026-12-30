# One test per problem found in the 0.4.0 audit that has no better home.

import logging
import sys

import pytest
import requests
from PyQt6.QtCore import QPoint, QRect

from app.pipeline import AI_MAX_INPUT_CHARS, Pipeline
from domain.models import ActionKind, AIResult
from infrastructure.os.hotkey_listener import parse_hotkey
from infrastructure.privacy.detector import sensitive_detector
from infrastructure.search import web_search as ws
from infrastructure.translation.argos import argos_translator
from ui.region_selector import scale_to_physical
from ui.result_window import format_search_html

# ── Secrets with no "key=" in front ───────────────────────────────────

# Assembled at run time so no secret scanner mistakes a fixture for a leak.
BARE_SECRETS = {
    "openai": "sk-" + "proj-" + "a1B2" * 10,
    "anthropic": "sk-" + "ant-api03-" + "a1B2" * 10,
    "stripe": "sk_" + "live_" + "a1B2" * 6,
    "google": "AI" + "za" + "b" * 35,
    "github classic": "gh" + "p_" + "a" * 36,
    "github oauth": "gh" + "o_" + "a" * 36,
    "github fine-grained": "github" + "_pat_" + "A1b2" * 12,
    "slack": "xo" + "xb-" + "123456789012-abcdefABCDEF",
    "jwt": "ey" + "JhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dozjgNryP4J3jVmNHl0w5N",
    "bearer header": "Authorization: Bearer " + "abcdef1234567890abcdef",
    "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
    "aws session": "AS" + "IA" + "ABCDEFGHIJKLMNOP",
}


@pytest.mark.parametrize("name", BARE_SECRETS)
def test_bare_secret_is_detected_and_fully_redacted(name):
    secret = BARE_SECRETS[name]
    text = f"use this {secret} please"
    assert sensitive_detector.has_sensitive_data(text)
    assert secret not in sensitive_detector.redact(text)


@pytest.mark.parametrize("text", [
    "the bearer of this letter", "sk-learn is a library", "a risk-based task-oriented plan",
    "token ring networks", "ask-me-anything-about-python-packaging",
])
def test_ordinary_prose_is_not_flagged(text):
    assert not sensitive_detector.has_sensitive_data(text)


def test_an_invalid_card_number_does_not_hide_a_password_around_it():
    text = "password=1234 5678 1234 5678"
    assert "password" in [t.value for t in sensitive_detector.get_sensitive_types(text)]


# ── Web search ────────────────────────────────────────────────────────


def test_queries_go_to_duckduckgo_only(monkeypatch):
    """ddgs defaults to five engines; the consent dialog names one."""
    ddgs = pytest.importorskip("ddgs")
    seen = {}

    class FakeDDGS:
        def __init__(self, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def text(self, query, **k):
            seen.update(k)
            return [{"title": "t", "href": "https://e.com", "body": "b"}]

    monkeypatch.setattr(ddgs, "DDGS", FakeDDGS)
    results, error, _ = ws.DuckDuckGoSearchProvider()._fetch_results("q", 3)
    assert results and error is None
    assert seen["backend"] == "duckduckgo"


def test_the_pinned_engine_exists_in_the_installed_ddgs():
    """An unknown backend silently means "auto" — every engine again."""
    engines = pytest.importorskip("ddgs.engines").ENGINES
    assert ws._SEARCH_BACKEND in engines["text"]


def test_search_errors_never_log_the_query(monkeypatch, caplog):
    p = ws.DuckDuckGoSearchProvider()
    p._validated = p._available = True

    def boom(*a):
        raise RuntimeError("GET https://html.duckduckgo.com/html/?q=my+private+question")

    monkeypatch.setattr(p, "_fetch_results", boom)
    monkeypatch.setattr(logging.getLogger("cursor_bite"), "propagate", True)
    with caplog.at_level(logging.DEBUG):
        result = p.search("my private question")
    assert result.success is False
    assert "private" not in caplog.text and "private" not in result.error


def test_one_offline_moment_does_not_disable_search(monkeypatch):
    p = ws.DuckDuckGoSearchProvider()

    def offline(*a, **k):
        raise requests.ConnectionError()

    monkeypatch.setattr(ws.requests, "get", offline)
    assert p.is_available() is False
    monkeypatch.setattr(ws.requests, "get", lambda *a, **k: type("R", (), {"status_code": 200})())
    assert p.is_available() is True


def test_component_check_makes_no_request_in_offline_mode(clean_settings):
    clean_settings.set("privacy.offline_mode", True)

    class Search:
        def name(self): return "search"
        def is_available(self): pytest.fail("network probe in Offline Mode")

    status = Pipeline(search_provider=Search()).get_component_status()
    assert status["search"]["available"] is False
    assert "Offline" in status["search"]["hint"]


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "file:///C:/Windows/System32/calc.exe", "ms-settings:privacy", "", None,
])
def test_only_web_links_are_clickable(url):
    assert "href" not in format_search_html([{"title": "x", "url": url}])


def test_a_quote_in_a_url_cannot_break_out_of_the_link():
    html = format_search_html([{"title": "x", "url": 'https://e.com/" onclick="x'}])
    assert 'onclick="' not in html


# ── AI input ──────────────────────────────────────────────────────────


class RecordingAI:
    prompt = ""

    def is_available(self): return True

    def generate(self, prompt, system_prompt=None, temperature=0.7):
        self.prompt = prompt
        return AIResult(success=True, data="An answer.", model="m")


def test_a_long_selection_never_pushes_out_the_question(clean_settings):
    clean_settings.set("ai.enabled", True)
    ai = RecordingAI()
    result = Pipeline(ai_provider=ai).process(
        ActionKind.ASK_AI, context_text="word " * 5000, question="WHO SIGNED IT?"
    )
    assert "WHO SIGNED IT?" in ai.prompt[:8000]
    assert result.metadata["truncated"] is True
    assert result.metadata["used_chars"] <= AI_MAX_INPUT_CHARS


# ── Languages sharing a script ────────────────────────────────────────


@pytest.mark.parametrize("text,expected", [
    ("日本語を勉強しています", "ja"),
    ("我正在学习中文", "zh"),
    ("Привет, как ваши дела?", "ru"),
    ("Привіт, як ваші справи?", "uk"),
    ("مرحبا كيف حالك اليوم", "ar"),
    ("آپ کیسے ہیں؟ میں ٹھیک ہوں", "ur"),
    ("حال شما چطور است؟ پدر", "fa"),
    ("आप कैसे हैं", "hi"),
    ("मला मराठी शाळेत शिकायचे आहे", "mr"),
])
def test_language_detection(text, expected):
    assert argos_translator.detect_language(text) == expected


# ── Screen coordinates and the hotkey ─────────────────────────────────


@pytest.mark.parametrize("origin,ratio,logical,physical", [
    ((0, 0), 1.0, (100, 50, 200, 80), (100, 50, 200, 80)),
    ((0, 0), 1.5, (100, 50, 200, 80), (150, 75, 300, 120)),
    ((1920, 0), 1.5, (2020, 50, 200, 80), (2070, 75, 300, 120)),
    ((-2560, 0), 1.25, (-2460, 40, 100, 40), (-2435, 50, 125, 50)),
])
def test_ocr_region_on_scaled_and_secondary_monitors(origin, ratio, logical, physical):
    got = scale_to_physical(QRect(*logical), QPoint(*origin), ratio)
    assert (got.x(), got.y(), got.width(), got.height()) == physical


def test_a_hotkey_needs_a_modifier():
    assert parse_hotkey("A+B") is None
    assert parse_hotkey("Ctrl+B") is not None


class FakeListener:
    """Registers anything except the combinations another app 'owns'."""

    def __init__(self, taken): self.taken, self.current = taken, None
    def register(self, combo):
        if combo in self.taken:
            return False
        self.current = combo
        return True
    def unregister(self): self.current = None


def test_a_refused_hotkey_puts_the_old_one_back(clean_settings, monkeypatch):
    from app.application import Application

    app = Application()
    app._hotkey_listener = FakeListener(taken={"Ctrl+Shift+T"})
    app._active_hotkey = "Ctrl+Alt+B"
    monkeypatch.setattr(app, "_persist", lambda label: True)
    clean_settings.set("hotkey.main", "Ctrl+Shift+T")

    app._rebind_hotkey("Ctrl+Shift+T")

    assert app._hotkey_listener.current == "Ctrl+Alt+B"
    assert clean_settings.hotkey_main == "Ctrl+Alt+B"


@pytest.mark.skipif(sys.platform != "win32", reason="needs RegisterHotKey")
def test_real_hotkey_registers_conflicts_and_releases():
    from infrastructure.os.hotkey_listener import HotkeyListener

    first, second = HotkeyListener(), HotkeyListener()
    combo = "Ctrl+Alt+Shift+F9"
    try:
        assert first.register(combo)
        assert second.register(combo) is False
        assert second._window is None, "a failed registration must not leak its window"
        first.unregister()
        assert second.register(combo)
    finally:
        first.unregister()
        second.unregister()


# ── Screenshots ───────────────────────────────────────────────────────


@pytest.mark.parametrize("keep", [True, False])
def test_screenshots_reach_disk_only_when_asked(clean_settings, monkeypatch, tmp_path, keep):
    import os

    from app.controller import Controller

    pytest.importorskip("mss")
    from infrastructure.os.screen_capture import screen_capture

    clean_settings.set("privacy.screenshot_retention", keep)
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(tmp_path))
    monkeypatch.setattr(screen_capture, "capture_absolute_region_to_bytes", lambda *a: b"png")
    c = Controller()
    monkeypatch.setattr(c.pipeline, "prepare", lambda *a, **k: None)
    c._capture_and_prepare(QRect(0, 0, 10, 10))
    assert len(list(tmp_path.rglob("*.png"))) == (1 if keep else 0)
