"""Interação Qt sem janelas no ambiente de trabalho nem preferências reais."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pymupdf
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from anexos import EXAMPLE, ROOT, dialogs, pdf, visual
from anexos.editor import PdfAttachmentEditor
from anexos.settings import SettingsManager
from anexos.window import EmbeddedPdfViewer

LEGACY = ROOT / "EXEMPLO" / "EXEMPLO_COM_ANEXOS.pdf"


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        visual.configure(cls.app)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.ini = self.root / "teste.ini"
        self.window = PdfAttachmentEditor(SettingsManager(self.ini))
        self.window.show()
        self.app.processEvents()
        messages = patch.object(dialogs, "message", return_value="Cancelar")
        self.alert = messages.start()
        self.addCleanup(messages.stop)

    def tearDown(self):
        self.window.dirty = False
        self.window.close()
        self.app.processEvents()

    def load(self, path=EXAMPLE):
        self.assertTrue(self.window.open_pdf(path))
        self.app.processEvents()
        self.window.fit_width()
        self.window.grab()
        self.assertIsNone(self.window.canvas._error)

    def test_drag_drop_and_dirty_confirmation(self):
        w = self.window
        self.assertFalse(w.save.isEnabled())
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(EXAMPLE))])
        event = QDragEnterEvent(QPoint(50, 50), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        w.dragEnterEvent(event)
        self.assertTrue(event.isAccepted())
        w.dropEvent(QDropEvent(QPointF(50, 50), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
        self.assertEqual(w.source_path, EXAMPLE)
        w.dirty = True
        self.assertFalse(w.open_pdf(LEGACY))
        self.assertFalse(w.close())
        self.assertEqual(w.source_path, EXAMPLE)
        self.assertTrue(w.isVisible())

    def test_insert_snapshot_and_undo_across_pages(self):
        self.load()
        w = self.window
        w.sidebar.snapshots.click()
        w.sidebar.description.setText("Ficha técnica")
        with patch.object(dialogs, "choose_pdf", return_value=LEGACY):
            QTest.mouseDClick(w.canvas, Qt.LeftButton, pos=QPoint(15, 10))
        self.alert.assert_not_called()
        self.assertEqual(w.sidebar.items.count(), 3)
        self.assertEqual(w.canvas.selection.description, "Ficha técnica")
        self.assertTrue(w.undo.isEnabled())
        self.assertFalse(w.save_to(EXAMPLE))
        target = self.root / "prova.pdf"
        self.assertTrue(w.save_to(target))
        self.assertFalse(w.dirty)
        w.next_button.click()
        self.assertEqual(w.page_number, 1)
        w.undo.click()
        self.assertEqual(w.page_number, 0)
        self.assertEqual(w.sidebar.items.count(), 2)
        self.assertTrue(w.save_pdf())
        with pymupdf.open(target) as saved:
            self.assertEqual(len(pdf.collect_attachment_regions(saved[0])), 2)

    def test_move_and_resize_rotated_snapshot(self):
        self.load()
        w = self.window
        w.navigate(1)
        w.sidebar.items.setCurrentRow(0)
        canvas = w.canvas
        start = canvas.display_rect(canvas.selection.icon_rect)
        label = canvas.display_rect(canvas.selection.label_rect)
        point = QPoint(round((label.x0 + 5) * w.zoom), round((label.y0 + 5) * w.zoom))
        QTest.mousePress(canvas, Qt.LeftButton, pos=point)
        QTest.mouseMove(canvas, point + QPoint(14, 12))
        self.assertFalse(w.dirty)
        QTest.mouseRelease(canvas, Qt.LeftButton, pos=point + QPoint(14, 12))
        self.alert.assert_not_called()
        self.assertTrue(w.dirty)
        moved = canvas.display_rect(canvas.selection.icon_rect)
        self.assertGreater(moved.x0, start.x0)
        corner = QPoint(round(moved.x1 * w.zoom), round(moved.y1 * w.zoom))
        QTest.mousePress(canvas, Qt.LeftButton, pos=corner)
        QTest.mouseMove(canvas, corner + QPoint(12, 10))
        QTest.mouseRelease(canvas, Qt.LeftButton, pos=corner + QPoint(12, 10))
        self.alert.assert_not_called()
        resized = canvas.display_rect(canvas.selection.icon_rect)
        self.assertGreater(resized.width, moved.width)
        self.assertAlmostEqual(resized.width / resized.height, start.width / start.height, places=3)
        w.escape()
        self.assertIsNone(canvas.selection)

    def test_invalid_input_preserves_open_document(self):
        self.load()
        bad = self.root / "inválido.pdf"
        bad.write_bytes(b"formato desconhecido")
        self.assertFalse(self.window.open_pdf(bad))
        self.assertEqual(self.window.source_path, EXAMPLE)
        self.window.insert_attachment(bad, 22, 23)
        self.assertEqual(len(self.window.canvas.regions), 2)
        self.assertFalse(self.window.dirty)
        self.assertEqual(self.alert.call_count, 2)

    def test_non_pdf_payload_can_be_extracted(self):
        path = self.root / "outro.pdf"
        with pymupdf.open() as doc:
            doc.new_page().add_file_annot((40, 40), b"texto", "nota.txt")
            doc.save(str(path))
        self.load(path)
        self.alert.return_value = "Guardar"
        output = self.root / "extraido.txt"
        with patch.object(dialogs.QFileDialog, "getSaveFileName", return_value=(str(output), "")):
            self.window.open_attachment(self.window.canvas.regions[0])
        self.assertEqual(output.read_bytes(), b"texto")
        self.assertIsNone(self.window.findChild(EmbeddedPdfViewer))

    def test_nested_viewer_extract_and_zoom(self):
        self.load(LEGACY)
        w = self.window
        (region,) = w.canvas.regions
        point = QPoint(
            round((region.icon_rect[0] + 5) * w.zoom), round((region.icon_rect[1] + 5) * w.zoom)
        )
        QTest.mouseDClick(w.canvas, Qt.LeftButton, pos=point)
        viewer = w.findChild(EmbeddedPdfViewer)
        self.assertIsNotNone(viewer)
        self.app.processEvents()
        self.assertTrue(viewer.fit)
        viewer.change_zoom(-1)
        zoom = viewer.zoom
        viewer.resize(670, 490)
        QTest.qWait(170)
        self.assertEqual(viewer.zoom, zoom)
        viewer.fit_button.click()
        self.assertTrue(viewer.fit)
        name = self.root / "cópia.pdf"
        with patch.object(dialogs.QFileDialog, "getSaveFileName", return_value=(str(name), "")):
            viewer.save_copy()
        self.assertEqual(name.read_bytes(), viewer.payload.data)
        viewer.open_attachment(viewer.canvas.regions[0])
        nested = viewer.findChild(EmbeddedPdfViewer)
        self.assertIsNotNone(nested)
        nested.escape()
        viewer.escape()
        self.assertFalse(viewer.isVisible())
        self.alert.assert_not_called()

    def test_zoom_shortcuts_fullscreen_and_layout(self):
        self.load()
        w = self.window
        w.activateWindow()
        w.area.setFocus()
        self.app.processEvents()
        QTest.keyClick(w, Qt.Key_PageDown)
        self.assertEqual(w.page_number, 1)
        QTest.keyClick(w, Qt.Key_Minus, Qt.ControlModifier)
        self.assertFalse(w.fit)
        QTest.keyClick(w, Qt.Key_0, Qt.ControlModifier)
        self.assertTrue(w.fit)
        QTest.keyClick(w, Qt.Key_F11)
        self.assertTrue(w.isFullScreen())
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertFalse(w.isFullScreen())
        w.resize(780, 530)
        self.app.processEvents()
        self.assertGreater(w.area.width(), 330)
        w.toggle.click()
        self.assertFalse(w.side_scroll.isVisible())

    def test_preferences_legacy_and_invalid_ini(self):
        self.ini.write_bytes(b"\xff")
        self.assertIsNotNone(SettingsManager(self.ini).last_error)
        self.ini.write_text(
            "[application]\nversion = 2.7\n[insertion]\nrepresentation = Sem ícone (snapshot)\nicon_size = 48\nsnapshot_width = 384\nshow_description = no\ndescription =\n[main_window]\ngeometry = 900x600+10+15\n",
            encoding="utf-8",
        )
        other = PdfAttachmentEditor(SettingsManager(self.ini))
        self.assertEqual(other.sidebar.selected_size, 384)
        self.assertFalse(other.sidebar.show_label.isChecked())
        self.assertEqual(other.sidebar.description.text(), "")
        other.sidebar.icons.click()
        self.assertEqual(other.sidebar.selected_size, 48)
        other.sidebar.description.setText("Preço 25%")
        other.close()
        saved = SettingsManager(self.ini)
        self.assertEqual(saved.get_text("insertion", "description", ""), "Preço 25%")
        self.assertEqual(saved.get_text("insertion", "snapshot_width", ""), "384")

    def test_cancel_encrypted_snapshot_and_allow_icon(self):
        self.load()
        w = self.window
        path = self.root / "protegido.pdf"
        with pymupdf.open(LEGACY) as doc:
            doc.save(
                str(path),
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="dono",
                user_pw="leitura",
            )
        w.sidebar.snapshots.click()
        with patch.object(dialogs.QInputDialog, "exec", return_value=0):
            w.insert_attachment(path, 20, 20)
        self.assertFalse(w.dirty)
        self.assertEqual(len(w.canvas.regions), 2)
        w.sidebar.icons.click()
        w.insert_attachment(path, 20, 20)
        self.assertTrue(w.dirty)
        self.alert.assert_not_called()
