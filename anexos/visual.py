"""Identidade visual, símbolos vetoriais e controlos comuns do editor."""

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

PATHS = {
    "clip": "M20 11 11 20a5.7 5.7 0 1 1-8-8l9-9a4 4 0 0 1 5.7 5.7L9 17.4a2.1 2.1 0 0 1-3-3L14 6.5",
    "open": "M3 17V5q0-1 1-1h5l2 2h7q1 0 1 1v2M3 19l3-9h16l-3 9Z",
    "save": "M4 3h12l5 5v13H3V3Zm3 0v6h9V3M7 21v-8h10v8",
    "copy": "M9 8h12v13H9zM15 5V3H3v12h3",
    "download": "M4 16v4h16v-4M12 3v12m-5-5 5 5 5-5",
    "undo": "M4 10h10a6 6 0 0 1 0 12h-2M9 5l-5 5 5 5",
    "full": "M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5",
    "exit": "M9 4v5H4m16 0h-5V4M4 15h5v5m6 0v-5h5",
    "close": "M5 5l14 14m0-14L5 19",
    "doc": "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4",
    "book": "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
    "left": "M15 6l-6 6 6 6",
    "right": "M9 6l6 6-6 6",
    "down": "M6 9l6 6 6-6",
    "minus": "M5 12h14",
    "plus": "M5 12h14M12 5v14",
    "fit": "M2 4v16M22 4v16M5 12h14M9 8l-4 4 4 4m6-8 4 4-4 4",
    "lock": "M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2Zm1 0V7a5 5 0 0 1 10 0v3M12 14v3",
    "cursor": "M4 4l16 7-7 2-2 7zM14 14l6 6",
    "check": "M4 12l5 5L20 6",
    "panel": "M3 4h18v16H3zM15 4v16",
    "image": "M3 4h18v16H3zM3 16l5-5 5 5 3-3 5 5M15 8a1 1 0 1 0 2 0 1 1 0 1 0-2 0",
}

# A ilustração é vetorial para manter contornos nítidos em ecrãs de alta densidade.
ART = """
<ellipse cx="106" cy="127" rx="76" ry="7" fill="#dfeeed"/>
<g transform="rotate(-13 92 70)">
<rect x="52" y="21" width="79" height="99" rx="9" fill="#b3dfdb"/>
<rect x="58" y="27" width="67" height="87" rx="5" fill="#e1f4ef"/></g>
<path d="M88 12h43l24 24v76q0 10-10 10H88q-10 0-10-10V22q0-10 10-10" fill="#fff" stroke="#173d4d" stroke-width="4"/>
<path d="M131 13v15q0 8 8 8h15" stroke="#173d4d" stroke-width="4" fill="#6fe0c6"/>
<path d="M94 78h43M94 89h30M94 100h20" stroke="#bad3da" stroke-width="5" stroke-linecap="round"/>
<rect x="63" y="36" width="62" height="30" rx="6" fill="#db5654"/>
<path fill="none" stroke="#fff" stroke-width="3.1" d="M76 59V44h6a4 4 0 0 1 0 8h-6M91 44h3q6 0 6 7t-6 7h-3zM106 59V44h9m-9 7h7"/>
<circle cx="151" cy="99" r="29" fill="#0b8274" stroke="#f6fbfb" stroke-width="4"/>
<g transform="translate(137 85) scale(1.25)">
<path d="M20 11 11 20a5.7 5.7 0 1 1-8-8l9-9a4 4 0 0 1 5.7 5.7L9 17.4a2.1 2.1 0 0 1-3-3L14 6.5" stroke="white" fill="none" stroke-width="2.2" stroke-linecap="round"/></g>
<path d="M27 67h12m-6-6v12M172 25h10m-5-5v10" stroke="#28b89c" stroke-width="3.5" stroke-linecap="round"/>
<circle cx="40" cy="100" r="3.8" fill="#ffb356"/><circle cx="189" cy="60" r="4" fill="#96dbd0"/>
"""


