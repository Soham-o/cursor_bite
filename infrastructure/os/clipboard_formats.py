# Cursor Bite — Clipboard Format Snapshot
# ============================================================
# Saves and restores the WHOLE clipboard, not just its text.
#
# Copying a selection replaces everything on the clipboard. Restoring
# only text would silently destroy a copied image, a set of files from
# Explorer, or the formatting of rich text — so every format that can be
# read as data is saved and written back.
#
# Not restorable, by nature: formats that are handles or live objects
# belonging to another process (GDI bitmaps, OLE data objects). Windows
# synthesises the bitmap ones back from CF_DIB, so images survive.
#
# IMPORTANT: Nothing here touches the clipboard on import, and nothing
# about the content is ever logged.

import struct
import time
from typing import Optional

from utils.logger import get_logger

logger = get_logger("infrastructure.os.clipboard_formats")

CF_UNICODETEXT = 13
CF_DIB = 8
CF_HDROP = 15
CF_DIBV5 = 17
_REGISTERED_FIRST = 0xC000
"""Application-registered formats ("HTML Format", "PNG", ...) start here."""

_STANDARD_DATA_FORMATS = {CF_UNICODETEXT, CF_DIB, CF_HDROP, CF_DIBV5}

_LIVE_OBJECT_FORMATS = {
    "DataObject", "Ole Private Data", "Object Descriptor",
    "Link Source", "Link Source Descriptor", "Embed Source", "Embedded Object",
}
"""Meaningful only while the program that copied them is serving them."""

_OPEN_ATTEMPTS = 10
_OPEN_RETRY_S = 0.02


def _open(win32clipboard) -> bool:
    """Open the clipboard, waiting briefly if another program holds it."""
    for _ in range(_OPEN_ATTEMPTS):
        try:
            win32clipboard.OpenClipboard()
            return True
        except Exception:
            time.sleep(_OPEN_RETRY_S)
    return False


def pack_file_list(paths) -> bytes:
    """Build a CF_HDROP block (a DROPFILES header, then UTF-16 paths)."""
    header = struct.pack("<IiiII", 20, 0, 0, 0, 1)
    return header + ("\0".join(paths) + "\0\0").encode("utf-16-le")


def snapshot() -> Optional[dict]:
    """Every restorable format on the clipboard, or None if unreadable.

    An empty dict is a valid answer: the clipboard was empty.
    """
    try:
        import win32clipboard
    except ImportError:
        return None

    if not _open(win32clipboard):
        return None
    try:
        saved: dict = {}
        fmt = 0
        while True:
            fmt = win32clipboard.EnumClipboardFormats(fmt)
            if not fmt:
                return saved
            if fmt not in _STANDARD_DATA_FORMATS and fmt < _REGISTERED_FIRST:
                continue
            try:
                if fmt >= _REGISTERED_FIRST:
                    name = win32clipboard.GetClipboardFormatName(fmt)
                    if name in _LIVE_OBJECT_FORMATS:
                        continue
                data = win32clipboard.GetClipboardData(fmt)
            except Exception:
                continue  # one unreadable format must not lose the others
            if data is not None:
                saved[fmt] = data
    except Exception as e:
        logger.warning(f"Clipboard snapshot failed: {type(e).__name__}")
        return None
    finally:
        win32clipboard.CloseClipboard()


def restore(saved: dict) -> bool:
    """Replace the clipboard with a snapshot. True if it was written."""
    import win32clipboard

    if not _open(win32clipboard):
        return False
    try:
        win32clipboard.EmptyClipboard()
        for fmt, data in saved.items():
            if fmt == CF_HDROP:
                data = pack_file_list(data)
            try:
                win32clipboard.SetClipboardData(fmt, data)
            except Exception as e:
                logger.debug(f"A clipboard format was not restored: {type(e).__name__}")
        return True
    except Exception as e:
        logger.warning(f"Clipboard restore failed: {type(e).__name__}")
        return False
    finally:
        win32clipboard.CloseClipboard()


def sequence_number() -> Optional[int]:
    """Windows' change counter: equal numbers mean nothing was written."""
    try:
        import win32clipboard

        return win32clipboard.GetClipboardSequenceNumber()
    except Exception:
        return None
