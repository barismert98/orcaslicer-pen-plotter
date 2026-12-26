"""The tab's requests and replies. No orca import: the plugin class passes a Context in.

Each request is a dict with "cmd"; each reply is a dict with "type" equal to that cmd. A refused
job is a normal reply (ok False, reason), not an error, so the tab can show why.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, replace
from typing import Callable

from . import storage_state
from .core import gcode, package
from .core.errors import JobRefused
from .core.fonts import FONT_NAMES
from .core.machine import DRAW_SPEED_DEFAULT, DRAW_SPEED_MAX, DRAW_SPEED_MIN, MachineProfile, profile_from_preset
from .core.order import order_lines
from .core.pens import OTHER_PEN, PEN_IDS, pen_groups_for_tab, starting_settings
from .core.paths import Stroke, translate
from .core.sheet import (
    DEFAULT_MARGIN, PAPER_KINDS, PAPERS, Paper, PenSettings, Placement, default_placement,
    overhang, paper_from, to_bed,
)
from .core.text import MAX_CHARACTERS, MAX_HEIGHT_MM, MIN_HEIGHT_MM, TextStyle, layout_text

JOB_FILE = "pen_plotter_job.gcode.3mf"
TOUCH_FILE = "pen_touch_calibration.gcode.3mf"
OFFSET_FILE = "pen_offset_calibration.gcode.3mf"
PREVIEW_DECIMALS = 2
UNTESTED_WARNING = (
    "This printer has not been tested with Pen Plotter. The job uses a portable start (heaters off, "
    "home all axes, then a pause). Watch the first run and keep a hand near the power switch."
)
PEN_NUMBER_FIELDS = ("offset_x", "offset_y", "protrusion", "spring_travel", "press_depth", "pen_up_lift")
DEFAULT_TITLE = "text"


@dataclass(frozen=True)
class Context:
    value_of: Callable[[str], str | None]
    keys: Callable[[], list]
    orca_version: str
    storage: str
    open_file: Callable[[str], bool]

    def profile(self) -> MachineProfile:
        return profile_from_preset(self.value_of)

    def pen_id(self, profile: MachineProfile) -> str:
        chosen = storage_state.selected_pen(self.storage, profile.name)
        return chosen if chosen in PEN_IDS else OTHER_PEN

    def pen(self, profile: MachineProfile) -> PenSettings:
        stored = storage_state.load_pen(self.storage, profile.name, self.pen_id(profile))
        return stored if stored is not None else starting_settings(profile.tested)


@dataclass(frozen=True)
class Design:
    text: str
    style: TextStyle
    paper: Paper
    placement: Placement
    draw_speed: float
    outline: bool


def _number(data: dict, key: str, default: float) -> float:
    value = data.get(key)
    return default if value is None or value == "" else float(value)


def _paper(data: dict) -> Paper:
    return paper_from(
        data.get("paper", "a5"), data.get("orientation", "portrait"),
        data.get("custom_w"), data.get("custom_h"), _number(data, "margin", DEFAULT_MARGIN),
    )


def _placement(data: dict, paper: Paper, profile: MachineProfile, pen: PenSettings) -> Placement:
    if data.get("center_x") is None or data.get("center_y") is None:
        return default_placement(paper, profile, pen)
    return Placement((float(data["center_x"]), float(data["center_y"])))


def _design(data: dict, profile: MachineProfile, pen: PenSettings) -> Design:
    paper = _paper(data)
    style = TextStyle(
        font=data.get("font", "script"),
        height_mm=_number(data, "height_mm", TextStyle.height_mm),
        line_spacing=_number(data, "line_spacing", TextStyle.line_spacing),
        align=data.get("align", "left"),
    )
    if style.font not in FONT_NAMES:
        raise JobRefused(f"Unknown font {style.font!r}.")
    return Design(
        text=str(data.get("text", "")), style=style, paper=paper,
        placement=_placement(data, paper, profile, pen),
        draw_speed=_number(data, "draw_speed", DRAW_SPEED_DEFAULT), outline=bool(data.get("outline")),
    )


def _paper_strokes(design: Design):
    """The text in paper coordinates, line by line, and the characters the font lacks."""
    x0, y0, x1, y1 = design.paper.box()
    layout = layout_text(design.text, design.style, x1 - x0, y1 - y0)
    return [translate(line, x0, y0) for line in layout.lines], layout.replaced


def _outline(design: Design) -> list:
    w, h = design.paper.width, design.paper.height
    return to_bed([Stroke(((0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0)))], design.paper, design.placement)


def _flat(strokes) -> list:
    return [[round(v, PREVIEW_DECIMALS) for point in stroke.points for v in point] for stroke in strokes]


def _pen_dict(pen: PenSettings) -> dict:
    return asdict(pen)


def _drawing_job(context: Context, design: Design, profile: MachineProfile, pen: PenSettings, lines) -> gcode.Job:
    bed_lines = [to_bed(line, design.paper, design.placement) for line in lines]
    ordered = order_lines(bed_lines, profile.bed_min)
    outline = _outline(design) if design.outline else None
    title = " ".join(design.text.split())[:40] or DEFAULT_TITLE
    return gcode.build_drawing(ordered, profile, pen, gcode.speeds_for(profile, design.draw_speed), outline, title)


def _write(context: Context, name: str, job: gcode.Job, profile: MachineProfile, pen: PenSettings) -> dict:
    settings = package.project_settings(context.keys(), context.value_of)
    content = package.checked_package(job, profile, pen, settings, context.orca_version)
    path = os.path.join(context.storage, name)
    with open(path, "wb") as handle:
        handle.write(content)
    return {"ok": True, "reason": "", "path": path, "opened": bool(context.open_file(path)),
            "seconds": round(job.seconds), "draw_mm": round(job.draw_mm)}


def _init(context: Context, _data: dict) -> dict:
    profile = context.profile()
    return {
        "printer": profile.name, "tested": profile.tested, "warning": "" if profile.tested else UNTESTED_WARNING,
        "papers": {**{kind: list(size) for kind, size in PAPERS.items()}, "custom": None},
        "fonts": list(FONT_NAMES), "pen": _pen_dict(context.pen(profile)),
        "pens": pen_groups_for_tab(), "selected_pen": context.pen_id(profile),
        "limits": {"draw_speed": [DRAW_SPEED_MIN, DRAW_SPEED_MAX], "height_mm": [MIN_HEIGHT_MM, MAX_HEIGHT_MM],
                   "characters": MAX_CHARACTERS},
        "bed": [list(p) for p in profile.bed], "paper_kinds": list(PAPER_KINDS),
    }


def _preview(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    design = _design(data, profile, context.pen(profile))
    lines, replaced = _paper_strokes(design)
    flat = [stroke for line in lines for stroke in line]
    reply = {
        "ok": True, "reason": "", "strokes": _flat(flat), "replaced": replaced,
        "calibrated": pen.touch_z is not None, "seconds": 0, "draw_mm": 0,
        "bed": [list(p) for p in profile.bed], "excluded": [[list(p) for p in area] for area in profile.excluded],
        "paper_rect_bed": [design.placement.center[0] - design.paper.width / 2,
                           design.placement.center[1] - design.paper.height / 2,
                           design.paper.width, design.paper.height],
        "paper_size": [design.paper.width, design.paper.height],
        "writing_box": list(design.paper.box()),
        "center": list(design.placement.center),
        "overhang": overhang(design.paper, design.placement, profile),
    }
    estimate_pen = pen if pen.touch_z is not None else replace(pen, touch_z=pen.protrusion)
    try:
        job = _drawing_job(context, design, profile, estimate_pen, lines)
        reply["seconds"], reply["draw_mm"] = round(job.seconds), round(job.draw_mm)
        pen.down_z  # refuses an uncalibrated pen, after the estimate is known
    except JobRefused as refused:
        reply["ok"], reply["reason"] = False, refused.reason
    return reply


def _build(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    design = _design(data, profile, context.pen(profile))
    lines, _ = _paper_strokes(design)
    return _write(context, JOB_FILE, _drawing_job(context, design, profile, pen, lines), profile, pen)


def _calibrate_touch(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    paper = _paper(data)
    at = _placement(data, paper, profile, pen).center
    job = gcode.build_touch_calibration(profile, pen, at, gcode.speeds_for(profile, data.get("draw_speed") or DRAW_SPEED_DEFAULT))
    return _write(context, TOUCH_FILE, job, profile, pen)


def _calibrate_offset(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    paper = _paper(data)
    placement = _placement(data, paper, profile, pen)
    speeds = gcode.speeds_for(profile, data.get("draw_speed") or DRAW_SPEED_DEFAULT)
    return _write(context, OFFSET_FILE, gcode.build_offset_calibration(profile, pen, paper, placement, speeds), profile, pen)


def _save(context: Context, profile: MachineProfile, pen: PenSettings) -> dict:
    pen.validate()
    storage_state.save_pen(context.storage, profile.name, context.pen_id(profile), pen)
    return {"ok": True, "reason": "", "pen": _pen_dict(pen)}


def _touch_set(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    return _save(context, profile, replace(pen, touch_z=gcode.touch_z_from_line(pen, int(data["line"]))))


def _offset_adjust(context: Context, data: dict) -> dict:
    """dx, dy: where the drawn cross sits relative to the paper's real center (+x right, +y away)."""
    profile = context.profile()
    pen = context.pen(profile)
    moved = replace(pen, offset_x=pen.offset_x - float(data.get("dx", 0)), offset_y=pen.offset_y - float(data.get("dy", 0)))
    return _save(context, profile, moved)


