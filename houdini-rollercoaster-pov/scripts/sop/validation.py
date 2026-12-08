"""SOP: validation paint.

Red Cd + `bad` point group wherever v^2 <= 0 (a stall) or |bank| exceeds the
config limit. Green otherwise. Run after every change and glance at the
viewport; reports/validation.md records the counts from the same attributes.
"""

import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402

limit = float(rc_config.load()["constants"]["bank_limit_deg"])
geo = hou.pwd().geometry()
bad_group = geo.createPointGroup("bad")
stall_group = geo.createPointGroup("stall")
over_group = geo.createPointGroup("over_bank")
a_bad = geo.addAttrib(hou.attribType.Point, "bad", 0)
a_cd = geo.addAttrib(hou.attribType.Point, "Cd", (0.0, 0.0, 0.0))
a_bank = geo.findPointAttrib("bank_raw_deg") or geo.findPointAttrib("bank_deg")

stalls = 0
over_bank = 0
for point in geo.points():
    is_stall = point.attribValue("v2") <= 0.0
    bank = abs(point.attribValue(a_bank)) if a_bank is not None else 0.0
    # Flag where the physics demanded more than the limit, i.e. the clamp was
    # active. The applied bank itself is always within the limit.
    is_over = bank > limit + 1.0e-6
    bad = is_stall or is_over
    if is_stall:
        stalls += 1
        stall_group.add(point)
    if is_over:
        over_bank += 1
        over_group.add(point)
    if bad:
        bad_group.add(point)
    point.setAttribValue(a_bad, 1 if bad else 0)
    point.setAttribValue(a_cd, (1.0, 0.0, 0.0) if bad else (0.0, 1.0, 0.0))

def set_global(name, value):
    if geo.findGlobalAttrib(name) is None:
        geo.addAttrib(hou.attribType.Global, name, value)
    else:
        geo.setGlobalAttribValue(name, value)


set_global("stall_count", stalls)
set_global("over_bank_count", over_bank)
set_global("bad_count", stalls + over_bank)
