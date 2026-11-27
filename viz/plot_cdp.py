#!/usr/bin/env python3
"""CDP gather and semblance panel side by side.

    python viz/plot_cdp.py layered_fs_test 160
    python viz/plot_cdp.py layered_fs_test 160 --compare layered_nofs_test

For synthetic data, overlays the true v_rms (line), the primaries at the
interfaces (circles) and the predicted first-order multiples at (2·t0, v_rms) (x).
Figure saved to figures/<dataset>_cdp<N>.png
"""
from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from common import ROOT, cdp_gather, read_panel, true_vrms


def plot_one(axg, axs, ds: str, cdp: int, clip: float):
    g, hd, h = cdp_gather(ROOT / "data" / "interim" / ds, cdp)
    tmax = (h["nt"] - 1) * h["dt"]
    off = hd["offset"]
    lim = clip * np.percentile(np.abs(g), 99) or 1.0
    axg.imshow(g.T, aspect="auto", cmap="gray_r", vmin=-lim, vmax=lim,
               extent=[off.min(), off.max(), tmax, 0])
    axg.set(title=f"{ds}\nCDP {cdp} (fold {len(off)})", xlabel="offset (m)", ylabel="t (s)")

    base = ROOT / "data" / "processed" / ds / "semblance" / f"cdp_{cdp:05d}"
    s, ax = read_panel(base)                     # [nv, nt]
    v = ax["o2"] + ax["d2"] * np.arange(ax["n2"])
    axs.imshow(s.T, aspect="auto", cmap="turbo", vmin=0, vmax=max(s.max(), 1e-6),
               extent=[v[0], v[-1], tmax, 0])
    axs.set(title="semblance", xlabel="v (m/s)")

    x_cdp = float(np.mean(0.5 * (hd["sx"] + hd["gx"])))
    tv = true_vrms(ds, x_cdp)
    if tv is not None:
        t, vr, ti, vi = tv
        m = t <= tmax
        axs.plot(vr[m], t[m], "w-", lw=1, label="true v_rms")
        axs.plot(vi, ti, "wo", mfc="none", ms=8, label="primaries")
        k = 2 * ti <= tmax
        axs.plot(vi[k], 2 * ti[k], "wx", ms=8, mew=2, label="1st-order multiple (2·t0)")
        axs.set_xlim(v[0], v[-1])
        axs.legend(loc="lower left", fontsize=7, facecolor="k", labelcolor="w", framealpha=0.5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("cdp", type=int)
    ap.add_argument("--compare", help="second dataset (e.g. the no-free-surface variant)")
    ap.add_argument("--clip", type=float, default=0.5)
    a = ap.parse_args()

    dss = [a.dataset] + ([a.compare] if a.compare else [])
    fig, axes = plt.subplots(1, 2 * len(dss), figsize=(5.5 * len(dss) * 1.6, 6.5), sharey=True)
    for k, ds in enumerate(dss):
        plot_one(axes[2 * k], axes[2 * k + 1], ds, a.cdp, a.clip)
    fig.tight_layout()
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    name = "_vs_".join(dss) + f"_cdp{a.cdp}.png"
    fig.savefig(out / name, dpi=130)
    print(out / name)


if __name__ == "__main__":
    main()
