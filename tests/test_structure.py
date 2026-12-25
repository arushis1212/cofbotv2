"""The stress solver must reproduce beam theory before we trust it on parts."""

import numpy as np
import pytest
import skfem as fem

from scripts.run_structure import analyse


def test_cantilever_matches_beam_theory():
    length, b, h, load, modulus = 100.0, 10.0, 8.0, 5.0, 1500.0
    mesh = fem.MeshTet.init_tensor(np.linspace(0, length, 26), np.linspace(0, b, 4), np.linspace(0, h, 4))
    move, stress = analyse(mesh, modulus, lambda x: x[0] < 1e-6, lambda x: x[0] > length - 1e-6,
                           lambda x: np.array([0 * x[0], 0 * x[0], -np.ones_like(x[0]) * load / x.shape[1]]))
    inertia = b * h**3 / 12
    assert move == pytest.approx(load * length**3 / (3 * modulus * inertia), rel=0.03)
    assert stress == pytest.approx(load * length * (h / 2) / inertia, rel=0.2)
