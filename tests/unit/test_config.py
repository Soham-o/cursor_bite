# Settings loading and saving, and the config files that ship.

import json
import os
import re

import config.defaults as defaults
from config.settings import Settings
from config.version import __version__

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def fresh(monkeypatch, path):
    """A Settings object reading `path`, separate from the app's singleton."""
    s = object.__new__(Settings)
    monkeypatch.setattr(s, "_find_config", lambda: str(path) if path else None, raising=False)
    s._config = {}
    s._load()
    return s


def test_shipped_config_matches_the_documented_defaults():
    """config.json once shipped with the consent prompt switched off."""
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        shipped = json.load(f)
    p = shipped["privacy"]
    assert p["external_processing_warning"] is defaults.PRIVACY_EXTERNAL_PROCESSING_WARNING is True
    assert p["sensitive_data_protection"] is True
    assert p["screenshot_retention"] is False
    assert shipped["ai"]["timeout_seconds"] == defaults.AI_TIMEOUT_SECONDS
    assert shipped["hotkey"]["main"] == defaults.HOTKEY_MAIN


def test_installer_and_app_agree_on_the_version():
    with open(os.path.join(ROOT, "installer", "cursor_bite.iss"), encoding="utf-8") as f:
        assert re.search(r'#define AppVersion "([^"]+)"', f.read()).group(1) == __version__


def test_bad_json_and_wrong_shapes_fall_back_to_defaults(monkeypatch, tmp_path):
    for content in ("{not json", "[1, 2]", ""):
        path = tmp_path / "config.json"
        path.write_text(content, encoding="utf-8")
        s = fresh(monkeypatch, path)
        assert s.hotkey_main == defaults.HOTKEY_MAIN
        s.set("general.enabled", False)
        assert s.general_enabled is False


def test_non_numeric_values_mean_the_default_not_a_crash(monkeypatch, tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"ai": {"timeout_seconds": "soon", "temperature": null}, "ui": {"opacity": "x"}}')
    s = fresh(monkeypatch, path)
    assert s.ai_timeout_seconds == defaults.AI_TIMEOUT_SECONDS
    assert s.ai_temperature == defaults.AI_TEMPERATURE
    assert s.ui_opacity == defaults.UI_OPACITY


def test_failed_save_leaves_the_old_file_intact(monkeypatch, tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"ai": {"model": "phi3.5"}}')
    s = fresh(monkeypatch, path)
    s.set("ai.model", object())  # not serialisable: fails part-way through
    try:
        s.save()
    except TypeError:
        pass
    assert json.loads(path.read_text()) == {"ai": {"model": "phi3.5"}}


def test_with_no_config_anywhere_save_goes_to_the_user_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fresh(monkeypatch, None).save()
    assert (tmp_path / ".cursor_bite" / "config.json").exists()
    assert not (tmp_path / "config.json").exists()
