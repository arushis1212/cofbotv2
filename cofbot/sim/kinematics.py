"""Planar five-bar pour arm: inverse/forward kinematics and accuracy.

Two hobby servos sit on the column. Each drives a proximal link; the two distal
links meet at the nozzle. Both motors stay on the frame, away from the steam.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from cofbot.spec import load_spec


@dataclass(frozen=True)
class Arm:
    spacing: float
    servo_y: float
    proximal: float
    distal: float

    @classmethod
    def from_spec(cls) -> Arm:
        a = load_spec()["arm"]
        return cls(a["servo_spacing"], a["servo_y"], a["proximal"], a["distal"])

    @property
    def pivots(self) -> np.ndarray:
        half = self.spacing / 2
        return np.array([[-half, self.servo_y], [half, self.servo_y]])


class Unreachable(ValueError):
    """The requested nozzle position is outside the arm's workspace."""


def inverse(arm: Arm, xy) -> np.ndarray:
    """Joint angles (rad, world frame) [left, right] with elbows out."""
    target = np.asarray(xy, float)
    angles = []
    # Seen from the servos the arm reaches toward -y, so the left elbow (at -x)
    # is on the clockwise side of the left servo's line to the nozzle.
    for pivot, side in zip(arm.pivots, (-1.0, 1.0)):
        d = target - pivot
        reach = float(np.hypot(*d))
        cos_a = (arm.proximal**2 + reach**2 - arm.distal**2) / (2 * arm.proximal * max(reach, 1e-9))
        if abs(cos_a) > 1:
            raise Unreachable(f"nozzle target {tuple(target)} is out of reach")
        angles.append(np.arctan2(d[1], d[0]) + side * np.arccos(cos_a))
    return np.array(angles)


def elbows(arm: Arm, angles) -> np.ndarray:
    a = np.asarray(angles, float)
    return arm.pivots + arm.proximal * np.column_stack([np.cos(a), np.sin(a)])


def forward(arm: Arm, angles) -> np.ndarray:
    """Nozzle position for joint angles; picks the branch nearer the cup (-y)."""
    left, right = elbows(arm, angles)
    mid, half = (left + right) / 2, (right - left) / 2
    h2 = arm.distal**2 - half @ half
    if h2 < 0:
        raise Unreachable("the distal links cannot meet at these servo angles")
    normal = np.array([half[1], -half[0]]) / np.hypot(*half)
    return mid + normal * np.sqrt(h2)


def jacobian(arm: Arm, xy, eps: float = 1e-5) -> np.ndarray:
    """d(nozzle mm) / d(servo rad)."""
    q = inverse(arm, xy)
    cols = [(forward(arm, q + d) - forward(arm, q - d)) / (2 * eps) for d in np.eye(2) * eps]
    return np.column_stack(cols)


def transmission_angle(arm: Arm, xy) -> float:
    """Angle between the distal links in degrees; 0 or 180 is singular."""
    left, right = elbows(arm, inverse(arm, xy))
    u, v = left - np.asarray(xy, float), right - np.asarray(xy, float)
    return float(np.degrees(np.arccos(np.clip(u @ v / (np.hypot(*u) * np.hypot(*v)), -1, 1))))


def worst_error(arm: Arm, xy, servo_err_deg: float) -> float:
    """Worst nozzle error (mm) when each servo is off by +/- servo_err_deg."""
    j = jacobian(arm, xy) * np.radians(servo_err_deg)
    return float(max(np.hypot(*(j @ np.array(s))) for s in ((1, 1), (1, -1))))


def segment_distance(p, a, b) -> float:
    p, a, b = (np.asarray(v, float) for v in (p, a, b))
    t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return float(np.hypot(*(p - (a + t * (b - a)))))


def link_segments(arm: Arm, xy) -> list[tuple[np.ndarray, np.ndarray]]:
    el = elbows(arm, inverse(arm, xy))
    n = np.asarray(xy, float)
    return [(arm.pivots[0], el[0]), (arm.pivots[1], el[1]), (el[0], n), (el[1], n)]


def disc_grid(radius: float, rings: int = 5, spokes: int = 24) -> np.ndarray:
    """Points covering the pour disc centred on the dripper axis."""
    pts = [(0.0, 0.0)]
    for r in np.linspace(0, radius, rings + 1)[1:]:
        for t in np.linspace(0, 2 * np.pi, spokes, endpoint=False):
            pts.append((r * np.cos(t), r * np.sin(t)))
    return np.array(pts)


def servo_pulse(arm: Arm, angles, centers) -> np.ndarray:
    """Microsecond commands, with `centers` the joint angles at 1500 us."""
    a = load_spec()["arm"]
    per_rad = (a["servo_us_max"] - a["servo_us_min"]) / np.radians(a["servo_deg_range"])
    delta = (np.asarray(angles) - np.asarray(centers) + np.pi) % (2 * np.pi) - np.pi
    return 1500 + a["servo_direction"] * delta * per_rad
