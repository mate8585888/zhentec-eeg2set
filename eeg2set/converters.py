"""Converters from ZhenTec raw formats to EEGLAB .set files."""

from __future__ import annotations

import glob
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

try:
    import mne
except ImportError as exc:  # pragma: no cover - user-facing dependency message
    raise SystemExit("错误：没有安装 mne。请先运行：pip install mne") from exc


def _resolve_out_path(input_path: Path, suffix: str = "_convert") -> Path:
    """输出 .set 的路径：与源文件同目录、同名加后缀，例如 xxx.bdf -> xxx_convert.set。"""
    input_path = Path(input_path)
    return input_path.parent / (input_path.stem + suffix + ".set")


# =============================================================================
# BDF  ->  .set
# =============================================================================
def convert_bdf(path, suffix: str = "_convert", overwrite: bool = True) -> Path:
    """读取 BioSemi/EDF+ BDF 并导出为 EEGLAB .set（默认输出 源文件_convert.set）。"""
    path = Path(path)
    set_file = _resolve_out_path(path, suffix)
    set_file.parent.mkdir(parents=True, exist_ok=True)
    raw = mne.io.read_raw_bdf(str(path), preload=True, verbose=False)
    print(
        f"     通道数: {len(raw.ch_names)}, 采样率: {raw.info['sfreq']} Hz, "
        f"时长: {raw.times[-1]:.1f} s"
    )
    raw.export(str(set_file), fmt="eeglab", overwrite=overwrite, verbose=False)
    return set_file


# =============================================================================
# ZhenTecBCI CSV  ->  .set
# =============================================================================
@dataclass(frozen=True)
class CsvSetConfig:
    """单个 ZhenTecBCI Data2 CSV 的转换参数。"""

    sfreq: float = 500.0
    scale: float = 1e-6
    sentinel: float = 375000.0
    sentinel_mode: str = "keep"  # keep | nan | zero
    include_data1: bool = False
    zhentec_nt1: str = "auto"  # auto | on | off：自动识别并套用 30 通道 NT1 导联
    keep_eog: bool = False  # 仅 NT1：保留 HEOL、HEOR


# Cap32 .ced spherical angles in degrees, in CSV order (28 Oz, 29 O1, 30 O2).
# Keep labels and angles together so the coordinate order cannot drift.
_NT1_ANGLES = {
    "Fp1": (18, -2), "Fp2": (-18, -2),
    "Fz": (0, 44), "F3": (39, 30), "F4": (-39, 30),
    "F7": (54, -2), "F8": (-54, -2),
    "FCz": (0, 67), "FC3": (62, 40), "FC4": (-62, 40),
    "FT7": (72, -2), "FT8": (-72, -2),
    "Cz": (-90, 90), "C3": (90, 44), "C4": (-90, 44),
    "T3": (90, -2), "T4": (-90, -2),
    "CPz": (-180, 67), "CP3": (118, 40), "CP4": (-118, 40),
    "TP7": (108, -2), "TP8": (-108, -2),
    "Pz": (-180, 44), "P3": (141, 30), "P4": (-141, 30),
    "T5": (126, -2), "T6": (-126, -2),
    "Oz": (-180, -2), "O1": (162, -2), "O2": (-162, -2),
}


def _nt1_montage(radius: float):
    """Convert Cap32 angles to MNE head axes (right, anterior, superior)."""
    theta, phi = np.deg2rad(list(_NT1_ANGLES.values())).T
    x = np.cos(phi) * np.cos(theta)
    y = np.cos(phi) * np.sin(theta)
    z = np.sin(phi)
    positions = radius * np.column_stack((-y, x, z))
    return mne.channels.make_dig_montage(
        ch_pos=dict(zip(_NT1_ANGLES, positions)), coord_frame="head"
    )


def _detect_nt1(data: np.ndarray) -> bool:
    """NT1 结构：34 列且末列（第 34 列）全零。"""
    return data.shape[1] == 34 and bool(np.all(data[:, 33] == 0))


def _replace_sentinel(eeg: np.ndarray, sentinel: float, mode: str) -> np.ndarray:
    if mode == "keep":
        return eeg
    mask = eeg == sentinel
    if not np.any(mask):
        return eeg
    eeg = eeg.copy()
    if mode == "nan":
        eeg[mask] = np.nan
    elif mode == "zero":
        eeg[mask] = 0.0
    else:
        raise ValueError("sentinel_mode 必须是 nan、zero 或 keep")
    return eeg


