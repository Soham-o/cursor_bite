# Cursor Bite — Runtime Settings
# ============================================================
# Loads configuration from config.json and falls back to defaults.
# Provides typed access to all settings.

import json
import logging
import os
from typing import Any, Optional

logger = logging.getLogger("cursor_bite.config.settings")

from config.defaults import (  # noqa: E402
    HOTKEY_MAIN,
    TRANSLATION_DEFAULT_TARGET,
    TRANSLATION_AUTO_DETECT_SOURCE,
    TTS_RATE,
    TTS_VOLUME,
    TTS_MAX_CHARS,
    AI_ENABLED,
    AI_MODEL,
    AI_TEMPERATURE,
    AI_TIMEOUT_SECONDS,
    PRIVACY_OFFLINE_MODE,
    PRIVACY_NO_DATA_RETENTION,
    PRIVACY_CLIPBOARD_PROTECTION,
    PRIVACY_SCREENSHOT_RETENTION,
    PRIVACY_SENSITIVE_DATA_PROTECTION,
    PRIVACY_EXTERNAL_PROCESSING_WARNING,
    UI_ANIMATION_SPEED,
    UI_OPACITY,
    GENERAL_START_WITH_WINDOWS,
    GENERAL_ENABLED,
    GENERAL_ANIMATIONS,
)


class Settings:
    """Singleton application settings.

    Loads from config.json (if present) and falls back to defaults
    defined in config/defaults.py.
    """

    _instance: Optional["Settings"] = None
    _loaded: bool

    def __new__(cls) -> "Settings":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._loaded = False
        return cls._instance

    def __init__(self) -> None:
        if self._loaded:
            return
        self._config: dict[str, Any] = {}
        self._load()
        self._loaded = True

    # ── Loading ──────────────────────────────────────────────────

    def _load(self) -> None:
        """Load config from config.json, falling back to defaults."""
        config_path = self._find_config()
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8-sig") as f:
                    loaded = json.load(f)
                if not isinstance(loaded, dict):
                    raise ValueError("the top level must be an object")
                self._config = loaded
            except (ValueError, OSError) as e:
                logger.warning(f"Failed to load config.json: {e}. Using defaults.")
                self._config = {}
        else:
            logger.info("No config.json found. Using defaults.")
            self._config = {}

    def _find_config(self) -> Optional[str]:
        """Find config.json in the application directory."""
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "config.json"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json"),
            "config.json",
            os.path.join(os.path.expanduser("~"), ".cursor_bite", "config.json"),
        ]
        for path in candidates:
            abs_path = os.path.abspath(path)
            if os.path.exists(abs_path):
                return abs_path
        return None

    def _get(self, key: str, default: Any) -> Any:
        """Get a nested config value by dot-separated key."""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def _number(self, key: str, default: Any, kind: type) -> Any:
        """A numeric setting; a hand-edited typo means the default, not a crash."""
        try:
            return kind(self._get(key, default))
        except (TypeError, ValueError):
            return default

    # ── Hotkey ───────────────────────────────────────────────────

    @property
    def hotkey_main(self) -> str:
        return self._get("hotkey.main", HOTKEY_MAIN)

    # ── Translation ──────────────────────────────────────────────

    @property
    def translation_default_target(self) -> str:
        return self._get("translation.default_target_language", TRANSLATION_DEFAULT_TARGET)

    @property
    def translation_auto_detect(self) -> bool:
        return self._get("translation.auto_detect_source", TRANSLATION_AUTO_DETECT_SOURCE)

    # ── Read Aloud ───────────────────────────────────────────────

    @property
    def tts_rate(self) -> int:
        try:
            return max(-10, min(10, int(self._get("tts.rate", TTS_RATE))))
        except (TypeError, ValueError):
            return TTS_RATE

    @property
    def tts_volume(self) -> int:
        try:
            return max(0, min(100, int(self._get("tts.volume", TTS_VOLUME))))
        except (TypeError, ValueError):
            return TTS_VOLUME

    @property
    def tts_max_chars(self) -> int:
        try:
            return max(1, int(self._get("tts.max_chars", TTS_MAX_CHARS)))
        except (TypeError, ValueError):
            return TTS_MAX_CHARS

    # ── AI ───────────────────────────────────────────────────────

    @property
    def ai_enabled(self) -> bool:
        return self._get("ai.enabled", AI_ENABLED)

    @property
    def ai_model(self) -> str:
        return self._get("ai.model", AI_MODEL)

    @property
    def ai_temperature(self) -> float:
        return self._number("ai.temperature", AI_TEMPERATURE, float)

    @property
    def ai_timeout_seconds(self) -> int:
        return self._number("ai.timeout_seconds", AI_TIMEOUT_SECONDS, int)

    # ── Privacy ──────────────────────────────────────────────────

    @property
    def privacy_offline_mode(self) -> bool:
        return self._get("privacy.offline_mode", PRIVACY_OFFLINE_MODE)

    @property
    def privacy_no_data_retention(self) -> bool:
        return self._get("privacy.no_data_retention", PRIVACY_NO_DATA_RETENTION)

    @property
    def privacy_clipboard_protection(self) -> bool:
        return self._get("privacy.clipboard_protection", PRIVACY_CLIPBOARD_PROTECTION)

    @property
    def privacy_screenshot_retention(self) -> bool:
        return self._get("privacy.screenshot_retention", PRIVACY_SCREENSHOT_RETENTION)

    @property
    def privacy_sensitive_data_protection(self) -> bool:
        return self._get("privacy.sensitive_data_protection", PRIVACY_SENSITIVE_DATA_PROTECTION)

    @property
    def privacy_external_warning(self) -> bool:
        return self._get("privacy.external_processing_warning", PRIVACY_EXTERNAL_PROCESSING_WARNING)

    # ── UI ───────────────────────────────────────────────────────

    @property
    def ui_animation_speed(self) -> int:
        return self._number("ui.animation_speed", UI_ANIMATION_SPEED, int)

    @property
    def ui_opacity(self) -> float:
        return self._number("ui.opacity", UI_OPACITY, float)

    # ── General ──────────────────────────────────────────────────

    @property
    def general_start_with_windows(self) -> bool:
        return self._get("general.start_with_windows", GENERAL_START_WITH_WINDOWS)

    @property
    def general_enabled(self) -> bool:
        return self._get("general.enabled", GENERAL_ENABLED)

    @property
    def general_animations(self) -> bool:
        return self._get("general.animations", GENERAL_ANIMATIONS)

    # ── Persistence ──────────────────────────────────────────────

    def save(self, path: Optional[str] = None) -> None:
        """Save current settings to config.json."""
        if path is None:
            # Never the working directory: started at sign-in, that is
            # C:\\Windows\\System32.
            path = self._find_config() or os.path.join(
                os.path.expanduser("~"), ".cursor_bite", "config.json"
            )
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)

        # Written beside the target and swapped in, so a crash or a full
        # disk half-way through cannot leave a truncated config.json.
        temporary = path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(self._config, f, indent=4, ensure_ascii=False)
            f.write("\n")
        os.replace(temporary, path)

    def set(self, key: str, value: Any) -> None:
        """Set a nested config value by dot-separated key."""
        keys = key.split(".")
        config = self._config
        for k in keys[:-1]:
            if k not in config or not isinstance(config[k], dict):
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value


# ── Module-level singleton ──────────────────────────────────────────

settings = Settings()
"""Global settings instance. Import and use directly:

    from config.settings import settings
    print(settings.hotkey_main)
"""



