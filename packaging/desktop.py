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
    elif sys.argv[1:2] == ["--update-probe"]:
        # Ensure the staged UI and update runtime can start before replacement.
        import velopack
        from PySide6.QtWidgets import QApplication
        from sona.__main__ import Window
        from sona.runtime import VERSION
        app = QApplication([])
        window = Window()
        return 0 if sys.argv[2:] == [VERSION] and window.update_button else 1
    elif sys.argv[1:2] == ["--self-test"]:
        from sona.selftest import main
    else:
        from pathlib import Path
        binary = Path(sys.executable)
        if ((sys.platform == "win32" and (binary.parent / "sq.version").is_file())
                or (sys.platform == "darwin" and (binary.parent / "UpdateMac").is_file())):
            import velopack
            velopack.App().set_auto_apply_on_startup(False).run()
        from sona.__main__ import main
    return main()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    try:
        sys.exit(dispatch())
    except Exception:
        if sys.argv[1:2] == ["--update-probe"]:
            sys.exit(1)
        raise
