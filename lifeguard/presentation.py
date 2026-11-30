"""Pure helpers for presenting simulated people in the pool scene."""

import math


def place_marker_labels(points, sizes, width, height, marker_radius=14, gap=8, margin=8):
    """Place label boxes inside the scene while avoiding labels and other markers."""
    marker_bounds = [
        (
            x - marker_radius,
            y - marker_radius,
            x + marker_radius,
            y + marker_radius,
        )
        for x, y in points
    ]
    placed = []
    directions = (
        (0, 1),
        (0, -1),
        (1, 0),
        (-1, 0),
        (1, 1),
        (-1, 1),
        (1, -1),
        (-1, -1),
    )

    def overlap_area(first, second):
        return max(0, min(first[2], second[2]) - max(first[0], second[0])) * max(
            0, min(first[3], second[3]) - max(first[1], second[1])
        )

    for index, ((x, y), (label_width, label_height)) in enumerate(zip(points, sizes)):
        half_width = label_width / 2
        half_height = label_height / 2
        min_x = margin + half_width
        max_x = max(min_x, width - margin - half_width)
        min_y = margin + half_height
        max_y = max(min_y, height - margin - half_height)
        rings = max(
            2,
            math.ceil(width / (label_width + gap))
            + math.ceil(height / (label_height + gap)),
        )
        best_box = None
        best_score = None

        for ring in range(rings):
            vertical_offset = (
                marker_radius + half_height + gap + ring * (label_height + gap)
            )
            horizontal_offset = (
                marker_radius + half_width + gap + ring * (label_width + gap)
            )
            for direction_index, (direction_x, direction_y) in enumerate(directions):
                center_x = min(max(x + direction_x * horizontal_offset, min_x), max_x)
                center_y = min(max(y + direction_y * vertical_offset, min_y), max_y)
                box = (
                    center_x - half_width,
                    center_y - half_height,
                    center_x + half_width,
                    center_y + half_height,
                )
                collisions = sum(
                    overlap_area(box, marker_box)
                    for marker_box in marker_bounds
                )
                collisions += sum(overlap_area(box, other) for other in placed)
                distance = (center_x - x) ** 2 + (center_y - y) ** 2
                score = (collisions, distance, ring, direction_index)
                if best_score is None or score < best_score:
                    best_score = score
                    best_box = box

        placed.append(best_box)
    return tuple(placed)


def build_scene_markers(
    people, simulated_people, submerged, monitor, selected_person_id=None, pool_region=None
):
    """Return markers for simulated or manually tracked people only."""
    markers = []
    visible_people = [
        person
        for person in people.values()
        if (
            (person.is_unknown and person.id in simulated_people)
            or person.id in submerged
            or person.id == selected_person_id
            or simulated_people.get(person.id)
        )
    ]
    interior_points = (
        pool_region.interior_points(len(visible_people))
        if pool_region and visible_people
        else ()
    )
    for index, person in enumerate(visible_people):
        actor = simulated_people.get(person.id)
        x, y = (
            (actor.x, actor.y)
            if actor
            else (
                interior_points[index]
                if pool_region
                else (0.25 + (index % 4) * 0.16, 0.4 + (index // 4) * 0.17)
            )
        )
        markers.append(
            {
                "id": person.id,
                "name": person.name,
                "face_path": getattr(person, "face_path", ""),
                "x": x,
                "y": y,
                "underwater": (
                    person.id in submerged
                    or (actor.underwater if actor else False)
                ),
                "alerted": monitor.is_alerted(person.id),
            }
        )
    for actor in simulated_people.values():
        if actor.id not in people:
            markers.append(
                {
                    "id": actor.id,
                    "name": actor.name,
                    "face_path": "",
                    "x": actor.x,
                    "y": actor.y,
                    "underwater": actor.underwater,
                    "alerted": monitor.is_alerted(actor.id),
                }
            )
    return markers
