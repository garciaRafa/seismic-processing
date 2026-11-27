"""Velocity model builders for the modeling step.

Every model is returned as a ``vp[nx, nz]`` array in m/s, with spacing ``(dx, dz)``
in meters and origin at (0, 0) — x lateral, z pointing down.

Supported types (``model.type`` key in the YAML):

- ``layered`` : flat layers (quick test, no download needed)
- ``segy``    : SEG-Y model (e.g. Marmousi2), with x/z cropping and resampling
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class VelocityModel:
    vp: np.ndarray          # [nx, nz] in m/s
    dx: float               # m
    dz: float               # m
    name: str

    @property
    def shape(self) -> tuple[int, int]:
        return self.vp.shape

    @property
    def extent(self) -> tuple[float, float]:
        nx, nz = self.vp.shape
        return (nx - 1) * self.dx, (nz - 1) * self.dz


def _layered(cfg: dict) -> VelocityModel:
    nx = int(round(cfg["width"] / cfg["dx"])) + 1
    nz = int(round(cfg["depth"] / cfg["dz"])) + 1
    z = np.arange(nz) * cfg["dz"]
    vp = np.empty((nx, nz), dtype=np.float32)
    layers = sorted(cfg["layers"], key=lambda l: l["z_top"])
    for layer in layers:
        vp[:, z >= layer["z_top"]] = layer["vp"]
    return VelocityModel(vp, cfg["dx"], cfg["dz"], cfg.get("name", "layered"))


def _block_mean_slowness(v: np.ndarray, fx: int, fz: int) -> np.ndarray:
    """Resample by an integer factor, averaging slowness (1/v) over blocks.

    Averaging slowness preserves vertical traveltime better than averaging
    velocity and avoids aliasing thin layers.
    """
    nx, nz = (v.shape[0] // fx) * fx, (v.shape[1] // fz) * fz
    s = 1.0 / v[:nx, :nz].astype(np.float64)
    s = s.reshape(nx // fx, fx, nz // fz, fz).mean(axis=(1, 3))
    return (1.0 / s).astype(np.float32)


def _segy(cfg: dict, root: Path) -> VelocityModel:
    import segyio

    path = Path(cfg["path"])
    if not path.is_absolute():
        path = root / path
    if not path.exists():
        raise FileNotFoundError(
            f"Model not found: {path}\n"
            "See data/README.md for where to download Marmousi2."
        )

    with segyio.open(path, "r", ignore_geometry=True) as f:
        v = segyio.tools.collect(f.trace[:]).astype(np.float32)  # [ntraces=x, nsamples=z]

    if v.max() < 10.0:            # file stored in km/s
        v *= 1000.0

    d0 = float(cfg["file_spacing"])          # original spacing (m), e.g. 1.25
    x0, x1 = cfg.get("x_window", [0.0, (v.shape[0] - 1) * d0])
    z1 = cfg.get("z_max", (v.shape[1] - 1) * d0)
    ix0, ix1 = int(round(x0 / d0)), int(round(x1 / d0)) + 1
    iz1 = int(round(z1 / d0)) + 1
    v = v[ix0:ix1, :iz1]

    dx = float(cfg["dx"])
    fac = dx / d0
    if abs(fac - round(fac)) > 1e-6:
        raise ValueError(f"dx={dx} must be an integer multiple of file_spacing={d0}")
    fac = int(round(fac))
    if fac > 1:
        v = _block_mean_slowness(v, fac, fac)

    return VelocityModel(v, dx, dx, cfg.get("name", path.stem))


def build_model(cfg: dict, root: Path) -> VelocityModel:
    kind = cfg["type"]
    if kind == "layered":
        return _layered(cfg)
    if kind == "segy":
        return _segy(cfg, root)
    raise ValueError(f"Unknown model type: {kind}")


def homogeneous_like(model: VelocityModel, v: float) -> VelocityModel:
    """Homogeneous model on the same grid — used to remove the direct wave."""
    return VelocityModel(np.full_like(model.vp, v), model.dx, model.dz, model.name + "_direct")
