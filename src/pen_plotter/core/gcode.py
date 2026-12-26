"""Turns ordered pen strokes into a pen-plotter job and runs it through the safety gate.

Job layout: heaters off; home without the pen (Bambu's tested X1 sequence, or a portable G28);
raise to the safe height and park at the front; the preset's own pause while the user fits the
pen and tapes the paper; optionally trace the paper outline at the safe height; draw each stroke
(travel up, lower, draw, lift); raise and park at the front again.

Coordinates written are the nozzle's: the pen tip sits at nozzle + offset.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import safety
from .errors import JobRefused
from .machine import (
    ACCELERATION, DRAW_SPEED_MAX, DRAW_SPEED_MIN, FAMILY_BAMBU_X1, TRAVEL_SPEED, Z_SPEED, MachineProfile,
)
from .paths import Point, Stroke
from .sheet import (
    MIN_NOZZLE_CLEARANCE, Paper, PenSettings, Placement, check_fit, crosses_excluded, inside, nozzle_of,
)

SECONDS_PER_MINUTE = 60.0
MAX_TITLE_CHARACTERS = 80
PARK_FRONT_GAP = 10.0  # mm in from the bed's front edge
PROGRESS_STEP = 5  # percent between M73 progress lines on Bambu printers
STARTUP_SECONDS = {FAMILY_BAMBU_X1: 30.0, "generic": 45.0}  # Motor Music's estimates
SECONDS_PER_Z_MOVE = 1.0

TOUCH_LINES = 10
TOUCH_START_ABOVE = 1.0  # mm above the ruler estimate of the pen protrusion
TOUCH_STEP = 0.2
TOUCH_LINE_LENGTH = 10.0
TOUCH_LINE_GAP = 3.0
TALLY_GAP = 2.0
TALLY_PITCH = 1.0
TALLY_HEIGHT = 1.5

CROSS_SIZE = 20.0
CROSS_SQUARE = 40.0


@dataclass(frozen=True)
class Speeds:
    draw: float
    travel: float
    z: float
    accel: float


@dataclass(frozen=True)
class Job:
    text: str
    seconds: float
    draw_mm: float
    travel_mm: float
    floor_z: float


def speeds_for(profile: MachineProfile, draw_speed: float) -> Speeds:
    draw = min(max(float(draw_speed), DRAW_SPEED_MIN), DRAW_SPEED_MAX, profile.max_speed_xy)
    return Speeds(
        draw=draw,
        travel=min(TRAVEL_SPEED, profile.max_speed_xy),
        z=min(Z_SPEED, profile.max_speed_z),
        accel=min(ACCELERATION, profile.max_accel_xy),
    )


def _safe_title(title: str) -> str:
    flattened = " ".join(title.split())
    return flattened.encode("ascii", "replace").decode("ascii")[:MAX_TITLE_CHARACTERS]


def _feed(speed: float) -> str:
    return f"F{round(speed * SECONDS_PER_MINUTE)}"


def _clamp_to_bed(point: Point, profile: MachineProfile) -> Point:
    (x0, y0), (x1, y1) = profile.bed_min, profile.bed_max
    return (min(max(point[0], x0), x1), min(max(point[1], y0), y1))


class _Writer:
    """Collects body lines and keeps the nozzle position, time and lengths up to date."""

    def __init__(self, profile: MachineProfile, pen: PenSettings, speeds: Speeds) -> None:
        self.profile, self.pen, self.speeds = profile, pen, speeds
        self.lines: list = []  # (text, seconds so far)
        self.seconds = self.draw_mm = self.travel_mm = 0.0
        self.at: Point | None = None
        self.z: float | None = None

    def emit(self, text: str) -> None:
        self.lines.append((text, self.seconds))

    def lift_to(self, z: float) -> None:
        if self.z is not None and abs(self.z - z) < 1e-9:
            return
        self.emit(f"G1 Z{z:.3f} {_feed(self.speeds.z)}")
        self.seconds += SECONDS_PER_Z_MOVE + (abs(z - self.z) / self.speeds.z if self.z is not None else 0.0)
        self.z = z

    def go(self, nozzle: Point, speed: float, drawing: bool) -> None:
        distance = math.dist(self.at, nozzle) if self.at is not None else 0.0
        self.emit(f"G1 X{nozzle[0]:.3f} Y{nozzle[1]:.3f} {_feed(speed)}")
        self.seconds += distance / speed
        if drawing:
            self.draw_mm += distance
        else:
            self.travel_mm += distance
        self.at = nozzle

    def pen_at(self) -> Point | None:
        return None if self.at is None else (self.at[0] + self.pen.offset_x, self.at[1] + self.pen.offset_y)

    def stroke(self, stroke: Stroke, down_z: float, up_z: float) -> None:
        here = self.pen_at()
        if here is not None and (not inside(here, self.profile.bed) or crosses_excluded(here, stroke.start, self.profile)):
            # The pen is only lifted a little: travel high over the purge corner, and from a park
            # where the pen tip hangs off the bed.
            self.lift_to(self.pen.safe_z)
        else:
            self.lift_to(up_z)
        self.go(nozzle_of(stroke.start, self.pen), self.speeds.travel, drawing=False)
        self.lift_to(up_z)
        self.lift_to(down_z)
        for point in stroke.points[1:]:
            self.go(nozzle_of(point, self.pen), self.speeds.draw, drawing=True)
        self.lift_to(up_z)


def _park_point(profile: MachineProfile) -> Point:
    return ((profile.bed_min[0] + profile.bed_max[0]) / 2, profile.bed_min[1] + PARK_FRONT_GAP)


def _start_lines(profile: MachineProfile, pen: PenSettings, speeds: Speeds, title: str, minutes: int) -> list:
    head = [
        f"; Pen Plotter: {_safe_title(title)}",
        "; No extrusion, heaters off. Homes without the pen, then pauses so the pen can be fitted.",
    ]
    if profile.family == FAMILY_BAMBU_X1:
        head += [
            f"M73 P0 R{minutes}",
            "M104 S0", "M140 S0", "M106 S0", "M220 S100", "M400",
            "; Bambu's own start: lower the bed with low Z current, home XY, then home Z at the center.",
            "G91", "M17 Z0.4", "G380 S2 Z30 F300", "G90", "M17 X1.2 Y1.2 Z0.75",
            "G28 X", "G28 Z P0",
        ]
    else:
        head += [
            "; Portable start, untested on this printer: heaters off, home all axes.",
            "M104 S0", "M140 S0", "M106 S0", "M220 S100", "G90", "G21", "G28",
        ]
    park = _park_point(profile)
    return head + [
        f"G1 Z{pen.safe_z:.3f} {_feed(speeds.z)}",
        f"M204 S{speeds.accel:.0f}",
        f"G1 X{park[0]:.3f} Y{park[1]:.3f} {_feed(speeds.travel)}",
        "M400",
        safety.PAUSE_MARKER,
        *profile.pause_lines,
    ]


def _end_lines(profile: MachineProfile) -> list:
    if profile.family == FAMILY_BAMBU_X1:
        return ["M400", "M17 X0.8 Y0.8 Z0.5", "M73 P100 R0"]
    return ["M400"]


def _body_with_progress(writer: _Writer, total: float, bambu: bool) -> list:
    if not bambu:
        return [text for text, _ in writer.lines]
    out, next_step = [], PROGRESS_STEP
    for text, seconds in writer.lines:
        percent = 100.0 * seconds / total if total else 100.0
        while percent >= next_step and next_step < 100:
            out.append(f"M73 P{next_step} R{max(0, round((total - seconds) / SECONDS_PER_MINUTE))}")
            next_step += PROGRESS_STEP
        out.append(text)
    return out


def _finish(writer: _Writer, profile: MachineProfile, pen: PenSettings, title: str, floor_z: float) -> Job:
    park = _park_point(profile)
    writer.lift_to(pen.safe_z)
    writer.go(park, writer.speeds.travel, drawing=False)
    startup = STARTUP_SECONDS.get(profile.family, STARTUP_SECONDS["generic"])
    total = startup + writer.seconds
    bambu = profile.family == FAMILY_BAMBU_X1
    minutes = max(1, round(total / SECONDS_PER_MINUTE))
    lines = (
        _start_lines(profile, pen, writer.speeds, title, minutes)
        + _body_with_progress(writer, writer.seconds, bambu)
        + _end_lines(profile)
    )
    text = "\n".join(lines) + "\n"
    safety.check_gcode(text, profile, (pen.offset_x, pen.offset_y), floor_z, pen.safe_z)
    return Job(text, total, writer.draw_mm, writer.travel_mm, floor_z)


def _new_writer(profile: MachineProfile, pen: PenSettings, speeds: Speeds) -> _Writer:
    if not profile.pause_lines:
        raise JobRefused("This printer's preset has no pause G-code, so the job cannot wait for the pen.")
    pen.validate()
    writer = _Writer(profile, pen, speeds)
    # A pause may park the head, so the first lines after it state the height and place again.
    writer.lift_to(pen.safe_z)
    writer.go(_park_point(profile), speeds.travel, drawing=False)
    return writer


def _trace_outline(writer: _Writer, outline) -> None:
    """Pen-up tour of the paper at the safe height, so the user can check where it will draw.
    Points off the bed are clamped: this is only a guide, and the pen is far above the paper."""
    for stroke in outline or []:
        for point in stroke.points:
            nozzle = _clamp_to_bed(nozzle_of(point, writer.pen), writer.profile)
            writer.go(nozzle, writer.speeds.travel, drawing=False)


def build_drawing(strokes_bed, profile: MachineProfile, pen: PenSettings, speeds: Speeds, outline, title: str) -> Job:
    if not strokes_bed:
        raise JobRefused("There is nothing to draw.")
    writer = _new_writer(profile, pen, speeds)
    down_z, up_z = pen.down_z, pen.up_z
    if down_z < MIN_NOZZLE_CLEARANCE:
        raise JobRefused(
            f"With these pen settings the nozzle would come within {down_z:.1f} mm of the bed. "
            "Check the tip-below-nozzle reading, run the touch test again, or press less."
        )
    check_fit(strokes_bed, profile, pen)
    _trace_outline(writer, outline)
    for stroke in strokes_bed:
        writer.stroke(stroke, down_z, up_z)
    return _finish(writer, profile, pen, title, down_z)


def _touch_z(pen: PenSettings, line: int) -> float:
    return pen.protrusion + TOUCH_START_ABOVE - TOUCH_STEP * (line - 1)


def touch_z_from_line(pen: PenSettings, line: int) -> float:
    if not 1 <= int(line) <= TOUCH_LINES:
        raise JobRefused(f"The line number must be between 1 and {TOUCH_LINES}.")
    return _touch_z(pen, int(line))


def _touch_pattern(at: Point) -> list:
    """Ten short lines from the top down, each with as many tally ticks as its number."""
    width = TOUCH_LINE_LENGTH + TALLY_GAP + TOUCH_LINES * TALLY_PITCH
    height = (TOUCH_LINES - 1) * TOUCH_LINE_GAP + TALLY_HEIGHT
    x0, top = at[0] - width / 2, at[1] + height / 2
    rows = []
    for line in range(1, TOUCH_LINES + 1):
        y = top - (line - 1) * TOUCH_LINE_GAP
        strokes = [Stroke(((x0, y), (x0 + TOUCH_LINE_LENGTH, y)))]
        for tick in range(line):
            tx = x0 + TOUCH_LINE_LENGTH + TALLY_GAP + tick * TALLY_PITCH
            strokes.append(Stroke(((tx, y - TALLY_HEIGHT / 2), (tx, y + TALLY_HEIGHT / 2))))
        rows.append((line, strokes))
    return rows


def build_touch_calibration(profile: MachineProfile, pen: PenSettings, at: Point, speeds: Speeds) -> Job:
    writer = _new_writer(profile, pen, speeds)
    rows = _touch_pattern(at)
    check_fit([s for _, strokes in rows for s in strokes], profile, pen)
    up_z = _touch_z(pen, 1) + pen.pen_up_lift
    for line, strokes in rows:
        for stroke in strokes:
            writer.stroke(stroke, _touch_z(pen, line), up_z)
    return _finish(writer, profile, pen, "touch calibration", _touch_z(pen, TOUCH_LINES))


def offset_pattern(paper: Paper, placement: Placement) -> list:
    cx, cy = placement.center
    h, s = CROSS_SIZE / 2, CROSS_SQUARE / 2
    return [
        Stroke(((cx - h, cy), (cx + h, cy))),
        Stroke(((cx, cy - h), (cx, cy + h))),
        Stroke(((cx - s, cy - s), (cx + s, cy - s), (cx + s, cy + s), (cx - s, cy + s), (cx - s, cy - s))),
    ]


def build_offset_calibration(profile, pen: PenSettings, paper: Paper, placement: Placement, speeds: Speeds) -> Job:
    return build_drawing(offset_pattern(paper, placement), profile, pen, speeds, None, "offset calibration")
