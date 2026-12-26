"""Lays text out into strokes inside a box, with word wrapping and alignment.

Box coordinates: origin at the box's bottom-left, y up, in mm. The first line's cap top sits on
the box's top edge. Alignment and wrapping use the ink (the drawn strokes), not the font's
advance widths, so "left" really starts at the margin and "right" really ends at it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .errors import JobRefused
from .fonts import Font, load_font
from .paths import Stroke, bounds, map_points

MIN_HEIGHT_MM = 2.0
MAX_HEIGHT_MM = 60.0
MAX_CHARACTERS = 2000
MIN_LINE_SPACING, MAX_LINE_SPACING = 0.8, 4.0
ALIGNMENTS = ("left", "center", "right")
SPACE = " "


@dataclass(frozen=True)
class TextStyle:
    font: str = "script"
    height_mm: float = 8.0  # cap height
    line_spacing: float = 1.6  # baseline to baseline, as a multiple of the height
    align: str = "left"


@dataclass
class LayoutResult:
    lines: list = field(default_factory=list)  # one list of strokes per drawn line, in reading order
    strokes: list = field(default_factory=list)
    replaced: list = field(default_factory=list)
    size: tuple = (0.0, 0.0)


def _check_style(text: str, style: TextStyle) -> None:
    if not MIN_HEIGHT_MM <= style.height_mm <= MAX_HEIGHT_MM:
        raise JobRefused(f"Text height must be between {MIN_HEIGHT_MM:g} and {MAX_HEIGHT_MM:g} mm.")
    if len(text) > MAX_CHARACTERS:
        raise JobRefused(f"The text is {len(text)} characters long; the limit is {MAX_CHARACTERS}.")
    if not MIN_LINE_SPACING <= style.line_spacing <= MAX_LINE_SPACING:
        raise JobRefused(f"Line spacing must be between {MIN_LINE_SPACING:g} and {MAX_LINE_SPACING:g}.")
    if style.align not in ALIGNMENTS:
        raise JobRefused(f"Unknown alignment {style.align!r}.")


def _clean(text: str, font: Font) -> tuple[str, list[str]]:
    replaced, out = [], []
    for char in text.replace("\t", SPACE).replace("\r", ""):
        if char == "\n" or font.has(char):
            out.append(char)
            continue
        if char not in replaced:
            replaced.append(char)
        out.append(SPACE)
    return "".join(out), replaced


class _Typesetter:
    """Places glyphs along a baseline at a fixed scale and measures their ink."""

    def __init__(self, font: Font, height_mm: float) -> None:
        self.font = font
        self.scale = height_mm / font.cap_height
        self._extents = {}

    def place(self, line: str) -> list[Stroke]:
        strokes, pen_x = [], 0.0
        for char in line:
            glyph = self.font.glyph(char)
            offset = pen_x - glyph.left * self.scale
            strokes += map_points(glyph.strokes, lambda p, o=offset: (p[0] * self.scale + o, p[1] * self.scale))
            pen_x += (glyph.right - glyph.left) * self.scale
        return strokes

    def ink_width(self, line: str) -> float:
        """Ink width from advances and cached glyph extents, without building strokes."""
        left, right, pen_x = None, None, 0.0
        for char in line:
            glyph = self.font.glyph(char)
            extent = self._extent(char)
            if extent is not None:
                start = pen_x + (extent[0] - glyph.left) * self.scale
                end = pen_x + (extent[1] - glyph.left) * self.scale
                left = start if left is None else min(left, start)
                right = end if right is None else max(right, end)
            pen_x += (glyph.right - glyph.left) * self.scale
        return 0.0 if left is None else right - left

    def _extent(self, char: str):
        if char not in self._extents:
            box = bounds(self.font.glyph(char).strokes)
            self._extents[char] = None if box is None else (box[0], box[2])
        return self._extents[char]


def _wrap(paragraph: str, setter: _Typesetter, box_width: float) -> list[str]:
    lines, current = [], ""
    for word in paragraph.split(SPACE):
        if word and setter.ink_width(word) > box_width:
            raise JobRefused(f'The word "{word}" is wider than the writing area. Use a smaller height.')
        candidate = word if not current else f"{current}{SPACE}{word}"
        if current and setter.ink_width(candidate) > box_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    lines.append(current)
    return lines


def _aligned(strokes: list[Stroke], align: str, box_width: float) -> list[Stroke]:
    x0, _, x1, _ = bounds(strokes)
    shift = {"left": -x0, "center": (box_width - (x1 - x0)) / 2 - x0, "right": box_width - x1}[align]
    return map_points(strokes, lambda p: (p[0] + shift, p[1]))


def layout_text(text: str, style: TextStyle, box_width: float, box_height: float) -> LayoutResult:
    _check_style(text, style)
    font = load_font(style.font)
    cleaned, replaced = _clean(text, font)
    result = LayoutResult(replaced=replaced)
    if not cleaned.strip():
        return result
    setter = _Typesetter(font, style.height_mm)
    rows = [row for paragraph in cleaned.split("\n") for row in _wrap(paragraph, setter, box_width)]
    while rows and not rows[-1].strip():
        rows.pop()
    placed_rows = [setter.place(row) for row in rows]
    # The tallest ink above any baseline (brackets, accents) sets the first baseline, so nothing
    # rises past the top of the writing area.
    ascent = max((bounds(placed)[3] for placed in placed_rows if placed), default=style.height_mm)
    first_baseline = box_height - max(ascent, style.height_mm)
    for index, placed in enumerate(placed_rows):
        if not placed:
            continue
        baseline = first_baseline - index * style.height_mm * style.line_spacing
        line = map_points(_aligned(placed, style.align, box_width), lambda p, b=baseline: (p[0], p[1] + b))
        result.lines.append(line)
        result.strokes += line
    x0, y0, x1, y1 = bounds(result.strokes)
    if y0 < -1e-9 or y1 > box_height + 1e-9:
        raise JobRefused(
            f"The text needs {len(rows)} lines, which do not fit in the {box_height:.0f} mm tall writing area. "
            "Use a smaller height or less text."
        )
    result.size = (x1 - x0, y1 - y0)
    return result
