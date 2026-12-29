"""Opções da próxima inserção e índice de anexos da página atual."""

import pymupdf
from PySide6.QtCore import QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
)

from . import pdf
from .visual import Choice, box, button, glyph, label, panel, symbol


def icon_samples():
    """Usa os desenhos que o próprio motor PDF gera para estes quatro nomes."""
    with pymupdf.open() as doc:
        page = doc.new_page()
        for name in pdf.SUPPORTED_ICONS:
            annotation = page.add_file_annot((40, 40), b"pdf", "amostra.pdf", icon=name)
            pix = annotation.get_pixmap(matrix=pymupdf.Matrix(3, 3), alpha=True)
            image = QImage(
                pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGBA8888_Premultiplied
            )
            yield name, QIcon(QPixmap.fromImage(image))


class LabelOption(QCheckBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isChecked():
            with QPainter(self) as painter:
                painter.drawPixmap(1, (self.height() - 16) // 2, glyph("check", "#ffffff", 16))


class InsertionPanel(QFrame):
    changed = Signal()
    locate = Signal(object)
    openRequested = Signal(object)

    def __init__(self, settings):
        super().__init__()
        self.setObjectName("card")
        self.setMinimumWidth(276)
        self.setMaximumWidth(322)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        layout = box(self, 9, (18, 17, 18, 14), vertical=True)
        title = box()
        title.addWidget(symbol("clip", size=21))
        title.addWidget(label("Novo anexo", "heading"))
        title.addStretch()
        layout.addLayout(title)
        layout.addSpacing(2)
        switch, segments = panel("switch", 3, 3)
        self.mode = QButtonGroup(self)
        self.icons = button("Ícone", "clip", self._update_mode, "segment")
        self.snapshots = button(
            "Miniatura", "image", self._update_mode, "segment", "Snapshot da primeira página"
        )
        for control in (self.icons, self.snapshots):
            control.setCheckable(True)
            self.mode.addButton(control)
            segments.addWidget(control, 1)
        layout.addWidget(switch)
        saved = settings.get_choice("insertion", "representation", "Paperclip", pdf.ICON_OPTIONS)
        (self.snapshots if saved == pdf.SNAPSHOT_OPTION else self.icons).setChecked(True)
        self.icon_label = label("Representação", "strong")
        layout.addWidget(self.icon_label)
        self.icon_choice = Choice("Representação")
        self.icon_choice.setIconSize(QSize(21, 21))
        for name, icon in icon_samples():
            self.icon_choice.addItem(icon, name)
        self.icon_choice.setCurrentText(saved)
        layout.addWidget(self.icon_choice)
        self.explanation = label(
            "A primeira página do PDF fica visível e abre com um duplo clique.", "muted", True
        )
        layout.addWidget(self.explanation)
        self.size_label = label("", "strong")
        layout.addWidget(self.size_label)
        self.icon_size = Choice("Tamanho do ícone")
        self.snapshot_size = Choice("Largura da miniatura")
        for widget, key, values, unit, default in (
            (self.icon_size, "icon_size", pdf.SUPPORTED_ICON_SIZES, "pt", pdf.DEFAULT_ICON_SIZE),
            (
                self.snapshot_size,
                "snapshot_width",
                pdf.SUPPORTED_SNAPSHOT_SIZES,
                "px",
                pdf.DEFAULT_SNAPSHOT_SIZE,
            ),
        ):
            for size in values:
                widget.addItem(f"{size} {unit}", size)
            widget.setCurrentIndex(
                widget.findData(settings.get_int_choice("insertion", key, default, values))
            )
            layout.addWidget(widget)
        layout.addWidget(label("Descrição", "strong"))
        self.description = QLineEdit(settings.get_text("insertion", "description", "Fluxo"))
        self.description.setAccessibleName("Descrição opcional")
        self.description.setPlaceholderText("Opcional")
        self.description.setClearButtonEnabled(True)
        layout.addWidget(self.description)
        self.show_label = LabelOption("Mostrar descrição na página")
        self.show_label.setChecked(settings.get_bool("insertion", "show_description", True))
        self.show_label.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.show_label)
        layout.addSpacing(3)
        hint, row = panel("guide", 8, (11, 10, 11, 10))
        hint.setMinimumHeight(61)
        row.addWidget(symbol("cursor"), 0, Qt.AlignTop)
        row.addWidget(
            label("Faça duplo clique num espaço livre da página para inserir o PDF.", "note", True),
            1,
        )
        layout.addWidget(hint)
        layout.addSpacing(3)
        layout.addWidget(panel("rule")[0])
        heading = box()
        heading.addWidget(label("Anexos na página", "strong"))
        self.count = label("0", "count")
        heading.addWidget(self.count)
        heading.addStretch()
        layout.addLayout(heading)
        self.empty = label("Abra um PDF para ver os anexos desta página.", "muted", True)
        self.empty.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.addWidget(self.empty, 1)
        self.items = QListWidget()
        self.items.setAccessibleName("Anexos na página")
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setTextElideMode(Qt.ElideMiddle)
        self.items.setMinimumHeight(60)
        self.items.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.items.setCursor(Qt.PointingHandCursor)
        self.items.currentItemChanged.connect(self._locate)
        self.items.itemActivated.connect(
            lambda item: self.openRequested.emit(item.data(Qt.UserRole))
        )
        self.items.hide()
        layout.addWidget(self.items, 1)
        self._update_mode()
        for widget in (self.icon_choice, self.icon_size, self.snapshot_size):
            widget.currentIndexChanged.connect(self.changed)
        self.description.textChanged.connect(self.changed)
        self.show_label.toggled.connect(self.changed)

    def _update_mode(self):
        snapshot = self.snapshots.isChecked()
        for widget in (self.icon_label, self.icon_choice, self.icon_size):
            widget.setVisible(not snapshot)
        self.explanation.setVisible(snapshot)
        self.snapshot_size.setVisible(snapshot)
        self.size_label.setText("Largura da miniatura" if snapshot else "Tamanho do ícone")
        self.changed.emit()

    @property
    def representation(self):
        return pdf.SNAPSHOT_OPTION if self.snapshots.isChecked() else self.icon_choice.currentText()

    @property
    def selected_size(self):
        return (self.snapshot_size if self.snapshots.isChecked() else self.icon_size).currentData()

    def store(self, settings):
        for key, value in {
            "description": self.description.text(),
            "show_description": self.show_label.isChecked(),
            "representation": self.representation,
            "icon_size": self.icon_size.currentData(),
            "snapshot_width": self.snapshot_size.currentData(),
        }.items():
            settings.set_value("insertion", key, value)

    def populate(self, regions):
        self.count.setText(str(len(regions)))
        self.empty.setText("Esta página ainda não tem anexos.")
        self.empty.setVisible(not regions)
        self.items.setVisible(bool(regions))
        with QSignalBlocker(self.items):
            self.items.clear()
            for region in regions:
                text = pdf.attachment_display_text(region.description, region.filename)
                item = QListWidgetItem(QIcon(glyph("doc", "#07816e")), text)
                item.setToolTip(f"{region.filename}\nDuplo clique para abrir")
                item.setData(Qt.UserRole, region)
                self.items.addItem(item)

    def _locate(self, current, previous):
        if current:
            self.locate.emit(current.data(Qt.UserRole))

    def highlight(self, region):
        with QSignalBlocker(self.items):
            for row in range(self.items.count()):
                if self.items.item(row).data(Qt.UserRole) == region:
                    self.items.setCurrentRow(row)
                    return
            self.items.setCurrentRow(-1)
