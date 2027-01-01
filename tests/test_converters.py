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


# -------------------------------------------------------------- optional NT1 EOG


def test_keep_eog_defaults_to_false_for_existing_config_calls():
    assert CsvSetConfig().keep_eog is False
    assert CsvSetConfig(500, 1e-6, 375000, "keep", False, "on").keep_eog is False


@pytest.mark.parametrize("mode", ["auto", "on"])
@pytest.mark.parametrize("include_state", [False, True])
def test_nt1_keep_eog_roundtrip(tmp_path, mode, include_state):
    import mne
    from scipy.io import loadmat

    data = _make_nt1_data(n=12)
    data[:, 30] = np.arange(12) + 11
    data[:, 31] = -2 * np.arange(12) - 23
    path = _write_csv(tmp_path, data, "rec Data2.csv")
    state = np.array([[2, 0], [375000, 0], [7, 0]])
    if include_state:
        _write_csv(tmp_path, state, "rec Data1.csv")

    opts = dict(zhentec_nt1=mode, include_data1=include_state)
    base = CsvSetConfig(**opts, keep_eog=False)
    keep = CsvSetConfig(**opts, keep_eog=True)
    before = build_raw_from_csv(path, base)
    raw = build_raw_from_csv(path, keep)
    states = ["STATE001", "STATE002"] if include_state else []
    names = before.ch_names[:30] + ["HEOL", "HEOR"] + states
    types = ["eeg"] * 30 + ["eog"] * 2 + ["misc"] * len(states)
    expected = np.loadtxt(path, delimiter=",")[:, :32].T
    assert before.ch_names[30:] == states
    assert raw.ch_names == names
    assert raw.get_channel_types() == types
    assert len(raw.annotations) == 0
    np.testing.assert_array_equal(raw.get_data()[:30], before.get_data()[:30])
    np.testing.assert_array_equal(raw.get_data()[:32], expected * 1e-6)
    if include_state:
        np.testing.assert_array_equal(raw.get_data()[32:], state.repeat(4, axis=0).T)

    baseline = loadmat(convert_csv(path, config=base), simplify_cells=True)
    out = tmp_path / "with_eog.set"
    assert convert_csv(path, out_path=out, config=keep) == out
    eeg = loadmat(out, simplify_cells=True)
    assert eeg["nbchan"] == len(names) == len(eeg["chanlocs"])
    assert eeg["pnts"] == 12 and eeg["trials"] == 1 and eeg["srate"] == 500
    assert np.size(eeg.get("event", [])) == 0
    locs = eeg["chanlocs"]
    assert [loc["labels"] for loc in locs] == names
    assert [loc["type"].strip().lower() for loc in locs] == types
    assert eeg["data"].shape == (len(names), 12)
    np.testing.assert_array_equal(eeg["data"][:32], expected.astype("float32"))
    np.testing.assert_array_equal(eeg["data"][:30], baseline["data"][:30])
    np.testing.assert_array_equal(eeg["data"][32:], baseline["data"][30:])
    for loc, old in zip(locs[:30], baseline["chanlocs"][:30]):
        np.testing.assert_allclose([loc[k] for k in "XYZ"], [old[k] for k in "XYZ"],
                                   rtol=0, atol=1e-12)
    for loc in locs[30:]:
        assert all(np.size(loc[k]) == 0 or np.isnan(loc[k]) for k in "XYZ")

    # Do not override eog on read: the SET itself must preserve channel types.
    loaded = mne.io.read_raw_eeglab(str(out), preload=True)
    assert loaded.ch_names == names
    assert loaded.get_channel_types() == types
    assert loaded.info["sfreq"] == 500 and loaded.n_times == 12
    assert len(loaded.annotations) == 0
    np.testing.assert_allclose(loaded.get_data(), raw.get_data(), rtol=1e-6, atol=1e-12)
    scalp = before.get_montage().get_positions()["ch_pos"]
    for inst in (raw, loaded):
        pos = inst.get_montage().get_positions()["ch_pos"]
        assert list(pos) == names[:30]
        np.testing.assert_allclose(list(pos.values()), list(scalp.values()),
                                   rtol=0, atol=1e-12)
    with pytest.raises(FileExistsError):
        convert_csv(path, out_path=out, config=keep, overwrite=False)


@pytest.mark.parametrize("mode", ["keep", "nan", "zero"])
@pytest.mark.parametrize("sentinel", [375000, 12345])
def test_keep_eog_sentinel_and_scale(tmp_path, mode, sentinel):
    from scipy.io import loadmat

    data = _make_nt1_data(n=12)
    for i, col in enumerate((0, 30, 31)):
        data[i:i + 3, col] = [sentinel, -sentinel, sentinel - 1]
    path = _write_csv(tmp_path, data)
    cfg = CsvSetConfig(keep_eog=True, sentinel=sentinel, sentinel_mode=mode,
                       scale=2e-6, sfreq=256)
    expected = np.loadtxt(path, delimiter=",")[:, :32].T
    expected[expected == sentinel] = {"keep": sentinel, "nan": np.nan, "zero": 0}[mode]
    raw = build_raw_from_csv(path, cfg)
    assert raw.info["sfreq"] == 256
    np.testing.assert_array_equal(raw.get_data(), expected * 2e-6)
    eeg = loadmat(convert_csv(path, config=cfg), simplify_cells=True)
    assert eeg["srate"] == 256
    np.testing.assert_array_equal(eeg["data"], (expected * 2).astype("float32"))


@pytest.mark.parametrize("mode,cols", [("auto", 34), ("on", 34), ("on", 9), ("invalid", 34)])
def test_keep_eog_preserves_nt1_validation(tmp_path, mode, cols):
    data = _make_nt1_data(n=10)[:, :cols]
    data[-1, -1] = 1
    path = _write_csv(tmp_path, data)
    cfg = CsvSetConfig(keep_eog=True, zhentec_nt1=mode)
    with pytest.raises(ValueError, match="--nt1 off" if mode == "auto" else None):
        convert_csv(path, config=cfg)
    assert not list(tmp_path.glob("*.set"))


def test_keep_eog_missing_data1(tmp_path):
    path = _write_csv(tmp_path, _make_nt1_data(n=10), "rec Data2.csv")
    with pytest.raises(FileNotFoundError, match="Data1"):
        build_raw_from_csv(path, CsvSetConfig(keep_eog=True, include_data1=True))


@pytest.mark.parametrize("mode,cols", [("auto", 9), ("off", 34)])
def test_keep_eog_ignored_for_generic_csv(tmp_path, mode, cols):
    from scipy.io import loadmat

    data = _make_nt1_data(n=10)[:, :cols]
    data[:, -1] = [0, 0, 5, 5, 0, 0, 3, 0, 0, 0]
    path = _write_csv(tmp_path, data)
    cfg = CsvSetConfig(zhentec_nt1=mode, keep_eog=True)
    raw = build_raw_from_csv(path, cfg)
    assert raw.get_channel_types() == ["eeg"] * (cols - 1) + ["stim"]
    assert raw.ch_names[-1] == "STI 014"
    assert raw.get_montage() is None
    assert list(raw.annotations.description) == ["trigger/5", "trigger/3"]
    np.testing.assert_allclose(raw.annotations.onset, [2 / 500, 6 / 500])
    eeg = loadmat(convert_csv(path, config=cfg), simplify_cells=True)
    assert [ch["labels"] for ch in eeg["chanlocs"]] == raw.ch_names
    assert [ev["type"] for ev in eeg["event"]] == ["trigger/5", "trigger/3"]
