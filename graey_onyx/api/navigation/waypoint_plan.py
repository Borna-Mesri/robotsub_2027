"""Pure validation for the RoboSub waypoint mission (no ROS, no hardware).

A plan is a list of (forward, right, depth) legs in metres. Forward and right are
measured in the mission frame: the vehicle's position and heading when the mission
captured its start. Depth is positive down and relative to the start depth. There
is no GPS anywhere in this path, because RoboSub runs in a pool.

ROS 2 parameters cannot hold nested lists, so the node receives the plan as one
flat double array: [f1, r1, d1, f2, r2, d2, ...].
"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Waypoint = Tuple[float, float, float]

# Conservative defaults. TODO(handbook): revisit against the 2027 arena layout.
DEFAULT_MIN_DEPTH_M = 0.3
DEFAULT_MAX_DEPTH_M = 3.0
DEFAULT_MAX_RANGE_M = 30.0
MAX_WAYPOINTS = 50


def parse_waypoints(flat: Sequence[float],
                    min_depth: float = DEFAULT_MIN_DEPTH_M,
                    max_depth: float = DEFAULT_MAX_DEPTH_M,
                    max_range: float = DEFAULT_MAX_RANGE_M) -> List[Waypoint]:
    """Turn the flat parameter array into validated (forward, right, depth) legs.

    Raises ValueError on anything malformed, so that a bad plan stops the node
    before it can arm rather than part-way through a dive.
    """
    values = list(flat)
    if len(values) % 3:
        raise ValueError(f'waypoints needs groups of 3 (forward, right, depth); got {len(values)} numbers')
    if len(values) // 3 > MAX_WAYPOINTS:
        raise ValueError(f'At most {MAX_WAYPOINTS} waypoints are allowed')
    if not (0.0 < min_depth <= max_depth):
        raise ValueError('Depth limits must satisfy 0 < min_depth <= max_depth')
    plan: List[Waypoint] = []
    for i in range(0, len(values), 3):
        leg = values[i:i + 3]
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in leg):
            raise ValueError(f'Waypoint {i // 3 + 1} has a non-finite value: {leg}')
        forward, right, depth = (float(v) for v in leg)
        if not min_depth <= depth <= max_depth:
            raise ValueError(f'Waypoint {i // 3 + 1} depth {depth} m is outside {min_depth}..{max_depth} m')
        if math.hypot(forward, right) > max_range:
            raise ValueError(f'Waypoint {i // 3 + 1} is more than {max_range} m from the start')
        plan.append((forward, right, depth))
    return plan


def describe(plan: Sequence[Waypoint]) -> str:
    """One line per leg, used for the dry-run plan printout."""
    if not plan:
        return '  (no waypoints: dive, return home, surface)'
    return '\n'.join(f'  {n}: forward={f:+.2f} m right={r:+.2f} m depth={d:.2f} m'
                     for n, (f, r, d) in enumerate(plan, 1))
