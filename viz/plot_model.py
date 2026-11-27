#!/usr/bin/env python3
"""Plot a velocity model — use it to choose x_window in Marmousi2.

    python viz/plot_model.py modeling/configs/marmousi2_window.yaml
    python viz/plot_model.py modeling/configs/marmousi2_window.yaml --full   # ignores x_window

Also plots the lateral slowness variation (500 m moving window):
low values = more continuous layers.
"""
from __future__ import annotations

import argparse
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml
from common import ROOT

sys.path.insert(0, str(ROOT / "modeling"))
from models import build_model  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()

    cfg = yaml.safe_load(open(a.config))
    mcfg = cfg["model"]
    if a.full:
        mcfg.pop("x_window", None)
    m = build_model(mcfg, ROOT)
    W, H = m.extent

    # lateral roughness: mean |d(1/v)/dx| smoothed over 500 m windows
    s = 1.0 / m.vp.astype(np.float64)
    grad = np.abs(np.diff(s, axis=0)).mean(axis=1)
    w = max(1, int(500 / m.dx))
    rough = np.convolve(grad, np.ones(w) / w, mode="same")

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 6.5), sharex=True,
                                 gridspec_kw={"height_ratios": [3, 1]})
    im = a1.imshow(m.vp.T, aspect="auto", cmap="jet", extent=[0, W, H, 0])
    fig.colorbar(im, ax=a1, label="vp (m/s)", pad=0.01)
    a1.set(ylabel="z (m)", title=f"{m.name}  ({m.shape[0]}x{m.shape[1]}, dx={m.dx} m)")
    a2.plot(np.arange(len(rough)) * m.dx + m.dx / 2, rough)
    a2.set(xlabel="x (m)", ylabel="lateral variation")
    fig.tight_layout()
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    f = out / f"model_{m.name}{'_full' if a.full else ''}.png"
    fig.savefig(f, dpi=120)
    print(f)


if __name__ == "__main__":
    main()
