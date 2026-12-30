# Cursor Bite — Sentence Splitting
# ============================================================
# Argos translates one sentence at a time and finds the sentences with a
# Stanza model shipped inside each language pack. That model is an old
# PyTorch pickle: current PyTorch refuses to load it, so Spanish and other
# languages failed on a fresh install, and forcing it would let a language
# pack run code. Splitting on punctuation needs no model.

import re

# After . ! ? … when the next sentence does not start with a lowercase
# letter, and directly after the full-width marks of Chinese and Japanese.
_BOUNDARY = re.compile(r"(?<=[.!?…])\s+(?![a-z])|(?<=[。！？])\s*")

_MAX_WORDS = 80
"""The translation model has a limited window; longer sentences are cut."""


class SentenceSplitter:
    """Drop-in replacement for an Argos sentence detector."""

    def split_sentences(self, text: str) -> list[str]:
        sentences = []
        for part in _BOUNDARY.split(text.strip()):
            words = part.split(" ")
            for i in range(0, len(words), _MAX_WORDS):
                piece = " ".join(words[i:i + _MAX_WORDS]).strip()
                if piece:
                    sentences.append(piece)
        return sentences


def use_local_splitter(translation: object) -> None:
    """Give `translation`, and any translation it wraps, our splitter.

    Argos wraps a translation in a cache, and joins two of them when a
    language pair goes through English.
    """
    if hasattr(translation, "sentencizer"):
        translation.sentencizer = SentenceSplitter()  # type: ignore[attr-defined]
    for name in ("underlying", "t1", "t2"):
        inner = getattr(translation, name, None)
        if inner is not None:
            use_local_splitter(inner)
