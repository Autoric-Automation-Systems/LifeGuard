"""Local photo crop dialog for registration portraits."""

import uuid
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageOps, ImageTk, UnidentifiedImageError

from .storage import default_data_path


def save_cropped_photo(source_path, crop_box):
    """Save a cropped copy under the app data directory without changing source."""
    try:
        with Image.open(source_path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError, UnidentifiedImageError) as error:
        raise ValueError(f"Não foi possível abrir a foto selecionada: {error}") from error

    left, top, right, bottom = crop_box
    if not (
        0 <= left < right <= image.width
        and 0 <= top < bottom <= image.height
    ):
        image.close()
        raise ValueError("A área de corte precisa ficar dentro da foto.")

    try:
        output_directory = default_data_path().parent / "photos"
        output_directory.mkdir(parents=True, exist_ok=True)
        output_path = output_directory / f"portrait-{uuid.uuid4().hex}.png"
        cropped = image.crop(crop_box)
        try:
            cropped.save(output_path, format="PNG")
        finally:
            cropped.close()
    except OSError as error:
        raise ValueError(f"Não foi possível salvar o recorte da foto: {error}") from error
    finally:
        image.close()
    return str(output_path)


class PhotoCropDialog:
    WIDTH = 640
    HEIGHT = 420

    def __init__(self, parent, source_path, on_selected):
        self.parent = parent
        self.source_path = source_path
        self.on_selected = on_selected
        self._drag_start = None

        try:
            with Image.open(source_path) as source:
                self._image = ImageOps.exif_transpose(source).convert("RGB")
        except (OSError, ValueError, UnidentifiedImageError) as error:
            messagebox.showerror(
                "Foto indisponível",
                f"Não foi possível abrir a foto selecionada:\n{error}",
                parent=parent,
            )
            return

        self.window = tk.Toplevel(parent)
        self.window.title("Cortar foto")
        self.window.transient(parent)
        self.window.grab_set()
        self.window.resizable(False, False)

        ttk.Label(
            self.window,
            text="Arraste sobre a foto para escolher o corte. O original não será alterado.",
        ).pack(anchor="w", padx=12, pady=(12, 6))
        self.canvas = tk.Canvas(
            self.window,
            width=self.WIDTH,
            height=self.HEIGHT,
            background="#263746",
            highlightthickness=0,
        )
        self.canvas.pack(padx=12)
        self._display_image = ImageOps.contain(
            self._image,
            (self.WIDTH, self.HEIGHT),
            method=Image.Resampling.LANCZOS,
        )
        self._photo = ImageTk.PhotoImage(self._display_image, master=self.window)
        left = (self.WIDTH - self._display_image.width) / 2
        top = (self.HEIGHT - self._display_image.height) / 2
        self._image_bounds = (
            left,
            top,
            left + self._display_image.width,
            top + self._display_image.height,
        )
        self.canvas.create_image(left, top, image=self._photo, anchor="nw")

        crop_side = min(self._display_image.size) * 0.8
        center_x = (self._image_bounds[0] + self._image_bounds[2]) / 2
        center_y = (self._image_bounds[1] + self._image_bounds[3]) / 2
        self._selection = self.canvas.create_rectangle(
            center_x - crop_side / 2,
            center_y - crop_side / 2,
            center_x + crop_side / 2,
            center_y + crop_side / 2,
            outline="#ffd166",
            width=3,
        )
        self.canvas.bind("<ButtonPress-1>", self._start_selection)
        self.canvas.bind("<B1-Motion>", self._update_selection)
        self.canvas.bind("<ButtonRelease-1>", self._finish_selection)

        actions = ttk.Frame(self.window)
        actions.pack(fill="x", padx=12, pady=12)
        ttk.Button(actions, text="Cancelar", command=self.window.destroy).pack(
            side="left"
        )
        ttk.Button(
            actions,
            text="Usar foto inteira",
            command=self._use_original,
        ).pack(side="right")
        ttk.Button(
            actions,
            text="Cortar e usar",
            command=self._use_crop,
        ).pack(side="right", padx=(0, 8))

    def _clamp_to_image(self, x, y):
        left, top, right, bottom = self._image_bounds
        return min(max(x, left), right), min(max(y, top), bottom)

    def _start_selection(self, event):
        left, top, right, bottom = self._image_bounds
        if not (left <= event.x <= right and top <= event.y <= bottom):
            self._drag_start = None
            return
        self._drag_start = (event.x, event.y)
        self.canvas.coords(self._selection, event.x, event.y, event.x, event.y)

    def _update_selection(self, event):
        if self._drag_start is None:
            return
        x, y = self._clamp_to_image(event.x, event.y)
        self.canvas.coords(
            self._selection,
            self._drag_start[0],
            self._drag_start[1],
            x,
            y,
        )

    def _finish_selection(self, event):
        self._update_selection(event)
        self._drag_start = None

    def _crop_box(self):
        x1, y1, x2, y2 = self.canvas.coords(self._selection)
        display_left, display_top, display_right, display_bottom = self._image_bounds
        left, right = sorted((x1, x2))
        top, bottom = sorted((y1, y2))
        scale_x = self._image.width / (display_right - display_left)
        scale_y = self._image.height / (display_bottom - display_top)
        crop_left = max(
            0,
            min(self._image.width - 1, round((left - display_left) * scale_x)),
        )
        crop_top = max(
            0,
            min(self._image.height - 1, round((top - display_top) * scale_y)),
        )
        crop_right = max(
            crop_left + 1,
            min(self._image.width, round((right - display_left) * scale_x)),
        )
        crop_bottom = max(
            crop_top + 1,
            min(self._image.height, round((bottom - display_top) * scale_y)),
        )
        return crop_left, crop_top, crop_right, crop_bottom

    def _use_original(self):
        self.on_selected(self.source_path)
        self.window.destroy()

    def _use_crop(self):
        crop_box = self._crop_box()
        if crop_box[2] - crop_box[0] < 20 or crop_box[3] - crop_box[1] < 20:
            messagebox.showerror(
                "Área de corte pequena",
                "Selecione uma área maior para cortar a foto.",
                parent=self.window,
            )
            return
        try:
            output_path = save_cropped_photo(self.source_path, crop_box)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Corte não salvo",
                str(error),
                parent=self.window,
            )
            return
        self.on_selected(output_path)
        self.window.destroy()
