"""Fluxos de abertura, inserção, edição e gravação do PDF principal."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox, QScrollArea

from . import APP_NAME, APP_VERSION, EXAMPLE, dialogs, pdf
from .settings import SettingsManager
from .sidebar import InsertionPanel
from .visual import ART, button, label, panel, vector
from .window import PdfWindow


class PdfAttachmentEditor(PdfWindow):
    def __init__(self, settings=None):
        super().__init__(settings or SettingsManager(), editable=True)
        self.output_path = None
        self.dirty = False
        self.undo_stack = []
        self.setAcceptDrops(True)
        self.top.insertWidget(
            self.top.count() - 1,
            button("Abrir PDF", "open", self.choose_document, "top", "Abrir PDF (Ctrl+O)"),
        )
        self.undo = button(
            "Anular último",
            "undo",
            self.undo_last_attachment,
            "top",
            "Remover o último anexo inserido (Ctrl+Z)",
        )
        self.top.insertWidget(self.top.count() - 1, self.undo)
        self.toggle = button(
            "", "panel", self.toggle_panel, "small", "Mostrar ou ocultar o painel de anexos"
        )
        self.toggle.setCheckable(True)
        self.toggle.setChecked(True)
        self.toolbar.layout().addWidget(self.toggle)
        self.toolbar.hide()
        self.area.hide()
        self._welcome()
        self.sidebar = InsertionPanel(self.settings)
        self.side_scroll = QScrollArea()
        self.side_scroll.setWidgetResizable(True)
        self.side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.side_scroll.setWidget(self.sidebar)
        self.side_scroll.setFixedWidth(314)
        self.body.addWidget(self.side_scroll)
        self.sidebar.changed.connect(self._save_timer.start)
        self.sidebar.locate.connect(self.locate)
        self.sidebar.openRequested.connect(self.open_attachment)
        self.canvas.selected.connect(self.sidebar.highlight)
        self.canvas.geometryChanged.connect(self.apply_drag)
        self.canvas.insertRequested.connect(self.choose_attachment)
        self.save_as = button(
            "Guardar como…", "copy", self.save_pdf_as, "saveAs", "Guardar como (Ctrl+Shift+S)"
        )
        self.save = button("Guardar", "save", self.save_pdf, "primary", "Guardar (Ctrl+S)")
        self.bottom.addWidget(self.save_as)
        self.bottom.addWidget(self.save)
        for key, action in (
            ("Ctrl+O", self.choose_document),
            ("Ctrl+S", self.save_pdf),
            ("Ctrl+Shift+S", self.save_pdf_as),
            ("Ctrl+Z", self.undo_last_attachment),
        ):
            self.shortcut(key, action)
        self.status("Os seus ficheiros ficam neste computador.")
        self.update_controls()
        self.restore()

    def _welcome(self):
        self.welcome, layout = panel("welcome", 12, 0, True)
        title, row = panel("welcomeTitle")
        row.addWidget(label("Documento", "heading"))
        row.addStretch()
        if EXAMPLE.is_file():
            row.addWidget(button("Abrir exemplo", "book", lambda: self.open_pdf(EXAMPLE)))
        layout.addWidget(title)
        self.drop, center = panel("drop", 9, 10, True)
        layout.addWidget(self.drop, 1)
        center.addStretch(3)
        art = label()
        art.setPixmap(vector(ART, 210, 142, 194))
        center.addWidget(art, 0, Qt.AlignCenter)
        center.addSpacing(3)
        center.addWidget(label("Arraste um PDF para aqui", "hero"), 0, Qt.AlignCenter)
        description = label("Abra o documento onde pretende ver ou inserir anexos.", "muted", True)
        description.setAlignment(Qt.AlignCenter)
        center.addWidget(description)
        center.addSpacing(8)
        center.addWidget(
            button("Escolher PDF", "open", self.choose_document, "dark", "Abrir PDF (Ctrl+O)"),
            0,
            Qt.AlignCenter,
        )
        center.addStretch(4)
        self.page_layout.insertWidget(0, self.welcome, 1)
        self.hint.display("As alterações são guardadas numa cópia do original.")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.width()
        self.side_scroll.setFixedWidth(max(292, min(318, round(width * 0.285))))
        margin = 12 if width < 960 or self.height() < 660 else 20
        self.body.setContentsMargins(margin, margin - 2, margin, margin - 2)
        self.body.setSpacing(margin - 4)
        if self.doc is not None:
            self._editing_hint()

    def _editing_hint(self):
        self.hint.display(
            "Duplo clique para abrir. Arraste para mover."
            if self.area.width() < 610
            else "Duplo clique para abrir um anexo. Arraste-o para mover ou use um canto para redimensionar."
        )

    def toggle_panel(self):
        self.side_scroll.setVisible(self.toggle.isChecked())

    def save_preferences(self):
        self.sidebar.store(self.settings)
        super().save_preferences()

    def _show_drop(self, active):
        self.drop.setProperty("active", active)
        self.drop.style().unpolish(self.drop)
        self.drop.style().polish(self.drop)
        self.drop.update()

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if (
            len(urls) == 1
            and urls[0].isLocalFile()
            and urls[0].toLocalFile().lower().endswith(".pdf")
        ):
            self._show_drop(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self._show_drop(False)
        event.accept()

    def dropEvent(self, event):
        self._show_drop(False)
        path = Path(event.mimeData().urls()[0].toLocalFile())
        event.acceptProposedAction()
        self.open_pdf(path)

    def choose_document(self):
        path = dialogs.choose_pdf(self, "Abrir o PDF principal")
        if path:
            self.open_pdf(path)

    def confirm_changes(self):
        if not self.dirty:
            return True
        choice = dialogs.message(
            self,
            "Alterações por guardar",
            "Pretende guardar as alterações antes de continuar?",
            QMessageBox.Question,
            ("Guardar", "Descartar", "Cancelar"),
        )
        return choice == "Descartar" or (choice == "Guardar" and self.save_pdf())

    def open_pdf(self, path: Path):
        if not self.confirm_changes():
            return False
        document = None
        try:
            document = dialogs.open_document(self, path)
            if document is None:
                return False
            document.load_page(0)
        except Exception as exc:
            if document is not None:
                document.close()
            dialogs.message(self, "Não foi possível abrir o PDF", str(exc))
            return False
        if self.doc is not None:
            self.doc.close()
        self.doc = document
        self.source_path = Path(path)
        self.output_path = None
        self.dirty = False
        self.undo_stack.clear()
        self.fit = True
        self.page_number = 0
        self.welcome.hide()
        self.toolbar.show()
        self.area.show()
        self.area.setFocus()
        self.page_layout.activate()
        self.filename.display(self.source_path.name)
        self._editing_hint()
        self.render(reset=True)
        self.status("Original protegido   ·   As alterações serão guardadas numa cópia.")
        if document.get_sigflags() > 0:
            dialogs.message(
                self,
                "Assinaturas digitais",
                "Este PDF contém ou permite assinaturas digitais. Alterar o documento pode invalidar as assinaturas existentes.",
                QMessageBox.Warning,
            )
        return True

    def render(self, selected_xref=None, *, reset=False):
        super().render(selected_xref, reset=reset)
        self.sidebar.populate(self.canvas.regions)
        self.sidebar.highlight(self.canvas.selection)
        self.update_controls()

    def update_controls(self):
        name = f" — {self.source_path.name}" if self.source_path else ""
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}{name}{' *' if self.dirty else ''}")
        self.save.setEnabled(self.doc is not None)
        self.save_as.setEnabled(self.doc is not None)
        self.undo.setEnabled(bool(self.undo_stack))

    def locate(self, region):
        self.canvas.select(region)
        rect = self.canvas.display_rect(region.icon_rect)
        center = (rect.tl + rect.br) * 0.5
        self.area.ensureVisible(round(center.x * self.zoom), round(center.y * self.zoom), 80, 80)
        self.status(f"{region.filename}   ·   Duplo clique para abrir o anexo.")

    def choose_attachment(self, x, y):
        path = dialogs.choose_pdf(self, "Escolher o PDF a incorporar")
        if path:
            self.insert_attachment(path, x, y)

    def insert_attachment(self, path: Path, x: float, y: float):
        mode = self.sidebar.representation
        size = self.sidebar.selected_size
        try:
            if path.suffix.lower() != ".pdf":
                raise ValueError("Escolha um ficheiro PDF.")
            data = path.read_bytes()
            # A inserção como ícone não exige a palavra-passe de um PDF protegido.
            thumbnail = mode == pdf.SNAPSHOT_OPTION
            document = dialogs.open_document(self, path.name, data, unlock=thumbnail)
            if document is None:
                self.status("Inserção cancelada.")
                return
            with document:
                snapshot = pdf.snapshot_image(document, size) if thumbnail else None
            added = pdf.add_attachment(
                self.doc,
                self.page_number,
                x,
                y,
                data,
                path.name,
                mode,
                size,
                self.sidebar.description.text(),
                self.sidebar.show_label.isChecked(),
                snapshot,
            )
        except Exception as exc:
            dialogs.message(self, "Não foi possível adicionar o anexo", str(exc))
            return
        self.undo_stack.append(added)
        self.dirty = True
        self.render(added.annotation_xref)
        self.status(f"Anexo inserido   ·   {path.name}   ·   Alterações por guardar")

    def apply_drag(self, state):
        if self.doc is None or state.page_number != self.page_number:
            return
        try:
            pdf.commit_drag(self.doc, state)
        except Exception as exc:
            dialogs.message(self, "Não foi possível editar o anexo", str(exc))
        else:
            self.dirty = True
            action = "movido" if state.mode == "move" else "redimensionado"
            self.status(f"Anexo {action}   ·   Alterações por guardar")
        self.render(state.annotation_xref)

    def undo_last_attachment(self):
        if not self.undo_stack:
            return
        added = self.undo_stack[-1]
        try:
            pdf.remove_attachment(self.doc, added)
        except Exception as exc:
            dialogs.message(self, "Não foi possível anular a inserção", str(exc))
            return
        self.undo_stack.pop()
        self.dirty = True
        switched = self.page_number != added.page_number
        self.page_number = added.page_number
        self.render(reset=switched)
        self.status(f"Inserção anulada   ·   {added.filename}   ·   Alterações por guardar")

    def save_pdf(self):
        if self.output_path is None:
            return self.save_pdf_as()
        return self.save_to(self.output_path)

    def save_pdf_as(self):
        if self.doc is None:
            return False
        directory = Path.home() if self.source_path == EXAMPLE else self.source_path.parent
        name = directory / f"{self.source_path.stem}_com_anexos.pdf"
        selected, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF com anexos", str(name), dialogs.PDF_FILTER
        )
        return bool(selected) and self.save_to(Path(selected))

    def save_to(self, target):
        try:
            pdf.save_copy(self.doc, self.source_path, target)
        except Exception as exc:
            dialogs.message(self, "Não foi possível guardar o PDF", str(exc))
            return False
        self.output_path = target
        self.dirty = False
        self.status(f"Cópia guardada   ·   {target}")
        self.update_controls()
        return True

    def closeEvent(self, event):
        if self.confirm_changes():
            super().closeEvent(event)
        else:
            event.ignore()
