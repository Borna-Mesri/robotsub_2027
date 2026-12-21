"""RoboSub mission plan, from the RoboSub 2026 Team Handbook (2026-07-11), Section 3.2 and 4.2.

Pure Python (no ROS). TODO(handbook): re-check every task and number against the 2027 handbook.
"""
from __future__ import annotations

import math
from typing import List, Sequence

ROLES = ('survey_repair', 'search_rescue')       # gate images: compass/hammer vs ring buoy/SOS
SIDES = ('left', 'right')
GATE_WIDTH_M = 3.0                              # 120 in x 60 in gate, red divider in the middle
MAX_STYLE_QUARTER_TURNS = 8                     # 2026 scoring: +200 per 90 deg, 8x max

# 2026 tasks in handbook order. 'needs' says what Graey must have before the task can run.
TASKS = {
    'gate':        dict(name='Begin Assessment (Gate)', needs=()),
    'style':       dict(name='Gate style (yaw quarter turns)', needs=()),
    'slalom':      dict(name='Avoid Debris (Slalom)', needs=('vision',)),
    'bins':        dict(name='Recon (Bins)', needs=('vision', 'marker_dropper')),
    'torpedoes':   dict(name='Deploy (Torpedoes)', needs=('vision', 'hydrophones', 'torpedoes')),
    'octagon':     dict(name='Restore (Octagon)', needs=('vision', 'hydrophones', 'gripper')),
    'return_home': dict(name='Return Home (back through the gate)', needs=()),
}
IMPLEMENTED = {'gate', 'style', 'return_home'}


def validate_tasks(tasks: Sequence[str]) -> List[str]:
    """The gate must come first (2026 rule 4.2.1); return_home, if used, must be last."""
    tasks = list(tasks)
    unknown = [t for t in tasks if t not in TASKS]
    if unknown:
        raise ValueError(f'Unknown task(s) {unknown}; known: {list(TASKS)}')
    if not tasks or tasks[0] != 'gate':
        raise ValueError('The gate must be the first task')
    if len(set(tasks)) != len(tasks):
        raise ValueError('Each task may appear only once')
    if 'return_home' in tasks and tasks[-1] != 'return_home':
        raise ValueError('return_home must be the last task')
    return tasks


def gate_right_offset(role_side: str, gate_width: float = GATE_WIDTH_M) -> float:
    """Lateral offset (m, right positive) to the middle of the gate half showing our role."""
    if role_side not in SIDES:
        raise ValueError(f'role_side must be one of {SIDES}')
    return (gate_width / 4) * (1 if role_side == 'right' else -1)


def style_yaws(start_yaw: float, quarter_turns: int, direction: int = 1) -> List[float]:
    """Yaw targets for the style spin: each a further 90 deg the same way, never back to the
    previous orientation (going back scores nothing in 2026). Wrapped to [-pi, pi]."""
    if not 0 <= quarter_turns <= MAX_STYLE_QUARTER_TURNS:
        raise ValueError(f'style quarter turns must be 0..{MAX_STYLE_QUARTER_TURNS}')
    if direction not in (1, -1):
        raise ValueError('direction must be 1 (clockwise) or -1')
    return [wrap(start_yaw + direction * k * math.pi / 2) for k in range(1, quarter_turns + 1)]


def wrap(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def describe(tasks: Sequence[str]) -> str:
    lines = []
    for t in tasks:
        status = 'runs' if t in IMPLEMENTED else 'SKIPPED, needs ' + ', '.join(TASKS[t]['needs'])
        lines.append(f'  {TASKS[t]["name"]}: {status}')
    return '\n'.join(lines)
