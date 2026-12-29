"""Operações PDF e geometria em pontos, independentes da interface gráfica."""

from __future__ import annotations

import base64
import os
import re
import uuid
import zlib
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PIL import Image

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
FILE_ATTACHMENT_TYPE = getattr(pymupdf, "PDF_ANNOT_FILE_ATTACHMENT", 17)
DRAG_START_THRESHOLD_PX = 3
MIN_ATTACHMENT_SIDE_POINTS = 16.0


@dataclass(frozen=True)
class AddedAttachment:
    page_number: int
    annotation_xref: int
    label_annotation_xref: int | None
    filename: str


@dataclass(frozen=True)
class AttachmentRegion:
    """Dados estáveis de uma anotação usados para deteção do clique."""

    annotation_xref: int
    icon_rect: tuple[float, float, float, float]
    hit_rect: tuple[float, float, float, float]
    filename: str
    description: str
    label_annotation_xref: int | None
    label_rect: tuple[float, float, float, float] | None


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
    label_rect: tuple[float, float, float, float] | None
    label_text: str
    label_font_size: float


@dataclass
class AttachmentDragState:
    """Estado temporário de uma operação de arrastar ou redimensionar."""

    mode: str
    resize_handle: str | None
    page_number: int
    annotation_xref: int
    label_annotation_xref: int | None
    start_display_x: float
    start_display_y: float
    start_canvas_x: float
    start_canvas_y: float
    start_icon_rect: tuple[float, float, float, float]
    start_label_rect: tuple[float, float, float, float] | None
    preview_icon_rect: tuple[float, float, float, float]
    preview_label_rect: tuple[float, float, float, float] | None
    moved: bool = False


def _annotation_subject(annotation: pymupdf.Annot) -> str:
    """Obtém o assunto de uma anotação sem propagar erros do PDF."""

    try:
        info = annotation.info or {}
    except Exception:
        return ""
    return str(info.get("subject") or "")


def _subject_token(subject: str, prefix: str) -> str | None:
    """Extrai o identificador interno usado para ligar ícone e etiqueta."""

    if not subject.startswith(prefix):
        return None
    token = subject[len(prefix) :].strip()
    return token or None


def rect_tuple(rect: pymupdf.Rect) -> tuple[float, float, float, float]:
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


