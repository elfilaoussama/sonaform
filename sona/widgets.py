from PySide6.QtCore import Qt, QSize, QTimer, Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication, QGraphicsOpacityEffect, QSizePolicy, QFrame, QLabel, QPushButton, QHBoxLayout, QVBoxLayout, QTableWidget,
    QTableWidgetItem, QStyledItemDelegate, QPlainTextEdit, QHeaderView, QAbstractItemView,
)
from .art import icon, Wave, ACCENT
from .transcript import timestamp

LANGUAGES = dict(entry.split(" ", 1) for entry in """af Afrikaans
sq Albanian
am Amharic
ar Arabic
hy Armenian
as Assamese
az Azerbaijani
ba Bashkir
eu Basque
be Belarusian
bn Bengali
bs Bosnian
br Breton
bg Bulgarian
my Burmese
ca Catalan
zh Chinese
hr Croatian
cs Czech
da Danish
nl Dutch
en English
et Estonian
fo Faroese
fi Finnish
fr French
gl Galician
ka Georgian
de German
el Greek
gu Gujarati
ht Haitian Creole
ha Hausa
haw Hawaiian
he Hebrew
hi Hindi
hu Hungarian
is Icelandic
id Indonesian
it Italian
ja Japanese
jw Javanese
kn Kannada
kk Kazakh
km Khmer
ko Korean
lo Lao
la Latin
lv Latvian
ln Lingala
lt Lithuanian
lb Luxembourgish
mk Macedonian
mg Malagasy
ms Malay
ml Malayalam
mt Maltese
mi Māori
mr Marathi
mn Mongolian
ne Nepali
no Norwegian
nn Norwegian Nynorsk
oc Occitan
ps Pashto
fa Persian
pl Polish
pt Portuguese
pa Punjabi
ro Romanian
ru Russian
sa Sanskrit
sr Serbian
sn Shona
sd Sindhi
si Sinhala
sk Slovak
sl Slovenian
so Somali
es Spanish
su Sundanese
sw Swahili
sv Swedish
tl Tagalog
tg Tajik
ta Tamil
tt Tatar
te Telugu
th Thai
bo Tibetan
tr Turkish
tk Turkmen
uk Ukrainian
ur Urdu
uz Uzbek
vi Vietnamese
cy Welsh
yi Yiddish
yo Yoruba""".splitlines())


def label(text, style="", center=False):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    if center:
        w.setAlignment(Qt.AlignCenter)
    return w


def symbol(key, size=18):
    w = label("")
    w.setPixmap(icon(key).pixmap(size, size))
    return w


def button(text, key, callback, style="", color="#515974"):
    w = QPushButton(icon(key, color), text)
    w.setObjectName(style)
    w.setIconSize(QSize(18, 18))
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(callback)
    return w


def box(parent=None, margin=0, spacing=0, horizontal=False):
    layout = QHBoxLayout(parent) if horizontal else QVBoxLayout(parent)
    layout.setContentsMargins(*([margin] * 4 if isinstance(margin, int) else margin))
    layout.setSpacing(spacing)
    return layout


def panel(name):
    w = QFrame()
    w.setObjectName(name)
    return w


def divider(vertical=False):
    line = panel("line")
    if vertical:
        line.setFixedSize(1, 20)
    else:
        line.setFixedHeight(1)
    return line


def fade_in(widget):
    if (not widget.isVisible() or widget.window().property("reduceMotion")
            or not QApplication.isEffectEnabled(Qt.UI_AnimateCombo)):
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", effect)
    animation.setDuration(145)
    animation.setStartValue(0.42)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.finished.connect(lambda: widget.setGraphicsEffect(None))
    animation.start()


