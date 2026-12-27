"""Pen settings per printer and pen, kept as JSON in the plugin's storage folder.

Keyed by printer preset name, then pen, because each pen in each holder has its own offset and
heights. The pen chosen last is remembered per printer. 0.1.x kept one pen per printer at the top
level of the file; that pen counts as the "Other pen". A damaged or missing file means no stored
settings, never an error in the tab.

A pen saved by 0.2.1 or earlier is not used: its touch height could come from a placeholder
measurement, and correcting its offset doubled the error. The tab asks to set that pen up again.

The rehearsal belongs to the printer preset, not to a pen: the file keeps how far one has come
and with which pause G-code. A preset with another pause needs another rehearsal.
Two machines that share a preset share its entry, because OrcaSlicer reports the preset only.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, fields

from .core.pens import OTHER_PEN
from .core.sheet import PenSettings

PEN_FILE = "pen_settings.json"
PEN_FIELDS = {field.name for field in fields(PenSettings)}
PENS_KEY = "pens"
SELECTED_KEY = "selected"
REHEARSED_KEY = "rehearsed"
# How far a rehearsal has come: its file was written, OrcaSlicer's window named it, the user answered yes.
WRITTEN, OPENED, WAITED = "written", "opened", "waited"
MEASURED_KEY = "measured"  # written since 0.3.0; a pen without it was saved by an older version


def _read(storage: str) -> dict:
    try:
        with open(os.path.join(storage, PEN_FILE), encoding="utf-8") as handle:
            data = json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(storage: str, data: dict) -> None:
    with open(os.path.join(storage, PEN_FILE), "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)


def _section(data: dict, key: str) -> dict:
    return data[key] if isinstance(data.get(key), dict) else {}


def _sections(data: dict) -> tuple[dict, dict]:
    """The pens and selected sections, with a 0.1.x file's printers moved under the "Other pen"."""
    pens, selected = _section(data, PENS_KEY), _section(data, SELECTED_KEY)
    for printer, stored in data.items():
        if printer not in (PENS_KEY, SELECTED_KEY, REHEARSED_KEY) and isinstance(stored, dict):
            pens.setdefault(printer, {}).setdefault(OTHER_PEN, stored)
    return pens, selected


def _stored(storage: str, printer_name: str, pen_id: str) -> dict | None:
    pens, _ = _sections(_read(storage))
    printer = pens.get(printer_name)
    stored = printer.get(pen_id) if isinstance(printer, dict) else None
    return stored if isinstance(stored, dict) else None


def is_from_an_older_version(storage: str, printer_name: str, pen_id: str) -> bool:
    stored = _stored(storage, printer_name, pen_id)
    return stored is not None and MEASURED_KEY not in stored


def load_pen(storage: str, printer_name: str, pen_id: str) -> PenSettings | None:
    stored = _stored(storage, printer_name, pen_id)
    if stored is None or MEASURED_KEY not in stored:
        return None
    known = {key: value for key, value in stored.items() if key in PEN_FIELDS}
    try:
        return PenSettings(**known)
    except TypeError:
        return None


def save_pen(storage: str, printer_name: str, pen_id: str, pen: PenSettings) -> None:
    data = _read(storage)
    pens, selected = _sections(data)
    printer = pens.get(printer_name) if isinstance(pens.get(printer_name), dict) else {}
    printer[pen_id] = asdict(pen)
    pens[printer_name] = printer
    _write(storage, {PENS_KEY: pens, SELECTED_KEY: selected, REHEARSED_KEY: _section(data, REHEARSED_KEY)})


def selected_pen(storage: str, printer_name: str) -> str:
    _, selected = _sections(_read(storage))
    chosen = selected.get(printer_name)
    return chosen if isinstance(chosen, str) else OTHER_PEN


def select_pen(storage: str, printer_name: str, pen_id: str) -> None:
    data = _read(storage)
    pens, selected = _sections(data)
    selected[printer_name] = pen_id
    _write(storage, {PENS_KEY: pens, SELECTED_KEY: selected, REHEARSED_KEY: _section(data, REHEARSED_KEY)})


def rehearsal_state(storage: str, printer_name: str, pause_lines: tuple) -> str | None:
    return _rehearsal_entry(storage, printer_name, pause_lines).get("state")


def rehearsal_job(storage: str, printer_name: str, pause_lines: tuple) -> str | None:
    """The name of the file that was written last, as OrcaSlicer's window would show it."""
    return _rehearsal_entry(storage, printer_name, pause_lines).get("job")


def _rehearsal_entry(storage: str, printer_name: str, pause_lines: tuple) -> dict:
    entry = _section(_section(_read(storage), REHEARSED_KEY), printer_name)
    return entry if entry.get("pause") == list(pause_lines) else {}


def save_rehearsal(storage: str, printer_name: str, pause_lines: tuple, state: str | None, job: str | None = None) -> None:
    data = _read(storage)
    pens, selected = _sections(data)
    rehearsed = _section(data, REHEARSED_KEY)
    rehearsed.pop(printer_name, None)
    if state == WRITTEN:  # every preset uses the same file names: another one's unopened file is overwritten or out of date
        rehearsed = {name: entry for name, entry in rehearsed.items() if not (isinstance(entry, dict) and entry.get("state") == WRITTEN)}
    if state is not None:
        rehearsed[printer_name] = {"pause": list(pause_lines), "state": state, "job": job}
    _write(storage, {PENS_KEY: pens, SELECTED_KEY: selected, REHEARSED_KEY: rehearsed})
