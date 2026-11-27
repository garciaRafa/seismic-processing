#!/usr/bin/env python3
"""2D acoustic finite-difference modeling (Devito) — one shot at a time.

Examples
--------
Estimate the cost before running (laptop vs. NPAD)::

    python modeling/run_modeling.py modeling/configs/layered_test.yaml --dry-run

Run all shots locally::

    python modeling/run_modeling.py modeling/configs/layered_test.yaml

Run a block of shots (used by the SLURM job array)::

    python modeling/run_modeling.py cfg.yaml --task-id 3 --shots-per-task 20

Existing shots are skipped, so an interrupted run can be resumed.

Output in ``data/raw/synthetic/<dataset>/``::

    manifest.yaml          configuration + geometry (provenance)
    model_vp.bin/.json     model used (for the true v_rms later)
    shots/shot_00000.bin   float32 [nrec, nt]  (trace by trace)
    shots/shot_00000.json  {"sx": ..., "gx": [...]}
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("DEVITO_LANGUAGE", "openmp")
os.environ.setdefault("DEVITO_LOGGING", "WARNING")

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from models import VelocityModel, build_model, homogeneous_like  # noqa: E402

# Thresholds for recommending NPAD instead of the laptop (8 GB RAM, 4-core i5)
LAPTOP_MAX_HOURS = 2.0
LAPTOP_MAX_MEM_GB = 4.0


# --------------------------------------------------------------------------- geometry
def shot_positions(cfg: dict, model: VelocityModel) -> np.ndarray:
    first, last, step = cfg["src_x"]
    xmax = model.extent[0]
    last = min(last, xmax) if last is not None else xmax
    return np.arange(first, last + 1e-6, step)


def receiver_positions(sx: float, cfg: dict, model: VelocityModel) -> np.ndarray:
    """Spread that follows the shot (split-spread or end-on), clipped to the model."""
    dg, hmax = cfg["rec_spacing"], cfg["max_offset"]
    lo = sx - hmax if cfg.get("split_spread", True) else sx
    hi = sx + hmax
    # receivers on a fixed grid (multiples of dg) → consistent CDPs across shots
    g = np.arange(np.ceil(lo / dg) * dg, hi + 1e-6, dg)
    return g[(g >= 0.0) & (g <= model.extent[0])]


def crop_window(sx: float, gx: np.ndarray, model: VelocityModel, pad: float) -> tuple[int, int]:
    """Indices [i0, i1) of the lateral model window used for this shot."""
    x0 = max(0.0, min(sx, gx.min()) - pad)
    x1 = min(model.extent[0], max(sx, gx.max()) + pad)
    return int(np.floor(x0 / model.dx)), int(np.ceil(x1 / model.dx)) + 1


# --------------------------------------------------------------------------- cost
def estimate(cfg: dict, model: VelocityModel, shots: np.ndarray) -> dict:
    sim, acq = cfg["simulation"], cfg["acquisition"]
    vmax = float(model.vp.max())
    # approximate Devito CFL (2D acoustic, 2nd order in time)
    dt = 0.38 * min(model.dx, model.dz) / vmax
    nt = int(np.ceil(sim["t_max"] / dt)) + 1
    nbl = sim["nbl"]
    pts = 0
    max_pts = 0
    for sx in shots:
        gx = receiver_positions(sx, acq, model)
        if sim.get("aperture_crop", True):
            i0, i1 = crop_window(sx, gx, model, sim.get("crop_pad", 500.0))
            nx = i1 - i0
        else:
            nx = model.shape[0]
        p = (nx + 2 * nbl) * (model.shape[1] + 2 * nbl)
        pts += p
        max_pts = max(max_pts, p)
    factor = 2 if sim.get("remove_direct", False) else 1
    updates = pts * nt * factor
    thr = cfg.get("compute", {}).get("assumed_gpts_per_s", 0.15) * 1e9
    nrec_max = max(len(receiver_positions(sx, acq, model)) for sx in shots)
    nt_out = int(round(sim["t_max"] / sim["dt_out"])) + 1
    # u (3 time levels) + vp + damp + fine-sampled receiver data
    mem = (5 * max_pts + nt * nrec_max) * 4
    out = len(shots) * nrec_max * nt_out * 4
    return dict(dt_ms=dt * 1e3, nt=nt, nshots=len(shots), grid_max=max_pts,
                updates=updates, hours=updates / thr / 3600, mem_gb=mem / 1e9,
                output_gb=out / 1e9)


def print_estimate(e: dict, model: VelocityModel) -> None:
    print(f"Model: {model.shape[0]} x {model.shape[1]} points "
          f"(dx={model.dx} m, {model.extent[0]/1e3:.2f} x {model.extent[1]/1e3:.2f} km)")
    print(f"Shots: {e['nshots']}  |  dt ~ {e['dt_ms']:.3f} ms  |  nt ~ {e['nt']}")
    print(f"Largest grid per shot (with absorbing layer): {e['grid_max']:,} points")
    print(f"Total updates: {e['updates']:.2e}")
    print(f"Memory per process: ~{e['mem_gb']:.2f} GB  |  Output: ~{e['output_gb']:.2f} GB")
    print(f"Estimated time (serial, at the configured rate): ~{e['hours']:.2f} h")
    if e["hours"] > LAPTOP_MAX_HOURS or e["mem_gb"] > LAPTOP_MAX_MEM_GB:
        print(">> Recommendation: run on NPAD (pipelines/npad/modeling_array.slurm)")
    else:
        print(">> Recommendation: feasible on the laptop")


# --------------------------------------------------------------------------- modeling
def model_shot(model: VelocityModel, sx: float, gx: np.ndarray, cfg: dict) -> np.ndarray:
    """Return the seismogram [nrec, nt_out] of one shot."""
    from examples.seismic import AcquisitionGeometry, Model
    from examples.seismic.acoustic import AcousticWaveSolver

    sim, acq = cfg["simulation"], cfg["acquisition"]
    so, nbl = sim["space_order"], sim["nbl"]

    if sim.get("aperture_crop", True):
        i0, i1 = crop_window(sx, gx, model, sim.get("crop_pad", 500.0))
    else:
        i0, i1 = 0, model.shape[0]
    vp = model.vp[i0:i1] / 1000.0                     # Devito uses km/s
    origin = (i0 * model.dx, 0.0)

    dm = Model(vp=vp, origin=origin, shape=vp.shape, spacing=(model.dx, model.dz),
               space_order=so, nbl=nbl, bcs="damp", fs=sim["free_surface"])

    src = np.array([[sx, acq["src_depth"]]])
    rec = np.column_stack([gx, np.full_like(gx, acq["rec_depth"])])
    geom = AcquisitionGeometry(dm, rec, src, t0=0.0, tn=sim["t_max"] * 1e3,
                               f0=sim["f0"] / 1e3, src_type="Ricker")
    solver = AcousticWaveSolver(dm, geom, space_order=so)
    d, _, _ = solver.forward()

    # Devito's Ricker is delayed by 1/f0: shift it back to zero phase
    t_fine = d.time_values / 1e3                       # s
    t_shift = geom.src.time_values[np.argmax(geom.src.data[:, 0])] / 1e3
    nt_out = int(round(sim["t_max"] / sim["dt_out"])) + 1
    t_out = np.arange(nt_out) * sim["dt_out"]
    data = d.data  # [nt_fine, nrec]
    out = np.empty((len(gx), nt_out), dtype=np.float32)
    for j in range(len(gx)):
        out[j] = np.interp(t_out + t_shift, t_fine, data[:, j], right=0.0)
    return out


def write_panel(path: Path, arr: np.ndarray, **axes) -> None:
    arr.astype("<f4").tofile(path.with_suffix(".bin"))
    path.with_suffix(".json").write_text(json.dumps(axes, indent=2))


def write_manifest(out: Path, cfg: dict, model: VelocityModel, shots: np.ndarray) -> None:
    man = out / "manifest.yaml"
    if man.exists():
        return
    info = {
        "dataset": cfg["dataset"],
        "source": "synthetic",
        "generator": "modeling/run_modeling.py (Devito, 2D acoustic)",
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model_shape": list(model.shape),
        "model_spacing": [model.dx, model.dz],
        "nshots": int(len(shots)),
        "src_x": [float(shots[0]), float(shots[-1]),
                  float(shots[1] - shots[0]) if len(shots) > 1 else 0.0],
        "nt": int(round(cfg["simulation"]["t_max"] / cfg["simulation"]["dt_out"])) + 1,
        "dt": cfg["simulation"]["dt_out"],
        "config": cfg,
    }
    tmp = man.with_suffix(".tmp")
    tmp.write_text(yaml.safe_dump(info, sort_keys=False, allow_unicode=True))
    os.replace(tmp, man)
    write_panel(out / "model_vp", model.vp, n1=model.shape[1], d1=model.dz, o1=0.0,
                n2=model.shape[0], d2=model.dx, o2=0.0, label1="z (m)",
                label2="x (m)", units="m/s")


def select_shots(n: int, args) -> range:
    task = args.task_id
    if task is None and "SLURM_ARRAY_TASK_ID" in os.environ:
        task = int(os.environ["SLURM_ARRAY_TASK_ID"])
    if args.shots:
        a, b = (int(s) if s else None for s in args.shots.split(":"))
        return range(a or 0, min(b if b is not None else n, n))
    if task is not None:
        a = task * args.shots_per_task
        return range(a, min(a + args.shots_per_task, n))
    return range(n)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", type=Path)
    ap.add_argument("--dry-run", action="store_true", help="only estimate the cost and exit")
    ap.add_argument("--shots", help="index range, e.g. 0:10")
    ap.add_argument("--task-id", type=int, help="block index (job array)")
    ap.add_argument("--shots-per-task", type=int, default=10)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="override the YAML, e.g. --set simulation.free_surface=false "
                         "--set dataset=layered_nofs_test")
    args = ap.parse_args()

    cfg = yaml.safe_load(args.config.read_text())
    for item in args.set:
        key, val = item.split("=", 1)
        node = cfg
        *path, last = key.split(".")
        for k in path:
            node = node[k]
        node[last] = yaml.safe_load(val)
    model = build_model(cfg["model"], ROOT)
    shots = shot_positions(cfg["acquisition"], model)

    est = estimate(cfg, model, shots)
    print_estimate(est, model)
    if args.dry_run:
        return

    out = ROOT / "data" / "raw" / "synthetic" / cfg["dataset"]
    (out / "shots").mkdir(parents=True, exist_ok=True)
    write_manifest(out, cfg, model, shots)

    sim = cfg["simulation"]
    water = homogeneous_like(model, sim.get("water_velocity", 1500.0)) if sim.get("remove_direct") else None

    sel = select_shots(len(shots), args)
    print(f"Running shots {sel.start}..{sel.stop - 1} of {len(shots)}")
    for i in sel:
        f = out / "shots" / f"shot_{i:05d}.bin"
        if f.exists() and not args.overwrite:
            continue
        sx = float(shots[i])
        gx = receiver_positions(sx, cfg["acquisition"], model)
        t = time.time()
        d = model_shot(model, sx, gx, cfg)
        if water is not None:
            d -= model_shot(water, sx, gx, cfg)
        d.astype("<f4").tofile(f)
        f.with_suffix(".json").write_text(json.dumps({"sx": sx, "gx": gx.tolist()}))
        print(f"  shot {i:5d}  sx={sx:8.1f} m  nrec={len(gx):4d}  {time.time() - t:6.1f} s", flush=True)


if __name__ == "__main__":
    main()
