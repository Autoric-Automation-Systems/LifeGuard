"""Responsive main-screen layout and controls for the pool simulation."""

import tkinter as tk
from tkinter import ttk

from .pool_scene import PoolScene
from .resources import ASSETS_DIR


class MainScreen:
    """Builds the visual-only home screen; application behavior stays in ui.py."""

    BG = "#f3f7fa"
    INK = "#153247"
    MUTED = "#536b7b"

    def __init__(
        self,
        root,
        status,
        on_select_person,
        on_start_submersion,
        on_end_submersion,
        on_start_simulation,
        on_stop_simulation,
        on_dismiss_alert,
        on_add_guardian,
        on_add_dependent,
        on_edit_person,
        on_open_history,
        on_refresh_events,
    ):
        self.root = root
        self.status = status
        self.on_dismiss_alert = on_dismiss_alert
        self.on_select_person = on_select_person
        self.on_edit_person = on_edit_person
        self._people = ()
        self._people_initialized = False
        self._has_picker_choice = False
        self._configure_styles()
        self._build(
            on_start_submersion,
            on_end_submersion,
            on_start_simulation,
            on_stop_simulation,
            on_add_guardian,
            on_add_dependent,
            on_open_history,
            on_refresh_events,
        )

    def _configure_styles(self):
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("LifeGuard.TFrame", background=self.BG)
        style.configure("LifeGuard.TLabel", background=self.BG, foreground=self.INK)
        style.configure(
            "Title.LifeGuard.TLabel",
            background=self.BG,
            foreground=self.INK,
            font=("Segoe UI", 21, "bold"),
        )
        style.configure(
            "Subtitle.LifeGuard.TLabel",
            background=self.BG,
            foreground=self.MUTED,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Primary.LifeGuard.TButton",
            foreground="#ffffff",
            background="#087f8c",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 8),
        )
        style.map(
            "Primary.LifeGuard.TButton",
            foreground=[("disabled", "#eef3f5")],
            background=[("disabled", "#aab9c1"), ("active", "#066875")],
        )

    def _build(
        self,
        on_start_submersion,
        on_end_submersion,
        on_start_simulation,
        on_stop_simulation,
        on_add_guardian,
        on_add_dependent,
        on_open_history,
        on_refresh_events,
    ):
        self.container = ttk.Frame(self.root, style="LifeGuard.TFrame", padding=(20, 14))
        self.container.pack(fill="both", expand=True)
        header = ttk.Frame(self.container, style="LifeGuard.TFrame")
        header.pack(fill="x", pady=(0, 12))
        logo_source = tk.PhotoImage(
            master=self.root,
            file=str(ASSETS_DIR / "logo.png"),
        )
        logo_size = 56
        scale = max(
            1,
            (logo_source.width() + logo_size - 1) // logo_size,
            (logo_source.height() + logo_size - 1) // logo_size,
        )
        self._logo_image = logo_source.subsample(scale, scale)
        self.logo = tk.Canvas(
            header,
            width=logo_size,
            height=logo_size,
            background=self.BG,
            highlightthickness=0,
        )
        self.logo.create_image(
            logo_size / 2,
            logo_size / 2,
            image=self._logo_image,
        )
        self.logo.pack(side="left", padx=(0, 12))
        title_block = ttk.Frame(header, style="LifeGuard.TFrame")
        title_block.pack(side="left", fill="x", expand=True)
        ttk.Label(title_block, text="LifeGuard", style="Title.LifeGuard.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            title_block,
            text="Monitoramento demonstrativo de piscina",
            style="Subtitle.LifeGuard.TLabel",
        ).pack(anchor="w", pady=(1, 0))
        self.mode_badge = tk.StringVar(value="SIMULAÇÃO ESTÁTICA  •  SEM CÂMERA")
        ttk.Label(
            header,
            textvariable=self.mode_badge,
            style="Subtitle.LifeGuard.TLabel",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right", anchor="center", padx=(12, 0))

        self.alert_frame = tk.Frame(
            self.container,
            background="#fff0eb",
            highlightbackground="#c43d2d",
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        self.alert_message = tk.Label(
            self.alert_frame,
            text="",
            background="#fff0eb",
            foreground="#702016",
            font=("Segoe UI", 10, "bold"),
            justify="left",
            anchor="w",
            wraplength=850,
        )
        self.alert_message.pack(side="left", fill="x", expand=True)
        tk.Button(
            self.alert_frame,
            text="Dispensar",
            command=self.on_dismiss_alert,
            relief="flat",
            background="#fff0eb",
            foreground="#702016",
            activebackground="#f8ddd5",
            activeforeground="#702016",
            cursor="hand2",
        ).pack(side="right", padx=(12, 0))

        self.content_frame = ttk.Frame(self.container, style="LifeGuard.TFrame")
        self.content_frame.pack(fill="both", expand=True)
        self.scene_frame = ttk.Frame(self.content_frame, style="LifeGuard.TFrame")
        self.scene_frame.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self.scene = PoolScene(self.scene_frame)
        self.scene.pack(fill="both", expand=True)

        sidebar = ttk.Frame(
            self.content_frame,
            style="LifeGuard.TFrame",
            width=310,
        )
        sidebar.pack(side="right", fill="y")
        sidebar.pack_propagate(False)
        self.tabs = ttk.Notebook(sidebar)
        self.tabs.pack(fill="both", expand=True)
        self._build_choose_tab(
            on_start_submersion,
            on_end_submersion,
            on_start_simulation,
            on_stop_simulation,
        )
        self._build_people_tab(on_add_guardian, on_add_dependent)
        self._build_events_tab(on_open_history, on_refresh_events)

        footer = ttk.Frame(self.container, style="LifeGuard.TFrame")
        footer.pack(fill="x", pady=(10, 0))
        self.selected_person = tk.StringVar(value="Pessoa manual: não selecionada")
        ttk.Label(
            footer,
            textvariable=self.selected_person,
            style="Subtitle.LifeGuard.TLabel",
        ).pack(side="left", padx=(0, 14))
        ttk.Label(
            footer,
            textvariable=self.status,
            style="LifeGuard.TLabel",
            wraplength=950,
        ).pack(side="left", fill="x", expand=True, anchor="w")

    def _build_choose_tab(
        self,
        on_start_submersion,
        on_end_submersion,
        on_start_simulation,
        on_stop_simulation,
    ):
        tab = ttk.Frame(self.tabs, padding=12, style="LifeGuard.TFrame")
        self.tabs.add(tab, text="Escolher")
        ttk.Label(tab, text="Pessoa para controle manual").pack(anchor="w")
        self.person_choice = tk.StringVar(value="Nenhuma pessoa cadastrada")
        self.person_picker = ttk.Combobox(
            tab,
            textvariable=self.person_choice,
            state="disabled",
        )
        self.person_picker.bind(
            "<<ComboboxSelected>>",
            lambda _event: self._select_picker_person(),
        )
        self.person_picker.pack(fill="x", pady=(4, 8))
        self.control_buttons = {
            "select_person": ttk.Button(
                tab,
                text="Selecionar pessoa",
                command=self._select_picker_person,
            ),
            "submerge": ttk.Button(
                tab,
                text="Simular submersão",
                command=on_start_submersion,
            ),
            "surface": ttk.Button(
                tab,
                text="Simular emersão",
                command=on_end_submersion,
            ),
            "start_simulation": ttk.Button(
                tab,
                text="Iniciar modo automático",
                command=on_start_simulation,
                style="Primary.LifeGuard.TButton",
            ),
            "stop_simulation": ttk.Button(
                tab,
                text="Parar modo automático",
                command=on_stop_simulation,
            ),
        }
        self.control_buttons["select_person"].pack(fill="x")
        ttk.Separator(tab).pack(fill="x", pady=12)
        ttk.Label(tab, text="Controle manual").pack(anchor="w")
        self.control_buttons["submerge"].pack(fill="x", pady=(6, 0))
        self.control_buttons["surface"].pack(fill="x", pady=(6, 0))
        ttk.Separator(tab).pack(fill="x", pady=12)
        ttk.Label(tab, text="Simulação").pack(anchor="w")
        self.control_buttons["start_simulation"].pack(fill="x", pady=(6, 0))
        self.control_buttons["stop_simulation"].pack(fill="x", pady=(6, 0))

    def _build_people_tab(self, on_add_guardian, on_add_dependent):
        tab = ttk.Frame(self.tabs, padding=12, style="LifeGuard.TFrame")
        self.tabs.add(tab, text="Cadastros")
        ttk.Label(tab, text="Pesquisar por nome, tipo ou email").pack(anchor="w")
        self.people_search = tk.StringVar()
        search_entry = ttk.Entry(tab, textvariable=self.people_search)
        search_entry.pack(fill="x", pady=(4, 8))
        self.people_search.trace_add("write", lambda *_args: self._populate_people())

        list_frame = ttk.Frame(tab, style="LifeGuard.TFrame")
        list_frame.pack(fill="both", expand=True)
        self.people_tree = ttk.Treeview(
            list_frame,
            columns=("name", "role"),
            show="headings",
            selectmode="browse",
        )
        self.people_tree.heading("name", text="Pessoa")
        self.people_tree.heading("role", text="Tipo")
        self.people_tree.column("name", width=145, anchor="w")
        self.people_tree.column("role", width=105, anchor="w")
        people_scrollbar = ttk.Scrollbar(
            list_frame,
            orient="vertical",
            command=self.people_tree.yview,
        )
        self.people_tree.configure(yscrollcommand=people_scrollbar.set)
        self.people_empty = ttk.Label(
            list_frame,
            text="Nenhum cadastro encontrado.",
            anchor="center",
            justify="center",
        )
        self.people_tree.bind("<<TreeviewSelect>>", self._update_edit_button)
        self.people_scrollbar = people_scrollbar

        self.edit_person_button = ttk.Button(
            tab,
            text="Editar cadastro selecionado",
            command=self._edit_selected_person,
            state="disabled",
        )
        self.edit_person_button.pack(fill="x", pady=(8, 0))
        ttk.Button(
            tab,
            text="Cadastrar responsável",
            command=on_add_guardian,
        ).pack(fill="x", pady=(8, 0))
        ttk.Button(
            tab,
            text="Cadastrar dependente",
            command=on_add_dependent,
        ).pack(fill="x", pady=(8, 0))

    def _build_events_tab(self, on_open_history, on_refresh_events):
        tab = ttk.Frame(self.tabs, padding=12, style="LifeGuard.TFrame")
        self.tabs.add(tab, text="Eventos")
        ttk.Label(tab, text="Eventos recentes").pack(anchor="w", pady=(0, 6))
        list_frame = ttk.Frame(tab, style="LifeGuard.TFrame")
        list_frame.pack(fill="both", expand=True)
        self.event_tree = ttk.Treeview(
            list_frame,
            columns=("person", "event", "time"),
            show="headings",
            selectmode="browse",
        )
        for column, heading, column_width in (
            ("person", "Pessoa", 90),
            ("event", "Evento", 85),
            ("time", "Hora", 80),
        ):
            self.event_tree.heading(column, text=heading)
            self.event_tree.column(column, width=column_width, anchor="w")
        event_scrollbar = ttk.Scrollbar(
            list_frame,
            orient="vertical",
            command=self.event_tree.yview,
        )
        self.event_tree.configure(yscrollcommand=event_scrollbar.set)
        self.events_empty = ttk.Label(
            list_frame,
            text="Nenhum evento registrado.",
            anchor="center",
            justify="center",
        )
        self.event_scrollbar = event_scrollbar
        ttk.Button(
            tab,
            text="Atualizar eventos",
            command=on_refresh_events,
        ).pack(fill="x", pady=(8, 0))
        ttk.Button(
            tab,
            text="Abrir histórico completo",
            command=on_open_history,
        ).pack(fill="x", pady=(8, 0))

    def update_scene(self, image_path, pool_region, markers):
        self.scene.update_scene(image_path, pool_region, markers)

    def set_people(self, people, selected_person_id=None):
        people = tuple(people)
        if not self._people_initialized or people != self._people:
            self._people = people
            self._populate_people()
            self._people_initialized = True

        labels = [f"{person.name} — {person.role}" for person in people]
        self.person_picker.configure(values=labels)
        selected_index = next(
            (
                index
                for index, person in enumerate(people)
                if person.id == selected_person_id
            ),
            -1,
        )
        self._has_picker_choice = selected_index >= 0
        if selected_index >= 0:
            self.person_picker.current(selected_index)
        else:
            self.person_picker.set(
                "Selecione uma pessoa" if people else "Nenhuma pessoa cadastrada"
            )
        self._update_edit_button()

    def _select_picker_person(self):
        index = self.person_picker.current()
        if 0 <= index < len(self._people):
            self.on_select_person(self._people[index].id)

    def _populate_people(self):
        for item in self.people_tree.get_children():
            self.people_tree.delete(item)
        query = self.people_search.get().strip().casefold()
        matches = [
            person
            for person in self._people
            if not person.is_unknown
            and query
            in f"{person.name} {person.role} {person.email}".casefold()
        ]
        if matches:
            self.people_empty.pack_forget()
            self.people_tree.pack(side="left", fill="both", expand=True)
            self.people_scrollbar.pack(side="right", fill="y")
            for person in matches:
                self.people_tree.insert(
                    "",
                    "end",
                    iid=str(person.id),
                    values=(person.name, person.role),
                )
        else:
            self.people_tree.pack_forget()
            self.people_scrollbar.pack_forget()
            self.people_empty.pack(fill="both", expand=True)
        self._update_edit_button()

    def _update_edit_button(self, _event=None):
        selection = self.people_tree.selection()
        if not selection:
            self.edit_person_button.configure(state="disabled")
            return
        person_id = int(selection[0])
        person = next(
            (person for person in self._people if person.id == person_id),
            None,
        )
        self.edit_person_button.configure(
            state="normal" if person and not person.is_unknown else "disabled"
        )

    def _edit_selected_person(self):
        selection = self.people_tree.selection()
        if selection:
            self.on_edit_person(int(selection[0]))

    def set_events(self, events):
        for item in self.event_tree.get_children():
            self.event_tree.delete(item)
        if events:
            self.events_empty.pack_forget()
            self.event_tree.pack(side="left", fill="both", expand=True)
            self.event_scrollbar.pack(side="right", fill="y")
        else:
            self.event_tree.pack_forget()
            self.event_scrollbar.pack_forget()
            self.events_empty.pack(fill="both", expand=True)
        labels = {
            "submersao": "Submersão",
            "emersao": "Emersão",
            "tempo_excedido": "Limite",
        }
        for event in events[:10]:
            timestamp = event["occurred_at"].replace("T", " ")[:16]
            self.event_tree.insert(
                "",
                "end",
                iid=str(event["id"]),
                values=(
                    event["person_name"],
                    labels[event["event_type"]],
                    timestamp,
                ),
            )

    def set_alert(self, message):
        self.alert_message.configure(text=message)
        if message:
            self.alert_frame.pack(
                fill="x",
                before=self.content_frame,
                pady=(0, 10),
            )
        else:
            self.alert_frame.pack_forget()

    def set_control_states(
        self,
        running,
        has_selected_person,
        selected_underwater,
        has_manual_submersion,
    ):
        states = {
            "start_simulation": "disabled" if running or has_manual_submersion else "normal",
            "stop_simulation": "normal" if running else "disabled",
            "select_person": (
                "normal" if self._has_picker_choice and not running else "disabled"
            ),
            "submerge": (
                "normal"
                if has_selected_person and not selected_underwater and not running
                else "disabled"
            ),
            "surface": (
                "normal"
                if has_selected_person and selected_underwater and not running
                else "disabled"
            ),
        }
        for key, state in states.items():
            self.control_buttons[key].configure(state=state)
        self.person_picker.configure(
            state="readonly" if self._people and not running else "disabled"
        )

    def set_selected_person(self, name=None, underwater=False):
        if name is None:
            self.selected_person.set("Pessoa manual: não selecionada")
        else:
            state = " • submersa" if underwater else ""
            self.selected_person.set(f"Pessoa manual: {name}{state}")

    def set_simulation_running(self, running):
        if running:
            self.mode_badge.set("SIMULAÇÃO AUTOMÁTICA  •  SEM CÂMERA")
        else:
            self.mode_badge.set("SIMULAÇÃO ESTÁTICA  •  SEM CÂMERA")
