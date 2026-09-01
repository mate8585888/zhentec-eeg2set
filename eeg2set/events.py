"""校验 BDF 中的事件/注释是否完整保留到对应 EEGLAB .set。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import mne

from .converters import _resolve_out_path


@dataclass
class EventList:
    path: Path
    sfreq: float
    events: List[Tuple[float, str]]  # (onset 秒, description)


def _events_from_annotations(raw: mne.io.BaseRaw, path: Path) -> EventList:
    events = [
        (float(onset), str(desc))
        for onset, desc in zip(raw.annotations.onset, raw.annotations.description)
    ]
    return EventList(path=path, sfreq=float(raw.info["sfreq"]), events=events)


def read_bdf_events(path: Path) -> EventList:
    raw = mne.io.read_raw_bdf(str(path), preload=False, verbose=False)
    return _events_from_annotations(raw, path)


def read_set_events(path: Path) -> EventList:
    raw = mne.io.read_raw_eeglab(str(path), preload=False, verbose=False)
    return _events_from_annotations(raw, path)


def normalize_desc(desc: str) -> str:
    """让 BDF / EEGLAB 的标签可比较。"""
    desc = str(desc).strip()
    try:
        f = float(desc)
        if f.is_integer():
            return str(int(f))
    except ValueError:
        pass
    return desc


def compare_events(
    bdf: EventList, set_: EventList, tolerance_sec: float = 1 / 500
) -> dict:
    bdf_events = [(onset, normalize_desc(desc)) for onset, desc in bdf.events]
    set_events_all = [(onset, normalize_desc(desc)) for onset, desc in set_.events]
    set_events = [
        (onset, desc) for onset, desc in set_events_all if desc.lower() != "boundary"
    ]

    unmatched = []
    used = set()
    for b_onset, b_desc in bdf_events:
        match_idx = None
        match_dt = None
        for i, (s_onset, s_desc) in enumerate(set_events):
            if i in used or s_desc != b_desc:
                continue
            dt = abs(s_onset - b_onset)
            if dt <= tolerance_sec and (match_dt is None or dt < match_dt):
                match_idx = i
                match_dt = dt
        if match_idx is None:
            unmatched.append((b_onset, b_desc))
        else:
            used.add(match_idx)

    extra = [ev for i, ev in enumerate(set_events) if i not in used]
    return {
        "bdf_count": len(bdf_events),
        "set_count": len(set_events),
        "set_count_including_boundary": len(set_events_all),
        "matched": len(bdf_events) - len(unmatched),
        "unmatched": unmatched,
        "extra": extra,
        "bdf_events": bdf_events,
        "set_events": set_events,
    }


def check_events(bdf_files, tolerance_ms: float = 2.0, suffix: str = "_convert") -> int:
    if not bdf_files:
        found = list(Path(".").glob("*.bdf")) + list(Path(".").glob("*.BDF"))
        unique = {p.resolve(): p for p in found}
        bdf_files = sorted(unique.values())
    else:
        bdf_files = [Path(a) for a in bdf_files]

    if not bdf_files:
        print("没有找到 BDF 文件")
        return 1

    tolerance_sec = tolerance_ms / 1000.0
    failed = 0
    for bdf_path in bdf_files:
        set_path = _resolve_out_path(bdf_path, suffix)
        print("\n" + "=" * 80)
        print(f"BDF: {bdf_path}")
        print(f"SET: {set_path}")
        if not set_path.exists():
            print("结果: 缺少对应 .set 文件")
            failed += 1
            continue

        bdf_events = read_bdf_events(bdf_path)
        set_events = read_set_events(set_path)
        result = compare_events(bdf_events, set_events, tolerance_sec=tolerance_sec)

        print(
            f"BDF sfreq={bdf_events.sfreq:g} Hz, events={result['bdf_count']}: {result['bdf_events'][:12]}"
        )
        print(
            f"SET sfreq={set_events.sfreq:g} Hz, events={result['set_count']} "
            f"(including boundary={result['set_count_including_boundary']}): {result['set_events'][:12]}"
        )
        print(
            f"matched={result['matched']}/{result['bdf_count']}, tolerance={tolerance_ms:g} ms"
        )

        if result["unmatched"] or result["extra"]:
            failed += 1
            print("结果: 不完全一致")
            if result["unmatched"]:
                print("  BDF 中未在 SET 找到的事件:", result["unmatched"][:20])
            if result["extra"]:
                print("  SET 中额外事件:", result["extra"][:20])
        else:
            print("结果: OK，BDF 事件已保留到 SET")

    print("\n" + "=" * 80)
    print(f"检查完成：{len(bdf_files) - failed}/{len(bdf_files)} 个文件事件匹配")
    return 0 if failed == 0 else 2
