"""The pens the tab offers, grouped by barrel diameter, and where a new pen's settings start.

The printed holder's V-groove is sized for barrels of 7.5 to 13.5 mm, round, hexagonal or
triangular, so every pen here is meant for the same holder. None has been tried in it yet. The list exists so that each pen keeps its own calibration.
Diameters are grip / widest, from JetPens spec tables; see the holder design document.
"""
from __future__ import annotations

from . import holder
from .sheet import PenSettings

OTHER_PEN = "other"
PEN_GROUPS = (
    ("Thin barrels, 7.5 to 9 mm", (
        ("bic_cristal", "BIC Cristal"),
        ("stabilo_88", "Stabilo point 88"),
        ("stabilo_68", "Stabilo Pen 68"),
        ("pigma_micron", "Sakura Pigma Micron"),
        ("staedtler_pigment", "Staedtler pigment liner"),
        ("staedtler_triplus", "Staedtler triplus fineliner"),
    )),
    ("Medium barrels, 9 to 10.5 mm", (
        ("pilot_v5_v7", "Pilot V5 / V7 Hi-Tecpoint"),
        ("uniball_eye", "uni-ball Eye"),
        ("uniball_signo", "uni-ball Signo UM-151"),
        ("faber_ecco", "Faber-Castell Ecco Pigment"),
        ("pilot_g2", "Pilot G2"),
    )),
    ("Thick barrels, 10.5 to 13.5 mm", (
        ("sharpie_fine", "Sharpie Fine Point"),
    )),
    ("Size not published: check that it sits in the groove", (
        ("edding", "Edding fineliner or marker"),
        ("faber_pitt", "Faber-Castell PITT artist pen"),
    )),
    ("Other", (
        (OTHER_PEN, "Other pen"),
    )),
)
PEN_IDS = frozenset(pen_id for _, pens in PEN_GROUPS for pen_id, _ in pens)


def pen_groups_for_tab() -> list[dict]:
    return [{"label": label, "pens": [{"id": pen_id, "name": name} for pen_id, name in pens]}
            for label, pens in PEN_GROUPS]


def holder_defaults() -> PenSettings:
    """Starting settings for a pen in the printed X1C holder; the touch test and offset cross refine them."""
    return PenSettings(offset_x=round(holder.PEN_X, 1), offset_y=round(holder.ESTIMATED_PEN_OFFSET_Y, 1),
                       spring_travel=holder.SPRING_TRAVEL)


def starting_settings(on_the_x1c: bool) -> PenSettings:
    return holder_defaults() if on_the_x1c else PenSettings()
