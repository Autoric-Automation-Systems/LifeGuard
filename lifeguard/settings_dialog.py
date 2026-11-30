"""Janela de configurações e edição da área da piscina."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .domain import PoolRegion
from .pool_area_dialog import PoolAreaDialog


class SettingsDialog:
    def __init__(self, parent, settings, threshold_seconds, on_save):
        self.window = tk.Toplevel(parent)
        self.window.title("Configurações")
        self.window.transient(parent)
        self.window.grab_set()
        self.settings = dict(settings)
        self.on_save = on_save
        self.pool_region = list(self.settings.get("pool_region") or [])

        self._build_image_picker()
        self._build_threshold(threshold_seconds)
        self._build_simulation_notice()
        self._build_pool_area()
        self._build_home_assistant()
        ttk.Button(
            self.window, text="Salvar configurações", command=self._save
        ).pack(pady=16)

    def _build_image_picker(self):
        ttk.Label(self.window, text="Imagem estática da piscina (opcional)").pack(
            anchor="w", padx=16, pady=(16, 2)
        )
        self.pool_image = tk.StringVar(value=self.settings.get("pool_image_path", ""))
        row = ttk.Frame(self.window)
        row.pack(fill="x", padx=16)
        ttk.Entry(row, textvariable=self.pool_image).pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(row, text="Escolher...", command=self._choose_pool_image).pack(
            side="left", padx=(6, 0)
        )
        ttk.Label(
            self.window,
            text="Tk PhotoImage: PNG, GIF, PGM e PPM (GIF exibe o primeiro quadro).",
            wraplength=420,
        ).pack(anchor="w", padx=16, pady=(3, 0))

    def _build_threshold(self, threshold_seconds):
        ttk.Label(self.window, text="Tempo submerso para alerta (segundos)").pack(
            anchor="w", padx=16, pady=(16, 2)
        )
        self.threshold = tk.StringVar(value=str(threshold_seconds))
        ttk.Entry(self.window, textvariable=self.threshold).pack(padx=16, fill="x")

    def _build_simulation_notice(self):
        ttk.Label(
            self.window,
            text="Esta versão usa imagem estática e estados simulados; não há câmera conectada nem detecção real.",
            wraplength=420,
        ).pack(anchor="w", padx=16, pady=(10, 0))

    def _build_pool_area(self):
        ttk.Label(self.window, text="Espaço da piscina").pack(
            anchor="w", padx=16, pady=(10, 2)
        )
        self.pool_area_status = tk.StringVar(
            value=self._pool_area_label(self.pool_region)
        )
        row = ttk.Frame(self.window)
        row.pack(fill="x", padx=16)
        ttk.Label(row, textvariable=self.pool_area_status).pack(side="left")
        ttk.Button(row, text="Delimitar área...", command=self._edit_pool_area).pack(
            side="right"
        )

    def _build_home_assistant(self):
        ttk.Label(self.window, text="Home Assistant: URL base").pack(
            anchor="w", padx=16, pady=(10, 2)
        )
        self.ha_url = tk.StringVar(value=self.settings.get("ha_url", ""))
        ttk.Entry(self.window, textvariable=self.ha_url).pack(padx=16, fill="x")
        ttk.Label(
            self.window, text="Entidade de alarme (ex.: switch.alarme_piscina)"
        ).pack(anchor="w", padx=16, pady=(8, 2))
        self.ha_entity = tk.StringVar(value=self.settings.get("ha_entity", ""))
        ttk.Entry(self.window, textvariable=self.ha_entity).pack(padx=16, fill="x")
        ttk.Label(
            self.window,
            text="O token é lido de LIFEGUARD_HA_TOKEN e não é salvo no cadastro.",
            wraplength=400,
        ).pack(anchor="w", padx=16, pady=(8, 0))

    def _choose_pool_image(self):
        path = filedialog.askopenfilename(
            parent=self.window,
            title="Escolher imagem estática da piscina",
            filetypes=(
                ("Imagens Tk PhotoImage", "*.png *.gif *.pgm *.ppm"),
                ("Todos os arquivos", "*.*"),
            ),
        )
        if path:
            self.pool_image.set(path)

    def _edit_pool_area(self):
        area_dialog = PoolAreaDialog(
            self.window,
            self.pool_region,
            image_path=self.pool_image.get().strip(),
        )
        if area_dialog.window is None:
            return
        self.window.wait_window(area_dialog.window)
        if area_dialog.result is not None:
            self.pool_region = area_dialog.result
            self.pool_area_status.set(self._pool_area_label(self.pool_region))

    def _save(self):
        try:
            threshold_seconds = int(self.threshold.get())
            if threshold_seconds < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Configuração inválida",
                "O tempo de alerta deve ser um número inteiro maior que zero.",
                parent=self.window,
            )
            return
        pool_image_path = self.pool_image.get().strip()
        if pool_image_path:
            try:
                tk.PhotoImage(master=self.window, file=pool_image_path)
            except (tk.TclError, OSError) as error:
                messagebox.showerror(
                    "Imagem indisponível",
                    "Não foi possível abrir a imagem selecionada. "
                    "Escolha um arquivo PNG, GIF, PGM ou PPM válido ou limpe o campo.\n\n"
                    f"{error}",
                    parent=self.window,
                )
                return
        settings = {
            **self.settings,
            "ha_url": self.ha_url.get().strip(),
            "ha_entity": self.ha_entity.get().strip(),
            "pool_region": self.pool_region,
            "pool_image_path": pool_image_path,
            "threshold_seconds": threshold_seconds,
        }
        self.on_save(threshold_seconds, settings)
        self.window.destroy()

    @staticmethod
    def _pool_area_label(points):
        try:
            region = PoolRegion(tuple(tuple(point) for point in points))
        except (TypeError, ValueError):
            return "Área não delimitada"
        return f"Área configurada ({len(region.points)} pontos)"
