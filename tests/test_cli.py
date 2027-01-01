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


def test_keep_eog_cli_and_overwrite(tmp_path, monkeypatch, capsys):
    import numpy as np
    from scipy.io import loadmat

    path = tmp_path / "recording.csv"
    data = np.zeros((10, 34))
    data[:, 30:32] = [375000, -23]
    np.savetxt(path, data, delimiter=",")
    assert cli.build_parser().parse_args(["convert"]).keep_eog is False
    monkeypatch.setattr("sys.argv", ["eeg2set", "convert", str(path)])
    assert cli.main() == 0
    assert "EOG" not in capsys.readouterr().out
    default = tmp_path / "recording_convert.set"
    assert loadmat(default, simplify_cells=True)["nbchan"] == 30

    argv = ["eeg2set", str(path), "--keep-eog", "--nt1", "on", "--suffix", "_eog"]
    monkeypatch.setattr("sys.argv", argv)
    assert cli.main() == 0
    assert "30 EEG + 2 EOG" in capsys.readouterr().out
    out = tmp_path / "recording_eog.set"
    eeg = loadmat(out, simplify_cells=True)
    assert eeg["nbchan"] == 32
    np.testing.assert_array_equal(eeg["data"][30:32], data[:, 30:32].T)
    original = out.read_bytes()
    argv.extend(["--no-overwrite", "--sentinel-mode", "zero"])
    assert cli.main() == 1
    assert out.read_bytes() == original
    argv.remove("--no-overwrite")
    assert cli.main() == 0
    assert not loadmat(out, simplify_cells=True)["data"][30].any()


def test_keep_eog_mixed_batch(tmp_path, monkeypatch):
    import numpy as np
    from scipy.io import loadmat

    bdf_calls = []
    monkeypatch.setattr(cli, "convert_bdf",
                        lambda path, **opts: bdf_calls.append((path, opts)))
    bdf = tmp_path / "test.bdf"
    good = tmp_path / "good.csv"
    generic = tmp_path / "generic.csv"
    bad = tmp_path / "bad.csv"
    np.savetxt(good, np.zeros((10, 34)), delimiter=",")
    np.savetxt(generic, np.zeros((10, 9)), delimiter=",")
    np.savetxt(bad, np.ones((10, 34)), delimiter=",")
    files = [str(good), str(generic), str(bdf)]
    argv = ["eeg2set", "convert", str(bad), *files, "--keep-eog"]
    monkeypatch.setattr("sys.argv", argv)
    assert cli.main() == 1
    assert not (tmp_path / "bad_convert.set").exists()
    assert loadmat(tmp_path / "good_convert.set", simplify_cells=True)["nbchan"] == 32
    assert loadmat(tmp_path / "generic_convert.set", simplify_cells=True)["nbchan"] == 9
    assert bdf_calls == [(bdf, {"suffix": "_convert", "overwrite": True})]
    argv.remove(str(bad))
    assert cli.main() == 0
