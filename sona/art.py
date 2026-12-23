"""Small vector illustrations and icons drawn at the screen's pixel density."""
import math
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPixmap, QIcon, QPen, QLinearGradient, QPainterPath
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QComboBox

ACCENT = "#b53a19"
PATHS = {
    "guide": '<path d="M12 6c-3-2-6-2-10-1v14q5-2 10 1 5-3 10-1V5q-6-2-10 1v14"/>',
    "keyboard": '<rect x="2" y="5" width="20" height="14" rx="2.5"/><path d="M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15.5h8"/>',
    "spark": '<path d="m10 4 2.2 6.8L19 13l-6.8 2.2L10 22l-2.2-6.8L1 13l6.8-2.2L10 4Zm9-2v6m-3-3h6"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5h.01"/>',
    "refresh": '<path d="M20 10a8 8 0 0 0-14-3l-2 3m0-6v6h6m-6 4a8 8 0 0 0 14 3l2-3m0 6v-6h-6"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 2.8q-1 .3-1 2.2M12 17h.01"/>',
    "copy": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 5V4q0-1-2-1H5Q3 3 3 5v9q0 2 2 2"/>',
    "save": '<path d="M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4"/>',
    "folder": '<path d="M3 8V6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V8Zm0 2h18"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
    "layers": '<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
    "arrow": '<path d="M5 12h14m-6-6 6 6-6 6"/>',
    "x": '<path d="m6 6 12 12M18 6 6 18"/>',
    "down": '<path d="m6 9 6 6 6-6"/>',
    "wave": '<path d="M3 10v4m4.5-8v12M12 3v18m4.5-14v10M21 10v4"/>',
    "file": '<path d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6q-2 0-2-2V4q0-2 2-2Zm7 0v6h6M8 12h7m-7 4h5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "search": '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
}


def icon(key, color="#515974"):
    body = PATHS.get(key)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round">{body}</svg>')
    if key == "logo":
        svg = Path(__file__).with_name("mark.svg").read_text("utf-8")
    pix = QPixmap(128, 128)
    pix.fill(Qt.transparent)
    with QPainter(pix) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    return QIcon(pix)


class Choice(QComboBox):
    def __init__(self, symbol):
        super().__init__()
        self.symbol = icon(symbol)
        self.arrow = icon("down")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(40)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as painter:
            self.symbol.paint(painter, 13, 11, 18, 18)
            self.arrow.paint(painter, self.width() - 31, 12, 16, 16)


class Wave(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.backdrop = False
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            w, h = self.width(), self.height()
            p.scale(w / 320, h / 70)
            if self.backdrop:
                self.draw_backdrop(p)
                return
            gradient = QLinearGradient(0, 0, 320, 0)
            for x, color in [(0, "#003d3443"), (.18, "#e76382"), (.44, "#ff7745"),
                             (.64, "#ffce88"), (.86, "#ff8054"), (1, "#00433337")]:
                gradient.setColorAt(x, QColor(color))
            p.setPen(QPen(gradient, 0.95))
            for i in range(20):
                curve = QPainterPath(QPointF(0, 34))
                t = (i - 10) / 10
                curve.cubicTo(58, 35 - 4*t, 66, 2 + 31*t, 108, 36 - 8*t)
                curve.cubicTo(156, 86 - 24*t, 161, -23 - 6*t, 204, 30 + 18*t)
                curve.cubicTo(252, 82 - 22*t, 262, 14 + 9*t, 320, 34)
                p.drawPath(curve)

    @staticmethod
    def draw_backdrop(p):
        # Keep the bright crests on either side of the controls.
        ink = QLinearGradient(0, 0, 320, 0)
        for x, color in [(0, "#00e76382"), (.13, "#ace76382"), (.32, "#28ff7745"),
                         (.54, "#10ff7745"), (.72, "#28ffce88"), (.87, "#baffbd77"),
                         (1, "#00ff8054")]:
            ink.setColorAt(x, QColor(color))
        p.setPen(QPen(ink, .48))
        for i in range(15):
            t = (i - 7) / 7
            curve = QPainterPath(QPointF(0, 39 + t))
            curve.cubicTo(37, 38 - 24*t, 40, 14 + 6*t, 82, 40 + 2*t)
            curve.cubicTo(137, 74 - 10*t, 194, 73 + 8*t, 240, 39 - 6*t)
            curve.cubicTo(288, 5 + 19*t, 286, 55 - 4*t, 320, 47 + t)
            p.drawPath(curve)


class Paper(QWidget):
    """A short waveform becomes lines of type on a ruled page."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(254, 162)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.translate(127, 80)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f0ece6"))
            for x in range(-108, 109, 12):
                for y in range(-60, 61, 12):
                    if (x/114)**2 + (y/67)**2 < 1:
                        p.drawEllipse(QPointF(x,y), 1.2, 1.2)
            for angle, fill, border in [(13, "#fff0e8", "#ffd0b7"),
                                         (-7, "#fffcfa", "#dfd9d1")]:
                p.save()
                p.rotate(angle)
                p.setPen(QPen(QColor(border), 1.4))
                p.setBrush(QColor(fill))
                p.drawRoundedRect(QRectF(-43, -54, 86, 108), 10, 10)
                if angle < 0:
                    for i, length in enumerate([30, 53, 46, 51, 24]):
                        shade = "#ff7345" if not i else "#dbd8d3"
                        p.setPen(QPen(QColor(shade), 4, Qt.SolidLine, Qt.RoundCap))
                        p.drawLine(-26, -34 + i * 15, length-26, -34 + i * 15)
                p.restore()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#242535"))
            p.drawRoundedRect(12, 8, 66, 42, 13, 13)
            for i, height in enumerate([6, 14, 22, 11, 26, 17, 8, 13, 5]):
                p.setPen(QPen(QColor("#ff976a"), 3, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(25+i*5, 29-height/2), QPointF(25+i*5, 29+height/2))
            for x, y, r in [(-65, -20, 5), (68, -42, 4), (-63, 30, 2)]:
                p.setPen(QPen(QColor("#ff8758"), 2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(x-r, y, x+r, y)
                p.drawLine(x, y-r, x, y+r)
