"""Modelos e regras de domínio do simulador LifeGuard."""

import math
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Person:
    id: int
    name: str
    role: str
    email: str
    phone: str
    face_path: str
    guardian_id: int | None
    is_unknown: bool


@dataclass(frozen=True)
class PoolRegion:
    points: tuple[tuple[float, float], ...]

    def __post_init__(self):
        if len(self.points) < 3:
            raise ValueError("A área da piscina precisa de pelo menos três pontos.")
        for point in self.points:
            if len(point) != 2:
                raise ValueError("Cada ponto da área deve conter coordenadas X e Y.")
            if any(not isinstance(value, (int, float)) or not 0 <= value <= 1 for value in point):
                raise ValueError("Os pontos da área devem estar entre 0 e 1.")
        area = sum(
            self.points[index][0] * self.points[(index + 1) % len(self.points)][1]
            - self.points[(index + 1) % len(self.points)][0] * self.points[index][1]
            for index in range(len(self.points))
        )
        if math.isclose(area, 0, abs_tol=1e-12):
            raise ValueError("Os pontos precisam delimitar uma área.")

    def contains(self, x, y):
        inside = False
        point_count = len(self.points)
        for index, (x1, y1) in enumerate(self.points):
            x2, y2 = self.points[(index + 1) % point_count]
            cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
            if (
                math.isclose(cross, 0, abs_tol=1e-10)
                and min(x1, x2) - 1e-10 <= x <= max(x1, x2) + 1e-10
                and min(y1, y2) - 1e-10 <= y <= max(y1, y2) + 1e-10
            ):
                return True
            if (y1 > y) != (y2 > y):
                intersection_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x < intersection_x:
                    inside = not inside
        return inside

    def interior_points(self, count):
        if count <= 0:
            return ()
        min_y = min(y for _, y in self.points)
        max_y = max(y for _, y in self.points)
        candidates = []
        for resolution in (32, 128, 512, 2048):
            for row in range(resolution):
                y = min_y + (row + 0.5) * (max_y - min_y) / resolution
                intersections = []
                for index, (x1, y1) in enumerate(self.points):
                    x2, y2 = self.points[(index + 1) % len(self.points)]
                    if (y1 > y) != (y2 > y):
                        intersections.append(
                            x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                        )
                intersections.sort()
                for left, right in zip(intersections[::2], intersections[1::2]):
                    point = ((left + right) / 2, y)
                    if left < right and self.contains(*point):
                        candidates.append(point)
            if len(candidates) >= count:
                break

        if not candidates:
            raise ValueError("Não foi possível encontrar pontos dentro da piscina.")

        selected = [candidates[0]]
        while len(selected) < min(count, len(candidates)):
            candidate = max(
                candidates,
                key=lambda point: min(
                    (point[0] - chosen[0]) ** 2 + (point[1] - chosen[1]) ** 2
                    for chosen in selected
                ),
            )
            if candidate in selected:
                break
            selected.append(candidate)
        while len(selected) < count:
            selected.append(selected[-1])
        return tuple(selected)


def format_brazilian_phone(value):
    value = value.strip()
    if not value:
        return ""
    allowed_characters = set("0123456789+ ().-")
    if any(character not in allowed_characters for character in value):
        raise ValueError("Use somente números e os separadores comuns de telefone.")

    digits = "".join(character for character in value if character.isdigit())
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    if len(digits) not in (10, 11) or not 11 <= int(digits[:2]) <= 99:
        raise ValueError("Informe o DDD e um telefone com 8 ou 9 dígitos.")

    subscriber = digits[2:]
    return f"({digits[:2]}) {subscriber[:-4]}-{subscriber[-4:]}"


class UnderwaterMonitor:
    def __init__(self, threshold_seconds=10):
        self._threshold_seconds = 0
        self.threshold_seconds = threshold_seconds
        self._started_at = {}
        self._alerted = set()

    @property
    def threshold_seconds(self):
        return self._threshold_seconds

    @threshold_seconds.setter
    def threshold_seconds(self, value):
        value = int(value)
        if value < 1:
            raise ValueError("O tempo deve ser de pelo menos 1 segundo.")
        self._threshold_seconds = value

    def update(self, person_id, underwater, now=None):
        now = time.monotonic() if now is None else now
        if not underwater:
            self._started_at.pop(person_id, None)
            self._alerted.discard(person_id)
            return False

        started_at = self._started_at.setdefault(person_id, now)
        if now - started_at >= self.threshold_seconds and person_id not in self._alerted:
            self._alerted.add(person_id)
            return True
        return False

    def elapsed(self, person_id, now=None):
        started_at = self._started_at.get(person_id)
        if started_at is None:
            return 0
        now = time.monotonic() if now is None else now
        return max(0, int(now - started_at))

    def is_alerted(self, person_id):
        return person_id in self._alerted
