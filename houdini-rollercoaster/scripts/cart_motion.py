"""Shared cart motion: integrate speed along the resampled centreline.

Every time-dependent SOP (cart, graph marker) calls the same functions, so the
marker on the speed graph and the cart itself can never disagree.
"""

import bisect


def travel_table(geo):
    """([cumulative time], [distance]) using trapezoidal integration of ds/v."""
    points = geo.points()
    distances = [point.attribValue("dist") for point in points]
    speeds = [max(point.attribValue("speed"), 1.0e-4) for point in points]
    times = [0.0]
    for i in range(1, len(points)):
        ds = distances[i] - distances[i - 1]
        dt = 2.0 * ds / (speeds[i - 1] + speeds[i])
        times.append(times[-1] + dt)
    return times, distances


def distance_at_time(table, t):
    times, distances = table
    if t <= 0.0:
        return distances[0]
    if t >= times[-1]:
        return distances[-1]
    i = max(0, bisect.bisect_right(times, t) - 1)
    span = times[i + 1] - times[i]
    f = (t - times[i]) / span if span > 0.0 else 0.0
    return distances[i] + (distances[i + 1] - distances[i]) * f


def frame_time(frame, fps, start_frame=1):
    return (frame - start_frame) / float(fps)


def distance_at_frame(geo, frame, fps, start_frame=1):
    return distance_at_time(travel_table(geo), frame_time(frame, fps, start_frame))


def total_time(geo):
    return travel_table(geo)[0][-1]
