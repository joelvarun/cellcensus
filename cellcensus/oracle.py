"""Measure what the Windows console actually does with a string.

The console host keeps a cell grid. Writing text advances the cursor by
however many cells the host decided the text occupies, so the cursor
position after a write is a direct readout of the host's own width
function. No Unicode table is consulted and no assumption is made.

The probe runs against a detached screen buffer created with
CreateConsoleScreenBuffer, never against the real screen, so it works in
a redirected or headless process and leaves no visible output.
"""

import ctypes
import ctypes.wintypes as wt

_GENERIC_READ_WRITE = 0x80000000 | 0x40000000
_FILE_SHARE_READ_WRITE = 0x00000001 | 0x00000002
_CONSOLE_TEXTMODE_BUFFER = 1


class _COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class _SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", ctypes.c_short), ("Top", ctypes.c_short),
                ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]


class _CSBI(ctypes.Structure):
    _fields_ = [("dwSize", _COORD), ("dwCursorPosition", _COORD),
                ("wAttributes", ctypes.c_ushort), ("srWindow", _SMALL_RECT),
                ("dwMaximumWindowSize", _COORD)]


class _CHAR_INFO(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("UnicodeChar", ctypes.c_wchar), ("AsciiChar", ctypes.c_char)]
    _anonymous_ = ("Char",)
    _fields_ = [("Char", _U), ("Attributes", ctypes.c_ushort)]


class ConsoleUnavailable(RuntimeError):
    """Raised when no console host is reachable from this process."""


class ConsoleOracle:
    """Ground truth width of a string, as decided by the console host.

    Not thread safe: a single off-screen buffer is reused for every probe.
    """

    def __init__(self, columns=256):
        self._k = ctypes.WinDLL("kernel32", use_last_error=True)
        self._buf = self._k.CreateConsoleScreenBuffer(
            _GENERIC_READ_WRITE, _FILE_SHARE_READ_WRITE, None,
            _CONSOLE_TEXTMODE_BUFFER, None)
        if not self._buf or self._buf == -1:
            raise ConsoleUnavailable(
                "CreateConsoleScreenBuffer failed with error %d; this process "
                "has no console host attached" % ctypes.get_last_error())
        self._csbi = _CSBI()
        if not self._k.GetConsoleScreenBufferInfo(self._buf, ctypes.byref(self._csbi)):
            raise ConsoleUnavailable("GetConsoleScreenBufferInfo failed")
        # A fresh buffer inherits the host's window width, which is narrower
        # than the rows a table render produces. Widen it so that a probe
        # never wraps: a wrapped write reports a cursor column that
        # understates the width by a whole line.
        if columns > self._csbi.dwSize.X:
            self._k.SetConsoleScreenBufferSize(
                self._buf, _COORD(columns, max(self._csbi.dwSize.Y, 2)))
            self._k.GetConsoleScreenBufferInfo(self._buf, ctypes.byref(self._csbi))
        self.columns = min(columns, self._csbi.dwSize.X)
        self._written = wt.DWORD()
        self._origin = _COORD(0, 0)
        self._blank = ctypes.create_string_buffer(
            (" " * self.columns).encode("utf-16-le"))

    def _home(self):
        self._k.SetConsoleCursorPosition(self._buf, self._origin)
        self._k.WriteConsoleW(self._buf, self._blank, self.columns,
                              ctypes.byref(self._written), None)
        self._k.SetConsoleCursorPosition(self._buf, self._origin)

    def width(self, text):
        """Cells the console host spends on `text`, written at column 0.

        Control characters are rejected: they move the cursor by rules that
        have nothing to do with character width.
        """
        if any(ord(c) < 0x20 or ord(c) == 0x7F for c in text):
            raise ValueError("control characters have no cell width")
        units = text.encode("utf-16-le")
        if len(units) // 2 > self.columns:
            raise ValueError("text exceeds the probe buffer width")
        self._home()
        self._k.WriteConsoleW(self._buf, ctypes.create_string_buffer(units),
                              len(units) // 2, ctypes.byref(self._written), None)
        self._k.GetConsoleScreenBufferInfo(self._buf, ctypes.byref(self._csbi))
        return self._csbi.dwCursorPosition.X

    def cells(self, text):
        """The actual grid contents after writing `text`, one entry per cell.

        Reading the grid back distinguishes a character that occupies two
        cells from two characters that occupy one each, which the cursor
        position alone cannot do.
        """
        n = self.width(text)
        row = (_CHAR_INFO * max(n, 1))()
        rect = _SMALL_RECT(0, 0, max(n - 1, 0), 0)
        ok = self._k.ReadConsoleOutputW(self._buf, row, _COORD(max(n, 1), 1),
                                        _COORD(0, 0), ctypes.byref(rect))
        if not ok:
            raise ConsoleUnavailable("ReadConsoleOutputW failed")
        return [row[i].UnicodeChar for i in range(n)]

    def close(self):
        if getattr(self, "_buf", None):
            self._k.CloseHandle(self._buf)
            self._buf = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
