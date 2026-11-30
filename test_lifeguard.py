import tempfile
import tkinter as tk
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from lifeguard.domain import PoolRegion, UnderwaterMonitor, format_brazilian_phone
from lifeguard.event_history import EventHistory
from lifeguard.presentation import build_scene_markers, place_marker_labels
from lifeguard.photo_crop_dialog import save_cropped_photo
from lifeguard.settings_dialog import SettingsDialog
from lifeguard.simulation import AutomaticSimulation
from lifeguard.storage import LocalStore
from lifeguard.thumbnails import ThumbnailCache
from lifeguard.ui import LifeGuardApp


class _FixedDateTime(datetime):
    current = None

    @classmethod
    def now(cls, tz=None):
        return cls.current


class UnderwaterMonitorTests(unittest.TestCase):
    def test_alerts_at_threshold_once_until_person_surfaces(self):
        monitor = UnderwaterMonitor(5)

        self.assertFalse(monitor.update(7, True, now=10))
        self.assertFalse(monitor.update(7, True, now=14.9))
        self.assertTrue(monitor.update(7, True, now=15))
        self.assertFalse(monitor.update(7, True, now=16))
        self.assertTrue(monitor.is_alerted(7))

        self.assertFalse(monitor.update(7, False, now=17))
        self.assertFalse(monitor.is_alerted(7))
        self.assertFalse(monitor.update(7, True, now=18))
        self.assertTrue(monitor.update(7, True, now=23))

    def test_rejects_non_positive_threshold(self):
        with self.assertRaises(ValueError):
            UnderwaterMonitor(0)

    def test_formats_brazilian_phone_with_ddd_and_rejects_invalid_length(self):
        self.assertEqual(format_brazilian_phone("11987654321"), "(11) 98765-4321")
        self.assertEqual(format_brazilian_phone("(21) 2345-6789"), "(21) 2345-6789")
        self.assertEqual(format_brazilian_phone("+55 11 98765-4321"), "(11) 98765-4321")
        self.assertEqual(format_brazilian_phone(""), "")
        with self.assertRaises(ValueError):
            format_brazilian_phone("98765-4321")


class PoolRegionTests(unittest.TestCase):
    def test_accepts_a_normalized_polygon(self):
        region = PoolRegion(((0.1, 0.2), (0.9, 0.2), (0.8, 0.8), (0.2, 0.8)))

        self.assertEqual(len(region.points), 4)

    def test_rejects_invalid_or_zero_area_polygons(self):
        with self.assertRaises(ValueError):
            PoolRegion(((0.1, 0.2), (0.9, 0.2)))
        with self.assertRaises(ValueError):
            PoolRegion(((0.1, 0.2), (0.5, 0.2), (0.9, 0.2)))
        with self.assertRaises(ValueError):
            PoolRegion(((-0.1, 0.2), (0.9, 0.2), (0.5, 0.8)))

    def test_contains_points_and_generates_interior_positions_for_concave_pool(self):
        region = PoolRegion(
            ((0.1, 0.1), (0.9, 0.1), (0.9, 0.3), (0.4, 0.3), (0.4, 0.9), (0.1, 0.9))
        )

        self.assertTrue(region.contains(0.2, 0.7))
        self.assertFalse(region.contains(0.7, 0.7))
        self.assertTrue(region.contains(0.1, 0.5))
        positions = region.interior_points(3)

        self.assertEqual(len(positions), 3)
        self.assertTrue(all(region.contains(*point) for point in positions))


