<div align="center">

# ZhenTec EEG2SET

**ZhenTecBCI CSV to EEGLAB SET, with explicit format boundaries.**

[English](README.md) · [简体中文](README.zh-CN.md)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MNE-Python](https://img.shields.io/badge/MNE--Python-1.12%20tested-7C3AED)](https://mne.tools/)
[![Tests](https://github.com/mate8585888/zhentec-eeg2set/actions/workflows/tests.yml/badge.svg)](https://github.com/mate8585888/zhentec-eeg2set/actions/workflows/tests.yml)
[![Status: Beta](https://img.shields.io/badge/status-beta-D97706)](#project-status)
[![License: MIT](https://img.shields.io/badge/license-MIT-2F855A)](LICENSE)

A small command-line utility focused on converting supported **ZhenTecBCI headerless CSV recordings** to **EEGLAB `.set`** files, with BDF conversion retained as an additional format option.

</div>

> [!IMPORTANT]
> eeg2set is a research data-conversion utility. It does not perform filtering, re-referencing, artifact rejection, channel interpolation, diagnosis, or clinical validation. Confirm the acquisition format and sampling rate before using converted data in an analysis.

## Why eeg2set?

Raw exports are easy to misinterpret when column roles, units, or event channels are implicit. eeg2set keeps the conversion deliberately narrow and visible:

- Converts supported ZhenTecBCI CSV files without requiring MATLAB.
- Writes 30 named scalp EEG channels with Cap32 coordinates for confirmed NT1 CSVs. Use `--keep-eog` to also retain HEOL and HEOR.
- Refuses an ambiguous 34-column CSV instead of silently applying the wrong NT1 mapping.
- Keeps CSV values of `375000` by default, with explicit options to replace them with `NaN` or zero.
- Extracts state changes from a generic CSV trigger column.
- Recursively converts folders while keeping outputs next to their source files.
- Additionally supports BDF conversion and annotation preservation, outside the primary workflow.

```mermaid
flowchart LR
    A[ZhenTecBCI CSV] --> C[eeg2set]
    B[Additional format: BDF] -.-> C
    C --> D[EEGLAB .set]
    D --> E[Your documented analysis pipeline]
```

## Quick start

### 1. Install version 0.2.2b1

Use Python 3.10 or newer. Open a terminal in the extracted folder containing the wheel.

```bash
python -m pip install --upgrade "./zhentec_eeg2set-0.2.2b1-py3-none-any.whl"
```

If you have the source distribution, run `python -m pip install .` in the folder containing `pyproject.toml` instead.

### 2. Convert a file or folder

```bash
# A confirmed ZhenTec NT1 CSV: use strict NT1 validation
eeg2set convert "recording ZhenTecBCI Data2.csv" --nt1 on

# Recursively scan a folder for supported files
eeg2set convert "D:\data\raw"
```

The output is written next to the source as `SOURCE_NAME_convert.set`.

### 3. Load in EEGLAB

Open EEGLAB and choose **File → Load existing dataset**. Starting with 0.2.2b1, the Python NT1 converter includes 30 Cap32 template positions. Check labels and positions under **Edit → Channel locations**. Generic CSV, trigger and Data1 state channels receive no Cap32 positions.

The template uses the spherical angles of the first 30 electrodes in `ZhenTec-10-20-Cap32.ced`. SET coordinates use the EEGLAB unit sphere with positive axes pointing forward, left and up. MNE Raw uses an equivalent 0.1 m template with positive axes pointing right, forward and up. These template positions cannot replace individual measurements. The legacy MATLAB cleanup utility does not add these coordinates.

## Supported inputs

| Input | Interpretation | Output behavior |
|---|---|---|
| Confirmed NT1 CSV | 34 columns; column 34 is entirely zero | 30 scalp EEG by default, plus 2 EOG with `--keep-eog`. Columns 33–34 are always dropped. |
| Generic CSV | All columns except the last are EEG; the last is a trigger channel | Generic `EEG001 ...` names plus `STI 014` |
| `.bdf` / `.BDF` (additional) | Read by MNE-Python's BDF reader | Channels and annotations are exported to SET |

Folder discovery looks for `*ZhenTecBCI Data1.csv` and `*ZhenTecBCI Data2.csv`. If a matching Data1/Data2 pair exists, Data2 is converted and Data1 is not converted a second time. An unpaired Data1 file is retained for compatibility with exports where Data1 is the primary recording.

Use `--include-data1` only when the paired Data1 file is known to contain state channels associated with Data2.

## Confirmed NT1 layout

The NT1 mapping implemented here is intentionally specific:

| Columns | Meaning in the confirmed layout | Conversion |
|---|---|---|
| 1–30 | Scalp EEG | Kept and named `Fp1 ... O2` |
| 31–32 | `HEOL`, `HEOR` | Dropped by default. Retained as two separate EOG channels with `--keep-eog`. |
| 33 | Per-sample counter in the confirmed export | Dropped |
| 34 | Reserved all-zero column | Validated, then dropped |

The retained channel order is:

```text
Fp1 Fp2 Fz F3 F4 F7 F8 FCz FC3 FC4 FT7 FT8 Cz C3 C4
T3 T4 CPz CP3 CP4 TP7 TP8 Pz P3 P4 T5 T6 Oz O1 O2
```

**Cap32 label correction in 0.2.1b1.** The manufacturer's `csv2mat` functions preserve column order. Both `ZhenTec-10-20-Cap32.ced` and `.locs` assign **28 → Oz, 29 → O1, 30 → O2** (one-based). The Python converter and MATLAB helper now use these labels without swapping signal rows. Check the recording's cap configuration separately. A zero last column alone cannot identify the electrode order.

**Earlier exports.** The 0.2.0 and 0.2.0b1 NT1 mappings reversed the labels for columns 28 and 29. Upgrading leaves existing SET files unchanged. For affected recordings, reconvert the original CSV with a distinct suffix such as `--suffix _cap32` and review any analyses that used the old labels or electrode positions. The MATLAB helper does not repair 30-channel SET files.

### Keep horizontal EOG (optional)

The original 0.2.2b1 release does not include this option. Install the current source with `python -m pip install .` from the repository root. To keep a separate output alongside your existing conversion, run

```bash
eeg2set convert "recording ZhenTecBCI Data2.csv" --nt1 on --keep-eog --suffix _eog --no-overwrite
```

In Python, use `CsvSetConfig(keep_eog=True)`. The flag applies only to CSVs that pass NT1 validation in `auto` or `on` mode. Generic CSV, `--nt1 off` and BDF conversions are unchanged.

HEOL and HEOR follow the 30 scalp channels and use the same scale and sentinel handling as EEG. Any `--include-data1` state channels come last. Only the 30 scalp channels receive Cap32 positions. MNE may warn that it skipped positions for EOG or state channels when reading the SET.

**Skip legacy MATLAB cleanup for these files.** With two Data1 states, the output has 34 channels. If the last state is all zero, the legacy tool can mistake it for an old recording and delete both EOG and state channels.

### NT1 validation modes

| Option | Behavior |
|---|---|
| `--nt1 auto` | Exact 34-column/all-zero-last-column data uses NT1 mapping. An ambiguous 34-column file is rejected. Other column counts use the generic CSV path. |
| `--nt1 on` | Requires the confirmed NT1 structure and fails otherwise. Recommended for known NT1 recordings. |
| `--nt1 off` | Disables NT1 mapping. Use only for a genuinely generic CSV, including a real 33 EEG + trigger layout. |

## CSV values, units, and events

Defaults must match the acquisition that produced the file:

```bash
eeg2set convert data.csv \
  --format zhentec-csv \
  --sfreq 500 \
  --scale 1e-6 \
  --sentinel 375000 \
  --sentinel-mode keep
```

- `--sfreq` defaults to `500` Hz.
- `--scale` defaults to `1e-6`, converting microvolt-like CSV values to volts for MNE.
- As of 0.2.2b1, the CLI and Python `CsvSetConfig` both default to `keep` for CSV. Use `--sentinel-mode nan` to reproduce the previous behavior or `--sentinel-mode zero` to substitute zeros. Replacement matches the exact `--sentinel` value. Check constant channels before analysis.
- In generic CSV mode, each transition to a non-zero trigger value creates an annotation such as `trigger/5`.
- The confirmed NT1 CSV path does not treat its counter/reserved columns as events.

## Additional format: BDF

BDF conversion is retained as an additional compatibility feature and is not part of the primary ZhenTecBCI CSV workflow:

```bash
eeg2set convert recording.bdf
```

Use the following command to verify the exported BDF annotations against the resulting SET:

```bash
eeg2set check-events recording.bdf
```

## Output and overwrite policy

- Output suffix: `_convert` by default.
- Output location: next to the source file.
- Existing output: overwritten by default; use `--no-overwrite` to protect it.
- One failed file does not stop the remaining files in a folder batch, but the command returns a non-zero exit code if any conversion fails.

Run `eeg2set convert --help` for the complete option list.

## Optional legacy SET cleanup

The Python converter needs no cleanup. The MATLAB helper is only for legacy 34-channel recordings or supported legacy 33-channel SET files ending in `HEOL`, `HEOR`, `Trig`.

It requires MATLAB and EEGLAB and **overwrites matching `*_convert.set` files in place**. Back up the files first.

```bat
eeg2set_zhentec_nt1_channels.bat "D:\data" "E:\path\to\eeglab"
```

Alternatively, set the `EEGLAB_ROOT` environment variable before running the BAT file.

## Project status

eeg2set is beta research software. Its automated tests use synthetic data and cover NT1 detection, channel naming, sentinel handling, generic CSV events, folder discovery, CLI defaults, and CSV-to-SET round trips. Real acquisition exports may vary by device and software version; a passing conversion does not establish scientific or clinical validity.

## Development

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

GitHub Actions runs the focused test suite on Python 3.11 for Windows and verifies that source and wheel distributions can be built.

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Never attach identifiable participant data to an issue.

## Citation

Citation metadata is provided in [CITATION.cff](CITATION.cff). GitHub can render it as APA or BibTeX after the repository is published.

## License and author

Copyright © 2026 **Junming Wang** · [1435893987@qq.com](mailto:1435893987@qq.com)

Released under the [MIT License](LICENSE).
