"""Tests for ZhenTec CSV -> EEGLAB .set conversion."""

import numpy as np
import pytest

from eeg2set.converters import (
    CsvSetConfig,
    _annotations_from_stim,
    _detect_nt1,
    build_raw_from_csv,
    convert_csv,
    find_csv_files,
)


def _write_csv(tmp_path, data, name="data.csv"):
    p = tmp_path / name
    np.savetxt(p, data, delimiter=",", fmt="%.10g")
    return p


def _make_nt1_data(n=2000, seed=0):
    """NT1 结构：34 列 = 32 数据通道 + 计数器列 + 全零列。"""
    rng = np.random.default_rng(seed)
    eeg = rng.normal(0, 1000, size=(n, 32))
    counter = np.arange(1, n + 1, dtype=float).reshape(-1, 1)
    zero = np.zeros((n, 1))
    return np.hstack([eeg, counter, zero])


def _make_generic_data(n=2000, seed=1, last_col=None):
    """通用结构：若干 EEG 列 + 1 个 trigger 列。"""
    rng = np.random.default_rng(seed)
    eeg = rng.normal(0, 1000, size=(n, 8))
    last = rng.integers(0, 2, size=(n, 1)) if last_col is None else last_col
    return np.hstack([eeg, last])


# ---------------------------------------------------------------- _detect_nt1


def test_detect_nt1_recognizes_34col_zero_last():
    assert _detect_nt1(_make_nt1_data()) is True


def test_detect_nt1_rejects_nonzero_last():
    data = _make_nt1_data()
    data[-1, -1] = 1.0
    assert _detect_nt1(data) is False


def test_detect_nt1_rejects_wrong_cols():
    assert _detect_nt1(_make_generic_data()) is False


# ------------------------------------------------------------ build_raw_from_csv


def test_build_raw_nt1_auto_outputs_30_channels(tmp_path):
    p = _write_csv(tmp_path, _make_nt1_data())
    raw = build_raw_from_csv(p)
    assert raw.info["sfreq"] == 500.0
    assert len(raw.ch_names) == 30
    # Manufacturer's Cap32 table, numbered from CSV column 1.
    assert raw.ch_names == (
        "Fp1 Fp2 Fz F3 F4 F7 F8 FCz FC3 FC4 FT7 FT8 Cz C3 C4 "
        "T3 T4 CPz CP3 CP4 TP7 TP8 Pz P3 P4 T5 T6 Oz O1 O2"
    ).split()
    assert len(raw.annotations) == 0
    pos = raw.get_montage().get_positions()["ch_pos"]
    assert list(pos) == raw.ch_names
    assert pos["O1"][0] < 0 < pos["O2"][0]
    np.testing.assert_allclose(pos["Cz"], [0, 0, 0.1], atol=1e-14)


def test_build_raw_nt1_off_keeps_generic_naming(tmp_path):
    p = _write_csv(tmp_path, _make_nt1_data())
    raw = build_raw_from_csv(p, config=CsvSetConfig(zhentec_nt1="off"))
    assert len(raw.ch_names) == 34  # 33 EEG + 1 stim
    assert raw.ch_names[0] == "EEG001"
    assert raw.ch_names[-1] == "STI 014"
    assert raw.get_montage() is None


def test_build_raw_nt1_on_rejects_bad_structure(tmp_path):
    p = _write_csv(tmp_path, _make_generic_data())
    with pytest.raises(ValueError):
        build_raw_from_csv(p, config=CsvSetConfig(zhentec_nt1="on"))


def test_build_raw_nt1_auto_rejects_34col_nonzero_reserved_column(tmp_path):
    data = _make_nt1_data()
    data[-1, -1] = 1.0
    p = _write_csv(tmp_path, data)

    with pytest.raises(ValueError, match="--nt1 off"):
        build_raw_from_csv(p)


def test_build_raw_nt1_off_allows_generic_34col_csv(tmp_path):
    data = _make_nt1_data()
    data[-1, -1] = 1.0
    p = _write_csv(tmp_path, data)

    raw = build_raw_from_csv(p, config=CsvSetConfig(zhentec_nt1="off"))

    assert len(raw.ch_names) == 34
    assert raw.ch_names[-1] == "STI 014"


def test_build_raw_invalid_nt1_value(tmp_path):
    p = _write_csv(tmp_path, _make_nt1_data())
    with pytest.raises(ValueError):
        build_raw_from_csv(p, config=CsvSetConfig(zhentec_nt1="bogus"))


def test_build_raw_scale_applied(tmp_path):
    p = _write_csv(tmp_path, _make_nt1_data())
    raw = build_raw_from_csv(p)
    first_sample = raw.get_data()[0, 0]
    np.testing.assert_allclose(first_sample, _make_nt1_data()[0, 0] * 1e-6)


# ------------------------------------------------------------------- sentinel


def test_sentinel_replaced_with_nan(tmp_path):
    data = _make_nt1_data()
    data[10, 0] = 375000.0
    p = _write_csv(tmp_path, data)
    raw = build_raw_from_csv(p, config=CsvSetConfig(sentinel_mode="nan"))
    assert np.isnan(raw.get_data()[0, 10])
    assert np.isfinite(raw.get_data()[0, 11])


def test_sentinel_mode_zero(tmp_path):
    data = _make_nt1_data()
    data[10, 0] = 375000.0
    p = _write_csv(tmp_path, data)
    raw = build_raw_from_csv(p, config=CsvSetConfig(sentinel_mode="zero"))
    assert raw.get_data()[0, 10] == 0.0


