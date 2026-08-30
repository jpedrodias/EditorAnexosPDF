#!/usr/bin/env python3
"""Editor local para adicionar PDFs incorporados a um PDF existente.

Funcionamento:
- abre um PDF principal;
- mostra uma página de cada vez;
- um duplo clique na página pede a escolha de outro PDF;
- cria uma anotação PDF do tipo FileAttachment na posicao escolhida;
- guarda uma nova cópia do PDF com o anexo incorporado.

Dependencias:
    python -m pip install PyMuPDF Pillow
"""

from __future__ import annotations

import io
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

try:
    import pymupdf
except ImportError as exc:  # pragma: no cover - apenas para arranque sem dependencia
    raise SystemExit(
        "Falta o PyMuPDF. Instale com: python -m pip install PyMuPDF Pillow"
    ) from exc

try:
    from PIL import Image, ImageTk
except ImportError as exc:  # pragma: no cover - apenas para arranque sem dependencia
    raise SystemExit(
        "Falta o Pillow. Instale com: python -m pip install PyMuPDF Pillow"
    ) from exc


APP_NAME = "Editor de anexos PDF"
SUPPORTED_ICONS = ("Paperclip", "PushPin", "Tag", "Graph")
MIN_ZOOM = 0.25
MAX_ZOOM = 5.0
ZOOM_STEP = 1.20


@dataclass(frozen=True)
class AddedAttachment:
    page_number: int
    annotation_xref: int
    filename: str


