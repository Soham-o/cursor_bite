# Cursor Bite — Text-to-Speech Provider Base
# ============================================================
# Abstract base class for text-to-speech providers, plus the
# language → Windows voice matching shared by implementations.

from __future__ import annotations

from abc import abstractmethod
from typing import Optional

from domain.interfaces import TTSProvider


class BaseTTSProvider(TTSProvider):
    """Base class for text-to-speech providers.

    Implementations:
    - WindowsSapiTTSProvider: the voices built into Windows (offline)
    """

    @abstractmethod
    def stop(self) -> None:
        """Stop any speech in progress. Safe to call when nothing is playing."""

    def is_speaking(self) -> bool:
        """Whether speech is currently playing."""
        return False

    def voice_name(self) -> str:
        """Name of the voice used for the last speak() call, if known."""
        return ""

    def invalidate(self) -> None:
        """Forget cached availability so the next check probes again."""


# ── Language → voice matching ───────────────────────────────────────
#
# SAPI voice tokens describe their language as one or more hex Windows
# LCIDs ("409" for en-US, "809;409" for a voice covering two). The low
# ten bits of an LCID are the primary language, the same for every
# regional variant (en-US 0x409, en-GB 0x809 → both 0x09), which is the
# level ISO 639-1 codes work at.

PRIMARY_LANGUAGE_IDS: dict[str, int] = {
    "ar": 0x01, "bg": 0x02, "ca": 0x03, "zh": 0x04, "cs": 0x05,
    "da": 0x06, "de": 0x07, "el": 0x08, "en": 0x09, "es": 0x0A,
    "fi": 0x0B, "fr": 0x0C, "he": 0x0D, "hu": 0x0E, "it": 0x10,
    "ja": 0x11, "ko": 0x12, "nl": 0x13, "nb": 0x14, "no": 0x14,
    "pl": 0x15, "pt": 0x16, "ro": 0x18, "ru": 0x19, "hr": 0x1A,
    "sk": 0x1B, "sv": 0x1D, "th": 0x1E, "tr": 0x1F, "ur": 0x20,
    "id": 0x21, "uk": 0x22, "vi": 0x2A, "hi": 0x39, "ms": 0x3E,
    "bn": 0x45, "ta": 0x49, "te": 0x4A, "mr": 0x4E,
}


def parse_voice_languages(attribute: Optional[str]) -> set[int]:
    """Primary language ids from a SAPI 'Language' attribute ("809;409")."""
    ids: set[int] = set()
    for part in (attribute or "").replace(",", ";").split(";"):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part, 16) & 0x3FF)
        except ValueError:
            continue
    return ids


def pick_voice_index(language: Optional[str], voice_languages: list[str]) -> Optional[int]:
    """Choose the voice to read `language` with.

    Args:
        language: ISO 639-1 code from the context analyzer ("en", "fr"),
            optionally with a region ("pt-BR"). None or unknown means
            "no preference".
        voice_languages: Each installed voice's 'Language' attribute, in
            the order SAPI lists them.

    Returns:
        Index of the first voice that speaks the language, or None to
        keep the system default voice. Never guesses a voice for a
        different language: a French voice reading English is worse
        than the default voice reading it.
    """
    if not language:
        return None
    wanted = PRIMARY_LANGUAGE_IDS.get(language.lower().split("-")[0].split("_")[0])
    if wanted is None:
        return None
    for index, attribute in enumerate(voice_languages):
        if wanted in parse_voice_languages(attribute):
            return index
    return None
