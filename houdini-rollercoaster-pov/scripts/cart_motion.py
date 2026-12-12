"""Shared cart motion: integrate speed along the resampled centreline.

Every time-dependent SOP, the cart and the speed-graph marker, calls these
functions so they can never disagree.  Within one sample interval the speed
is assumed to vary linearly, which makes the elapsed time exact via the
trapezoidal rule and the distance a quadratic function of time.

The ride loops forever. At the loop point the cart reappears at the start with
the configured launch speed; elapsed time wraps by one lap so motion is
continuous across the seam. The final flat runout is trimmed so the rider
never stares at the physical end of the rails before the wrap.

For a *perfect* repeating video the lap must last exactly a whole number of
frames. The physically integrated duration is not (19.701 s = 472.823 frames
at 24 fps), so without snapping the wrap falls inside the clip and the last
frame does not join the first. travel_table() therefore rescales the time
column by a fraction of a percent so one lap is exactly round(lap*fps) frames.
Speeds/distance are untouched; only the time at which each point is reached
moves, which is invisible. build.py then renders exactly that many frames.
"""

import bisect
import json
import os

LOOP_DISTANCE = None  # the route itself is now a closed circuit (underground return)


def _fps():
    """Render fps, from config/track.json when available."""
    root = os.environ.get("RC_PROJECT_ROOT")
    if root:
        path = os.path.join(root, "config", "track.json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return float(json.load(handle)["constants"]["fps"])
        except (OSError, KeyError, TypeError, ValueError):
            pass
    return 24.0


def _snap_lap(times, fps):
    """Rescale times so the lap is exactly an integer number of frames."""
    if len(times) < 2 or times[-1] <= 0.0:
        return times
    frames = int(round(times[-1] * fps))
    if frames < 1:
        return times
    target = frames / float(fps)
    scale = target / times[-1]
    return [t * scale for t in times]


def travel_table(geo):
    """Return times, distances and endpoint speeds for every sample."""
    points = sorted(geo.points(), key=lambda p: p.attribValue("dist"))
    distances = [point.attribValue("dist") for point in points]
    speeds = [max(point.attribValue("speed"), 1.0e-4) for point in points]
    # The route is a closed circuit: the final point returns to the start.
    times = [0.0]
    for i in range(1, len(points)):
        if i >= len(distances):
            break
        ds = distances[i] - distances[i - 1]
        # Exact for linearly varying speed: dt = 2 ds / (v0 + v1).
        times.append(times[-1] + 2.0 * ds / (speeds[i - 1] + speeds[i]))
    times = _snap_lap(times, _fps())
    return times, distances, speeds


def total_time(table_or_geo):
    """Duration of one lap, in seconds (exactly an integer number of frames)."""
    if isinstance(table_or_geo, tuple):
        return table_or_geo[0][-1]
    return travel_table(table_or_geo)[0][-1]


def lap_frames(table_or_geo, fps=None):
    """Whole number of frames in one snapped lap."""
    fps = float(fps) if fps is not None else _fps()
    return int(round(total_time(table_or_geo) * fps))


def _distance_in_lap(table, t):
    times, distances, speeds = table
    if t <= 0.0:
        return distances[0]
    if t >= times[-1]:
        return distances[-1]
    i = max(0, bisect.bisect_right(times, t) - 1)
    span = times[i + 1] - times[i]
    if span <= 0.0:
        return distances[i]
    f = (t - times[i]) / span
    # With v(t) linear, s(t) = s0 + v0*t + 0.5*a*t^2 where
    # a = (v1 - v0) / span.  This is exact for the assumed motion.
    v0, v1 = speeds[i], speeds[i + 1]
    a = (v1 - v0) / span
    return distances[i] + v0 * span * f + 0.5 * a * span * span * f * f


def distance_at_time(table, t):
    """Distance along the track at time t, with the ride repeating forever."""
    lap = total_time(table)
    if lap <= 0.0:
        return table[1][0]
    t = t % lap
    return _distance_in_lap(table, t)


def frame_time(frame, fps, start_frame=1):
    return (frame - start_frame) / float(fps)


def distance_at_frame(geo, frame, fps, start_frame=1):
    table = travel_table(geo)
    return distance_at_time(table, frame_time(frame, fps, start_frame))
