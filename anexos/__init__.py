"""Editor e visualizador local de anexos PDF."""

from pathlib import Path

APP_NAME = "Editor e visualizador de anexos PDF"
APP_VERSION = "3.0.1"
ICON_FILENAME = "editor_visualizador_anexos_pdf.ico"

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "EXEMPLO" / "Guia.pdf"
