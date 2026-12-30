# Found by running the app on a clean Windows machine: the first hotkey press
# froze for seconds, and Spanish failed with a raw PyTorch message.

import sys

import pytest

from app.controller import Controller
from infrastructure.translation.argos import ArgosTranslationProvider
from infrastructure.translation.sentences import SentenceSplitter, use_local_splitter


def test_the_menu_and_panel_are_ready_before_the_first_hotkey():
    controller = Controller()
    controller.warm_up()
    assert controller._menu is not None and not controller._menu.isVisible()
    assert controller._panel is not None and not controller._panel.isVisible()


def test_warming_up_does_not_load_the_heavy_engines():
    before = set(sys.modules)
    Controller().warm_up()
    loaded = {m.split(".")[0] for m in set(sys.modules) - before}
    assert not loaded & {"torch", "stanza", "argostranslate", "ddgs"}


@pytest.mark.parametrize("text,expected", [
    ("Hola. ¿Qué tal? Bien.", ["Hola.", "¿Qué tal?", "Bien."]),
    ("今日は晴れ。明日は雨。", ["今日は晴れ。", "明日は雨。"]),
    ("Version 3.5 costs 2.000 euros", ["Version 3.5 costs 2.000 euros"]),
    ("no punctuation at all", ["no punctuation at all"]),
    ("   ", []),
])
def test_sentences_are_split_locally(text, expected):
    assert SentenceSplitter().split_sentences(text) == expected


def test_a_very_long_sentence_is_cut_into_pieces_without_losing_words():
    text = " ".join(f"word{i}" for i in range(500))
    parts = SentenceSplitter().split_sentences(text)
    assert max(len(p.split()) for p in parts) <= 80
    assert " ".join(parts) == text


class Node:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_the_splitter_reaches_every_step_of_a_two_step_translation():
    first, second = Node(sentencizer="stanza"), Node(sentencizer="stanza")
    use_local_splitter(Node(t1=Node(underlying=first), t2=Node(underlying=second)))
    assert isinstance(first.sentencizer, SentenceSplitter)
    assert isinstance(second.sentencizer, SentenceSplitter)


def test_an_engine_failure_is_explained_without_library_internals(monkeypatch):
    class Broken:
        def translate(self, _):
            raise RuntimeError("Cannot use weights_only=True with a checkpoint")

    class Lang:
        def __init__(self, code):
            self.code = code

        def get_translation(self, _):
            return Broken()

    fake = Node(get_installed_languages=lambda: [Lang("es"), Lang("en")])
    monkeypatch.setitem(sys.modules, "argostranslate", Node(translate=fake))
    monkeypatch.setitem(sys.modules, "argostranslate.translate", fake)
    result = ArgosTranslationProvider().translate("Hola", source_lang="es")
    assert not result.success
    assert "weights_only" not in result.error
    assert "argospm install translate-es_en" in result.error
