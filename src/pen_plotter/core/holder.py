"""A clip-on pen holder for the Bambu Lab X1 Carbon toolhead, written as a plain 3MF.

The holder clips around the toolhead's magnetic front cover. The cover's sizes come from a
community model of it (Printables 768880, public domain), measured by section, because Bambu
publishes no toolhead drawing (see docs/superpowers/specs/2026-12-02-pen-holder-design.md).

Geometry is built in toolhead coordinates: x to the right as the user faces the printer, y toward
the back with the cover's front face at y = 0, z up with the band's lower edge at z = 0. Every part
is a polygon in the xy plane extruded along z. For printing, the holder is turned face down
(print x = x, print y = -z, print z = y - front), so every part's profile stands on the bed and no
supports are needed. OrcaSlicer unions the overlapping parts of the one object.
"""
from __future__ import annotations

import math
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

# Front cover, measured from the community model.
COVER_HALF_WIDTH = 29.0  # outer width 58.0 mm
COVER_FACE_HALF_WIDTH = 23.45  # the flat front face is 46.9 mm wide
COVER_BEVEL_DEPTH = 5.5  # the face corners reach full width this far back
BAND_ABOVE_COVER_BOTTOM = 13.0  # the band's lower edge, above the cover's lowest point

# Band that grips the cover.
GRIP_INTERFERENCE = 0.15  # per side, so the arms press on the side walls
BEVEL_CLEARANCE = 0.3
FRONT_THICKNESS = 2.4
ARM_THICKNESS = 2.4
ARM_DEPTH = 22.0  # how far back the arms reach; the cover's side walls reach 29.7 mm
ARM_TIP_FLARE = 0.8  # the tips open by this much so the band slides on
ARM_TIP_FLARE_LENGTH = 1.5
BAND_HEIGHT = 14.0

# Flexure: two thin parallel beams between the band and the pen bed.
# About 2.6 N per mm of pen travel in PLA; at the holder's 1.5 mm spring travel the beams stay
# near 33 MPa, below PLA's yield.
STANDARD_LINE_WIDTH = 0.42  # X1C 0.4 nozzle; the classic wall generator drops walls under two lines
BEAM_LENGTH = 22.0
BEAM_THICKNESS = 1.0  # along the pen axis, so the pen bed moves up and down
BEAM_DEPTH = 4.0
BEAM_INSET = 1.0  # from the band's lower and upper edges
JOIN_OVERLAP = 0.5  # parts overlap a little so the slicer joins them into one solid

# Pen bed: a 90-degree V-groove along the pen.
GROOVE_DEPTH = 7.0
GROOVE_FLOOR = 2.0
GROOVE_WALL = 2.5
PEN_BED_BELOW_BAND = 10.0
PEN_BED_ABOVE_BAND = 6.0
TIE_GROOVE_WIDTH = 4.0  # along the pen; takes a cable tie or a rubber band
TIE_GROOVE_DEPTH = 1.0
TIE_GROOVE_CENTERS = (-4.0, 16.0)  # along the pen, from the band's lower edge

# What the tab starts a new pen with on the X1C. The flexure allows about this much travel safely.
SPRING_TRAVEL = 1.5
# Not published anywhere: the nozzle's distance behind the cover's front face. The offset cross
# corrects the resulting pen offset; this guess only has to land the touch test on the paper.
ESTIMATED_NOZZLE_BEHIND_FACE = 20.0
TYPICAL_BARREL = 10.0

FRONT_Y = -FRONT_THICKNESS
ARM_OUTER_X = COVER_HALF_WIDTH - GRIP_INTERFERENCE + ARM_THICKNESS
PEN_BED_X0 = ARM_OUTER_X + BEAM_LENGTH
PEN_BED_WIDTH = 2 * GROOVE_DEPTH + 2 * GROOVE_WALL
PEN_X = PEN_BED_X0 + PEN_BED_WIDTH / 2
GROOVE_VERTEX_Y = FRONT_Y + GROOVE_FLOOR

BED_CENTER = (128.0, 128.0)
PLA_DENSITY = 1.24  # g/cm3

APPLICATION = "BambuStudio-02.08.01.55"
DEFAULT_ORCA_VERSION = "2.5.0"
OBJECT_NAME = "Pen holder X1C"
MESH_FILE = "3D/Objects/object_1.model"
EXTRUDER = 1


@dataclass
class Mesh:
    vertices: list = field(default_factory=list)
    triangles: list = field(default_factory=list)

    def volume(self) -> float:
        total = 0.0
        for a, b, c in self.triangles:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.vertices[a], self.vertices[b], self.vertices[c]
            total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        return total / 6

    def mapped(self, transform) -> "Mesh":
        return Mesh([transform(p) for p in self.vertices], list(self.triangles))


def _signed_area(polygon) -> float:
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1])) / 2


