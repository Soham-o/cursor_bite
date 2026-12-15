# Cursor Bite — Read Aloud via Windows voices (SAPI 5)
# ============================================================
# Speaks text with the voices built into Windows. Fully offline: no
# download, no account, nothing leaves the machine.
#
# SAPI's SpVoice is a COM object, and COM objects belong to the thread
# that created them. One long-lived worker thread therefore owns the
# voice; speak() and stop() only post commands to it and return at
# once, so the UI thread never waits on audio.
#
# LAZY INITIALIZATION: nothing is created on import. The worker starts
# on the first is_available()/speak() call.

from __future__ import annotations

import queue
import threading
from typing import Any, Callable, Optional

from config.settings import settings
from infrastructure.tts.base import BaseTTSProvider, pick_voice_index
from utils.logger import get_logger

logger = get_logger("infrastructure.tts.windows_sapi")

# SpeechVoiceSpeakFlags
_SVSF_ASYNC = 1
_SVSF_PURGE_BEFORE_SPEAK = 2
_SVSF_IS_NOT_XML = 16
# SpeechRunState
_SRSE_IS_SPEAKING = 2

_STARTUP_TIMEOUT_S = 5.0
_POLL_S = 0.15

UNAVAILABLE_HINT = (
    "Windows speech is unavailable. Check Settings → Time & language → "
    "Speech has at least one voice installed."
)


def _default_voice_factory() -> Any:
    """Create a SAPI SpVoice on the calling (worker) thread."""
    import pythoncom  # pywin32
    import win32com.client  # pywin32

    pythoncom.CoInitialize()
    return win32com.client.Dispatch("SAPI.SpVoice")


class WindowsSapiTTSProvider(BaseTTSProvider):
    """Read Aloud using the speech voices that ship with Windows."""

    def __init__(self, voice_factory: Optional[Callable[[], Any]] = None) -> None:
        self._voice_factory = voice_factory or _default_voice_factory
        self._commands: "queue.Queue[tuple]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._available: Optional[bool] = None
        self._speaking = False
        self._voice_name = ""
        self._lock = threading.Lock()

    # ── TTSProvider ─────────────────────────────────────────────

    def name(self) -> str:
        return "Windows voices (offline)"

    def is_available(self) -> bool:
        return self._ensure_worker()

    def speak(self, text: str, language: Optional[str] = None) -> bool:
        text = (text or "").strip()
        if not text or not self._ensure_worker():
            return False
        self._speaking = True  # until the worker reports otherwise
        self._commands.put(("speak", text, language))
        return True

    def stop(self) -> None:
        if self._thread is not None and self._available:
            self._commands.put(("stop",))
        self._speaking = False

    def is_speaking(self) -> bool:
        return self._speaking

    def voice_name(self) -> str:
        return self._voice_name

    @property
    def unavailable_hint(self) -> str:
        return UNAVAILABLE_HINT

    def invalidate(self) -> None:
        # A worker that started stays valid; only a failed start is retried.
        with self._lock:
            if self._available is False:
                self._available = None
                self._thread = None
                self._ready.clear()

    # ── Worker ──────────────────────────────────────────────────

    def _ensure_worker(self) -> bool:
        with self._lock:
            if self._available is not None:
                return self._available
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._run, name="cursor-bite-tts", daemon=True
                )
                self._thread.start()
        self._ready.wait(_STARTUP_TIMEOUT_S)
        with self._lock:
            if self._available is None:
                logger.warning("Speech engine did not start in time.")
                self._available = False
            return self._available

    def _run(self) -> None:
        try:
            voice = self._voice_factory()
            voices = voice.GetVoices()
            default_voice = voice.Voice
        except Exception as e:
            logger.warning(f"Speech engine unavailable: {type(e).__name__}")
            with self._lock:
                self._available = False
            self._ready.set()
            return

        with self._lock:
            self._available = True
        self._ready.set()
        logger.info("Speech engine ready.")

        while True:
            try:
                command = self._commands.get(timeout=_POLL_S)
            except queue.Empty:
                command = None

            try:
                if command and command[0] == "stop":
                    voice.Speak("", _SVSF_ASYNC | _SVSF_PURGE_BEFORE_SPEAK)
                elif command and command[0] == "speak":
                    _, text, language = command
                    voice.Voice = self._choose_voice(voices, default_voice, language)
                    voice.Rate = max(-10, min(10, int(settings.tts_rate)))
                    voice.Volume = max(0, min(100, int(settings.tts_volume)))
                    try:
                        self._voice_name = str(voice.Voice.GetDescription())
                    except Exception:
                        self._voice_name = ""
                    voice.Speak(
                        text, _SVSF_ASYNC | _SVSF_PURGE_BEFORE_SPEAK | _SVSF_IS_NOT_XML
                    )
                    self._speaking = True
                    continue  # status lags the call; check on the next tick

                self._speaking = voice.Status.RunningState == _SRSE_IS_SPEAKING
            except Exception as e:
                logger.warning(f"Speech command failed: {type(e).__name__}")
                self._speaking = False

    @staticmethod
    def _choose_voice(voices: Any, default_voice: Any, language: Optional[str]) -> Any:
        """The installed voice for `language`, else the system default."""
        try:
            count = int(voices.Count)
            attributes = []
            for i in range(count):
                try:
                    attributes.append(str(voices.Item(i).GetAttribute("Language")))
                except Exception:
                    attributes.append("")
            index = pick_voice_index(language, attributes)
            return voices.Item(index) if index is not None else default_voice
        except Exception:
            return default_voice


windows_tts = WindowsSapiTTSProvider()