class PdfAttachmentEditor(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1120x820")
        self.minsize(760, 560)

        self.doc: Optional[pymupdf.Document] = None
        self.source_path: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.page_number = 0
        self.zoom = 1.25
        self.dirty = False
        self.photo_image: Optional[ImageTk.PhotoImage] = None
        self.rendered_width = 0
        self.rendered_height = 0
        self.undo_stack: list[AddedAttachment] = []

        self.page_text = tk.StringVar(value="Sem PDF aberto")
        self.zoom_text = tk.StringVar(value="125%")
        self.status_text = tk.StringVar(
            value="Abra um PDF. Depois, faça duplo clique no local onde pretende o ícone."
        )
        self.icon_name = tk.StringVar(value="Paperclip")
        self.default_description = tk.StringVar(value="Fluxo")

        self._build_ui()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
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

        self.zoom_out_button = ttk.Button(toolbar, text="-", width=3, command=self.zoom_out)
        self.zoom_out_button.pack(side=tk.LEFT)

        ttk.Label(toolbar, textvariable=self.zoom_text, width=7, anchor=tk.CENTER).pack(
            side=tk.LEFT, padx=3
        )

        self.zoom_in_button = ttk.Button(toolbar, text="+", width=3, command=self.zoom_in)
        self.zoom_in_button.pack(side=tk.LEFT)

        self.fit_button = ttk.Button(toolbar, text="Ajustar largura", command=self.fit_width)
        self.fit_button.pack(side=tk.LEFT, padx=(6, 0))

        options = ttk.Frame(self, padding=(8, 0, 8, 7))
        options.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(options, text="Descrição do anexo:").pack(side=tk.LEFT)
        ttk.Entry(options, textvariable=self.default_description, width=28).pack(
            side=tk.LEFT, padx=(5, 14)
        )

        ttk.Label(options, text="Ícone:").pack(side=tk.LEFT)
        icon_combo = ttk.Combobox(
            options,
            textvariable=self.icon_name,
            values=SUPPORTED_ICONS,
            width=12,
            state="readonly",
        )
        icon_combo.pack(side=tk.LEFT, padx=(5, 14))

        ttk.Label(
            options,
            text="Duplo clique na página para escolher e incorporar outro PDF.",
        ).pack(side=tk.LEFT)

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
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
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

    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-o>", lambda _event: self.open_pdf())
        self.bind_all("<Control-s>", lambda _event: self.save_pdf())
        self.bind_all("<Control-Shift-S>", lambda _event: self.save_pdf_as())
        self.bind_all("<Control-z>", lambda _event: self.undo_last_attachment())
        self.bind_all("<Prior>", lambda _event: self.previous_page())
        self.bind_all("<Next>", lambda _event: self.next_page())
        self.bind_all("<Control-plus>", lambda _event: self.zoom_in())
        self.bind_all("<Control-equal>", lambda _event: self.zoom_in())
        self.bind_all("<Control-minus>", lambda _event: self.zoom_out())

    def _set_status(self, text: str) -> None:
        self.status_text.set(text)
        self.update_idletasks()

    def _update_title(self) -> None:
        filename = self.source_path.name if self.source_path else "sem ficheiro"
        marker = " *" if self.dirty else ""
        self.title(f"{APP_NAME} - {filename}{marker}")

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

            try:
                if self.doc.get_sigflags() > 0:
                    messagebox.showwarning(
                        "Assinaturas digitais",
                        "Este PDF contém ou permite assinaturas digitais. Qualquer edição pode invalidar assinaturas existentes.",
                        parent=self,
                    )
            except Exception:
                # Alguns PDFs danificados podem falhar nesta verificação sem impedir a edição.
                pass

            self.after_idle(self.fit_width)
            self._set_status(
                "PDF aberto. Faça duplo clique no local onde pretende adicionar o anexo."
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

    def _render_current_page(self) -> None:
        if self.doc is None:
            self.canvas.delete("all")
            self.page_text.set("Sem PDF aberto")
            self.rendered_width = 0
            self.rendered_height = 0
            self._update_controls()
            return

        try:
            page = self.doc.load_page(self.page_number)
            matrix = pymupdf.Matrix(self.zoom, self.zoom)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False, annots=True)

            image = Image.frombytes(
                "RGB",
                (pixmap.width, pixmap.height),
                pixmap.samples,
            )
            self.photo_image = ImageTk.PhotoImage(image)

            self.rendered_width = pixmap.width
            self.rendered_height = pixmap.height
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo_image)
            self.canvas.configure(
                scrollregion=(0, 0, self.rendered_width, self.rendered_height)
            )
            self.canvas.xview_moveto(0)
            self.canvas.yview_moveto(0)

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

    def _on_double_click(self, event: tk.Event) -> None:
        if self.doc is None:
            return

        canvas_x = float(self.canvas.canvasx(event.x))
        canvas_y = float(self.canvas.canvasy(event.y))

        if not (0 <= canvas_x < self.rendered_width and 0 <= canvas_y < self.rendered_height):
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

        description = self.default_description.get().strip() or attachment_path.stem

        try:
            attachment_data = attachment_path.read_bytes()
            # Validação simples para evitar incorporar um ficheiro com extensão PDF mas conteúdo inválido.
            with pymupdf.open(stream=attachment_data, filetype="pdf") as validation_doc:
                if len(validation_doc) == 0:
                    raise ValueError("O PDF escolhido não contém páginas.")

            page = self.doc.load_page(self.page_number)

            # O pixmap é apresentado no sistema de coordenadas da página rodada.
            # Os métodos de edição do PyMuPDF recebem coordenadas da página sem rotação.
            # Primeiro definimos o retângulo visual de 18 x 18 pontos no local clicado
            # e depois convertemo-lo para as coordenadas internas da página.
            displayed_x = min(
                max(0.0, canvas_x / self.zoom),
                max(0.0, page.rect.width - 18),
            )
            displayed_y = min(
                max(0.0, canvas_y / self.zoom),
                max(0.0, page.rect.height - 18),
            )
            displayed_rect = pymupdf.Rect(
                displayed_x,
                displayed_y,
                displayed_x + 18,
                displayed_y + 18,
            )
            pdf_rect = displayed_rect * page.derotation_matrix

            annotation = page.add_file_annot(
                pdf_rect.tl,
                attachment_data,
                attachment_path.name,
                ufilename=attachment_path.name,
                desc=description,
                icon=self.icon_name.get(),
            )
            # Garante que o ícone fica exatamente no ponto visual escolhido,
            # incluindo em páginas com rotação de 90, 180 ou 270 graus.
            annotation.set_rect(pdf_rect)
            annotation.set_info(
                title="Anexo PDF",
                subject=description,
                content=description,
            )
            annotation.update()

            added = AddedAttachment(
                page_number=self.page_number,
                annotation_xref=annotation.xref,
                filename=attachment_path.name,
            )
            self.undo_stack.append(added)
            self.dirty = True

            self.doc.reload_page(page)
            self._render_current_page()
            self._set_status(
                f"Anexo incorporado: {attachment_path.name}. Guarde o PDF para concluir."
            )
        except Exception as exc:
            messagebox.showerror(
                "Erro ao incorporar o PDF",
                f"Não foi possível adicionar o anexo.\n\n{exc}",
                parent=self,
            )
        finally:
            self._update_controls()

    def undo_last_attachment(self) -> None:
        if self.doc is None or not self.undo_stack:
            return

        added = self.undo_stack.pop()
        try:
            page = self.doc.load_page(added.page_number)
            annotation = page.load_annot(added.annotation_xref)
            if annotation is None:
                raise ValueError("A anotação já não existe.")
            page.delete_annot(annotation)
            self.doc.reload_page(page)
            self.dirty = True

            if self.page_number != added.page_number:
                self.page_number = added.page_number
            self._render_current_page()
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
            # Se a resolução do caminho falhar, o próprio save apresentará o erro adequado.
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
                "O PDF foi guardado com o ficheiro incorporado.\n\n"
                "Teste-o num leitor de PDF de escritório com suporte para anexos.",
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
        self.page_number -= 1
        self._render_current_page()

    def next_page(self) -> None:
        if self.doc is None or self.page_number >= len(self.doc) - 1:
            return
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
        if event.state & 0x0004:  # Ctrl premido no Windows/Linux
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
        if self.doc is not None:
            self.doc.close()
        self.destroy()


def main() -> int:
    try:
        app = PdfAttachmentEditor()
        app.mainloop()
        return 0
    except tk.TclError as exc:
        print(f"Não foi possível iniciar a interface grafica: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