def _annotations_from_stim(stim: np.ndarray, sfreq: float) -> "mne.Annotations":
    """为非 0 的 stim 起点创建零时长注释。"""
    stim_int = np.rint(stim).astype(np.int64, copy=False)
    if stim_int.size == 0:
        return mne.Annotations([], [], [])
    previous = np.concatenate(([0], stim_int[:-1]))
    onset_samples = np.where((stim_int != 0) & (stim_int != previous))[0]
    descriptions = [f"trigger/{stim_int[i]}" for i in onset_samples]
    return mne.Annotations(
        onset=onset_samples / sfreq,
        duration=np.zeros(len(onset_samples), dtype=float),
        description=descriptions,
    )


def _upsample_state_to_n_times(state: np.ndarray, n_times: int) -> np.ndarray:
    """最近邻把状态通道行数对齐到主数据采样点数。"""
    if state.ndim != 2 or state.shape[0] == 0:
        raise ValueError("Data1 状态文件不能为空")
    indices = np.floor(np.arange(n_times) * state.shape[0] / n_times).astype(int)
    indices = np.clip(indices, 0, state.shape[0] - 1)
    return state[indices]


def _guess_data1_path(data2_path: Path) -> Optional[Path]:
    name = data2_path.name
    candidates = []
    if "Data2" in name:
        candidates.append(data2_path.with_name(name.replace("Data2", "Data1")))
    if "data2" in name:
        candidates.append(data2_path.with_name(name.replace("data2", "data1")))
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def build_raw_from_csv(
    csv_path,
    config: Optional[CsvSetConfig] = None,
    data1_path=None,
) -> "mne.io.RawArray":
    """读入无表头的 Data2 CSV，返回一个可导出为 .set 的 MNE RawArray。

    Data2 约定: 最后一列是 trigger(事件)，其余列是 EEG 通道。
    zhentec_nt1 = auto 时自动识别 34 列 + 末列全零的 NT1 结构，
    输出 30 个头皮 EEG 通道（Fp1~O2），keep_eog 可附加 HEOL/HEOR。
    NT1 的计数器和预留列始终丢弃。
    """
    config = config or CsvSetConfig()
    csv_path = Path(csv_path)
    data = np.loadtxt(str(csv_path), delimiter=",", dtype=np.float64, ndmin=2)
    if data.shape[1] < 2:
        raise ValueError(f"{csv_path} 至少需要 2 列：EEG列 + trigger列")

    nt1 = config.zhentec_nt1
    if nt1 == "auto":
        if data.shape[1] == 34 and not _detect_nt1(data):
            raise ValueError(
                "检测到34列 CSV，但第34列不是全零，无法安全确认 NT1 结构；"
                "若这是通用的33 EEG + trigger 数据，请显式使用 --nt1 off"
            )
        nt1_on = _detect_nt1(data)
    elif nt1 == "on":
        nt1_on = True
        if not _detect_nt1(data):
            raise ValueError("--nt1 on 要求 34 列且末列全零的 NT1 结构")
    elif nt1 == "off":
        nt1_on = False
    else:
        raise ValueError("zhentec_nt1 必须是 auto、on 或 off")

    if nt1_on:
        ch_names = list(_NT1_ANGLES)
        ch_types = ["eeg"] * len(ch_names)
        if config.keep_eog:
            ch_names.extend(["HEOL", "HEOR"])
            ch_types.extend(["eog", "eog"])
        signals = _replace_sentinel(
            data[:, :32], config.sentinel, config.sentinel_mode
        )
        channel_arrays = [(signals[:, :len(ch_names)] * config.scale).T]
        stim = np.array([])
    else:
        eeg = data[:, :-1]
        stim = np.rint(data[:, -1]).astype(np.float64)
        eeg = _replace_sentinel(eeg, config.sentinel, config.sentinel_mode)
        eeg = eeg * config.scale
        channel_arrays = [eeg.T, stim[np.newaxis, :]]
        n_eeg = eeg.shape[1]
        ch_names = [f"EEG{i:03d}" for i in range(1, n_eeg + 1)] + ["STI 014"]
        ch_types = ["eeg"] * n_eeg + ["stim"]

    if config.include_data1:
        data1_path = (
            Path(data1_path) if data1_path is not None else _guess_data1_path(csv_path)
        )
        if data1_path is None or not data1_path.exists():
            raise FileNotFoundError(f"找不到与 {csv_path} 配套的 Data1 状态文件")
        state = np.loadtxt(str(data1_path), delimiter=",", dtype=np.float64, ndmin=2)
        state_up = _upsample_state_to_n_times(state, data.shape[0])
        channel_arrays.append(state_up.T)
        ch_names.extend([f"STATE{i:03d}" for i in range(1, state_up.shape[1] + 1)])
        ch_types.extend(["misc"] * state_up.shape[1])

    raw_data = np.vstack(channel_arrays)
    info = mne.create_info(ch_names=ch_names, sfreq=config.sfreq, ch_types=ch_types)
    raw = mne.io.RawArray(raw_data, info, verbose=False)
    if nt1_on:
        # MNE uses metres. Its EEGLAB reader interprets a unit sphere as 0.1 m.
        raw.set_montage(_nt1_montage(radius=0.1))
    raw.set_annotations(_annotations_from_stim(stim, config.sfreq))
    return raw


