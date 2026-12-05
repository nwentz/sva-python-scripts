"""Shared cart motion: integrate speed along the resampled centreline.

Every time-dependent SOP, the cart and the speed-graph marker, calls these
functions so they can never disagree.  Within one sample interval the speed
is assumed to vary linearly, which makes the elapsed time exact via the
trapezoidal rule and the distance a quadratic function of time.
"""

import bisect


def travel_table(geo):
    """Return times, distances and endpoint speeds for every sample."""
    points = geo.points()
    distances = [point.attribValue("dist") for point in points]
    speeds = [max(point.attribValue("speed"), 1.0e-4) for point in points]
    times = [0.0]
    for i in range(1, len(points)):
        ds = distances[i] - distances[i - 1]
        # Exact for linearly varying speed: dt = 2 ds / (v0 + v1).
        times.append(times[-1] + 2.0 * ds / (speeds[i - 1] + speeds[i]))
    return times, distances, speeds


def distance_at_time(table, t):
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


def frame_time(frame, fps, start_frame=1):
    return (frame - start_frame) / float(fps)


def distance_at_frame(geo, frame, fps, start_frame=1):
    return distance_at_time(travel_table(geo), frame_time(frame, fps, start_frame))


def total_time(geo):
    return travel_table(geo)[0][-1]
