# The clipboard is the user's: images, files and formatting included.

import struct
import sys

import pytest

from infrastructure.os import clipboard as cb
from infrastructure.os import clipboard_formats as cf

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="needs the Windows clipboard")


def test_file_list_block_layout():
    data = cf.pack_file_list(("C:\\a.txt", "C:\\é.txt"))
    offset, _x, _y, _nc, wide = struct.unpack("<IiiII", data[:20])
    assert (offset, wide) == (20, 1)
    assert data[20:].decode("utf-16-le") == "C:\\a.txt\0C:\\é.txt\0\0"


def test_native_snapshot_is_used_and_forgotten(monkeypatch):
    written = []
    monkeypatch.setattr(cb.clipboard_formats, "sequence_number", iter([1, 2]).__next__)
    monkeypatch.setattr(cb.clipboard_formats, "snapshot", lambda: {8: b"an image"})
    monkeypatch.setattr(cb.clipboard_formats, "restore", lambda s: written.append(dict(s)) or True)
    c = cb.SafeClipboard()
    c.save()
    assert c.restore() is True
    assert written == [{8: b"an image"}]
    assert c._saved_formats is None and c.has_saved_content is False


def test_untouched_clipboard_is_not_rewritten(monkeypatch):
    """Rewriting it would drop formats that can't be saved, for nothing."""
    monkeypatch.setattr(cb.clipboard_formats, "sequence_number", lambda: 7)
    monkeypatch.setattr(cb.clipboard_formats, "snapshot", lambda: {13: "text"})
    monkeypatch.setattr(cb.clipboard_formats, "restore", lambda s: pytest.fail("rewritten"))
    c = cb.SafeClipboard()
    c.save()
    assert c.restore() is True


# ── Against the real Windows clipboard (runs in CI) ───────────────────


def _put(formats):
    import win32clipboard as w

    w.OpenClipboard()
    try:
        w.EmptyClipboard()
        for fmt, data in formats.items():
            w.SetClipboardData(fmt, data)
    finally:
        w.CloseClipboard()


def _round_trip(formats):
    _put(formats)
    c = cb.SafeClipboard()
    assert c.save()
    _put({cf.CF_UNICODETEXT: "the captured selection"})
    assert c.restore()
    return cf.snapshot()


@windows_only
def test_real_text_and_html_survive():
    import win32clipboard as w

    html = w.RegisterClipboardFormat("HTML Format")
    after = _round_trip({cf.CF_UNICODETEXT: "héllo", html: b"Version:0.9\r\n<b>hello</b>"})
    assert after[cf.CF_UNICODETEXT] == "héllo"
    assert b"<b>hello</b>" in after[html]


@windows_only
def test_real_image_survives():
    """The bug: a copied screenshot came back as empty text."""
    header = struct.pack("<IiiHHIIiiII", 40, 2, 2, 1, 32, 0, 16, 0, 0, 0, 0)
    dib = header + bytes(range(16))
    after = _round_trip({cf.CF_DIB: dib})
    assert after[cf.CF_DIB][: len(dib)] == dib


@windows_only
def test_real_file_list_survives():
    after = _round_trip({cf.CF_HDROP: cf.pack_file_list(("C:\\Windows\\win.ini",))})
    assert tuple(after[cf.CF_HDROP]) == ("C:\\Windows\\win.ini",)
