"""Paper, pen and placement: where the drawing lands on the bed, and whether it may.

Paper coordinates: origin at the sheet's bottom-left (the corner nearest the user, on the left),
y away from the user, in mm. The sheet may hang off the bed; only what is drawn must be on it.
Z is the nozzle's height; the pen tip sits `protrusion` mm below the nozzle.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .errors import JobRefused
from .machine import MachineProfile
from .paths import Point, Stroke, map_points

PAPERS = {"a4": (210, 297), "a5": (148, 210), "a6": (105, 148), "postcard": (148, 105)}
PAPER_KINDS = (*PAPERS, "custom")
ORIENTATIONS = ("portrait", "landscape")
CUSTOM_MIN, CUSTOM_MAX = 50.0, 400.0
DEFAULT_MARGIN = 10.0

MIN_PROTRUSION = 2.0  # the nozzle must stay clear of the paper
MIN_NOZZLE_CLEARANCE = 1.0  # the nozzle never goes lower than this above the bed, whatever the settings
SPRING_MIN, SPRING_MAX = 0.5, 15.0
LIFT_MIN, LIFT_MAX = 0.5, 10.0
MAX_OFFSET = 80.0
BACK_EDGE_KEEP = 2.0  # mm between the writing area's top and the bed's back edge, by default
SAFE_CLEARANCE = 10.0  # the nozzle's height above the pen-tip-on-paper height while homing and parking


@dataclass(frozen=True)
class Paper:
    width: float
    height: float
    margin: float = DEFAULT_MARGIN

    def box(self) -> tuple:
        return (self.margin, self.margin, self.width - self.margin, self.height - self.margin)


def paper_from(kind: str, orientation: str, custom_w=None, custom_h=None, margin: float = DEFAULT_MARGIN) -> Paper:
    if kind == "custom":
        width, height = float(custom_w or 0), float(custom_h or 0)
        if not (CUSTOM_MIN <= width <= CUSTOM_MAX and CUSTOM_MIN <= height <= CUSTOM_MAX):
            raise JobRefused(f"Custom paper sides must be between {CUSTOM_MIN:g} and {CUSTOM_MAX:g} mm.")
    elif kind in PAPERS:
        width, height = PAPERS[kind]
    else:
        raise JobRefused(f"Unknown paper size {kind!r}.")
    if orientation not in ORIENTATIONS:
        raise JobRefused(f"Unknown orientation {orientation!r}.")
    short, long = sorted((width, height))
    if kind != "custom":
        width, height = (short, long) if orientation == "portrait" else (long, short)
    if not 0 <= margin < min(width, height) / 2:
        raise JobRefused("The margin leaves no room to write on the paper.")
    return Paper(width, height, margin)


@dataclass(frozen=True)
class Placement:
    center: Point  # the paper's center, in bed coordinates


@dataclass(frozen=True)
class PenSettings:
    offset_x: float = 0.0  # pen tip minus nozzle, in mm
    offset_y: float = 0.0
    protrusion: float = 10.0  # pen tip below the nozzle tip, measured roughly with a ruler
    spring_travel: float = 3.0
    press_depth: float = 0.5
    pen_up_lift: float = 2.0
    touch_z: float | None = None  # nozzle Z at which the pen first marks the paper

    def validate(self) -> None:
        numbers = [self.offset_x, self.offset_y, self.protrusion, self.spring_travel, self.press_depth, self.pen_up_lift]
        if self.touch_z is not None:
            numbers.append(self.touch_z)
        if not all(math.isfinite(value) for value in numbers):
            raise JobRefused("Pen settings must be plain numbers.")
        if not SPRING_MIN <= self.spring_travel <= SPRING_MAX:
            raise JobRefused(f"Spring travel must be between {SPRING_MIN:g} and {SPRING_MAX:g} mm.")
        if self.press_depth < 0:
            raise JobRefused("Press depth cannot be negative.")
        if self.protrusion < MIN_PROTRUSION:
            raise JobRefused(f"The pen tip must reach at least {MIN_PROTRUSION:g} mm below the nozzle.")
        if self.press_depth > self.spring_travel / 2:
            raise JobRefused("Press depth may be at most half of the spring travel.")
        if not LIFT_MIN <= self.pen_up_lift <= LIFT_MAX:
            raise JobRefused(f"Pen lift must be between {LIFT_MIN:g} and {LIFT_MAX:g} mm.")
        if abs(self.offset_x) > MAX_OFFSET or abs(self.offset_y) > MAX_OFFSET:
            raise JobRefused(f"Pen offsets must be within {MAX_OFFSET:g} mm of the nozzle.")

    def _touch(self) -> float:
        if self.touch_z is None:
            raise JobRefused("Run the touch calibration first, so the plugin knows where the pen meets the paper.")
        return self.touch_z

    @property
    def down_z(self) -> float:
        return self._touch() - self.press_depth

    @property
    def up_z(self) -> float:
        return self._touch() + self.pen_up_lift

    @property
    def safe_z(self) -> float:
        return self.protrusion + SAFE_CLEARANCE


def default_placement(paper: Paper, profile: MachineProfile, pen: PenSettings | None = None) -> Placement:
    """Centered on the part of the bed that both the pen and the nozzle reach, but moved toward the
    user when the writing area's top would be off that part's back edge: text starts at the top, so
    a tall sheet like A4 on a 256 mm bed still takes short text."""
    offset_x, offset_y = (pen.offset_x, pen.offset_y) if pen else (0.0, 0.0)
    (x0, y0), (x1, y1) = profile.bed_min, profile.bed_max
    reach_x0, reach_x1 = max(x0, x0 + offset_x), min(x1, x1 + offset_x)
    reach_y0, reach_y1 = max(y0, y0 + offset_y), min(y1, y1 + offset_y)
    center_y = (reach_y0 + reach_y1) / 2
    highest_center = reach_y1 - BACK_EDGE_KEEP - (paper.height / 2 - paper.margin)
    return Placement(((reach_x0 + reach_x1) / 2, min(center_y, highest_center)))


def to_bed(strokes, paper: Paper, placement: Placement) -> list[Stroke]:
    dx = placement.center[0] - paper.width / 2
    dy = placement.center[1] - paper.height / 2
    return map_points(strokes, lambda p: (p[0] + dx, p[1] + dy))


def nozzle_of(point: Point, pen: PenSettings) -> Point:
    return (point[0] - pen.offset_x, point[1] - pen.offset_y)


def inside(point: Point, polygon) -> bool:
    """Ray cast; points on the edge count as inside."""
    x, y = point
    hit = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
            cross = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
            if abs(cross) < 1e-9:
                return True
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _orientation(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Point, b: Point, p: Point) -> bool:
    return min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9


def _segments_cross(a: Point, b: Point, c: Point, d: Point) -> bool:
    d1, d2 = _orientation(c, d, a), _orientation(c, d, b)
    d3, d4 = _orientation(a, b, c), _orientation(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0 not in (d1, d2, d3, d4):
        return True
    return any(abs(o) < 1e-9 and _on_segment(p, q, r) for o, p, q, r in ((d1, c, d, a), (d2, c, d, b), (d3, a, b, c), (d4, a, b, d)))


def segment_hits(a: Point, b: Point, polygon) -> bool:
    """True when the segment a-b touches the polygon: an end inside, or a crossing of an edge."""
    if inside(a, polygon) or inside(b, polygon):
        return True
    return any(_segments_cross(a, b, p, q) for p, q in zip(polygon, polygon[1:] + polygon[:1]))


def _side(point: Point, profile: MachineProfile) -> str:
    (x0, y0), (x1, y1) = profile.bed_min, profile.bed_max
    gaps = {"left": x0 - point[0], "right": point[0] - x1, "front": y0 - point[1], "back": point[1] - y1}
    side = max(gaps, key=gaps.get)
    return f"{max(gaps[side], 0):.1f} mm past the {side} edge"


def check_pen_point(point: Point, profile: MachineProfile) -> None:
    if not inside(point, profile.bed):
        raise JobRefused(f"The drawing leaves the bed: a pen point is {_side(point, profile)}.")
    for area in profile.excluded:
        if inside(point, area):
            raise JobRefused("The drawing reaches into an excluded area of the bed (the purge corner).")


def check_nozzle_point(point: Point, profile: MachineProfile) -> None:
    if not inside(point, profile.bed):
        raise JobRefused(f"The nozzle would leave the bed: it would be {_side(point, profile)}. Move the paper.")


def crosses_excluded(a: Point, b: Point, profile: MachineProfile) -> bool:
    return any(segment_hits(a, b, area) for area in profile.excluded)


def check_fit(strokes_bed, profile: MachineProfile, pen: PenSettings) -> None:
    for stroke in strokes_bed:
        for point in stroke.points:
            check_pen_point(point, profile)
            check_nozzle_point(nozzle_of(point, pen), profile)
        for a, b in zip(stroke.points, stroke.points[1:]):
            if crosses_excluded(a, b, profile):
                raise JobRefused("The drawing crosses an excluded area of the bed (the purge corner).")


def overhang(paper: Paper, placement: Placement, profile: MachineProfile) -> dict:
    (bx0, by0), (bx1, by1) = profile.bed_min, profile.bed_max
    x0 = placement.center[0] - paper.width / 2
    y0 = placement.center[1] - paper.height / 2
    x1, y1 = x0 + paper.width, y0 + paper.height
    return {
        "left": max(bx0 - x0, 0.0), "right": max(x1 - bx1, 0.0),
        "front": max(by0 - y0, 0.0), "back": max(y1 - by1, 0.0),
    }
