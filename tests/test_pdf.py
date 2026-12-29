"""Regressões do formato PDF. Todas as escritas usam cópias temporárias."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf

from anexos import EXAMPLE, ROOT, pdf

LEGACY = ROOT / "EXEMPLO" / "EXEMPLO_COM_ANEXOS.pdf"


class PdfTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="Teste de cópias & anexos ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.target = self.root / "cópia & relatório.pdf"
        self.data = LEGACY.read_bytes()
        self.source = self.root / "original.pdf"
        self.source.write_bytes(self.data)
        self.doc = pymupdf.open(self.source)
        self.addCleanup(self.doc.close)

    def test_existing_files_and_hit_detection(self):
        original = pdf.collect_attachment_regions(self.doc[0])
        self.assertEqual(len(original), 1)
        self.assertEqual(original[0].filename, "fluxo.pdf")
        with pymupdf.open(EXAMPLE) as doc:
            self.assertEqual([p.rotation for p in doc], [0, 90])
            for page in doc:
                regions = pdf.collect_attachment_regions(page)
                self.assertEqual(len(regions), 2)
                self.assertEqual(regions[1].filename, "Horários.pdf")
                for region in regions:
                    for rect in (region.icon_rect, region.label_rect):
                        if not rect:
                            continue
                        visual = pdf.display_rect_from_pdf_rect(page, pymupdf.Rect(rect))
                        self.assertTrue(page.rect.contains(visual))
                        center = (visual.tl + visual.br) * 0.5
                        self.assertEqual(
                            pdf.find_attachment_region(
                                regions, center.x, center.y, page.derotation_matrix
                            ),
                            region,
                        )
                    payload = pdf.extract_attachment(page, region.annotation_xref)
                    with pymupdf.open(stream=payload.data, filetype="pdf") as child:
                        self.assertEqual(len(child), 1)

    def test_icons_unicode_and_undo_after_save(self):
        added = []
        for n, icon in enumerate(pdf.SUPPORTED_ICONS):
            added.append(
                pdf.add_attachment(
                    self.doc,
                    0,
                    20,
                    20 + 60 * n,
                    self.data,
                    "Ação & registo.pdf",
                    icon,
                    36,
                    "Ação" if n else "",
                    n != 1,
                )
            )
        pdf.save_copy(self.doc, self.source, self.target)
        with pymupdf.open(self.target) as doc:
            regions = pdf.collect_attachment_regions(doc[0])[1:]
            self.assertEqual(len(regions), 4)
            self.assertEqual(regions[0].description, "")
            self.assertIsNone(regions[0].label_rect)
            self.assertIsNone(regions[1].label_rect)
            self.assertEqual(regions[1].description, "Ação")
            self.assertIsNotNone(regions[2].label_rect)
            for region in regions:
                self.assertEqual(region.filename, "Ação & registo.pdf")
                self.assertEqual(
                    pdf.extract_attachment(doc[0], region.annotation_xref).data, self.data
                )
        for item in reversed(added):
            pdf.remove_attachment(self.doc, item)
        pdf.save_copy(self.doc, self.source, self.target)
        with pymupdf.open(self.target) as doc:
            self.assertEqual(len(list(doc[0].annots())), 1)
        self.assertEqual(self.source.read_bytes(), self.data)

    def test_snapshot_rotations_and_sizes(self):
        for rotation, size in zip((0, 90, 180, 270), pdf.SUPPORTED_SNAPSHOT_SIZES):
            with self.subTest(rotation=rotation), pymupdf.open() as doc:
                doc.new_page(width=450, height=600).set_rotation(rotation)
                snapshot = pdf.snapshot_image(self.doc, size)
                added = pdf.add_attachment(
                    doc,
                    0,
                    415,
                    355,
                    self.data,
                    "exemplo.pdf",
                    pdf.SNAPSHOT_OPTION,
                    size,
                    "Teste longo de etiqueta visível",
                    True,
                    snapshot,
                )
                (region,) = pdf.collect_attachment_regions(doc[0])
                self.assertTrue(
                    doc[0].rect.contains(
                        pdf.display_rect_from_pdf_rect(doc[0], pymupdf.Rect(region.hit_rect))
                    )
                )
                self.assertIsNotNone(region.label_rect)
                self.assertEqual(
                    pdf.extract_attachment(doc[0], added.annotation_xref).data, self.data
                )
                self.assertGreater(len(doc[0].get_pixmap().samples), 0)
                pdf.remove_attachment(doc, added)
                self.assertEqual(list(doc[0].annots()), [])

    def test_protect_source_and_previous_copy(self):
        with self.assertRaises(ValueError):
            pdf.save_copy(self.doc, self.source, self.source)
        self.target.write_bytes(b"anterior")
        with (
            patch("anexos.pdf.os.replace", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            pdf.save_copy(self.doc, self.source, self.target)
        self.assertEqual(self.target.read_bytes(), b"anterior")
        self.assertEqual(self.source.read_bytes(), self.data)
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_rollback_after_partial_insertion(self):
        before = pdf.collect_attachment_regions(self.doc[0])
        with (
            patch("anexos.pdf._add_visible_label_annotation", side_effect=ValueError("erro")),
            self.assertRaisesRegex(ValueError, "erro"),
        ):
            pdf.add_attachment(
                self.doc, 0, 100, 100, self.data, "teste.pdf", "Paperclip", 36, "teste"
            )
        self.assertEqual(pdf.collect_attachment_regions(self.doc[0]), before)

    def test_encrypted_copy(self):
        private = self.root / "protegido.pdf"
        self.doc.save(
            str(private),
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="autor",
            user_pw="leitura",
        )
        with pymupdf.open(private) as doc:
            self.assertTrue(doc.authenticate("leitura"))
            pdf.add_attachment(doc, 0, 50, 50, self.data, "anexo.pdf", "Graph", 32)
            pdf.save_copy(doc, private, self.target)
        with pymupdf.open(self.target) as doc:
            self.assertTrue(doc.needs_pass)
            self.assertTrue(doc.authenticate("leitura"))
            region = pdf.collect_attachment_regions(doc[0])[-1]
            self.assertEqual(pdf.extract_attachment(doc[0], region.annotation_xref).data, self.data)
