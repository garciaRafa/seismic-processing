# data/

The contents of this folder are **not tracked by git** (except the folder structure
and `manifest.yaml` files). Everything here can be rebuilt with the repository scripts.

```
data/
├── models/              # input models (e.g. models/marmousi2/MODEL_P-WAVE_VELOCITY_1.25m.segy)
├── raw/
│   ├── synthetic/<ds>/  # modeling output: shots/*.bin + manifest.yaml
│   └── real/<ds>/       # original SEG-Y + manifest.yaml (written by hand)
├── interim/<ds>/        # internal sp-v1 format (see docs/data-format.md)
└── processed/<ds>/      # processing outputs: semblance, filtered data, picks
```

## Naming convention

`<model>_<variant>_<window>` — e.g. `marmousi2_fs_x0-6km`, `marmousi2_nofs_x0-6km`, `layered_fs_test`.

- `fs` = free surface (includes surface-related multiples)
- `nofs` = absorbing top (reference without surface-related multiples)

## Marmousi2

Download the P-wave velocity model (SEG-Y, 1.25 m) from the SEG Wiki open data page
(Marmousi2 / AGL – University of Houston) and place it in `data/models/marmousi2/`.
The exact path is set in `modeling/configs/marmousi2_*.yaml`.

## Field data

Create `data/raw/real/<ds>/` with the SEG-Y file and a `manifest.yaml` describing its
origin, then run `adapters/segy_to_interim.py`.
