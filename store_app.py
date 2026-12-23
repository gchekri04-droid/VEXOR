"""Is VEXOR running as the Microsoft Store (MSIX) app?

The Store version is the same program, but Windows keeps a Store app's AppData folder private to it.
So a few things have to go through Windows itself: starting at sign-in, and installing Ollama.
"""
import sys

APPMODEL_ERROR_NO_PACKAGE = 15700


def package_name():
    """The full MSIX package name, or None when VEXOR isn't running from a package."""
    if not sys.platform.startswith("win"):
        return None
    import ctypes
    get_name = ctypes.windll.kernel32.GetCurrentPackageFullName
    length = ctypes.c_uint32(0)
    if get_name(ctypes.byref(length), None) == APPMODEL_ERROR_NO_PACKAGE:
        return None
    buf = ctypes.create_unicode_buffer(length.value)
    return buf.value if get_name(ctypes.byref(length), buf) == 0 else None


def is_store_app():
    return package_name() is not None
