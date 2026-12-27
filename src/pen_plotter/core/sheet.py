"""Paper, pen and placement: where the drawing lands on the bed, and whether it may.

Paper coordinates: origin at the sheet's bottom-left (the corner nearest the user, on the left),
y away from the user, in mm. The whole sheet must lie on the bed, and so must all that is drawn.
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
SPRING_MIN, SPRING_MAX = 1.5, 15.0
LIFT_MIN, LIFT_MAX = 0.5, 10.0
MAX_OFFSET = 80.0
SAFE_CLEARANCE = 10.0  # the nozzle's height above the pen-tip-on-paper height while homing and parking
FITTING_INSET = 10.0  # mm behind the paper's front edge: where the pen hangs at the pause
FITTING_STEP = 1.0  # mm; how finely a reachable place behind that is looked for
PLACEMENT_STEPS = 50  # how finely the default place moves toward the bed's middle

# The touch test draws lines from just above the measured height to just below it. When line 1 leaves
# no mark, the last line presses at most TOUCH_SPAN into the spring, less than any spring allowed here.
# That is arithmetic on the designed travel: no printed holder has been measured yet.
TOUCH_LINES = 10
TOUCH_START_ABOVE = 0.8  # mm above the ruler reading of how far the tip sits below the nozzle
TOUCH_STEP = 0.15
TOUCH_SPAN = TOUCH_STEP * (TOUCH_LINES - 1)
TOUCH_TOLERANCE = 1.0  # a touch height further than this from the ruler reading belongs to another setup
ROUNDING = 1e-6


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
    measured: bool = False  # the user has saved a ruler reading; until then `protrusion` is only a placeholder
    offset_checked: bool = False  # the offset cross was drawn and its place typed in; until then the offset is an estimate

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
        if self.touch_z is not None and abs(self.touch_z - self.protrusion) > TOUCH_TOLERANCE + ROUNDING:
            raise JobRefused("The saved touch height does not belong to this pen measurement. Run the touch test again.")

    def require_measured(self) -> None:
        if not self.measured:
            raise JobRefused("Measure the pen first: type how far its tip sits below the nozzle, then press Save.")

    def _touch(self) -> float:
        if self.touch_z is None:
            raise JobRefused("Set up the pen first: measure it and draw the touch test, so the plugin knows where the pen meets the paper.")
        return self.touch_z

    @property
    def down_z(self) -> float:
        return self._touch() - self.press_depth

    @property
    def up_z(self) -> float:
        return self._touch() + self.pen_up_lift

    @property
    def lowest_z(self) -> float:
        """The lowest nozzle height any job for this pen may use, whatever its touch height."""
        return self.protrusion - TOUCH_TOLERANCE - self.press_depth

    @property
    def safe_z(self) -> float:
        return self.protrusion + SAFE_CLEARANCE


def reach(profile: MachineProfile, pen: PenSettings) -> tuple:
    """The box (x0, y0, x1, y1) around the places the pen can draw with the nozzle still over the bed.
    On a round bed its corners are out of reach."""
    (x0, y0), (x1, y1) = profile.bed_min, profile.bed_max
    return (max(x0, x0 + pen.offset_x), max(y0, y0 + pen.offset_y), min(x1, x1 + pen.offset_x), min(y1, y1 + pen.offset_y))


def paper_corners(paper: Paper, placement: Placement) -> list[Point]:
    """Counter-clockwise from the front left corner."""
    x0, y0 = placement.center[0] - paper.width / 2, placement.center[1] - paper.height / 2
    x1, y1 = x0 + paper.width, y0 + paper.height
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def lies_on_bed(paper: Paper, placement: Placement, profile: MachineProfile) -> bool:
    """Whether the whole sheet has bed under it. Asks the bed's own shape, so a round bed counts as round."""
    corners = paper_corners(paper, placement)
    (x0, y0), (x1, y1) = corners[0], corners[2]
    notched = any(x0 < x < x1 and y0 < y < y1 for x, y in profile.bed)  # a corner of the bed cut into the sheet
    return not notched and all(inside(corner, profile.bed) for corner in corners)


def check_paper(paper: Paper, placement: Placement, profile: MachineProfile) -> None:
    if lies_on_bed(paper, placement, profile):
        return
    past = [f"{gap:.0f} mm past the {side}" for side, gap in overhang(paper, placement, profile).items() if gap >= 0.5]
    where = ", ".join(past) or "at a corner"
    raise JobRefused(f"The paper hangs off the bed ({where}). It must lie flat on the bed: move it or choose a smaller sheet.")


def default_placement(paper: Paper, profile: MachineProfile, pen: PenSettings | None = None) -> Placement:
    """Centered on the part of the bed that both the pen and the nozzle reach. A sheet that would hang off
    the bed there moves toward the bed's middle, only as far as it takes to lie on it."""
    reach_x0, reach_y0, reach_x1, reach_y1 = reach(profile, pen or PenSettings())
    start = ((reach_x0 + reach_x1) / 2, (reach_y0 + reach_y1) / 2)
    middle = ((profile.bed_min[0] + profile.bed_max[0]) / 2, (profile.bed_min[1] + profile.bed_max[1]) / 2)
    for step in range(PLACEMENT_STEPS + 1):
        share = step / PLACEMENT_STEPS
        spot = Placement((start[0] + share * (middle[0] - start[0]), start[1] + share * (middle[1] - start[1])))
        if lies_on_bed(paper, spot, profile):
            return spot
    return Placement(middle)


def can_reach(point: Point, profile: MachineProfile, pen: PenSettings) -> bool:
    """Whether the pen can be there with the nozzle still over the bed."""
    return inside(point, profile.bed) and inside(nozzle_of(point, pen), profile.bed)


def fitting_point(paper: Paper, placement: Placement, profile: MachineProfile, pen: PenSettings) -> Point:
    """Where the pen tip hangs while the user fits it: over the paper, on its middle line and as near its
    front edge as the pen reaches, so the gap to the paper can be seen and the toolhead is within reach."""
    x, middle = placement.center
    y = middle - paper.height / 2 + FITTING_INSET
    while y <= middle:
        if can_reach((x, y), profile, pen):
            return x, y
        y += FITTING_STEP
    raise JobRefused("The pen does not reach the middle of the paper, so it could not be fitted there. Move the paper.")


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
