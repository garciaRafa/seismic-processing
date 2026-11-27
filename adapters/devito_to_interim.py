#!/usr/bin/env python3
"""Modeling output (data/raw/synthetic/<ds>) → internal format (data/interim/<ds>).

    python adapters/devito_to_interim.py layered_fs_test
    python adapters/devito_to_interim.py marmousi2_fs_x0-6km --min-fold 20
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from interim import HEADER_DTYPE, write_interim  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset")
    ap.add_argument("--min-fold", type=int, default=1, help="drop edge CDPs with lower fold")
    ap.add_argument("--cdp-spacing", type=float, help="default: rec_spacing / 2")
    args = ap.parse_args()

    raw = ROOT / "data" / "raw" / "synthetic" / args.dataset
    man = yaml.safe_load((raw / "manifest.yaml").read_text())
    nt, dt = int(man["nt"]), float(man["dt"])
    dcdp = args.cdp_spacing or man["config"]["acquisition"]["rec_spacing"] / 2.0

    shots = sorted((raw / "shots").glob("shot_*.json"))
    if not shots:
        sys.exit(f"No shots found in {raw/'shots'}")
    if len(shots) < man["nshots"]:
        print(f"Warning: {len(shots)} of {man['nshots']} shots present")

    # first pass: headers only
    heads, blocks, start = [], [], 0
    for js in shots:
        meta = json.loads(js.read_text())
        i = int(js.stem.split("_")[1])
        gx = np.asarray(meta["gx"], dtype=np.float64)
        sx = float(meta["sx"])
        h = np.zeros(len(gx), dtype=HEADER_DTYPE)
        h["shot"], h["sx"], h["gx"], h["offset"] = i, sx, gx, gx - sx
        h["cdp"] = np.rint(0.5 * (sx + gx) / dcdp).astype(np.int32)
        heads.append(h)
        src_idx = np.arange(start, start + len(gx))
        binf = js.with_suffix(".bin")
        n = len(gx)
        blocks.append((src_idx, lambda f=binf, n=n: np.fromfile(f, dtype="<f4").reshape(n, nt)))
        start += len(gx)

    write_interim(ROOT / "data" / "interim" / args.dataset, nt, dt, np.concatenate(heads),
                  blocks, source="synthetic", cdp_spacing=dcdp,
                  manifest=raw / "manifest.yaml", min_fold=args.min_fold)


if __name__ == "__main__":
    main()
