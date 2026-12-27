"""Pen Plotter for OrcaSlicer 2.5: writes text with a pen fitted to the printer's toolhead."""
import os

import orca

from . import jobs, plate
from .ui import PAGE_HTML

PAGE_NAME = "Pen Plotter"
FALLBACK_ORCA_VERSION = "2.5.0"


def preset_value(key):
    try:
        return orca.host.preset_bundle().full_config_value(key)
    except (RuntimeError, KeyError):
        return None


def preset_keys():
    try:
        return list(orca.host.preset_bundle().full_config_keys())
    except (RuntimeError, KeyError):
        return []


def orca_version():
    """The 3MF must carry the running version, or OrcaSlicer warns about an old project."""
    try:
        return str(orca.host.app_info()["version"])
    except (RuntimeError, KeyError, TypeError):
        return FALLBACK_ORCA_VERSION


def plate_objects():
    """How many models are on the plates, or None when OrcaSlicer cannot say."""
    try:
        return orca.host.model().object_count()
    except RuntimeError:
        return None


class PenPlotterPage(orca.pages.PagesPluginCapabilityBase):
    def get_name(self):
        return PAGE_NAME

    def get_ui(self):
        return PAGE_HTML

    def get_icon(self):
        """OrcaSlicer strips the extension, adds .svg and uses an existing path as it is."""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.svg").replace("\\", "/")

    def on_message(self, data):
        """Runs in a plugin callback, where storage() is available. Every job is small, so it stays here."""
        context = jobs.Context(preset_value, preset_keys, orca_version(), orca.host.plugin.storage(), plate.open_in_orca,
                               plate_objects, plate.window_title)
        self.post_message(jobs.handle(context, data))


@orca.plugin
class PenPlotterPlugin(orca.base):
    def register_capabilities(self):
        orca.register_capability(PenPlotterPage)
