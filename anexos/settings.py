"""Preferências compatíveis com o INI da versão 2.7."""

import configparser
import os
import re
import sys
import uuid
from pathlib import Path

from . import APP_VERSION

SETTINGS_DIRECTORY_NAME = "EditorAnexosPDF"
SETTINGS_FILENAME = "EditorAnexosPDF.ini"
SETTINGS_SAVE_DELAY_MS = 450
DEFAULT_MAIN_GEOMETRY = "1180x840"
DEFAULT_EMBEDDED_GEOMETRY = "1040x780"


def _default_settings_path() -> Path:
    """Devolve uma localização gravável e estável para o ficheiro INI."""

    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        base_directory = Path(root) if root else Path.home() / "AppData" / "Roaming"
    elif sys.platform == "darwin":
        base_directory = Path.home() / "Library" / "Application Support"
    else:
        xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
        base_directory = Path(xdg_config_home) if xdg_config_home else Path.home() / ".config"
    return base_directory / SETTINGS_DIRECTORY_NAME / SETTINGS_FILENAME


class SettingsManager:
    """Lê e grava as preferências da aplicação num ficheiro INI UTF-8."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else _default_settings_path()
        self.config = configparser.ConfigParser(interpolation=None)
        self.last_error: str | None = None
        self.load()

    def load(self) -> None:
        self.config.clear()
        self.last_error = None
        if not self.path.is_file():
            return
        try:
            with self.path.open("r", encoding="utf-8") as settings_file:
                self.config.read_file(settings_file)
        except (OSError, configparser.Error, UnicodeError) as exc:
            # Um INI corrompido nunca deve impedir o arranque. A próxima
            # gravação substitui-o por uma configuração válida.
            self.config.clear()
            self.last_error = str(exc)

    def get_text(self, section: str, option: str, default: str) -> str:
        try:
            return self.config.get(section, option, fallback=default)
        except (configparser.Error, ValueError):
            return default

    def get_bool(self, section: str, option: str, default: bool) -> bool:
        try:
            return self.config.getboolean(section, option, fallback=default)
        except (configparser.Error, ValueError):
            return default

    def get_choice(
        self,
        section: str,
        option: str,
        default: str,
        choices: tuple[str, ...],
    ) -> str:
        value = self.get_text(section, option, default).strip()
        return value if value in choices else default

    def get_int_choice(
        self,
        section: str,
        option: str,
        default: int,
        choices: tuple[int, ...],
    ) -> int:
        try:
            value = self.config.getint(section, option, fallback=default)
        except (configparser.Error, ValueError):
            return default
        return value if value in choices else default

    def set_value(self, section: str, option: str, value: object) -> None:
        if not self.config.has_section(section):
            self.config.add_section(section)
        if isinstance(value, bool):
            serialized = "yes" if value else "no"
        else:
            serialized = str(value)
        self.config.set(section, option, serialized)

    def save(self) -> bool:
        """Grava atomicamente o INI para reduzir o risco de corrupção."""

        temporary_path = self.path.with_name(f".{self.path.name}.{uuid.uuid4().hex}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.set_value("application", "version", APP_VERSION)
            with temporary_path.open("w", encoding="utf-8", newline="\n") as file:
                self.config.write(file)
            os.replace(temporary_path, self.path)
            self.last_error = None
            return True
        except OSError as exc:
            self.last_error = str(exc)
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
            return False


_WINDOW_GEOMETRY_PATTERN = re.compile(
    r"^(?P<width>\d{1,5})x(?P<height>\d{1,5})(?:(?P<x>[+-]\d{1,5})(?P<y>[+-]\d{1,5}))?$"
)


def _validated_geometry(value: str, default: str) -> str:
    """Valida uma geometria e rejeita dimensões manifestamente inválidas."""

    match = _WINDOW_GEOMETRY_PATTERN.fullmatch(value.strip())
    if match is None:
        return default
    width = int(match.group("width"))
    height = int(match.group("height"))
    if width < 400 or height < 300 or width > 10000 or height > 10000:
        return default
    return value.strip()
