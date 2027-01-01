<div align="center">

# ZhenTec EEG2SET

**臻泰 ZhenTecBCI CSV → EEGLAB SET，格式边界明确**

[English](README.md) · [简体中文](README.zh-CN.md)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MNE-Python](https://img.shields.io/badge/MNE--Python-1.12%20tested-7C3AED)](https://mne.tools/)
[![Tests](https://github.com/mate8585888/zhentec-eeg2set/actions/workflows/tests.yml/badge.svg)](https://github.com/mate8585888/zhentec-eeg2set/actions/workflows/tests.yml)
[![Status: Beta](https://img.shields.io/badge/status-beta-D97706)](#项目状态)
[![License: MIT](https://img.shields.io/badge/license-MIT-2F855A)](LICENSE)

一个面向臻泰设备导出数据的小型命令行工具，主要把受支持的 **ZhenTecBCI 无表头 CSV** 转换为 **EEGLAB `.set`**；同时保留 BDF 转换作为附加格式支持。

</div>

> [!IMPORTANT]
> eeg2set 只负责科研数据格式转换，不执行滤波、重参考、伪迹剔除、通道插值、诊断或临床验证。将转换结果用于分析前，请先确认采集格式与采样率。

## 为什么做 eeg2set？

原始导出文件如果没有明确说明列含义、单位和事件通道，很容易被误读。eeg2set 有意把转换范围保持得较窄，并让关键行为可见：

- 无需 MATLAB 即可转换受支持的 ZhenTecBCI CSV。
- 识别已确认的臻泰 NT1 34 列结构，输出带名称和 Cap32 模板坐标的 30 导头皮 EEG。可用 `--keep-eog` 额外保留 HEOL 和 HEOR。
- 对含义不明确的 34 列 CSV 直接报错，避免静默套用错误的 NT1 映射。
- CSV 默认保留 `375000` 原值，也可显式选择替换为 `NaN` 或零。
- 从通用 CSV 的 trigger 列提取状态变化事件。
- 支持递归处理文件夹，转换结果保存在源文件旁边。
- 附加支持 BDF 转换及注释保留，但它不是本项目的主要使用路径。

```mermaid
flowchart LR
    A[ZhenTecBCI CSV] --> C[eeg2set]
    B[附加格式：BDF] -.-> C
    C --> D[EEGLAB .set]
    D --> E[你已记录的分析流程]
```

## 快速开始

### 1. 安装 0.2.2b1 版

使用 Python 3.10 或更高版本。解压安装包，在包含 wheel 文件的目录打开终端。

```bash
python -m pip install --upgrade "./zhentec_eeg2set-0.2.2b1-py3-none-any.whl"
```

如果拿到的是源码包，请在含 `pyproject.toml` 的目录运行 `python -m pip install .`。

### 2. 转换文件或文件夹

```bash
# 已确认的臻泰 NT1 CSV：启用严格 NT1 验证
eeg2set convert "recording ZhenTecBCI Data2.csv" --nt1 on

# 递归查找文件夹中的受支持文件
eeg2set convert "D:\data\raw"
```

输出文件保存在源文件旁边，文件名为 `源文件名_convert.set`。

### 3. 在 EEGLAB 中打开

打开 EEGLAB，选择 **File → Load existing dataset**。从 0.2.2b1 起，Python 转换的 NT1 文件内置 30 导 Cap32 模板位置。可在 **Edit → Channel locations** 中核对标签和坐标。通用 CSV、触发通道和 Data1 状态通道不套用此模板。

模板采用 `ZhenTec-10-20-Cap32.ced` 前 30 个电极的球面角度。SET 的 XYZ 采用 EEGLAB 单位球，正方向依次为前、左、上。MNE 的 Raw 使用半径 0.1 米的等比例模板，正方向依次为右、前、上。模板不能替代个体实测位置。旧版 MATLAB 整理工具不补写这些坐标。

## 支持的输入

| 输入 | 解释方式 | 输出行为 |
|---|---|---|
| 已确认的 NT1 CSV | 34 列，且第 34 列全部为零 | 默认保留 30 导头皮 EEG，使用 `--keep-eog` 可增加 2 导眼电。始终丢弃第 33–34 列。 |
| 通用 CSV | 除最后一列外均作为 EEG，最后一列作为 trigger | 使用 `EEG001 ...` 名称并增加 `STI 014` |
| `.bdf` / `.BDF`（附加） | 使用 MNE-Python 的 BDF 读取器 | 通道和注释导出到 SET |

文件夹扫描会查找 `*ZhenTecBCI Data1.csv` 和 `*ZhenTecBCI Data2.csv`。如果同一记录的 Data1/Data2 成对存在，只转换 Data2，不再重复转换 Data1；如果只有 Data1，则保留它，以兼容某些把 Data1 作为主数据的导出版本。

只有在确认配套 Data1 是 Data2 的状态通道时，才使用 `--include-data1`。

## 已确认的 NT1 布局

本项目实现的是明确限定的 NT1 映射：

| 列 | 已确认布局中的含义 | 转换方式 |
|---|---|---|
| 1–30 | 头皮 EEG | 保留，并命名为 `Fp1 ... O2` |
| 31–32 | `HEOL`、`HEOR` | 默认丢弃。使用 `--keep-eog` 时分别保留为两路 EOG。 |
| 33 | 已确认导出中的逐采样点计数器 | 丢弃 |
| 34 | 预留的全零列 | 验证后丢弃 |

最终通道顺序为：

```text
Fp1 Fp2 Fz F3 F4 F7 F8 FCz FC3 FC4 FT7 FT8 Cz C3 C4
T3 T4 CPz CP3 CP4 TP7 TP8 Pz P3 P4 T5 T6 Oz O1 O2
```

**0.2.1b1 版修正了 Cap32 枕区标签。** 厂家的两个 `csv2mat` 函数均保留 CSV 原始列序。`ZhenTec-10-20-Cap32.ced` 和 `.locs` 均规定**第 28 列为 Oz、第 29 列为 O1、第 30 列为 O2**。Python 转换器和 MATLAB 整理工具按此顺序命名，保留各行信号的原始顺序。请另行核对实际采集时的电极配置，仅凭末列全零无法确定电极顺序。

**已转换的文件。** 0.2.0 和 0.2.0b1 的 NT1 映射曾将第 28、29 列标签写反。升级不会修改已有 SET。若确认历史记录使用这套 Cap32 顺序，建议从原始 CSV 重新转换，使用 `--suffix _cap32` 等新后缀保留旧文件，并复核依赖通道名称或电极位置的分析。MATLAB 整理工具不适用于已转换的 30 导 SET。

### 可选保留水平眼电

已发布的 0.2.2b1 安装包不含此选项。请在当前仓库源码根目录运行 `python -m pip install .` 安装。以下命令会另存一份带眼电的文件，并保护已有输出。

```bash
eeg2set convert "recording ZhenTecBCI Data2.csv" --nt1 on --keep-eog --suffix _eog --no-overwrite
```

Python 接口使用 `CsvSetConfig(keep_eog=True)`。开关仅对在 `auto` 或 `on` 模式下通过 NT1 校验的 CSV 生效。通用 CSV、`--nt1 off` 和 BDF 的转换行为不变。

HEOL、HEOR 依次排在 30 导头皮 EEG 之后，沿用 EEG 的缩放系数和饱和值处理方式。使用 `--include-data1` 时，状态通道排在最后。只有头皮 EEG 使用 Cap32 坐标，MNE 回读时可能提示未设置眼电或状态通道的位置。

**请勿对这些新文件运行旧版 MATLAB 清理工具。** 追加两路 Data1 状态后，输出恰好有 34 导。如果最后一路状态全零，旧工具可能将文件误判为旧版记录，删除眼电和状态通道。

### NT1 验证模式

| 选项 | 行为 |
|---|---|
| `--nt1 auto` | 精确符合“34 列且末列全零”时采用 NT1 映射；含义不明确的 34 列文件直接拒绝；其他列数走通用 CSV 路径。 |
| `--nt1 on` | 必须符合已确认的 NT1 结构，否则报错。已知 NT1 数据推荐使用。 |
| `--nt1 off` | 关闭 NT1 映射。仅用于真正的通用 CSV，包括真实的“33 EEG + trigger”结构。 |

## CSV 数值、单位与事件

以下默认值必须与实际采集设置相符：

```bash
eeg2set convert data.csv \
  --format zhentec-csv \
  --sfreq 500 \
  --scale 1e-6 \
  --sentinel 375000 \
  --sentinel-mode keep
```

- `--sfreq` 默认 `500` Hz。
- `--scale` 默认 `1e-6`，把类似微伏单位的 CSV 数值换算为 MNE 使用的伏特。
- 从 0.2.2b1 起，命令行和 Python 的 `CsvSetConfig` 对 CSV 默认使用 `keep`，保留原值。需要旧版行为时指定 `--sentinel-mode nan`，换成零时指定 `--sentinel-mode zero`。替换只匹配与 `--sentinel` 精确相等的数值。整导恒定仍需在分析前检查。
- 通用 CSV 模式下，每次 trigger 变成新的非零值都会产生 `trigger/5` 一类注释。
- 已确认的 NT1 CSV 路径不会把计数器或预留列当成事件。

## 附加格式：BDF

BDF 转换作为附加兼容能力保留，不是 ZhenTecBCI CSV 主流程的一部分：

```bash
eeg2set convert recording.bdf
```

可以使用下面的命令核对 BDF 注释是否完整保留到 SET：

```bash
eeg2set check-events recording.bdf
```

## 输出与覆盖规则

- 默认输出后缀：`_convert`。
- 输出位置：源文件旁边。
- 已存在输出：默认覆盖；使用 `--no-overwrite` 可保护已有文件。
- 文件夹批处理中，单个文件失败不会阻止后续文件，但只要有失败，命令最终会返回非零退出码。

运行 `eeg2set convert --help` 可查看全部选项。

## 可选的旧 SET 整理工具

Python 转换结果无需清理。MATLAB 工具只用于旧版 34 通道 SET，或末尾为 `HEOL`、`HEOR`、`Trig` 的受支持旧版 33 通道 SET。

它依赖 MATLAB 和 EEGLAB，并会**原位覆盖匹配的 `*_convert.set` 文件**。运行前请先备份。

```bat
eeg2set_zhentec_nt1_channels.bat "D:\data" "E:\path\to\eeglab"
```

也可以先设置 `EEGLAB_ROOT` 环境变量，再运行 BAT。

## 项目状态

eeg2set 目前是 Beta 版科研软件。自动化测试只使用合成数据，覆盖 NT1 识别、通道命名、饱和值处理、通用 CSV 事件、文件夹发现、命令行默认值和 CSV→SET 往返转换。真实采集导出可能因设备和软件版本而变化；转换成功不等于获得了科学或临床验证。

## 开发与测试

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

GitHub Actions 会在 Windows 的 Python 3.11 环境运行聚焦测试，同时检查源码包和 wheel 能否成功构建。

提交代码前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。不要在 Issue 中上传可识别的受试者数据。

## 引用

引用元数据位于 [CITATION.cff](CITATION.cff)。仓库公开后，GitHub 可以自动生成 APA 或 BibTeX 引用。

## 许可证与作者

版权所有 © 2026 **Junming Wang** · [1435893987@qq.com](mailto:1435893987@qq.com)

本项目采用 [MIT License](LICENSE) 开源。
