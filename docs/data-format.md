# Internal format `sp-v1`

All data — synthetic or field — is converted to this format before reaching the C++
code. The processing never knows where the data came from.

An internal dataset is a folder in `data/interim/<dataset>/`:

| File | Contents |
|---|---|
| `header.json` | global metadata (flat JSON, scalar keys only) |
| `traces.bin` | `ntraces × nt` little-endian `float32` samples, trace by trace |
| `headers.bin` | `ntraces` 20-byte records (see below) |
| `cdp_index.bin` | `ncdp` 16-byte records (see below) |
| `manifest.yaml` | copy of the source manifest (provenance) |

Traces are **sorted by (cdp, offset)**, so each CDP gather is a contiguous block.

## `header.json`

```json
{
  "format": "sp-v1",
  "nt": 1001,
  "dt": 0.004,
  "ntraces": 12345,
  "ncdp": 400,
  "cdp_spacing": 12.5,
  "source": "synthetic"
}
```

`dt` in seconds; distances in meters.

## `headers.bin` — per-trace record (20 bytes)

| Field | Type | Description |
|---|---|---|
| `cdp` | int32 | CDP number |
| `shot` | int32 | shot index (or FFID) |
| `sx` | float32 | source x (m) |
| `gx` | float32 | receiver x (m) |
| `offset` | float32 | `gx - sx` (m, signed) |

## `cdp_index.bin` — per-CDP record (16 bytes)

| Field | Type | Description |
|---|---|---|
| `cdp` | int32 | CDP number |
| `ntr` | int32 | number of traces (fold) |
| `first` | int64 | index of the first trace in `traces.bin` |

## Processing outputs (`data/processed/<dataset>/`)

2D panels (semblance, filtered gathers) follow the same pattern: a `float32` `.bin`
with a `.json` next to it describing the axes (`n1, d1, o1` = fast axis; `n2, d2, o2`).