class DropArea(QFrame):
    browse = Signal()
    remove = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("drop")
        self.setMinimumHeight(138)
        self.setCursor(Qt.PointingHandCursor)
        layout = box(self, (10, 6, 10, 12), 5)
        layout.addStretch()
        self.wave = Wave(self)
        self.wave.backdrop = True
        self.head = label("", "dropTitle", True)
        self.head.setMinimumWidth(1)
        self.head.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sub = label("", "dropNote", True)
        layout.addWidget(self.head)
        layout.addWidget(self.sub)
        layout.addSpacing(8)
        controls = box(horizontal=True, spacing=7)
        self.pick = button("Browse files", "folder", lambda: self.browse.emit(), "browse", "#2a2731")
        self.clear = button("", "x", lambda: self.remove.emit(), "remove", "white")
        self.clear.setFixedSize(36, 36)
        self.clear.setToolTip("Remove file")
        self.clear.setAccessibleName("Remove file")
        controls.addStretch()
        controls.addWidget(self.pick)
        controls.addWidget(self.clear)
        controls.addStretch()
        layout.addLayout(controls)
        layout.addStretch()
        self.display(None)

    def compact(self, enabled, short=False):
        self.setFixedHeight(106 if short else 116 if enabled else 138)
        self.layout().setSpacing(2 if enabled else 5)
        self.position_wave()
        self.wave.update()

    def position_wave(self):
        self.wave.setGeometry(2, 0, self.width() - 4, self.height())

    def display(self, path, size=0):
        self.path = path
        self.clear.setVisible(bool(path))
        self.pick.setText("Change file" if path else "Browse files")
        fade_in(self.head)
        fade_in(self.sub)
        self.head.setToolTip(str(path or ""))
        self.fit()
        self.sub.setText(f"{path.suffix[1:].upper()}   ·   {size / 1048576:.2f} MB" if path
                         else "MP3, WAV, M4A, MP4, MOV and more")

    def fit(self):
        self.head.setText(self.head.fontMetrics().elidedText(self.path.name, Qt.ElideMiddle,
                          self.width() - 36) if self.path else "Drop an audio or video file")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.position_wave()
        self.fit()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.browse.emit()

    def highlight(self, on):
        self.setProperty("active", on)
        self.style().unpolish(self)
        self.style().polish(self)


class TextDelegate(QStyledItemDelegate):
    typing = Signal()

    def createEditor(self, parent, option, index):
        editor = QPlainTextEdit(parent)
        editor.textChanged.connect(self.typing)
        return editor

    def setEditorData(self, editor, index):
        editor.setPlainText(index.data())

    def setModelData(self, editor, model, index):
        model.setData(index, editor.toPlainText().strip())


class TranscriptTable(QTableWidget):
    def __init__(self):
        super().__init__(0, 2)
        self.setAccessibleName("Transcript")
        self.setHorizontalHeaderLabels(["Start time", "Text"])
        self.verticalHeader().hide()
        self.horizontalHeader().hide()
        self.setColumnWidth(0, 84)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.verticalHeader().setMinimumSectionSize(52)
        self.setShowGrid(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setItemDelegateForColumn(1, TextDelegate(self))
        self.reflow = QTimer(self, singleShot=True, interval=90)
        self.reflow.timeout.connect(self.size_visible)
        self.horizontalHeader().sectionResized.connect(lambda *_: self.reflow.start(75))
        self.verticalScrollBar().valueChanged.connect(self.schedule_visible)
        self.heights = {}

    def schedule_visible(self):
        if not self.reflow.isActive():
            self.reflow.start(16)

    def size_visible(self):
        # Keep offscreen rows at their last known height until they enter the viewport.
        y = 0
        width = self.columnWidth(1)
        while y < self.viewport().height():
            row = self.rowAt(y)
            if row < 0:
                break
            item = self.item(row, 1)
            key = (width, item.text() if item else "")
            if self.heights.get(row) != key:
                self.heights[row] = key
                self.resizeRowToContents(row)
            y = max(y + 1, self.rowViewportPosition(row) + self.rowHeight(row))

    def commit_edit(self):
        if self.state() == QAbstractItemView.EditingState:
            editor = self.indexWidget(self.currentIndex())
            if isinstance(editor, QPlainTextEdit):
                delegate = self.itemDelegateForColumn(1)
                delegate.commitData.emit(editor)
                delegate.closeEditor.emit(editor)

    def append(self, cue):
        row = self.rowCount()
        self.insertRow(row)
        stamp = QTableWidgetItem(timestamp(cue.start)[:8])
        stamp.setForeground(QColor(ACCENT))
        stamp.setToolTip(f"{timestamp(cue.start)} – {timestamp(cue.end)}")
        stamp.setFlags(stamp.flags() & ~Qt.ItemIsEditable)
        self.setItem(row, 0, stamp)
        self.setItem(row, 1, QTableWidgetItem(cue.text))
        self.schedule_visible()
