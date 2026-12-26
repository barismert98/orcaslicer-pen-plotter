"""Pen settings per printer and pen, kept as JSON in the plugin's storage folder.

Keyed by printer preset name, then pen, because each pen in each holder has its own offset and
heights. The pen chosen last is remembered per printer. 0.1.x kept one pen per printer at the top
level of the file; that pen is read as the "Other pen". A damaged or missing file means no stored
settings, never an error in the tab.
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


def _sections(data: dict) -> tuple[dict, dict]:
    """The pens and selected sections, with a 0.1.x file's printers moved under the "Other pen"."""
    pens = data.get(PENS_KEY) if isinstance(data.get(PENS_KEY), dict) else {}
    selected = data.get(SELECTED_KEY) if isinstance(data.get(SELECTED_KEY), dict) else {}
    for printer, stored in data.items():
        if printer not in (PENS_KEY, SELECTED_KEY) and isinstance(stored, dict):
            pens.setdefault(printer, {}).setdefault(OTHER_PEN, stored)
    return pens, selected


def load_pen(storage: str, printer_name: str, pen_id: str) -> PenSettings | None:
    pens, _ = _sections(_read(storage))
    printer = pens.get(printer_name)
    stored = printer.get(pen_id) if isinstance(printer, dict) else None
    if not isinstance(stored, dict):
        return None
    try:
        return PenSettings(**{key: value for key, value in stored.items() if key in PEN_FIELDS})
    except TypeError:
        return None


def save_pen(storage: str, printer_name: str, pen_id: str, pen: PenSettings) -> None:
    pens, selected = _sections(_read(storage))
    printer = pens.get(printer_name) if isinstance(pens.get(printer_name), dict) else {}
    printer[pen_id] = asdict(pen)
    pens[printer_name] = printer
    _write(storage, {PENS_KEY: pens, SELECTED_KEY: selected})


def selected_pen(storage: str, printer_name: str) -> str:
    _, selected = _sections(_read(storage))
    chosen = selected.get(printer_name)
    return chosen if isinstance(chosen, str) else OTHER_PEN


def select_pen(storage: str, printer_name: str, pen_id: str) -> None:
    pens, selected = _sections(_read(storage))
    selected[printer_name] = pen_id
    _write(storage, {PENS_KEY: pens, SELECTED_KEY: selected})