def display_rect_from_pdf_rect(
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
    label_rect: pymupdf.Rect | None,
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

    horizontal_distance = abs(((label.x0 + label.x1) / 2) - ((icon.x0 + icon.x1) / 2))
    vertical_distance = abs(((label.y0 + label.y1) / 2) - ((icon.y0 + icon.y1) / 2))
    if horizontal_distance >= vertical_distance:
        return "right" if label.x0 >= icon.x0 else "left"
    return "below" if label.y0 >= icon.y0 else "above"


def _position_label_near_icon(
    page_rect: pymupdf.Rect,
    icon_rect: pymupdf.Rect,
    original_label_rect: pymupdf.Rect,
    preferred_side: str | None = None,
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
    available_width = bounds.x1 - fixed_x if direction_x > 0 else fixed_x - bounds.x0
    available_height = bounds.y1 - fixed_y if direction_y > 0 else fixed_y - bounds.y0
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
    return [float(item) for item in re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", value)]


def _set_attachment_description(
    document: pymupdf.Document,
    annotation: pymupdf.Annot,
    description: str,
) -> None:
    """Guarda a descrição exatamente como foi indicada, incluindo vazio."""

    pdf_text = pymupdf.get_pdf_str(description.strip())
    document.xref_set_key(annotation.xref, "FS/Desc", pdf_text)
    document.xref_set_key(annotation.xref, "Contents", pdf_text)


def snapshot_image(document: pymupdf.Document, width: int) -> Image.Image:
    """Renderiza a primeira página de um documento já autenticado."""
    page = document[0]
    scale = width / max(float(page.rect.width), 1.0)
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False, annots=True
    )
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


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
        + (f"{target.width:.8f} 0 0 {target.height:.8f} 0 0 cm\n").encode("ascii")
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
        (f"[{pdf_rect.x0:.8f} {pdf_rect.y0:.8f} {pdf_rect.x1:.8f} {pdf_rect.y1:.8f}]"),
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
        (f"q\n{scale_x:.8f} 0 0 {scale_y:.8f} {translate_x:.8f} {translate_y:.8f} cm\n").encode(
            "ascii"
        )
        + original_stream
        + b"\nQ\n"
    )

    pdf_rect = target * ~page.transformation_matrix
    pdf_rect.normalize()
    document.xref_set_key(
        annotation.xref,
        "Rect",
        (f"[{pdf_rect.x0:.8f} {pdf_rect.y0:.8f} {pdf_rect.x1:.8f} {pdf_rect.y1:.8f}]"),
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
        return float(pymupdf.get_text_length(text, fontname=fontname, fontsize=fontsize))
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
                expanded_words.extend(_split_word_to_width(word, max_width, fontname, fontsize))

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
            icon_rect=rect_tuple(visual_rect),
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
    place_side: str | None = None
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
        icon_rect=rect_tuple(visual_rect),
        label_rect=rect_tuple(label_rect),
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
    # Em alguns documentos file_info devolve o nome UTF-8 como Latin-1.
    # O campo Unicode da especificação do ficheiro é a fonte preferida.
    try:
        kind, unicode_name = annotation.parent.parent.xref_get_key(annotation.xref, "FS/UF")
        if kind == "string" and unicode_name:
            filename = unicode_name
    except (ValueError, RuntimeError, AttributeError):
        pass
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


def attachment_display_text(description: str, filename: str) -> str:
    """Texto de interface para um anexo sem forçar uma descrição no PDF."""

    return description.strip() or filename


def collect_attachment_regions(page: pymupdf.Page) -> list[AttachmentRegion]:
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
            label_xref: int | None = None
            label_rect: pymupdf.Rect | None = None
            if token and token in label_data:
                label_xref, label_rect = label_data[token]
                hit_rect = _union_rect(hit_rect, label_rect)
            regions.append(
                AttachmentRegion(
                    annotation_xref=annotation.xref,
                    icon_rect=rect_tuple(icon_rect),
                    hit_rect=rect_tuple(hit_rect),
                    filename=filename,
                    description=description,
                    label_annotation_xref=label_xref,
                    label_rect=(rect_tuple(label_rect) if label_rect is not None else None),
                )
            )
        except Exception:
            # Uma anotação defeituosa não deve impedir a visualização da página.
            continue

    return regions


def find_attachment_region(
    regions: list[AttachmentRegion],
    display_x: float,
    display_y: float,
    derotation_matrix: pymupdf.Matrix,
) -> AttachmentRegion | None:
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
            matches.append((priority, max(hit_rect.width * hit_rect.height, 0.0), region))

    if not matches:
        return None

    # Dá prioridade ao próprio ícone e, em caso de sobreposição, à menor área.
    matches.sort(key=lambda item: (item[0], item[1]))
    return matches[0][2]


def extract_attachment(page: pymupdf.Page, annotation_xref: int) -> AttachmentPayload:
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


def add_attachment(
    document: pymupdf.Document,
    page_number: int,
    x: float,
    y: float,
    attachment_data: bytes,
    filename: str,
    selected_icon: str,
    selected_size: int,
    description: str = "",
    show_label: bool = True,
    snapshot: Image.Image | None = None,
) -> AddedAttachment:
    """Insere ficheiro e etiqueta como uma operação lógica."""
    description = description.strip()
    use_snapshot = selected_icon == SNAPSHOT_OPTION
    if use_snapshot:
        if snapshot is None or selected_size not in SUPPORTED_SNAPSHOT_SIZES:
            raise ValueError("Miniatura inválida.")
        visual_width = selected_size * SNAPSHOT_POINTS_PER_PIXEL
        visual_height = visual_width * snapshot.height / max(snapshot.width, 1)
    else:
        if selected_icon not in SUPPORTED_ICONS or selected_size not in SUPPORTED_ICON_SIZES:
            raise ValueError("Ícone ou tamanho inválido.")
        visual_width = visual_height = float(selected_size)

    page = document[page_number]
    layout = _calculate_attachment_layout(
        page, x, y, visual_width, visual_height, description, show_label
    )
    pdf_visual_rect = _pdf_rect_from_display_rect(page, pymupdf.Rect(layout.icon_rect))
    attachment_token = uuid.uuid4().hex
    original_xrefs = {ref for ref, *_ in page.annot_xrefs()}
    label_xref = None
    try:
        annotation = page.add_file_annot(
            pdf_visual_rect.tl,
            attachment_data,
            filename,
            ufilename=filename,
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
        _set_attachment_description(document, annotation, description)

        if use_snapshot:
            assert snapshot is not None
            _set_file_attachment_snapshot_appearance(
                document,
                page,
                annotation,
                pdf_visual_rect,
                snapshot,
            )
        else:
            _scale_file_attachment_appearance(
                document,
                page,
                annotation,
                pdf_visual_rect,
            )

        # Consolida a aparência personalizada antes de criar outra anotação.
        page = document.reload_page(page)

        if layout.label_rect is not None:
            label = _add_visible_label_annotation(
                page,
                pymupdf.Rect(layout.label_rect),
                layout.label_text,
                layout.label_font_size,
                attachment_token,
            )
            label_xref = label.xref
            page = document.reload_page(page)

        return AddedAttachment(page_number, attachment_xref, label_xref, filename)
    except Exception:
        # Também remove uma etiqueta criada antes de falhar a atualização.
        for annotation in list(page.annots()):
            if annotation.xref not in original_xrefs:
                page.delete_annot(annotation)
        raise


def remove_attachment(document: pymupdf.Document, added: AddedAttachment) -> None:
    page = document[added.page_number]
    annotation = page.load_annot(added.annotation_xref)
    if added.label_annotation_xref is not None:
        page.delete_annot(page.load_annot(added.label_annotation_xref))
    page.delete_annot(annotation)
    document.reload_page(page)


def update_drag(
    state: AttachmentDragState,
    page_rect: pymupdf.Rect,
    canvas_x: float,
    canvas_y: float,
    zoom: float,
) -> None:
    """Calcula a pré-visualização sem modificar o ficheiro."""
    distance = max(
        abs(canvas_x - state.start_canvas_x),
        abs(canvas_y - state.start_canvas_y),
    )
    if not state.moved and distance < DRAG_START_THRESHOLD_PX:
        return
    state.moved = True
    start_icon = pymupdf.Rect(state.start_icon_rect)
    start_label = (
        pymupdf.Rect(state.start_label_rect) if state.start_label_rect is not None else None
    )
    display_x = canvas_x / zoom
    display_y = canvas_y / zoom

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
        label_rect = _shift_rect(start_label, safe_dx, safe_dy) if start_label is not None else None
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

    state.preview_icon_rect = rect_tuple(icon_rect)
    state.preview_label_rect = rect_tuple(label_rect) if label_rect is not None else None


def commit_drag(document: pymupdf.Document, state: AttachmentDragState) -> None:
    page_number = state.page_number
    page = document.load_page(page_number)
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
            document,
            page,
            annotation,
            new_icon_pdf,
        )
    else:
        annotation.set_rect(new_icon_pdf)

    page = document.reload_page(page)

    if state.label_annotation_xref is not None and state.preview_label_rect is not None:
        label = page.load_annot(state.label_annotation_xref)
        if label is not None:
            label_display = pymupdf.Rect(state.preview_label_rect)
            label_pdf = _pdf_rect_from_display_rect(page, label_display)
            label.set_rect(label_pdf)
            page = document.reload_page(page)


def check_target(source: Path, target: Path) -> None:
    if target.resolve() == source.resolve() or (target.exists() and target.samefile(source)):
        raise ValueError("O original está protegido. Escolha outro nome ou outra pasta.")


def save_copy(document: pymupdf.Document, source: Path, target: Path) -> None:
    """Uma falha de gravação não deve truncar uma cópia anterior."""
    check_target(source, target)
    temporary = target.with_name(f".{uuid.uuid4().hex}.tmp")
    try:
        # Não renumerar xrefs em memória. O histórico de inserções usa-os.
        document.save(str(temporary), garbage=1, deflate=True, encryption=pymupdf.PDF_ENCRYPT_KEEP)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