def _export_nt1_with_eog(raw, out_path: Path, overwrite: bool) -> None:
    """Export a continuous NT1 recording with explicit EEGLAB channel types."""
    from eeglabio.raw import export_set

    if not overwrite and out_path.exists():
        raise FileExistsError(str(out_path))
    if len(raw.annotations):
        raise ValueError("NT1 眼电导出不支持带事件的记录")

    # Only scalp channels have Cap32 locations. Convert the export object's
    # unit sphere from MNE (right, forward, up) to EEGLAB (forward, left, up).
    positions = raw.get_montage().get_positions()["ch_pos"]
    xyz = np.full((len(raw.ch_names), 3), np.nan)
    for i, name in enumerate(_NT1_ANGLES):
        x, y, z = positions[name]
        xyz[i] = (y, -x, z)

    # MNE 1.12 Raw.export omits ch_types. eeglabio converts volts to µV.
    export_set(
        str(out_path),
        data=raw.get_data(),
        sfreq=raw.info["sfreq"],
        ch_names=raw.ch_names,
        ch_locs=xyz,
        ch_types=[kind.upper() for kind in raw.get_channel_types()],
    )


def convert_csv(
    csv_path,
    out_path=None,
    config: Optional[CsvSetConfig] = None,
    suffix: str = "_convert",
    overwrite: bool = True,
) -> Path:
    """把 ZhenTecBCI Data2 CSV 转成 EEGLAB .set（默认输出 源文件_convert.set）。"""
    config = config or CsvSetConfig()
    csv_path = Path(csv_path)
    if out_path is None:
        out_path = _resolve_out_path(csv_path, suffix)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    raw = build_raw_from_csv(csv_path, config)
    types = raw.get_channel_types()
    n_eog = types.count("eog")
    eog_summary = f" + {n_eog} EOG" if n_eog else ""
    print(
        f"     通道数: {len(raw.ch_names)} "
        f"({types.count('eeg')} EEG{eog_summary}"
        f" + {types.count('stim')} trigger"
        f" + {types.count('misc')} state/misc), "
        f"采样率: {raw.info['sfreq']:g} Hz, 时长: {raw.n_times / raw.info['sfreq']:.1f} s"
    )
    if raw.ch_names[:30] == list(_NT1_ANGLES):
        # The exporter converts axes but preserves scale. Write the Cap32 unit
        # sphere on this private export object only, never in the returned Raw.
        raw.set_montage(_nt1_montage(radius=1.0))
    if n_eog:
        _export_nt1_with_eog(raw, out_path, overwrite)
    else:
        raw.export(str(out_path), fmt="eeglab", overwrite=overwrite, verbose=False)
    return out_path


# =============================================================================
# 批量发现
# =============================================================================
def find_bdf_files(root) -> list:
    root = Path(root)
    files = set()
    for pat in ("**/*.bdf", "**/*.BDF"):
        for name in glob.glob(str(root / pat), recursive=True):
            p = Path(name)
            if "venv" not in p.parts:
                files.add(p)
    return sorted(files)


def find_csv_files(root) -> list:
    root = Path(root)
    # 不同版本可能把主数据写为 Data1 或 Data2；成对出现时优先 Data2，避免重复转换。
    patterns = [
        "**/*ZhenTecBCI Data1.csv",
        "**/*ZhenTecBCI Data1.CSV",
        "**/*ZhenTecBCI Data2.csv",
        "**/*ZhenTecBCI Data2.CSV",
    ]
    files = set()
    for pat in patterns:
        for name in glob.glob(str(root / pat), recursive=True):
            p = Path(name)
            if "venv" not in p.parts:
                files.add(p)

    data2_keys = {
        (str(p.parent).casefold(), p.name.casefold())
        for p in files
        if "zhentecbci data2" in p.name.casefold()
    }
    selected = []
    for p in files:
        name = p.name.casefold()
        if "zhentecbci data1" in name:
            paired_data2 = name.replace("zhentecbci data1", "zhentecbci data2", 1)
            if (str(p.parent).casefold(), paired_data2) in data2_keys:
                continue
        selected.append(p)
    return sorted(selected)
