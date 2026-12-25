"""Linear finite-element checks on the exported part geometry (quadratic tets)."""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq
import numpy as np

from cofbot.spec import load_spec, save_result

SPEC = load_spec()


@dataclass(frozen=True)
class Case:
    name: str
    part: str
    modulus: float  # MPa, already reduced for temperature
    limit: float  # MPa allowable: across-layer strength with a safety factor
    size: float  # mm mesh size


# PETG modulus from Prusament data (1.5 GPa). Allowables are assumptions:
# about 45 MPa in-plane, half that across layers, half again for heat and fatigue.
CASES = [
    Case("fork_brewing_0.8kg", "dripper_fork", 1400, 11, 4.0),
    Case("fork_pressed_40N", "dripper_fork", 1400, 22, 4.0),
    Case("clamp_grinding_6Nm", "grinder_clamp", 1300, 11, 5.0),
    Case("bridge_grinding_6Nm", "motor_bridge", 1300, 11, 5.0),
]


def boundary(case: Case) -> tuple[Callable, Callable, Callable]:
    """(fixed nodes, loaded nodes, force field) selectors on node arrays x[3, n]."""
    r = np.hypot
    if case.part == "dripper_fork":
        z1 = SPEC["envelope"]["dripper_seat_z"]
        load = 8.0 if "brewing" in case.name else 40.0
        return (lambda x: (x[1] > 58) & (x[2] < z1 - 7.9), lambda x: (np.abs(x[2] - z1) < 0.05) & (r(x[0], x[1]) < 47) & (x[1] < 40),
                lambda x: np.array([0 * x[0], 0 * x[0], -np.ones_like(x[0]) * load / x.shape[1]]))
    torque = 6000.0  # N mm

    def spin(x):
        rad2 = (x[0] ** 2 + x[1] ** 2).sum()
        return np.array([-x[1], x[0], 0 * x[0]]) * torque / rad2

    if case.part == "grinder_clamp":
        bore = SPEC["grinder"]["body_diameter"] / 2 + 0.5
        return lambda x: x[1] > SPEC["envelope"]["column_y_front"] - 0.05, lambda x: np.abs(r(x[0], x[1]) - bore) < 0.1, spin
    top = SPEC["grinder"]["outlet_z"] + SPEC["grinder"]["body_height"] + 36
    return lambda x: x[2] < top - 5, lambda x: (np.abs(r(x[0], x[1]) - 11.3) < 0.1), spin


def mesh_part(case: Case, folder: str):
    import gmsh

    from cofbot.cad import assembly

    solid = next(p.solid for p in assembly.all_parts() if p.name == case.part)
    step = Path(folder) / "p.step"
    cq.exporters.export(solid, str(step))
    gmsh.initialize(interruptible=False)
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.importShapes(str(step))
    gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", case.size)
    gmsh.option.setNumber("Mesh.MeshSizeMin", 1.2)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 8)
    gmsh.model.mesh.generate(3)
    gmsh.model.mesh.optimize("Netgen")
    tags, coords, _ = gmsh.model.mesh.getNodes()
    _, corner_tags = gmsh.model.mesh.getElementsByType(4)  # 4 = linear tetrahedron
    gmsh.finalize()
    index = np.zeros(int(tags.max()) + 1, int)
    index[tags.astype(int)] = np.arange(len(tags))
    return coords.reshape(-1, 3), index[corner_tags.astype(int)].reshape(-1, 4)


def solve(case: Case) -> dict:
    import skfem as fem

    with tempfile.TemporaryDirectory() as folder:
        pts, tets = mesh_part(case, folder)
    used, inverse = np.unique(tets, return_inverse=True)
    mesh = fem.MeshTet(pts[used].T, inverse.reshape(tets.shape).T)
    move, peak = analyse(mesh, case.modulus, *boundary(case))
    return {"case": case.name, "part": case.part, "elements": int(mesh.nelements), "max_move_mm": round(move, 3),
            "stress_mpa": round(peak, 2), "allow_mpa": case.limit, "safety": round(case.limit / peak, 1)}


def analyse(mesh, modulus: float, fixed: Callable, loaded: Callable, force: Callable) -> tuple[float, float]:
    """(largest displacement mm, 99.9th volume-percentile von Mises stress MPa)."""
    import skfem as fem
    from skfem.helpers import ddot, eye, sym_grad, trace

    basis = fem.Basis(mesh, fem.ElementVector(fem.ElementTetP2()))
    nu = 0.38
    mu, lam = modulus / (2 * (1 + nu)), modulus * nu / ((1 + nu) * (1 - 2 * nu))

    def stress(e):
        return 2 * mu * e + lam * eye(trace(e), 3)

    @fem.BilinearForm
    def stiffness(u, v, w):
        return ddot(stress(sym_grad(u)), sym_grad(v))

    rhs, dofs = np.zeros(basis.N), basis.nodal_dofs
    nodes = np.flatnonzero(loaded(mesh.p))
    clamp_nodes = np.flatnonzero(fixed(mesh.p))
    if len(nodes) < 5 or len(clamp_nodes) < 5:
        raise RuntimeError(f"selectors matched {len(nodes)} loaded and {len(clamp_nodes)} fixed nodes")
    rhs[dofs[:, nodes]] = force(mesh.p[:, nodes])
    facets = mesh.facets_satisfying(lambda x: fixed(x), boundaries_only=False)
    held = basis.get_dofs(facets).all() if len(facets) else dofs[:, clamp_nodes].ravel()
    u = fem.solve(*fem.condense(stiffness.assemble(basis), rhs, D=np.unique(np.r_[held, dofs[:, clamp_nodes].ravel()])))
    # Quadratic elements carry linear stress, so its peak sits at a corner node.
    corners = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
    at_corners = fem.Basis(mesh, basis.elem, quadrature=(corners, np.full(4, 1 / 24)))
    e = sym_grad(at_corners.interpolate(u))
    s = stress(e)
    dev = s - eye(trace(s) / 3, 3)
    vm = np.sqrt(1.5 * ddot(dev, dev)).max(axis=1)
    centre = mesh.p[:, mesh.t].mean(axis=1)
    from scipy.spatial import cKDTree

    gap = cKDTree(mesh.p[:, np.r_[clamp_nodes, nodes]].T).query(centre.T)[0]  # ignore artificial spikes at supports
    vol = np.abs(np.linalg.det((mesh.p[:, mesh.t[1:]] - mesh.p[:, mesh.t[:1]]).transpose(2, 0, 1)))
    keep = gap > 3
    order = np.argsort(vm[keep])
    cum = np.cumsum(vol[keep][order]) / vol[keep].sum()
    peak = float(vm[keep][order][np.searchsorted(cum, 0.999)])
    return float(np.linalg.norm(u[dofs], axis=0).max()), peak


def main() -> int:
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(solve, CASES))
    for r in rows:
        print(r)
    save_result("structure", {"cases": rows, "note": "Isotropic linear model of solid parts; peak is the 99.9th volume percentile."})
    return int(any(r["safety"] < 1 for r in rows))


if __name__ == "__main__":
    sys.exit(main())
