# seismic-processing

2D seismic processing in C++ on **synthetic** data (finite-difference modeling with
Devito) or **field** data (SEG-Y), focused on filtering (FK, Radon), velocity
analysis (semblance) and automatic velocity picking with metaheuristics.

```
data source                          internal format            processing (C++)
───────────                          ───────────────            ────────────────
modeling/ (Devito) ─┐
                    ├─ adapters/ ─→ data/interim/<ds>  ─→  cpp/apps/sp_*  ─→ data/processed/<ds>
field SEG-Y ────────┘               (sp-v1, CDP-sorted)                          │
                                                                          viz/ (figures)
```

The C++ code only sees the internal format (`docs/data-format.md`), so changing the
data source does not change anything in the processing.

## Layout

| Folder | Contents |
|---|---|
| `data/` | data (not tracked): `models/`, `raw/{synthetic,real}/`, `interim/`, `processed/` |
| `modeling/` | 2D acoustic modeling (Devito) + YAML configs |
| `adapters/` | Devito/SEG-Y → internal `sp-v1` format |
| `cpp/` | `sp_core` library and `sp_*` executables |
| `pipelines/` | ready-made workflows (`local_test.sh`) and SLURM jobs for NPAD |
| `viz/` | figures (model, CDP gather, semblance) |
| `docs/` | data format specification |

## Installation (Ubuntu)

```bash
sudo apt install build-essential cmake libfftw3-dev
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Quick test (laptop)

```bash
bash pipelines/local_test.sh
```

Models the layered test case **with** and **without** a free surface, converts it,
computes the semblance in C++ and saves
`figures/layered_fs_test_vs_layered_nofs_test_cdp120.png`, overlaying the true
v_rms, the primaries and the predicted first-order multiples at (2·t0, v_rms).

## Laptop vs. NPAD

Estimate the cost before any modeling run:

```bash
python modeling/run_modeling.py modeling/configs/marmousi2_window.yaml --dry-run
```

The script recommends laptop or NPAD (threshold: ~2 h or ~4 GB). Rule of thumb:

| Task | Where |
|---|---|
| Layered model, small Marmousi2 windows, semblance, per-CDP filters | laptop |
| Full Marmousi2, both variants (fs/nofs), parameter sweeps | NPAD |
| Metaheuristic picking over all CDPs, multiple seeds | NPAD |

On NPAD, modeling runs as a job array (one block of shots per task):

```bash
sbatch --array=0-64 pipelines/npad/modeling_array.slurm modeling/configs/marmousi2_full.yaml
```

Shots that already exist are skipped, so failed tasks can simply be resubmitted.

## Marmousi2

1. Download the P-wave velocity model (SEG-Y, 1.25 m) into `data/models/marmousi2/`.
2. Inspect the model and its lateral variation to choose a continuous window:
   `python viz/plot_model.py modeling/configs/marmousi2_window.yaml --full`
3. Adjust `x_window` and `src_x` in `marmousi2_window.yaml`, run `--dry-run`, then model.
4. Also generate the variant without surface multiples:
   `--set simulation.free_surface=false --set dataset=marmousi2_nofs_x0-6km`

## C++ executables

| Program | Purpose |
|---|---|
| `sp_info <ds>` | dataset summary (nt, dt, CDPs, fold) |
| `sp_semblance --in <ds> --cdp N` | semblance panel (OpenMP) |

## Roadmap

- [x] Layout, internal format, Devito modeling (fs/nofs), adapters
- [x] C++ semblance + visualization with true v_rms
- [ ] NMO / inverse NMO, mute, AGC, band-pass
- [ ] FK filter
- [ ] Parabolic Radon (LS and high-resolution) with pick-guided mute
- [ ] Automatic picking (port of the metaheuristics) + multiple prediction (2·t0, t_i + t_j)
- [ ] Loop: picking → demultiple → semblance → picking
- [ ] Metrics against the no-free-surface reference and the true v_rms
