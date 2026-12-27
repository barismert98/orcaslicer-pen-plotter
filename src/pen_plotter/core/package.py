"""Wraps a checked job in a minimal .gcode.3mf with no model, so the file holds nothing to re-slice.

The members follow Motor Music's package, which OrcaSlicer 2.5.0 opens as a G-code preview with
Print plate enabled on the X1 Carbon. Its project config was a fixed X1C file; here it is built
from the active printer preset, so the file matches whichever printer is selected. OrcaSlicer
loads that config over the selected presets, which is why it has to be complete.
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import replace
from pathlib import Path

from . import safety
from .gcode import Job
from .machine import MachineProfile
from .sheet import PenSettings

GCODE_MEMBER = "Metadata/plate_1.gcode"
VECTOR_KEYS = json.loads(Path(__file__).with_name("vector_keys.json").read_text(encoding="utf-8"))
SERIALIZED_SCALARS = {"bed_custom_texture", "bed_custom_model"}  # OrcaSlicer keeps these escaped
ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)  # fixed, so identical input makes identical files
DEFAULT_NOZZLE = "0.4"
# The header OrcaSlicer's save_to_json writes into a project config, as in a real 2.5.0 slice.
CONFIG_HEADER = {"name": "project_settings", "from": "project", "version": "02.08.01.55"}
ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>
"""
ROOT_RELATIONSHIPS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""
EMPTY_MODEL = """<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
 <metadata name="Application">BambuStudio-02.08.01.55</metadata>
 <metadata name="OrcaSlicer">{version}</metadata>
 <metadata name="BambuStudio:3mfVersion">1</metadata>
 <resources/>
 <build/>
</model>
"""
MODEL_SETTINGS = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
    <metadata key="gcode_file" value="Metadata/plate_1.gcode"/>
  </plate>
</config>
"""
MODEL_SETTINGS_RELATIONSHIPS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/Metadata/plate_1.gcode" Id="rel-1" Type="http://schemas.bambulab.com/package/2021/gcode"/>
</Relationships>
"""
SLICE_INFO = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
  </header>
  <plate>
    <metadata key="index" value="1"/>
    <metadata key="nozzle_diameters" value="{nozzle}"/>
    <metadata key="prediction" value="{seconds}"/>
    <metadata key="weight" value="0.00"/>
    <metadata key="outside" value="false"/>
    <metadata key="support_used" value="false"/>
    <metadata key="filament_maps" value="1"/>
    <filament id="1" tray_info_idx="GFA00" type="PLA" color="#F4F1E8" used_m="0.00" used_g="0.00" group_id="0" nozzle_diameter="{nozzle}" volume_type="Standard" used_for_object="true" used_for_support="false"/>
    <nozzle id="0" extruder_id="1" nozzle_diameter="{nozzle}" volume_type="Standard"/>
  </plate>
</config>
"""


def _unescape(text: str) -> str:
    out, index = [], 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            out.append(ESCAPES.get(text[index + 1], text[index + 1]))
            index += 2
        else:
            out.append(char)
            index += 1
    return "".join(out)


def _split_strings(text: str) -> list:
    """OrcaSlicer's escape_strings_cstyle: items joined by ';', quoted when they hold special characters."""
    items, index = [], 0
    while index <= len(text):
        if index < len(text) and text[index] == '"':
            end, chars = index + 1, []
            while end < len(text) and text[end] != '"':
                if text[end] == "\\" and end + 1 < len(text):
                    chars.append(ESCAPES.get(text[end + 1], text[end + 1]))
                    end += 2
                else:
                    chars.append(text[end])
                    end += 1
            items.append("".join(chars))
            index = end + 2  # past the closing quote and the separator
        else:
            end = text.find(";", index)
            end = len(text) if end < 0 else end
            items.append(text[index:end])
            index = end + 1
    return items


def _vector(kind: str, text: str) -> list:
    if text == "":
        return []
    if kind == "strings":
        return _split_strings(text)
    return text.split("#" if kind == "groups" else ",")


def project_settings(keys, value_of) -> dict:
    settings = {}
    for key in keys:
        value = value_of(key)
        if value is None:
            continue
        if key in VECTOR_KEYS:
            settings[key] = _vector(VECTOR_KEYS[key], value)
        else:
            settings[key] = value if key in SERIALIZED_SCALARS else _unescape(value)
    return settings


def _write(archive: zipfile.ZipFile, name: str, payload: bytes) -> None:
    member = zipfile.ZipInfo(name, ZIP_TIMESTAMP)
    member.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(member, payload)


def gcode_3mf(text: str, seconds: float, settings: dict, orca_version: str) -> bytes:
    payload = text.encode("utf8")
    nozzle = (settings.get("nozzle_diameter") or [DEFAULT_NOZZLE])[0]
    members = {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": ROOT_RELATIONSHIPS,
        "3D/3dmodel.model": EMPTY_MODEL.format(version=orca_version),
        "Metadata/model_settings.config": MODEL_SETTINGS,
        "Metadata/_rels/model_settings.config.rels": MODEL_SETTINGS_RELATIONSHIPS,
        "Metadata/project_settings.config": json.dumps({**settings, **CONFIG_HEADER}, indent=1, sort_keys=True),
        "Metadata/slice_info.config": SLICE_INFO.format(seconds=round(seconds), nozzle=nozzle),
        GCODE_MEMBER + ".md5": hashlib.md5(payload).hexdigest().upper(),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            _write(archive, name, content.encode("utf8"))
        _write(archive, GCODE_MEMBER, payload)
    return buffer.getvalue()


def checked_package(job: Job, profile: MachineProfile, pen: PenSettings, settings: dict, orca_version: str) -> bytes:
    """Packs only text that passes the safety gate, checked again here because this is the last step."""
    pen.validate()
    # The pen settings, not the job, have the last word on how low and where the pen may go.
    limits = replace(
        job.limits, pen_offset=(pen.offset_x, pen.offset_y), safe_z=pen.safe_z,
        floor_z=max(job.limits.floor_z, pen.lowest_z),
    )
    safety.check_gcode(job.text, profile, limits)
    return gcode_3mf(job.text, job.seconds, settings, orca_version)
