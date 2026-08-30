#!/usr/bin/env python3
"""Editor e visualizador local de PDFs incorporados.

Funcionamento principal:
- abre um PDF principal e mostra uma página de cada vez;
- um duplo clique sobre um ícone, snapshot ou descrição associada abre o
  PDF incorporado dentro da própria aplicação;
- um duplo clique fora de um anexo pede a escolha de outro PDF e cria uma
  anotação FileAttachment na posição escolhida;
- permite representar o anexo por um ícone normalizado ou por um snapshot da
  primeira página do PDF incorporado;
- permite apresentar uma descrição opcional numa etiqueta visível e clicável;
- permite selecionar, arrastar e redimensionar proporcionalmente o ícone ou
  snapshot, movendo em conjunto a eventual descrição visível;
- guarda num ficheiro INI as opções de inserção e o estado das janelas para
  as restaurar na sessão seguinte;
- permite guardar uma nova cópia do PDF principal e extrair uma cópia dos
  PDFs incorporados.

Dependências:
    python -m pip install PyMuPDF Pillow
"""

from __future__ import annotations

import base64
import configparser
import os
import re
import sys
import uuid
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

try:
    import pymupdf
except ImportError as exc:  # pragma: no cover - apenas para arranque sem dependência
    raise SystemExit(
        "Falta o PyMuPDF. Instale com: python -m pip install PyMuPDF Pillow"
    ) from exc

try:
    from PIL import Image, ImageTk
except ImportError as exc:  # pragma: no cover - apenas para arranque sem dependência
    raise SystemExit(
        "Falta o Pillow. Instale com: python -m pip install PyMuPDF Pillow"
    ) from exc


APP_NAME = "Editor e visualizador de anexos PDF"
APP_VERSION = "2.7"
ICON_FILENAME = "editor_visualizador_anexos_pdf.ico"
SETTINGS_DIRECTORY_NAME = "EditorAnexosPDF"
SETTINGS_FILENAME = "EditorAnexosPDF.ini"
SETTINGS_SAVE_DELAY_MS = 450
DEFAULT_MAIN_GEOMETRY = "1180x840"
DEFAULT_EMBEDDED_GEOMETRY = "1040x780"
SNAPSHOT_OPTION = "Sem ícone (snapshot)"
SUPPORTED_ICONS = ("Paperclip", "PushPin", "Tag", "Graph")
ICON_OPTIONS = SUPPORTED_ICONS + (SNAPSHOT_OPTION,)
SUPPORTED_ICON_SIZES = (24, 32, 36, 40, 48, 56, 64)
SUPPORTED_SNAPSHOT_SIZES = (126, 256, 384, 512)
DEFAULT_ICON_SIZE = 36
DEFAULT_SNAPSHOT_SIZE = 256
SNAPSHOT_POINTS_PER_PIXEL = 0.75
SNAPSHOT_BORDER_WIDTH = 0.8
SNAPSHOT_BORDER_COLOR = (0.45, 0.49, 0.55)
MIN_ZOOM = 0.25
MAX_ZOOM = 5.0
ZOOM_STEP = 1.20
ANNOTATION_HIT_MARGIN = 3.5
ATTACHMENT_SUBJECT_PREFIX = "EditorAnexosPDF:Attachment:"
LABEL_SUBJECT_PREFIX = "EditorAnexosPDF:Label:"
LABEL_FONT_NAME = "HeBo"
LABEL_FONT_FALLBACK = "Helv"
LABEL_MIN_FONT_SIZE = 10.5
LABEL_MAX_FONT_SIZE = 16.0
LABEL_GAP = 7.0
LABEL_PADDING_X = 9.0
LABEL_PADDING_Y = 4.5
LABEL_MIN_WIDTH = 64.0
LABEL_MAX_WIDTH = 250.0
LABEL_TEXT_COLOR = (0.07, 0.13, 0.23)
LABEL_FILL_COLOR = (0.94, 0.97, 1.0)
LABEL_OPACITY = 0.96
INITIAL_FIT_RETRY_MS = 50
INITIAL_FIT_MAX_ATTEMPTS = 20
INITIAL_FIT_MIN_CANVAS_WIDTH = 350
INITIAL_FIT_MIN_CANVAS_HEIGHT = 250
RESIZE_FIT_DELAY_MS = 160
FILE_ATTACHMENT_TYPE = getattr(pymupdf, "PDF_ANNOT_FILE_ATTACHMENT", 17)
SELECTION_OUTLINE_COLOR = "#0a73d9"
SELECTION_GROUP_COLOR = "#0755a1"
SELECTION_HANDLE_FILL = "#ffffff"
SELECTION_HANDLE_OUTLINE = "#0755a1"
SELECTION_HANDLE_SIZE_PX = 10
SELECTION_LINE_WIDTH_PX = 2
DRAG_START_THRESHOLD_PX = 3
MIN_ATTACHMENT_SIDE_POINTS = 16.0


def _default_settings_path() -> Path:
    """Devolve uma localização gravável e estável para o ficheiro INI."""

    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        base_directory = (
            Path(root)
            if root
            else Path.home() / "AppData" / "Roaming"
        )
    elif sys.platform == "darwin":
        base_directory = Path.home() / "Library" / "Application Support"
    else:
        xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
        base_directory = (
            Path(xdg_config_home)
            if xdg_config_home
            else Path.home() / ".config"
        )
    return base_directory / SETTINGS_DIRECTORY_NAME / SETTINGS_FILENAME


