import hashlib
import json
import math
import os
import shutil
import sys
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from PIL import Image, ImageOps, ImageTk, UnidentifiedImageError


APP_TITLE = "Catalogador de fotografías"
IMAGE_TYPES = (
    ("Imágenes y archivos web", "*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff *.html *.htm"),
    ("Todos los archivos", "*.*"),
)

CATEGORIES = [
    ("peinado", "Peinado"),
    ("unas_manos", "Uñas de manos"),
    ("unas_pies", "Uñas de pies"),
    ("ropa", "Ropa general"),
    ("parte_arriba", "Parte de arriba"),
    ("parte_abajo", "Parte de abajo"),
    ("fondo", "Fondo"),
    ("pose", "Pose"),
    ("calzado", "Calzado"),
]

ACCESSORY_OPTIONS = [
    ("complementos_cabeza", "Complementos de cabeza"),
    ("complementos_pelo", "Complementos de pelo"),
    ("gafas", "Gafas"),
    ("pendientes", "Pendientes"),
    ("piercing", "Piercing"),
    ("collares", "Collares"),
    ("reloj", "Reloj"),
    ("pulseras", "Pulseras"),
    ("anillos", "Anillos"),
    ("bolsos_rinoneras", "Bolsos y riñoneras"),
    ("cinturones", "Cinturones"),
    ("guantes", "Guantes"),
    ("tobilleras", "Tobilleras"),
    ("medias", "Medias"),
    ("calcetines", "Calcetines"),
    ("tatuaje", "Tatuaje"),
]

MAKEUP_OPTIONS = [
    ("facial_completo", "Facial completo"),
    ("rostro", "Rostro"),
    ("ojos", "Ojos"),
    ("labios", "Labios"),
]

TATTOO_ZONES = {
    "Cabeza": ["Cabeza / cuero cabelludo", "Cara", "Oreja"],
    "Tronco": ["Cuello", "Pecho", "Costillas / lateral", "Espalda", "Abdomen", "Cintura", "Cadera", "Glúteo"],
    "Brazos y manos": ["Hombro", "Brazo superior", "Codo", "Antebrazo", "Muñeca", "Manos", "Dedos de la mano"],
    "Piernas y pies": ["Muslo", "Rodilla", "Pantorrilla", "Tobillo", "Pies", "Dedos de los pies"],
    "Otra zona": ["Otra ubicación"],
}


def safe_name(value):
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in value.strip())
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "sin_especificar"


