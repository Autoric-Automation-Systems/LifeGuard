"""Persistência local SQLite: cadastros, configurações e histórico."""

import json
import os
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from .domain import Person, format_brazilian_phone


class LocalStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS people (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('Responsável', 'Dependente')),
                    email TEXT NOT NULL DEFAULT '',
                    phone TEXT NOT NULL DEFAULT '',
                    face_path TEXT NOT NULL DEFAULT '',
                    guardian_id INTEGER REFERENCES people(id),
                    is_unknown INTEGER NOT NULL DEFAULT 0
                )"""
            )
            people_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(people)")
            }
            if "is_unknown" not in people_columns:
                connection.execute(
                    "ALTER TABLE people ADD COLUMN is_unknown INTEGER NOT NULL DEFAULT 0"
                )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY,
                    person_id INTEGER NOT NULL REFERENCES people(id),
                    event_type TEXT NOT NULL CHECK(
                        event_type IN ('submersao', 'emersao', 'tempo_excedido')
                    ),
                    occurred_at TEXT NOT NULL,
                    elapsed_seconds INTEGER
                )"""
            )
        self.purge_expired_events()

    @contextmanager
    def _connect(self):
        import sqlite3

        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def add_person(
        self, name, role, email="", phone="", face_path="", guardian_id=None, is_unknown=False
    ):
        name = name.strip()
        if not name:
            raise ValueError("Informe o nome completo.")
        if role not in ("Responsável", "Dependente"):
            raise ValueError("Tipo de cadastro inválido.")
        if role == "Responsável" and guardian_id is not None:
            raise ValueError("Um responsável não pode ter outro responsável associado.")
        if role == "Dependente" and guardian_id is None and not is_unknown:
            raise ValueError("Selecione um responsável para o dependente.")
        if role == "Dependente" and guardian_id is not None:
            with self._connect() as connection:
                guardian = connection.execute(
                    "SELECT role FROM people WHERE id = ?", (guardian_id,)
                ).fetchone()
                if guardian is None or guardian["role"] != "Responsável":
                    raise ValueError("Selecione um responsável cadastrado.")
        if role == "Dependente":
            email = ""
            phone = ""
        else:
            email = email.strip()
            phone = format_brazilian_phone(phone)
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO people (
                       name, role, email, phone, face_path, guardian_id, is_unknown
                   ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (name, role, email, phone, face_path, guardian_id, is_unknown),
            )
            return cursor.lastrowid

    def update_person(
        self, person_id, name, role, email="", phone="", face_path="", guardian_id=None
    ):
        """Update editable registration fields without changing dependent links."""
        name = name.strip()
        if not name:
            raise ValueError("Informe o nome completo.")
        if role not in ("Responsável", "Dependente"):
            raise ValueError("Tipo de cadastro inválido.")

        with self._connect() as connection:
            existing = connection.execute(
                "SELECT role, email, phone, is_unknown FROM people WHERE id = ?",
                (person_id,),
            ).fetchone()
            if existing is None:
                raise ValueError("Cadastro não encontrado.")
            if role != existing["role"]:
                raise ValueError("Não é possível alterar o tipo de cadastro.")
            if role == "Responsável" and guardian_id is not None:
                raise ValueError("Um responsável não pode ter outro responsável associado.")
            if (
                role == "Dependente"
                and guardian_id is None
                and not existing["is_unknown"]
            ):
                raise ValueError("Selecione um responsável para o dependente.")
            if role == "Dependente" and guardian_id is not None:
                guardian = connection.execute(
                    "SELECT role FROM people WHERE id = ?", (guardian_id,)
                ).fetchone()
                if guardian is None or guardian["role"] != "Responsável":
                    raise ValueError("Selecione um responsável cadastrado.")

            if role == "Dependente":
                # These fields are not editable for dependents; do not erase or
                # otherwise change any pre-existing values while editing them.
                email = existing["email"]
                phone = existing["phone"]
            else:
                email = email.strip()
                phone = format_brazilian_phone(phone)

            connection.execute(
                """UPDATE people
                   SET name = ?, email = ?, phone = ?, face_path = ?, guardian_id = ?
                   WHERE id = ?""",
                (
                    name,
                    email,
                    phone,
                    face_path,
                    guardian_id,
                    person_id,
                ),
            )
        return person_id

    def add_unknown_person(self):
        with self._connect() as connection:
            names = connection.execute(
                "SELECT name FROM people WHERE is_unknown = 1"
            ).fetchall()
        used_numbers = {
            int(row["name"][6:])
            for row in names
            if row["name"].startswith("Pessoa") and row["name"][6:].isdigit()
        }
        number = 1
        while number in used_numbers:
            number += 1
        return self.add_person(f"Pessoa{number}", "Dependente", is_unknown=True)

    def people(self):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, name, role, email, phone, face_path, guardian_id, is_unknown "
                "FROM people ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [
            Person(**{**dict(row), "is_unknown": bool(row["is_unknown"])})
            for row in rows
        ]

    def save_settings(self, settings):
        with self._connect() as connection:
            connection.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                [(key, json.dumps(value)) for key, value in settings.items()],
            )

    def load_settings(self):
        with self._connect() as connection:
            rows = connection.execute("SELECT key, value FROM settings").fetchall()
        return {row["key"]: json.loads(row["value"]) for row in rows}

    def record_event(self, person_id, event_type, elapsed_seconds=None, occurred_at=None):
        if event_type not in ("submersao", "emersao", "tempo_excedido"):
            raise ValueError("Tipo de evento inválido.")
        if occurred_at is None:
            occurred_at = datetime.now().astimezone().isoformat(timespec="seconds")
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO events (person_id, event_type, occurred_at, elapsed_seconds)
                   VALUES (?, ?, ?, ?)""",
                (person_id, event_type, occurred_at, elapsed_seconds),
            )
            return cursor.lastrowid

    def events(self):
        self.purge_expired_events()
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT events.id, events.person_id, people.name AS person_name,
                          events.event_type, events.occurred_at, events.elapsed_seconds
                   FROM events JOIN people ON people.id = events.person_id
                   ORDER BY events.id DESC"""
            ).fetchall()
        return [dict(row) for row in rows]

    def purge_expired_events(self, now=None):
        now = datetime.now().astimezone() if now is None else now
        cutoff = now - timedelta(days=30)
        with self._connect() as connection:
            rows = connection.execute("SELECT id, occurred_at FROM events").fetchall()
            expired_ids = [
                row["id"]
                for row in rows
                if datetime.fromisoformat(row["occurred_at"]) <= cutoff
            ]
            connection.executemany(
                "DELETE FROM events WHERE id = ?", [(event_id,) for event_id in expired_ids]
            )
        return len(expired_ids)

    def delete_events(self):
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM events")
            return cursor.rowcount


def default_data_path():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "LifeGuard" / "lifeguard.sqlite3"