def vector(body, width, height, size):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">{body}</svg>'
    pixmap = QPixmap(size * 2, round(size * 2 * height / width))
    pixmap.fill(Qt.transparent)
    with QPainter(pixmap) as painter:
        QSvgRenderer(QByteArray(svg.encode())).render(painter)
    pixmap.setDevicePixelRatio(2)
    return pixmap


def glyph(name, color="#345466", size=18):
    path = f'<path d="{PATHS[name]}" stroke="{color}" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round" fill="none"/>'
    return vector(path, 24, 24, size)


def label(text="", role="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


def symbol(name, color="#087e6e", size=18):
    widget = label()
    widget.setPixmap(glyph(name, color, size))
    return widget


class ShortLabel(QLabel):
    """Impede que nomes e mensagens longos façam crescer a janela."""

    def __init__(self, role=""):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setObjectName(role)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.full = ""

    def display(self, text):
        self.full = text
        self.setToolTip(text)
        self._fit()

    def _fit(self):
        self.setText(
            self.fontMetrics().elidedText(self.full, Qt.ElideMiddle, max(1, self.width() - 2))
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


def button(text, name, action, role="", tip=""):
    widget = QPushButton(text)
    widget.setObjectName(role)
    if name:
        ink = "#ffffff" if role in ("primary", "top", "nav", "dark") else "#345466"
        widget.setIcon(QIcon(glyph(name, ink)))
        widget.setIconSize(QSize(18, 18))
    if tip:
        widget.setToolTip(tip)
    widget.setAccessibleName(text or tip)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


def box(parent=None, gap=8, margins=0, vertical=False):
    layout = QVBoxLayout(parent) if vertical else QHBoxLayout(parent)
    layout.setSpacing(gap)
    layout.setContentsMargins(*(margins if isinstance(margins, tuple) else (margins,) * 4))
    return layout


def panel(role, gap=8, margins=0, vertical=False):
    frame = QFrame()
    frame.setObjectName(role)
    return frame, box(frame, gap, margins, vertical)


class Choice(QComboBox):
    def __init__(self, caption):
        super().__init__()
        self.setAccessibleName(caption)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as painter:
            painter.drawPixmap(self.width() - 27, (self.height() - 16) // 2, glyph("down", size=16))


def configure(app):
    app.setStyle("Fusion")
    font = QFont("Segoe UI")
    font.setPixelSize(14)
    app.setFont(font)
    palette = app.palette()
    for key, value in {
        QPalette.Window: "#f2f6f8",
        QPalette.WindowText: "#173548",
        QPalette.Text: "#173548",
        QPalette.Base: "#ffffff",
        QPalette.Button: "#ffffff",
        QPalette.ButtonText: "#173548",
        QPalette.Highlight: "#087e6e",
        QPalette.HighlightedText: "#ffffff",
        QPalette.PlaceholderText: "#67818e",
        QPalette.ToolTipBase: "#ffffff",
        QPalette.ToolTipText: "#173548",
    }.items():
        palette.setColor(key, QColor(value))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


STYLE = """
QFrame#topbar {background: #102d3c;}
QFrame#footer {background: white; border-top: 1px solid #d5e2e8;}
QFrame#card {background: white; border: 1px solid #d6e2e8; border-radius: 14px;}
QFrame#drop {background: #f7fbfb; border: 2px dashed #b6d6d4; border-radius: 12px;}
QFrame#drop[active=true] {background: #e1f7f1; border-color: #078271;}
QFrame#switch {background: #edf3f5; border-radius: 9px;}
QFrame#rule {background: #dce7eb; max-height: 1px; min-height: 1px;}
QFrame#guide {background: #edf8f6; border-radius: 9px;}
QLabel {background: transparent; color: #173548;}
QLabel#brand {color: white; font-size: 24px; font-weight: 700;}
QLabel#tagline {color: #c1d6dd;}
QLabel#mark {background: #69e4c4; border-radius: 11px;}
QLabel#heading {font-size: 17px; font-weight: 700;}
QLabel#hero {font-size: 21px; font-weight: 700;}
QLabel#strong, QLabel#file {font-weight: 600;}
QLabel#muted {color: #516e7e; font-size: 13px;}
QLabel#note {color: #236559; font-size: 13px;}
QLabel#count {background: #e1f6f0; color: #006f5b; border-radius: 7px; padding: 3px 9px; font-weight: 600;}
QPushButton, QComboBox, QLineEdit {
    background: white; color: #173548; border: 1px solid #c9dbe3; border-radius: 8px;
    min-height: 34px; padding: 0px 11px; selection-background-color: #087e6e; selection-color: white;
}
QPushButton {font-weight: 600; font-size: 13px;}
QPushButton:hover, QComboBox:hover, QLineEdit:hover {border-color: #63ad9e; background: #f4fcfa;}
QPushButton:pressed {background: #d6f1eb;}
QPushButton#primary, QPushButton#dark, QPushButton#saveAs {min-height: 40px; padding: 0 18px; font-size: 14px;}
QPushButton#primary {background: #087c6c; border-color: #087c6c; color: white;}
QPushButton#primary:hover {background: #006556;}
QPushButton#dark {background: #173c4e; border-color: #173c4e; color: white;}
QPushButton#dark:hover {background: #24566a;}
QPushButton#top, QPushButton#nav {color: white; background: #1b3c4d; border-color: #385566;}
QPushButton#nav {min-width: 34px; padding: 0;}
QPushButton#nav:hover, QPushButton#top:hover {background: #2b5366;}
QPushButton#segment {border: 1px solid transparent; background: transparent; color: #43616f; min-height: 30px; padding: 0 4px;}
QPushButton#segment:checked {background: white; color: #006f61; border-color: #d8e5eb;}
QPushButton#small {min-width: 30px; min-height: 30px; padding: 0; border-color: transparent;}
QPushButton#small:hover, QPushButton#small:checked {background: #e2f5ef; border-color: #b7e5d9;}
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#saveAs:disabled {background: #e7eef1; border-color: #e7eef1; color: #728b99;}
QPushButton#top:disabled {background: #173644; border-color: #2b4858; color: #8ca6b2;}
QPushButton#small:disabled {background: transparent; border-color: transparent;}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QPushButton#segment:focus, QPushButton#small:focus, QPushButton#top:focus, QPushButton#nav:focus, QPushButton#primary:focus, QPushButton#dark:focus, QPushButton#saveAs:focus {border: 2px solid #36b9a2;}
QComboBox {padding-right: 28px;}
QComboBox::drop-down {width: 0px; border: none;}
QComboBox QAbstractItemView {background: white; color: #173548; selection-background-color: #087c6c; selection-color: white;}
QCheckBox {spacing: 8px; color: #294858; font-size: 13px;}
QCheckBox::indicator {width: 16px; height: 16px; border: 1px solid #8da7b3; border-radius: 4px; background: white;}
QCheckBox::indicator:checked {background: #087c6c; border-color: #087c6c;}
QCheckBox:focus {color: #007565; text-decoration: underline;}
QScrollArea {border: none; background: transparent;}
QScrollArea#paper {background: #e5edf1; border-radius: 7px;}
QScrollBar:vertical {width: 12px; background: transparent;}
QScrollBar:horizontal {height: 12px; background: transparent;}
QScrollBar::handle {background: #a8bdc6; border: 2px solid transparent; border-radius: 5px;}
QScrollBar::handle:vertical {min-height: 28px;}
QScrollBar::handle:horizontal {min-width: 28px;}
QScrollBar::handle:hover {background: #7596a4;}
QScrollBar::handle:disabled {background: transparent;}
QScrollBar::add-line, QScrollBar::sub-line {width: 0; height: 0;}
QScrollBar::add-page, QScrollBar::sub-page {background: transparent;}
QListWidget {background: white; border: none; outline: 0;}
QListWidget::item {border: 1px solid #dde8ed; border-radius: 8px; padding: 7px; margin: 2px 0;}
QListWidget::item:hover {background: #f4faf9;}
QListWidget::item:selected {background: #e5f7f2; color: #0a675b; border-color: #50bfa9;}
QToolTip {color: #15394b; background: white; border: 1px solid #b5cbd5; padding: 4px;}
"""