class PhotoCatalogApp:
    def __init__(self, root):
        self.root = root
        self._modal_dialogs = []
        self.root.bind("<Unmap>", self._minimize_modal_dialogs, add="+")
        self.root.bind("<Map>", self._restore_modal_dialogs, add="+")
        self.root.title(APP_TITLE)
        # Usa el mismo icono de Cambiador tanto en la ventana como en sus diálogos.
        resource_folder = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        icon_path = resource_folder / "icono.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass
        self.root.geometry("1040x740")
        self.root.minsize(850, 620)

        self.files = []
        self.index = 0
        app_folder = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        self.registry_path = app_folder / "fotos_ya_analizadas.json"
        self.legacy_registry_path = app_folder / ".catalogador_registro.json"
        self.crop_registry_path = app_folder / ".catalogador_recortes.json"
        self.destination_config_path = app_folder / ".catalogador_config.json"
        self.visual_hash_path = app_folder / "fotos_hash_visuales.json"
        self.history_reset_marker = app_folder / ".catalogador_historial_limpiado_v1"
        self.reset_old_history_once()
        self.processed_hashes = self.load_registry()
        self.processed_visual_hashes = self.load_visual_registry()
        self.crop_registry = self.load_crop_registry()
        self.destination = self.load_destination(app_folder)
        self.create_catalog_structure()
        self.preview_image = None
        self.preview_source_image = None
        self.preview_zoom = 1.0
        self.preview_pan_x = 0.0
        self.preview_pan_y = 0.0
        self.preview_drag_start = None
        self.preview_image_item = None
        self.preview_fit_scale = 1.0
        self.preview_render_scale = 1.0
        self.preview_crop_mode = False
        self.preview_crop_start = None
        self.preview_crop_rect = None
        self.crop_records = []
        self.category_vars = {}
        self.makeup_vars = {}
        self.accessory_vars = {}
        self.accessory_frame = None
        self.makeup_frame = None
        self.tattoo_frame = None

        self.configure_style()
        self.show_home()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def reset_old_history_once(self):
        """Limpia el historial previo una sola vez tras esta actualización."""
        if self.history_reset_marker.exists():
            return
        for path in (
            self.registry_path,
            self.legacy_registry_path,
            self.crop_registry_path,
            self.visual_hash_path,
        ):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            self.history_reset_marker.write_text(
                "Historial anterior limpiado.\n",
                encoding="utf-8",
            )
        except OSError:
            pass

    def load_registry(self):
        """Carga las huellas SHA-256 de las fotografías ya procesadas."""
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return {str(value) for value in data}
        except (OSError, json.JSONDecodeError):
            pass
        return set()

    def load_visual_registry(self):
        try:
            data = json.loads(self.visual_hash_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return {str(value) for value in data}
        except (OSError, json.JSONDecodeError):
            pass
        return set()

    def save_visual_registry(self):
        temporary = self.visual_hash_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(sorted(self.processed_visual_hashes), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.visual_hash_path)

    def save_registry(self):
        """Guarda las huellas SHA-256 de las fotografías procesadas."""
        temporary = self.registry_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(sorted(self.processed_hashes), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.registry_path)

    def load_crop_registry(self):
        try:
            data = json.loads(self.crop_registry_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def load_destination(self, app_folder):
        """Recupera la última carpeta elegida, aunque ya existiera antes de la app."""
        try:
            data = json.loads(self.destination_config_path.read_text(encoding="utf-8"))
            saved = data.get("destination") if isinstance(data, dict) else None
            if saved:
                return Path(saved).expanduser()
        except (OSError, json.JSONDecodeError, TypeError):
            pass
        return app_folder / "Repositorio de fotos"

    def save_destination(self):
        """Guarda la ruta elegida para reutilizarla tras cerrar o actualizar la app."""
        self.destination_config_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.destination_config_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps({"destination": str(self.destination.resolve())}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.destination_config_path)

    def save_crop_registry(self):
        temporary = self.crop_registry_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.crop_registry, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.crop_registry_path)

    def build_date(self):
        target = Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__)
        try:
            return datetime.fromtimestamp(target.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
        except OSError:
            return "No disponible"

    @staticmethod
    def photo_hash(path):
        digest = hashlib.sha256()
        with path.open("rb") as photo:
            for chunk in iter(lambda: photo.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def photo_visual_hash(path):
        """Huella perceptual resistente a cambios moderados de tamaño y compresión."""
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("L").resize((32, 32), Image.Resampling.LANCZOS)
            pixels = list(image.getdata())
        size = 32
        coefficients = []
        for v in range(8):
            for u in range(8):
                total = 0.0
                for y in range(size):
                    cy = math.cos((2 * y + 1) * v * math.pi / (2 * size))
                    row = y * size
                    for x in range(size):
                        total += pixels[row + x] * math.cos((2 * x + 1) * u * math.pi / (2 * size)) * cy
                coefficients.append(total)
        middle = sorted(coefficients[1:])[len(coefficients[1:]) // 2]
        return "".join("1" if value > middle else "0" for value in coefficients[1:])

    @staticmethod
    def visual_hash_distance(first, second):
        return sum(a != b for a, b in zip(first, second))

    def matches_processed_visual(self, visual_hash):
        return any(self.visual_hash_distance(visual_hash, known) <= 5 for known in self.processed_visual_hashes)

    def mark_processed(self, path, crop_records=None):
        fingerprint = self.photo_hash(path)
        self.processed_hashes.add(fingerprint)
        try:
            self.processed_visual_hashes.add(self.photo_visual_hash(path))
            self.save_visual_registry()
        except (OSError, ValueError):
            pass
        self.crop_registry[fingerprint] = {
            "records": [
                {
                    "box": list(record["box"]),
                    "label": record["label"],
                    "folder": str(record["folder"]),
                    "exact": bool(record.get("exact", False)),
                }
                for record in (crop_records or [])
            ]
        }
        self.save_registry()
        self.save_crop_registry()

    def create_catalog_structure(self):
        """Prepara todas las carpetas del catálogo desde la primera apertura."""
        self.destination.mkdir(parents=True, exist_ok=True)
        for key, _label in CATEGORIES:
            (self.destination / key).mkdir(parents=True, exist_ok=True)

        for key, _label in ACCESSORY_OPTIONS:
            (self.destination / "accesorios" / key).mkdir(parents=True, exist_ok=True)

        for key, _label in MAKEUP_OPTIONS:
            (self.destination / "maquillaje" / key).mkdir(parents=True, exist_ok=True)

        for zone, locations in TATTOO_ZONES.items():
            for location in locations:
                (self.destination / "tatuajes" / safe_name(zone) / safe_name(location)).mkdir(
                    parents=True, exist_ok=True
                )

    def configure_style(self):
        self.root.configure(bg="#f3f5f8")
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f3f5f8")
        style.configure("Panel.TFrame", background="#ffffff")
        style.configure("TLabel", background="#f3f5f8", foreground="#202938", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"), foreground="#172033")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground="#667085")
        style.configure("PanelTitle.TLabel", background="#ffffff", font=("Segoe UI", 12, "bold"))
        style.configure("TCheckbutton", background="#ffffff", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 10))
        style.configure("TCombobox", padding=5)

    def clear(self):
        self.root.unbind_all("<MouseWheel>")
        for child in self.root.winfo_children():
            child.destroy()

    def show_home(self):
        self.clear()
        outer = ttk.Frame(self.root, padding=34)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Catalogador de fotografías", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Importa varias imágenes y clasifícalas una a una en sus carpetas.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(5, 24))

        panel = ttk.Frame(outer, style="Panel.TFrame", padding=28)
        panel.pack(fill="x", pady=(0, 18))
        ttk.Label(panel, text="1. Elige las fotografías", style="PanelTitle.TLabel").pack(anchor="w")
        ttk.Label(
            panel,
            text="Puedes seleccionar muchas imágenes de una sola vez. Después las revisarás individualmente.",
            background="#ffffff",
            foreground="#667085",
            wraplength=780,
        ).pack(anchor="w", pady=(7, 16))
        import_buttons = ttk.Frame(panel, style="Panel.TFrame")
        import_buttons.pack(anchor="w")
        ttk.Button(import_buttons, text="Elegir archivos sueltos", style="Primary.TButton",
                   command=self.choose_photos).pack(side="left", padx=(0, 8))
        ttk.Button(import_buttons, text="Elegir una carpeta",
                   command=self.choose_folder).pack(side="left")
        ttk.Button(panel, text="Consultar recortes",
                   command=self.consult_crops).pack(anchor="w", pady=(12, 0))

        dest_panel = ttk.Frame(outer, style="Panel.TFrame", padding=28)
        dest_panel.pack(fill="x")
        ttk.Label(dest_panel, text="Carpeta de recortes:", style="PanelTitle.TLabel").pack(anchor="w")
        self.destination_path_label = ttk.Label(
            dest_panel, text=str(self.destination), background="#ffffff",
            foreground="#667085", wraplength=850,
        )
        self.destination_path_label.pack(anchor="w", pady=(5, 0))
        crop_folder_buttons = ttk.Frame(dest_panel, style="Panel.TFrame")
        crop_folder_buttons.pack(anchor="w", pady=(12, 0))
        ttk.Button(
            crop_folder_buttons,
            text="Seleccionar",
            command=self.choose_destination,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            crop_folder_buttons,
            text="Abrir",
            command=self.open_destination,
        ).pack(side="left")

        ttk.Label(
            outer,
            text="Tus originales siempre se conservan. La aplicación trabaja haciendo copias.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(22, 0))
        ttk.Label(
            outer,
            text=f"Versión: Catalogador 1.03  ·  Fecha de última compilación: {self.build_date()}",
            style="Subtitle.TLabel",
        ).pack(anchor="w", side="bottom", pady=(18, 0))

    def choose_destination(self):
        selected = filedialog.askdirectory(title="Elige la carpeta donde guardar los recortes y las copias")
        if selected:
            previous_destination = self.destination
            self.destination = Path(selected)
            try:
                self.create_catalog_structure()
                self.save_destination()
                self.destination_path_label.configure(text=str(self.destination))
            except OSError as exc:
                self.destination = previous_destination
                messagebox.showerror("No se pudo preparar la carpeta", str(exc))
                return

    def open_destination(self):
        try:
            self.destination.mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.destination))
        except OSError as exc:
            messagebox.showerror("No se pudo abrir la carpeta", str(exc))

    def choose_photos(self):
        selected = filedialog.askopenfilenames(title="Selecciona uno o varios archivos", filetypes=IMAGE_TYPES)
        if selected:
            self.process_selected_paths([Path(p) for p in selected])

    def choose_folder(self):
        selected = filedialog.askdirectory(title="Selecciona una carpeta con fotografías")
        if not selected:
            return
        # No filtrar por extensión: algunos archivos que contienen imágenes
        # aparecen en Windows como documentos HTML de Chrome.
        paths = sorted(
            (p for p in Path(selected).rglob("*") if p.is_file()),
            key=lambda p: str(p).lower(),
        )
        self.process_selected_paths(paths)

    @staticmethod
    def image_rejection_reason(path):
        """Devuelve el motivo concreto por el que un archivo no se puede abrir como imagen."""
        try:
            with Image.open(path) as image:
                image.verify()
            return None
        except UnidentifiedImageError:
            return (
                "Formato no reconocido: el contenido no parece ser una imagen válida. "
                "Si Windows lo muestra como documento HTML de Chrome, puede ser una página "
                "web y no el archivo de imagen en sí."
            )
        except PermissionError:
            return "Acceso denegado: no hay permiso para leer este archivo."
        except FileNotFoundError:
            return "El archivo ha desaparecido o ya no está disponible."
        except OSError as exc:
            detail = str(exc).strip() or exc.__class__.__name__
            return f"Error de lectura o imagen dañada: {detail}"
        except Exception as exc:
            detail = str(exc).strip() or exc.__class__.__name__
            return f"Error inesperado ({exc.__class__.__name__}): {detail}"

    @staticmethod
    def is_readable_image(path):
        return PhotoCatalogApp.image_rejection_reason(path) is None

    def process_selected_paths(self, paths):
        candidates = [Path(p) for p in paths if Path(p).is_file()]
        valid, rejected = [], []
        for path in candidates:
            reason = self.image_rejection_reason(path)
            if reason is None:
                valid.append(path)
            else:
                rejected.append((path, reason))

        if not valid:
            messagebox.showwarning(
                "Sin fotografías válidas",
                f"No se han encontrado imágenes que Catalogador pueda abrir.\n"
                f"Archivos revisados: {len(candidates)}\n"
                f"Archivos descartados: {len(rejected)}",
            )
            if rejected and messagebox.askyesno(
                "Ver detalles", "¿Quieres ver los nombres y los motivos de los archivos descartados?"
            ):
                lines = ["ARCHIVOS DESCARTADOS Y MOTIVO:"]
                lines.extend(f"\n{path.name}\n  Motivo: {reason}" for path, reason in rejected)
                self.show_import_details("\n".join(lines))
            return

        recognized_paths = []
        hash_errors = []
        for path in valid:
            try:
                # Solo una coincidencia SHA-256 exacta permite marcar una foto
                # como ya procesada. El parecido visual no demuestra que sea la misma foto.
                if self.photo_hash(path) in self.processed_hashes:
                    recognized_paths.append(path)
            except (OSError, ValueError) as exc:
                hash_errors.append((path, f"No se pudo calcular la huella de imagen: {exc}"))

        for path, reason in hash_errors:
            rejected.append((path, reason))
            if path in valid:
                valid.remove(path)

        redo_recognized = False
        if recognized_paths:
            redo_recognized = messagebox.askyesno(
                "Fotografías reconocidas",
                f"He reconocido {len(recognized_paths)} fotografía(s) que ya habías procesado.\n\n¿Quieres volver a catalogarlas?",
            )

        pending, already_processed, duplicate_pairs = [], [], []
        seen_exact = {}
        for path in valid:
            try:
                fingerprint = self.photo_hash(path)
            except (OSError, ValueError) as exc:
                rejected.append((path, f"No se pudo leer o analizar la imagen: {exc}"))
                continue

            # Duplicado significa archivo idéntico byte a byte, aunque tenga otro nombre.
            # No usamos la huella perceptual: confundía fotos distintas pero parecidas.
            matching_original = seen_exact.get(fingerprint)
            if matching_original is not None:
                duplicate_pairs.append((matching_original, path))
                continue

            seen_exact[fingerprint] = path

            if fingerprint in self.processed_hashes and not redo_recognized:
                already_processed.append(path)
                continue
            pending.append(path)

        summary = (
            f"Archivos revisados: {len(candidates)}\n"
            f"Fotografías válidas: {len(valid)}\n"
            f"Nuevas para catalogar: {len(pending)}\n"
            f"Ya analizadas: {len(already_processed)}\n"
            f"Duplicadas en la selección: {len(duplicate_pairs)}\n"
            f"Descartadas con motivo: {len(rejected)}"
        )
        messagebox.showinfo("Resumen de importación", summary)

        if messagebox.askyesno(
            "Detalles de la importación",
            "¿Quieres ver los nombres de cada grupo y comprobar las parejas de duplicados?",
        ):
            detail_lines = []
            for title, items in [
                ("Nuevas para catalogar", pending),
                ("Ya analizadas anteriormente", already_processed),
            ]:
                detail_lines.append(f"{title} ({len(items)}):")
                detail_lines.extend(f"  • {path.name}" for path in items)
                detail_lines.append("")

            detail_lines.append(f"DUPLICADOS EN ESTA SELECCIÓN ({len(duplicate_pairs)}):")
            if duplicate_pairs:
                for original, copy in duplicate_pairs:
                    detail_lines.append(f"ORIGINAL: {original.name}")
                    detail_lines.append(f"  Copia encontrada: {copy.name}")
                    detail_lines.append("")
            else:
                detail_lines.append("No se han encontrado parejas duplicadas.")
                detail_lines.append("")

            detail_lines.append(f"ARCHIVOS DESCARTADOS ({len(rejected)}):")
            if rejected:
                for path, reason in rejected:
                    detail_lines.append(path.name)
                    detail_lines.append(f"  Motivo: {reason}")
                    detail_lines.append("")
            else:
                detail_lines.append("No hay archivos descartados.")

            self.show_import_details("\n".join(detail_lines))

        if not pending:
            messagebox.showinfo(
                "Sin fotografías nuevas",
                "Todas las fotografías seleccionadas ya estaban procesadas, duplicadas o no se pudieron leer.",
            )
            return

        self.files, self.index = pending, 0
        self.show_catalog()

    def _register_modal_dialog(self, dialog):
        """Keep modal child windows recoverable when Windows restores the main app."""
        self._modal_dialogs = [item for item in self._modal_dialogs if item.winfo_exists()]
        self._modal_dialogs.append(dialog)
        dialog.bind("<Destroy>", lambda _event, item=dialog: self._forget_modal_dialog(item), add="+")

    def _forget_modal_dialog(self, dialog):
        self._modal_dialogs = [item for item in self._modal_dialogs if item is not dialog and item.winfo_exists()]

    def _restore_modal_dialogs(self, _event=None):
        # Windows can minimize the owner while leaving a grabbed Toplevel hidden.
        # When the owner is mapped again, explicitly restore the active modal child.
        def restore():
            active = [item for item in self._modal_dialogs if item.winfo_exists()]
            self._modal_dialogs = active
            if not active or self.root.state() == "iconic":
                return
            dialog = active[-1]
            try:
                if dialog.state() in ("iconic", "withdrawn"):
                    dialog.deiconify()
                dialog.lift()
                dialog.grab_set()
            except tk.TclError:
                pass
        self.root.after_idle(restore)

    def show_import_details(self, details):
        window = tk.Toplevel(self.root)
        window.title("Detalles de la importación")
        window.geometry("700x520")
        window.minsize(480, 320)
        window.transient(self.root)
        self._register_modal_dialog(window)

        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        text_frame = ttk.Frame(frame)
        text_frame.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(text_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        text = tk.Text(text_frame, wrap="none", yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=text.yview)
        text.insert("1.0", details)
        text.configure(state="disabled")

        ttk.Button(frame, text="Cerrar", command=window.destroy).pack(anchor="e", pady=(10, 0))
        window.grab_set()
        self.root.wait_window(window)

    def consult_crops(self):
        selected = filedialog.askopenfilename(title="Selecciona la fotografía que quieres consultar", filetypes=IMAGE_TYPES)
        if not selected:
            return
        path = Path(selected)
        try:
            fingerprint = self.photo_hash(path)
        except OSError as exc:
            messagebox.showerror("No se pudo leer la fotografía", str(exc))
            return
        if fingerprint not in self.processed_hashes:
            if messagebox.askyesno(
                "Fotografía no analizada",
                "Esta fotografía todavía no está analizada. ¿Quieres analizarla ahora?",
            ):
                self.files, self.index = [path], 0
                self.show_catalog()
            return
        entry = self.crop_registry.get(fingerprint, {})
        records = entry.get("records", []) if isinstance(entry, dict) else []
        self.show_crop_review(path, records, allow_edit=False)

    def show_crop_review(self, photo_path, records, allow_edit):
        try:
            with Image.open(photo_path) as source:
                image = ImageOps.exif_transpose(source).convert("RGB").copy()
        except Exception as exc:
            messagebox.showerror("No se pudo abrir la fotografía", str(exc))
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Consultar recortes")
        dialog.transient(self.root)
        self._register_modal_dialog(dialog)
        dialog.geometry("1000x720")
        dialog.minsize(720, 520)
        dialog.configure(bg="#f3f5f8")

        outer = ttk.Frame(dialog, padding=16)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Consultar recortes", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text=photo_path.name, style="Subtitle.TLabel").pack(side="right")

        # La leyenda muestra las etiquetas reales, sin numerar recortes.
        # Los recortes del mismo tipo comparten color; los accesorios usan
        # un único color común para todas sus subcategorías.
        content = ttk.Frame(outer)
        content.pack(fill="both", expand=True)
        canvas = tk.Canvas(content, bg="#eef1f5", highlightthickness=0)
        canvas.pack(side="left", fill="both", expand=True)
        legend = ttk.Frame(content, padding=(14, 8), style="Panel.TFrame")
        legend.pack(side="right", fill="y", padx=(10, 0))
        ttk.Label(legend, text="Recortes", style="PanelTitle.TLabel").pack(anchor="w", pady=(0, 8))

        colors = [
            "#b42318", "#175cd3", "#027a48", "#7a5af8", "#c11574",
            "#b54708", "#026aa2", "#6941c6", "#087e8b", "#9e165f",
        ]
        prepared = []
        type_colors = {}
        legend_items = []
        seen_legend = set()
        for record in records:
            label = record.get("label", "Recorte")
            color_key = "Accesorios" if label.startswith("Accesorios /") else label
            if color_key not in type_colors:
                type_colors[color_key] = colors[len(type_colors) % len(colors)]
            color = type_colors[color_key]
            prepared.append((record, label, color))
            legend_key = (color_key, label)
            if legend_key not in seen_legend:
                seen_legend.add(legend_key)
                legend_items.append((label, color))

        for display_label, color in legend_items:
            item = ttk.Frame(legend, style="Panel.TFrame")
            item.pack(fill="x", anchor="w", pady=3)
            color_mark = tk.Label(
                item, text=" ", width=2, bg=color, fg="#ffffff",
                padx=3, pady=2
            )
            color_mark.pack(side="left", padx=(0, 7))
            ttk.Label(
                item, text=display_label, style="Panel.TLabel",
                wraplength=170, justify="left"
            ).pack(side="left", fill="x", expand=True)

        photo_ref = {"image": None}

        def render(_event=None):
            cw, ch = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
            scale = max(0.001, min((cw - 24) / image.width, (ch - 24) / image.height))
            shown = image.resize(
                (max(1, int(image.width * scale)), max(1, int(image.height * scale))),
                Image.Resampling.LANCZOS,
            )
            photo_ref["image"] = ImageTk.PhotoImage(shown)
            canvas.delete("all")
            left, top = (cw - shown.width) / 2, (ch - shown.height) / 2
            canvas.create_image(left, top, image=photo_ref["image"], anchor="nw")

            for record, _display_label, color in prepared:
                try:
                    x0, y0, x1, y1 = record["box"]
                    x0, y0, x1, y1 = (
                        left + x0 * scale, top + y0 * scale,
                        left + x1 * scale, top + y1 * scale,
                    )
                    canvas.create_rectangle(x0, y0, x1, y1, outline=color, width=3)
                except (KeyError, TypeError, ValueError):
                    continue

        canvas.bind("<Configure>", render)
        if not records:
            ttk.Label(
                outer,
                text="Esta fotografía está analizada, pero no tiene recortes guardados.",
                style="Subtitle.TLabel",
            ).pack(anchor="w", pady=(8, 0))

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(10, 0))
        button_text = "Volver al modo edición" if allow_edit else "Volver al menú principal"
        def close_review():
            # Release the modal grab explicitly before destroying the child window.
            try:
                if dialog.grab_current() is dialog:
                    dialog.grab_release()
            except tk.TclError:
                pass
            try:
                if dialog.winfo_exists():
                    dialog.destroy()
            except tk.TclError:
                pass

        ttk.Button(
            footer, text=button_text, command=close_review, style="Primary.TButton"
        ).pack(side="right")

        dialog.protocol("WM_DELETE_WINDOW", close_review)
        dialog.grab_set()
        # This dialog does not return a value to its caller. Keep the normal
        # Tk mainloop running instead of opening a nested wait_window loop.


    def show_catalog(self):
        self.clear()
        self.category_vars = {}
        self.makeup_vars = {}
        self.accessory_vars = {}

        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)

        top = ttk.Frame(outer)
        top.pack(fill="x", pady=(0, 12))
        ttk.Label(top, text="Catalogar fotografías", style="Title.TLabel").pack(side="left")
        self.progress_label = ttk.Label(top, text="", style="Subtitle.TLabel")
        self.progress_label.pack(side="right", padx=4)

        # Anclar las acciones abajo antes de crear el contenido central:
        # así el botón principal permanece visible incluso con escalado de Windows.
        buttons = ttk.Frame(outer)
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Cancelar cola", command=self.cancel_queue).pack(side="left")
        ttk.Label(
            buttons,
            text="Ruleta: zoom · Arrastra: mover · Marca recorte para seleccionar un detalle",
            style="Subtitle.TLabel",
            wraplength=560,
            justify="left",
        ).pack(side="left", fill="x", expand=True, padx=(12, 12))
        ttk.Button(buttons, text="Descartar foto", command=self.discard_current).pack(side="right", padx=(0, 8))
        ttk.Button(
            buttons,
            text="Catalogar y siguiente",
            style="Primary.TButton",
            command=self.catalog_current,
        ).pack(side="right")

        self.status_label = ttk.Label(outer, text="", style="Subtitle.TLabel")
        self.status_label.pack(side="bottom", anchor="w", pady=(10, 4))

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)

        preview_panel = ttk.Frame(body, style="Panel.TFrame", padding=14)
        preview_panel.pack(side="left", fill="both", expand=True, padx=(0, 12))
        # Encabezado: título a la izquierda y botón de recorte centrado.
        preview_header = ttk.Frame(preview_panel, style="Panel.TFrame")
        preview_header.pack(fill="x")
        preview_header.columnconfigure(0, weight=1)
        preview_header.columnconfigure(1, weight=0)
        preview_header.columnconfigure(2, weight=1)
        ttk.Label(preview_header, text="Fotografía actual", style="PanelTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.crop_mode_button = ttk.Button(
            preview_header, text="Marcar recorte", command=self.toggle_crop_mode
        )
        self.crop_mode_button.grid(row=0, column=1, padx=8)
        ttk.Frame(preview_header, style="Panel.TFrame").grid(row=0, column=2, sticky="ew")
        self.filename_label = ttk.Label(
            preview_panel, text="", background="#ffffff", foreground="#667085", wraplength=440
        )
        self.filename_label.pack(anchor="w", pady=(5, 6))

        self.preview_canvas = tk.Canvas(
            preview_panel, background="#eef1f5", highlightthickness=0, cursor="fleur"
        )
        self.preview_canvas.pack(fill="both", expand=True, pady=(0, 2))
        self.preview_canvas.bind("<Configure>", self.render_preview)
        self.preview_canvas.bind("<MouseWheel>", self.zoom_preview)
        self.preview_canvas.bind("<Button-4>", lambda event: self.zoom_preview_step(1, event.x, event.y))
        self.preview_canvas.bind("<Button-5>", lambda event: self.zoom_preview_step(-1, event.x, event.y))
        self.preview_canvas.bind("<ButtonPress-1>", self.start_preview_drag)
        self.preview_canvas.bind("<B1-Motion>", self.drag_preview)
        self.preview_canvas.bind("<ButtonRelease-1>", self.finish_preview_drag)

        categories_panel = ttk.Frame(body, style="Panel.TFrame", padding=14)
        categories_panel.pack(side="right", fill="y")
        ttk.Label(categories_panel, text="¿A qué categorías pertenece?", style="PanelTitle.TLabel").pack(anchor="w", pady=(0, 8))

        # La lista de categorías tiene desplazamiento propio para que los
        # desplegables largos no empujen ni tapen las opciones inferiores.
        category_area = ttk.Frame(categories_panel, style="Panel.TFrame")
        category_area.pack(fill="both", expand=True)

        self.category_canvas = tk.Canvas(
            category_area, background="#ffffff", highlightthickness=0, width=270
        )
        category_scrollbar = ttk.Scrollbar(
            category_area, orient="vertical", command=self.category_canvas.yview
        )
        self.category_canvas.configure(yscrollcommand=category_scrollbar.set)
        category_scrollbar.pack(side="right", fill="y")
        self.category_canvas.pack(side="left", fill="both", expand=True)

        self.category_container = ttk.Frame(self.category_canvas, style="Panel.TFrame")
        self.category_window = self.category_canvas.create_window(
            (0, 0), window=self.category_container, anchor="nw"
        )
        self.category_container.bind(
            "<Configure>",
            lambda _event: self.category_canvas.configure(
                scrollregion=self.category_canvas.bbox("all")
            ),
        )
        self.category_canvas.bind(
            "<Configure>",
            lambda event: self.category_canvas.itemconfigure(
                self.category_window, width=event.width
            ),
        )
        self.root.bind_all("<MouseWheel>", self.handle_category_mousewheel)


        self.crop_list_label = ttk.Label(categories_panel, text="Recortes: 0", background="#ffffff", foreground="#667085")
        self.crop_list_label.pack(anchor="w", pady=(0, 4))
        self.crop_counts_label = ttk.Label(categories_panel, text="Todavía no hay recortes",
                                            background="#ffffff", foreground="#475467", justify="left")
        self.crop_counts_label.pack(anchor="w", pady=(0, 8))
        ttk.Button(categories_panel, text="Consultar recortes",
                   command=lambda: self.show_crop_review(self.files[self.index], self.crop_records, True)
                   ).pack(anchor="w", pady=(0, 6))
        ttk.Button(categories_panel, text="Deshacer último recorte",
                   command=self.undo_crop).pack(anchor="w", pady=(0, 8))

        for key, label in CATEGORIES:
            var = tk.BooleanVar(value=False)
            self.category_vars[key] = var
            ttk.Checkbutton(self.category_container, text=label, variable=var).pack(anchor="w", pady=2)

        makeup_var = tk.BooleanVar(value=False)
        self.category_vars["maquillaje"] = makeup_var
        ttk.Checkbutton(
            self.category_container,
            text="Maquillaje",
            variable=makeup_var,
            command=self.toggle_makeup,
        ).pack(anchor="w", pady=(2, 0))

        self.makeup_frame = ttk.Frame(self.category_container, style="Panel.TFrame", padding=(18, 2, 0, 4))
        ttk.Label(self.makeup_frame, text="Tipo de maquillaje", background="#ffffff", foreground="#667085").pack(anchor="w")
        for key, label in MAKEUP_OPTIONS:
            var = tk.BooleanVar(value=False)
            self.makeup_vars[key] = var
            ttk.Checkbutton(
                self.makeup_frame,
                text=label,
                variable=var,
                command=lambda selected=key: self.makeup_changed(selected),
            ).pack(anchor="w", pady=1)

        accessory_var = tk.BooleanVar(value=False)
        self.category_vars["accesorios"] = accessory_var
        ttk.Checkbutton(
            self.category_container,
            text="Accesorios",
            variable=accessory_var,
            command=self.toggle_accessories,
        ).pack(anchor="w", pady=(4, 0))

        self.accessory_frame = ttk.Frame(self.category_container, style="Panel.TFrame", padding=(18, 2, 0, 4))
        for key, label in ACCESSORY_OPTIONS:
            var = tk.BooleanVar(value=False)
            self.accessory_vars[key] = var
            ttk.Checkbutton(self.accessory_frame, text=label, variable=var).pack(anchor="w", pady=1)

        tattoo_var = tk.BooleanVar(value=False)
        self.category_vars["tatuajes"] = tattoo_var
        ttk.Checkbutton(
            self.category_container,
            text="Tatuajes",
            variable=tattoo_var,
            command=self.toggle_tattoo,
        ).pack(anchor="w", pady=(4, 0))

        self.tattoo_frame = ttk.Frame(self.category_container, style="Panel.TFrame", padding=(18, 4, 0, 4))
        ttk.Label(self.tattoo_frame, text="Zona corporal", background="#ffffff", foreground="#667085").pack(anchor="w")
        self.tattoo_zone = tk.StringVar()
        self.tattoo_zone_combo = ttk.Combobox(
            self.tattoo_frame, textvariable=self.tattoo_zone, values=list(TATTOO_ZONES), state="readonly", width=22
        )
        self.tattoo_zone_combo.pack(anchor="w", pady=(3, 7))
        self.tattoo_zone_combo.bind("<<ComboboxSelected>>", self.update_tattoo_locations)
        ttk.Label(self.tattoo_frame, text="Lugar concreto", background="#ffffff", foreground="#667085").pack(anchor="w")
        self.tattoo_location = tk.StringVar()
        self.tattoo_location_combo = ttk.Combobox(
            self.tattoo_frame, textvariable=self.tattoo_location, values=[], state="readonly", width=22
        )
        self.tattoo_location_combo.pack(anchor="w", pady=(3, 0))

        self.load_current_photo()

    def handle_category_mousewheel(self, event):
        """Desplaza el panel de categorías solo cuando la ruleta se usa allí."""
        if not self.category_canvas.winfo_exists():
            return None

        widget = event.widget
        while widget is not None:
            if widget == self.category_canvas:
                delta = int(-event.delta / 120)
                if delta == 0 and event.delta:
                    delta = -1 if event.delta > 0 else 1
                self.category_canvas.yview_scroll(delta, "units")
                return "break"
            widget = getattr(widget, "master", None)

        # En desplegables y otros controles, deja que Tk gestione la ruleta
        # y no muevas la lista de categorías de la derecha.
        return None

    def toggle_accessories(self):
        if self.category_vars["accesorios"].get():
            self.accessory_frame.pack(fill="x", anchor="w")
        else:
            # Ocultar el desplegable sin borrar las subcategorías elegidas.
            # Así, al volver a marcar Accesorios, se conserva la selección.
            self.accessory_frame.pack_forget()

    def toggle_makeup(self):
        if self.category_vars["maquillaje"].get():
            self.makeup_frame.pack(fill="x", anchor="w")
        else:
            self.makeup_frame.pack_forget()
            for var in self.makeup_vars.values():
                var.set(False)

    def makeup_changed(self, selected):
        if selected == "facial_completo" and self.makeup_vars[selected].get():
            for key in ("rostro", "ojos", "labios"):
                self.makeup_vars[key].set(False)
        elif selected in ("rostro", "ojos", "labios") and self.makeup_vars[selected].get():
            self.makeup_vars["facial_completo"].set(False)

    def toggle_tattoo(self):
        # Los tatuajes se guardan en una única categoría, sin pedir ubicación.
        self.tattoo_frame.pack_forget()
        self.tattoo_zone.set("")
        self.tattoo_location.set("")
        self.tattoo_location_combo.configure(values=[])

    def update_tattoo_locations(self, _event=None):
        zone = self.tattoo_zone.get()
        locations = TATTOO_ZONES.get(zone, [])
        self.tattoo_location_combo.configure(values=locations)
        self.tattoo_location.set("")

    def zoom_preview(self, event):
        if event.delta:
            self.zoom_preview_step(1 if event.delta > 0 else -1, event.x, event.y)
        return "break"

    def zoom_preview_step(self, direction, mouse_x=None, mouse_y=None):
        if self.preview_source_image is None:
            return
        canvas = self.preview_canvas
        center_x = canvas.winfo_width() / 2
        center_y = canvas.winfo_height() / 2
        mouse_x = center_x if mouse_x is None else mouse_x
        mouse_y = center_y if mouse_y is None else mouse_y

        old_zoom = self.preview_zoom
        new_zoom = max(0.25, min(6.0, old_zoom * (1.2 if direction > 0 else 1 / 1.2)))
        if new_zoom == old_zoom:
            return

        scale = self.preview_render_scale
        old_width = self.preview_source_image.width * scale
        old_height = self.preview_source_image.height * scale
        old_left = (canvas.winfo_width() - old_width) / 2 + self.preview_pan_x
        old_top = (canvas.winfo_height() - old_height) / 2 + self.preview_pan_y
        image_x = (mouse_x - old_left) / scale
        image_y = (mouse_y - old_top) / scale

        fit = self.preview_fit_scale
        new_scale = fit * new_zoom
        new_width = self.preview_source_image.width * new_scale
        new_height = self.preview_source_image.height * new_scale
        new_left = mouse_x - image_x * new_scale
        new_top = mouse_y - image_y * new_scale
        self.preview_zoom = new_zoom
        self.preview_pan_x = new_left - (canvas.winfo_width() - new_width) / 2
        self.preview_pan_y = new_top - (canvas.winfo_height() - new_height) / 2
        self.render_preview()

    def toggle_crop_mode(self):
        self.preview_crop_mode = not self.preview_crop_mode
        self.preview_canvas.configure(cursor="crosshair" if self.preview_crop_mode else "fleur")
        self.crop_mode_button.configure(text="Terminar recorte" if self.preview_crop_mode else "Marcar recorte")
        self.preview_drag_start = None
        self.preview_crop_start = None
        if not self.preview_crop_mode and self.preview_crop_rect is not None:
            self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = None

    def stop_crop_mode(self):
        """Sale del modo de dibujar para permitir zoom y desplazamiento."""
        self.preview_crop_mode = False
        self.preview_crop_start = None
        self.preview_drag_start = None
        self.preview_canvas.configure(cursor="fleur")
        self.crop_mode_button.configure(text="Marcar recorte")
        if self.preview_crop_rect is not None:
            self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = None

    def apply_crop_category_selection(self, relative_folder):
        """Marca en el panel la categoría que acaba de asignarse al recorte."""
        parts = Path(relative_folder).parts
        if not parts:
            return
        category = parts[0]
        if category in self.category_vars and category not in ("accesorios", "maquillaje", "tatuajes"):
            self.category_vars[category].set(True)
        elif category == "accesorios" and len(parts) >= 2:
            self.category_vars["accesorios"].set(True)
            self.accessory_vars[parts[1]].set(True)
            self.accessory_frame.pack(fill="x", anchor="w")
        elif category == "maquillaje" and len(parts) >= 2:
            self.category_vars["maquillaje"].set(True)
            self.makeup_vars[parts[1]].set(True)
            if parts[1] == "facial_completo":
                for key in ("rostro", "ojos", "labios"):
                    self.makeup_vars[key].set(False)
            else:
                self.makeup_vars["facial_completo"].set(False)
            self.makeup_frame.pack(fill="x", anchor="w")
        elif category == "tatuajes":
            self.category_vars["tatuajes"].set(True)
            self.tattoo_frame.pack_forget()

    def start_preview_drag(self, event):
        if self.preview_crop_mode:
            self.preview_crop_start = (event.x, event.y)
            if self.preview_crop_rect is not None:
                self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = self.preview_canvas.create_rectangle(
                event.x, event.y, event.x, event.y, outline="#e63946", width=2, dash=(4, 2)
            )
            return
        self.preview_drag_start = (event.x, event.y, self.preview_pan_x, self.preview_pan_y)

    def drag_preview(self, event):
        if self.preview_crop_mode and self.preview_crop_start is not None:
            x0, y0 = self.preview_crop_start
            self.preview_canvas.coords(self.preview_crop_rect, x0, y0, event.x, event.y)
            return
        if self.preview_drag_start is None:
            return
        start_x, start_y, pan_x, pan_y = self.preview_drag_start
        self.preview_pan_x = pan_x + event.x - start_x
        self.preview_pan_y = pan_y + event.y - start_y
        self.render_preview()

    def finish_preview_drag(self, event):
        if not self.preview_crop_mode or self.preview_crop_start is None:
            self.preview_drag_start = None
            return
        x0, y0 = self.preview_crop_start
        self.preview_crop_start = None
        x1, y1 = event.x, event.y
        if self.preview_crop_rect is not None:
            self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = None
        if abs(x1-x0) < 4 or abs(y1-y0) < 4:
            return
        box = self.canvas_box_to_original(x0, y0, x1, y1)
        if box is None:
            messagebox.showwarning("Recorte fuera de la foto", "Dibuja el recuadro sobre la fotografía.")
            return
        choice = self.choose_crop_category()
        if choice is None:
            return
        label, relative_folder, exact = choice
        self.crop_records.append({"box": box, "label": label, "folder": str(relative_folder), "exact": exact})
        self.update_crop_summary()
        self.apply_crop_category_selection(relative_folder)
        # Tras asignar la categoría, salir del dibujo: así la persona puede
        # volver a hacer zoom o arrastrar la foto antes de marcar otro recorte.
        self.stop_crop_mode()
        if hasattr(self, "status_label") and self.status_label.winfo_exists():
            self.status_label.configure(text=f"Recorte añadido: {label}. Puedes mover o acercar la foto.")

    def canvas_box_to_original(self, x0, y0, x1, y1):
        canvas = self.preview_canvas
        width = self.preview_source_image.width
        height = self.preview_source_image.height
        scale = self.preview_render_scale
        image_w, image_h = width * scale, height * scale
        left = (canvas.winfo_width() - image_w) / 2 + self.preview_pan_x
        top = (canvas.winfo_height() - image_h) / 2 + self.preview_pan_y
        ox0 = int((min(x0, x1) - left) / scale)
        oy0 = int((min(y0, y1) - top) / scale)
        ox1 = int((max(x0, x1) - left) / scale)
        oy1 = int((max(y0, y1) - top) / scale)
        ox0, oy0 = max(0, ox0), max(0, oy0)
        ox1, oy1 = min(width, ox1), min(height, oy1)
        if ox1 <= ox0 or oy1 <= oy0:
            return None
        return (ox0, oy0, ox1, oy1)

    def choose_crop_category(self):
        choices = []
        # Las categorías se pueden repetir para recortar varias personas u objetos.
        # Estas categorías conservan exactamente el área marcada.
        # El resto amplía el recorte un 25 % total, repartido alrededor.
        exact_size_categories = {"peinado", "pose", "fondo", "calzado"}
        for key, label in CATEGORIES:
            choices.append((label, key, key in exact_size_categories))
        for key, label in ACCESSORY_OPTIONS:
            folder = Path("accesorios") / key
            choices.append((f"Accesorios / {label}", folder, False))
        for key, label in MAKEUP_OPTIONS:
            folder = Path("maquillaje") / key
            choices.append((f"Maquillaje / {label}", folder, False))
        choices.append(("Tatuajes", Path("tatuajes"), False))

        dialog = tk.Toplevel(self.root);
        dialog.title("Categoría del recorte")
        dialog.transient(self.root)
        self._register_modal_dialog(dialog)
        dialog.grab_set()
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="¿Qué has marcado en el recuadro?").pack(anchor="w", pady=(0, 8))
        selected = tk.StringVar(value=choices[0][0])
        combo = ttk.Combobox(frame, textvariable=selected, values=[item[0] for item in choices], state="readonly", width=42)
        combo.pack(fill="x", pady=(0, 12))
        result = {"choice": None}
        def accept():
            label = selected.get()
            result["choice"] = next((item for item in choices if item[0] == label), None)
            dialog.destroy()
        def cancel():
            dialog.destroy()
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancelar", command=cancel).pack(side="right")
        ttk.Button(buttons, text="Aceptar", command=accept).pack(side="right", padx=(0, 8))
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.wait_window()
        return result["choice"]

    def update_crop_summary(self):
        self.crop_list_label.configure(text=f"Recortes: {len(self.crop_records)}")
        counts = {}
        for record in self.crop_records:
            label = record.get("label", "Sin categoría")
            counts[label] = counts.get(label, 0) + 1
        pretty_names = {
            "Peinado": "Peinados recortados",
            "Pose": "Poses recortadas",
            "Rostro": "Rostros recortados",
            "Ojos": "Ojos recortados",
            "Labios": "Labios recortados",
            "Uñas de manos": "Uñas de manos recortadas",
            "Uñas de pies": "Uñas de pies recortadas",
        }
        self.crop_counts_label.configure(
            text="\n".join(f"{pretty_names.get(label, label + ' recortados')}: {count}"
                           for label, count in counts.items())
            if counts else "Todavía no hay recortes"
        )

    def undo_crop(self):
        if not self.crop_records:
            return
        self.crop_records.pop()
        self.update_crop_summary()

    def render_preview(self, _event=None):
        if self.preview_source_image is None or not hasattr(self, "preview_canvas"):
            return
        canvas = self.preview_canvas
        cw, ch = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        fit = min((cw - 20) / self.preview_source_image.width, (ch - 20) / self.preview_source_image.height)
        fit = max(0.001, fit)
        self.preview_fit_scale = fit
        scale = fit * self.preview_zoom
        render_w = self.preview_source_image.width * scale
        render_h = self.preview_source_image.height * scale
        cap = min(1.0, 3000 / max(render_w, render_h))
        actual_scale = scale * cap
        width = max(1, int(self.preview_source_image.width * actual_scale))
        height = max(1, int(self.preview_source_image.height * actual_scale))
        display = self.preview_source_image.resize((width, height), Image.Resampling.LANCZOS)
        self.preview_image = ImageTk.PhotoImage(display)
        self.preview_render_scale = actual_scale
        left = (canvas.winfo_width() - width) / 2 + self.preview_pan_x
        top = (canvas.winfo_height() - height) / 2 + self.preview_pan_y
        if self.preview_image_item is None:
            self.preview_image_item = canvas.create_image(left, top, image=self.preview_image, anchor="nw")
        else:
            canvas.coords(self.preview_image_item, left, top)
            canvas.itemconfigure(self.preview_image_item, image=self.preview_image)

    def load_current_photo(self):
        if not self.files or self.index >= len(self.files):
            return
        path = self.files[self.index]
        self.progress_label.configure(text=f"Fotografía {self.index + 1} de {len(self.files)}")
        self.filename_label.configure(text=path.name)
        self.status_label.configure(text=f"Pendientes: {len(self.files) - self.index}")
        for var in self.category_vars.values():
            var.set(False)
        for var in self.makeup_vars.values():
            var.set(False)
        for var in self.accessory_vars.values():
            var.set(False)
        self.crop_records = []
        if hasattr(self, "crop_list_label") and self.crop_list_label.winfo_exists():
            self.update_crop_summary()
        self.makeup_frame.pack_forget()
        self.accessory_frame.pack_forget()
        self.tattoo_frame.pack_forget()
        self.tattoo_zone.set("")
        self.tattoo_location.set("")
        self.tattoo_location_combo.configure(values=[])

        try:
            with Image.open(path) as source:
                self.preview_source_image = ImageOps.exif_transpose(source).convert("RGB").copy()
            self.crop_records = []
            self.update_crop_summary()
            self.preview_crop_mode = False
            self.preview_zoom = 1.0
            self.preview_pan_x = 0.0
            self.preview_pan_y = 0.0
            self.preview_image_item = None
            self.preview_canvas.delete("all")
            self.render_preview()
        except Exception as exc:
            self.preview_source_image = None
            self.preview_image = None
            self.preview_canvas.delete("all")
            self.preview_canvas.create_text(
                20, 20, anchor="nw",
                text=f"No se puede mostrar la vista previa.\n{exc}",
                fill="#667085",
            )

    def selected_destinations(self):
        targets = []
        for key, label in CATEGORIES:
            if self.category_vars[key].get():
                targets.append((key, self.destination / key))
        if self.category_vars["accesorios"].get():
            selected = [key for key, var in self.accessory_vars.items() if var.get()]
            if not selected:
                raise ValueError("Has marcado Accesorios, pero no has elegido ningún tipo.")
            for key in selected:
                targets.append(("accesorios", self.destination / "accesorios" / key))
        if self.category_vars["maquillaje"].get():
            selected = [key for key, var in self.makeup_vars.items() if var.get()]
            if not selected:
                raise ValueError("Has marcado Maquillaje, pero no has elegido su tipo.")
            for key in selected:
                targets.append(("maquillaje", self.destination / "maquillaje" / key))
        if self.category_vars["tatuajes"].get():
            targets.append(("tatuajes", self.destination / "tatuajes"))
        if not targets:
            raise ValueError("Marca al menos una categoría para esta fotografía.")
        return targets

    @staticmethod
    def non_overwriting_path(folder, filename):
        target = folder / filename
        if not target.exists():
            return target
        stem, suffix = target.stem, target.suffix
        counter = 2
        while True:
            candidate = folder / f"{stem}_{counter}{suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def advance_queue(self):
        self.index += 1
        if self.index >= len(self.files):
            self.files = []
            self.index = 0
            messagebox.showinfo(
                "Cola terminada",
                "No hay más pendientes.\n\nVuelve a importar más fotografías cuando quieras.",
            )
            self.show_home()
        else:
            self.load_current_photo()

    def discard_current(self):
        source = self.files[self.index]
        try:
            self.mark_processed(source, [])
        except OSError as exc:
            messagebox.showerror("No se pudo guardar el registro", str(exc))
            return
        self.advance_queue()

    def catalog_current(self):
        source = self.files[self.index]
        try:
            targets = self.selected_destinations() if any(var.get() for var in self.category_vars.values()) else []
            if not targets and not self.crop_records:
                raise ValueError("Marca una categoría de la fotografía o añade al menos un recorte.")
            # Si se ha creado un recorte para una carpeta, guardar allí solo
            # el recorte, no duplicar también la fotografía completa.
            crop_target_folders = {
                self.destination / Path(record["folder"]) for record in self.crop_records
            }
            for _category, folder in targets:
                if folder in crop_target_folders:
                    continue
                folder.mkdir(parents=True, exist_ok=True)
                target = self.non_overwriting_path(folder, source.name)
                shutil.copy2(source, target)
            for number, record in enumerate(self.crop_records, start=1):
                folder = self.destination / record["folder"]
                folder.mkdir(parents=True, exist_ok=True)
                x0, y0, x1, y1 = record["box"]
                if not record["exact"]:
                    box_w, box_h = x1-x0, y1-y0
                    cx, cy = (x0+x1)/2, (y0+y1)/2
                    new_w, new_h = box_w*1.25, box_h*1.25
                    x0, y0 = int(cx-new_w/2), int(cy-new_h/2)
                    x1, y1 = int(cx+new_w/2), int(cy+new_h/2)
                    x0, y0 = max(0,x0), max(0,y0)
                    x1, y1 = min(self.preview_source_image.width,x1), min(self.preview_source_image.height,y1)
                crop = self.preview_source_image.crop((x0,y0,x1,y1))
                base_name = source.stem if number == 1 else f"{source.stem}_{number}"
                filename = f"{base_name}.jpg"
                target = self.non_overwriting_path(folder, filename)
                crop.save(target, format="JPEG", quality=95, optimize=True)
            self.mark_processed(source, self.crop_records)
        except (ValueError, OSError, shutil.Error) as exc:
            messagebox.showerror("No se ha podido catalogar", str(exc))
            return

        self.advance_queue()

    def cancel_queue(self):
        if messagebox.askyesno("Cancelar cola", "¿Quieres abandonar las fotografías que quedan pendientes?"):
            self.files = []
            self.index = 0
            self.show_home()

    def on_close(self):
        if self.files and self.index < len(self.files):
            if not messagebox.askyesno("Salir", "Hay fotografías pendientes. ¿Quieres cerrar la aplicación?"):
                return
        self.root.destroy()