class ScenePresentationTests(unittest.TestCase):
    def test_marker_labels_avoid_collisions_at_different_scene_sizes(self):
        for width, height in ((820, 400), (1120, 700)):
            points = (
                (width * 0.30, height * 0.5),
                (width * 0.31, height * 0.5),
                (width * 0.68, height * 0.5),
                (width * 0.69, height * 0.5),
                (width * 0.1, height * 0.1),
                (width * 0.9, height * 0.9),
            )
            boxes = place_marker_labels(
                points,
                ((210, 40),) * len(points),
                width,
                height,
            )

            for left, top, right, bottom in boxes:
                self.assertGreaterEqual(left, 8)
                self.assertGreaterEqual(top, 8)
                self.assertLessEqual(right, width - 8)
                self.assertLessEqual(bottom, height - 8)

            for index, first in enumerate(boxes):
                for second in boxes[index + 1:]:
                    self.assertFalse(
                        first[0] < second[2]
                        and first[2] > second[0]
                        and first[1] < second[3]
                        and first[3] > second[1]
                    )
                for center_x, center_y in points:
                    marker = (
                        center_x - 14,
                        center_y - 14,
                        center_x + 14,
                        center_y + 14,
                    )
                    self.assertFalse(
                        first[0] < marker[2]
                        and first[2] > marker[0]
                        and first[1] < marker[3]
                        and first[3] > marker[1]
                    )

    def test_only_simulated_or_manually_tracked_people_appear_as_markers(self):
        people = {
            1: SimpleNamespace(id=1, name="Ana", is_unknown=False, face_path="ana.jpg"),
            2: SimpleNamespace(id=2, name="Pessoa1", is_unknown=True, face_path=""),
            3: SimpleNamespace(id=3, name="Bia", is_unknown=False, face_path="bia.png"),
        }
        actors = {
            2: SimpleNamespace(id=2, name="Pessoa1", x=0.4, y=0.5, underwater=False),
            4: SimpleNamespace(id=4, name="Pessoa2", x=0.7, y=0.5, underwater=False),
        }
        monitor = UnderwaterMonitor(4)

        markers = build_scene_markers(
            people, actors, {2, 3}, monitor, selected_person_id=1
        )

        self.assertEqual({marker["id"] for marker in markers}, {1, 2, 3, 4})
        self.assertFalse(next(marker for marker in markers if marker["id"] == 1)["underwater"])
        self.assertTrue(next(marker for marker in markers if marker["id"] == 2)["underwater"])
        self.assertFalse(next(marker for marker in markers if marker["id"] == 4)["underwater"])
        self.assertEqual(
            next(marker for marker in markers if marker["id"] == 1)["face_path"],
            "ana.jpg",
        )
        self.assertEqual(
            next(marker for marker in markers if marker["id"] == 4)["face_path"],
            "",
        )