def _pen_save(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    changes = {key: float(data[key]) for key in PEN_NUMBER_FIELDS if data.get(key) not in (None, "")}
    updated = replace(pen, **changes)
    if updated.protrusion != pen.protrusion:
        updated = replace(updated, touch_z=None)  # a new ruler reading needs a new touch test
    return _save(context, profile, updated)


def _pen_select(context: Context, data: dict) -> dict:
    pen_id = data.get("pen")
    if pen_id not in PEN_IDS:
        raise JobRefused(f"Unknown pen {pen_id!r}; pick one from the list or Other pen.")
    profile = context.profile()
    storage_state.select_pen(context.storage, profile.name, pen_id)
    return {"ok": True, "reason": "", "pen": _pen_dict(context.pen(profile)), "selected_pen": pen_id}


HANDLERS = {
    "init": _init, "preview": _preview, "build": _build,
    "calibrate_touch": _calibrate_touch, "calibrate_offset": _calibrate_offset,
    "touch_set": _touch_set, "offset_adjust": _offset_adjust, "pen_save": _pen_save, "pen_select": _pen_select,
}
EXPECTED_ERRORS = (ValueError, TypeError, KeyError, OSError)


def handle(context: Context, data: dict) -> dict:
    command = data.get("cmd") if isinstance(data, dict) else None
    try:
        if command not in HANDLERS:
            raise JobRefused(f"Unknown request {command!r}.")
        reply = HANDLERS[command](context, data)
    except JobRefused as refused:
        reply = {"ok": False, "reason": refused.reason}
    except EXPECTED_ERRORS as error:
        reply = {"ok": False, "reason": f"The request could not be read: {error}"}
    reply.setdefault("ok", True)
    reply["type"] = command
    return reply
