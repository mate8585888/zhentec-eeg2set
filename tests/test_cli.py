"""Tests for the eeg2set command-line interface."""

import eeg2set.cli as cli
from pathlib import Path


def test_default_arguments():
    args = cli.build_parser().parse_args(["convert"])
    assert args.sfreq == 500.0
    assert args.nt1 == "auto"
    assert args.scale == 1e-6
    assert args.sentinel == 375000.0
    assert args.sentinel_mode == "keep"


def test_nt1_flag_values():
    for value in ("auto", "on", "off"):
        args = cli.build_parser().parse_args(["convert", "--nt1", value])
        assert args.nt1 == value


def test_cli_default_keeps_csv_sentinel_and_allows_explicit_replacement(tmp_path):
    import numpy as np
    from scipy.io import loadmat

    path = tmp_path / "recording.csv"
    csv = np.zeros((10, 34))
    csv[:, 17] = 375000
    np.savetxt(path, csv, delimiter=",")
    for flag, expected in [([], 375000), (["--sentinel-mode", "nan"], np.nan),
                           (["--sentinel-mode", "zero"], 0)]:
        args = cli.build_parser().parse_args(["convert", str(path), *flag])
        assert cli.cmd_convert(args) == 0
        eeg = loadmat(tmp_path / "recording_convert.set", simplify_cells=True)
        np.testing.assert_array_equal(eeg["data"][17], np.full(10, expected))
        assert eeg["chanlocs"][17]["labels"] == "CPz"
        assert eeg["chanlocs"][17]["X"] < 0


def test_detect_format_recognizes_plain_csv_extension():
    assert cli._detect_format(Path("recording.csv"), "bdf") == "zhentec-csv"


def test_dir_argument_collects(tmp_path):
    import numpy as np
    from eeg2set.cli import _collect

    csv = tmp_path / "rec ZhenTecBCI Data2.csv"
    np.savetxt(csv, np.zeros((10, 34)), delimiter=",", fmt="%.1f")
    files = _collect(tmp_path)
    assert csv in files
