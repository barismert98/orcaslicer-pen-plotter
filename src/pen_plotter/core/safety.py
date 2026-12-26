"""The safety gate: an allow-list over the final G-code text. It refuses, it never repairs.

Before the pause the pen is not fitted yet: the printer may home, but once Z is known the nozzle
stays at or above the safe height. The pause must be the preset's own pause G-code, right after
the marker comment, and made only of known pause commands. A pause may park the head, so after
it the position counts as unknown until the job states it again at the safe height. After the
pause: no homing, Z never below the job's floor or the absolute nozzle clearance, every nozzle
position on the bed, and while Z is below the safe height the pen tip (nozzle plus offset) stays
on the bed and no move crosses an excluded area. Nothing may extrude or heat.
"""
from __future__ import annotations

import math
import re

from .errors import JobRefused
from .machine import ACCELERATION, TRAVEL_SPEED, Z_SPEED, MachineProfile
from .paths import Point
from .sheet import MIN_NOZZLE_CLEARANCE, inside, segment_hits

PAUSE_MARKER = "; PEN: fit the pen, tape the paper, then resume"
SECONDS_PER_MINUTE = 60.0
TOLERANCE = 1e-6

BAMBU_START_LINES = {
    "G91", "M17 Z0.4", "G380 S2 Z30 F300", "M17 X1.2 Y1.2 Z0.75",
}
# "M17 X0.8 Y0.8 Z0.5" is the idle motor current Bambu's own end sequence sets.
ALWAYS_LINES = {"G90", "G21", "M400", "M104 S0", "M140 S0", "M106 S0", "M220 S100", "M17 X0.8 Y0.8 Z0.5"}
HOME_LINES = {"G28", "G28 X", "G28 Z P0"}
Z_HOMES = {"G28", "G28 Z P0"}
PATTERNS = (re.compile(r"M73 P\d+ R\d+$"), re.compile(r"G4 P\d+$"))
ACCELERATION_LINE = re.compile(r"M204 S(\d+(?:\.\d+)?)$")
MOVE = re.compile(r"G1(?:\s|$)")
WORD = re.compile(r"([A-Z])(-?\d+(?:\.\d+)?)")
MOVE_AXES = set("XYZF")
# A preset's pause is the printer's own and is copied as written, but only when every line is a
# known pause command: the pen is being fitted while it runs. M0 and M1 may carry a message.
KNOWN_PAUSE = re.compile(r"(?:M400 U1|M400|M25|M601|PAUSE|M[01](?:\s.*)?)$", re.IGNORECASE)


def _fail(number: int, line: str, reason: str) -> None:
    raise JobRefused(f"Safety check refused line {number} ({line!r}): {reason}")


