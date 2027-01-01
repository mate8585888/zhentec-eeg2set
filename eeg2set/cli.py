"""命令行入口。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .converters import (
    CsvSetConfig,
    convert_bdf,
    convert_csv,
    find_bdf_files,
    find_csv_files,
)
from . import events


def _detect_format(p: Path, default: str) -> str:
    if p.suffix.lower() == ".bdf":
        return "bdf"
    if p.suffix.lower() == ".csv":
        return "zhentec-csv"
    return default


def _collect(root) -> list:
    """递归收集 root 下的 BDF 与 ZhenTecBCI CSV。"""
    root = Path(root)
    bdfs = find_bdf_files(root)
    csvs = find_csv_files(root)
    print(f"递归找到 {len(bdfs)} 个 BDF, {len(csvs)} 个 ZhenTecBCI CSV\n")
    return bdfs + csvs


def cmd_convert(args: argparse.Namespace) -> int:
    config = CsvSetConfig(
        sfreq=args.sfreq,
        scale=args.scale,
        sentinel=args.sentinel,
        sentinel_mode=args.sentinel_mode,
        include_data1=args.include_data1,
        zhentec_nt1=args.nt1,
        keep_eog=args.keep_eog,
    )
    overwrite = not args.no_overwrite

    paths = [Path(a) for a in getattr(args, "paths", [])]
    if not paths:
        root = Path(args.root) if args.root else Path.cwd()
        paths = _collect(root)
    elif any(p.is_dir() for p in paths):
        # 位置参数允许直接传文件夹：目录递归收集，文件原样保留
        files = [p for p in paths if not p.is_dir()]
        for p in paths:
            if p.is_dir():
                files.extend(_collect(p))
        paths = sorted(set(files))

    if not paths:
        print("没有找到可转换的文件。")
        return 1

    ok = 0
    total = 0
    for p in paths:
        fmt = args.format if args.format != "auto" else _detect_format(p, "bdf")
        total += 1
        print(f"[{total}/{len(paths)}] 正在转换: {p}")
        try:
            if fmt == "bdf":
                out = convert_bdf(p, suffix=args.suffix, overwrite=overwrite)
            else:
                out = convert_csv(
                    p, config=config, suffix=args.suffix, overwrite=overwrite
                )
            print(f"     成功保存: {out}\n")
            ok += 1
        except Exception as e:  # noqa: BLE001
            print(f"     转换失败: {e}\n")

    print("=" * 60)
    print(
        f"完成：成功 {ok}/{total} 个。EEGLAB 里用 File -> Load existing dataset 打开 .set。"
    )
    return 0 if ok == total else 1


def cmd_check(args: argparse.Namespace) -> int:
    return events.check_events(
        args.bdf, tolerance_ms=args.tolerance_ms, suffix=args.suffix
    )


def add_convert_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument("--root", default=None, help="递归搜索根目录（默认当前目录）")
    p.add_argument(
        "--suffix",
        default="_convert",
        help="输出文件名后缀（默认 _convert，即 源文件_convert.set，放在源文件同目录）",
    )
    p.add_argument(
        "--format",
        choices=["auto", "bdf", "zhentec-csv"],
        default="auto",
        help="强制指定格式（默认按扩展名/文件名自动识别）",
    )
    p.add_argument("--sfreq", type=float, default=500.0, help="CSV 采样率 Hz，默认 500")
    p.add_argument(
        "--nt1",
        choices=["auto", "on", "off"],
        default="auto",
        help="臻泰 NT1 导联：auto 自动识别，on 强制校验，off 关闭（默认 auto）。默认输出 30 导头皮 EEG",
    )
    p.add_argument(
        "--keep-eog",
        action="store_true",
        help="仅对通过 NT1 校验的 CSV 保留第 31、32 列 HEOL、HEOR 为 EOG（默认丢弃）",
    )
    p.add_argument(
        "--scale", type=float, default=1e-6, help="CSV EEG/EOG 数值缩放系数，默认 1e-6"
    )
    p.add_argument(
        "--sentinel", type=float, default=375000.0, help="CSV 无效/饱和值，默认 375000"
    )
    p.add_argument(
        "--sentinel-mode",
        choices=["nan", "zero", "keep"],
        default=CsvSetConfig.sentinel_mode,
        help="CSV 默认 keep 保留原值，nan 替换为 NaN，zero 替换为零",
    )
    p.add_argument(
        "--include-data1",
        action="store_true",
        help="CSV 模式：把配套 Data1.csv 状态通道一起写进 .set",
    )
    p.add_argument("--no-overwrite", action="store_true", help="若 .set 已存在则不覆盖")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="eeg2set",
        description="ZhenTec 脑电原始数据 (BDF / ZhenTecBCI CSV) 转 EEGLAB .set 工具",
    )
    sub = p.add_subparsers(dest="cmd")

    # 只在子命令上定义一次转换选项，避免顶层/子命令重复定义时默认值互相覆盖
    c = sub.add_parser(
        "convert", help="将 BDF / ZhenTecBCI CSV 转为 .set（默认动作，可省略）"
    )
    c.add_argument("paths", nargs="*", help="输入文件；不填则递归转换当前目录")
    add_convert_opts(c)
    c.set_defaults(func=cmd_convert)

    e = sub.add_parser("check-events", help="校验 BDF 事件是否保留到对应 .set")
    e.add_argument("bdf", nargs="*", help=".bdf 文件；不填则检查当前目录全部 BDF")
    e.add_argument(
        "--tolerance-ms", type=float, default=2.0, help="事件时间允许误差，默认 2 ms"
    )
    e.add_argument(
        "--suffix",
        default="_convert",
        help="对应的 .set 文件名后缀（默认 _convert，与转换时一致）",
    )
    e.set_defaults(func=cmd_check)

    return p


_SUBCOMMANDS = {"convert", "check-events"}


def main() -> int:
    argv = sys.argv[1:]
    # 兼容两种写法：选项在子命令前（eeg2set --format xxx convert ...）或省略子命令
    # （eeg2set --root <dir>）。统一把子命令挪到最前/补上 convert，
    # 让所有选项都由子命令解析，避免顶层与子命令默认值互相覆盖。
    for i, a in enumerate(argv):
        if a in _SUBCOMMANDS:
            if i:
                argv = [a] + argv[:i] + argv[i + 1 :]
            break
    else:
        if not (argv and argv[0] in ("-h", "--help")):
            argv = ["convert"] + argv
    args = build_parser().parse_args(argv)
    if args.cmd is None:
        return cmd_convert(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
