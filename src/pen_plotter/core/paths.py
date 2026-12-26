"""Strokes: the pen-down polylines every input (text now, SVG and images later) is turned into."""
from __future__ import annotations

import math
from dataclasses import dataclass

Point = tuple[float, float]
MIN_POINTS = 2


@dataclass(frozen=True)
class Stroke:
    points: tuple[Point, ...]

    def __post_init__(self) -> None:
        if len(self.points) < MIN_POINTS:
            raise ValueError("a stroke needs at least two points")

    @property
    def start(self) -> Point:
        return self.points[0]

    @property
    def end(self) -> Point:
        return self.points[-1]

    def length(self) -> float:
        return sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:]))

    def reversed(self) -> "Stroke":
        return Stroke(self.points[::-1])


def bounds(strokes) -> tuple[float, float, float, float] | None:
    xs = [x for stroke in strokes for x, _ in stroke.points]
    ys = [y for stroke in strokes for _, y in stroke.points]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def map_points(strokes, function) -> list[Stroke]:
    return [Stroke(tuple(function(point) for point in stroke.points)) for stroke in strokes]


def translate(strokes, dx: float, dy: float) -> list[Stroke]:
    return map_points(strokes, lambda p: (p[0] + dx, p[1] + dy))


def scale(strokes, factor: float) -> list[Stroke]:
    return map_points(strokes, lambda p: (p[0] * factor, p[1] * factor))