def _inside_triangle(p, a, b, c) -> bool:
    def side(u, v, w):
        return (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
    return side(a, b, p) >= 0 and side(b, c, p) >= 0 and side(c, a, p) >= 0


def _triangulate(polygon) -> list:
    """Ear clipping for a simple counter-clockwise polygon; returns index triples."""
    remaining = list(range(len(polygon)))
    triangles = []
    while len(remaining) > 3:
        for i in range(len(remaining)):
            a, b, c = remaining[i - 1], remaining[i], remaining[(i + 1) % len(remaining)]
            pa, pb, pc = polygon[a], polygon[b], polygon[c]
            convex = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) > 1e-12
            others = (polygon[k] for k in remaining if k not in (a, b, c))
            if convex and not any(_inside_triangle(p, pa, pb, pc) for p in others):
                triangles.append((a, b, c))
                remaining.pop(i)
                break
        else:
            raise ValueError("polygon is not simple")
    triangles.append(tuple(remaining))
    return triangles


def extrude(polygon, z0: float, z1: float) -> Mesh:
    """A closed prism with outward-facing triangles."""
    polygon = [tuple(map(float, p)) for p in polygon]
    if _signed_area(polygon) < 0:
        polygon.reverse()
    count = len(polygon)
    vertices = [(x, y, z0) for x, y in polygon] + [(x, y, z1) for x, y in polygon]
    triangles = []
    for a, b, c in _triangulate(polygon):
        triangles.append((a + count, b + count, c + count))
        triangles.append((c, b, a))
    for i in range(count):
        j = (i + 1) % count
        triangles.append((i, j, j + count))
        triangles.append((i, j + count, i + count))
    return Mesh(vertices, triangles)


def contact_depth(diameter: float) -> float:
    """Height above the groove's vertex where a round barrel touches the 90-degree faces."""
    return diameter / (2 * math.sqrt(2))


def barrel_top(diameter: float) -> float:
    """Height above the groove's vertex of a round barrel's far side."""
    return diameter / 2 * (1 + math.sqrt(2))


PEN_AXIS_Y = GROOVE_VERTEX_Y + TYPICAL_BARREL / math.sqrt(2)
# Printer Y grows toward the back, like toolhead y, so a pen in front of the nozzle is negative.
ESTIMATED_PEN_OFFSET_Y = PEN_AXIS_Y - ESTIMATED_NOZZLE_BEHIND_FACE


def _band_profile() -> list:
    grip = COVER_HALF_WIDTH - GRIP_INTERFERENCE
    face = COVER_FACE_HALF_WIDTH + BEVEL_CLEARANCE
    bevel = COVER_BEVEL_DEPTH + BEVEL_CLEARANCE
    right = [(ARM_OUTER_X, FRONT_Y), (ARM_OUTER_X, ARM_DEPTH), (grip + ARM_TIP_FLARE, ARM_DEPTH),
             (grip, ARM_DEPTH - ARM_TIP_FLARE_LENGTH), (grip, bevel), (face, 0.0)]
    left = [(-x, y) for x, y in reversed(right)]
    return right + left


def _pen_bed_profile(recess: float) -> list:
    x0, x1 = PEN_BED_X0 + recess, PEN_BED_X0 + PEN_BED_WIDTH - recess
    top = GROOVE_VERTEX_Y + GROOVE_DEPTH
    return [(x0, FRONT_Y + recess), (x1, FRONT_Y + recess), (x1, top), (PEN_X + GROOVE_DEPTH, top),
            (PEN_X, GROOVE_VERTEX_Y), (PEN_X - GROOVE_DEPTH, top), (x0, top)]


def _pen_bed_sections() -> list:
    """Full-width stretches of the pen bed with shallower stretches between them for the ties."""
    start, end = -PEN_BED_BELOW_BAND, BAND_HEIGHT + PEN_BED_ABOVE_BAND
    edges = [start]
    for center in TIE_GROOVE_CENTERS:
        edges += [center - TIE_GROOVE_WIDTH / 2, center + TIE_GROOVE_WIDTH / 2]
    edges.append(end)
    return [(edges[i], edges[i + 1], TIE_GROOVE_DEPTH if i % 2 else 0.0) for i in range(len(edges) - 1)]


def _beam(z_low: float) -> Mesh:
    x0, x1 = ARM_OUTER_X - JOIN_OVERLAP, PEN_BED_X0 + JOIN_OVERLAP
    return extrude([(x0, FRONT_Y), (x1, FRONT_Y), (x1, FRONT_Y + BEAM_DEPTH), (x0, FRONT_Y + BEAM_DEPTH)],
                   z_low, z_low + BEAM_THICKNESS)


