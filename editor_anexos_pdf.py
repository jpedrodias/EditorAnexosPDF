#!/usr/bin/env python3
"""Arranque do editor de anexos PDF para Python e PyInstaller."""

import os
import sys
import tempfile
from pathlib import Path

from anexos import APP_NAME, APP_VERSION, EXAMPLE, ICON_FILENAME, ROOT


def main():
    test = sys.argv[1:] == ["--autoteste"]
    if test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from anexos import pdf, visual
    from anexos.editor import PdfAttachmentEditor
    from anexos.settings import SettingsManager

    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(QIcon(str(ROOT / ICON_FILENAME)))
    visual.configure(app)
    if test:
        with tempfile.TemporaryDirectory() as folder:
            editor = PdfAttachmentEditor(SettingsManager(Path(folder) / "teste.ini"))
            editor.show()
            app.processEvents()
            if not EXAMPLE.is_file() or app.windowIcon().isNull() or not editor.open_pdf(EXAMPLE):
                return 1
            app.processEvents()
            editor.grab()
            if not editor.canvas.regions or editor.canvas._error:
                return 1
            pdf.extract_attachment(editor.doc[0], editor.canvas.regions[0].annotation_xref)
            editor.close()
            return 0
    editor = PdfAttachmentEditor()
    editor.show()
    if len(sys.argv) > 1:
        editor.open_pdf(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
