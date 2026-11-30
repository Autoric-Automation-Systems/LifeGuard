"""Editor visual da região da piscina em coordenadas normalizadas."""

import tkinter as tk
from tkinter import messagebox, ttk

from .domain import PoolRegion


class PoolAreaDialog:
    WIDTH = 640
    HEIGHT = 360

    def __init__(self, parent, points=(), image_path=""):
        self.result = None
        self._image_source = None
        if image_path:
            try:
                self._image_source = tk.PhotoImage(master=parent, file=image_path)
            except (tk.TclError, OSError) as error:
                messagebox.showerror(
                    "Imagem indisponível",
                    f"Não foi possível abrir a imagem selecionada:\n{error}",
                    parent=parent,
                )
                self.window = None
                return

        self.window = tk.Toplevel(parent)
        self.window.title("Delimitar espaço da piscina")
        self.window.transient(parent)
        self.window.grab_set()
        self.points = [tuple(point) for point in points]
        self._image_bounds = (0, 0, self.WIDTH, self.HEIGHT)
        self._display_photo = None
        self._instruction = tk.StringVar(
            value=(
                "Contorne a piscina na imagem; clique em três ou mais pontos."
                if self._image_source
                else "Sem imagem escolhida: delimite no quadro ilustrativo."
            )
        )

        ttk.Label(
            self.window,
            textvariable=self._instruction,
            wraplength=self.WIDTH,
        ).pack(anchor="w", padx=12, pady=10)
        ttk.Label(
            self.window,
            text="Sem vídeo conectado: a área salva ainda não filtra detecções.",
            wraplength=self.WIDTH,
        ).pack(anchor="w", padx=12, pady=(0, 8))
        self.canvas = tk.Canvas(
            self.window,
            width=self.WIDTH,
            height=self.HEIGHT,
            background="#e8eef2",
            highlightthickness=1,
            highlightbackground="#708090",
        )
        self.canvas.pack(padx=12)
        self.canvas.bind("<Button-1>", self._add_point)
        self._draw()

        actions = ttk.Frame(self.window)
        actions.pack(fill="x", padx=12, pady=12)
        ttk.Button(actions, text="Limpar pontos", command=self._clear).pack(side="left")
        ttk.Button(actions, text="Cancelar", command=self.window.destroy).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(actions, text="Salvar área", command=self._save).pack(side="right")

    def _add_point(self, event):
        left, top, right, bottom = self._image_bounds
        if not (left <= event.x <= right and top <= event.y <= bottom):
            self._instruction.set("Clique dentro da imagem para marcar o contorno.")
            return
        x = (event.x - left) / (right - left)
        y = (event.y - top) / (bottom - top)
        self.points.append((x, y))
        self._instruction.set("Contorne a piscina; clique em três ou mais pontos.")
        self._draw()

    def _clear(self):
        self.points.clear()
        self._draw()

    def _draw(self):
        self.canvas.delete("all")
        if self._image_source is not None:
            image_width = self._image_source.width()
            image_height = self._image_source.height()
            factor = max(
                1,
                (image_width + self.WIDTH - 1) // self.WIDTH,
                (image_height + self.HEIGHT - 1) // self.HEIGHT,
            )
            self._display_photo = self._image_source.subsample(factor, factor)
            display_width = self._display_photo.width()
            display_height = self._display_photo.height()
            left = (self.WIDTH - display_width) / 2
            top = (self.HEIGHT - display_height) / 2
            self._image_bounds = (
                left,
                top,
                left + display_width,
                top + display_height,
            )
            self.canvas.create_image(
                left, top, image=self._display_photo, anchor="nw"
            )
        else:
            self._image_bounds = (0, 0, self.WIDTH, self.HEIGHT)
            self.canvas.create_rectangle(
                8,
                8,
                self.WIDTH - 8,
                self.HEIGHT - 8,
                fill="#b9d8e8",
                outline="#176b87",
                width=2,
            )

        left, top, right, bottom = self._image_bounds
        pixel_points = [
            (
                left + x * (right - left),
                top + y * (bottom - top),
            )
            for x, y in self.points
        ]
        if len(pixel_points) >= 3:
            flattened = [coordinate for point in pixel_points for coordinate in point]
            self.canvas.create_polygon(
                *flattened,
                fill="#b9d8e8",
                stipple="gray25",
                outline="#176b87",
                width=3,
            )
        elif len(pixel_points) >= 2:
            flattened = [coordinate for point in pixel_points for coordinate in point]
            self.canvas.create_line(*flattened, fill="#176b87", width=3)
        for index, (x, y) in enumerate(pixel_points, start=1):
            self.canvas.create_oval(
                x - 5, y - 5, x + 5, y + 5, fill="#b00020", outline=""
            )
            self.canvas.create_text(
                x + 10, y - 10, text=str(index), fill="#202020", anchor="sw"
            )

    def _save(self):
        try:
            region = PoolRegion(tuple(self.points))
        except ValueError as error:
            messagebox.showerror("Área inválida", str(error), parent=self.window)
            return
        self.result = [list(point) for point in region.points]
        self.window.destroy()
