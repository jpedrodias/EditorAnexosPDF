"""Janela de leitura, navegação e visualização de PDFs incorporados."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from . import APP_VERSION, dialogs, pdf, settings
from .canvas import PageArea, PageCanvas
from .visual import ShortLabel, box, button, glyph, label, panel, symbol

MIN_ZOOM, MAX_ZOOM, ZOOM_STEP = 0.25, 5.0, 1.20


class PdfWindow(QWidget):
    def __init__(self, preferences, *, editable, parent=None):
        super().__init__(parent, Qt.Window)
        self.settings = preferences
        self.editable = editable
        self.section = "main_window" if editable else "embedded_viewer"
        self.doc = None
        self.source_path = None
        self.page_number = 0
        self.fit = True
        self.zoom = 1.0
        self._status = ""
        self._was_maximized = False
        self._save_timer = QTimer(self, singleShot=True, interval=settings.SETTINGS_SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self.save_preferences)
        self._fit_timer = QTimer(self, singleShot=True, interval=140)
        self._fit_timer.timeout.connect(self._refit)
        minimum = (780, 530) if editable else (540, 370)
        self.setMinimumSize(*minimum)
        outer = box(self, 0, vertical=True)
        header, self.top = panel("topbar", 10, (22, 14, 22, 14))
        mark = symbol("clip", "#103844", 25)
        mark.setObjectName("mark")
        mark.setAlignment(Qt.AlignCenter)
        mark.setFixedSize(39, 39)
        self.top.addWidget(mark)
        self.top.addWidget(label("Anexos PDF" if editable else "Anexo PDF", "brand"))
        self.tagline = label("Editor e visualizador" if editable else "Visualizador", "tagline")
        self.top.addSpacing(6)
        self.top.addWidget(self.tagline)
        self.top.addStretch()
        self.full_button = button("", "full", self.fullscreen, "nav", "Ecrã inteiro (F11)")
        self.top.addWidget(self.full_button)
        outer.addWidget(header)
        self.body = box(None, 16, (20, 18, 20, 16))
        outer.addLayout(self.body, 1)
        card, self.page_layout = panel("card", 11, (16, 13, 16, 12), True)
        self.body.addWidget(card, 1)
        self.toolbar, tools = panel("tools", 4)
        tools.addWidget(symbol("doc", size=20))
        self.filename = ShortLabel("file")
        tools.addWidget(self.filename, 1)
        self.prev_button = button(
            "", "left", lambda: self.navigate(-1), "small", "Página anterior (Page Up)"
        )
        self.next_button = button(
            "", "right", lambda: self.navigate(1), "small", "Página seguinte (Page Down)"
        )
        self.page_text = label("", "strong")
        self.page_text.setAlignment(Qt.AlignCenter)
        tools.addWidget(self.prev_button)
        tools.addWidget(self.page_text)
        tools.addWidget(self.next_button)
        tools.addSpacing(10)
        self.less = button("", "minus", lambda: self.change_zoom(-1), "small", "Reduzir (Ctrl+−)")
        self.more = button("", "plus", lambda: self.change_zoom(1), "small", "Ampliar (Ctrl++)")
        self.percentage = label("100%", "strong")
        self.percentage.setMinimumWidth(47)
        self.percentage.setAlignment(Qt.AlignCenter)
        tools.addWidget(self.less)
        tools.addWidget(self.percentage)
        tools.addWidget(self.more)
        self.fit_button = button("", "fit", self.fit_width, "small", "Ajustar à largura (Ctrl+0)")
        self.fit_button.setCheckable(True)
        tools.addWidget(self.fit_button)
        self.page_layout.addWidget(self.toolbar)
        self.area = PageArea()
        self.canvas = PageCanvas(editable)
        self.area.setWidget(self.canvas)
        self.area.zoomRequested.connect(self.change_zoom)
        self.area.widthChanged.connect(self._fit_timer.start)
        self.canvas.activated.connect(self.open_attachment)
        self.page_layout.addWidget(self.area, 1)
        self.hint = ShortLabel("muted")
        self.page_layout.addWidget(self.hint)
        footer, self.bottom = panel("footer", 10, (22, 12, 22, 12))
        self.bottom.addWidget(symbol("lock", size=19))
        self.status_text = ShortLabel("strong")
        self.bottom.addWidget(self.status_text, 1)
        self.canvas.hint.connect(lambda text: self.status_text.display(text or self._status))
        outer.addWidget(footer)
        for key, action in (
            ("PgUp", lambda: self.navigate(-1)),
            ("PgDown", lambda: self.navigate(1)),
            ("Ctrl++", lambda: self.change_zoom(1)),
            ("Ctrl+=", lambda: self.change_zoom(1)),
            ("Ctrl+-", lambda: self.change_zoom(-1)),
            ("Ctrl+0", self.fit_width),
            ("F11", self.fullscreen),
            ("Esc", self.escape),
        ):
            self.shortcut(key, action)

    def shortcut(self, sequence, action):
        shortcut = QShortcut(QKeySequence(sequence), self)
        shortcut.activated.connect(action)

    def restore(self):
        default = (
            settings.DEFAULT_MAIN_GEOMETRY if self.editable else settings.DEFAULT_EMBEDDED_GEOMETRY
        )
        value = settings._validated_geometry(
            self.settings.get_text(self.section, "geometry", default), default
        )
        data = settings._WINDOW_GEOMETRY_PATTERN.fullmatch(value)
        target = QRect(
            int(data["x"] or 0), int(data["y"] or 0), int(data["width"]), int(data["height"])
        )
        screen = QApplication.screenAt(target.center()) if data["x"] else None
        available = (screen or self.screen()).availableGeometry()
        target.setWidth(min(target.width(), available.width()))
        target.setHeight(min(target.height(), max(self.minimumHeight(), available.height() - 40)))
        if screen is None:
            target.moveCenter(available.center())
        else:
            target.moveTop(
                max(
                    available.top() + 30,
                    min(target.top(), available.bottom() - target.height() + 1),
                )
            )
            target.moveLeft(
                max(available.left(), min(target.left(), available.right() - target.width() + 1))
            )
        self.setGeometry(target)
        self._was_maximized = self.settings.get_text(self.section, "state", "normal") == "zoomed"
        if self.settings.get_bool(self.section, "fullscreen", False):
            self.setWindowState(Qt.WindowFullScreen)
        elif self._was_maximized:
            self.setWindowState(Qt.WindowMaximized)
        self._full_icon()

    def save_preferences(self):
        rect = self.normalGeometry()
        if rect.isValid():
            self.settings.set_value(
                self.section,
                "geometry",
                f"{rect.width()}x{rect.height()}{rect.x():+d}{rect.y():+d}",
            )
        maximized = self._was_maximized if self.isFullScreen() else self.isMaximized()
        self.settings.set_value(self.section, "state", "zoomed" if maximized else "normal")
        self.settings.set_value(self.section, "fullscreen", self.isFullScreen())
        if not self.settings.save():
            self.status(
                "Não foi possível guardar as preferências. " + str(self.settings.last_error)
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.tagline.setVisible(self.width() >= (910 if self.editable else 735))
        self._save_timer.start()

    def moveEvent(self, event):
        super().moveEvent(event)
        self._save_timer.start()

    def fullscreen(self):
        if self.isFullScreen():
            if self._was_maximized:
                self.showMaximized()
            else:
                self.showNormal()
        else:
            self._was_maximized = self.isMaximized()
            self.showFullScreen()
        self._full_icon()
        self._save_timer.start()

    def _full_icon(self):
        self.full_button.setIcon(QIcon(glyph("exit" if self.isFullScreen() else "full", "#ffffff")))
        tip = "Sair do ecrã inteiro (F11)" if self.isFullScreen() else "Ecrã inteiro (F11)"
        self.full_button.setToolTip(tip)
        self.full_button.setAccessibleName(tip)

    def escape(self):
        if self.isFullScreen():
            self.fullscreen()
        elif self.editable:
            self.canvas.select(None)
        else:
            self.close()

    def status(self, text):
        self._status = text
        self.status_text.display(text)

    def navigate(self, step):
        if self.doc is not None and 0 <= self.page_number + step < len(self.doc):
            self.page_number += step
            self.render(reset=True)

    def change_zoom(self, direction):
        if self.doc is None or self.canvas.drag:
            return
        self.fit = False
        self.zoom = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom * ZOOM_STEP**direction))
        self.render(self.selected_ref())

    def selected_ref(self):
        return self.canvas.selection.annotation_xref if self.canvas.selection else None

    def _refit(self):
        if self.fit and self.doc is not None and not self.canvas.drag:
            self.fit_width()

    def fit_width(self):
        if self.doc is not None:
            self.fit = True
            self.render(self.selected_ref())

    def render(self, selected_xref=None, *, reset=False):
        page = self.doc[self.page_number]
        if self.fit:
            available = max(1, self.area.viewport().width() - 2)
            self.zoom = max(MIN_ZOOM, min(MAX_ZOOM, available / max(page.rect.width, 1)))
        bar = self.area.verticalScrollBar()
        y = 0 if reset else bar.value() / self.canvas.zoom
        self.canvas.load(page, self.zoom, selected_xref)
        bar.setValue(round(y * self.zoom))
        if reset:
            self.area.horizontalScrollBar().setValue(0)
        self.prev_button.setEnabled(self.page_number > 0)
        self.next_button.setEnabled(self.page_number + 1 < len(self.doc))
        self.page_text.setText(f"{self.page_number + 1} / {len(self.doc)}")
        self.percentage.setText(f"{self.zoom:.0%}")
        self.more.setEnabled(self.zoom < MAX_ZOOM)
        self.less.setEnabled(self.zoom > MIN_ZOOM)
        self.fit_button.setChecked(self.fit)

    def open_attachment(self, region):
        try:
            payload = pdf.extract_attachment(self.doc[self.page_number], region.annotation_xref)
        except Exception as exc:
            dialogs.message(self, "Não foi possível extrair o anexo", str(exc))
            return
        try:
            document = dialogs.open_document(self, payload.filename, payload.data)
        except Exception:
            document = None
        if document is None:
            if (
                dialogs.message(
                    self,
                    "Guardar cópia?",
                    "Não foi possível visualizar este anexo. Pretende guardar uma cópia local?",
                    QMessageBox.Question,
                    ("Guardar", "Cancelar"),
                )
                == "Guardar"
            ):
                dialogs.export_attachment(self, payload, self.source_path)
            return
        viewer = EmbeddedPdfViewer(self, document, payload)
        viewer.show()
        self.status(f"Anexo aberto   ·   {payload.filename}")

    def closeEvent(self, event):
        self._fit_timer.stop()
        self._save_timer.stop()
        self.save_preferences()
        for viewer in self.findChildren(EmbeddedPdfViewer, options=Qt.FindDirectChildrenOnly):
            if viewer.isVisible():
                viewer.close()
        if self.doc is not None:
            self.doc.close()
            self.doc = None
            self.canvas.document = None
        event.accept()


class EmbeddedPdfViewer(PdfWindow):
    def __init__(self, parent, document, payload):
        super().__init__(parent.settings, editable=False, parent=parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.payload = payload
        self.doc = document
        self.source_path = parent.source_path
        self.setWindowTitle(f"{payload.filename} — Anexo PDF v{APP_VERSION}")
        self.filename.display(payload.filename)
        self.hint.display(payload.description or "Sem descrição")
        self.status("Duplo clique num anexo para o abrir.")
        self.bottom.addWidget(button("Fechar", "close", self.close, "saveAs", "Fechar (Esc)"))
        self.bottom.addWidget(
            button(
                "Guardar cópia…", "download", self.save_copy, "primary", "Guardar cópia (Ctrl+S)"
            )
        )
        self.shortcut("Ctrl+S", self.save_copy)
        self.restore()

    def showEvent(self, event):
        super().showEvent(event)
        if self.canvas.page is None:
            self.render(reset=True)

    def save_copy(self):
        dialogs.export_attachment(self, self.payload, self.source_path)
