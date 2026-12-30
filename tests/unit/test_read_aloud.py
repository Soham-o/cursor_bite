# Cursor Bite — Read Aloud Tests
# ============================================================
# Read Aloud end to end without a sound card or Windows:
#
#   - voice matching: which installed voice reads which language
#   - the pipeline action: what it speaks, what it shows, how it fails
#   - the SAPI worker: driven through a fake SpVoice, so the threading
#     and command handling run for real on any OS
#
# A real Windows voice is exercised only by running the app.

import threading
import time

import pytest

from app.pipeline import Pipeline
from domain.models import ActionKind
from infrastructure.tts.base import parse_voice_languages, pick_voice_index
from infrastructure.tts.windows_sapi import WindowsSapiTTSProvider


# ── Voice matching ────────────────────────────────────────────────────


class TestVoiceMatching:
    def test_parses_one_or_several_lcids_to_primary_languages(self):
        assert parse_voice_languages("409") == {0x09}
        assert parse_voice_languages("809;409") == {0x09}
        assert parse_voice_languages("40C;C0C") == {0x0C}
        assert parse_voice_languages("") == set()
        assert parse_voice_languages(None) == set()
        assert parse_voice_languages("zz;409") == {0x09}

    def test_picks_the_first_voice_for_the_language(self):
        voices = ["409", "40C", "407"]  # en-US, fr-FR, de-DE
        assert pick_voice_index("fr", voices) == 1
        assert pick_voice_index("de", voices) == 2
        assert pick_voice_index("en", voices) == 0

    def test_regional_codes_match_any_variant(self):
        assert pick_voice_index("pt-BR", ["409", "816"]) == 1  # pt-PT voice
        assert pick_voice_index("en_GB", ["409"]) == 0

    def test_no_preference_or_no_match_keeps_the_default_voice(self):
        voices = ["409", "40C"]
        assert pick_voice_index(None, voices) is None
        assert pick_voice_index("", voices) is None
        assert pick_voice_index("ja", voices) is None
        assert pick_voice_index("xx", voices) is None


# ── Pipeline action ───────────────────────────────────────────────────


class FakeTTS:
    def __init__(self, available=True, starts=True):
        self._available = available
        self._starts = starts
        self.spoken = []
        self.stops = 0

    def name(self):
        return "Fake TTS"

    def is_available(self):
        return self._available

    def speak(self, text, language=None):
        self.spoken.append((text, language))
        return self._starts

    def stop(self):
        self.stops += 1

    def voice_name(self):
        return "Fake Voice"

    unavailable_hint = "No voices installed."


@pytest.fixture()
def local_ok(clean_settings):
    clean_settings.set("privacy.offline_mode", False)
    clean_settings.set("privacy.no_data_retention", False)
    return clean_settings


class TestReadAloudAction:
    def test_speaks_the_text_and_shows_it(self, local_ok):
        tts = FakeTTS()
        pipeline = Pipeline(tts_provider=tts)

        result = pipeline.process(
            ActionKind.READ_ALOUD,
            context_text="The quick brown fox jumps over the lazy dog.",
        )

        assert result.success
        assert result.data == "The quick brown fox jumps over the lazy dog."
        assert tts.spoken[0][0] == "The quick brown fox jumps over the lazy dog."
        assert result.metadata["action"] == "read_aloud"
        assert result.metadata["voice"] == "Fake Voice"
        assert result.metadata["truncated"] is False

    def test_passes_the_detected_language_for_voice_choice(self, local_ok):
        tts = FakeTTS()
        Pipeline(tts_provider=tts).process(
            ActionKind.READ_ALOUD,
            context_text="Bonjour tout le monde, comment allez-vous aujourd'hui ?",
        )
        assert tts.spoken and tts.spoken[0][1] is not None

    def test_long_text_is_cut_at_the_configured_limit(self, local_ok):
        local_ok.set("tts.max_chars", 20)
        tts = FakeTTS()
        text = "word " * 50

        result = Pipeline(tts_provider=tts).process(ActionKind.READ_ALOUD, context_text=text)

        assert result.success
        assert len(tts.spoken[0][0]) <= 20
        assert result.metadata["truncated"] is True
        assert result.data == text  # the panel still shows everything

    def test_unavailable_engine_says_what_to_do(self, local_ok):
        tts = FakeTTS(available=False)
        result = Pipeline(tts_provider=tts).process(ActionKind.READ_ALOUD, context_text="hello")

        assert not result.success
        assert result.error == "No voices installed."
        assert tts.spoken == []

    def test_engine_refusing_to_start_is_an_error(self, local_ok):
        result = Pipeline(tts_provider=FakeTTS(starts=False)).process(
            ActionKind.READ_ALOUD, context_text="hello"
        )
        assert not result.success
        assert "Could not start" in result.error

    def test_read_aloud_is_local_not_external(self):
        assert not Pipeline().action_requires_external(ActionKind.READ_ALOUD)

    def test_stop_speaking_reaches_a_loaded_engine(self):
        tts = FakeTTS()
        pipeline = Pipeline(tts_provider=tts)
        pipeline.stop_speaking()
        assert tts.stops == 1

    def test_stop_speaking_never_loads_the_engine(self):
        pipeline = Pipeline()
        pipeline.stop_speaking()  # must not import pywin32 or start a thread
        assert pipeline._tts_provider_override is None

    def test_component_status_reports_read_aloud(self):
        status = Pipeline(tts_provider=FakeTTS()).get_component_status()
        assert status["tts"]["available"] is True
        assert status["tts"]["name"] == "Fake TTS"


