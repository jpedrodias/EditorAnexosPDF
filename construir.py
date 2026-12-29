"""Cria e testa os ficheiros a anexar à release Windows x64."""

import hashlib
import platform
import subprocess
import sys
import zipfile
from importlib.metadata import distribution
from pathlib import Path

from anexos import APP_VERSION, EXAMPLE, ICON_FILENAME, ROOT


def build():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("A distribuição destina-se a Windows x64.")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    notices = dist / "Licencas.zip"
    with zipfile.ZipFile(notices, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in [
            ROOT / "LICENSE",
            ROOT / "requirements-exe.txt",
            ROOT / "requirements.txt",
            *sorted((ROOT / "licencas").iterdir()),
        ]:
            archive.write(path, path.relative_to(ROOT))
        archive.write(Path(sys.base_prefix) / "LICENSE.txt", "licencas/Python.txt")
        for package in ("Pillow", "PyInstaller"):
            info = distribution(package)
            for entry in info.files:
                if ".dist-info/licenses/" in str(entry).replace("\\", "/"):
                    archive.write(info.locate_file(entry), f"licencas/{package}/{entry.name}")
    exe = dist / "EditorAnexosPDF.exe"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--onefile",
            "--windowed",
            "--name",
            exe.stem,
            "--icon",
            ICON_FILENAME,
            "--add-data",
            f"{ICON_FILENAME}:.",
            "--add-data",
            f"{EXAMPLE.relative_to(ROOT)}:EXEMPLO",
            "--add-data",
            "dist/Licencas.zip:.",
            "--exclude-module",
            "tkinter",
            "editor_anexos_pdf.py",
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run([exe, "--autoteste"], cwd=dist, check=True, timeout=90)
    with (dist / "SHA256SUMS.txt").open("w", encoding="ascii", newline="\n") as checksums:
        for asset in (exe, notices):
            with asset.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            checksums.write(f"{digest}  {asset.name}\n")
    print(f"EditorAnexosPDF v{APP_VERSION} pronto em {dist}")


if __name__ == "__main__":
    build()
