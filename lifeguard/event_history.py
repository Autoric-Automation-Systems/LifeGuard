"""Persistent event-history window, separate from the monitoring home screen."""

import tkinter as tk
from tkinter import messagebox, ttk


class EventHistory:
    LABELS = {
        "submersao": "Submersão",
        "emersao": "Emersão",
        "tempo_excedido": "Tempo excedido",
    }

    def __init__(self, parent, store, on_status):
        self.parent = parent
        self.store = store
        self.on_status = on_status
        self.window = None
        self.tree = None

    def open(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.lift()
            self.refresh()
            return
        self.window = tk.Toplevel(self.parent)
        dialog = self.window
        dialog.title("Eventos e histórico")
        dialog.geometry("800x390")
        dialog.minsize(620, 280)
        columns = ("person", "event", "timestamp", "elapsed")
        table_frame = ttk.Frame(dialog)
        table_frame.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=12)
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        for column, heading, width in (
            ("person", "Pessoa", 190),
            ("event", "Evento", 150),
            ("timestamp", "Data e hora", 260),
            ("elapsed", "Tempo (s)", 100),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="w")
        self.scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        self.empty_state = ttk.Label(
            table_frame,
            text="Nenhum evento registrado ainda.",
            anchor="center",
            justify="center",
        )
        ttk.Button(
            dialog, text="Apagar todo o histórico", command=self.delete
        ).pack(side="right", anchor="se", padx=12, pady=12)
        dialog.bind(
            "<Destroy>",
            lambda event: self._on_destroy(dialog, event),
        )
        self.refresh()

    def _on_destroy(self, dialog, event):
        if event.widget is dialog:
            self.window = None
            self.tree = None

    def refresh(self):
        if self.tree is None or self.window is None or not self.window.winfo_exists():
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        events = self.store.events()
        if events:
            self.empty_state.pack_forget()
            self.tree.pack(side="left", fill="both", expand=True)
            self.scrollbar.pack(side="right", fill="y")
        else:
            self.tree.pack_forget()
            self.scrollbar.pack_forget()
            self.empty_state.pack(fill="both", expand=True)
        for event in events:
            elapsed = event["elapsed_seconds"]
            self.tree.insert(
                "",
                "end",
                values=(
                    event["person_name"],
                    self.LABELS[event["event_type"]],
                    event["occurred_at"],
                    elapsed if elapsed is not None else "—",
                ),
            )

    def delete(self):
        if not messagebox.askyesno(
            "Apagar histórico",
            "Isso apagará permanentemente todos os eventos registrados. Continuar?",
            parent=self.window,
        ):
            return
        deleted_count = self.store.delete_events()
        self.refresh()
        self.on_status(f"Histórico apagado: {deleted_count} evento(s) removido(s).")