# ── SAPI worker ───────────────────────────────────────────────────────


class _FakeToken:
    def __init__(self, lang, desc):
        self._lang, self._desc = lang, desc

    def GetAttribute(self, name):
        return self._lang if name == "Language" else ""

    def GetDescription(self):
        return self._desc


class _FakeVoices:
    def __init__(self, tokens):
        self._tokens = tokens
        self.Count = len(tokens)

    def Item(self, i):
        return self._tokens[i]


class _FakeStatus:
    def __init__(self):
        self.RunningState = 1


class FakeSpVoice:
    def __init__(self):
        self._voices = _FakeVoices([
            _FakeToken("409", "Microsoft Zira"),
            _FakeToken("40C", "Microsoft Hortense"),
        ])
        self.Voice = self._voices.Item(0)
        self.Rate = 0
        self.Volume = 100
        self.Status = _FakeStatus()
        self.calls = []
        self.thread = None

    def GetVoices(self):
        return self._voices

    def Speak(self, text, flags):
        self.thread = threading.get_ident()
        self.calls.append((text, flags))
        self.Status.RunningState = 2 if text else 1


def _wait(predicate, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


class TestSapiWorker:
    def test_speaks_on_its_own_thread_with_the_matching_voice(self, clean_settings):
        clean_settings.set("tts.rate", 3)
        voice = FakeSpVoice()
        tts = WindowsSapiTTSProvider(voice_factory=lambda: voice)

        assert tts.is_available()
        assert tts.speak("Bonjour", language="fr")
        assert _wait(lambda: voice.calls)

        text, flags = voice.calls[0]
        assert text == "Bonjour"
        assert flags & 1  # async: never blocks the worker on audio
        assert voice.Voice.GetDescription() == "Microsoft Hortense"
        assert voice.Rate == 3
        assert voice.thread != threading.get_ident()
        assert _wait(lambda: tts.voice_name() == "Microsoft Hortense")
        assert tts.is_speaking()

    def test_stop_purges_speech(self, clean_settings):
        voice = FakeSpVoice()
        tts = WindowsSapiTTSProvider(voice_factory=lambda: voice)
        tts.speak("Hello there", language="en")
        assert _wait(lambda: voice.calls)

        tts.stop()
        assert _wait(lambda: len(voice.calls) == 2)
        assert voice.calls[1][0] == ""
        assert voice.calls[1][1] & 2  # purge
        assert _wait(lambda: not tts.is_speaking())

    def test_empty_text_is_not_spoken(self, clean_settings):
        voice = FakeSpVoice()
        tts = WindowsSapiTTSProvider(voice_factory=lambda: voice)
        assert tts.speak("   ") is False

    def test_engine_that_fails_to_start_is_unavailable_and_retryable(self):
        attempts = []

        def broken():
            attempts.append(1)
            raise OSError("no SAPI")

        tts = WindowsSapiTTSProvider(voice_factory=broken)
        assert tts.is_available() is False
        assert tts.speak("hello") is False
        tts.stop()  # harmless

        tts.invalidate()
        assert tts.is_available() is False
        assert len(attempts) == 2
