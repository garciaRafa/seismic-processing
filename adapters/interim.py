"""Reading/writing the internal sp-v1 format (see docs/data-format.md).

Adapters only need to provide:
  - a structured array of headers (``HEADER_DTYPE``), one record per trace;
  - a function that returns the traces of a source "block" (shot, file chunk...).

Writing goes through a memmap, so memory is bounded by the largest source block —
important on an 8 GB laptop.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

HEADER_DTYPE = np.dtype([("cdp", "<i4"), ("shot", "<i4"), ("sx", "<f4"),
                         ("gx", "<f4"), ("offset", "<f4")])
INDEX_DTYPE = np.dtype([("cdp", "<i4"), ("ntr", "<i4"), ("first", "<i8")])
assert HEADER_DTYPE.itemsize == 20 and INDEX_DTYPE.itemsize == 16


def write_interim(out: Path, nt: int, dt: float, headers: np.ndarray,
                  blocks: Iterable[tuple[np.ndarray, Callable[[], np.ndarray]]],
                  source: str, cdp_spacing: float, manifest: Path | None = None,
                  min_fold: int = 1) -> None:
    """Write an sp-v1 dataset.

    ``headers``  : headers of all traces, in source order
    ``blocks``   : iterable of (source_indices, function_returning_traces[n, nt])
    """
    out.mkdir(parents=True, exist_ok=True)

    # drop low-fold CDPs (edges)
    cdps, counts = np.unique(headers["cdp"], return_counts=True)
    keep_cdp = cdps[counts >= min_fold]
    keep = np.isin(headers["cdp"], keep_cdp)

    order = np.lexsort((headers["offset"], headers["cdp"]))   # (cdp, offset)
    order = order[keep[order]]
    dest = np.full(len(headers), -1, dtype=np.int64)          # source → final position
    dest[order] = np.arange(len(order))

    sorted_h = headers[order]
    sorted_h.tofile(out / "headers.bin")

    mm = np.memmap(out / "traces.bin", dtype="<f4", mode="w+", shape=(len(order), nt))
    for src_idx, read in blocks:
        d = dest[src_idx]
        ok = d >= 0
        if ok.any():
            mm[d[ok]] = read()[ok]
    mm.flush()
    del mm

    ucdp, first, ntr = np.unique(sorted_h["cdp"], return_index=True, return_counts=True)
    idx = np.zeros(len(ucdp), dtype=INDEX_DTYPE)
    idx["cdp"], idx["ntr"], idx["first"] = ucdp, ntr, first
    idx.tofile(out / "cdp_index.bin")

    header = {"format": "sp-v1", "nt": int(nt), "dt": float(dt),
              "ntraces": int(len(order)), "ncdp": int(len(ucdp)),
              "cdp_spacing": float(cdp_spacing), "source": source}
    (out / "header.json").write_text(json.dumps(header, indent=2))
    if manifest is not None and manifest.exists():
        shutil.copy(manifest, out / "manifest.yaml")

    print(f"{out}: {len(order)} traces, {len(ucdp)} CDPs "
          f"(fold {ntr.min()}–{ntr.max()}), nt={nt}, dt={dt*1e3:.1f} ms")


def read_interim(path: Path):
    """Quick Python reader (visualization / validation)."""
    h = json.loads((path / "header.json").read_text())
    tr = np.memmap(path / "traces.bin", dtype="<f4", mode="r", shape=(h["ntraces"], h["nt"]))
    hd = np.fromfile(path / "headers.bin", dtype=HEADER_DTYPE)
    idx = np.fromfile(path / "cdp_index.bin", dtype=INDEX_DTYPE)
    return h, tr, hd, idx


def cdp_gather(path: Path, cdp: int):
    h, tr, hd, idx = read_interim(path)
    row = idx[idx["cdp"] == cdp]
    if len(row) == 0:
        raise KeyError(f"CDP {cdp} does not exist (range {idx['cdp'].min()}–{idx['cdp'].max()})")
    a, n = int(row["first"][0]), int(row["ntr"][0])
    return np.asarray(tr[a:a + n]), hd[a:a + n], h
