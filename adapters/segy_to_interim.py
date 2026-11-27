#!/usr/bin/env python3
"""Field data in SEG-Y (data/raw/real/<ds>) → internal format (data/interim/<ds>).

    python adapters/segy_to_interim.py my_survey line01.sgy --cdp-spacing 12.5

Reads CDP, coordinates and offset from the trace headers (applying the coordinate
scalar). If the CDP field is empty, it is computed from the midpoint using
``--cdp-spacing``.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from interim import HEADER_DTYPE, write_interim  # noqa: E402

CHUNK = 20000  # traces per read block (bounds memory)


def main() -> None:
    import segyio
    from segyio import TraceField as TF

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset")
    ap.add_argument("segy", help="file inside data/raw/real/<dataset>/")
    ap.add_argument("--cdp-spacing", type=float, required=True)
    ap.add_argument("--recompute-cdp", action="store_true", help="ignore the CDP header field")
    ap.add_argument("--min-fold", type=int, default=1)
    args = ap.parse_args()

    raw = ROOT / "data" / "raw" / "real" / args.dataset
    path = raw / args.segy
    with segyio.open(path, "r", ignore_geometry=True) as f:
        n, nt = f.tracecount, len(f.samples)
        dt = segyio.tools.dt(f) / 1e6
        scal = f.attributes(TF.SourceGroupScalar)[:].astype(np.float64)
        scal = np.where(scal < 0, -1.0 / scal, np.where(scal == 0, 1.0, scal))
        sx = f.attributes(TF.SourceX)[:] * scal
        gx = f.attributes(TF.GroupX)[:] * scal
        h = np.zeros(n, dtype=HEADER_DTYPE)
        h["shot"] = f.attributes(TF.FieldRecord)[:]
        h["sx"], h["gx"] = sx, gx
        off = f.attributes(TF.offset)[:].astype(np.float64)
        h["offset"] = np.where(off != 0, off, gx - sx)
        cdp = f.attributes(TF.CDP)[:]
        if args.recompute_cdp or not cdp.any():
            cdp = np.rint(0.5 * (sx + gx) / args.cdp_spacing)
        h["cdp"] = cdp

        blocks = []
        for a in range(0, n, CHUNK):
            b = min(a + CHUNK, n)
            blocks.append((np.arange(a, b),
                           lambda a=a, b=b: segyio.tools.collect(f.trace[a:b]).astype("<f4")))

        write_interim(ROOT / "data" / "interim" / args.dataset, nt, dt, h, blocks,
                      source="real", cdp_spacing=args.cdp_spacing,
                      manifest=raw / "manifest.yaml", min_fold=args.min_fold)


if __name__ == "__main__":
    main()