class SettingsManager:
    """Lê e grava as preferências da aplicação num ficheiro INI UTF-8."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path is not None else _default_settings_path()
        self.config = configparser.ConfigParser(interpolation=None)
        self.last_error: Optional[str] = None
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

        temporary_path = self.path.with_name(
            f".{self.path.name}.{uuid.uuid4().hex}.tmp"
        )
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
    r"^(?P<width>\d+)x(?P<height>\d+)(?:(?P<x>[+-]\d+)(?P<y>[+-]\d+))?$"
)


def _validated_geometry(value: str, default: str) -> str:
    """Valida uma geometria Tk e rejeita dimensões manifestamente inválidas."""

    match = _WINDOW_GEOMETRY_PATTERN.fullmatch(value.strip())
    if match is None:
        return default
    width = int(match.group("width"))
    height = int(match.group("height"))
    if width < 400 or height < 300 or width > 10000 or height > 10000:
        return default
    return value.strip()


def _tk_boolean(value: object) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _window_is_fullscreen(window: tk.Misc) -> bool:
    try:
        return _tk_boolean(window.attributes("-fullscreen"))
    except (tk.TclError, AttributeError):
        return False


def _normal_window_state(window: tk.Misc) -> str:
    try:
        state = str(window.state())
    except (tk.TclError, AttributeError):
        state = "normal"
    if state == "zoomed":
        return "zoomed"
    try:
        if _tk_boolean(window.attributes("-zoomed")):
            return "zoomed"
    except (tk.TclError, AttributeError):
        pass
    return "normal"


def _maximize_window(window: tk.Misc) -> None:
    """Maximiza usando a variante suportada pelo gestor de janelas."""

    try:
        window.state("zoomed")
        return
    except (tk.TclError, AttributeError):
        pass
    try:
        window.attributes("-zoomed", True)
    except (tk.TclError, AttributeError):
        pass


def _restore_window_geometry(window: tk.Misc, geometry: str) -> None:
    try:
        window.geometry(geometry)
    except (tk.TclError, AttributeError):
        pass


def _restore_window_placement(
    window: tk.Misc,
    settings: SettingsManager,
    section: str,
    default_geometry: str,
) -> None:
    """Restaura posição, tamanho, maximização e modo de ecrã inteiro."""

    geometry = _validated_geometry(
        settings.get_text(section, "geometry", default_geometry),
        default_geometry,
    )
    state = settings.get_choice(
        section,
        "state",
        "normal",
        ("normal", "zoomed"),
    )
    fullscreen = settings.get_bool(section, "fullscreen", False)

    window.geometry(geometry)
    setattr(window, "_last_normal_geometry", geometry)
    setattr(window, "_state_before_fullscreen", state)

    def apply_state() -> None:
        if not window.winfo_exists():
            return
        if fullscreen:
            try:
                window.attributes("-fullscreen", True)
            except (tk.TclError, AttributeError):
                pass
        elif state == "zoomed":
            _maximize_window(window)

    window.after_idle(apply_state)


def _capture_window_placement(
    window: tk.Misc,
    settings: SettingsManager,
    section: str,
    default_geometry: str,
) -> None:
    """Copia o estado atual da janela para o gestor de preferências."""

    try:
        window.update_idletasks()
    except tk.TclError:
        return

    fullscreen = _window_is_fullscreen(window)
    current_state = _normal_window_state(window)
    if fullscreen:
        current_state = getattr(window, "_state_before_fullscreen", current_state)

    if not fullscreen and current_state == "normal":
        try:
            geometry = _validated_geometry(window.geometry(), default_geometry)
            setattr(window, "_last_normal_geometry", geometry)
        except tk.TclError:
            geometry = getattr(window, "_last_normal_geometry", default_geometry)
    else:
        geometry = getattr(window, "_last_normal_geometry", default_geometry)
        geometry = _validated_geometry(geometry, default_geometry)

    settings.set_value(section, "geometry", geometry)
    settings.set_value(section, "state", current_state)
    settings.set_value(section, "fullscreen", fullscreen)


def _track_normal_window_geometry(window: tk.Misc, event: tk.Event) -> None:
    """Mantém a última geometria normal, mesmo quando a janela é maximizada."""

    if event.widget is not window or _window_is_fullscreen(window):
        return
    if _normal_window_state(window) != "normal":
        return
    try:
        geometry = window.geometry()
    except tk.TclError:
        return
    default_geometry = getattr(window, "_last_normal_geometry", geometry)
    setattr(
        window,
        "_last_normal_geometry",
        _validated_geometry(geometry, default_geometry),
    )


def _toggle_window_fullscreen(window: tk.Misc) -> None:
    """Alterna o verdadeiro ecrã inteiro, preservando o estado anterior."""

    currently_fullscreen = _window_is_fullscreen(window)
    if currently_fullscreen:
        try:
            window.attributes("-fullscreen", False)
        except (tk.TclError, AttributeError):
            return
        previous_state = getattr(window, "_state_before_fullscreen", "normal")
        if previous_state == "zoomed":
            window.after_idle(lambda: _maximize_window(window))
        else:
            geometry = getattr(window, "_last_normal_geometry", None)
            if geometry:
                window.after_idle(
                    lambda saved_geometry=geometry: _restore_window_geometry(
                        window, saved_geometry
                    )
                )
        return

    state = _normal_window_state(window)
    setattr(window, "_state_before_fullscreen", state)
    if state == "normal":
        try:
            setattr(window, "_last_normal_geometry", window.geometry())
        except tk.TclError:
            pass
    try:
        window.attributes("-fullscreen", True)
    except (tk.TclError, AttributeError):
        pass


def _resource_path(filename: str) -> Path:
    """Resolve recursos junto ao script ou dentro de um executável PyInstaller."""

    bundle_directory = getattr(sys, "_MEIPASS", None)
    if bundle_directory:
        return Path(bundle_directory) / filename
    return Path(__file__).resolve().parent / filename


def _apply_window_icon(window: tk.Misc) -> None:
    """Aplica o ícone da aplicação sem impedir o arranque se estiver ausente."""

    icon_path = _resource_path(ICON_FILENAME)
    if not icon_path.is_file():
        return

    # O ICO contém várias resoluções. Entregá-las todas ao Tk permite ao
    # gestor de janelas escolher a mais adequada para cada contexto.
    try:
        icon_photos: list[ImageTk.PhotoImage] = []
        with Image.open(icon_path) as source_image:
            if hasattr(source_image, "ico"):
                sizes = sorted(
                    source_image.ico.sizes(),
                    key=lambda size: size[0] * size[1],
                    reverse=True,
                )
                icon_images = [source_image.ico.getimage(size) for size in sizes]
            else:
                icon_images = [source_image.copy()]

            for icon_image in icon_images:
                icon_photos.append(
                    ImageTk.PhotoImage(icon_image.convert("RGBA"), master=window)
                )

        if icon_photos:
            window.iconphoto(True, *icon_photos)
            # As referências devem permanecer vivas enquanto a janela existir.
            setattr(window, "_application_icon_photos", tuple(icon_photos))
            return
    except (OSError, tk.TclError, AttributeError):
        pass

    # Recurso de compatibilidade específico do Windows, caso iconphoto falhe.
    try:
        window.iconbitmap(default=str(icon_path))
    except (tk.TclError, AttributeError):
        pass


@dataclass(frozen=True)
class AddedAttachment:
    page_number: int
    annotation_xref: int
    label_annotation_xref: Optional[int]
    filename: str


@dataclass(frozen=True)
class AttachmentRegion:
    """Dados estáveis de uma anotação usados para deteção do clique."""

    annotation_xref: int
    icon_rect: tuple[float, float, float, float]
    hit_rect: tuple[float, float, float, float]
    filename: str
    description: str
    label_annotation_xref: Optional[int]
    label_rect: Optional[tuple[float, float, float, float]]


@dataclass(frozen=True)
class AttachmentPayload:
    """Conteúdo extraído de uma anotação FileAttachment."""

    data: bytes
    filename: str
    description: str


@dataclass(frozen=True)
class AttachmentLayout:
    """Geometria visual calculada na orientação apresentada ao utilizador."""

    icon_rect: tuple[float, float, float, float]
    label_rect: Optional[tuple[float, float, float, float]]
    label_text: str
    label_font_size: float


@dataclass
class AttachmentDragState:
    """Estado temporário de uma operação de arrastar ou redimensionar."""

    mode: str
    resize_handle: Optional[str]
    page_number: int
    annotation_xref: int
    label_annotation_xref: Optional[int]
    start_display_x: float
    start_display_y: float
    start_canvas_x: float
    start_canvas_y: float
    start_icon_rect: tuple[float, float, float, float]
    start_label_rect: Optional[tuple[float, float, float, float]]
    preview_icon_rect: tuple[float, float, float, float]
    preview_label_rect: Optional[tuple[float, float, float, float]]
    moved: bool = False


def _annotation_subject(annotation: pymupdf.Annot) -> str:
    """Obtém o assunto de uma anotação sem propagar erros do PDF."""

    try:
        info = annotation.info or {}
    except Exception:
        return ""
    return str(info.get("subject") or "")


def _subject_token(subject: str, prefix: str) -> Optional[str]:
    """Extrai o identificador interno usado para ligar ícone e etiqueta."""

    if not subject.startswith(prefix):
        return None
    token = subject[len(prefix) :].strip()
    return token or None


def _rect_tuple(rect: pymupdf.Rect) -> tuple[float, float, float, float]:
    normalized = pymupdf.Rect(rect)
    normalized.normalize()
    return (normalized.x0, normalized.y0, normalized.x1, normalized.y1)


def _union_rect(first: pymupdf.Rect, second: pymupdf.Rect) -> pymupdf.Rect:
    return pymupdf.Rect(
        min(first.x0, second.x0),
        min(first.y0, second.y0),
        max(first.x1, second.x1),
        max(first.y1, second.y1),
    )


def _shift_rect(rect: pymupdf.Rect, dx: float, dy: float) -> pymupdf.Rect:
    source = pymupdf.Rect(rect)
    return pymupdf.Rect(
        source.x0 + dx,
        source.y0 + dy,
        source.x1 + dx,
        source.y1 + dy,
    )


def _display_rect_from_pdf_rect(
    page: pymupdf.Page,
    pdf_rect: pymupdf.Rect,
) -> pymupdf.Rect:
    """Converte um retângulo de anotação para a orientação apresentada."""

    display_rect = pymupdf.Rect(pdf_rect) * page.rotation_matrix
    display_rect.normalize()
    return display_rect


def _pdf_rect_from_display_rect(
    page: pymupdf.Page,
    display_rect: pymupdf.Rect,
) -> pymupdf.Rect:
    """Converte um retângulo visível para coordenadas da página não rodada."""

    pdf_rect = pymupdf.Rect(display_rect) * page.derotation_matrix
    pdf_rect.normalize()
    return pdf_rect


def _clamp_group_translation(
    page_rect: pymupdf.Rect,
    icon_rect: pymupdf.Rect,
    label_rect: Optional[pymupdf.Rect],
    dx: float,
    dy: float,
) -> tuple[float, float]:
    """Limita uma deslocação para manter o conjunto dentro da página."""

    bounds = pymupdf.Rect(icon_rect)
    if label_rect is not None:
        bounds = _union_rect(bounds, pymupdf.Rect(label_rect))

    minimum_dx = page_rect.x0 - bounds.x0
    maximum_dx = page_rect.x1 - bounds.x1
    minimum_dy = page_rect.y0 - bounds.y0
    maximum_dy = page_rect.y1 - bounds.y1

    if minimum_dx > maximum_dx:
        safe_dx = 0.0
    else:
        safe_dx = min(max(dx, minimum_dx), maximum_dx)

    if minimum_dy > maximum_dy:
        safe_dy = 0.0
    else:
        safe_dy = min(max(dy, minimum_dy), maximum_dy)

    return safe_dx, safe_dy


def _label_side(
    icon_rect: pymupdf.Rect,
    label_rect: pymupdf.Rect,
) -> str:
    """Determina o lado visual atual de uma etiqueta."""

    icon = pymupdf.Rect(icon_rect)
    label = pymupdf.Rect(label_rect)
    tolerance = 1.0
    if label.x0 >= icon.x1 - tolerance:
        return "right"
    if label.x1 <= icon.x0 + tolerance:
        return "left"
    if label.y0 >= icon.y1 - tolerance:
        return "below"
    if label.y1 <= icon.y0 + tolerance:
        return "above"

    horizontal_distance = abs(
        ((label.x0 + label.x1) / 2) - ((icon.x0 + icon.x1) / 2)
    )
    vertical_distance = abs(
        ((label.y0 + label.y1) / 2) - ((icon.y0 + icon.y1) / 2)
    )
    if horizontal_distance >= vertical_distance:
        return "right" if label.x0 >= icon.x0 else "left"
    return "below" if label.y0 >= icon.y0 else "above"


def _position_label_near_icon(
    page_rect: pymupdf.Rect,
    icon_rect: pymupdf.Rect,
    original_label_rect: pymupdf.Rect,
    preferred_side: Optional[str] = None,
) -> pymupdf.Rect:
    """Reposiciona a etiqueta junto ao objeto sem alterar o seu tamanho."""

    page_bounds = pymupdf.Rect(page_rect)
    icon = pymupdf.Rect(icon_rect)
    label = pymupdf.Rect(original_label_rect)
    label_width = max(label.width, 1.0)
    label_height = max(label.height, 1.0)
    side = preferred_side or _label_side(icon, label)

    available_space = {
        "right": page_bounds.x1 - icon.x1 - LABEL_GAP,
        "left": icon.x0 - page_bounds.x0 - LABEL_GAP,
        "below": page_bounds.y1 - icon.y1 - LABEL_GAP,
        "above": icon.y0 - page_bounds.y0 - LABEL_GAP,
    }
    required_space = {
        "right": label_width,
        "left": label_width,
        "below": label_height,
        "above": label_height,
    }

    order = [side]
    for candidate in sorted(
        ("right", "left", "below", "above"),
        key=lambda item: available_space[item] - required_space[item],
        reverse=True,
    ):
        if candidate not in order:
            order.append(candidate)

    selected_side = order[0]
    for candidate in order:
        if available_space[candidate] >= required_space[candidate]:
            selected_side = candidate
            break

    if selected_side == "right":
        x0 = icon.x1 + LABEL_GAP
        y0 = icon.y0 + (icon.height - label_height) / 2
    elif selected_side == "left":
        x0 = icon.x0 - LABEL_GAP - label_width
        y0 = icon.y0 + (icon.height - label_height) / 2
    elif selected_side == "below":
        x0 = icon.x0 + (icon.width - label_width) / 2
        y0 = icon.y1 + LABEL_GAP
    else:
        x0 = icon.x0 + (icon.width - label_width) / 2
        y0 = icon.y0 - LABEL_GAP - label_height

    x0 = min(
        max(page_bounds.x0, x0),
        max(page_bounds.x0, page_bounds.x1 - label_width),
    )
    y0 = min(
        max(page_bounds.y0, y0),
        max(page_bounds.y0, page_bounds.y1 - label_height),
    )
    return pymupdf.Rect(x0, y0, x0 + label_width, y0 + label_height)


def _resize_rect_from_corner(
    start_rect: pymupdf.Rect,
    handle: str,
    pointer_x: float,
    pointer_y: float,
    page_rect: pymupdf.Rect,
    minimum_side: float = MIN_ATTACHMENT_SIDE_POINTS,
) -> pymupdf.Rect:
    """Redimensiona proporcionalmente a partir de um dos quatro cantos."""

    source = pymupdf.Rect(start_rect)
    source.normalize()
    bounds = pymupdf.Rect(page_rect)
    bounds.normalize()
    if source.is_empty or source.width <= 0 or source.height <= 0:
        return source

    handle_map = {
        "nw": (source.x1, source.y1, -1.0, -1.0),
        "ne": (source.x0, source.y1, 1.0, -1.0),
        "se": (source.x0, source.y0, 1.0, 1.0),
        "sw": (source.x1, source.y0, -1.0, 1.0),
    }
    if handle not in handle_map:
        return source

    fixed_x, fixed_y, direction_x, direction_y = handle_map[handle]
    requested_width = max(0.0, (pointer_x - fixed_x) * direction_x)
    requested_height = max(0.0, (pointer_y - fixed_y) * direction_y)
    scale_x = requested_width / source.width
    scale_y = requested_height / source.height
    requested_scale = max(scale_x, scale_y)

    minimum_scale = max(
        minimum_side / source.width,
        minimum_side / source.height,
    )
    available_width = (
        bounds.x1 - fixed_x if direction_x > 0 else fixed_x - bounds.x0
    )
    available_height = (
        bounds.y1 - fixed_y if direction_y > 0 else fixed_y - bounds.y0
    )
    maximum_scale = min(
        max(0.0, available_width) / source.width,
        max(0.0, available_height) / source.height,
    )
    if maximum_scale <= 0:
        return source

    if maximum_scale < minimum_scale:
        scale = maximum_scale
    else:
        scale = min(max(requested_scale, minimum_scale), maximum_scale)

    new_width = source.width * scale
    new_height = source.height * scale
    if direction_x > 0:
        x0, x1 = fixed_x, fixed_x + new_width
    else:
        x0, x1 = fixed_x - new_width, fixed_x
    if direction_y > 0:
        y0, y1 = fixed_y, fixed_y + new_height
    else:
        y0, y1 = fixed_y - new_height, fixed_y

    result = pymupdf.Rect(x0, y0, x1, y1)
    result.normalize()
    return result


def _pdf_number_list(value: str) -> list[float]:
    return [
        float(item)
        for item in re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", value)
    ]


def _set_attachment_description(
    document: pymupdf.Document,
    annotation: pymupdf.Annot,
    description: str,
) -> None:
    """Guarda a descrição exatamente como foi indicada, incluindo vazio."""

    pdf_text = pymupdf.get_pdf_str(description.strip())
    document.xref_set_key(annotation.xref, "FS/Desc", pdf_text)
    document.xref_set_key(annotation.xref, "Contents", pdf_text)


def _create_pdf_snapshot(
    parent: tk.Misc,
    pdf_data: bytes,
    filename: str,
    target_width_pixels: int,
) -> Optional[Image.Image]:
    """Renderiza a primeira página do PDF incorporado para uma imagem RGB."""

    document: Optional[pymupdf.Document] = None
    try:
        document = pymupdf.open(stream=pdf_data, filetype="pdf")
        if not document.is_pdf or len(document) == 0:
            raise ValueError("O PDF escolhido não contém páginas válidas.")

        while document.needs_pass:
            password = simpledialog.askstring(
                "PDF protegido",
                f"Introduza a palavra-passe de {filename} para criar o snapshot:",
                parent=parent,
                show="*",
            )
            if password is None:
                return None
            if document.authenticate(password):
                break
            messagebox.showerror(
                "Palavra-passe incorreta",
                "A palavra-passe indicada não permite abrir o PDF.",
                parent=parent,
            )

        page = document.load_page(0)
        page_width = max(float(page.rect.width), 1.0)
        requested_width = max(32, int(target_width_pixels))
        scale = requested_width / page_width
        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale),
            colorspace=pymupdf.csRGB,
            alpha=False,
            annots=True,
        )
        return Image.frombytes(
            "RGB",
            (pixmap.width, pixmap.height),
            pixmap.samples,
        )
    finally:
        if document is not None:
            document.close()


def _set_file_attachment_snapshot_appearance(
    document: pymupdf.Document,
    page: pymupdf.Page,
    annotation: pymupdf.Annot,
    target_rect: pymupdf.Rect,
    snapshot: Image.Image,
) -> None:
    """Substitui o ícone da anotação por um snapshot clicável do PDF.

    O snapshot é guardado no appearance stream da própria anotação
    FileAttachment. Assim, a imagem e o ficheiro incorporado constituem um
    único elemento e são removidos em conjunto pela função Anular último.
    """

    target = pymupdf.Rect(target_rect)
    target.normalize()
    if target.is_empty or target.width <= 0 or target.height <= 0:
        raise ValueError("O tamanho escolhido para o snapshot não é válido.")

    image = snapshot.convert("RGB")
    page_rotation = int(page.rotation or 0) % 360
    if page_rotation:
        # A página será rodada pelo visualizador. A rotação inversa visual é
        # obtida rodando a imagem no sentido anti-horário antes de a incorporar.
        image = image.rotate(page_rotation, expand=True)

    compressed = zlib.compress(image.tobytes(), level=9)
    encoded = base64.a85encode(compressed, adobe=False, wrapcol=0) + b"~>"

    border_inset = SNAPSHOT_BORDER_WIDTH / 2
    border_width = max(0.0, target.width - SNAPSHOT_BORDER_WIDTH)
    border_height = max(0.0, target.height - SNAPSHOT_BORDER_WIDTH)
    red, green, blue = SNAPSHOT_BORDER_COLOR
    appearance_stream = (
        b"q\n"
        + (
            f"{target.width:.8f} 0 0 {target.height:.8f} 0 0 cm\n"
        ).encode("ascii")
        + b"BI\n"
        + f"/W {image.width}\n/H {image.height}\n".encode("ascii")
        + b"/CS /RGB\n/BPC 8\n/F [/A85 /Fl]\nID\n"
        + encoded
        + b"\nEI\nQ\n"
        + (
            f"{red:.4f} {green:.4f} {blue:.4f} RG\n"
            f"{SNAPSHOT_BORDER_WIDTH:.4f} w\n"
            f"{border_inset:.4f} {border_inset:.4f} "
            f"{border_width:.4f} {border_height:.4f} re S\n"
        ).encode("ascii")
    )

    ap_type, ap_reference = document.xref_get_key(annotation.xref, "AP/N")
    if ap_type != "xref":
        raise ValueError("A anotação não contém uma aparência normal válida.")
    ap_xref = int(ap_reference.split()[0])

    pdf_rect = target * ~page.transformation_matrix
    pdf_rect.normalize()
    document.xref_set_key(
        annotation.xref,
        "Rect",
        (
            f"[{pdf_rect.x0:.8f} {pdf_rect.y0:.8f} "
            f"{pdf_rect.x1:.8f} {pdf_rect.y1:.8f}]"
        ),
    )
    # /Name é opcional. Retirá-lo impede que alguns leitores substituam a
    # aparência personalizada por um ícone normalizado.
    document.xref_set_key(annotation.xref, "Name", "null")
    document.xref_set_key(
        ap_xref,
        "BBox",
        f"[0 0 {target.width:.8f} {target.height:.8f}]",
    )
    document.xref_set_key(ap_xref, "Matrix", "[1 0 0 1 0 0]")
    document.xref_set_key(ap_xref, "Resources", "<<>>")
    document.update_stream(ap_xref, appearance_stream)


def _scale_file_attachment_appearance(
    document: pymupdf.Document,
    page: pymupdf.Page,
    annotation: pymupdf.Annot,
    target_rect: pymupdf.Rect,
) -> None:
    """Redimensiona o desenho e a área clicável do ícone FileAttachment.

    Alterar apenas ``Annot.rect`` não aumenta o desenho normalizado do ícone.
    Por isso, esta função escala o appearance stream e atualiza diretamente o
    retângulo PDF da anotação.
    """

    target = pymupdf.Rect(target_rect)
    target.normalize()
    if target.is_empty or target.width <= 0 or target.height <= 0:
        raise ValueError("O tamanho escolhido para o ícone não é válido.")

    ap_type, ap_reference = document.xref_get_key(annotation.xref, "AP/N")
    if ap_type != "xref":
        raise ValueError("A anotação não contém uma aparência normal válida.")
    ap_xref = int(ap_reference.split()[0])

    bbox_type, bbox_value = document.xref_get_key(ap_xref, "BBox")
    bbox_values = _pdf_number_list(bbox_value) if bbox_type == "array" else []
    if len(bbox_values) < 4:
        raise ValueError("Não foi possível interpretar a aparência do ícone.")

    bbox = pymupdf.Rect(*bbox_values[:4])
    bbox.normalize()
    if bbox.is_empty or bbox.width <= 0 or bbox.height <= 0:
        raise ValueError("A aparência original do ícone tem dimensões inválidas.")

    original_stream = document.xref_stream(ap_xref)
    if not original_stream:
        raise ValueError("A aparência original do ícone está vazia.")

    scale_x = target.width / bbox.width
    scale_y = target.height / bbox.height
    translate_x = -bbox.x0 * scale_x
    translate_y = -bbox.y0 * scale_y
    scaled_stream = (
        (
            "q\n"
            f"{scale_x:.8f} 0 0 {scale_y:.8f} "
            f"{translate_x:.8f} {translate_y:.8f} cm\n"
        ).encode("ascii")
        + original_stream
        + b"\nQ\n"
    )

    pdf_rect = target * ~page.transformation_matrix
    pdf_rect.normalize()
    document.xref_set_key(
        annotation.xref,
        "Rect",
        (
            f"[{pdf_rect.x0:.8f} {pdf_rect.y0:.8f} "
            f"{pdf_rect.x1:.8f} {pdf_rect.y1:.8f}]"
        ),
    )
    document.xref_set_key(
        ap_xref,
        "BBox",
        f"[0 0 {target.width:.8f} {target.height:.8f}]",
    )
    document.xref_set_key(ap_xref, "Matrix", "[1 0 0 1 0 0]")
    document.update_stream(ap_xref, scaled_stream)


def _text_width(text: str, fontname: str, fontsize: float) -> float:
    try:
        return float(
            pymupdf.get_text_length(text, fontname=fontname, fontsize=fontsize)
        )
    except Exception:
        return max(0.0, len(text) * fontsize * 0.58)


def _split_word_to_width(
    word: str,
    max_width: float,
    fontname: str,
    fontsize: float,
) -> list[str]:
    if not word:
        return [""]
    pieces: list[str] = []
    current = ""
    for character in word:
        candidate = current + character
        if current and _text_width(candidate, fontname, fontsize) > max_width:
            pieces.append(current)
            current = character
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces or [word]


def _wrap_label_text(
    text: str,
    max_width: float,
    fontname: str,
    fontsize: float,
) -> list[str]:
    """Quebra a descrição sem omitir conteúdo."""

    source_lines = text.splitlines() or [text]
    output: list[str] = []

    for source_line in source_lines:
        words = source_line.split()
        if not words:
            output.append("")
            continue

        expanded_words: list[str] = []
        for word in words:
            if _text_width(word, fontname, fontsize) <= max_width:
                expanded_words.append(word)
            else:
                expanded_words.extend(
                    _split_word_to_width(word, max_width, fontname, fontsize)
                )

        current = ""
        for word in expanded_words:
            candidate = word if not current else f"{current} {word}"
            if current and _text_width(candidate, fontname, fontsize) > max_width:
                output.append(current)
                current = word
            else:
                current = candidate
        if current:
            output.append(current)

    return output or [text]


def _calculate_attachment_layout(
    page: pymupdf.Page,
    displayed_x: float,
    displayed_y: float,
    visual_width: float,
    visual_height: float,
    description: str,
    show_label: bool,
) -> AttachmentLayout:
    """Calcula o ícone ou snapshot e a etiqueta na orientação apresentada."""

    page_width = float(page.rect.width)
    page_height = float(page.rect.height)
    requested_width = max(float(visual_width), 16.0)
    requested_height = max(float(visual_height), 16.0)
    fit_scale = min(
        1.0,
        page_width / requested_width if requested_width else 1.0,
        page_height / requested_height if requested_height else 1.0,
    )
    safe_width = requested_width * fit_scale
    safe_height = requested_height * fit_scale

    visual_x = min(max(0.0, displayed_x), max(0.0, page_width - safe_width))
    visual_y = min(max(0.0, displayed_y), max(0.0, page_height - safe_height))
    visual_rect = pymupdf.Rect(
        visual_x,
        visual_y,
        visual_x + safe_width,
        visual_y + safe_height,
    )

    clean_description = description.strip()
    if not show_label or not clean_description:
        return AttachmentLayout(
            icon_rect=_rect_tuple(visual_rect),
            label_rect=None,
            label_text="",
            label_font_size=0.0,
        )

    font_reference = min(safe_width, safe_height, 64.0)
    font_size = min(
        LABEL_MAX_FONT_SIZE,
        max(LABEL_MIN_FONT_SIZE, font_reference * 0.38),
    )

    right_space = max(0.0, page_width - visual_rect.x1 - LABEL_GAP)
    left_space = max(0.0, visual_rect.x0 - LABEL_GAP)
    place_side: Optional[str] = None
    if max(right_space, left_space) >= LABEL_MIN_WIDTH:
        place_side = "right" if right_space >= left_space else "left"
        maximum_label_width = min(
            LABEL_MAX_WIDTH,
            right_space if place_side == "right" else left_space,
        )
    else:
        maximum_label_width = min(
            LABEL_MAX_WIDTH,
            max(LABEL_MIN_WIDTH, page_width - 8.0),
        )

    maximum_text_width = max(24.0, maximum_label_width - 2 * LABEL_PADDING_X)
    label_lines = _wrap_label_text(
        clean_description,
        maximum_text_width,
        LABEL_FONT_NAME,
        font_size,
    )
    wrapped_text = "\n".join(label_lines)
    widest_line = max(
        (_text_width(line, LABEL_FONT_NAME, font_size) for line in label_lines),
        default=LABEL_MIN_WIDTH,
    )
    label_width = min(
        maximum_label_width,
        max(LABEL_MIN_WIDTH, widest_line + 2 * LABEL_PADDING_X),
    )
    line_height = font_size * 1.24
    label_height = max(
        font_size * 1.65,
        len(label_lines) * line_height + 2 * LABEL_PADDING_Y,
    )
    label_height = min(label_height, page_height)

    if place_side == "right":
        label_x = visual_rect.x1 + LABEL_GAP
        label_y = visual_rect.y0 + (safe_height - label_height) / 2
    elif place_side == "left":
        label_x = visual_rect.x0 - LABEL_GAP - label_width
        label_y = visual_rect.y0 + (safe_height - label_height) / 2
    else:
        below_y = visual_rect.y1 + LABEL_GAP
        above_y = visual_rect.y0 - LABEL_GAP - label_height
        label_x = visual_rect.x0 + (safe_width - label_width) / 2
        if below_y + label_height <= page_height:
            label_y = below_y
        elif above_y >= 0:
            label_y = above_y
        else:
            label_y = min(max(0.0, below_y), max(0.0, page_height - label_height))

    label_x = min(max(0.0, label_x), max(0.0, page_width - label_width))
    label_y = min(max(0.0, label_y), max(0.0, page_height - label_height))
    label_rect = pymupdf.Rect(
        label_x,
        label_y,
        label_x + label_width,
        label_y + label_height,
    )

    return AttachmentLayout(
        icon_rect=_rect_tuple(visual_rect),
        label_rect=_rect_tuple(label_rect),
        label_text=wrapped_text,
        label_font_size=font_size,
    )

def _add_visible_label_annotation(
    page: pymupdf.Page,
    display_rect: pymupdf.Rect,
    text: str,
    fontsize: float,
    token: str,
) -> pymupdf.Annot:
    """Cria a etiqueta visível que acompanha o ícone de anexo."""

    pdf_rect = pymupdf.Rect(display_rect) * page.derotation_matrix
    pdf_rect.normalize()
    kwargs = dict(
        fontsize=fontsize,
        text_color=LABEL_TEXT_COLOR,
        fill_color=LABEL_FILL_COLOR,
        opacity=LABEL_OPACITY,
        align=getattr(pymupdf, "TEXT_ALIGN_CENTER", 1),
        rotate=int(page.rotation or 0),
    )
    try:
        label = page.add_freetext_annot(
            pdf_rect,
            text,
            fontname=LABEL_FONT_NAME,
            **kwargs,
        )
    except Exception:
        label = page.add_freetext_annot(
            pdf_rect,
            text,
            fontname=LABEL_FONT_FALLBACK,
            **kwargs,
        )
    label.set_info(
        title="Descrição do anexo PDF",
        subject=f"{LABEL_SUBJECT_PREFIX}{token}",
        content=text,
    )
    label.update()
    return label


def _safe_attachment_metadata(annotation: pymupdf.Annot) -> tuple[str, str]:
    """Obtém nome e descrição, preservando descrições verdadeiramente vazias."""

    try:
        file_info = annotation.file_info or {}
    except Exception:
        file_info = {}

    try:
        annotation_info = annotation.info or {}
    except Exception:
        annotation_info = {}

    filename = (
        file_info.get("ufilename")
        or file_info.get("filename")
        or annotation_info.get("title")
        or "anexo.pdf"
    )
    description = (
        file_info.get("desc")
        or file_info.get("description")
        or annotation_info.get("content")
        or ""
    )
    subject = str(annotation_info.get("subject") or "")
    if (
        not str(description).strip()
        and subject
        and not subject.startswith(ATTACHMENT_SUBJECT_PREFIX)
        and not subject.startswith(LABEL_SUBJECT_PREFIX)
    ):
        description = subject

    return str(filename), str(description).strip()


def _attachment_display_text(description: str, filename: str) -> str:
    """Texto de interface para um anexo sem forçar uma descrição no PDF."""

    return description.strip() or filename

def _collect_attachment_regions(page: pymupdf.Page) -> list[AttachmentRegion]:
    """Recolhe ícones e etiquetas associadas para deteção do clique."""

    regions: list[AttachmentRegion] = []
    label_data: dict[str, tuple[int, pymupdf.Rect]] = {}

    all_annotations = page.annots()
    if all_annotations is not None:
        for annotation in all_annotations:
            try:
                token = _subject_token(
                    _annotation_subject(annotation),
                    LABEL_SUBJECT_PREFIX,
                )
                if token:
                    label_data[token] = (
                        annotation.xref,
                        pymupdf.Rect(annotation.rect),
                    )
            except Exception:
                continue

    annotations = page.annots(types=[FILE_ATTACHMENT_TYPE])
    if annotations is None:
        return regions

    for annotation in annotations:
        try:
            icon_rect = pymupdf.Rect(annotation.rect)
            filename, description = _safe_attachment_metadata(annotation)
            token = _subject_token(
                _annotation_subject(annotation),
                ATTACHMENT_SUBJECT_PREFIX,
            )
            hit_rect = pymupdf.Rect(icon_rect)
            label_xref: Optional[int] = None
            label_rect: Optional[pymupdf.Rect] = None
            if token and token in label_data:
                label_xref, label_rect = label_data[token]
                hit_rect = _union_rect(hit_rect, label_rect)
            regions.append(
                AttachmentRegion(
                    annotation_xref=annotation.xref,
                    icon_rect=_rect_tuple(icon_rect),
                    hit_rect=_rect_tuple(hit_rect),
                    filename=filename,
                    description=description,
                    label_annotation_xref=label_xref,
                    label_rect=(
                        _rect_tuple(label_rect) if label_rect is not None else None
                    ),
                )
            )
        except Exception:
            # Uma anotação defeituosa não deve impedir a visualização da página.
            continue

    return regions


def _find_attachment_region(
    regions: list[AttachmentRegion],
    display_x: float,
    display_y: float,
    derotation_matrix: pymupdf.Matrix,
) -> Optional[AttachmentRegion]:
    """Encontra a anotação existente sob um ponto da página apresentada."""

    pdf_point = pymupdf.Point(display_x, display_y) * derotation_matrix
    matches: list[tuple[int, float, AttachmentRegion]] = []

    for region in regions:
        icon_rect = pymupdf.Rect(region.icon_rect)
        hit_rect = pymupdf.Rect(region.hit_rect)
        expanded = pymupdf.Rect(
            hit_rect.x0 - ANNOTATION_HIT_MARGIN,
            hit_rect.y0 - ANNOTATION_HIT_MARGIN,
            hit_rect.x1 + ANNOTATION_HIT_MARGIN,
            hit_rect.y1 + ANNOTATION_HIT_MARGIN,
        )
        if expanded.contains(pdf_point):
            priority = 0 if icon_rect.contains(pdf_point) else 1
            matches.append(
                (priority, max(hit_rect.width * hit_rect.height, 0.0), region)
            )

    if not matches:
        return None

    # Dá prioridade ao próprio ícone e, em caso de sobreposição, à menor área.
    matches.sort(key=lambda item: (item[0], item[1]))
    return matches[0][2]


def _extract_attachment(page: pymupdf.Page, annotation_xref: int) -> AttachmentPayload:
    """Extrai os bytes e os metadados de uma anotação FileAttachment."""

    annotation = page.load_annot(annotation_xref)
    if annotation is None:
        raise ValueError("A anotação deixou de existir.")
    if annotation.type[0] != FILE_ATTACHMENT_TYPE:
        raise ValueError("A anotação selecionada não contém um ficheiro incorporado.")

    filename, description = _safe_attachment_metadata(annotation)
    data = annotation.get_file()
    if not data:
        raise ValueError("O ficheiro incorporado está vazio.")

    return AttachmentPayload(bytes(data), filename, description)


def _open_pdf_document_from_bytes(
    parent: tk.Misc,
    data: bytes,
    filename: str,
) -> Optional[pymupdf.Document]:
    """Abre um PDF em memória e pede palavra-passe quando necessário."""

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        messagebox.showerror(
            "Não foi possível abrir o anexo",
            f"O ficheiro incorporado não é um PDF válido ou está danificado.\n\n{exc}",
            parent=parent,
        )
        return None

    if not document.is_pdf or len(document) == 0:
        document.close()
        messagebox.showerror(
            "PDF inválido",
            "O ficheiro incorporado não contém um PDF válido com páginas.",
            parent=parent,
        )
        return None

    while document.needs_pass:
        password = simpledialog.askstring(
            "PDF incorporado protegido",
            f"Introduza a palavra-passe de {filename}:",
            parent=parent,
            show="*",
        )
        if password is None:
            document.close()
            return None
        if document.authenticate(password):
            break
        messagebox.showerror(
            "Palavra-passe incorreta",
            "A palavra-passe indicada não permite abrir o PDF incorporado.",
            parent=parent,
        )

    return document


def _save_attachment_copy(
    parent: tk.Misc,
    payload: AttachmentPayload,
) -> bool:
    """Guarda uma cópia local de um ficheiro incorporado."""

    initial_name = Path(payload.filename).name or "anexo.pdf"
    selected = filedialog.asksaveasfilename(
        parent=parent,
        title="Guardar cópia do ficheiro incorporado",
        initialfile=initial_name,
        defaultextension=Path(initial_name).suffix or ".pdf",
        filetypes=(
            ("Ficheiros PDF", "*.pdf"),
            ("Todos os ficheiros", "*.*"),
        ),
    )
    if not selected:
        return False

    try:
        Path(selected).write_bytes(payload.data)
        messagebox.showinfo(
            "Cópia guardada",
            f"O ficheiro incorporado foi guardado em:\n\n{selected}",
            parent=parent,
        )
        return True
    except Exception as exc:
        messagebox.showerror(
            "Erro ao guardar",
            f"Não foi possível guardar a cópia do ficheiro incorporado.\n\n{exc}",
            parent=parent,
        )
        return False


def _open_attachment_payload(
    parent: tk.Misc,
    payload: AttachmentPayload,
    settings: Optional[SettingsManager] = None,
) -> None:
    """Abre um PDF incorporado no visualizador interno ou permite extraí-lo."""

    document = _open_pdf_document_from_bytes(parent, payload.data, payload.filename)
    if document is None:
        should_save = messagebox.askyesno(
            "Guardar o ficheiro incorporado?",
            "Não foi possível visualizá-lo como PDF. Pretende guardar uma cópia local?",
            parent=parent,
        )
        if should_save:
            _save_attachment_copy(parent, payload)
        return

    if settings is None:
        settings = getattr(parent, "settings", None)
    if settings is None:
        settings = SettingsManager()

    EmbeddedPdfViewer(
        master=parent,
        document=document,
        pdf_data=payload.data,
        filename=payload.filename,
        description=payload.description,
        settings=settings,
    )


class EmbeddedPdfViewer(tk.Toplevel):
    """Visualizador interno para um PDF extraído de uma anotação."""

    def __init__(
        self,
        master: tk.Misc,
        document: pymupdf.Document,
        pdf_data: bytes,
        filename: str,
        description: str,
        settings: SettingsManager,
    ) -> None:
        super().__init__(master)
        self.settings = settings
        self.doc = document
        self.pdf_data = bytes(pdf_data)
        self.filename = Path(filename).name or "anexo.pdf"
        self.description = description.strip()
        self.page_number = 0
        self.zoom = 1.15
        self.photo_image: Optional[ImageTk.PhotoImage] = None
        self.rendered_width = 0
        self.rendered_height = 0
        self.derotation_matrix = pymupdf.Matrix(1, 0, 0, 1, 0, 0)
        self.attachment_regions: list[AttachmentRegion] = []
        self._initial_fit_pending = True
        self._initial_fit_attempts = 0
        self._initial_fit_after_id: Optional[str] = None
        self._fit_width_on_resize = True
        self._resize_fit_after_id: Optional[str] = None
        self._settings_save_after_id: Optional[str] = None
        self._last_canvas_size: tuple[int, int] = (0, 0)

        self.page_text = tk.StringVar(value="")
        self.zoom_text = tk.StringVar(value="115%")
        self.status_text = tk.StringVar(
            value=(
                "PDF incorporado aberto. Duplo clique noutro ícone, snapshot ou "
                "descrição para abrir um anexo interno."
            )
        )

        self.title(f"PDF incorporado - {self.filename}")
        _apply_window_icon(self)
        self.minsize(700, 520)
        self.resizable(True, True)
        _restore_window_placement(
            self,
            self.settings,
            "embedded_viewer",
            DEFAULT_EMBEDDED_GEOMETRY,
        )

        # Esta janela é um visualizador de documentos, não uma caixa de diálogo.
        # Não a marcar como transient preserva os controlos normais da janela no
        # Windows, incluindo maximizar e redimensionar pelas margens.

        self._build_ui()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Configure>", self._on_window_configure, add="+")

        # Um Toplevel ainda pode ter um Canvas com apenas 1-200 px durante
        # after_idle, sobretudo no Windows. O ajuste inicial só é feito depois
        # de a janela ter sido realmente mapeada e dimensionada.
        self.bind("<Map>", self._on_initial_map, add="+")
        self._schedule_initial_fit()

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self, padding=(8, 7))
        toolbar.pack(side=tk.TOP, fill=tk.X)

        ttk.Button(
            toolbar,
            text="Guardar cópia...",
            command=self.save_copy,
        ).pack(side=tk.LEFT)

        ttk.Button(toolbar, text="Fechar", command=self._on_close).pack(
            side=tk.LEFT, padx=(6, 12)
        )

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(
            side=tk.LEFT, fill=tk.Y, padx=(0, 12)
        )

        self.previous_button = ttk.Button(
            toolbar, text="Página anterior", command=self.previous_page
        )
        self.previous_button.pack(side=tk.LEFT)

        self.next_button = ttk.Button(
            toolbar, text="Página seguinte", command=self.next_page
        )
        self.next_button.pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(toolbar, textvariable=self.page_text, width=18, anchor=tk.CENTER).pack(
            side=tk.LEFT, padx=(8, 12)
        )

        ttk.Button(toolbar, text="-", width=3, command=self.zoom_out).pack(side=tk.LEFT)
        ttk.Label(toolbar, textvariable=self.zoom_text, width=7, anchor=tk.CENTER).pack(
            side=tk.LEFT, padx=3
        )
        ttk.Button(toolbar, text="+", width=3, command=self.zoom_in).pack(side=tk.LEFT)
        ttk.Button(toolbar, text="Ajustar largura", command=self.fit_width).pack(
            side=tk.LEFT, padx=(6, 0)
        )

        information = ttk.Frame(self, padding=(8, 0, 8, 7))
        information.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(information, text="Ficheiro:").pack(side=tk.LEFT)
        ttk.Label(information, text=self.filename).pack(side=tk.LEFT, padx=(5, 16))
        ttk.Label(information, text="Descrição:").pack(side=tk.LEFT)
        ttk.Label(
            information,
            text=self.description or "(sem descrição)",
        ).pack(side=tk.LEFT, padx=(5, 0))

        viewer = ttk.Frame(self)
        viewer.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        viewer.rowconfigure(0, weight=1)
        viewer.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(viewer, background="#666666", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        vertical_scroll = ttk.Scrollbar(viewer, orient=tk.VERTICAL, command=self.canvas.yview)
        vertical_scroll.grid(row=0, column=1, sticky="ns")
        horizontal_scroll = ttk.Scrollbar(
            viewer, orient=tk.HORIZONTAL, command=self.canvas.xview
        )
        horizontal_scroll.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set,
        )

        self.canvas.bind("<Configure>", self._on_canvas_configure, add="+")
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Leave>", self._on_mouse_leave)
        self.canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas.bind("<Button-4>", self._on_mouse_wheel_linux)
        self.canvas.bind("<Button-5>", self._on_mouse_wheel_linux)

        ttk.Label(
            self,
            textvariable=self.status_text,
            padding=(8, 5),
            relief=tk.SUNKEN,
            anchor=tk.W,
        ).pack(side=tk.BOTTOM, fill=tk.X)

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-s>", lambda _event: self.save_copy())
        self.bind("<Prior>", lambda _event: self.previous_page())
        self.bind("<Next>", lambda _event: self.next_page())
        self.bind("<Control-plus>", lambda _event: self.zoom_in())
        self.bind("<Control-equal>", lambda _event: self.zoom_in())
        self.bind("<Control-minus>", lambda _event: self.zoom_out())
        self.bind("<Control-0>", lambda _event: self.fit_width())
        self.bind("<F11>", self._toggle_fullscreen)
        self.bind("<Escape>", self._on_escape)

    def _on_window_configure(self, event: tk.Event) -> None:
        _track_normal_window_geometry(self, event)
        if event.widget is self:
            self._schedule_settings_save()

    def _schedule_settings_save(self) -> None:
        if not self.winfo_exists():
            return
        if self._settings_save_after_id is not None:
            try:
                self.after_cancel(self._settings_save_after_id)
            except tk.TclError:
                pass
        self._settings_save_after_id = self.after(
            SETTINGS_SAVE_DELAY_MS,
            self._save_settings_now,
        )

    def _save_settings_now(self, show_warning: bool = False) -> None:
        if self._settings_save_after_id is not None:
            try:
                self.after_cancel(self._settings_save_after_id)
            except tk.TclError:
                pass
            self._settings_save_after_id = None
        _capture_window_placement(
            self,
            self.settings,
            "embedded_viewer",
            DEFAULT_EMBEDDED_GEOMETRY,
        )
        if not self.settings.save() and self.settings.last_error:
            if show_warning:
                messagebox.showwarning(
                    "Preferências não guardadas",
                    "Não foi possível guardar o tamanho e o estado da janela em:"
                    f"\n\n{self.settings.path}\n\n{self.settings.last_error}",
                    parent=self,
                )
            else:
                print(
                    f"Não foi possível guardar as preferências: "
                    f"{self.settings.last_error}",
                    file=sys.stderr,
                )

    def _toggle_fullscreen(self, _event: Optional[tk.Event] = None) -> str:
        _toggle_window_fullscreen(self)
        self._schedule_settings_save()
        return "break"

    def _on_escape(self, _event: Optional[tk.Event] = None) -> str:
        if _window_is_fullscreen(self):
            self._toggle_fullscreen()
        else:
            self._on_close()
        return "break"

    def _on_initial_map(self, event: tk.Event) -> None:
        """Agenda o primeiro ajuste quando a janela passa a estar visível."""

        if event.widget is self and self._initial_fit_pending:
            self._schedule_initial_fit(20)

    def _on_canvas_configure(self, event: tk.Event) -> None:
        """Trata o tamanho inicial e alterações posteriores da área visível."""

        current_size = (int(event.width), int(event.height))
        size_changed = current_size != self._last_canvas_size
        self._last_canvas_size = current_size

        if self._initial_fit_pending:
            if (
                event.width >= INITIAL_FIT_MIN_CANVAS_WIDTH
                and event.height >= INITIAL_FIT_MIN_CANVAS_HEIGHT
            ):
                self._schedule_initial_fit(20)
            return

        if not size_changed or not self._fit_width_on_resize:
            return
        if (
            event.width < INITIAL_FIT_MIN_CANVAS_WIDTH
            or event.height < INITIAL_FIT_MIN_CANVAS_HEIGHT
        ):
            return

        # Durante o arrastamento das margens podem surgir dezenas de eventos.
        # O pequeno atraso evita renderizar a mesma página em cada pixel.
        self._schedule_resize_fit()

    def _schedule_initial_fit(self, delay_ms: int = INITIAL_FIT_RETRY_MS) -> None:
        """Agenda ou reagenda, uma única vez, o ajuste inicial à largura."""

        if not self._initial_fit_pending or not self.winfo_exists():
            return
        if self._initial_fit_after_id is not None:
            try:
                self.after_cancel(self._initial_fit_after_id)
            except tk.TclError:
                pass
        self._initial_fit_after_id = self.after(delay_ms, self._try_initial_fit_width)

    def _cancel_resize_fit(self) -> None:
        """Cancela um ajuste à largura ainda pendente."""

        if self._resize_fit_after_id is None:
            return
        try:
            self.after_cancel(self._resize_fit_after_id)
        except tk.TclError:
            pass
        self._resize_fit_after_id = None

    def _schedule_resize_fit(self, delay_ms: int = RESIZE_FIT_DELAY_MS) -> None:
        """Reagenda o ajuste à largura após o utilizador terminar o resize."""

        if not self._fit_width_on_resize or not self.winfo_exists():
            return
        self._cancel_resize_fit()
        self._resize_fit_after_id = self.after(delay_ms, self._fit_width_after_resize)

    def _fit_width_after_resize(self) -> None:
        """Aplica o novo zoom à largura usando a geometria final da janela."""

        self._resize_fit_after_id = None
        if (
            not self.winfo_exists()
            or not self.winfo_ismapped()
            or not self._fit_width_on_resize
        ):
            return
        self._apply_fit_width(preserve_view=True)

    def _try_initial_fit_width(self) -> None:
        """Espera pela geometria efetiva do Toplevel antes de ajustar o zoom."""

        self._initial_fit_after_id = None
        if not self._initial_fit_pending or not self.winfo_exists():
            return

        self.update_idletasks()
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        geometry_ready = (
            self.winfo_ismapped()
            and canvas_width >= INITIAL_FIT_MIN_CANVAS_WIDTH
            and canvas_height >= INITIAL_FIT_MIN_CANVAS_HEIGHT
        )

        if geometry_ready:
            self._initial_fit_pending = False
            self.fit_width()
            return

        self._initial_fit_attempts += 1
        if self._initial_fit_attempts < INITIAL_FIT_MAX_ATTEMPTS:
            self._schedule_initial_fit()
            return

        # Salvaguarda: após cerca de um segundo, usa a melhor geometria
        # disponível em vez de deixar a página sem renderização.
        self._initial_fit_pending = False
        self.fit_width()

    def _update_controls(self) -> None:
        self.previous_button.configure(
            state=tk.NORMAL if self.page_number > 0 else tk.DISABLED
        )
        self.next_button.configure(
            state=tk.NORMAL if self.page_number < len(self.doc) - 1 else tk.DISABLED
        )

    def _render_current_page(self, preserve_view: bool = False) -> None:
        try:
            previous_x = self.canvas.xview()[0] if preserve_view else 0.0
            previous_y = self.canvas.yview()[0] if preserve_view else 0.0

            page = self.doc.load_page(self.page_number)
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(self.zoom, self.zoom),
                alpha=False,
                annots=True,
            )
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            self.photo_image = ImageTk.PhotoImage(image)

            self.rendered_width = pixmap.width
            self.rendered_height = pixmap.height
            self.derotation_matrix = pymupdf.Matrix(page.derotation_matrix)
            self.attachment_regions = _collect_attachment_regions(page)

            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo_image)
            self.canvas.configure(
                scrollregion=(0, 0, self.rendered_width, self.rendered_height)
            )
            if preserve_view:
                self.canvas.xview_moveto(previous_x)
                self.canvas.yview_moveto(previous_y)
            else:
                self.canvas.xview_moveto(0)
                self.canvas.yview_moveto(0)

            self.page_text.set(f"Página {self.page_number + 1} de {len(self.doc)}")
            self.zoom_text.set(f"{round(self.zoom * 100)}%")
            self._update_controls()
        except Exception as exc:
            messagebox.showerror(
                "Erro de visualização",
                f"Não foi possível mostrar esta página do PDF incorporado.\n\n{exc}",
                parent=self,
            )

    def _canvas_position(self, event: tk.Event) -> tuple[float, float]:
        return (
            float(self.canvas.canvasx(event.x)),
            float(self.canvas.canvasy(event.y)),
        )

    def _region_at_canvas_position(
        self, canvas_x: float, canvas_y: float
    ) -> Optional[AttachmentRegion]:
        if not (
            0 <= canvas_x < self.rendered_width
            and 0 <= canvas_y < self.rendered_height
        ):
            return None
        return _find_attachment_region(
            self.attachment_regions,
            canvas_x / self.zoom,
            canvas_y / self.zoom,
            self.derotation_matrix,
        )

    def _on_double_click(self, event: tk.Event) -> None:
        canvas_x, canvas_y = self._canvas_position(event)
        region = self._region_at_canvas_position(canvas_x, canvas_y)
        if region is None:
            self.status_text.set(
                "Neste visualizador, o duplo clique só abre ícones de anexos existentes."
            )
            return

        try:
            page = self.doc.load_page(self.page_number)
            payload = _extract_attachment(page, region.annotation_xref)
            self.status_text.set(f"A abrir o PDF incorporado: {payload.filename}")
            _open_attachment_payload(self, payload, self.settings)
        except Exception as exc:
            messagebox.showerror(
                "Erro ao abrir o anexo",
                f"Não foi possível extrair o ficheiro incorporado.\n\n{exc}",
                parent=self,
            )

    def _on_mouse_move(self, event: tk.Event) -> None:
        canvas_x, canvas_y = self._canvas_position(event)
        region = self._region_at_canvas_position(canvas_x, canvas_y)
        if region is None:
            self.canvas.configure(cursor="")
            return
        self.canvas.configure(cursor="hand2")
        self.status_text.set(
            f"Duplo clique no ícone, snapshot ou descrição para abrir: "
            f"{_attachment_display_text(region.description, region.filename)}"
        )

    def _on_mouse_leave(self, _event: tk.Event) -> None:
        self.canvas.configure(cursor="")

    def save_copy(self) -> None:
        _save_attachment_copy(
            self,
            AttachmentPayload(self.pdf_data, self.filename, self.description),
        )

    def previous_page(self) -> None:
        if self.page_number <= 0:
            return
        self.page_number -= 1
        if self._fit_width_on_resize:
            self._apply_fit_width(preserve_view=False)
        else:
            self._render_current_page()

    def next_page(self) -> None:
        if self.page_number >= len(self.doc) - 1:
            return
        self.page_number += 1
        if self._fit_width_on_resize:
            self._apply_fit_width(preserve_view=False)
        else:
            self._render_current_page()

    def zoom_in(self) -> None:
        self._fit_width_on_resize = False
        self._cancel_resize_fit()
        self.zoom = min(MAX_ZOOM, self.zoom * ZOOM_STEP)
        self._render_current_page()

    def zoom_out(self) -> None:
        self._fit_width_on_resize = False
        self._cancel_resize_fit()
        self.zoom = max(MIN_ZOOM, self.zoom / ZOOM_STEP)
        self._render_current_page()

    def _apply_fit_width(self, preserve_view: bool) -> None:
        """Calcula e aplica o zoom correspondente à largura atual do Canvas."""

        self.update_idletasks()
        page = self.doc.load_page(self.page_number)
        available_width = max(200, self.canvas.winfo_width() - 20)
        self.zoom = min(MAX_ZOOM, max(MIN_ZOOM, available_width / page.rect.width))
        self._render_current_page(preserve_view=preserve_view)

    def fit_width(self) -> None:
        """Ativa o modo de ajuste contínuo à largura da janela."""

        self._fit_width_on_resize = True
        self._cancel_resize_fit()
        self._apply_fit_width(preserve_view=True)

    def _on_mouse_wheel(self, event: tk.Event) -> None:
        if event.state & 0x0004:
            if event.delta > 0:
                self.zoom_in()
            elif event.delta < 0:
                self.zoom_out()
            return
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_mouse_wheel_linux(self, event: tk.Event) -> None:
        if event.num == 4:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(1, "units")

    def _on_close(self) -> None:
        if self._initial_fit_after_id is not None:
            try:
                self.after_cancel(self._initial_fit_after_id)
            except tk.TclError:
                pass
            self._initial_fit_after_id = None
        self._cancel_resize_fit()
        self._save_settings_now(show_warning=True)
        try:
            self.doc.close()
        finally:
            self.destroy()


class PdfAttachmentEditor(tk.Tk):
    def __init__(self, settings: Optional[SettingsManager] = None) -> None:
        super().__init__()
        self.settings = settings if settings is not None else SettingsManager()
        self._settings_save_after_id: Optional[str] = None
        self.title(f"{APP_NAME} v{APP_VERSION}")
        _apply_window_icon(self)
        self.minsize(780, 580)
        _restore_window_placement(
            self,
            self.settings,
            "main_window",
            DEFAULT_MAIN_GEOMETRY,
        )

        self.doc: Optional[pymupdf.Document] = None
        self.source_path: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.page_number = 0
        self.zoom = 1.25
        self.dirty = False
        self.photo_image: Optional[ImageTk.PhotoImage] = None
        self.rendered_width = 0
        self.rendered_height = 0
        self.derotation_matrix = pymupdf.Matrix(1, 0, 0, 1, 0, 0)
        self.attachment_regions: list[AttachmentRegion] = []
        self.undo_stack: list[AddedAttachment] = []
        self.selected_attachment_xref: Optional[int] = None
        self.selected_page_number: Optional[int] = None
        self._selection_handle_boxes: dict[
            str, tuple[float, float, float, float]
        ] = {}
        self._drag_state: Optional[AttachmentDragState] = None

        self.page_text = tk.StringVar(value="Sem PDF aberto")
        self.zoom_text = tk.StringVar(value="125%")
        self.status_text = tk.StringVar(
            value=(
                "Abra um PDF. Duplo clique num ícone, snapshot ou descrição para "
                "abrir o anexo; noutro ponto, para adicionar. Um clique seleciona "
                "para mover ou redimensionar."
            )
        )
        saved_representation = self.settings.get_choice(
            "insertion",
            "representation",
            "Paperclip",
            ICON_OPTIONS,
        )
        self._last_icon_size = self.settings.get_int_choice(
            "insertion",
            "icon_size",
            DEFAULT_ICON_SIZE,
            SUPPORTED_ICON_SIZES,
        )
        self._last_snapshot_size = self.settings.get_int_choice(
            "insertion",
            "snapshot_width",
            DEFAULT_SNAPSHOT_SIZE,
            SUPPORTED_SNAPSHOT_SIZES,
        )
        self._snapshot_mode = saved_representation == SNAPSHOT_OPTION

        self.icon_name = tk.StringVar(value=saved_representation)
        self.icon_size = tk.StringVar(
            value=str(
                self._last_snapshot_size
                if self._snapshot_mode
                else self._last_icon_size
            )
        )
        self.default_description = tk.StringVar(
            value=self.settings.get_text("insertion", "description", "Fluxo")
        )
        self.show_description = tk.BooleanVar(
            value=self.settings.get_bool(
                "insertion",
                "show_description",
                True,
            )
        )
        self.size_prompt = tk.StringVar(value="Tamanho do ícone:")
        self.size_unit = tk.StringVar(value="pt")

        self._build_ui()
        self._on_visual_mode_changed()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Configure>", self._on_window_configure, add="+")
        self._install_settings_traces()
        self._update_controls()

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self, padding=(8, 7))
        toolbar.pack(side=tk.TOP, fill=tk.X)

        self.open_button = ttk.Button(toolbar, text="Abrir PDF", command=self.open_pdf)
        self.open_button.pack(side=tk.LEFT)

        self.save_button = ttk.Button(toolbar, text="Guardar", command=self.save_pdf)
        self.save_button.pack(side=tk.LEFT, padx=(6, 0))

        self.save_as_button = ttk.Button(
            toolbar, text="Guardar como...", command=self.save_pdf_as
        )
        self.save_as_button.pack(side=tk.LEFT, padx=(6, 0))

        self.undo_button = ttk.Button(
            toolbar, text="Anular último", command=self.undo_last_attachment
        )
        self.undo_button.pack(side=tk.LEFT, padx=(6, 12))

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(
            side=tk.LEFT, fill=tk.Y, padx=(0, 12)
        )

        self.previous_button = ttk.Button(
            toolbar, text="Página anterior", command=self.previous_page
        )
        self.previous_button.pack(side=tk.LEFT)

        self.next_button = ttk.Button(
            toolbar, text="Página seguinte", command=self.next_page
        )
        self.next_button.pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(toolbar, textvariable=self.page_text, width=18, anchor=tk.CENTER).pack(
            side=tk.LEFT, padx=(8, 12)
        )

        self.zoom_out_button = ttk.Button(
            toolbar, text="-", width=3, command=self.zoom_out
        )
        self.zoom_out_button.pack(side=tk.LEFT)

        ttk.Label(toolbar, textvariable=self.zoom_text, width=7, anchor=tk.CENTER).pack(
            side=tk.LEFT, padx=3
        )

        self.zoom_in_button = ttk.Button(
            toolbar, text="+", width=3, command=self.zoom_in
        )
        self.zoom_in_button.pack(side=tk.LEFT)

        self.fit_button = ttk.Button(
            toolbar, text="Ajustar largura", command=self.fit_width
        )
        self.fit_button.pack(side=tk.LEFT, padx=(6, 0))

        options = ttk.Frame(self, padding=(8, 0, 8, 7))
        options.pack(side=tk.TOP, fill=tk.X)

        description_row = ttk.Frame(options)
        description_row.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(description_row, text="Descrição / texto visível:").pack(
            side=tk.LEFT
        )
        ttk.Entry(
            description_row,
            textvariable=self.default_description,
            width=36,
        ).pack(
            side=tk.LEFT,
            fill=tk.X,
            expand=True,
            padx=(5, 14),
        )
        ttk.Checkbutton(
            description_row,
            text="Mostrar junto ao ícone ou snapshot",
            variable=self.show_description,
        ).pack(side=tk.LEFT)

        appearance_row = ttk.Frame(options)
        appearance_row.pack(side=tk.TOP, fill=tk.X, pady=(5, 0))

        ttk.Label(appearance_row, text="Representação:").pack(side=tk.LEFT)
        self.icon_combo = ttk.Combobox(
            appearance_row,
            textvariable=self.icon_name,
            values=ICON_OPTIONS,
            width=24,
            state="readonly",
        )
        self.icon_combo.pack(side=tk.LEFT, padx=(5, 14))
        self.icon_combo.bind(
            "<<ComboboxSelected>>",
            self._on_visual_mode_changed,
        )

        ttk.Label(appearance_row, textvariable=self.size_prompt).pack(side=tk.LEFT)
        self.size_combo = ttk.Combobox(
            appearance_row,
            textvariable=self.icon_size,
            values=tuple(str(value) for value in SUPPORTED_ICON_SIZES),
            width=5,
            state="readonly",
        )
        self.size_combo.pack(side=tk.LEFT, padx=(5, 4))
        ttk.Label(appearance_row, textvariable=self.size_unit).pack(
            side=tk.LEFT,
            padx=(0, 14),
        )

        ttk.Label(
            options,
            text=(
                "Selecione um ícone ou escolha Sem ícone (snapshot). "
                "Duplo clique no ícone, imagem ou texto: abrir. "
                "Duplo clique noutro ponto: incorporar um novo PDF. "
                "Clique para selecionar; arraste para mover; arraste um canto "
                "para redimensionar proporcionalmente."
            ),
            wraplength=900,
            justify=tk.LEFT,
        ).pack(side=tk.TOP, fill=tk.X, pady=(5, 0))

        viewer = ttk.Frame(self)
        viewer.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        viewer.rowconfigure(0, weight=1)
        viewer.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(viewer, background="#666666", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        vertical_scroll = ttk.Scrollbar(viewer, orient=tk.VERTICAL, command=self.canvas.yview)
        vertical_scroll.grid(row=0, column=1, sticky="ns")

        horizontal_scroll = ttk.Scrollbar(
            viewer, orient=tk.HORIZONTAL, command=self.canvas.xview
        )
        horizontal_scroll.grid(row=1, column=0, sticky="ew")

        self.canvas.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set,
        )
        self.canvas.bind("<ButtonPress-1>", self._on_left_press)
        self.canvas.bind("<B1-Motion>", self._on_left_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_left_release)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Leave>", self._on_mouse_leave)
        self.canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas.bind("<Button-4>", self._on_mouse_wheel_linux)
        self.canvas.bind("<Button-5>", self._on_mouse_wheel_linux)

        status_bar = ttk.Label(
            self,
            textvariable=self.status_text,
            padding=(8, 5),
            relief=tk.SUNKEN,
            anchor=tk.W,
        )
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def _using_snapshot(self) -> bool:
        selected = self.icon_name.get().strip()
        return not selected or selected == SNAPSHOT_OPTION

    def _on_visual_mode_changed(self, _event: Optional[tk.Event] = None) -> None:
        """Troca os tamanhos e a unidade conforme a representação escolhida."""

        try:
            current_size = int(self.icon_size.get())
        except (TypeError, ValueError):
            current_size = (
                self._last_snapshot_size if self._snapshot_mode else self._last_icon_size
            )

        if self._snapshot_mode:
            if current_size in SUPPORTED_SNAPSHOT_SIZES:
                self._last_snapshot_size = current_size
        elif current_size in SUPPORTED_ICON_SIZES:
            self._last_icon_size = current_size

        new_snapshot_mode = self._using_snapshot()
        self._snapshot_mode = new_snapshot_mode
        if new_snapshot_mode:
            self.size_prompt.set("Largura do snapshot:")
            self.size_unit.set("px")
            self.size_combo.configure(
                values=tuple(str(value) for value in SUPPORTED_SNAPSHOT_SIZES)
            )
            self.icon_size.set(str(self._last_snapshot_size))
        else:
            self.size_prompt.set("Tamanho do ícone:")
            self.size_unit.set("pt")
            self.size_combo.configure(
                values=tuple(str(value) for value in SUPPORTED_ICON_SIZES)
            )
            self.icon_size.set(str(self._last_icon_size))

    def _install_settings_traces(self) -> None:
        """Guarda automaticamente as opções após uma breve pausa."""

        self._settings_trace_tokens: list[tuple[tk.Variable, str]] = []
        for variable in (
            self.default_description,
            self.show_description,
            self.icon_name,
            self.icon_size,
        ):
            token = variable.trace_add("write", self._on_preference_changed)
            self._settings_trace_tokens.append((variable, token))

    def _on_preference_changed(self, *_args: object) -> None:
        # Atualiza primeiro a configuração em memória. Assim, uma janela de
        # PDF incorporado que grave o mesmo INI nunca escreve valores antigos.
        self._store_insertion_preferences()
        self._schedule_settings_save()

    def _on_window_configure(self, event: tk.Event) -> None:
        _track_normal_window_geometry(self, event)
        if event.widget is self:
            self._schedule_settings_save()

    def _schedule_settings_save(self) -> None:
        if not self.winfo_exists():
            return
        if self._settings_save_after_id is not None:
            try:
                self.after_cancel(self._settings_save_after_id)
            except tk.TclError:
                pass
        self._settings_save_after_id = self.after(
            SETTINGS_SAVE_DELAY_MS,
            self._save_settings_now,
        )

    def _store_insertion_preferences(self) -> None:
        representation = self.icon_name.get().strip()
        if representation not in ICON_OPTIONS:
            representation = "Paperclip"

        try:
            current_size = int(self.icon_size.get())
        except (TypeError, ValueError):
            current_size = (
                self._last_snapshot_size
                if self._using_snapshot()
                else self._last_icon_size
            )

        if self._using_snapshot():
            if current_size in SUPPORTED_SNAPSHOT_SIZES:
                self._last_snapshot_size = current_size
        elif current_size in SUPPORTED_ICON_SIZES:
            self._last_icon_size = current_size

        self.settings.set_value(
            "insertion",
            "description",
            self.default_description.get(),
        )
        self.settings.set_value(
            "insertion",
            "show_description",
            bool(self.show_description.get()),
        )
        self.settings.set_value(
            "insertion",
            "representation",
            representation,
        )
        self.settings.set_value(
            "insertion",
            "icon_size",
            self._last_icon_size,
        )
        self.settings.set_value(
            "insertion",
            "snapshot_width",
            self._last_snapshot_size,
        )

    def _save_settings_now(self, show_warning: bool = False) -> None:
        if self._settings_save_after_id is not None:
            try:
                self.after_cancel(self._settings_save_after_id)
            except tk.TclError:
                pass
            self._settings_save_after_id = None

        self._store_insertion_preferences()
        _capture_window_placement(
            self,
            self.settings,
            "main_window",
            DEFAULT_MAIN_GEOMETRY,
        )
        if not self.settings.save() and self.settings.last_error:
            if show_warning:
                messagebox.showwarning(
                    "Preferências não guardadas",
                    "Não foi possível guardar as preferências da aplicação em:"
                    f"\n\n{self.settings.path}\n\n{self.settings.last_error}",
                    parent=self,
                )
            else:
                print(
                    f"Não foi possível guardar as preferências: "
                    f"{self.settings.last_error}",
                    file=sys.stderr,
                )

    def _toggle_fullscreen(self, _event: Optional[tk.Event] = None) -> str:
        _toggle_window_fullscreen(self)
        self._schedule_settings_save()
        return "break"

    def _on_escape(self, _event: Optional[tk.Event] = None) -> str:
        if _window_is_fullscreen(self):
            self._toggle_fullscreen()
        else:
            self._clear_selection()
        return "break"

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-o>", lambda _event: self.open_pdf())
        self.bind("<Control-s>", lambda _event: self.save_pdf())
        self.bind("<Control-Shift-S>", lambda _event: self.save_pdf_as())
        self.bind("<Control-z>", lambda _event: self.undo_last_attachment())
        self.bind("<Prior>", lambda _event: self.previous_page())
        self.bind("<Next>", lambda _event: self.next_page())
        self.bind("<Control-plus>", lambda _event: self.zoom_in())
        self.bind("<Control-equal>", lambda _event: self.zoom_in())
        self.bind("<Control-minus>", lambda _event: self.zoom_out())
        self.bind("<F11>", self._toggle_fullscreen)
        self.bind("<Escape>", self._on_escape)

    def _set_status(self, text: str) -> None:
        self.status_text.set(text)
        self.update_idletasks()

    def _clear_selection(self, redraw: bool = True) -> None:
        """Remove a seleção interativa sem alterar o PDF."""

        self.selected_attachment_xref = None
        self.selected_page_number = None
        self._drag_state = None
        self._selection_handle_boxes.clear()
        if redraw and hasattr(self, "canvas"):
            self.canvas.delete("attachment_selection")

    def _selected_region(self) -> Optional[AttachmentRegion]:
        if (
            self.selected_attachment_xref is None
            or self.selected_page_number != self.page_number
        ):
            return None
        for region in self.attachment_regions:
            if region.annotation_xref == self.selected_attachment_xref:
                return region
        return None

    def _region_display_geometry(
        self,
        region: AttachmentRegion,
    ) -> tuple[pymupdf.Rect, Optional[pymupdf.Rect]]:
        if self.doc is None:
            raise ValueError("Não existe um PDF aberto.")
        page = self.doc.load_page(self.page_number)
        icon_rect = _display_rect_from_pdf_rect(
            page,
            pymupdf.Rect(region.icon_rect),
        )
        label_rect = (
            _display_rect_from_pdf_rect(page, pymupdf.Rect(region.label_rect))
            if region.label_rect is not None
            else None
        )
        return icon_rect, label_rect

    def _select_region(self, region: AttachmentRegion) -> None:
        self.selected_page_number = self.page_number
        self.selected_attachment_xref = region.annotation_xref
        self._drag_state = None
        self._draw_selection_overlay()

    def _canvas_rect(
        self,
        display_rect: pymupdf.Rect,
    ) -> tuple[float, float, float, float]:
        rect = pymupdf.Rect(display_rect)
        rect.normalize()
        return (
            rect.x0 * self.zoom,
            rect.y0 * self.zoom,
            rect.x1 * self.zoom,
            rect.y1 * self.zoom,
        )

    def _draw_selection_overlay(
        self,
        icon_display_rect: Optional[pymupdf.Rect] = None,
        label_display_rect: Optional[pymupdf.Rect] = None,
    ) -> None:
        """Desenha o contorno e os quatro controlos de resize no Canvas."""

        self.canvas.delete("attachment_selection")
        self._selection_handle_boxes.clear()

        if icon_display_rect is None:
            region = self._selected_region()
            if region is None:
                return
            try:
                icon_display_rect, label_display_rect = self._region_display_geometry(
                    region
                )
            except Exception:
                return

        icon = pymupdf.Rect(icon_display_rect)
        icon.normalize()
        icon_canvas = self._canvas_rect(icon)

        if label_display_rect is not None:
            label = pymupdf.Rect(label_display_rect)
            label.normalize()
            group = _union_rect(icon, label)
            self.canvas.create_rectangle(
                *self._canvas_rect(group),
                outline=SELECTION_GROUP_COLOR,
                width=1,
                dash=(5, 3),
                tags=("attachment_selection",),
            )
            self.canvas.create_rectangle(
                *self._canvas_rect(label),
                outline=SELECTION_GROUP_COLOR,
                width=1,
                dash=(3, 2),
                tags=("attachment_selection",),
            )

        self.canvas.create_rectangle(
            *icon_canvas,
            outline=SELECTION_OUTLINE_COLOR,
            width=SELECTION_LINE_WIDTH_PX,
            tags=("attachment_selection",),
        )

        x0, y0, x1, y1 = icon_canvas
        handle_centres = {
            "nw": (x0, y0),
            "ne": (x1, y0),
            "se": (x1, y1),
            "sw": (x0, y1),
        }
        half_size = SELECTION_HANDLE_SIZE_PX / 2
        for handle, (centre_x, centre_y) in handle_centres.items():
            box = (
                centre_x - half_size,
                centre_y - half_size,
                centre_x + half_size,
                centre_y + half_size,
            )
            self._selection_handle_boxes[handle] = box
            self.canvas.create_rectangle(
                *box,
                fill=SELECTION_HANDLE_FILL,
                outline=SELECTION_HANDLE_OUTLINE,
                width=2,
                tags=("attachment_selection",),
            )

        self.canvas.tag_raise("attachment_selection")

    def _resize_handle_at_canvas_position(
        self,
        canvas_x: float,
        canvas_y: float,
    ) -> Optional[str]:
        for handle, box in self._selection_handle_boxes.items():
            x0, y0, x1, y1 = box
            if x0 - 2 <= canvas_x <= x1 + 2 and y0 - 2 <= canvas_y <= y1 + 2:
                return handle
        return None

    def _on_left_press(self, event: tk.Event) -> None:
        if self.doc is None:
            return

        canvas_x, canvas_y = self._canvas_position(event)
        if not (
            0 <= canvas_x < self.rendered_width
            and 0 <= canvas_y < self.rendered_height
        ):
            self._clear_selection()
            return

        selected_region = self._selected_region()
        resize_handle = self._resize_handle_at_canvas_position(canvas_x, canvas_y)
        if resize_handle is not None and selected_region is not None:
            region = selected_region
            mode = "resize"
        else:
            region = self._region_at_canvas_position(canvas_x, canvas_y)
            if region is None:
                self._clear_selection()
                return
            self._select_region(region)
            mode = "move"
            resize_handle = None

        try:
            icon_rect, label_rect = self._region_display_geometry(region)
        except Exception:
            self._clear_selection()
            return

        self._drag_state = AttachmentDragState(
            mode=mode,
            resize_handle=resize_handle,
            page_number=self.page_number,
            annotation_xref=region.annotation_xref,
            label_annotation_xref=region.label_annotation_xref,
            start_display_x=canvas_x / self.zoom,
            start_display_y=canvas_y / self.zoom,
            start_canvas_x=canvas_x,
            start_canvas_y=canvas_y,
            start_icon_rect=_rect_tuple(icon_rect),
            start_label_rect=(
                _rect_tuple(label_rect) if label_rect is not None else None
            ),
            preview_icon_rect=_rect_tuple(icon_rect),
            preview_label_rect=(
                _rect_tuple(label_rect) if label_rect is not None else None
            ),
        )
        try:
            self.canvas.configure(cursor="sizing" if mode == "resize" else "fleur")
        except tk.TclError:
            pass

    def _on_left_drag(self, event: tk.Event) -> None:
        state = self._drag_state
        if self.doc is None or state is None or state.page_number != self.page_number:
            return

        canvas_x, canvas_y = self._canvas_position(event)
        distance = max(
            abs(canvas_x - state.start_canvas_x),
            abs(canvas_y - state.start_canvas_y),
        )
        if not state.moved and distance < DRAG_START_THRESHOLD_PX:
            return
        state.moved = True

        page = self.doc.load_page(self.page_number)
        page_rect = pymupdf.Rect(page.rect)
        start_icon = pymupdf.Rect(state.start_icon_rect)
        start_label = (
            pymupdf.Rect(state.start_label_rect)
            if state.start_label_rect is not None
            else None
        )
        display_x = canvas_x / self.zoom
        display_y = canvas_y / self.zoom

        if state.mode == "move":
            requested_dx = display_x - state.start_display_x
            requested_dy = display_y - state.start_display_y
            safe_dx, safe_dy = _clamp_group_translation(
                page_rect,
                start_icon,
                start_label,
                requested_dx,
                requested_dy,
            )
            icon_rect = _shift_rect(start_icon, safe_dx, safe_dy)
            label_rect = (
                _shift_rect(start_label, safe_dx, safe_dy)
                if start_label is not None
                else None
            )
        else:
            icon_rect = _resize_rect_from_corner(
                start_icon,
                state.resize_handle or "se",
                display_x,
                display_y,
                page_rect,
            )
            label_rect = None
            if start_label is not None:
                label_rect = _position_label_near_icon(
                    page_rect,
                    icon_rect,
                    start_label,
                    _label_side(start_icon, start_label),
                )

        state.preview_icon_rect = _rect_tuple(icon_rect)
        state.preview_label_rect = (
            _rect_tuple(label_rect) if label_rect is not None else None
        )
        self._draw_selection_overlay(icon_rect, label_rect)

        action = "Mover" if state.mode == "move" else "Redimensionar"
        self._set_status(
            f"{action}: {icon_rect.width:.0f} x {icon_rect.height:.0f} pt. "
            "Solte o botão do rato para aplicar."
        )

    def _on_left_release(self, _event: tk.Event) -> None:
        state = self._drag_state
        self._drag_state = None
        try:
            self.canvas.configure(cursor="")
        except tk.TclError:
            pass
        if state is None:
            return

        if not state.moved:
            self._draw_selection_overlay()
            return

        self._commit_attachment_geometry(state)

    def _commit_attachment_geometry(self, state: AttachmentDragState) -> None:
        """Aplica ao PDF a posição e o tamanho mostrados na pré-visualização."""

        if self.doc is None or state.page_number != self.page_number:
            return

        try:
            page = self.doc.load_page(self.page_number)
            annotation = page.load_annot(state.annotation_xref)
            if annotation is None or annotation.type[0] != FILE_ATTACHMENT_TYPE:
                raise ValueError("A anotação selecionada deixou de existir.")

            old_icon_display = pymupdf.Rect(state.start_icon_rect)
            new_icon_display = pymupdf.Rect(state.preview_icon_rect)
            new_icon_pdf = _pdf_rect_from_display_rect(page, new_icon_display)

            size_changed = (
                abs(new_icon_display.width - old_icon_display.width) > 0.01
                or abs(new_icon_display.height - old_icon_display.height) > 0.01
            )
            if size_changed:
                _scale_file_attachment_appearance(
                    self.doc,
                    page,
                    annotation,
                    new_icon_pdf,
                )
            else:
                annotation.set_rect(new_icon_pdf)

            page = self.doc.reload_page(page)

            if (
                state.label_annotation_xref is not None
                and state.preview_label_rect is not None
            ):
                label = page.load_annot(state.label_annotation_xref)
                if label is not None:
                    label_display = pymupdf.Rect(state.preview_label_rect)
                    label_pdf = _pdf_rect_from_display_rect(page, label_display)
                    label.set_rect(label_pdf)
                    page = self.doc.reload_page(page)

            self.selected_page_number = self.page_number
            self.selected_attachment_xref = state.annotation_xref
            self.dirty = True
            self._render_current_page(preserve_view=True)
            action = "redimensionado" if size_changed else "movido"
            self._set_status(
                f"Anexo {action}. Arraste novamente para ajustar ou faça duplo "
                "clique para abrir."
            )
        except Exception as exc:
            self._render_current_page(preserve_view=True)
            messagebox.showerror(
                "Não foi possível editar o anexo",
                f"A posição ou o tamanho não pôde ser aplicado.\n\n{exc}",
                parent=self,
            )

    def _update_title(self) -> None:
        filename = self.source_path.name if self.source_path else "sem ficheiro"
        marker = " *" if self.dirty else ""
        self.title(f"{APP_NAME} v{APP_VERSION} - {filename}{marker}")

    def _update_controls(self) -> None:
        has_doc = self.doc is not None
        has_previous = has_doc and self.page_number > 0
        has_next = has_doc and self.page_number < len(self.doc) - 1 if self.doc else False

        self.save_button.configure(state=tk.NORMAL if has_doc else tk.DISABLED)
        self.save_as_button.configure(state=tk.NORMAL if has_doc else tk.DISABLED)
        self.undo_button.configure(
            state=tk.NORMAL if has_doc and self.undo_stack else tk.DISABLED
        )
        self.previous_button.configure(state=tk.NORMAL if has_previous else tk.DISABLED)
        self.next_button.configure(state=tk.NORMAL if has_next else tk.DISABLED)
        self.zoom_in_button.configure(state=tk.NORMAL if has_doc else tk.DISABLED)
        self.zoom_out_button.configure(state=tk.NORMAL if has_doc else tk.DISABLED)
        self.fit_button.configure(state=tk.NORMAL if has_doc else tk.DISABLED)
        self._update_title()

    def _confirm_abandon_changes(self) -> bool:
        if not self.dirty:
            return True

        answer = messagebox.askyesnocancel(
            "Alterações por guardar",
            "Existem alterações por guardar. Pretende guardá-las antes de continuar?",
            parent=self,
        )
        if answer is None:
            return False
        if answer:
            return self.save_pdf()
        return True

    def open_pdf(self) -> None:
        if not self._confirm_abandon_changes():
            return

        selected = filedialog.askopenfilename(
            parent=self,
            title="Escolher o PDF principal",
            filetypes=(("Ficheiros PDF", "*.pdf"), ("Todos os ficheiros", "*.*")),
        )
        if not selected:
            return

        new_doc: Optional[pymupdf.Document] = None
        try:
            new_doc = pymupdf.open(selected)
            if not new_doc.is_pdf:
                raise ValueError("O ficheiro escolhido não é um PDF válido.")

            if new_doc.needs_pass:
                password = simpledialog.askstring(
                    "PDF protegido",
                    "Introduza a palavra-passe do PDF:",
                    parent=self,
                    show="*",
                )
                if password is None:
                    new_doc.close()
                    return
                if not new_doc.authenticate(password):
                    new_doc.close()
                    messagebox.showerror(
                        "Palavra-passe incorreta",
                        "Não foi possível abrir o PDF com a palavra-passe indicada.",
                        parent=self,
                    )
                    return

            if len(new_doc) == 0:
                raise ValueError("O PDF não contém páginas.")

            if self.doc is not None:
                self.doc.close()

            self.doc = new_doc
            self.source_path = Path(selected)
            self.output_path = None
            self.page_number = 0
            self.zoom = 1.25
            self.dirty = False
            self.undo_stack.clear()
            self.attachment_regions.clear()
            self._clear_selection(redraw=False)

            try:
                if self.doc.get_sigflags() > 0:
                    messagebox.showwarning(
                        "Assinaturas digitais",
                        "Este PDF contém ou permite assinaturas digitais. Qualquer edição pode invalidar assinaturas existentes.",
                        parent=self,
                    )
            except Exception:
                pass

            self.after_idle(self.fit_width)
            self._set_status(
                "PDF aberto. Duplo clique num ícone, snapshot ou descrição para "
                "abrir; noutro ponto, para adicionar. Clique num anexo para o "
                "selecionar, mover ou redimensionar."
            )
        except Exception as exc:
            if new_doc is not None:
                try:
                    new_doc.close()
                except Exception:
                    pass
            messagebox.showerror(
                "Erro ao abrir o PDF",
                f"Não foi possível abrir o ficheiro.\n\n{exc}",
                parent=self,
            )
        finally:
            self._update_controls()

    def _render_current_page(self, preserve_view: bool = False) -> None:
        if self.doc is None:
            self.canvas.delete("all")
            self.page_text.set("Sem PDF aberto")
            self.rendered_width = 0
            self.rendered_height = 0
            self.attachment_regions.clear()
            self._clear_selection(redraw=False)
            self._update_controls()
            return

        try:
            previous_x = self.canvas.xview()[0] if preserve_view else 0.0
            previous_y = self.canvas.yview()[0] if preserve_view else 0.0
            page = self.doc.load_page(self.page_number)
            matrix = pymupdf.Matrix(self.zoom, self.zoom)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False, annots=True)

            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            self.photo_image = ImageTk.PhotoImage(image)

            self.rendered_width = pixmap.width
            self.rendered_height = pixmap.height
            self.derotation_matrix = pymupdf.Matrix(page.derotation_matrix)
            self.attachment_regions = _collect_attachment_regions(page)

            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo_image)
            self.canvas.configure(
                scrollregion=(0, 0, self.rendered_width, self.rendered_height)
            )
            if preserve_view:
                self.canvas.xview_moveto(previous_x)
                self.canvas.yview_moveto(previous_y)
            else:
                self.canvas.xview_moveto(0)
                self.canvas.yview_moveto(0)

            if self._selected_region() is None:
                if self.selected_page_number == self.page_number:
                    self._clear_selection(redraw=False)
            self._draw_selection_overlay()

            self.page_text.set(f"Página {self.page_number + 1} de {len(self.doc)}")
            self.zoom_text.set(f"{round(self.zoom * 100)}%")
        except Exception as exc:
            messagebox.showerror(
                "Erro de visualização",
                f"Não foi possível mostrar esta página.\n\n{exc}",
                parent=self,
            )
        finally:
            self._update_controls()

    def _canvas_position(self, event: tk.Event) -> tuple[float, float]:
        return (
            float(self.canvas.canvasx(event.x)),
            float(self.canvas.canvasy(event.y)),
        )

    def _region_at_canvas_position(
        self, canvas_x: float, canvas_y: float
    ) -> Optional[AttachmentRegion]:
        if not (
            0 <= canvas_x < self.rendered_width
            and 0 <= canvas_y < self.rendered_height
        ):
            return None
        return _find_attachment_region(
            self.attachment_regions,
            canvas_x / self.zoom,
            canvas_y / self.zoom,
            self.derotation_matrix,
        )

    def _on_double_click(self, event: tk.Event) -> None:
        if self.doc is None:
            return

        canvas_x, canvas_y = self._canvas_position(event)
        if not (
            0 <= canvas_x < self.rendered_width
            and 0 <= canvas_y < self.rendered_height
        ):
            return

        existing_region = self._region_at_canvas_position(canvas_x, canvas_y)
        if existing_region is not None:
            self._select_region(existing_region)
            self._open_existing_attachment(existing_region)
            return

        self._insert_new_attachment(canvas_x, canvas_y)

    def _open_existing_attachment(self, region: AttachmentRegion) -> None:
        if self.doc is None:
            return

        try:
            page = self.doc.load_page(self.page_number)
            payload = _extract_attachment(page, region.annotation_xref)
            self._set_status(f"A abrir o PDF incorporado: {payload.filename}")
            _open_attachment_payload(self, payload, self.settings)
            self._set_status(
                f"PDF incorporado aberto na aplicação: {payload.filename}"
            )
        except Exception as exc:
            messagebox.showerror(
                "Erro ao abrir o anexo",
                f"Não foi possível extrair ou abrir o ficheiro incorporado.\n\n{exc}",
                parent=self,
            )

    def _insert_new_attachment(self, canvas_x: float, canvas_y: float) -> None:
        if self.doc is None:
            return

        selected = filedialog.askopenfilename(
            parent=self,
            title="Escolher o PDF a incorporar",
            filetypes=(("Ficheiros PDF", "*.pdf"), ("Todos os ficheiros", "*.*")),
        )
        if not selected:
            return

        attachment_path = Path(selected)
        if attachment_path.suffix.lower() != ".pdf":
            messagebox.showerror(
                "Tipo de ficheiro inválido",
                "Escolha um ficheiro PDF.",
                parent=self,
            )
            return

        description = self.default_description.get().strip()
        use_snapshot = self._using_snapshot()
        try:
            selected_size = int(self.icon_size.get())
        except (TypeError, ValueError):
            selected_size = (
                DEFAULT_SNAPSHOT_SIZE if use_snapshot else DEFAULT_ICON_SIZE
            )

        if use_snapshot and selected_size not in SUPPORTED_SNAPSHOT_SIZES:
            selected_size = DEFAULT_SNAPSHOT_SIZE
        elif not use_snapshot and selected_size not in SUPPORTED_ICON_SIZES:
            selected_size = DEFAULT_ICON_SIZE

        attachment_xref: Optional[int] = None
        label_xref: Optional[int] = None

        try:
            attachment_data = attachment_path.read_bytes()
            snapshot: Optional[Image.Image] = None
            if use_snapshot:
                snapshot = _create_pdf_snapshot(
                    self,
                    attachment_data,
                    attachment_path.name,
                    selected_size,
                )
                if snapshot is None:
                    self._set_status("A inserção do snapshot foi cancelada.")
                    return
                visual_width = selected_size * SNAPSHOT_POINTS_PER_PIXEL
                visual_height = visual_width * snapshot.height / max(snapshot.width, 1)
            else:
                with pymupdf.open(
                    stream=attachment_data,
                    filetype="pdf",
                ) as validation_doc:
                    if not validation_doc.is_pdf or len(validation_doc) == 0:
                        raise ValueError("O PDF escolhido não contém páginas.")
                visual_width = float(selected_size)
                visual_height = float(selected_size)

            page = self.doc.load_page(self.page_number)
            layout = _calculate_attachment_layout(
                page,
                canvas_x / self.zoom,
                canvas_y / self.zoom,
                visual_width,
                visual_height,
                description,
                bool(self.show_description.get()),
            )
            displayed_visual_rect = pymupdf.Rect(layout.icon_rect)
            pdf_visual_rect = displayed_visual_rect * page.derotation_matrix
            pdf_visual_rect.normalize()
            attachment_token = uuid.uuid4().hex
            selected_icon = self.icon_name.get().strip()

            annotation = page.add_file_annot(
                pdf_visual_rect.tl,
                attachment_data,
                attachment_path.name,
                ufilename=attachment_path.name,
                desc=description or None,
                icon="Paperclip" if use_snapshot else selected_icon,
            )
            attachment_xref = annotation.xref
            info_kwargs = {
                "title": "Anexo PDF",
                "subject": f"{ATTACHMENT_SUBJECT_PREFIX}{attachment_token}",
            }
            if description:
                info_kwargs["content"] = description
            annotation.set_info(**info_kwargs)
            annotation.update()
            _set_attachment_description(self.doc, annotation, description)

            if use_snapshot:
                assert snapshot is not None
                _set_file_attachment_snapshot_appearance(
                    self.doc,
                    page,
                    annotation,
                    pdf_visual_rect,
                    snapshot,
                )
            else:
                _scale_file_attachment_appearance(
                    self.doc,
                    page,
                    annotation,
                    pdf_visual_rect,
                )

            # Consolida a aparência personalizada antes de criar outra anotação.
            page = self.doc.reload_page(page)

            if layout.label_rect is not None:
                label = _add_visible_label_annotation(
                    page,
                    pymupdf.Rect(layout.label_rect),
                    layout.label_text,
                    layout.label_font_size,
                    attachment_token,
                )
                label_xref = label.xref
                page = self.doc.reload_page(page)

            self.undo_stack.append(
                AddedAttachment(
                    page_number=self.page_number,
                    annotation_xref=attachment_xref,
                    label_annotation_xref=label_xref,
                    filename=attachment_path.name,
                )
            )
            self.dirty = True
            self.selected_page_number = self.page_number
            self.selected_attachment_xref = attachment_xref

            self._render_current_page(preserve_view=True)
            visible_text = (
                " com a descrição visível" if layout.label_rect is not None else ""
            )
            if use_snapshot:
                representation = f"snapshot de {selected_size} px"
            else:
                representation = f"ícone {selected_icon} de {selected_size} pt"
            self._set_status(
                f"Anexo incorporado com {representation}{visible_text}: "
                f"{attachment_path.name}. Está selecionado: arraste para mover "
                "ou use os quadrados nos cantos para redimensionar."
            )
        except Exception as exc:
            # Evita deixar elementos incompletos quando uma das etapas falha.
            if self.doc is not None and (attachment_xref or label_xref):
                try:
                    cleanup_page = self.doc.load_page(self.page_number)
                    if label_xref is not None:
                        label = cleanup_page.load_annot(label_xref)
                        if label is not None:
                            cleanup_page.delete_annot(label)
                    if attachment_xref is not None:
                        attachment = cleanup_page.load_annot(attachment_xref)
                        if attachment is not None:
                            cleanup_page.delete_annot(attachment)
                    self.doc.reload_page(cleanup_page)
                except Exception:
                    pass
            messagebox.showerror(
                "Erro ao incorporar o PDF",
                f"Não foi possível adicionar o anexo.\n\n{exc}",
                parent=self,
            )
        finally:
            self._update_controls()

    def _on_mouse_move(self, event: tk.Event) -> None:
        if self.doc is None:
            return
        if self._drag_state is not None:
            return

        canvas_x, canvas_y = self._canvas_position(event)
        resize_handle = self._resize_handle_at_canvas_position(canvas_x, canvas_y)
        if resize_handle is not None and self._selected_region() is not None:
            try:
                self.canvas.configure(cursor="sizing")
            except tk.TclError:
                pass
            self._set_status(
                "Arraste este quadrado para redimensionar proporcionalmente o "
                "ícone ou snapshot."
            )
            return

        region = self._region_at_canvas_position(canvas_x, canvas_y)
        if region is None:
            self.canvas.configure(cursor="")
            return

        if (
            self.selected_attachment_xref == region.annotation_xref
            and self.selected_page_number == self.page_number
        ):
            try:
                self.canvas.configure(cursor="fleur")
            except tk.TclError:
                self.canvas.configure(cursor="hand2")
            self._set_status(
                "Arraste para mover; use os quadrados nos cantos para "
                "redimensionar; faça duplo clique para abrir: "
                f"{_attachment_display_text(region.description, region.filename)}"
            )
        else:
            self.canvas.configure(cursor="hand2")
            self._set_status(
                "Clique para selecionar ou faça duplo clique para abrir: "
                f"{_attachment_display_text(region.description, region.filename)}"
            )

    def _on_mouse_leave(self, _event: tk.Event) -> None:
        if self._drag_state is None:
            self.canvas.configure(cursor="")

    def undo_last_attachment(self) -> None:
        if self.doc is None or not self.undo_stack:
            return

        added = self.undo_stack.pop()
        try:
            page = self.doc.load_page(added.page_number)
            if added.label_annotation_xref is not None:
                label = page.load_annot(added.label_annotation_xref)
                if label is not None:
                    page.delete_annot(label)

            annotation = page.load_annot(added.annotation_xref)
            if annotation is None:
                raise ValueError("A anotação já não existe.")
            page.delete_annot(annotation)
            self.doc.reload_page(page)
            self.dirty = True

            if (
                self.selected_page_number == added.page_number
                and self.selected_attachment_xref == added.annotation_xref
            ):
                self._clear_selection(redraw=False)

            if self.page_number != added.page_number:
                self.page_number = added.page_number
            self._render_current_page(preserve_view=True)
            self._set_status(f"Foi removido o último anexo: {added.filename}.")
        except Exception as exc:
            messagebox.showerror(
                "Não foi possível anular",
                f"A última operação não pode ser anulada.\n\n{exc}",
                parent=self,
            )
        finally:
            self._update_controls()

    def save_pdf(self) -> bool:
        if self.doc is None:
            return False
        if self.output_path is None:
            return self.save_pdf_as()
        return self._save_to(self.output_path)

    def save_pdf_as(self) -> bool:
        if self.doc is None or self.source_path is None:
            return False

        initial_name = f"{self.source_path.stem}_com_anexos.pdf"
        selected = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar PDF com anexos",
            defaultextension=".pdf",
            initialdir=str(self.source_path.parent),
            initialfile=initial_name,
            filetypes=(("Ficheiros PDF", "*.pdf"),),
        )
        if not selected:
            return False

        output = Path(selected)
        try:
            if output.resolve() == self.source_path.resolve():
                messagebox.showerror(
                    "Escolha outro nome",
                    "Por segurança, o PDF original não é substituído. Escolha outro nome ou outra pasta.",
                    parent=self,
                )
                return False
        except OSError:
            pass

        return self._save_to(output)

    def _save_to(self, output: Path) -> bool:
        if self.doc is None:
            return False

        try:
            self._set_status("A guardar o PDF...")
            self.doc.save(
                str(output),
                garbage=3,
                deflate=True,
                encryption=pymupdf.PDF_ENCRYPT_KEEP,
            )
            self.output_path = output
            self.dirty = False
            self._set_status(f"PDF guardado: {output}")
            self._update_controls()
            messagebox.showinfo(
                "PDF guardado",
                "O PDF foi guardado com os ficheiros incorporados. Pode voltar a abri-lo nesta aplicação para visualizar os anexos sem um leitor externo.",
                parent=self,
            )
            return True
        except Exception as exc:
            messagebox.showerror(
                "Erro ao guardar",
                f"Não foi possível guardar o PDF.\n\n{exc}",
                parent=self,
            )
            self._set_status("O PDF não foi guardado.")
            return False

    def previous_page(self) -> None:
        if self.doc is None or self.page_number <= 0:
            return
        self._clear_selection(redraw=False)
        self.page_number -= 1
        self._render_current_page()

    def next_page(self) -> None:
        if self.doc is None or self.page_number >= len(self.doc) - 1:
            return
        self._clear_selection(redraw=False)
        self.page_number += 1
        self._render_current_page()

    def zoom_in(self) -> None:
        if self.doc is None:
            return
        self.zoom = min(MAX_ZOOM, self.zoom * ZOOM_STEP)
        self._render_current_page()

    def zoom_out(self) -> None:
        if self.doc is None:
            return
        self.zoom = max(MIN_ZOOM, self.zoom / ZOOM_STEP)
        self._render_current_page()

    def fit_width(self) -> None:
        if self.doc is None:
            return
        self.update_idletasks()
        page = self.doc.load_page(self.page_number)
        available_width = max(200, self.canvas.winfo_width() - 20)
        self.zoom = min(MAX_ZOOM, max(MIN_ZOOM, available_width / page.rect.width))
        self._render_current_page()

    def _on_mouse_wheel(self, event: tk.Event) -> None:
        if event.state & 0x0004:
            if event.delta > 0:
                self.zoom_in()
            elif event.delta < 0:
                self.zoom_out()
            return
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_mouse_wheel_linux(self, event: tk.Event) -> None:
        if event.num == 4:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(1, "units")

    def _on_close(self) -> None:
        if not self._confirm_abandon_changes():
            return
        self._save_settings_now(show_warning=True)
        if self.doc is not None:
            self.doc.close()
        self.destroy()


def main() -> int:
    try:
        settings = SettingsManager()
        app = PdfAttachmentEditor(settings)
        app.mainloop()
        return 0
    except tk.TclError as exc:
        print(f"Não foi possível iniciar a interface gráfica: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