class ThumbnailCacheTests(unittest.TestCase):
    def test_loads_and_caches_synthetic_png_jpeg_and_bmp_thumbnails(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = ThumbnailCache()
            for extension, image_format in (
                (".png", "PNG"),
                (".jpg", "JPEG"),
                (".bmp", "BMP"),
            ):
                path = Path(directory) / f"portrait{extension}"
                Image.new("RGB", (40, 24), color=(220, 40, 30)).save(
                    path, format=image_format
                )

                thumbnail = cache.get_thumbnail(path, (32, 32))

                self.assertEqual(thumbnail.size, (32, 32))
                self.assertEqual(thumbnail.mode, "RGBA")
                self.assertEqual(thumbnail.getpixel((0, 0))[3], 0)
                self.assertEqual(thumbnail.getpixel((16, 16))[3], 255)
                self.assertIs(cache.get_thumbnail(path, (32, 32)), thumbnail)

    def test_missing_or_unreadable_local_photo_returns_no_thumbnail(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = ThumbnailCache()
            missing = Path(directory) / "missing.jpg"
            invalid = Path(directory) / "invalid.bmp"
            invalid.write_text("not an image", encoding="utf-8")

            self.assertIsNone(cache.get_thumbnail(missing))
            self.assertIsNone(cache.get_thumbnail(invalid))

    def test_manual_markers_are_placed_inside_the_configured_pool_region(self):
        people = {1: SimpleNamespace(id=1, name="Ana", is_unknown=False)}
        region = PoolRegion(
            ((0.1, 0.1), (0.9, 0.1), (0.9, 0.3), (0.4, 0.3), (0.4, 0.9), (0.1, 0.9))
        )

        markers = build_scene_markers(
            people, {}, set(), UnderwaterMonitor(4), selected_person_id=1,
            pool_region=region,
        )

        self.assertEqual(len(markers), 1)
        self.assertTrue(region.contains(markers[0]["x"], markers[0]["y"]))


class AlertPresentationTests(unittest.TestCase):
    def test_alerts_persist_until_dismissed_or_recovered(self):
        class _Screen:
            message = ""

            def set_alert(self, message):
                self.message = message

        app = LifeGuardApp.__new__(LifeGuardApp)
        app.screen = _Screen()
        app._active_alerts = {}
        app._dismissed_alerts = set()

        app._show_alert(1, "Alerta: Ana")
        self.assertEqual(app.screen.message, "Alerta: Ana")

        app._dismiss_alerts()
        self.assertEqual(app.screen.message, "")
        self.assertIn(1, app._active_alerts)

        app._show_alert(2, "Alerta: Bia")
        self.assertEqual(app.screen.message, "Alerta: Bia")

        app._clear_alert(1)
        self.assertEqual(app.screen.message, "Alerta: Bia")
        app._clear_alert(2)
        self.assertEqual(app.screen.message, "")


class DialogFeedbackTests(unittest.TestCase):
    def test_event_history_shows_empty_state_and_restores_table_when_populated(self):
        history = EventHistory.__new__(EventHistory)
        history.tree = Mock()
        history.tree.get_children.return_value = []
        history.scrollbar = Mock()
        history.empty_state = Mock()
        history.window = Mock()
        history.window.winfo_exists.return_value = True
        history.store = Mock()
        history.store.events.return_value = []

        history.refresh()

        history.empty_state.pack.assert_called_once_with(fill="both", expand=True)
        history.tree.pack_forget.assert_called_once_with()
        history.scrollbar.pack_forget.assert_called_once_with()

        history.store.events.return_value = [
            {
                "elapsed_seconds": None,
                "event_type": "submersao",
                "occurred_at": "2026-01-01T10:00:00-03:00",
                "person_name": "Ana",
            }
        ]
        history.refresh()

        history.empty_state.pack_forget.assert_called_once_with()
        history.tree.pack.assert_called_once_with(side="left", fill="both", expand=True)
        history.scrollbar.pack.assert_called_once_with(side="right", fill="y")
        history.tree.insert.assert_called_once()

    def test_invalid_pool_image_keeps_settings_open_and_does_not_save(self):
        class _Field:
            def __init__(self, value):
                self.value = value

            def get(self):
                return self.value

        dialog = SettingsDialog.__new__(SettingsDialog)
        dialog.threshold = _Field("10")
        dialog.pool_image = _Field("invalid.png")
        dialog.ha_url = _Field("")
        dialog.ha_entity = _Field("")
        dialog.pool_region = []
        dialog.settings = {}
        dialog.window = object()
        dialog.on_save = Mock()

        with patch(
            "lifeguard.settings_dialog.tk.PhotoImage",
            side_effect=tk.TclError("unsupported image"),
        ), patch("lifeguard.settings_dialog.messagebox.showerror") as showerror:
            dialog._save()

        dialog.on_save.assert_not_called()
        showerror.assert_called_once()


class PhotoCropTests(unittest.TestCase):
    def test_saves_selected_crop_locally_without_modifying_original(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "portrait.png"
            original = Image.new("RGB", (64, 48), color="#ffffff")
            original.save(source_path)
            original.close()
            app_data_path = root / "LifeGuard" / "lifeguard.sqlite3"

            with patch(
                "lifeguard.photo_crop_dialog.default_data_path",
                return_value=app_data_path,
            ):
                cropped_path = Path(
                    save_cropped_photo(source_path, (10, 8, 42, 38))
                )

            with Image.open(cropped_path) as cropped:
                self.assertEqual(cropped.size, (32, 30))
            with Image.open(source_path) as unchanged:
                self.assertEqual(unchanged.size, (64, 48))
            self.assertEqual(cropped_path.parent, app_data_path.parent / "photos")

    def test_rejects_crop_outside_source_photo(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "portrait.png"
            image = Image.new("RGB", (32, 24), color="#ffffff")
            image.save(source_path)
            image.close()

            with self.assertRaisesRegex(ValueError, "área de corte"):
                save_cropped_photo(source_path, (0, 0, 40, 20))


class LocalStoreTests(unittest.TestCase):
    def test_persists_people_and_settings_and_checks_guardian_role(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            guardian_id = store.add_person("Ana Silva", "Responsável", "ana@example.com")
            dependent_id = store.add_person(
                "Bia Silva",
                "Dependente",
                email="dependente@example.com",
                phone="11987654321",
                guardian_id=guardian_id,
            )

            pool_region = [[0.1, 0.2], [0.9, 0.2], [0.8, 0.8]]
            pool_image_path = "C:/LifeGuard/pool.png"
            store.save_settings({
                "threshold_seconds": 8,
                "pool_region": pool_region,
                "pool_image_path": pool_image_path,
            })
            people = store.people()

            self.assertEqual([person.id for person in people], [guardian_id, dependent_id])
            self.assertEqual(people[1].guardian_id, guardian_id)
            self.assertEqual(people[1].email, "")
            self.assertEqual(people[1].phone, "")
            self.assertEqual(store.load_settings()["threshold_seconds"], 8)
            self.assertEqual(store.load_settings()["pool_region"], pool_region)
            self.assertEqual(store.load_settings()["pool_image_path"], pool_image_path)
            with self.assertRaises(ValueError):
                store.add_person("Caio", "Dependente", guardian_id=dependent_id)

    def test_requires_responsible_for_registered_dependent_and_formats_guardian_phone(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            with self.assertRaisesRegex(ValueError, "responsável"):
                store.add_person("Bia Silva", "Dependente")

            store.add_person("Ana Silva", "Responsável", phone="11912345678")
            guardian = store.people()[0]
            self.assertEqual(guardian.phone, "(11) 91234-5678")

    def test_updates_registration_fields_and_replaces_or_removes_local_photo(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            guardian_id = store.add_person(
                "Ana Silva",
                "Responsável",
                "old@example.com",
                "11987654321",
                "old-guardian.png",
            )
            other_guardian_id = store.add_person("Bia Silva", "Responsável")
            dependent_id = store.add_person(
                "Caio Silva",
                "Dependente",
                face_path="old-dependent.jpg",
                guardian_id=guardian_id,
            )

            store.update_person(
                guardian_id,
                "Ana Santos",
                "Responsável",
                "ana@example.com",
                "21912345678",
                "new-guardian.jpg",
            )
            store.update_person(
                dependent_id,
                "Caio Santos",
                "Dependente",
                face_path="new-dependent.bmp",
                guardian_id=guardian_id,
            )
            updated_dependent = next(
                person for person in store.people() if person.id == dependent_id
            )
            self.assertEqual(updated_dependent.face_path, "new-dependent.bmp")
            self.assertEqual(updated_dependent.guardian_id, guardian_id)
            store.update_person(
                dependent_id,
                "Caio Santos",
                "Dependente",
                face_path="",
                guardian_id=guardian_id,
            )

            people = {person.id: person for person in store.people()}
            self.assertEqual(people[guardian_id].name, "Ana Santos")
            self.assertEqual(people[guardian_id].email, "ana@example.com")
            self.assertEqual(people[guardian_id].phone, "(21) 91234-5678")
            self.assertEqual(people[guardian_id].face_path, "new-guardian.jpg")
            self.assertEqual(people[dependent_id].name, "Caio Santos")
            self.assertEqual(people[dependent_id].face_path, "")
            self.assertEqual(people[dependent_id].guardian_id, guardian_id)
            self.assertEqual(people[dependent_id].email, "")
            self.assertEqual(people[dependent_id].phone, "")
            self.assertEqual(people[other_guardian_id].name, "Bia Silva")

    def test_rejects_invalid_updates_without_changing_existing_registration(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            guardian_id = store.add_person("Ana Silva", "Responsável")
            dependent_id = store.add_person(
                "Bia Silva",
                "Dependente",
                face_path="bia.png",
                guardian_id=guardian_id,
            )

            with self.assertRaisesRegex(ValueError, "responsável"):
                store.update_person(
                    dependent_id,
                    "Bia Silva",
                    "Dependente",
                    face_path="changed.jpg",
                    guardian_id=dependent_id,
                )
            with self.assertRaisesRegex(ValueError, "nome"):
                store.update_person(
                    dependent_id,
                    " ",
                    "Dependente",
                    face_path="changed.jpg",
                    guardian_id=guardian_id,
                )

            dependent = next(
                person for person in store.people() if person.id == dependent_id
            )
            self.assertEqual(dependent.name, "Bia Silva")
            self.assertEqual(dependent.face_path, "bia.png")
            self.assertEqual(dependent.guardian_id, guardian_id)

    def test_rejects_empty_name(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            with self.assertRaises(ValueError):
                store.add_person("  ", "Responsável")

    def test_records_submersion_emersion_and_threshold_events(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            person_id = store.add_person("Ana Silva", "Responsável")
            now = datetime.now().astimezone().replace(microsecond=0)

            store.record_event(person_id, "submersao", occurred_at=now.isoformat())
            store.record_event(
                person_id, "emersao", elapsed_seconds=4,
                occurred_at=(now + timedelta(seconds=4)).isoformat(),
            )
            store.record_event(
                person_id, "tempo_excedido", elapsed_seconds=10,
                occurred_at=(now + timedelta(seconds=10)).isoformat(),
            )

            events = store.events()
            self.assertEqual(
                [event["event_type"] for event in events],
                ["tempo_excedido", "emersao", "submersao"],
            )
            self.assertEqual(events[0]["person_name"], "Ana Silva")
            self.assertEqual(
                events[0]["occurred_at"], (now + timedelta(seconds=10)).isoformat()
            )
            self.assertEqual(events[0]["elapsed_seconds"], 10)

    def test_purges_events_at_30_days_but_keeps_newer_events(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            person_id = store.add_person("Ana Silva", "Responsável")
            now = datetime.now().astimezone().replace(microsecond=0)
            store.record_event(
                person_id,
                "submersao",
                occurred_at=(now - timedelta(days=30)).isoformat(),
            )
            store.record_event(
                person_id,
                "emersao",
                occurred_at=(now - timedelta(days=29)).isoformat(),
            )

            self.assertEqual(store.purge_expired_events(now=now), 1)
            events = store.events()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["event_type"], "emersao")

    def test_rejects_unknown_event_type(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            person_id = store.add_person("Ana Silva", "Responsável")
            with self.assertRaises(ValueError):
                store.record_event(person_id, "desconhecido")

    def test_assigns_stable_sequential_names_to_unknown_people(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")

            first_id = store.add_unknown_person()
            second_id = store.add_unknown_person()
            people = {person.id: person for person in store.people()}

            self.assertEqual(people[first_id].name, "Pessoa1")
            self.assertEqual(people[second_id].name, "Pessoa2")
            self.assertTrue(people[first_id].is_unknown)
            self.assertEqual(people[first_id].face_path, "")


class AutomaticSimulationTests(unittest.TestCase):
    @staticmethod
    def _set_store_clock(timestamp):
        _FixedDateTime.current = timestamp

    def test_start_creates_two_unknown_people_and_reuses_them_after_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            simulation = AutomaticSimulation(store, UnderwaterMonitor(3))

            first_start = simulation.start(now=100)
            self.assertEqual([person.name for person in first_start], ["Pessoa1", "Pessoa2"])
            self.assertTrue(all(
                person.is_unknown
                for person in store.people()
                if person.name in {"Pessoa1", "Pessoa2"}
            ))
            original_ids = {person.id for person in first_start}
            self.assertEqual(len(store.people()), 2)
            simulation.stop(now=101)
            second_start = simulation.start(now=200)

            self.assertEqual({person.id for person in second_start}, original_ids)
            self.assertEqual([person.name for person in second_start], ["Pessoa1", "Pessoa2"])
            self.assertEqual(len(store.people()), 2)

    def test_start_simulates_registered_people_instead_of_unknown_people(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            guardian_id = store.add_person(
                "Ana Silva", "Responsável", face_path="ana.jpg"
            )
            dependent_id = store.add_person(
                "Bia Silva",
                "Dependente",
                face_path="bia.png",
                guardian_id=guardian_id,
            )
            existing_unknown_id = store.add_unknown_person()
            monitor = UnderwaterMonitor(3)
            simulation = AutomaticSimulation(store, monitor)

            simulated = simulation.start(now=100)

            self.assertEqual(
                {person.id for person in simulated},
                {guardian_id, dependent_id},
            )
            self.assertNotIn(existing_unknown_id, simulation.people)
            self.assertEqual(len(store.people()), 3)
            markers = build_scene_markers(
                {person.id: person for person in store.people()},
                simulation.people,
                set(),
                monitor,
            )
            self.assertEqual(
                {marker["id"]: marker["face_path"] for marker in markers},
                {guardian_id: "ana.jpg", dependent_id: "bia.png"},
            )

    def test_people_walk_across_the_scene_with_a_pool_region_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            region = PoolRegion(
                ((0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6))
            )
            simulation = AutomaticSimulation(store, UnderwaterMonitor(3), region)
            simulation.start(now=100)
            positions = []
            pair_midpoints = []

            for now in range(101, 301):
                simulation.tick(now=now)
                positions.extend(
                    (person.x, person.y) for person in simulation.people.values()
                )
                first, second = simulation.people.values()
                pair_midpoints.append(
                    ((first.x + second.x) / 2, (first.y + second.y) / 2)
                )

            self.assertLess(min(x for x, _ in positions), 0.1)
            self.assertGreater(max(x for x, _ in positions), 0.9)
            self.assertLess(min(y for _, y in positions), 0.1)
            self.assertGreater(max(y for _, y in positions), 0.9)
            self.assertTrue(
                any(
                    abs(x - 0.5) > 0.05 or abs(y - 0.5) > 0.05
                    for x, y in pair_midpoints
                )
            )
            self.assertTrue(
                any(
                    not region.contains(person.x, person.y)
                    for person in simulation.people.values()
                )
            )

    def test_submersion_events_are_generated_only_inside_the_pool_region(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            outside_region = PoolRegion(
                ((0.01, 0.01), (0.09, 0.01), (0.09, 0.09), (0.01, 0.09))
            )
            simulation = AutomaticSimulation(
                store, UnderwaterMonitor(3), outside_region
            )
            simulation.start(now=100)

            simulation.tick(now=102)
            self.assertEqual(store.events(), [])

            positions = {
                person_id: (person.x, person.y)
                for person_id, person in simulation.people.items()
            }
            whole_scene = PoolRegion(((0, 0), (1, 0), (1, 1), (0, 1)))
            simulation.set_pool_region(whole_scene)
            self.assertEqual(
                positions,
                {
                    person_id: (person.x, person.y)
                    for person_id, person in simulation.people.items()
                },
            )

            simulation.tick(now=103)

            self.assertEqual(
                [event["event_type"] for event in store.events()],
                ["submersao"],
            )
            person_id = next(iter(simulation.people))
            submerged_position = (
                simulation.people[person_id].x,
                simulation.people[person_id].y,
            )
            self.assertEqual(simulation.tick(now=104), ())
            self.assertEqual(simulation.tick(now=105), ())
            self.assertEqual(simulation.tick(now=106), (person_id,))
            self.assertEqual(
                (simulation.people[person_id].x, simulation.people[person_id].y),
                submerged_position,
            )
            self.assertEqual(
                [
                    event["event_type"]
                    for event in store.events()
                    if event["person_id"] == person_id
                ],
                ["tempo_excedido", "submersao"],
            )

    def test_ticks_persist_events_with_deterministic_times_and_durations(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            simulation = AutomaticSimulation(store, UnderwaterMonitor(3))
            people = simulation.start(now=100)
            person_ids = {person.name: person.id for person in people}
            origin = datetime.now(timezone.utc).replace(microsecond=0)

            with patch("lifeguard.storage.datetime", _FixedDateTime):
                for tick in (100, 102, 105, 123):
                    self._set_store_clock(origin + timedelta(seconds=tick - 100))
                    simulation.tick(now=tick)

            events = store.events()
            self.assertEqual(
                [
                    (event["person_id"], event["event_type"], event["elapsed_seconds"])
                    for event in events
                ],
                [
                    (person_ids["Pessoa1"], "emersao", 21),
                    (person_ids["Pessoa1"], "tempo_excedido", 3),
                    (person_ids["Pessoa1"], "submersao", None),
                ],
            )
            self.assertEqual(
                [event["occurred_at"] for event in events],
                [
                    (origin + timedelta(seconds=23)).astimezone().isoformat(),
                    (origin + timedelta(seconds=5)).astimezone().isoformat(),
                    (origin + timedelta(seconds=2)).astimezone().isoformat(),
                ],
            )

    def test_stop_persists_emersion_and_ticks_after_stop_do_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LocalStore(Path(directory) / "test.sqlite3")
            simulation = AutomaticSimulation(store, UnderwaterMonitor(3))
            people = simulation.start(now=100)
            person_ids = {person.name: person.id for person in people}
            origin = datetime.now(timezone.utc).replace(microsecond=0)

            with patch("lifeguard.storage.datetime", _FixedDateTime):
                self._set_store_clock(origin)
                simulation.tick(now=100)
                self._set_store_clock(origin + timedelta(seconds=2))
                simulation.tick(now=102)
                self._set_store_clock(origin + timedelta(seconds=4))
                simulation.stop(now=104)
                events_at_stop = store.events()
                simulation.tick(now=500)
                self.assertEqual(store.events(), events_at_stop)

            self.assertEqual(
                {
                    (event["person_id"], event["event_type"], event["elapsed_seconds"])
                    for event in events_at_stop
                },
                {
                    (person_ids["Pessoa1"], "submersao", None),
                    (person_ids["Pessoa1"], "emersao", 2),
                },
            )
            self.assertTrue(all(
                event["occurred_at"]
                == (origin + timedelta(seconds=4)).astimezone().isoformat()
                for event in events_at_stop
                if event["event_type"] == "emersao"
            ))


if __name__ == "__main__":
    unittest.main()
