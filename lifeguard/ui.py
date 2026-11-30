"""Tk application coordinator for the LifeGuard pool simulator."""

import os
import threading
import tkinter as tk
import urllib.error

from .domain import PoolRegion, UnderwaterMonitor
from .event_history import EventHistory
from .help_dialog import HelpDialogs
from .integrations import trigger_home_assistant
from .main_view import MainScreen
from .people_dialogs import PeopleDialogs
from .presentation import build_scene_markers
from .resources import ASSETS_DIR
from .settings_dialog import SettingsDialog
from .simulation import AutomaticSimulation
from .storage import LocalStore, default_data_path


class LifeGuardApp:
    def __init__(self, root, store=None):
        self.root = root
        self.store = store or LocalStore(default_data_path())
        self.settings = self.store.load_settings()
        self.monitor = UnderwaterMonitor(self.settings.get("threshold_seconds", 10))
        pool_region_points = self.settings.get("pool_region") or []
        self.pool_region = (
            PoolRegion(tuple(tuple(point) for point in pool_region_points))
            if pool_region_points
            else None
        )
        self.submerged = set()
        self.people_by_id = {}
        self.selected_person_id = None
        self.simulation = AutomaticSimulation(self.store, self.monitor, self.pool_region)
        self.status = tk.StringVar(value="Modo demonstrativo: piscina e pessoas simuladas.")
        self._tick_after = None
        self._simulation_after = None
        self._closing = False
        self.control_menu = None
        self._control_menu_indices = {}
        self._active_alerts = {}
        self._dismissed_alerts = set()
        self.help_dialogs = HelpDialogs(root)
        self._window_icon = tk.PhotoImage(
            master=root,
            file=str(ASSETS_DIR / "favicon_io" / "favicon-32x32.png"),
        )
        root.iconphoto(True, self._window_icon)
        if os.name == "nt":
            root.iconbitmap(
                default=str(ASSETS_DIR / "favicon_io" / "favicon.ico")
            )

        root.title("LifeGuard — Simulação de piscina")
        root.geometry("1180x760")
        root.minsize(860, 580)
        self._build_menu()
        self.history = EventHistory(root, self.store, self._history_status)
        self.people_dialogs = PeopleDialogs(
            root,
            self.store,
            on_saved=self._registration_saved,
            on_selected=self.select_person,
            on_unknown=self._unknown_person_added,
        )
        self.screen = MainScreen(
            root,
            self.status,
            self.select_person,
            self.start_submersion,
            self.end_submersion,
            self.start_automatic_simulation,
            self.stop_automatic_simulation,
            self._dismiss_alerts,
            lambda: self.people_dialogs.open_form("Responsável"),
            lambda: self.people_dialogs.open_form("Dependente"),
            self.edit_person,
            self.open_event_history,
            self.refresh_events_panel,
        )
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh_people()
        self.refresh_events_panel()
        self._tick_after = self.root.after(500, self._tick)

    def _build_menu(self):
        menu = tk.Menu(self.root)
        navigation_menu = tk.Menu(menu, tearoff=False)
        navigation_menu.add_command(
            label="Monitoramento da piscina", command=self.focus_monitoring
        )
        navigation_menu.add_command(
            label="Pessoas e cadastros", command=self.people_menu
        )
        navigation_menu.add_command(
            label="Eventos e histórico", command=self.open_event_history
        )
        menu.add_cascade(label="Navegação", menu=navigation_menu)

        registration_menu = tk.Menu(menu, tearoff=False)
        registration_menu.add_command(
            label="Cadastrar responsável",
            command=lambda: self.people_dialogs.open_form("Responsável"),
        )
        registration_menu.add_command(
            label="Cadastrar dependente",
            command=lambda: self.people_dialogs.open_form("Dependente"),
        )
        menu.add_cascade(label="Cadastro", menu=registration_menu)

        self.control_menu = tk.Menu(menu, tearoff=False)
        self._add_control_menu_item(
            "select_person", "Selecionar pessoa", self.people_menu
        )
        self._add_control_menu_item(
            "submerge", "Simular submersão", self.start_submersion, "disabled"
        )
        self._add_control_menu_item(
            "surface", "Simular emersão", self.end_submersion, "disabled"
        )
        self.control_menu.add_separator()
        self._add_control_menu_item(
            "start_simulation",
            "Iniciar modo automático",
            self.start_automatic_simulation,
        )
        self._add_control_menu_item(
            "stop_simulation",
            "Parar modo automático",
            self.stop_automatic_simulation,
            "disabled",
        )
        menu.add_cascade(label="Controle", menu=self.control_menu)

        settings_menu = tk.Menu(menu, tearoff=False)
        settings_menu.add_command(label="Configurações", command=self.open_settings)
        menu.add_cascade(label="Configurações", menu=settings_menu)

        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(
            label="Conteúdo da Ajuda", command=self.help_dialogs.show_contents
        )
        help_menu.add_separator()
        help_menu.add_command(
            label="Sobre o LifeGuard", command=self.help_dialogs.show_about
        )
        menu.add_cascade(label="Ajuda", menu=help_menu)
        self.root.configure(menu=menu)

    def _add_control_menu_item(self, key, label, command, state="normal"):
        self.control_menu.add_command(label=label, command=command, state=state)
        self._control_menu_indices[key] = self.control_menu.index("end")

    def _refresh_control_menu(self):
        if self.control_menu is None:
            return
        running = self.simulation.running
        selected = self.selected_person_id is not None
        submerged = self.selected_person_id in self.submerged
        states = {
            "select_person": "disabled" if running else "normal",
            "submerge": "normal" if selected and not submerged and not running else "disabled",
            "surface": "normal" if selected and submerged and not running else "disabled",
            "start_simulation": "disabled" if running or self.submerged else "normal",
            "stop_simulation": "normal" if running else "disabled",
        }
        for key, state in states.items():
            self.control_menu.entryconfigure(self._control_menu_indices[key], state=state)
        if hasattr(self, "screen"):
            self.screen.set_control_states(
                running,
                selected,
                submerged,
                bool(self.submerged),
            )

    def focus_monitoring(self):
        self.root.deiconify()
        self.root.lift()

    def people_menu(self):
        self.people_dialogs.open()

    def edit_person(self, person_id):
        person = self.people_by_id.get(person_id)
        if person is not None and not person.is_unknown:
            self.people_dialogs.open_form(person.role, person=person)

    def _history_status(self, message):
        self.status.set(message)
        self.refresh_events_panel()

    def refresh_events_panel(self):
        if not self._closing and hasattr(self, "screen"):
            self.screen.set_events(self.store.events()[:10])

    def _registration_saved(self):
        self.refresh_people()
        self.refresh_events_panel()

    def _refresh_event_views(self):
        self.history.refresh()
        self.refresh_events_panel()

    def refresh_people(self):
        self.people_by_id = {person.id: person for person in self.store.people()}
        if self.selected_person_id not in self.people_by_id:
            self.selected_person_id = None
        selected = self.people_by_id.get(self.selected_person_id)
        underwater = bool(
            selected
            and (
                selected.id in self.submerged
                or (
                    selected.id in self.simulation.people
                    and self.simulation.people[selected.id].underwater
                )
            )
        )
        if hasattr(self, "screen"):
            self.screen.set_selected_person(selected.name if selected else None, underwater)
            self.screen.set_people(
                tuple(self.people_by_id.values()),
                self.selected_person_id,
            )
            self._draw_pool_scene()
        self._refresh_control_menu()

    def _draw_pool_scene(self):
        if self._closing or not hasattr(self, "screen"):
            return
        markers = build_scene_markers(
            self.people_by_id,
            self.simulation.people,
            self.submerged,
            self.monitor,
            self.selected_person_id,
            self.pool_region,
        )
        self.screen.update_scene(
            self.settings.get("pool_image_path"),
            self.settings.get("pool_region"),
            markers,
        )

    def select_person(self, person_id):
        if person_id in self.people_by_id:
            self.selected_person_id = person_id
            self.refresh_people()
            person = self.people_by_id[person_id]
            self.status.set(f"Pessoa selecionada para controle manual: {person.name}.")

    def _unknown_person_added(self, person_id):
        self.refresh_people()
        self.select_person(person_id)
        person = self.people_by_id[person_id]
        self.status.set(
            f"{person.name} adicionada como pessoa simulada. Nenhuma câmera ou foto foi capturada."
        )

    def start_submersion(self):
        person_id = self.selected_person_id
        if person_id is None:
            self.status.set("Selecione uma pessoa antes de iniciar uma submersão simulada.")
            return
        if person_id not in self.submerged:
            self.submerged.add(person_id)
            self.monitor.update(person_id, True)
            self.store.record_event(person_id, "submersao")
            self.status.set("Submersão simulada iniciada.")
            self.refresh_people()
            self._refresh_event_views()

    def end_submersion(self):
        person_id = self.selected_person_id
        if person_id is not None and person_id in self.submerged:
            elapsed = self.monitor.elapsed(person_id)
            self.submerged.discard(person_id)
            self.monitor.update(person_id, False)
            self._clear_alert(person_id)
            self.store.record_event(person_id, "emersao", elapsed_seconds=elapsed)
            self.status.set("Emersão simulada registrada; temporizador reiniciado.")
            self.refresh_people()
            self._refresh_event_views()

    def _tick(self):
        self._tick_after = None
        if self._closing:
            return
        for person_id in tuple(self.submerged):
            if self.monitor.update(person_id, True):
                self._raise_alarm(person_id)
        self.refresh_people()
        self._tick_after = self.root.after(500, self._tick)

    def start_automatic_simulation(self):
        if self.simulation.running:
            return
        if self.submerged:
            self.status.set(
                "Registre a emersão das pessoas no modo manual antes de iniciar "
                "a simulação automática."
            )
            return
        self.simulation.start()
        self.screen.set_simulation_running(True)
        if any(not person.is_unknown for person in self.store.people()):
            message = (
                "Simulação automática de pessoas cadastradas iniciada; "
                "retratos locais são apenas visuais."
            )
        else:
            message = (
                "Sem cadastros: simulação automática demonstrativa iniciada "
                "com Pessoa1/Pessoa2."
            )
        self.status.set(
            f"{message} Os alertas desta simulação não acionam o Home Assistant."
        )
        self.refresh_people()
        self._simulation_after = self.root.after(1000, self._automatic_simulation_tick)

    def stop_automatic_simulation(self):
        if self._simulation_after is not None:
            self.root.after_cancel(self._simulation_after)
            self._simulation_after = None
        if not self.simulation.running:
            return
        self.simulation.stop()
        self.screen.set_simulation_running(False)
        for person_id in self.simulation.people:
            self._clear_alert(person_id)
        self.status.set("Simulação automática parada.")
        self.refresh_people()
        self._refresh_event_views()

    def _automatic_simulation_tick(self):
        self._simulation_after = None
        if self._closing or not self.simulation.running:
            return
        for person_id in self.simulation.tick():
            self._notify_automatic_alert(person_id)
        for person_id, person in self.simulation.people.items():
            if not person.underwater:
                self._clear_alert(person_id)
        self.refresh_people()
        self._refresh_event_views()
        self._simulation_after = self.root.after(1000, self._automatic_simulation_tick)

    def _notify_automatic_alert(self, person_id):
        person = self.people_by_id.get(person_id)
        name = person.name if person else "Pessoa simulada"
        self._show_alert(
            person_id,
            f"ALERTA SIMULADO: {name} excedeu {self.monitor.threshold_seconds} segundos.",
        )
        self.status.set("Alerta simulado registrado; consulte o aviso destacado.")
        self._play_local_alert()

    def _show_alert(self, person_id, message):
        self._active_alerts[person_id] = message
        self._dismissed_alerts.discard(person_id)
        self._refresh_alert()

    def _clear_alert(self, person_id):
        self._active_alerts.pop(person_id, None)
        self._dismissed_alerts.discard(person_id)
        self._refresh_alert()

    def _dismiss_alerts(self):
        self._dismissed_alerts.update(self._active_alerts)
        self._refresh_alert()

    def _refresh_alert(self):
        if not hasattr(self, "screen"):
            return
        messages = [
            message
            for person_id, message in self._active_alerts.items()
            if person_id not in self._dismissed_alerts
        ]
        self.screen.set_alert("\n".join(messages))

    def _play_local_alert(self):
        try:
            if os.name == "nt":
                import winsound

                winsound.MessageBeep(winsound.MB_ICONHAND)
            else:
                self.root.bell()
        except OSError as error:
            self.status.set(f"Alerta: falha ao emitir som local: {error}")

    def close(self):
        self._closing = True
        for callback_id in (self._tick_after, self._simulation_after):
            if callback_id is not None:
                try:
                    self.root.after_cancel(callback_id)
                except tk.TclError:
                    pass
        self._tick_after = self._simulation_after = None
        if self.simulation.running:
            self.simulation.stop()
        self.root.destroy()

    def _raise_alarm(self, person_id):
        person = self.people_by_id.get(person_id)
        name = person.name if person else "Pessoa cadastrada"
        self.store.record_event(
            person_id, "tempo_excedido", elapsed_seconds=self.monitor.elapsed(person_id)
        )
        self.status.set("Alerta simulado registrado; consulte o aviso destacado.")
        self._show_alert(
            person_id,
            f"ALERTA SIMULADO: {name} excedeu {self.monitor.threshold_seconds} segundos.",
        )
        self._refresh_event_views()
        self._play_local_alert()
        token = os.environ.get("LIFEGUARD_HA_TOKEN", "")
        threading.Thread(
            target=self._send_home_assistant,
            args=(person_id, token),
            daemon=True,
        ).start()

    def _send_home_assistant(self, _person_id, token):
        base_url = self.settings.get("ha_url", "")
        entity_id = self.settings.get("ha_entity", "")
        try:
            trigger_home_assistant(base_url, entity_id, token)
        except (ValueError, OSError, urllib.error.URLError) as error:
            message = f"Home Assistant não acionado: {error}"
        else:
            message = "Home Assistant acionado."
        if not self._closing:
            self.root.after(0, lambda: self.status.set(message))

    def open_event_history(self):
        self.history.open()

    def open_settings(self):
        SettingsDialog(
            self.root,
            self.settings,
            self.monitor.threshold_seconds,
            self._save_settings,
        )

    def _save_settings(self, threshold_seconds, settings):
        self.monitor.threshold_seconds = threshold_seconds
        self.settings = settings
        pool_region_points = settings.get("pool_region") or []
        self.pool_region = (
            PoolRegion(tuple(tuple(point) for point in pool_region_points))
            if pool_region_points
            else None
        )
        self.simulation.set_pool_region(self.pool_region)
        self.store.save_settings(self.settings)
        self.status.set("Configurações salvas. Fonte demonstrativa: piscina simulada.")
        self.refresh_people()