def test_sentinel_mode_keep_keeps_value(tmp_path):
    data = _make_nt1_data()
    data[10, 0] = 375000.0
    p = _write_csv(tmp_path, data)
    raw = build_raw_from_csv(p, config=CsvSetConfig(sentinel_mode="keep"))
    assert raw.get_data()[0, 10] == 375000.0 * 1e-6


# --------------------------------------------------------------------- events


def test_annotations_from_stim():
    stim = np.array([0, 0, 5, 5, 5, 0, 3, 3, 0])
    ann = _annotations_from_stim(stim, sfreq=500.0)
    assert list(ann.description) == ["trigger/5", "trigger/3"]
    np.testing.assert_allclose(ann.onset, [2 / 500, 6 / 500])


def test_generic_csv_generates_events(tmp_path):
    stim = np.zeros(1000)
    stim[100] = 2
    stim[500] = 4
    data = _make_generic_data(n=1000, last_col=stim.reshape(-1, 1))
    p = _write_csv(tmp_path, data)
    raw = build_raw_from_csv(p, config=CsvSetConfig(zhentec_nt1="off"))
    assert list(raw.annotations.description) == ["trigger/2", "trigger/4"]


# --------------------------------------------------------------- convert_csv


@pytest.mark.parametrize("mode", ["auto", "on"])
def test_nt1_set_cap32_locations_and_original_samples(tmp_path, mode):
    from scipy.io import loadmat

    data = _make_nt1_data(n=32)
    data[:, 17] = 375000
    data[0, 28] = -375000
    p = _write_csv(tmp_path, data)
    out = convert_csv(p, config=CsvSetConfig(zhentec_nt1=mode))
    eeg = loadmat(out, simplify_cells=True)
    expected = np.loadtxt(p, delimiter=",")[:, :30].T.astype("float32")
    np.testing.assert_array_equal(eeg["data"], expected)
    locs = eeg["chanlocs"]
    xyz = np.array([[loc[k] for k in "XYZ"] for loc in locs])
    np.testing.assert_allclose(np.linalg.norm(xyz, axis=1), 1, atol=1e-12)
    np.testing.assert_allclose(xyz[12], [0, 0, 1], atol=1e-12)
    assert xyz[0, 0] > 0 and xyz[0, 1] > 0
    assert xyz[28, 1] > 0 > xyz[29, 1]
    assert [loc["labels"] for loc in locs[-3:]] == ["Oz", "O1", "O2"]
    np.testing.assert_allclose([loc["sph_theta"] for loc in locs[-3:]], [-180, 162, -162])
    np.testing.assert_allclose([loc["theta"] for loc in locs[-3:]], [180, -162, 162])
    np.testing.assert_allclose([loc["radius"] for loc in locs[-3:]], 92 / 180)
    with pytest.raises(FileExistsError):
        convert_csv(p, overwrite=False)


def test_nt1_data1_states_have_no_cap_coordinates(tmp_path):
    from scipy.io import loadmat

    p = _write_csv(tmp_path, _make_nt1_data(n=12), "test Data2.csv")
    _write_csv(tmp_path, np.ones((3, 2)), "test Data1.csv")
    locs = loadmat(convert_csv(p, config=CsvSetConfig(include_data1=True)),
                   simplify_cells=True)["chanlocs"]
    assert locs[29]["labels"] == "O2" and locs[29]["Y"] < 0
    assert [loc["labels"] for loc in locs[30:]] == ["STATE001", "STATE002"]
    for loc in locs[30:]:
        assert all(np.size(loc[k]) == 0 or np.isnan(loc[k]) for k in "XYZ")


@pytest.mark.parametrize("mode", ["auto", "on"])
def test_convert_csv_roundtrip(tmp_path, mode):
    import mne

    data = _make_nt1_data()
    p = _write_csv(tmp_path, data, name="rec ZhenTecBCI Data2.csv")
    out = tmp_path / "out.set"
    result = convert_csv(p, out_path=out, config=CsvSetConfig(zhentec_nt1=mode))
    assert result == out
    assert out.exists()

    raw = mne.io.read_raw_eeglab(str(out), preload=False)
    assert raw.info["sfreq"] == 500.0
    assert len(raw.ch_names) == 30
    assert raw.ch_names[0] == "Fp1"
    assert raw.ch_names[27:30] == ["Oz", "O1", "O2"]
    before = build_raw_from_csv(p).get_montage().get_positions()["ch_pos"]
    after = raw.get_montage().get_positions()["ch_pos"]
    np.testing.assert_allclose([after[ch] for ch in raw.ch_names],
                               [before[ch] for ch in raw.ch_names], atol=1e-12)
    np.testing.assert_allclose(raw.get_data(), data[:, :30].T * 1e-6, rtol=1e-6, atol=1e-12)


# --------------------------------------------------------------- CSV discovery


def test_find_csv_files_prefers_data2_over_paired_data1(tmp_path):
    data1 = tmp_path / "rec ZhenTecBCI Data1.csv"
    data2 = tmp_path / "rec ZhenTecBCI Data2.csv"
    data1.touch()
    data2.touch()

    assert find_csv_files(tmp_path) == [data2]


def test_find_csv_files_keeps_unpaired_data1(tmp_path):
    data1 = tmp_path / "rec ZhenTecBCI Data1.csv"
    data1.touch()

    assert find_csv_files(tmp_path) == [data1]
