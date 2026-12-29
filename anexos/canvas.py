"""Página interativa comum ao editor e ao visualizador."""

from __future__ import annotations

import math

import pymupdf
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QScrollArea, QWidget

from . import pdf


class PageArea(QScrollArea):
    zoomRequested = Signal(int)
    widthChanged = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("paper")
        self.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.setAccessibleName("Página do PDF")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.widthChanged.emit()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            if event.angleDelta().y():
                self.zoomRequested.emit(1 if event.angleDelta().y() > 0 else -1)
            event.accept()
        else:
            super().wheelEvent(event)


class PageCanvas(QWidget):
    selected = Signal(object)
    activated = Signal(object)
    insertRequested = Signal(float, float)
    geometryChanged = Signal(object)
    hint = Signal(str)

    def __init__(self, editable: bool):
        super().__init__()
        self.editable = editable
        self.setMouseTracking(True)
        self.document = None
        self.page_number = 0
        self.zoom = 1.0
        self.regions = []
        self.selection = None
        self.drag = None
        self._image = None
        self._tile = None
        self._error = None

    @property
    def page(self):
        # reload_page exige que a interface não retenha outra referência à página.
        return self.document[self.page_number] if self.document is not None else None

    def load(self, page: pymupdf.Page, zoom: float, selected_xref=None):
        self.document = page.parent
        self.page_number = page.number
        self.zoom = zoom
        self.regions = pdf.collect_attachment_regions(page)
        self._image = self._tile = self._error = None
        self.setFixedSize(math.ceil(page.rect.width * zoom), math.ceil(page.rect.height * zoom))
        self.select(next((r for r in self.regions if r.annotation_xref == selected_xref), None))

    def select(self, region):
        self.drag = None
        self.selection = region
        self.selected.emit(region)
        self.update()

    def display_rect(self, rect):
        return pdf.display_rect_from_pdf_rect(self.page, pymupdf.Rect(rect))

    def _render_tile(self, visible):
        # O custo de ampliar uma planta de grandes dimensões fica limitado à zona visível.
        ratio = self.devicePixelRatioF()
        if (
            self._tile is not None
            and self._tile.contains(visible)
            and self._image.devicePixelRatio() == ratio
        ):
            return
        tile = visible.adjusted(-96, -160, 96, 160).intersected(self.rect())
        clip = (
            pymupdf.Rect(tile.x(), tile.y(), tile.x() + tile.width(), tile.y() + tile.height())
            / self.zoom
        )
        scale = self.zoom * ratio
        pix = self.page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale),
            clip=clip,
            colorspace=pymupdf.csRGB,
            alpha=False,
            annots=True,
        )
        self._origin = QPointF(pix.x / ratio, pix.y / ratio)
        self._image = QImage(
            pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888
        ).copy()
        self._image.setDevicePixelRatio(ratio)
        self._tile = tile

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.fillRect(event.rect(), Qt.white)
            if self.page is None:
                return
            try:
                if not self._error:
                    self._render_tile(self.visibleRegion().boundingRect().united(event.rect()))
            except Exception as exc:
                self._error = f"Não foi possível apresentar esta página.\n{exc}"
            if self._error:
                painter.drawText(event.rect(), Qt.AlignCenter | Qt.TextWordWrap, self._error)
                return
            painter.drawImage(self._origin, self._image)
            if self.selection and self.editable:
                icon, label = self._selection_rects()
                if label:
                    painter.setPen(QPen(QColor("#0755a1"), 1.5, Qt.DashLine))
                    painter.drawRect(icon.united(label))
                    painter.drawRect(label)
                painter.setPen(QPen(QColor("#0979dc"), 2))
                painter.drawRect(icon)
                painter.setBrush(Qt.white)
                for rect in self._handles(icon).values():
                    painter.drawRect(rect)

    def _selection_rects(self):
        if self.drag:
            icon = self.drag.preview_icon_rect
            label = self.drag.preview_label_rect
        else:
            icon = self.display_rect(self.selection.icon_rect)
            label = (
                self.display_rect(self.selection.label_rect) if self.selection.label_rect else None
            )

        def scaled(rect):
            x0, y0, x1, y1 = rect
            return QRectF(
                x0 * self.zoom, y0 * self.zoom, (x1 - x0) * self.zoom, (y1 - y0) * self.zoom
            )

        return scaled(icon), scaled(label) if label else None

    @staticmethod
    def _handles(icon):
        points = {
            "nw": icon.topLeft(),
            "ne": icon.topRight(),
            "sw": icon.bottomLeft(),
            "se": icon.bottomRight(),
        }
        return {key: QRectF(point.x() - 5, point.y() - 5, 10, 10) for key, point in points.items()}

    def _handle_at(self, pos):
        if self.selection and self.editable:
            for name, rect in self._handles(self._selection_rects()[0]).items():
                if rect.contains(pos):
                    return name
        return None

    def _region(self, pos):
        return pdf.find_attachment_region(
            self.regions, pos.x() / self.zoom, pos.y() / self.zoom, self.page.derotation_matrix
        )

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or not self.editable or self.page is None:
            return
        pos = event.position()
        handle = self._handle_at(pos)
        region = self.selection if handle else self._region(pos)
        self.select(region)
        if region:
            icon = tuple(self.display_rect(region.icon_rect))
            label = tuple(self.display_rect(region.label_rect)) if region.label_rect else None
            self.drag = pdf.AttachmentDragState(
                mode="resize" if handle else "move",
                resize_handle=handle,
                page_number=self.page.number,
                annotation_xref=region.annotation_xref,
                label_annotation_xref=region.label_annotation_xref,
                start_display_x=pos.x() / self.zoom,
                start_display_y=pos.y() / self.zoom,
                start_canvas_x=pos.x(),
                start_canvas_y=pos.y(),
                start_icon_rect=icon,
                start_label_rect=label,
                preview_icon_rect=icon,
                preview_label_rect=label,
            )

    def mouseMoveEvent(self, event):
        if self.page is None:
            return
        pos = event.position()
        if self.drag:
            pdf.update_drag(self.drag, self.page.rect, pos.x(), pos.y(), self.zoom)
            if self.drag.moved:
                if self.drag.mode == "move":
                    self.setCursor(Qt.SizeAllCursor)
                rect = pymupdf.Rect(self.drag.preview_icon_rect)
                self.hint.emit(
                    f"{rect.width:.0f} × {rect.height:.0f} pt   ·   Largue para aplicar a alteração."
                )
                self.update()
            return
        handle = self._handle_at(pos)
        region = self._region(pos)
        if handle:
            self.setCursor(Qt.SizeFDiagCursor if handle in ("nw", "se") else Qt.SizeBDiagCursor)
            self.hint.emit("Arraste o canto para redimensionar o anexo.")
        elif region:
            self.setCursor(Qt.PointingHandCursor)
            self.hint.emit(
                f"{pdf.attachment_display_text(region.description, region.filename)}   ·   Duplo clique para abrir"
            )
        else:
            self.unsetCursor()
            self.hint.emit("")

    def leaveEvent(self, event):
        if not self.drag:
            self.hint.emit("")
            self.unsetCursor()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        state, self.drag = self.drag, None
        self.unsetCursor()
        self.hint.emit("")
        if state and state.moved:
            self.geometryChanged.emit(state)
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.LeftButton or self.page is None:
            return
        pos = event.position()
        region = self._region(pos)
        if region:
            if self.editable:
                self.select(region)
            self.activated.emit(region)
        elif self.editable:
            self.insertRequested.emit(pos.x() / self.zoom, pos.y() / self.zoom)
