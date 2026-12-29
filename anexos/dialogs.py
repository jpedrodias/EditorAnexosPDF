"""Diálogos de ficheiros, avisos e autenticação apenas em memória."""

from pathlib import Path

import pymupdf
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QInputDialog, QLineEdit, QMessageBox

from . import pdf

PDF_FILTER = "Ficheiros PDF (*.pdf)"
ALL_FILES = ";;Todos os ficheiros (*)"


def message(parent, title, text, icon=QMessageBox.Critical, options=("Fechar",)):
    dialog = QMessageBox(parent)
    dialog.setWindowTitle(title)
    dialog.setIcon(icon)
    dialog.setTextFormat(Qt.PlainText)
    dialog.setText(text)
    for name in options:
        role = QMessageBox.RejectRole if name in ("Cancelar", "Fechar") else QMessageBox.AcceptRole
        if name == "Descartar":
            role = QMessageBox.DestructiveRole
        control = dialog.addButton(name, role)
        if name == options[0]:
            dialog.setDefaultButton(control)
    dialog.exec()
    answer = dialog.clickedButton().text() if dialog.clickedButton() else "Cancelar"
    dialog.deleteLater()
    return answer


def choose_pdf(parent, title):
    name, _ = QFileDialog.getOpenFileName(parent, title, "", PDF_FILTER + ALL_FILES)
    return Path(name) if name else None


def open_document(parent, name, data=None, *, unlock=True):
    """Só devolve um documento válido. Cancelar não deixa recursos abertos."""
    document = (
        pymupdf.open(str(name)) if data is None else pymupdf.open(stream=data, filetype="pdf")
    )
    try:
        if not document.is_pdf:
            raise ValueError("O ficheiro escolhido não é um PDF válido.")
        if unlock and document.needs_pass:
            prompt = QInputDialog(parent)
            prompt.setWindowTitle("PDF protegido")
            prompt.setLabelText(f"Palavra-passe de {Path(name).name}")
            prompt.setTextEchoMode(QLineEdit.Password)
            prompt.setOkButtonText("Abrir")
            prompt.setCancelButtonText("Cancelar")
            while True:
                if not prompt.exec():
                    prompt.setTextValue("")
                    prompt.deleteLater()
                    document.close()
                    return None
                if document.authenticate(prompt.textValue()):
                    break
                prompt.setTextValue("")
                message(
                    parent,
                    "Palavra-passe incorreta",
                    "Não foi possível desbloquear este PDF. Tente novamente.",
                )
            prompt.setTextValue("")
            prompt.deleteLater()
        if len(document) == 0:
            raise ValueError("O PDF não contém páginas.")
        return document
    except Exception:
        document.close()
        raise


def export_attachment(parent, payload, source):
    filename = Path(payload.filename.replace("\\", "/")).name or "anexo.pdf"
    name, _ = QFileDialog.getSaveFileName(
        parent, "Guardar cópia do anexo", filename, PDF_FILTER + ALL_FILES
    )
    if not name:
        return
    try:
        target = Path(name)
        if source:
            pdf.check_target(source, target)
        target.write_bytes(payload.data)
        parent.status(f"Cópia guardada em {target}")
    except OSError as exc:
        message(parent, "Não foi possível guardar a cópia", str(exc))
    except ValueError as exc:
        message(parent, "Escolha outro nome", str(exc))
