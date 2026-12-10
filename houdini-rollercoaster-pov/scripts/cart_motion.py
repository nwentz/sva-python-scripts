"""Shared cart motion: integrate speed along the resampled centreline.

Every time-dependent SOP, the cart and the speed-graph marker, calls these
functions so they can never disagree.  Within one sample interval the speed
is assumed to vary linearly, which makes the elapsed time exact via the
trapezoidal rule and the distance a quadratic function of time.

The ride loops forever. At the loop point the cart reappears at the start
with the configured launch speed; elapsed time wraps by one lap so motion is
continuous across the seam. The final flat runout is trimmed so the rider
never stares at the physical end of the rails before the wrap.
"""

import bisect

LOOP_DISTANCE = 310.0  # metres; end of the last visible straight before the forest


def travel_table(geo):
    """Return times, distances and endpoint speeds for every sample."""
    points = sorted(geo.points(), key=lambda p: p.attribValue("dist"))
    distances = [point.attribValue("dist") for point in points]
    speeds = [max(point.attribValue("speed"), 1.0e-4) for point in points]
    # Trim the final runout so the loop closes while the track is still ahead.
    for i, d in enumerate(distances):
        if d >= LOOP_DISTANCE:
            distances = distances[:i + 1]
            speeds = speeds[:i + 1]
            break
    times = [0.0]
    for i in range(1, len(points)):
        if i >= len(distances):
            break
        ds = distances[i] - distances[i - 1]
        # Exact for linearly varying speed: dt = 2 ds / (v0 + v1).
        times.append(times[-1] + 2.0 * ds / (speeds[i - 1] + speeds[i]))
    return times, distances, speeds


def total_time(table_or_geo):
    """Duration of one lap, in seconds."""
    if isinstance(table_or_geo, tuple):
        return table_or_geo[0][-1]
    return travel_table(table_or_geo)[0][-1]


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
