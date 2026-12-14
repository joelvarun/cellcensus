"""A multilingual string corpus taken from the machine's own NLS data.

Windows ships native-language names for every installed locale: language
names, country names, month names and day names, written in the script
each locale actually uses. That makes a corpus of real human text with
combining marks, wide characters and right-to-left scripts, without
downloading anything.
"""

import ctypes
import ctypes.wintypes as wt

_LCTYPES = (
    0x00000073,  # LOCALE_SNATIVEDISPLAYNAME
    0x00000004,  # LOCALE_SNATIVELANGUAGENAME
    0x00000008,  # LOCALE_SNATIVECOUNTRYNAME
    0x0000001F,  # LOCALE_SMONTHNAME1
    0x0000002C,  # LOCALE_SDAYNAME1
    0x00000038,  # LOCALE_SABBREVMONTHNAME1
    0x00000031,  # LOCALE_SDAYNAME6
)

_ENUM_PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wt.LPWSTR, wt.DWORD, wt.LPARAM)


def installed_locales():
    """Every locale name the system knows about."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    names = []

    def collect(name, flags, param):
        names.append(name)
        return 1

    kernel32.EnumSystemLocalesEx(_ENUM_PROC(collect), 0, 0, None)
    return names


def native_strings():
    """Deduplicated native-language strings across all installed locales.

    Strings containing control characters are dropped: they are not text
    the console lays out by width.
    """
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    buf = ctypes.create_unicode_buffer(512)
    found = set()
    for locale in installed_locales():
        for lctype in _LCTYPES:
            if kernel32.GetLocaleInfoEx(locale, lctype, buf, 512):
                value = buf.value.strip()
                if value and not any(ord(c) < 0x20 or ord(c) == 0x7F for c in value):
                    found.add(value)
    return sorted(found)


def split_by_script(strings):
    """Partition into pure-ASCII and non-ASCII, the interesting boundary."""
    ascii_only = [s for s in strings if all(ord(c) < 128 for c in s)]
    non_ascii = [s for s in strings if any(ord(c) >= 128 for c in s)]
    return ascii_only, non_ascii
