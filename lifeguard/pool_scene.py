"""Canvas da piscina, seu contorno e os marcadores simulados."""

import tkinter as tk

from .presentation import place_marker_labels
from .thumbnails import ThumbnailCache


class PoolScene(tk.Canvas):
    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            background="#eaf2f6",
            highlightthickness=0,
            borderwidth=0,
            **kwargs,
        )
        self._image_path = ""
        self._image_source = None
        self._display_photo = None
        self._display_portraits = []
        self._pool_region = []
        self._markers = []
        self._thumbnail_cache = ThumbnailCache()
        self.bind("<Configure>", self._redraw)

    def update_scene(self, image_path, pool_region, markers):
        image_path = image_path or ""
        if image_path != self._image_path:
            self._image_path = image_path
            self._image_source = None
            if image_path:
                try:
                    self._image_source = tk.PhotoImage(file=image_path)
                except (tk.TclError, OSError):
                    self._image_source = None
        self._pool_region = pool_region or []
        self._markers = tuple(markers)
        self._redraw()

    def _redraw(self, _event=None):
        self.delete("all")
        width = max(self.winfo_width(), 2)
        height = max(self.winfo_height(), 2)
        bounds = (width * 0.08, height * 0.08, width * 0.92, height * 0.92)

        if self._image_path and self._image_source is not None:
            bounds = self._draw_image(width, height)
        elif self._image_path:
            self.create_text(
                width / 2,
                height / 2,
                text="Imagem indisponível\nEscolha PNG, GIF, PGM ou PPM nas configurações.",
                fill="#8b2635",
                font=("Segoe UI", 11, "bold"),
                justify="center",
            )
        else:
            self._draw_illustration(width, height, bounds)

        self._draw_region(bounds)
        self._draw_markers(bounds)

    def _draw_image(self, width, height):
        source = self._image_source
        available_width = max(1, int(width - 16))
        available_height = max(1, int(height - 16))
        factor = max(
            1,
            (source.width() + available_width - 1) // available_width,
            (source.height() + available_height - 1) // available_height,
        )
        photo = source.subsample(factor, factor)
        photo_width, photo_height = photo.width(), photo.height()
        left = (width - photo_width) / 2
        top = (height - photo_height) / 2
        bounds = (left, top, left + photo_width, top + photo_height)
        self.create_image(left, top, image=photo, anchor="nw")
        self._display_photo = photo
        return bounds

    def _draw_illustration(self, width, height, bounds):
        self.create_rectangle(0, 0, width, height, fill="#e8eef2", outline="")
        self.create_text(
            width / 2,
            height * 0.06,
            text="Piscina ilustrativa — imagem estática opcional nas configurações",
            fill="#334e60",
            anchor="n",
            font=("Segoe UI", 10),
        )
        self.create_rectangle(
            bounds[0],
            bounds[1],
            bounds[2],
            bounds[3],
            fill="#b9e2ef",
            outline="#087e9b",
            width=3,
        )

    def _draw_region(self, bounds):
        if self._pool_region:
            polygon = [
                coordinate
                for x, y in self._pool_region
                for coordinate in (
                    bounds[0] + x * (bounds[2] - bounds[0]),
                    bounds[1] + y * (bounds[3] - bounds[1]),
                )
            ]
            self.create_polygon(
                *polygon,
                fill="#41a9bd",
                stipple="gray25",
                outline="#075a70",
                width=4,
            )
        elif self._image_path:
            self.create_text(
                bounds[0] + 8,
                bounds[1] + 8,
                text="Área da piscina não delimitada",
                anchor="nw",
                fill="#153247",
                font=("Segoe UI", 10, "bold"),
            )

    def _draw_markers(self, bounds):
        self._display_portraits = []
        width = max(self.winfo_width(), 2)
        height = max(self.winfo_height(), 2)
        label_width = max(1, min(210, width - 16))
        marker_font = ("Segoe UI", 9, "bold")
        rendered_markers = []
        points = []
        label_sizes = []

        for marker in self._markers:
            x = bounds[0] + marker["x"] * (bounds[2] - bounds[0])
            y = bounds[1] + marker["y"] * (bounds[3] - bounds[1])
            color = "#b42335" if marker["underwater"] else "#087e9b"
            state = "SUBMERSA" if marker["underwater"] else "SUPERFÍCIE"
            if marker["alerted"]:
                state = "ALERTA SIMULADO"
                color = "#9d1727"
            radius = 24
            photo = self._thumbnail_cache.get_photo(
                self, marker.get("face_path", ""), (radius * 2, radius * 2)
            )
            if photo is not None:
                self._display_portraits.append(photo)
                self.create_image(x, y, image=photo)
                self.create_oval(
                    x - radius,
                    y - radius,
                    x + radius,
                    y + radius,
                    outline="#ffffff",
                    width=3,
                )
            else:
                self.create_oval(
                    x - radius,
                    y - radius,
                    x + radius,
                    y + radius,
                    fill=color,
                    outline="#ffffff",
                    width=3,
                )
                self.create_text(
                    x,
                    y,
                    text="SEM\nFOTO",
                    fill="#ffffff",
                    font=("Segoe UI", 7, "bold"),
                    justify="center",
                )
            label = f"{marker['name']}\nSIMULADO · {state}"
            text_id = self.create_text(
                0,
                0,
                text=label,
                fill=color,
                font=marker_font,
                width=max(1, label_width - 12),
                justify="center",
            )
            text_bounds = self.bbox(text_id)
            label_height = max(
                40,
                text_bounds[3] - text_bounds[1] + 12 if text_bounds else 40,
            )
            points.append((x, y))
            label_sizes.append((label_width, label_height))
            rendered_markers.append((text_id, color))

        label_boxes = place_marker_labels(
            points, label_sizes, width, height, marker_radius=24
        )
        for (text_id, color), box in zip(rendered_markers, label_boxes):
            left, top, right, bottom = box
            rectangle = self.create_rectangle(
                left,
                top,
                right,
                bottom,
                fill="#ffffff",
                outline=color,
                width=1,
                stipple="gray75",
            )
            self.tag_lower(rectangle, text_id)
            center_x = (left + right) / 2
            center_y = (top + bottom) / 2
            self.coords(text_id, center_x, center_y)
