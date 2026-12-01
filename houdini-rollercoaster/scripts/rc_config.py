"""Shared config loader for the procedural rollercoaster.

Every SOP in the hip reads the same JSON file, so changing the track is a
data edit (heights, radii, segment lengths) rather than remodeling.
"""

import json
import os

import hou


def project_root():
    """Project root, whether running from hython, hbatch, or the Houdini GUI."""
    env = os.environ.get("RC_PROJECT_ROOT")
    if env:
        return env.replace("\\", "/")
    hip = hou.expandString("$HIP")
    if hip and hip != "$HIP":
        return os.path.dirname(hip).replace("\\", "/")
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")


def config_path():
    return os.path.join(project_root(), "config", "track.json").replace("\\", "/")


def load():
    with open(config_path(), "r", encoding="utf-8") as handle:
        return json.load(handle)


def path(path_from_root):
    return os.path.join(project_root(), path_from_root).replace("\\", "/")
