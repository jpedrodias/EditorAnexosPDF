"""Prepara apenas o ambiente local Windows criado por INSTALAR_E_INICIAR.bat."""

import csv
import hashlib
import os
import subprocess
import sys
import tempfile
from http.client import HTTPException
from importlib import metadata, util
from pathlib import Path
from urllib.request import urlopen

BIN = Path(__file__).resolve().parent / "EditorAnexosPDF.bin"
WHEELS = BIN / "wheels"

# Wheels do PyPI para CPython 3.14 Windows x64, nas versões de requirements-exe.txt.
PACKAGES = (
    (
        "4a/61/d563bbccba262f9dd6d2d35ccb72593648184d886188efb12d9ce8f34dd6/"
        "pymupdf-1.28.2-cp310-abi3-win_amd64.whl",
        "ebd244918798502d7b4504c90410d1711a4d7675a32584ca30f1bab419ecbffe",
    ),
    (
        "f1/e0/492879f69d94f91f60fc8cd05ba03650e9520afebb2fb7aa12777d7c7f38/"
        "pillow-12.3.0-cp314-cp314-win_amd64.whl",
        "fdafc9cce40277e0f7a0feabce0ee50dd2fa1800f3b38015e51296b5e814048d",
    ),
    (
        "fa/6a/488cf05549e3888dff5424e7713e29e45955c14f2041bf99f3f493b1acc8/"
        "shiboken6-6.10.3-cp39-abi3-win_amd64.whl",
        "38261c88e87a1c32d1302b642b755470d2369c78af3c7d7d9e95d631f79b556c",
    ),
    (
        "bf/11/7cfcfc74213b8e33aecef6fa05dcedf45e65385155f07486a514a9777b0d/"
        "pyside6_essentials-6.10.3-cp39-abi3-win_amd64.whl",
        "051a70e2df79cf1c012a208ad82a98e8de23ca7fe3b0f3344d07152d15705b59",
    ),
)


def installed(filename):
    """Verifica versão e ficheiros registados pelo pip, mesmo após uma instalação interrompida."""
    name, version, *_ = filename.split("-")
    try:
        package = metadata.distribution(name)
        # A lista .files pode omitir precisamente os ficheiros que desapareceram.
        record = package.read_text("RECORD")
        if package.version != version or not record:
            return False
        for path, _, expected_size in csv.reader(record.splitlines()):
            if path.endswith(".pyc"):
                continue
            size = package.locate_file(path).stat().st_size
            if expected_size and size != int(expected_size):
                return False
    except (metadata.PackageNotFoundError, OSError, ValueError, csv.Error):
        return False
    return True


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def wheel(remote, expected):
    target = WHEELS / Path(remote).name
    if target.is_file() and digest(target) == expected:
        return target

    WHEELS.mkdir(parents=True, exist_ok=True)
    print(f"A descarregar {target.name} do PyPI...", flush=True)
    with tempfile.TemporaryDirectory(dir=WHEELS) as temporary:
        partial = Path(temporary) / target.name
        with urlopen(f"https://files.pythonhosted.org/packages/{remote}", timeout=90) as response:
            with partial.open("wb") as stream:
                while data := response.read(1024 * 1024):
                    stream.write(data)
        if digest(partial) != expected:
            raise ValueError(f"SHA-256 incorreto para {target.name}. Tente novamente.")
        os.replace(partial, target)
    return target


def prepare():
    if Path(sys.prefix).resolve() != (BIN / "ambiente").resolve() or sys.prefix == sys.base_prefix:
        raise RuntimeError("Use INSTALAR_E_INICIAR.bat para preparar o ambiente local.")
    missing = [wheel(remote, sha) for remote, sha in PACKAGES if not installed(Path(remote).name)]
    if not missing:
        return
    print("A instalar os componentes em falta...", flush=True)
    python = [sys.executable, "-I", "-B"]
    if util.find_spec("pip") is None:
        subprocess.run([*python, "-m", "ensurepip"], check=True)
    subprocess.run(
        [
            *python,
            "-m",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            "install",
            "--no-index",
            "--no-cache-dir",
            "--no-deps",
            "--no-compile",
            "--force-reinstall",
            *missing,
        ],
        check=True,
    )
    subprocess.run(
        [*python, "-c", "import pymupdf, PIL.Image, PySide6.QtWidgets, PySide6.QtSvg"],
        check=True,
    )


if __name__ == "__main__":
    try:
        prepare()
    except (
        OSError,
        HTTPException,
        ValueError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Erro na preparação do editor. {error}", file=sys.stderr)
        sys.exit(1)
