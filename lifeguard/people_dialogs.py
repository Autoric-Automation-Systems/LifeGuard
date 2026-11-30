"""Dialogs for selecting people and maintaining local registrations."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .domain import format_brazilian_phone
from .photo_crop_dialog import PhotoCropDialog


class PeopleDialogs:
    def __init__(self, parent, store, on_saved, on_selected, on_unknown):
        self.parent = parent
        self.store = store
        self.on_saved = on_saved
        self.on_selected = on_selected
        self.on_unknown = on_unknown

    def open(self):
        dialog = tk.Toplevel(self.parent)
        dialog.title("Pessoas e cadastros")
        dialog.transient(self.parent)
        dialog.grab_set()
        ttk.Label(
            dialog,
            text="Selecione uma pessoa para o modo manual ou crie um cadastro.",
            wraplength=400,
        ).pack(anchor="w", padx=16, pady=(16, 8))
        people = self.store.people()
        names = [f"{person.name} — {person.role}" for person in people]
        selected = tk.StringVar(
            value="Selecione uma pessoa" if names else "Nenhuma pessoa cadastrada"
        )
        picker = ttk.Combobox(
            dialog,
            textvariable=selected,
            values=names,
            state="readonly" if names else "disabled",
            width=42,
        )
        picker.pack(fill="x", padx=16)
        actions = ttk.Frame(dialog)
        actions.pack(fill="x", padx=16, pady=12)

        def choose_person():
            index = picker.current()
            if 0 <= index < len(people):
                self.on_selected(people[index].id)
                dialog.destroy()

        select_button = ttk.Button(
            actions,
            text="Usar no modo manual",
            command=choose_person,
            state="disabled",
        )
        select_button.pack(side="left")

        def edit_person():
            index = picker.current()
            if 0 <= index < len(people) and not people[index].is_unknown:
                person = people[index]
                dialog.destroy()
                self.open_form(person.role, person=person)

        edit_button = ttk.Button(
            actions,
            text="Editar cadastro",
            command=edit_person,
            state="disabled",
        )
        edit_button.pack(side="left", padx=(8, 0))

        def update_selection(_event=None):
            index = picker.current()
            select_button.configure(
                state="normal" if index >= 0 else "disabled"
            )
            edit_button.configure(
                state=(
                    "normal"
                    if 0 <= index < len(people) and not people[index].is_unknown
                    else "disabled"
                )
            )

        picker.bind("<<ComboboxSelected>>", update_selection)
        ttk.Button(
            actions,
            text="Simular pessoa nova",
            command=lambda: self._add_unknown(dialog),
        ).pack(side="right")
        ttk.Separator(dialog).pack(fill="x", padx=16, pady=4)
        buttons = ttk.Frame(dialog)
        buttons.pack(fill="x", padx=16, pady=(8, 16))
        ttk.Button(
            buttons,
            text="Cadastrar responsável",
            command=lambda: self.open_form("Responsável"),
        ).pack(side="left")
        ttk.Button(
            buttons,
            text="Cadastrar dependente",
            command=lambda: self.open_form("Dependente"),
        ).pack(side="left", padx=(8, 0))

    def _add_unknown(self, dialog):
        person_id = self.store.add_unknown_person()
        self.on_unknown(person_id)
        dialog.destroy()

    def open_form(self, role, person=None):
        dialog = tk.Toplevel(self.parent)
        dialog.title(
            f"Editar cadastro — {person.name}"
            if person
            else f"Cadastro de {role.lower()}"
        )
        dialog.transient(self.parent)
        dialog.grab_set()
        fields = {}
        labels = ["Nome completo"]
        if role == "Responsável":
            labels.extend(("Email (opcional)", "Telefone (DDD + número, opcional)"))
        for label in labels:
            ttk.Label(dialog, text=label).pack(anchor="w", padx=16, pady=(8, 2))
            entry = ttk.Entry(dialog, width=42)
            entry.pack(padx=16, fill="x")
            if person:
                value = (
                    person.name
                    if label == "Nome completo"
                    else person.email
                    if label == "Email (opcional)"
                    else person.phone
                )
                entry.insert(0, value)
            fields[label] = entry

        face_path = tk.StringVar(value=person.face_path if person else "")
        ttk.Label(
            dialog,
            text=(
                "Foto local PNG/JPG/BMP (opcional; exibida na simulação, "
                "não identifica pessoas)"
            ),
        ).pack(
            anchor="w", padx=16, pady=(8, 2)
        )
        photo_row = ttk.Frame(dialog)
        photo_row.pack(fill="x", padx=16)
        ttk.Entry(photo_row, textvariable=face_path).pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(
            photo_row,
            text="Escolher...",
            command=lambda: self._choose_photo(face_path),
        ).pack(side="left", padx=(6, 0))

        guardian_combo = None
        guardians = []
        if role == "Dependente":
            guardians = [
                person for person in self.store.people()
                if person.role == "Responsável"
            ]
            ttk.Label(dialog, text="Responsável").pack(
                anchor="w", padx=16, pady=(8, 2)
            )
            guardian_combo = ttk.Combobox(
                dialog,
                values=[person.name for person in guardians],
                state="readonly" if guardians else "disabled",
            )
            guardian_combo.pack(padx=16, fill="x")
            if guardians:
                guardian_index = next(
                    (
                        index
                        for index, guardian in enumerate(guardians)
                        if person and guardian.id == person.guardian_id
                    ),
                    0,
                )
                guardian_combo.current(guardian_index)
            guardian_email = tk.StringVar(value="Email do responsável: não selecionado")
            ttk.Label(dialog, textvariable=guardian_email).pack(
                anchor="w", padx=16, pady=(4, 0)
            )

            def show_guardian_email(_event=None):
                index = guardian_combo.current()
                email = guardians[index].email if 0 <= index < len(guardians) else ""
                guardian_email.set(f"Email do responsável: {email or 'não informado'}")

            guardian_combo.bind("<<ComboboxSelected>>", show_guardian_email)
            if guardians:
                show_guardian_email()

        def save():
            try:
                guardian_id = None
                if guardian_combo and guardian_combo.current() >= 0:
                    guardian_id = guardians[guardian_combo.current()].id
                phone = fields.get("Telefone (DDD + número, opcional)")
                values = (
                    fields["Nome completo"].get(),
                    role,
                    fields["Email (opcional)"].get() if role == "Responsável" else "",
                    format_brazilian_phone(phone.get()) if phone else "",
                    face_path.get(),
                    guardian_id,
                )
                if person:
                    self.store.update_person(person.id, *values)
                else:
                    self.store.add_person(*values)
            except (ValueError, OSError, IndexError) as error:
                messagebox.showerror("Cadastro não salvo", str(error), parent=dialog)
                return
            dialog.destroy()
            self.on_saved()

        actions = ttk.Frame(dialog)
        actions.pack(fill="x", padx=16, pady=16)
        ttk.Button(actions, text="Cancelar", command=dialog.destroy).pack(side="left")
        ttk.Button(actions, text="Salvar cadastro", command=save).pack(side="right")

    def _choose_photo(self, destination):
        path = filedialog.askopenfilename(
            parent=self.parent,
            title="Escolher foto de referência",
            filetypes=(
                ("Imagens", "*.png *.jpg *.jpeg *.bmp"),
                ("Todos os arquivos", "*.*"),
            ),
        )
        if path:
            PhotoCropDialog(self.parent, path, destination.set)
