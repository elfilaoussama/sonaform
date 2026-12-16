"""Single entry point for frozen Qt and worker processes."""
import os
import sys


def dispatch():
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        if sys.stdout is None and sys.platform == "win32":
            # Windowed Windows bootloaders may not wrap Qt's inherited pipe.
            import ctypes
            import msvcrt
            get_handle = ctypes.windll.kernel32.GetStdHandle
            get_handle.restype = ctypes.c_void_p
            fd = msvcrt.open_osfhandle(get_handle(-11), os.O_WRONLY | os.O_BINARY)
            sys.stdout = os.fdopen(fd, "w", encoding="utf-8")
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w")
        if sys.stdin is None and sys.platform == "win32" and "--terms-stdin" in sys.argv[5:]:
            import ctypes
            import msvcrt
            get_handle = ctypes.windll.kernel32.GetStdHandle
            get_handle.restype = ctypes.c_void_p
            fd = msvcrt.open_osfhandle(get_handle(-10), os.O_RDONLY | os.O_BINARY)
            sys.stdin = os.fdopen(fd, "r", encoding="utf-8")
        from sona.worker import main
    elif sys.argv[1:2] == ["--self-test"]:
        from sona.selftest import main
    else:
        from sona.__main__ import main
    return main()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    sys.exit(dispatch())
