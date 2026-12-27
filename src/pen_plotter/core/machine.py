"""The printer as Pen Plotter sees it, read from OrcaSlicer's printer preset.

Bed, excluded areas, pause G-code and speed limits all come from the preset, so any printer with
a build volume works. Only the start sequence depends on the model: the X1 Carbon gets Bambu's
own, every other printer a portable one (see gcode.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .errors import JobRefused
from .paths import Point

X1C_MODEL = "Bambu Lab X1 Carbon"
FAMILY_BAMBU_X1, FAMILY_GENERIC = "bambu_x1", "generic"

DRAW_SPEED_DEFAULT = 40.0  # mm/s
DRAW_SPEED_MIN = 5.0
DRAW_SPEED_MAX = 100.0
TRAVEL_SPEED = 150.0
ACCELERATION = 2000.0  # mm/s^2
Z_SPEED = 10.0

# The X1 Carbon, for a preset value OrcaSlicer does not report. The pause is deliberately absent:
# a printer whose preset has no pause G-code cannot run a job that waits for the pen.
FALLBACK = {
    "printable_area": "0x0,256x0,256x256,0x256",
    "printable_height": "250",
    "bed_exclude_area": "0x0,18x0,18x28,0x28",
    "machine_pause_gcode": "M400 U1",
    "machine_max_speed_x": "500",
    "machine_max_speed_y": "500",
    "machine_max_speed_z": "20",
    "machine_max_acceleration_x": "20000",
    "machine_max_acceleration_y": "20000",
}
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
POINT = re.compile(r"(-?\d+(?:\.\d+)?)x(-?\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class MachineProfile:
    name: str
    bed: tuple
    bed_min: Point
    bed_max: Point
    height: float
    excluded: tuple
    pause_lines: tuple
    family: str
    max_speed_xy: float
    max_speed_z: float
    max_accel_xy: float
    start_tried: bool  # the start sequence has run on a real printer of this model; a whole job has not


def _first_number(text: str | None, fallback: str) -> float:
    """The first value (the normal mode). Zero or less means the preset sets no limit: use the fallback."""
    found = NUMBER.search(text or "")
    if found is None or float(found.group()) <= 0:
        found = NUMBER.search(fallback)
    return float(found.group())


def _polygon(text: str | None) -> tuple:
    return tuple((float(x), float(y)) for x, y in POINT.findall(text or ""))


def _pause_lines(text: str | None) -> tuple:
    """One command per line, comments and empty lines dropped, so the job and the gate see the same text."""
    lines = (line.split(";", 1)[0].strip() for line in (text or "").replace("\\n", "\n").splitlines())
    return tuple(line for line in lines if line)


def profile_from_preset(value_of: Callable[[str], str | None]) -> MachineProfile:
    def number(key: str) -> float:
        return _first_number(value_of(key), FALLBACK[key])

    model = (value_of("printer_model") or "").strip()
    is_x1c = model == X1C_MODEL
    bed = _polygon(value_of("printable_area"))
    if len(bed) < 3 or NUMBER.search(value_of("printable_height") or "") is None:
        if not is_x1c:  # the X1 Carbon's size must never stand in for another printer's
            raise JobRefused("OrcaSlicer did not report this printer's bed size and height, so no job can be checked.")
        bed = bed if len(bed) >= 3 else _polygon(FALLBACK["printable_area"])
    excluded_value = value_of("bed_exclude_area")
    if excluded_value is None and is_x1c:
        excluded_value = FALLBACK["bed_exclude_area"]  # the purge corner is the X1C's own
    excluded = _polygon(excluded_value)
    return MachineProfile(
        name=(value_of("printer_settings_id") or model or "Selected printer").strip(),
        bed=bed,
        bed_min=(min(x for x, _ in bed), min(y for _, y in bed)),
        bed_max=(max(x for x, _ in bed), max(y for _, y in bed)),
        height=number("printable_height"),
        excluded=(excluded,) if len(excluded) >= 3 else (),
        pause_lines=_pause_lines(value_of("machine_pause_gcode")),
        family=FAMILY_BAMBU_X1 if is_x1c else FAMILY_GENERIC,
        max_speed_xy=min(number("machine_max_speed_x"), number("machine_max_speed_y")),
        max_speed_z=number("machine_max_speed_z"),
        max_accel_xy=min(number("machine_max_acceleration_x"), number("machine_max_acceleration_y")),
        start_tried=is_x1c,
    )
