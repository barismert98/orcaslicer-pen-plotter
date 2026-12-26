"""Orders strokes to cut pen-up travel: greedy nearest end, reversing a stroke when its end is nearer.

Text keeps reading order: each line is ordered on its own, then the next line follows.
"""
from __future__ import annotations

import math

from .paths import Point, Stroke


def order_strokes(strokes: list[Stroke], start: Point = (0.0, 0.0)) -> list[Stroke]:
    remaining = list(strokes)
    ordered, here = [], start
    while remaining:
        best_index, best_reversed, best_distance = 0, False, math.inf
        for index, stroke in enumerate(remaining):
            for flipped, end in ((False, stroke.start), (True, stroke.end)):
                distance = math.dist(here, end)
                if distance < best_distance:
                    best_index, best_reversed, best_distance = index, flipped, distance
        chosen = remaining.pop(best_index)
        chosen = chosen.reversed() if best_reversed else chosen
        ordered.append(chosen)
        here = chosen.end
    return ordered


def order_lines(lines: list[list[Stroke]], start: Point) -> list[Stroke]:
    ordered, here = [], start
    for line in lines:
        greedy = order_strokes(line, here)
        # Greedy is usually shorter but not always; keep whichever travels less.
        placed = greedy if travel_length(greedy, here) <= travel_length(line, here) else list(line)
        ordered += placed
        if placed:
            here = placed[-1].end
    return ordered


def travel_length(strokes: list[Stroke], start: Point) -> float:
    total, here = 0.0, start
    for stroke in strokes:
        total += math.dist(here, stroke.start)
        here = stroke.end
    return total
