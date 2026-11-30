"""Deterministic automatic simulation of people in a pool."""

import math
import time
from dataclasses import dataclass


@dataclass
class SimulatedPerson:
    id: int
    name: str
    x: float
    y: float
    underwater: bool = False


class AutomaticSimulation:
    """Runs simulation steps synchronously; the UI owns its Tk timer."""

    PEOPLE_COUNT = 2

    def __init__(self, store, monitor, pool_region=None):
        self.store = store
        self.monitor = monitor
        self.pool_region = None
        self._pool_target = None
        self.set_pool_region(pool_region)
        self.people = {}
        self.running = False
        self._started_at = None

    def set_pool_region(self, pool_region):
        self.pool_region = pool_region
        self._pool_target = (
            pool_region.interior_points(1)[0] if pool_region else None
        )

    def start(self, now=None):
        """Simulate registered people, falling back to two unknown people."""
        now = time.monotonic() if now is None else now
        if self.running:
            return tuple(self.people.values())

        registered_people = [
            person for person in self.store.people() if not person.is_unknown
        ]
        if registered_people:
            simulated_people = registered_people
        else:
            unknown_people = [
                person for person in self.store.people() if person.is_unknown
            ]
            while len(unknown_people) < self.PEOPLE_COUNT:
                self.store.add_unknown_person()
                unknown_people = [
                    person for person in self.store.people() if person.is_unknown
                ]
            simulated_people = unknown_people

        positions = tuple(
            self._position_at(0, index) for index in range(len(simulated_people))
        )
        self.people = {
            person.id: SimulatedPerson(
                person.id,
                person.name,
                x=positions[index][0],
                y=positions[index][1],
            )
            for index, person in enumerate(simulated_people)
        }
        for person in self.people.values():
            self.monitor.update(person.id, False, now=now)
        self._started_at = now
        self.running = True
        return tuple(self.people.values())

    def tick(self, now=None):
        """Advance simulation and persist state changes and threshold events."""
        if not self.running:
            return ()
        now = time.monotonic() if now is None else now
        elapsed = max(0, now - self._started_at)
        threshold = self.monitor.threshold_seconds
        submerged_duration = threshold + 18
        cycle_duration = (submerged_duration + 4) * 2
        alerts = []

        for index, person in enumerate(self.people.values()):
            phase = (elapsed + index * cycle_duration / 2) % cycle_duration
            submerged_window = 2 <= phase < 2 + submerged_duration
            inside_pool = (
                self.pool_region is None
                or self.pool_region.contains(person.x, person.y)
            )
            if not person.underwater and not submerged_window:
                self._move_person(person, elapsed, index)
            elif (
                not person.underwater
                and submerged_window
                and self.pool_region
                and not inside_pool
            ):
                self._move_person_toward_pool(person)
            inside_pool = (
                self.pool_region is None
                or self.pool_region.contains(person.x, person.y)
            )
            underwater = submerged_window and inside_pool

            if underwater != person.underwater:
                if underwater:
                    self.monitor.update(person.id, True, now=now)
                    self.store.record_event(person.id, "submersao")
                else:
                    submerged_seconds = self.monitor.elapsed(person.id, now=now)
                    self.monitor.update(person.id, False, now=now)
                    self.store.record_event(
                        person.id, "emersao", elapsed_seconds=submerged_seconds
                    )
                person.underwater = underwater

            if underwater and self.monitor.update(person.id, True, now=now):
                submerged_seconds = self.monitor.elapsed(person.id, now=now)
                self.store.record_event(
                    person.id, "tempo_excedido", elapsed_seconds=submerged_seconds
                )
                alerts.append(person.id)

        return tuple(alerts)

    def _move_person(self, person, elapsed, index):
        person.x, person.y = self._position_at(elapsed, index)

    def _move_person_toward_pool(self, person):
        target_x, target_y = self._pool_target
        dx = target_x - person.x
        dy = target_y - person.y
        distance = math.hypot(dx, dy)
        step = 0.08
        if distance <= step:
            person.x, person.y = target_x, target_y
        else:
            person.x += dx / distance * step
            person.y += dy / distance * step

    @staticmethod
    def _position_at(elapsed, index):
        x_phase = index * 2.4
        y_phase = index * 1.7 + math.pi / 2
        x_speed = 0.18 + index * 0.043
        y_speed = 0.14 + index * 0.037
        return (
            0.5 + 0.42 * math.sin(elapsed * x_speed + x_phase),
            0.5 + 0.42 * math.sin(elapsed * y_speed + y_phase),
        )

    def stop(self, now=None):
        """Stop the simulation and persist emersion for anyone still submerged."""
        if not self.running:
            return
        now = time.monotonic() if now is None else now
        for person in self.people.values():
            if person.underwater:
                submerged_seconds = self.monitor.elapsed(person.id, now=now)
                self.monitor.update(person.id, False, now=now)
                self.store.record_event(
                    person.id, "emersao", elapsed_seconds=submerged_seconds
                )
                person.underwater = False
        self.running = False
        self._started_at = None