class _Gate:
    def __init__(self, profile: MachineProfile, pen_offset: Point, floor_z: float, safe_z: float) -> None:
        self.profile = profile
        self.offset = pen_offset
        self.floor_z = max(floor_z, MIN_NOZZLE_CLEARANCE)
        self.safe_z = safe_z
        self.xy_cap = min(TRAVEL_SPEED, profile.max_speed_xy)
        self.z_cap = min(Z_SPEED, profile.max_speed_z)
        self.accel_cap = min(ACCELERATION, profile.max_accel_xy)
        self.x = self.y = self.z = None
        self.feed = None
        self.relative = False
        self.paused = False
        self.pause_left = None  # lines of the preset's pause still expected after the marker

    def check(self, number: int, raw: str) -> None:
        if raw.strip() == PAUSE_MARKER:
            if self.paused:
                _fail(number, raw, "a second pause")
            self.paused = True
            self.pause_left = list(self.profile.pause_lines)
            return
        line = raw.split(";", 1)[0].strip()
        if not line:
            return
        if self.pause_left:
            if line != self.pause_left.pop(0):
                _fail(number, raw, "the pause must be the printer preset's own pause G-code")
            if not self.pause_left:
                self.x = self.y = self.z = None  # the pause may have parked the head
            return
        self._check_line(number, raw, line)

    def _check_line(self, number: int, raw: str, line: str) -> None:
        if line in HOME_LINES:
            if self.paused:
                _fail(number, raw, "the printer may not home once the pen is fitted")
            if line in Z_HOMES:
                self.z = None
            self.x = self.y = None
            return
        if line in ("G90", "G91"):
            self.relative = line == "G91"
            return
        if line in ALWAYS_LINES or (line in BAMBU_START_LINES and not self.paused):
            return
        if any(pattern.match(line) for pattern in PATTERNS):
            return
        accel = ACCELERATION_LINE.match(line)
        if accel:
            if float(accel.group(1)) > self.accel_cap + TOLERANCE:
                _fail(number, raw, f"acceleration above {self.accel_cap:g} mm/s^2")
            return
        if MOVE.match(line):
            self._check_move(number, raw, line)
            return
        _fail(number, raw, "not on the allow-list")

    def _check_move(self, number: int, raw: str, line: str) -> None:
        if self.relative:
            _fail(number, raw, "relative moves are not allowed")
        words = dict(WORD.findall(line[2:]))
        if set(words) - MOVE_AXES or WORD.sub("", line[2:]).strip():
            _fail(number, raw, "a move may only carry X, Y, Z and F")
        if "F" in words:
            self.feed = float(words["F"])
        if self.feed is None:
            _fail(number, raw, "a move without a feed rate")
        moves_xy = "X" in words or "Y" in words
        if moves_xy and self.z is None:
            _fail(number, raw, "an XY move before Z is known")
        x = float(words.get("X", self.x if self.x is not None else math.nan))
        y = float(words.get("Y", self.y if self.y is not None else math.nan))
        z = float(words["Z"]) if "Z" in words else self.z
        if moves_xy and (math.isnan(x) or math.isnan(y)):
            _fail(number, raw, "an XY move before both X and Y are known")
        self._check_speed(number, raw, x, y, z)
        self._check_height(number, raw, z)
        if not math.isnan(x) and not math.isnan(y):
            before = None if self.x is None or self.y is None else (self.x, self.y)
            self._check_position(number, raw, before, (x, y), z)
        self.x, self.y, self.z = (None if math.isnan(x) else x), (None if math.isnan(y) else y), z

    def _check_speed(self, number: int, raw: str, x: float, y: float, z: float | None) -> None:
        xy = 0.0 if self.x is None or math.isnan(x) else math.dist((self.x, self.y), (x, y))
        dz = 0.0 if self.z is None or z is None else abs(z - self.z)
        length = math.hypot(xy, dz)
        if length == 0:
            return
        speed = self.feed / SECONDS_PER_MINUTE
        if speed * xy / length > self.xy_cap + TOLERANCE:
            _fail(number, raw, f"XY speed above {self.xy_cap:g} mm/s")
        if speed * dz / length > self.z_cap + TOLERANCE:
            _fail(number, raw, f"Z speed above {self.z_cap:g} mm/s")
        if self.z is None and z is not None and speed > self.z_cap + TOLERANCE:
            _fail(number, raw, f"Z speed above {self.z_cap:g} mm/s")

    def _check_height(self, number: int, raw: str, z: float | None) -> None:
        if z is None:
            return
        if not self.paused and z < self.safe_z - TOLERANCE:
            _fail(number, raw, f"Z below the safe height {self.safe_z:g} mm before the pen pause")
        if self.paused and z < self.floor_z - TOLERANCE:
            _fail(number, raw, f"Z below the job's floor {self.floor_z:g} mm")
        if self.paused and self.x is None and z < self.safe_z - TOLERANCE:
            _fail(number, raw, "the head goes low before its position is known after the pause")
        if z > self.profile.height + TOLERANCE:
            _fail(number, raw, "Z above the printer's height")

    def _pen(self, nozzle: Point) -> Point:
        return (nozzle[0] + self.offset[0], nozzle[1] + self.offset[1])

    def _check_position(self, number: int, raw: str, before: Point | None, nozzle: Point, z: float | None) -> None:
        if not inside(nozzle, self.profile.bed):
            _fail(number, raw, "the nozzle would leave the bed")
        low_before = self.z is not None and self.z < self.safe_z - TOLERANCE
        low_after = z is not None and z < self.safe_z - TOLERANCE
        if not self.paused or not (low_before or low_after):
            return
        pen = self._pen(nozzle)
        if not inside(pen, self.profile.bed):
            _fail(number, raw, "the pen tip would leave the bed while low")
        start = self._pen(before) if before is not None else pen
        if any(segment_hits(start, pen, area) for area in self.profile.excluded):
            _fail(number, raw, "the pen tip would cross an excluded area while low")

    def finish(self) -> None:
        if not self.paused:
            raise JobRefused("Safety check refused the job: it has no pen pause.")
        if self.pause_left:
            raise JobRefused("Safety check refused the job: the pen pause is incomplete.")


def check_gcode(text: str, profile: MachineProfile, pen_offset: Point, floor_z: float, safe_z: float) -> None:
    if not profile.pause_lines:
        raise JobRefused("This printer's preset has no pause G-code, so the job cannot wait for the pen.")
    for line in profile.pause_lines:
        if not KNOWN_PAUSE.match(line.split(";", 1)[0].strip()):
            raise JobRefused(
                f"This printer's pause G-code contains {line!r}, which is not a known pause command "
                "(M400 U1, M0, M1, M25, M601 or PAUSE), so the job cannot wait for the pen safely."
            )
    gate = _Gate(profile, pen_offset, floor_z, safe_z)
    for number, line in enumerate(text.splitlines(), start=1):
        gate.check(number, line)
    gate.finish()
