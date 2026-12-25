"""Rigid-body check of the pour arm in MuJoCo, independent of our kinematics.

The linkage is closed by a constraint at the nozzle. Servos are position
actuators limited to MG90S stall torque, with deadband and gear lash.
"""

from __future__ import annotations

import math

import mujoco
import numpy as np

from cofbot.sim import kinematics as k
from cofbot.sim.extraction import spiral
from cofbot.spec import load_spec, save_result

STALL_NM = 0.176  # 1.8 kgf cm at 4.8 V
DEADBAND_DEG, LASH_DEG = 0.45, 1.0  # datasheet 5 us; lash is assumed
TUBE_PULL_N = 0.3  # drag of the silicone hose, about 7x its bending estimate
LINK_KG = {"prox": 0.004, "dist": 0.007}


def model_xml(arm: k.Arm, q0, aim) -> str:
    half, l1, l2, y = arm.spacing / 2000, arm.proximal / 1000, arm.distal / 1000, arm.servo_y / 1000

    def side(name: str, x: float, q: float, d: float, tip: str) -> str:
        return f"""
    <body name="{name}p" pos="{x} {y} 0" euler="0 0 {q}"><joint name="{name}s" type="hinge" axis="0 0 1" damping="0.002" frictionloss="0.003"/>
      <geom type="capsule" fromto="0 0 0 {l1} 0 0" size="0.005" mass="{LINK_KG['prox']}"/>
      <body name="{name}d" pos="{l1} 0 0" euler="0 0 {d - q}"><joint name="{name}e" type="hinge" axis="0 0 1" damping="0.0001" frictionloss="0.001"/>
        <geom type="capsule" fromto="0 0 0 {l2} 0 0" size="0.005" mass="{LINK_KG['dist']}"/>{tip}
      </body></body>"""

    tip = f'<site name="nozzle" pos="{l2} 0 0"/>'
    return f"""<mujoco><compiler angle="radian"/><option timestep="0.0005" integrator="implicitfast"/>
  <default><geom contype="0" conaffinity="0"/></default>
  <worldbody>{side('l', -half, q0[0], aim[0], tip)}{side('r', half, q0[1], aim[1], f'<site name="other" pos="{l2} 0 0"/>')}</worldbody>
  <equality><connect site1="nozzle" site2="other" solref="0.002 1"/></equality>
  <actuator><position joint="ls" kp="6" kv="0.05" forcerange="-{STALL_NM} {STALL_NM}"/>
            <position joint="rs" kp="6" kv="0.05" forcerange="-{STALL_NM} {STALL_NM}"/></actuator></mujoco>"""


def track(path, seconds: float, settle: float = 0.6) -> dict[str, float]:
    arm = k.Arm.from_spec()
    q0 = k.inverse(arm, path(0.0))
    el = k.elbows(arm, q0)
    n = np.asarray(path(0.0))
    aim = [math.atan2(*(n - e)[::-1]) for e in el]
    m = mujoco.MjModel.from_xml_string(model_xml(arm, q0, aim))
    d = mujoco.MjData(m)
    held, last_dir, errors, torques = q0.copy(), np.zeros(2), [], []
    site, tip = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "nozzle"), mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "ld")
    q_prev = q0
    for i in range(int(seconds / m.opt.timestep)):
        t = i * m.opt.timestep
        if i % 40 == 0:  # 50 Hz servo frames
            want = q_prev + (k.inverse(arm, path(t)) - q_prev + np.pi) % (2 * np.pi) - np.pi
            move = np.abs(want - held) > math.radians(DEADBAND_DEG)
            last_dir = np.where(move, np.sign(want - held), last_dir)
            held, q_prev = np.where(move, want, held), want
        d.ctrl[:] = held - q0 - last_dir * math.radians(LASH_DEG / 2)
        pull = np.array([0, k.Arm.from_spec().servo_y / 1000, 0]) - d.site_xpos[site]
        d.xfrc_applied[tip, :3] = TUBE_PULL_N * pull / np.linalg.norm(pull)
        mujoco.mj_step(m, d)
        if t > settle:
            errors.append(np.hypot(*(d.site_xpos[site][:2] * 1000 - path(t))))
            torques.append(np.abs(d.actuator_force).max())
    return {"rms_error_mm": round(float(np.sqrt(np.mean(np.square(errors)))), 2), "max_error_mm": round(float(np.max(errors)), 2),
            "mean_torque_of_stall": round(float(np.mean(torques)) / STALL_NM, 3),
            "time_saturated": round(float(np.mean(np.array(torques) > 0.98 * STALL_NM)), 4)}


def main() -> None:
    purge = np.array(load_spec()["arm"]["purge_xy"])
    span = float(np.hypot(*purge))
    result = {
        "spiral_6s": track(lambda t: np.array(spiral(t / 6.0, 22.0)), 12),
        "transfer_90mm_s": track(lambda t: purge * max(1 - 90 * t / span, 0.0), 2.0, settle=0.1),
        "assumptions": {"stall_nm": STALL_NM, "deadband_deg": DEADBAND_DEG, "lash_deg": LASH_DEG, "tube_pull_n": TUBE_PULL_N},
    }
    print(result)
    save_result("arm_dynamics", result)


if __name__ == "__main__":
    main()