def main():
    root = tk.Tk()
    PhotoCatalogApp(root)
    root.mainloop()


if __name__ == "__main__":
    main(    def _minimize_modal_dialogs(self, event=None):
        """Hide modal children when Windows minimizes the owner window."""
        if event is not None and event.widget is not self.root:
            return
        try:
            if self.root.state() != "iconic":
                return
        except tk.TclError:
            return

        for dialog in list(self._modal_dialogs):
            try:
                if not dialog.winfo_exists():
                    continue
                # Release the grab before withdrawing the child. Keeping a grab
                # on a hidden transient can prevent Windows from restoring the app.
                if dialog.grab_current() is dialog:
                    dialog.grab_release()
                dialog.withdraw()
            except tk.TclError:
                continue

    def _restore_modal_dialogs(self, event=None):
        """Restore the active modal child after Windows restores the owner."""
        if event is not None and event.widget is not self.root:
            return

        def restore():
            active = []
            for item in self._modal_dialogs:
                try:
                    if item.winfo_exists():
                        active.append(item)
                except tk.TclError:
                    pass
            self._modal_dialogs = active
            if not active:
                return
            try:
                if self.root.state() == "iconic":
                    return
            except tk.TclError:
                return

            # Restore only the last registered dialog; it is the topmost modal
            # in the current workflow (for example, the crop-category selector).
            dialog = active[-1]
            try:
                if dialog.state() in ("iconic", "withdrawn"):
                    dialog.deiconify()
                dialog.lift()
                dialog.grab_set()
            except tk.TclError:
                pass
        try:
            self.root.after_idle(restore)
        except tk.TclError:
            pass

    def show_import_details(self, details):
        window = tk.Toplevel(self.root)
        window.title("Detalles de la importación")
        window.geometry("700x520")
        window.minsize(480, 320)
        window.transient(self.root)
        self._register_modal_dialog(window)

        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        text_frame = ttk.Frame(frame)
        text_frame.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(text_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        text = tk.Text(text_frame, wrap="none", yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=text.yview)
        text.insert("1.0", details)
        text.configure(state="disabled")

        ttk.Button(frame, text="Cerrar", command=window.destroy).pack(anchor="e", pady=(10, 0))
        window.grab_set()
        self.root.wait_window(window)

    def consult_crops(self):
        selected = filedialog.askopenfilename(title="Selecciona la fotografía que quieres consultar", filetypes=IMAGE_TYPES)
        if not selected:
            return
        path = Path(selected)
        try:
            fingerprint = self.photo_hash(path)
        except OSError as exc:
            messagebox.showerror("No se pudo leer la fotografía", str(exc))
            return
        if fingerprint not in self.processed_hashes:
            if messagebox.askyesno(
                "Fotografía no analizada",
                "Esta fotografía todavía no está analizada. ¿Quieres analizarla ahora?",
            ):
                self.files, self.index = [path], 0
                self.show_catalog()
            return
        entry = self.crop_registry.get(fingerprint, {})
        records = entry.get("records", []) if isinstance(entry, dict) else []
        self.show_crop_review(path, records, allow_edit=False)

    def show_crop_review(self, photo_path, records, allow_edit):
        try:
            with Image.open(photo_path) as source:
                image = ImageOps.exif_transpose(source).convert("RGB").copy()
        except Exception as exc:
            messagebox.showerror("No se pudo abrir la fotografía", str(exc))
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Consultar recortes")
        dialog.transient(self.root)
        self._register_modal_dialog(dialog)
        dialog.geometry("1000x720")
        dialog.minsize(720, 520)
        dialog.configure(bg="#f3f5f8")

        outer = ttk.Frame(dialog, padding=16)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Consultar recortes", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text=photo_path.name, style="Subtitle.TLabel").pack(side="right")

        # La leyenda muestra las etiquetas reales, sin numerar recortes.
        # Los recortes del mismo tipo comparten color; los accesorios usan
        # un único color común para todas sus subcategorías.
        content = ttk.Frame(outer)
        content.pack(fill="both", expand=True)
        canvas = tk.Canvas(content, bg="#eef1f5", highlightthickness=0)
        canvas.pack(side="left", fill="both", expand=True)
        legend = ttk.Frame(content, padding=(14, 8), style="Panel.TFrame")
        legend.pack(side="right", fill="y", padx=(10, 0))
        ttk.Label(legend, text="Recortes", style="PanelTitle.TLabel").pack(anchor="w", pady=(0, 8))

        colors = [
            "#b42318", "#175cd3", "#027a48", "#7a5af8", "#c11574",
            "#b54708", "#026aa2", "#6941c6", "#087e8b", "#9e165f",
        ]
        prepared = []
        type_colors = {}
        legend_items = []
        seen_legend = set()
        for record in records:
            label = record.get("label", "Recorte")
            color_key = "Accesorios" if label.startswith("Accesorios /") else label
            if color_key not in type_colors:
                type_colors[color_key] = colors[len(type_colors) % len(colors)]
            color = type_colors[color_key]
            prepared.append((record, label, color))
            legend_key = (color_key, label)
            if legend_key not in seen_legend:
                seen_legend.add(legend_key)
                legend_items.append((label, color))

        for display_label, color in legend_items:
            item = ttk.Frame(legend, style="Panel.TFrame")
            item.pack(fill="x", anchor="w", pady=3)
            color_mark = tk.Label(
                item, text=" ", width=2, bg=color, fg="#ffffff",
                padx=3, pady=2
            )
            color_mark.pack(side="left", padx=(0, 7))
            ttk.Label(
                item, text=display_label, style="Panel.TLabel",
                wraplength=170, justify="left"
            ).pack(side="left", fill="x", expand=True)

        photo_ref = {"image": None}

        def render(_event=None):
            cw, ch = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
            scale = max(0.001, min((cw - 24) / image.width, (ch - 24) / image.height))
            shown = image.resize(
                (max(1, int(image.width * scale)), max(1, int(image.height * scale))),
                Image.Resampling.LANCZOS,
            )
            photo_ref["image"] = ImageTk.PhotoImage(shown)
            canvas.delete("all")
            left, top = (cw - shown.width) / 2, (ch - shown.height) / 2
            canvas.create_image(left, top, image=photo_ref["image"], anchor="nw")

            for record, _display_label, color in prepared:
                try:
                    x0, y0, x1, y1 = record["box"]
                    x0, y0, x1, y1 = (
                        left + x0 * scale, top + y0 * scale,
                        left + x1 * scale, top + y1 * scale,
                    )
                    canvas.create_rectangle(x0, y0, x1, y1, outline=color, width=3)
                except (KeyError, TypeError, ValueError):
                    continue

        canvas.bind("<Configure>", render)
        if not records:
            ttk.Label(
                outer,
                text="Esta fotografía está analizada, pero no tiene recortes guardados.",
                style="Subtitle.TLabel",
            ).pack(anchor="w", pady=(8, 0))

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(10, 0))
        button_text = "Volver al modo edición" if allow_edit else "Volver al menú principal"
        def close_review():
            # Release the modal grab explicitly before destroying the child window.
            try:
                if dialog.grab_current() is dialog:
                    dialog.grab_release()
            except tk.TclError:
                pass
            try:
                if dialog.winfo_exists():
                    dialog.destroy()
            except tk.TclError:
                pass

        ttk.Button(
            footer, text=button_text, command=close_review, style="Primary.TButton"
        ).pack(side="right")

        dialog.protocol("WM_DELETE_WINDOW", close_review)
        dialog.grab_set()
        # This dialog does not return a value to its caller. Keep the normal
        # Tk mainloop running instead of opening a nested wait_window loop.


    def show_catalog(self):
        self.clear()
        self.category_vars = {}
        self.makeup_vars = {}
        self.accessory_vars = {}

        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)

        top = ttk.Frame(outer)
        top.pack(fill="x", pady=(0, 12))
        ttk.Label(top, text="Catalogar fotografías", style="Title.TLabel").pack(side="left")
        self.progress_label = ttk.Label(top, text="", style="Subtitle.TLabel")
        self.progress_label.pack(side="right", padx=4)

        # Anclar las acciones abajo antes de crear el contenido central:
        # así el botón principal permanece visible incluso con escalado de Windows.
        buttons = ttk.Frame(outer)
        buttons.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Cancelar cola", command=self.cancel_queue).pack(side="left")
        ttk.Label(
            buttons,
            text="Ruleta: zoom · Arrastra: mover · Marca recorte para seleccionar un detalle",
            style="Subtitle.TLabel",
            wraplength=560,
            justify="left",
        ).pack(side="left", fill="x", expand=True, padx=(12, 12))
        ttk.Button(buttons, text="Descartar foto", command=self.discard_current).pack(side="right", padx=(0, 8))
        ttk.Button(
            buttons,
            text="Catalogar y siguiente",
            style="Primary.TButton",
            command=self.catalog_current,
        ).pack(side="right")

        self.status_label = ttk.Label(outer, text="", style="Subtitle.TLabel")
        self.status_label.pack(side="bottom", anchor="w", pady=(10, 4))

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)

        preview_panel = ttk.Frame(body, style="Panel.TFrame", padding=14)
        preview_panel.pack(side="left", fill="both", expand=True, padx=(0, 12))
        # Encabezado: título a la izquierda y botón de recorte centrado.
        preview_header = ttk.Frame(preview_panel, style="Panel.TFrame")
        preview_header.pack(fill="x")
        preview_header.columnconfigure(0, weight=1)
        preview_header.columnconfigure(1, weight=0)
        preview_header.columnconfigure(2, weight=1)
        ttk.Label(preview_header, text="Fotografía actual", style="PanelTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.crop_mode_button = ttk.Button(
            preview_header, text="Marcar recorte", command=self.toggle_crop_mode
        )
        self.crop_mode_button.grid(row=0, column=1, padx=8)
        ttk.Frame(preview_header, style="Panel.TFrame").grid(row=0, column=2, sticky="ew")
        self.filename_label = ttk.Label(
            preview_panel, text="", background="#ffffff", foreground="#667085", wraplength=440
        )
        self.filename_label.pack(anchor="w", pady=(5, 6))

        self.preview_canvas = tk.Canvas(
            preview_panel, background="#eef1f5", highlightthickness=0, cursor="fleur"
        )
        self.preview_canvas.pack(fill="both", expand=True, pady=(0, 2))
        self.preview_canvas.bind("<Configure>", self.render_preview)
        self.preview_canvas.bind("<MouseWheel>", self.zoom_preview)
        self.preview_canvas.bind("<Button-4>", lambda event: self.zoom_preview_step(1, event.x, event.y))
        self.preview_canvas.bind("<Button-5>", lambda event: self.zoom_preview_step(-1, event.x, event.y))
        self.preview_canvas.bind("<ButtonPress-1>", self.start_preview_drag)
        self.preview_canvas.bind("<B1-Motion>", self.drag_preview)
        self.preview_canvas.bind("<ButtonRelease-1>", self.finish_preview_drag)

        categories_panel = ttk.Frame(body, style="Panel.TFrame", padding=14)
        categories_panel.pack(side="right", fill="y")
        ttk.Label(categories_panel, text="¿A qué categorías pertenece?", style="PanelTitle.TLabel").pack(anchor="w", pady=(0, 8))

        # La lista de categorías tiene desplazamiento propio para que los
        # desplegables largos no empujen ni tapen las opciones inferiores.
        category_area = ttk.Frame(categories_panel, style="Panel.TFrame")
        category_area.pack(fill="both", expand=True)

        self.category_canvas = tk.Canvas(
            category_area, background="#ffffff", highlightthickness=0, width=270
        )
        category_scrollbar = ttk.Scrollbar(
            category_area, orient="vertical", command=self.category_canvas.yview
        )
        self.category_canvas.configure(yscrollcommand=category_scrollbar.set)
        category_scrollbar.pack(side="right", fill="y")
        self.category_canvas.pack(side="left", fill="both", expand=True)

        self.category_container = ttk.Frame(self.category_canvas, style="Panel.TFrame")
        self.category_window = self.category_canvas.create_window(
            (0, 0), window=self.category_container, anchor="nw"
        )
        self.category_container.bind(
            "<Configure>",
            lambda _event: self.category_canvas.configure(
                scrollregion=self.category_canvas.bbox("all")
            ),
        )
        self.category_canvas.bind(
            "<Configure>",
            lambda event: self.category_canvas.itemconfigure(
                self.category_window, width=event.width
            ),
        )
        self.root.bind_all("<MouseWheel>", self.handle_category_mousewheel)


        self.crop_list_label = ttk.Label(categories_panel, text="Recortes: 0", background="#ffffff", foreground="#667085")
        self.crop_list_label.pack(anchor="w", pady=(0, 4))
        self.crop_counts_label = ttk.Label(categories_panel, text="Todavía no hay recortes",
                                            background="#ffffff", foreground="#475467", justify="left")
        self.crop_counts_label.pack(anchor="w", pady=(0, 8))
        ttk.Button(categories_panel, text="Consultar recortes",
                   command=lambda: self.show_crop_review(self.files[self.index], self.crop_records, True)
                   ).pack(anchor="w", pady=(0, 6))
        ttk.Button(categories_panel, text="Deshacer último recorte",
                   command=self.undo_crop).pack(anchor="w", pady=(0, 8))

        for key, label in CATEGORIES:
            var = tk.BooleanVar(value=False)
            self.category_vars[key] = var
            ttk.Checkbutton(self.category_container, text=label, variable=var).pack(anchor="w", pady=2)

        makeup_var = tk.BooleanVar(value=False)
        self.category_vars["maquillaje"] = makeup_var
        ttk.Checkbutton(
            self.category_container,
            text="Maquillaje",
            variable=makeup_var,
            command=self.toggle_makeup,
        ).pack(anchor="w", pady=(2, 0))

        self.makeup_frame = ttk.Frame(self.category_container, style="Panel.TFrame", padding=(18, 2, 0, 4))
        ttk.Label(self.makeup_frame, text="Tipo de maquillaje", background="#ffffff", foreground="#667085").pack(anchor="w")
        for key, label in MAKEUP_OPTIONS:
            var = tk.BooleanVar(value=False)
            self.makeup_vars[key] = var
            ttk.Checkbutton(
                self.makeup_frame,
                text=label,
                variable=var,
                command=lambda selected=key: self.makeup_changed(selected),
            ).pack(anchor="w", pady=1)

        accessory_var = tk.BooleanVar(value=False)
        self.category_vars["accesorios"] = accessory_var
        ttk.Checkbutton(
            self.category_container,
            text="Accesorios",
            variable=accessory_var,
            command=self.toggle_accessories,
        ).pack(anchor="w", pady=(4, 0))

        self.accessory_frame = ttk.Frame(self.category_container, style="Panel.TFrame", padding=(18, 2, 0, 4))
        for key, label in ACCESSORY_OPTIONS:
            var = tk.BooleanVar(value=False)
            self.accessory_vars[key] = var
            ttk.Checkbutton(self.accessory_frame, text=label, variable=var).pack(anchor="w", pady=1)

        tattoo_var = tk.BooleanVar(value=False)
        self.category_vars["tatuajes"] = tattoo_var
        ttk.Checkbutton(
            self.category_container,
            text="Tatuajes",
            variable=tattoo_var,
            command=self.toggle_tattoo,
        ).pack(anchor="w", pady=(4, 0))

        self.tattoo_frame = ttk.Frame(self.category_container, style="Panel.TFrame", padding=(18, 4, 0, 4))
        ttk.Label(self.tattoo_frame, text="Zona corporal", background="#ffffff", foreground="#667085").pack(anchor="w")
        self.tattoo_zone = tk.StringVar()
        self.tattoo_zone_combo = ttk.Combobox(
            self.tattoo_frame, textvariable=self.tattoo_zone, values=list(TATTOO_ZONES), state="readonly", width=22
        )
        self.tattoo_zone_combo.pack(anchor="w", pady=(3, 7))
        self.tattoo_zone_combo.bind("<<ComboboxSelected>>", self.update_tattoo_locations)
        ttk.Label(self.tattoo_frame, text="Lugar concreto", background="#ffffff", foreground="#667085").pack(anchor="w")
        self.tattoo_location = tk.StringVar()
        self.tattoo_location_combo = ttk.Combobox(
            self.tattoo_frame, textvariable=self.tattoo_location, values=[], state="readonly", width=22
        )
        self.tattoo_location_combo.pack(anchor="w", pady=(3, 0))

        self.load_current_photo()

    def handle_category_mousewheel(self, event):
        """Desplaza el panel de categorías solo cuando la ruleta se usa allí."""
        if not self.category_canvas.winfo_exists():
            return None

        widget = event.widget
        while widget is not None:
            if widget == self.category_canvas:
                delta = int(-event.delta / 120)
                if delta == 0 and event.delta:
                    delta = -1 if event.delta > 0 else 1
                self.category_canvas.yview_scroll(delta, "units")
                return "break"
            widget = getattr(widget, "master", None)

        # En desplegables y otros controles, deja que Tk gestione la ruleta
        # y no muevas la lista de categorías de la derecha.
        return None

    def toggle_accessories(self):
        if self.category_vars["accesorios"].get():
            self.accessory_frame.pack(fill="x", anchor="w")
        else:
            # Ocultar el desplegable sin borrar las subcategorías elegidas.
            # Así, al volver a marcar Accesorios, se conserva la selección.
            self.accessory_frame.pack_forget()

    def toggle_makeup(self):
        if self.category_vars["maquillaje"].get():
            self.makeup_frame.pack(fill="x", anchor="w")
        else:
            self.makeup_frame.pack_forget()
            for var in self.makeup_vars.values():
                var.set(False)

    def makeup_changed(self, selected):
        if selected == "facial_completo" and self.makeup_vars[selected].get():
            for key in ("rostro", "ojos", "labios"):
                self.makeup_vars[key].set(False)
        elif selected in ("rostro", "ojos", "labios") and self.makeup_vars[selected].get():
            self.makeup_vars["facial_completo"].set(False)

    def toggle_tattoo(self):
        # Los tatuajes se guardan en una única categoría, sin pedir ubicación.
        self.tattoo_frame.pack_forget()
        self.tattoo_zone.set("")
        self.tattoo_location.set("")
        self.tattoo_location_combo.configure(values=[])

    def update_tattoo_locations(self, _event=None):
        zone = self.tattoo_zone.get()
        locations = TATTOO_ZONES.get(zone, [])
        self.tattoo_location_combo.configure(values=locations)
        self.tattoo_location.set("")

    def zoom_preview(self, event):
        if event.delta:
            self.zoom_preview_step(1 if event.delta > 0 else -1, event.x, event.y)
        return "break"

    def zoom_preview_step(self, direction, mouse_x=None, mouse_y=None):
        if self.preview_source_image is None:
            return
        canvas = self.preview_canvas
        center_x = canvas.winfo_width() / 2
        center_y = canvas.winfo_height() / 2
        mouse_x = center_x if mouse_x is None else mouse_x
        mouse_y = center_y if mouse_y is None else mouse_y

        old_zoom = self.preview_zoom
        new_zoom = max(0.25, min(6.0, old_zoom * (1.2 if direction > 0 else 1 / 1.2)))
        if new_zoom == old_zoom:
            return

        scale = self.preview_render_scale
        old_width = self.preview_source_image.width * scale
        old_height = self.preview_source_image.height * scale
        old_left = (canvas.winfo_width() - old_width) / 2 + self.preview_pan_x
        old_top = (canvas.winfo_height() - old_height) / 2 + self.preview_pan_y
        image_x = (mouse_x - old_left) / scale
        image_y = (mouse_y - old_top) / scale

        fit = self.preview_fit_scale
        new_scale = fit * new_zoom
        new_width = self.preview_source_image.width * new_scale
        new_height = self.preview_source_image.height * new_scale
        new_left = mouse_x - image_x * new_scale
        new_top = mouse_y - image_y * new_scale
        self.preview_zoom = new_zoom
        self.preview_pan_x = new_left - (canvas.winfo_width() - new_width) / 2
        self.preview_pan_y = new_top - (canvas.winfo_height() - new_height) / 2
        self.render_preview()

    def toggle_crop_mode(self):
        self.preview_crop_mode = not self.preview_crop_mode
        self.preview_canvas.configure(cursor="crosshair" if self.preview_crop_mode else "fleur")
        self.crop_mode_button.configure(text="Terminar recorte" if self.preview_crop_mode else "Marcar recorte")
        self.preview_drag_start = None
        self.preview_crop_start = None
        if not self.preview_crop_mode and self.preview_crop_rect is not None:
            self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = None

    def stop_crop_mode(self):
        """Sale del modo de dibujar para permitir zoom y desplazamiento."""
        self.preview_crop_mode = False
        self.preview_crop_start = None
        self.preview_drag_start = None
        self.preview_canvas.configure(cursor="fleur")
        self.crop_mode_button.configure(text="Marcar recorte")
        if self.preview_crop_rect is not None:
            self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = None

    def apply_crop_category_selection(self, relative_folder):
        """Marca en el panel la categoría que acaba de asignarse al recorte."""
        parts = Path(relative_folder).parts
        if not parts:
            return
        category = parts[0]
        if category in self.category_vars and category not in ("accesorios", "maquillaje", "tatuajes"):
            self.category_vars[category].set(True)
        elif category == "accesorios" and len(parts) >= 2:
            self.category_vars["accesorios"].set(True)
            self.accessory_vars[parts[1]].set(True)
            self.accessory_frame.pack(fill="x", anchor="w")
        elif category == "maquillaje" and len(parts) >= 2:
            self.category_vars["maquillaje"].set(True)
            self.makeup_vars[parts[1]].set(True)
            if parts[1] == "facial_completo":
                for key in ("rostro", "ojos", "labios"):
                    self.makeup_vars[key].set(False)
            else:
                self.makeup_vars["facial_completo"].set(False)
            self.makeup_frame.pack(fill="x", anchor="w")
        elif category == "tatuajes":
            self.category_vars["tatuajes"].set(True)
            self.tattoo_frame.pack_forget()

    def start_preview_drag(self, event):
        if self.preview_crop_mode:
            self.preview_crop_start = (event.x, event.y)
            if self.preview_crop_rect is not None:
                self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = self.preview_canvas.create_rectangle(
                event.x, event.y, event.x, event.y, outline="#e63946", width=2, dash=(4, 2)
            )
            return
        self.preview_drag_start = (event.x, event.y, self.preview_pan_x, self.preview_pan_y)

    def drag_preview(self, event):
        if self.preview_crop_mode and self.preview_crop_start is not None:
            x0, y0 = self.preview_crop_start
            self.preview_canvas.coords(self.preview_crop_rect, x0, y0, event.x, event.y)
            return
        if self.preview_drag_start is None:
            return
        start_x, start_y, pan_x, pan_y = self.preview_drag_start
        self.preview_pan_x = pan_x + event.x - start_x
        self.preview_pan_y = pan_y + event.y - start_y
        self.render_preview()

    def finish_preview_drag(self, event):
        if not self.preview_crop_mode or self.preview_crop_start is None:
            self.preview_drag_start = None
            return
        x0, y0 = self.preview_crop_start
        self.preview_crop_start = None
        x1, y1 = event.x, event.y
        if self.preview_crop_rect is not None:
            self.preview_canvas.delete(self.preview_crop_rect)
            self.preview_crop_rect = None
        if abs(x1-x0) < 4 or abs(y1-y0) < 4:
            return
        box = self.canvas_box_to_original(x0, y0, x1, y1)
        if box is None:
            messagebox.showwarning("Recorte fuera de la foto", "Dibuja el recuadro sobre la fotografía.")
            return
        choice = self.choose_crop_category()
        if choice is None:
            return
        label, relative_folder, exact = choice
        self.crop_records.append({"box": box, "label": label, "folder": str(relative_folder), "exact": exact})
        self.update_crop_summary()
        self.apply_crop_category_selection(relative_folder)
        # Tras asignar la categoría, salir del dibujo: así la persona puede
        # volver a hacer zoom o arrastrar la foto antes de marcar otro recorte.
        self.stop_crop_mode()
        if hasattr(self, "status_label") and self.status_label.winfo_exists():
            self.status_label.configure(text=f"Recorte añadido: {label}. Puedes mover o acercar la foto.")

    def canvas_box_to_original(self, x0, y0, x1, y1):
        canvas = self.preview_canvas
        width = self.preview_source_image.width
        height = self.preview_source_image.height
        scale = self.preview_render_scale
        image_w, image_h = width * scale, height * scale
        left = (canvas.winfo_width() - image_w) / 2 + self.preview_pan_x
        top = (canvas.winfo_height() - image_h) / 2 + self.preview_pan_y
        ox0 = int((min(x0, x1) - left) / scale)
        oy0 = int((min(y0, y1) - top) / scale)
        ox1 = int((max(x0, x1) - left) / scale)
        oy1 = int((max(y0, y1) - top) / scale)
        ox0, oy0 = max(0, ox0), max(0, oy0)
        ox1, oy1 = min(width, ox1), min(height, oy1)
        if ox1 <= ox0 or oy1 <= oy0:
            return None
        return (ox0, oy0, ox1, oy1)

    def choose_crop_category(self):
        choices = []
        # Las categorías se pueden repetir para recortar varias personas u objetos.
        # Estas categorías conservan exactamente el área marcada.
        # El resto amplía el recorte un 25 % total, repartido alrededor.
        exact_size_categories = {"peinado", "pose", "fondo", "calzado"}
        for key, label in CATEGORIES:
            choices.append((label, key, key in exact_size_categories))
        for key, label in ACCESSORY_OPTIONS:
            folder = Path("accesorios") / key
            choices.append((f"Accesorios / {label}", folder, False))
        for key, label in MAKEUP_OPTIONS:
            folder = Path("maquillaje") / key
            choices.append((f"Maquillaje / {label}", folder, False))
        choices.append(("Tatuajes", Path("tatuajes"), False))

        dialog = tk.Toplevel(self.root);
        dialog.title("Categoría del recorte")
        dialog.transient(self.root)
        self._register_modal_dialog(dialog)
        dialog.grab_set()
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="¿Qué has marcado en el recuadro?").pack(anchor="w", pady=(0, 8))
        selected = tk.StringVar(value=choices[0][0])
        combo = ttk.Combobox(frame, textvariable=selected, values=[item[0] for item in choices], state="readonly", width=42)
        combo.pack(fill="x", pady=(0, 12))
        result = {"choice": None}
        def accept():
            label = selected.get()
            result["choice"] = next((item for item in choices if item[0] == label), None)
            dialog.destroy()
        def cancel():
            dialog.destroy()
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancelar", command=cancel).pack(side="right")
        ttk.Button(buttons, text="Aceptar", command=accept).pack(side="right", padx=(0, 8))
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.wait_window()
        return result["choice"]

    def update_crop_summary(self):
        self.crop_list_label.configure(text=f"Recortes: {len(self.crop_records)}")
        counts = {}
        for record in self.crop_records:
            label = record.get("label", "Sin categoría")
            counts[label] = counts.get(label, 0) + 1
        pretty_names = {
            "Peinado": "Peinados recortados",
            "Pose": "Poses recortadas",
            "Rostro": "Rostros recortados",
            "Ojos": "Ojos recortados",
            "Labios": "Labios recortados",
            "Uñas de manos": "Uñas de manos recortadas",
            "Uñas de pies": "Uñas de pies recortadas",
        }
        self.crop_counts_label.configure(
            text="\n".join(f"{pretty_names.get(label, label + ' recortados')}: {count}"
                           for label, count in counts.items())
            if counts else "Todavía no hay recortes"
        )

    def undo_crop(self):
        if not self.crop_records:
            return
        self.crop_records.pop()
        self.update_crop_summary()

    def render_preview(self, _event=None):
        if self.preview_source_image is None or not hasattr(self, "preview_canvas"):
            return
        canvas = self.preview_canvas
        cw, ch = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        fit = min((cw - 20) / self.preview_source_image.width, (ch - 20) / self.preview_source_image.height)
        fit = max(0.001, fit)
        self.preview_fit_scale = fit
        scale = fit * self.preview_zoom
        render_w = self.preview_source_image.width * scale
        render_h = self.preview_source_image.height * scale
        cap = min(1.0, 3000 / max(render_w, render_h))
        actual_scale = scale * cap
        width = max(1, int(self.preview_source_image.width * actual_scale))
        height = max(1, int(self.preview_source_image.height * actual_scale))
        display = self.preview_source_image.resize((width, height), Image.Resampling.LANCZOS)
        self.preview_image = ImageTk.PhotoImage(display)
        self.preview_render_scale = actual_scale
        left = (canvas.winfo_width() - width) / 2 + self.preview_pan_x
        top = (canvas.winfo_height() - height) / 2 + self.preview_pan_y
        if self.preview_image_item is None:
            self.preview_image_item = canvas.create_image(left, top, image=self.preview_image, anchor="nw")
        else:
            canvas.coords(self.preview_image_item, left, top)
            canvas.itemconfigure(self.preview_image_item, image=self.preview_image)

    def load_current_photo(self):
        if not self.files or self.index >= len(self.files):
            return
        path = self.files[self.index]
        self.progress_label.configure(text=f"Fotografía {self.index + 1} de {len(self.files)}")
        self.filename_label.configure(text=path.name)
        self.status_label.configure(text=f"Pendientes: {len(self.files) - self.index}")
        for var in self.category_vars.values():
            var.set(False)
        for var in self.makeup_vars.values():
            var.set(False)
        for var in self.accessory_vars.values():
            var.set(False)
        self.crop_records = []
        if hasattr(self, "crop_list_label") and self.crop_list_label.winfo_exists():
            self.update_crop_summary()
        self.makeup_frame.pack_forget()
        self.accessory_frame.pack_forget()
        self.tattoo_frame.pack_forget()
        self.tattoo_zone.set("")
        self.tattoo_location.set("")
        self.tattoo_location_combo.configure(values=[])

        try:
            with Image.open(path) as source:
                self.preview_source_image = ImageOps.exif_transpose(source).convert("RGB").copy()
            self.crop_records = []
            self.update_crop_summary()
            self.preview_crop_mode = False
            self.preview_zoom = 1.0
            self.preview_pan_x = 0.0
            self.preview_pan_y = 0.0
            self.preview_image_item = None
            self.preview_canvas.delete("all")
            self.render_preview()
        except Exception as exc:
            self.preview_source_image = None
            self.preview_image = None
            self.preview_canvas.delete("all")
            self.preview_canvas.create_text(
                20, 20, anchor="nw",
                text=f"No se puede mostrar la vista previa.\n{exc}",
                fill="#667085",
            )

    def selected_destinations(self):
        targets = []
        for key, label in CATEGORIES:
            if self.category_vars[key].get():
                targets.append((key, self.destination / key))
        if self.category_vars["accesorios"].get():
            selected = [key for key, var in self.accessory_vars.items() if var.get()]
            if not selected:
                raise ValueError("Has marcado Accesorios, pero no has elegido ningún tipo.")
            for key in selected:
                targets.append(("accesorios", self.destination / "accesorios" / key))
        if self.category_vars["maquillaje"].get():
            selected = [key for key, var in self.makeup_vars.items() if var.get()]
            if not selected:
                raise ValueError("Has marcado Maquillaje, pero no has elegido su tipo.")
            for key in selected:
                targets.append(("maquillaje", self.destination / "maquillaje" / key))
        if self.category_vars["tatuajes"].get():
            targets.append(("tatuajes", self.destination / "tatuajes"))
        if not targets:
            raise ValueError("Marca al menos una categoría para esta fotografía.")
        return targets

    @staticmethod
    def non_overwriting_path(folder, filename):
        target = folder / filename
        if not target.exists():
            return target
        stem, suffix = target.stem, target.suffix
        counter = 2
        while True:
            candidate = folder / f"{stem}_{counter}{suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def advance_queue(self):
        self.index += 1
        if self.index >= len(self.files):
            self.files = []
            self.index = 0
            messagebox.showinfo(
                "Cola terminada",
                "No hay más pendientes.\n\nVuelve a importar más fotografías cuando quieras.",
            )
            self.show_home()
        else:
            self.load_current_photo()

    def discard_current(self):
        source = self.files[self.index]
        try:
            self.mark_processed(source, [])
        except OSError as exc:
            messagebox.showerror("No se pudo guardar el registro", str(exc))
            return
        self.advance_queue()

    def catalog_current(self):
        source = self.files[self.index]
        try:
            targets = self.selected_destinations() if any(var.get() for var in self.category_vars.values()) else []
            if not targets and not self.crop_records:
                raise ValueError("Marca una categoría de la fotografía o añade al menos un recorte.")
            # Si se ha creado un recorte para una carpeta, guardar allí solo
            # el recorte, no duplicar también la fotografía completa.
            crop_target_folders = {
                self.destination / Path(record["folder"]) for record in self.crop_records
            }
            for _category, folder in targets:
                if folder in crop_target_folders:
                    continue
                folder.mkdir(parents=True, exist_ok=True)
                target = self.non_overwriting_path(folder, source.name)
                shutil.copy2(source, target)
            for number, record in enumerate(self.crop_records, start=1):
                folder = self.destination / record["folder"]
                folder.mkdir(parents=True, exist_ok=True)
                x0, y0, x1, y1 = record["box"]
                if not record["exact"]:
                    box_w, box_h = x1-x0, y1-y0
                    cx, cy = (x0+x1)/2, (y0+y1)/2
                    new_w, new_h = box_w*1.25, box_h*1.25
                    x0, y0 = int(cx-new_w/2), int(cy-new_h/2)
                    x1, y1 = int(cx+new_w/2), int(cy+new_h/2)
                    x0, y0 = max(0,x0), max(0,y0)
                    x1, y1 = min(self.preview_source_image.width,x1), min(self.preview_source_image.height,y1)
                crop = self.preview_source_image.crop((x0,y0,x1,y1))
                base_name = source.stem if number == 1 else f"{source.stem}_{number}"
                filename = f"{base_name}.jpg"
                target = self.non_overwriting_path(folder, filename)
                crop.save(target, format="JPEG", quality=95, optimize=True)
            self.mark_processed(source, self.crop_records)
        except (ValueError, OSError, shutil.Error) as exc:
            messagebox.showerror("No se ha podido catalogar", str(exc))
            return

        self.advance_queue()

    def cancel_queue(self):
        if messagebox.askyesno("Cancelar cola", "¿Quieres abandonar las fotografías que quedan pendientes?"):
            self.files = []
            self.index = 0
            self.show_home()

    def on_close(self):
        if self.files and self.index < len(self.files):
            if not messagebox.askyesno("Salir", "Hay fotografías pendientes. ¿Quieres cerrar la aplicación?"):
                return
        self.root.destroy()


def main():
    root = tk.Tk()
    PhotoCatalogApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()