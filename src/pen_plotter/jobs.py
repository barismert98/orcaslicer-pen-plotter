"""The tab's requests and replies. No orca import: the plugin class passes a Context in.

Each request is a dict with "cmd"; each reply is a dict with "type" equal to that cmd. A refused
job is a normal reply (ok False, reason), not an error, so the tab can show why.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, replace
from typing import Callable

from . import storage_state
from .core import gcode, holder, package
from .core.errors import JobRefused
from .core.fonts import FONT_NAMES
from .core.machine import DRAW_SPEED_DEFAULT, DRAW_SPEED_MAX, DRAW_SPEED_MIN, MachineProfile, profile_from_preset
from .core.order import order_lines
from .core.pens import OTHER_PEN, PEN_IDS, pen_groups_for_tab, starting_settings
from .core.paths import translate
from .core.sheet import (
    DEFAULT_MARGIN, PAPER_KINDS, PAPERS, Paper, PenSettings, Placement, check_paper,
    default_placement, fitting_point, overhang, paper_from, to_bed,
)
from .core.text import MAX_CHARACTERS, MAX_HEIGHT_MM, MIN_HEIGHT_MM, TextStyle, layout_text

JOB_NAME = "pen_plotter_job"
REHEARSAL_NAME = "pen_rehearsal"
TOUCH_NAME = "pen_touch_calibration"
OFFSET_NAME = "pen_offset_calibration"
SECOND_NAME = "_2"  # while a job is open, the next one of its kind gets the other name
JOB_NAMES = {name + tail for name in (JOB_NAME, REHEARSAL_NAME, TOUCH_NAME, OFFSET_NAME) for tail in ("", SECOND_NAME)}
JOB_ENDING = ".gcode.3mf"
JOB_TITLE_ENDING = ".gcode"  # what OrcaSlicer's window title keeps of it
UNSAVED_MARK = "*"
PREVIEW_DECIMALS = 2
HOLDER_FILE = "pen_holder_x1c.3mf"
# What has and has not run on a real printer. Change these only with a dated record in CURRENT_STATE.md.
X1C_NOTICE = (
    "Experimental: nobody has drawn with this yet. On a real X1 Carbon, only the start moves (lower the bed, "
    "home) have been run. The pause, the pen holder and every move with a pen are untried. Watch every run, "
    "ready to switch the printer off."
)
UNTRIED_NOTICE = (
    "Experimental, and not tried on this printer at all. The job uses a general start: heaters off, home all axes, "
    "pause. It is also not known whether OrcaSlicer can send this kind of file to it. Watch every run, ready to "
    "switch the printer off."
)
ACCEPT_FIRST = "Pen Plotter has not been tried on this printer. Tick the box under the printer's name to go on."
PRINTER_CHANGED = "The printer selected in OrcaSlicer has changed. Check the paper and the pen, then press the button again."
PLATE_OCCUPIED = (
    "There is a model on the plate. A pen job closes that project, and OrcaSlicer may not offer to save it: save it first "
    "if you want to keep it. If OrcaSlicer then asks how to open the file, choose Open as project, then OK. Import geometry "
    "only does not open a pen job."
)
NOT_OPENED = (
    "Open the rehearsal first and watch it at the printer. The tab has not seen one open in OrcaSlicer, so there is nothing "
    "to answer yet."
)
REHEARSE_FIRST = "First run the rehearsal with nothing fitted, to see whether this printer waits at the pause: Pen setup, step 4."
NO_FITTING = (
    "Then do not fit a pen in this printer. The tab makes no other pen job for it until a rehearsal has stopped, said "
    "that it is paused and waited for you."
)
CLEARED = "This touch test gave no usable height, and the saved touch height is cleared. "
NO_LINE = "none"  # what the tab sends for "No line marked, or test stopped"
TOUCH_FAILURES = {
    NO_LINE: CLEARED + (
        "Do not lower the pen until it writes. Take the holder off and check that the pen writes by hand, that the holder "
        "sat firmly at your tape mark and that the paper was in the right place. Measure again, save, and draw the touch "
        "test again."
    ),
    "1": CLEARED + (
        "Line 1 marked above the height you measured, and the tab cannot know why. Take the holder off, check that it sat at "
        "your tape mark and the pen had not slipped, and measure again. If the number is the same, add 1 mm to it: the next "
        "test then starts higher. Save, and draw the touch test again."
    ),
}
BOTH_DISTANCES = "Type both distances from the fold to the cross. Type 0 where it is on the fold."
HOLDER_X1C_ONLY = "This pen holder is shaped for the X1 Carbon's front cover. For {printer} you need a holder of your own."
PEN_NUMBER_FIELDS = ("offset_x", "offset_y", "protrusion", "spring_travel", "press_depth", "pen_up_lift")
DEFAULT_TITLE = "text"


@dataclass(frozen=True)
class Context:
    value_of: Callable[[str], str | None]
    keys: Callable[[], list]
    orca_version: str
    storage: str
    open_file: Callable[[str], bool]
    plate_objects: Callable[[], int | None]
    window_title: Callable[[], str | None]

    def profile(self) -> MachineProfile:
        return profile_from_preset(self.value_of)

    def pen_id(self, profile: MachineProfile) -> str:
        chosen = storage_state.selected_pen(self.storage, profile.name)
        return chosen if chosen in PEN_IDS else OTHER_PEN

    def pen(self, profile: MachineProfile) -> PenSettings:
        stored = storage_state.load_pen(self.storage, profile.name, self.pen_id(profile))
        return stored if stored is not None else starting_settings(profile.start_tried)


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


def _flat(strokes) -> list:
    return [[round(v, PREVIEW_DECIMALS) for point in stroke.points for v in point] for stroke in strokes]


def _pen_dict(pen: PenSettings) -> dict:
    return asdict(pen)


def _old_settings(context: Context, profile: MachineProfile) -> bool:
    return storage_state.is_from_an_older_version(context.storage, profile.name, context.pen_id(profile))


def _drawing_job(context: Context, design: Design, profile: MachineProfile, pen: PenSettings, lines) -> gcode.Job:
    bed_lines = [to_bed(line, design.paper, design.placement) for line in lines]
    ordered = order_lines(bed_lines, profile.bed_min)
    title = " ".join(design.text.split())[:40] or DEFAULT_TITLE
    speeds = gcode.speeds_for(profile, design.draw_speed)
    return gcode.build_drawing(ordered, design.paper, design.placement, profile, pen, speeds, title, design.outline)


def _refuse_other_printer(context: Context, data: dict) -> None:
    """The user can select another printer while the tab still shows the settings of the first one."""
    shown = data.get("printer")
    if shown is not None and shown != context.profile().name:
        raise JobRefused(PRINTER_CHANGED)


def _job_profile(context: Context, data: dict) -> MachineProfile:
    profile = context.profile()
    if not profile.start_tried and data.get("accept_untried") is not True:
        raise JobRefused(ACCEPT_FIRST)
    return profile


def _rehearsal(context: Context, profile: MachineProfile) -> dict:
    """Whether there is a rehearsal to answer for, and whether the answer was yes.

    Writing the file and handing it over do not count as opened: only OrcaSlicer's window naming it does. "Unseen"
    means that the window cannot be read, so the tab has to leave that to the user and say so. Whether an opened
    rehearsal was printed cannot be seen anywhere."""
    at = (context.storage, profile.name, profile.pause_lines)
    state = storage_state.rehearsal_state(*at)
    title = context.window_title() if state == storage_state.WRITTEN else None
    if title is not None and _is_open(title, str(storage_state.rehearsal_job(*at))):
        state = storage_state.OPENED
        storage_state.save_rehearsal(*at, state)
    return {
        "rehearsal_opened": state == storage_state.OPENED, "rehearsed": state == storage_state.WAITED,
        "rehearsal_unseen": state == storage_state.WRITTEN and title is None,
    }


def _is_rehearsed(context: Context, profile: MachineProfile) -> bool:
    return _rehearsal(context, profile)["rehearsed"]


def _ready_for_the_pen(context: Context, data: dict) -> tuple:
    """The printer and the pen, for every job with a pen: measured, and this printer was seen to wait at this pause."""
    profile = _job_profile(context, data)
    pen = context.pen(profile)
    pen.require_measured()
    if not _is_rehearsed(context, profile):
        raise JobRefused(REHEARSE_FIRST)
    return profile, pen


def _is_open(title: str | None, name: str) -> bool:
    return (title or "").lstrip(UNSAVED_MARK).startswith(name + JOB_TITLE_ENDING)


def _write(context: Context, data: dict, name: str, job: gcode.Job, profile: MachineProfile, pen: PenSettings) -> dict:
    settings = package.project_settings(context.keys(), context.value_of)
    content = package.checked_package(job, profile, pen, settings, context.orca_version)
    if context.plate_objects() and data.get("replace_plate") is not True:
        return {"ok": False, "ask_replace": True, "reason": PLATE_OCCUPIED}
    if _is_open(context.window_title(), name):
        name += SECOND_NAME  # or the title would name the new job before it has loaded
    path = os.path.join(context.storage, name + JOB_ENDING)
    with open(path, "wb") as handle:
        handle.write(content)
    return {"ok": True, "reason": "", "path": path, "job": name, "opened": bool(context.open_file(path)),
            "seconds": round(job.seconds), "draw_mm": round(job.draw_mm)}


def _job_state(context: Context, data: dict) -> dict:
    """Whether OrcaSlicer has the job open: True, False, or None when its window cannot be read."""
    name = data.get("job")
    if name not in JOB_NAMES:
        raise JobRefused(f"Unknown job {name!r}.")
    title = context.window_title()
    reply = {"job": name, "loaded": None if title is None else _is_open(title, name)}
    profile = context.profile()
    if name.startswith(REHEARSAL_NAME) and data.get("printer") in (None, profile.name):
        reply.update(_rehearsal(context, profile))
    return reply


def _init(context: Context, _data: dict) -> dict:
    profile = context.profile()
    return {
        "printer": profile.name, "start_tried": profile.start_tried,
        "notice": X1C_NOTICE if profile.start_tried else UNTRIED_NOTICE,
        "papers": {**{kind: list(size) for kind, size in PAPERS.items()}, "custom": None},
        "fonts": list(FONT_NAMES), "pen": _pen_dict(context.pen(profile)),
        "pens": pen_groups_for_tab(), "selected_pen": context.pen_id(profile), "old_settings": _old_settings(context, profile),
        **_rehearsal(context, profile),
        "limits": {"draw_speed": [DRAW_SPEED_MIN, DRAW_SPEED_MAX], "height_mm": [MIN_HEIGHT_MM, MAX_HEIGHT_MM],
                   "characters": MAX_CHARACTERS},
        "bed": [list(p) for p in profile.bed], "paper_kinds": list(PAPER_KINDS),
    }


def _preview(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    design = _design(data, profile, pen)
    lines, replaced = _paper_strokes(design)
    flat = [stroke for line in lines for stroke in line]
    reply = {
        "ok": True, "reason": "", "printer": profile.name, "strokes": _flat(flat), "replaced": replaced,
        "calibrated": pen.touch_z is not None, "seconds": 0, "draw_mm": 0,
        "bed": [list(p) for p in profile.bed], "excluded": [[list(p) for p in area] for area in profile.excluded],
        "paper_rect_bed": [design.placement.center[0] - design.paper.width / 2,
                           design.placement.center[1] - design.paper.height / 2,
                           design.paper.width, design.paper.height],
        "paper_size": [design.paper.width, design.paper.height],
        "writing_box": list(design.paper.box()),
        "center": list(design.placement.center),
        "fits": True, "pen_offset": [pen.offset_x, pen.offset_y],
        "overhang": overhang(design.paper, design.placement, profile), "pen_at_pause": None,
    }
    estimate_pen = pen if pen.touch_z is not None else replace(pen, touch_z=pen.protrusion)
    try:
        check_paper(design.paper, design.placement, profile)
        reply["pen_at_pause"] = list(fitting_point(design.paper, design.placement, profile, pen))
        job = _drawing_job(context, design, profile, estimate_pen, lines)
        reply["seconds"], reply["draw_mm"] = round(job.seconds), round(job.draw_mm)
    except JobRefused as refused:
        return {**reply, "ok": False, "fits": False, "reason": refused.reason}
    try:
        pen.down_z  # refuses an uncalibrated pen, after the estimate is known
    except JobRefused as refused:
        reply["ok"], reply["reason"] = False, refused.reason
    if reply["ok"] and not _is_rehearsed(context, profile):
        reply["ok"], reply["reason"] = False, REHEARSE_FIRST
    return reply


def _build(context: Context, data: dict) -> dict:
    profile, pen = _ready_for_the_pen(context, data)
    design = _design(data, profile, pen)
    lines, _ = _paper_strokes(design)
    return _write(context, data, JOB_NAME, _drawing_job(context, design, profile, pen, lines), profile, pen)


def _holder(context: Context, _data: dict) -> dict:
    profile = context.profile()
    if not profile.start_tried:
        raise JobRefused(HOLDER_X1C_ONLY.format(printer=profile.name))
    occupied = bool(context.plate_objects())
    path = os.path.join(context.storage, HOLDER_FILE)
    holder.write_3mf(path, orca_version=context.orca_version)
    return {"ok": True, "reason": "", "path": path, "opened": bool(context.open_file(path)), "occupied": occupied}


def _touch_job(data: dict, profile: MachineProfile, pen: PenSettings, rehearsal: bool = False) -> gcode.Job:
    paper = _paper(data)
    speeds = gcode.speeds_for(profile, data.get("draw_speed") or DRAW_SPEED_DEFAULT)
    return gcode.build_touch_calibration(paper, _placement(data, paper, profile, pen), profile, pen, speeds, rehearsal)


def _rehearse(context: Context, data: dict) -> dict:
    """The touch test's own moves under another name, for a run with nothing fitted. Opening it withdraws the
    last answer, so the tab shows the steps of an empty run until this one has been watched."""
    profile = _job_profile(context, data)
    pen = context.pen(profile)
    reply = _write(context, data, REHEARSAL_NAME, _touch_job(data, profile, pen, rehearsal=True), profile, pen)
    if reply["ok"]:
        storage_state.save_rehearsal(context.storage, profile.name, profile.pause_lines, storage_state.WRITTEN, reply["job"])
    return {**reply, **_rehearsal(context, profile)}


def _rehearsed(context: Context, data: dict) -> dict:
    """The user's answer: whether the printer stopped, said so and waited. It needs a rehearsal that
    has opened, or one whose opening cannot be seen, and a no uses it up. A yes can be taken back later."""
    profile = context.profile()
    if not any(_rehearsal(context, profile).values()):
        raise JobRefused(NOT_OPENED)
    waited = data.get("waited") is True
    storage_state.save_rehearsal(context.storage, profile.name, profile.pause_lines, storage_state.WAITED if waited else None)
    return {"ok": True, "reason": "" if waited else NO_FITTING, **_rehearsal(context, profile)}


def _calibrate_touch(context: Context, data: dict) -> dict:
    profile, pen = _ready_for_the_pen(context, data)
    return _write(context, data, TOUCH_NAME, _touch_job(data, profile, pen), profile, pen)


def _calibrate_offset(context: Context, data: dict) -> dict:
    profile, pen = _ready_for_the_pen(context, data)
    paper = _paper(data)
    speeds = gcode.speeds_for(profile, data.get("draw_speed") or DRAW_SPEED_DEFAULT)
    job = gcode.build_offset_calibration(paper, _placement(data, paper, profile, pen), profile, pen, speeds)
    return _write(context, data, OFFSET_NAME, job, profile, pen)


def _save(context: Context, profile: MachineProfile, pen: PenSettings) -> dict:
    pen.validate()
    storage_state.save_pen(context.storage, profile.name, context.pen_id(profile), pen)
    return {"ok": True, "reason": "", "pen": _pen_dict(pen)}


def _touch_set(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    pen.require_measured()
    failure = TOUCH_FAILURES.get(str(data["line"]))
    if failure:  # what was saved before belongs to a setup that has just failed
        return {**_save(context, profile, replace(pen, touch_z=None)), "failure": failure}
    return _save(context, profile, replace(pen, touch_z=gcode.touch_z_from_line(pen, int(data["line"]))))


def _offset_adjust(context: Context, data: dict) -> dict:
    """dx, dy: where the drawn cross sits relative to the paper's real center (+x right, +y away).
    A cross too far right means the pen sits further right of the nozzle than the settings said."""
    if data.get("dx") in (None, "") or data.get("dy") in (None, ""):
        raise JobRefused(BOTH_DISTANCES)
    profile = context.profile()
    pen = context.pen(profile)
    moved = replace(pen, offset_x=pen.offset_x + float(data["dx"]), offset_y=pen.offset_y + float(data["dy"]), offset_checked=True)
    return _save(context, profile, moved)


def _pen_save(context: Context, data: dict) -> dict:
    profile = context.profile()
    pen = context.pen(profile)
    changes = {key: float(data[key]) for key in PEN_NUMBER_FIELDS if data.get(key) not in (None, "")}
    other_numbers = any(value != getattr(pen, key) for key, value in changes.items() if key != "protrusion")
    measured_again = data.get("measured_again") is True or not other_numbers
    updated = replace(pen, **changes, measured=pen.measured or "protrusion" in changes)
    if measured_again or updated.protrusion != pen.protrusion:
        updated = replace(updated, touch_z=None)  # a new ruler reading needs a new touch test, even when it reads the same
    if (updated.offset_x, updated.offset_y) != (pen.offset_x, pen.offset_y):
        updated = replace(updated, offset_checked=False)
    return _save(context, profile, updated)


def _pen_select(context: Context, data: dict) -> dict:
    pen_id = data.get("pen")
    if pen_id not in PEN_IDS:
        raise JobRefused(f"Unknown pen {pen_id!r}; pick one from the list or Other pen.")
    profile = context.profile()
    storage_state.select_pen(context.storage, profile.name, pen_id)
    return {"ok": True, "reason": "", "pen": _pen_dict(context.pen(profile)), "selected_pen": pen_id,
            "old_settings": _old_settings(context, profile)}


HANDLERS = {
    "init": _init, "preview": _preview, "build": _build,
    "rehearse": _rehearse, "rehearsed": _rehearsed,
    "calibrate_touch": _calibrate_touch, "calibrate_offset": _calibrate_offset, "job_state": _job_state, "holder": _holder,
    "touch_set": _touch_set, "offset_adjust": _offset_adjust, "pen_save": _pen_save, "pen_select": _pen_select,
}
FOLLOWS_PRINTER = {"init", "preview", "holder", "job_state"}  # these answer for whichever printer is selected now
EXPECTED_ERRORS = (ValueError, TypeError, KeyError)


def handle(context: Context, data: dict) -> dict:
    command = data.get("cmd") if isinstance(data, dict) else None
    try:
        if command not in HANDLERS:
            raise JobRefused(f"Unknown request {command!r}.")
        if command not in FOLLOWS_PRINTER:
            _refuse_other_printer(context, data)
        reply = HANDLERS[command](context, data)
    except JobRefused as refused:
        reply = {"ok": False, "reason": refused.reason}
    except OSError as error:
        reply = {"ok": False, "reason": f"A file could not be read or written: {error}"}
    except EXPECTED_ERRORS as error:
        reply = {"ok": False, "reason": f"The request could not be read: {error}"}
    reply.setdefault("ok", True)
    reply["type"] = command
    return reply
