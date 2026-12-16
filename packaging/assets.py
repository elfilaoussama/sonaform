"""Render the same scalable brand mark for each platform's application icon."""
from pathlib import Path
import os
import sys

from PIL import Image
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer

out = Path("build/icons")
out.mkdir(exist_ok=True, parents=True)
image = QImage(1024, 1024, QImage.Format_ARGB32)
image.fill(0)
with QPainter(image) as painter:
    QSvgRenderer("sona/mark.svg").render(painter)
image.save(str(out / "Sonaform.png"))
with Image.open(out / "Sonaform.png") as art:
    if sys.platform == "darwin":
        art.save(out / "Sonaform.icns")
    elif os.name == "nt":
        art.save(out / "Sonaform.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
        panel = QImage(328, 628, QImage.Format_RGB32)
        panel.fill(QColor("#222331"))
        with QPainter(panel) as painter:
            wave = QSvgRenderer(b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 328 628">
            <defs><linearGradient id="g"><stop stop-color="#ff6c72"/><stop offset="1" stop-color="#ffba6d"/></linearGradient></defs>
            <path fill="url(#g)" d="M0 346 C 93 360 105 142 198 372 S 309 380 328 320 L328 417 C220 626 199 278 125 315 S55 452 0 422Z"/>
            </svg>""")
            wave.render(painter)
            QSvgRenderer("sona/mark.svg").render(painter, QRectF(44, 54, 84, 84))
        panel.save(str(out / "setup.bmp"))
    else:
        art.resize((256, 256), Image.Resampling.LANCZOS).save(out / "sonaform-256.png")
