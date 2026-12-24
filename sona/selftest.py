"""Exercise the packaged UI, child process, decoder, VAD and model together."""
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from .__main__ import Window


def main():
    if len(sys.argv) != 4 or sys.argv[3] not in {"tiny", "base", "balanced"}:
        return 2
    path = Path(sys.argv[2]).absolute()
    if not path.is_file():
        return 2
    app = QApplication([])
    window = Window()
    window.autosave = False
    # A packaged smoke test must never wait for interactive downloads.
    window.model_download = lambda *_: window.job.write(b"no\n")
    window.optional_download = lambda *_: window.job.write(b"no\n")
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    window.model.setCurrentIndex(window.model.findData(sys.argv[3]))
    window.select(path)

    def check():
        if window.job is not None:
            return
        text = " ".join(cue.text for cue in window.cues).lower()
        ok = window.complete and "meeting" in text and "monday" in text
        if sys.stderr and not ok:
            print(window.failure, window.empty_note.text(), file=sys.stderr)
        app.exit(0 if ok else 1)

    window.start()
    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(100)
    QTimer.singleShot(100000, lambda: app.exit(3))
    return app.exec()
