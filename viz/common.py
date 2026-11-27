"""Reading helpers for the visualization scripts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
from interim import cdp_gather, read_interim  # noqa: E402,F401


def read_panel(base: Path):
    """Read <base>.bin/.json → (array[n2, n1], axes)."""
    ax = json.loads(base.with_suffix(".json").read_text())
    a = np.fromfile(base.with_suffix(".bin"), dtype="<f4").reshape(ax["n2"], ax["n1"])
    return a, ax


def true_vrms(dataset: str, x: float):
    """True v_rms (t0, v) at position x, from the model saved during modeling.

    Also returns (t0, v_rms) at the interfaces (velocity jumps), useful to mark
    primaries and to predict first-order multiples at (2 t0, v_rms).
    """
    base = ROOT / "data" / "raw" / "synthetic" / dataset / "model_vp"
    if not base.with_suffix(".bin").exists():
        return None
    vp, ax = read_panel(base)            # [nx, nz]
    ix = int(round((x - ax["o2"]) / ax["d2"]))
    ix = min(max(ix, 0), vp.shape[0] - 1)
    v = vp[ix].astype(np.float64)
    dz = ax["d1"]
    dt2 = 2.0 * dz / v                   # two-way time per cell
    t = np.concatenate([[0.0], np.cumsum(dt2)])
    v2t = np.concatenate([[0.0], np.cumsum(v * v * dt2)])
    with np.errstate(invalid="ignore", divide="ignore"):
        vrms = np.sqrt(v2t / t)
    vrms[0] = v[0]
    jumps = np.where(np.abs(np.diff(v)) > 50.0)[0] + 1     # index of the first cell below
    return t, vrms, t[jumps], vrms[jumps]