def holder_parts() -> list[tuple[str, Mesh]]:
    """Named parts in toolhead coordinates."""
    parts = [("band", extrude(_band_profile(), 0.0, BAND_HEIGHT)),
             ("lower beam", _beam(BEAM_INSET)),
             ("upper beam", _beam(BAND_HEIGHT - BEAM_INSET - BEAM_THICKNESS))]
    for number, (z0, z1, recess) in enumerate(_pen_bed_sections(), start=1):
        parts.append((f"pen bed {number}", extrude(_pen_bed_profile(recess), z0, z1)))
    return parts


def _face_down(point):
    x, y, z = point
    return (x, -z, y - FRONT_Y)


def print_layout() -> list[tuple[str, Mesh]]:
    """The parts turned face down and centered on the plate."""
    turned = [(name, mesh.mapped(_face_down)) for name, mesh in holder_parts()]
    points = [p for _, mesh in turned for p in mesh.vertices]
    shift_x = BED_CENTER[0] - (min(p[0] for p in points) + max(p[0] for p in points)) / 2
    shift_y = BED_CENTER[1] - (min(p[1] for p in points) + max(p[1] for p in points)) / 2
    return [(name, mesh.mapped(lambda p: (p[0] + shift_x, p[1] + shift_y, p[2]))) for name, mesh in turned]


def solid_volume_cm3() -> float:
    """Volume of the parts added up; overlaps are counted twice, so this is a slight overestimate."""
    return sum(mesh.volume() for _, mesh in holder_parts()) / 1000


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def _uuid(kind: int, number: int) -> str:
    return f"{kind:04x}{number:04x}-7a1e-4c55-8f0b-3c2d9e5a6b10"


def write_3mf(path, parts=None, orca_version: str = DEFAULT_ORCA_VERSION) -> Path:
    """One object with one part per mesh, at its plate coordinates, the way OrcaSlicer saves projects."""
    parts = print_layout() if parts is None else parts
    path = Path(path)
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n')
    identity = "1 0 0 0 1 0 0 0 1 0 0 0"
    relationship = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
    relationships = "http://schemas.openxmlformats.org/package/2006/relationships"
    object_id = len(parts) + 1
    meshes, components, settings = [], [], []
    for number, (name, mesh) in enumerate(parts, start=1):
        vertices = "".join(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in mesh.vertices)
        triangles = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in mesh.triangles)
        meshes.append(f'<object id="{number}" p:UUID="{_uuid(1, number)}" type="model"><mesh>'
                      f'<vertices>{vertices}</vertices><triangles>{triangles}</triangles></mesh></object>')
        components.append(f'<component p:path="/{MESH_FILE}" objectid="{number}" p:UUID="{_uuid(2, number)}" '
                          f'transform="{identity}"/>')
        settings.append(f'<part id="{number}" subtype="normal_part"><metadata key="name" value="{_escape(name)}"/>'
                        f'<metadata key="extruder" value="{EXTRUDER}"/>'
                        '<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/></part>')
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.'
        'openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/'
        'vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/'
        'vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>',
        "_rels/.rels": f'<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="{relationships}">'
        f'<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="{relationship}"/></Relationships>',
        "3D/3dmodel.model": head + f'<metadata name="Application">{APPLICATION}</metadata>'
        f'<metadata name="OrcaSlicer">{orca_version}</metadata><metadata name="BambuStudio:3mfVersion">1</metadata>'
        f'<metadata name="Title">{OBJECT_NAME}</metadata><resources><object id="{object_id}" '
        f'name="{OBJECT_NAME}" p:UUID="{_uuid(3, 1)}" type="model"><components>{"".join(components)}'
        f'</components></object></resources><build p:UUID="{_uuid(4, 1)}"><item objectid="{object_id}" '
        f'p:UUID="{_uuid(5, 1)}" transform="{identity}" printable="1"/></build></model>',
        "3D/_rels/3dmodel.model.rels": f'<?xml version="1.0" encoding="UTF-8"?>\n<Relationships '
        f'xmlns="{relationships}"><Relationship Target="/{MESH_FILE}" Id="rel-1" Type="{relationship}"/>'
        '</Relationships>',
        MESH_FILE: head + '<metadata name="BambuStudio:3mfVersion">1</metadata><resources>'
        + "".join(meshes) + "</resources><build/></model>",
        "Metadata/model_settings.config": '<?xml version="1.0" encoding="UTF-8"?>\n<config>'
        f'<object id="{object_id}"><metadata key="name" value="{OBJECT_NAME}"/>'
        f'<metadata key="extruder" value="{EXTRUDER}"/>{"".join(settings)}</object>'
        '<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value=""/>'
        '<metadata key="locked" value="false"/><model_instance><metadata key="object_id" '
        f'value="{object_id}"/><metadata key="instance_id" value="0"/><metadata key="identify_id" '
        'value="1"/></model_instance></plate></config>',
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for member, text in files.items():
            archive.writestr(member, text)
    return path
