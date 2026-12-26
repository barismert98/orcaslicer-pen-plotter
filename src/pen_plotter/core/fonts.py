"""Single-line Hershey fonts read from .jhf files, plus Turkish letters built from base glyphs.

A .jhf line is: 5 characters of glyph id, 3 of vertex count (the left/right pair included), then
pairs of characters whose value is ord(c) - ord("R"). The first pair is the glyph's left and
right edge, and " R" lifts the pen. Glyphs follow ASCII from 32 (space) in file order. Hershey's
y points down; it is flipped here so y points up and the baseline of "H" sits at y = 0.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .paths import Stroke

DATA_FOLDER = Path(__file__).with_name("font_data")
FONT_FILES = {"simplex": "futural.jhf", "script": "scripts.jhf"}
FONT_NAMES = tuple(FONT_FILES)
FIRST_CODE = 32
ID_WIDTH, COUNT_WIDTH = 5, 3
HEADER_WIDTH = ID_WIDTH + COUNT_WIDTH
ORIGIN = ord("R")
PEN_UP = " R"

# Diacritic sizes as fractions of the cap height.
MARK_GAP = 0.12
DOT_SIZE = 0.06
DIAERESIS_SPREAD = 0.22
BREVE_WIDTH = 0.36
BREVE_DEPTH = 0.14
BREVE_POINTS = 7
CEDILLA_DEPTH = 0.3
CEDILLA_WIDTH = 0.16


@dataclass(frozen=True)
class Glyph:
    strokes: tuple[Stroke, ...]
    left: float
    right: float


def _parse_line(line: str):
    count = int(line[ID_WIDTH:HEADER_WIDTH])
    body = line[HEADER_WIDTH:HEADER_WIDTH + 2 * count]
    pairs = [body[i:i + 2] for i in range(0, len(body), 2)]
    left, right = (ord(c) - ORIGIN for c in pairs[0])
    polylines, current = [], []
    for pair in pairs[1:]:
        if pair == PEN_UP:
            polylines.append(current)
            current = []
        else:
            current.append((float(ord(pair[0]) - ORIGIN), float(ORIGIN - ord(pair[1]))))
    polylines.append(current)
    return left, right, polylines


def _join_wrapped(lines: list[str]) -> list[str]:
    """Long glyphs may wrap onto the next line; join lines until the vertex count is reached."""
    joined, pending = [], ""
    for raw in lines:
        pending += raw.rstrip("\r\n")
        if not pending.strip():
            pending = ""
            continue
        count = int(pending[ID_WIDTH:HEADER_WIDTH])
        if len(pending) >= HEADER_WIDTH + 2 * count:
            joined.append(pending)
            pending = ""
    return joined


class Font:
    def __init__(self, name: str, raw_glyphs: dict) -> None:
        self.name = name
        ys = [y for line in raw_glyphs["H"][2] for _, y in line]
        self._baseline = min(ys)
        self.cap_height = max(ys) - min(ys)
        self._glyphs = {char: self._make(*raw) for char, raw in raw_glyphs.items()}
        self._glyphs.update(_turkish(self.cap_height, self._glyphs))

    def _make(self, left, right, polylines) -> Glyph:
        strokes = tuple(
            Stroke(tuple((x, y - self._baseline) for x, y in line)) for line in polylines if len(line) >= 2
        )
        return Glyph(strokes, float(left), float(right))

    def glyph(self, char: str) -> Glyph | None:
        return self._glyphs.get(char)

    def has(self, char: str) -> bool:
        return char in self._glyphs


def _top(glyph: Glyph) -> float:
    return max((y for s in glyph.strokes for _, y in s.points), default=0.0)


def _center_x(glyph: Glyph) -> float:
    xs = [x for s in glyph.strokes for x, _ in s.points]
    return (min(xs) + max(xs)) / 2 if xs else (glyph.left + glyph.right) / 2


def _dot(x: float, y: float, size: float) -> Stroke:
    """A dot drawn as a tiny closed square, so the pen leaves a visible mark."""
    h = size / 2
    return Stroke(((x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h), (x - h, y - h)))


def _with(glyph: Glyph, extra: list[Stroke]) -> Glyph:
    return Glyph(glyph.strokes + tuple(extra), glyph.left, glyph.right)


def _diaeresis(base: Glyph, cap: float) -> Glyph:
    x, y = _center_x(base), _top(base) + MARK_GAP * cap
    spread = DIAERESIS_SPREAD * cap / 2
    return _with(base, [_dot(x - spread, y, DOT_SIZE * cap), _dot(x + spread, y, DOT_SIZE * cap)])


def _breve(base: Glyph, cap: float) -> Glyph:
    x, y = _center_x(base), _top(base) + MARK_GAP * cap + BREVE_DEPTH * cap
    half = BREVE_WIDTH * cap / 2
    points = []
    for i in range(BREVE_POINTS):
        t = -1 + 2 * i / (BREVE_POINTS - 1)
        points.append((x + t * half, y - BREVE_DEPTH * cap * (1 - t * t)))
    return _with(base, [Stroke(tuple(points))])


def _cedilla(base: Glyph, cap: float) -> Glyph:
    x = _center_x(base)
    w, d = CEDILLA_WIDTH * cap, CEDILLA_DEPTH * cap
    hook = Stroke(((x, 0.0), (x, -d * 0.35), (x + w * 0.6, -d * 0.55), (x + w * 0.4, -d), (x - w * 0.5, -d)))
    return _with(base, [hook])


def _dotted_capital(base: Glyph, cap: float) -> Glyph:
    return _with(base, [_dot(_center_x(base), _top(base) + MARK_GAP * cap, DOT_SIZE * cap)])


def _dotless(base: Glyph) -> Glyph:
    highest = max(base.strokes, key=lambda s: max(y for _, y in s.points))
    return Glyph(tuple(s for s in base.strokes if s is not highest), base.left, base.right)


def _turkish(cap: float, g: dict) -> dict:
    return {
        "ç": _cedilla(g["c"], cap), "Ç": _cedilla(g["C"], cap),
        "ş": _cedilla(g["s"], cap), "Ş": _cedilla(g["S"], cap),
        "ğ": _breve(g["g"], cap), "Ğ": _breve(g["G"], cap),
        "ö": _diaeresis(g["o"], cap), "Ö": _diaeresis(g["O"], cap),
        "ü": _diaeresis(g["u"], cap), "Ü": _diaeresis(g["U"], cap),
        "ı": _dotless(g["i"]), "İ": _dotted_capital(g["I"], cap),
    }


@lru_cache(maxsize=None)
def load_font(name: str) -> Font:
    if name not in FONT_FILES:
        raise ValueError(f"unknown font {name!r}")
    lines = (DATA_FOLDER / FONT_FILES[name]).read_text(encoding="ascii").splitlines()
    raw = {chr(FIRST_CODE + i): _parse_line(line) for i, line in enumerate(_join_wrapped(lines))}
    return Font(name, raw)
