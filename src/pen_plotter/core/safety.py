"""The safety gate: an allow-list over the final G-code text. It refuses, it never repairs.

Before the pause the pen is not fitted yet: the printer may home, but once Z is known the nozzle
stays at or above the safe height. The pause must be the preset's own pause G-code, right after
the marker comment, and made only of known pause commands. It must come at the safe height with the
pen's place over the bed, where the user can see the gap. A pause may park the head, so after
it the position counts as unknown until the job states it again at the safe height. After the
pause: no homing, Z never below the job's floor or the absolute nozzle clearance, every nozzle
position on the bed, and while Z is below the safe height the pen tip (nozzle plus offset) stays
on the bed and no move crosses an excluded area. Below the pen-up travel height the head moves
only as fast as it draws and never sideways and down at once. The printer must be homed before
its first move, and the job must end with the pen up. Nothing may extrude or heat.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .errors import JobRefused
from .machine import ACCELERATION, FAMILY_BAMBU_X1, TRAVEL_SPEED, Z_SPEED, MachineProfile
from .paths import Point
from .sheet import MIN_NOZZLE_CLEARANCE, inside, segment_hits

PAUSE_MARKER = "; PEN: fit the pen, tape the paper, then resume"
REHEARSAL_MARKER = "; REHEARSAL: fit nothing, wait, then resume"
PAUSE_MARKERS = (PAUSE_MARKER, REHEARSAL_MARKER)
SECONDS_PER_MINUTE = 60.0
TOLERANCE = 1e-6
HEIGHT_ROUNDING = 1e-3  # mm; heights are written with three decimals
FEED_ROUNDING = 0.01  # mm/s; feed rates are written as whole mm/min

BAMBU_START_LINES = {
    "G91", "M17 Z0.4", "G380 S2 Z30 F300", "M17 X1.2 Y1.2 Z0.75",
}
# "M17 X0.8 Y0.8 Z0.5" is the idle motor current Bambu's own end sequence sets.
ALWAYS_LINES = {"G90", "G21", "M400", "M104 S0", "M140 S0", "M106 S0", "M220 S100", "M17 X0.8 Y0.8 Z0.5"}
BAMBU_HOME_LINES = {"G28 X", "G28 Z P0"}  # G28 X homes X and Y on the X1
HOME_ALL = "G28"
PATTERNS = (re.compile(r"M73 P\d+ R\d+$"), re.compile(r"G4 P\d+$"))
ACCELERATION_LINE = re.compile(r"M204 S(\d+(?:\.\d+)?)$")
MOVE = re.compile(r"G1(?:\s|$)")
WORD = re.compile(r"([A-Z])(-?\d+(?:\.\d+)?)")
MOVE_AXES = set("XYZF")
# A preset's pause is the printer's own and is copied as written, but only when every line is a
# known pause command: the pen is being fitted while it runs. A plain M400 only waits for the moves
# to finish, so a pause needs one command that really stops. M0 and M1 must stand alone: S and P after
# them set a time after which the printer goes on by itself, and firmware reads other text differently.
WAITS_FOR_USER = re.compile(r"(?:M400 U1|M25|M601|PAUSE|M[01])$", re.IGNORECASE)
STOP_WITH_ARGUMENTS = re.compile(r"M[01]\s", re.IGNORECASE)
WAITS_FOR_MOVES = "M400"


@dataclass(frozen=True)
class Limits:
    """What one job may do, in nozzle heights and mm/s."""
    pen_offset: Point
    floor_z: float  # the lowest the job draws
    travel_z: float  # below this the pen counts as down
    safe_z: float
    draw_speed: float


def _fail(number: int, line: str, reason: str) -> None:
    raise JobRefused(f"Safety check refused line {number} ({line!r}): {reason}")


class _Gate:
    def __init__(self, profile: MachineProfile, limits: Limits) -> None:
        self.profile = profile
        self.offset = limits.pen_offset
        self.floor_z = max(limits.floor_z, MIN_NOZZLE_CLEARANCE)
        self.travel_z = limits.travel_z
        self.safe_z = limits.safe_z
        self.draw_speed = limits.draw_speed
        self.bambu_x1 = profile.family == FAMILY_BAMBU_X1
        self.still_to_home = BAMBU_HOME_LINES if self.bambu_x1 else {HOME_ALL}
        self.xy_cap = min(TRAVEL_SPEED, profile.max_speed_xy)
        self.z_cap = min(Z_SPEED, profile.max_speed_z)
        self.accel_cap = min(ACCELERATION, profile.max_accel_xy)
        self.x = self.y = self.z = None
        self.feed = None
        self.relative = False
        self.paused = False
        self.pause_left = None  # lines of the preset's pause still expected after the marker

    def check(self, number: int, raw: str) -> None:
        if raw.strip() in PAUSE_MARKERS:
            if self.paused:
                _fail(number, raw, "a second pause")
            self._check_pause_place(number, raw)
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

    def _check_pause_place(self, number: int, raw: str) -> None:
        if self.x is None or self.y is None or self.z is None:
            _fail(number, raw, "the job must state where it stops before the pen pause")
        if abs(self.z - self.safe_z) > HEIGHT_ROUNDING:
            _fail(number, raw, f"the pen pause must come at the safe height {self.safe_z:g} mm")
        if not inside(self._pen((self.x, self.y)), self.profile.bed):
            _fail(number, raw, "the pen would be fitted beside the bed")

    def _check_line(self, number: int, raw: str, line: str) -> None:
        if line == HOME_ALL or (self.bambu_x1 and line in BAMBU_HOME_LINES):
            if self.paused:
                _fail(number, raw, "the printer may not home once the pen is fitted")
            self.still_to_home = set() if line == HOME_ALL else self.still_to_home - {line}
            self.x = self.y = self.z = None
            return
        if line in ("G90", "G91"):
            self.relative = line == "G91"
            return
        if line in ALWAYS_LINES or (self.bambu_x1 and line in BAMBU_START_LINES and not self.paused):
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
        if self.still_to_home:
            _fail(number, raw, "a move before the printer is homed")
        found = WORD.findall(line[2:])
        words = dict(found)
        if set(words) - MOVE_AXES or WORD.sub("", line[2:]).strip():
            _fail(number, raw, "a move may only carry X, Y, Z and F")
        if len(words) != len(found):
            _fail(number, raw, "a move may name each axis only once")
        if "F" in words:
            self.feed = float(words["F"])
            if self.feed <= 0:
                _fail(number, raw, "a feed rate must be above zero")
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
        if moves_xy:
            self._check_pen_down_move(number, raw, z)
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

    def _check_pen_down_move(self, number: int, raw: str, z: float) -> None:
        """A travel at drawing height would drag the pen across the paper; a slanted move would drive it in."""
        if not self.paused or min(self.z, z) >= self.travel_z - TOLERANCE:
            return
        if abs(self.z - z) > TOLERANCE:
            _fail(number, raw, "the pen may only go straight up and down")
        if self.feed / SECONDS_PER_MINUTE > self.draw_speed + FEED_ROUNDING:
            _fail(number, raw, "a travel move this low would drag the pen; it must be lifted first")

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
        if self.z is None or self.z < self.safe_z - TOLERANCE:
            raise JobRefused("Safety check refused the job: it does not end with the pen up at the safe height.")


def check_gcode(text: str, profile: MachineProfile, limits: Limits) -> None:
    if not profile.pause_lines:
        raise JobRefused("This printer's preset has no pause G-code, so the job cannot wait for the pen.")
    commands = [line.split(";", 1)[0].strip() for line in profile.pause_lines]
    for line in commands:
        if STOP_WITH_ARGUMENTS.match(line):
            raise JobRefused(
                f"This printer's pause G-code is {line!r}. With anything after M0 or M1, the printer may go on by itself "
                "while your hands are at the toolhead, so no job is made. In the printer preset, a pause of M0 alone is accepted."
            )
    if not any(WAITS_FOR_USER.match(command) for command in commands):
        raise JobRefused("This printer's pause G-code does not stop the printer, so the job cannot wait for the pen.")
    for line in commands:
        if line.upper() != WAITS_FOR_MOVES and not WAITS_FOR_USER.match(line):
            raise JobRefused(
                f"This printer's pause G-code contains {line!r}, which is not a known pause command "
                "(M400 U1, M0, M1, M25, M601 or PAUSE), so the job cannot wait for the pen safely."
            )
    gate = _Gate(profile, limits)
    for number, line in enumerate(text.splitlines(), start=1):
        gate.check(number, line)
    gate.finish()
