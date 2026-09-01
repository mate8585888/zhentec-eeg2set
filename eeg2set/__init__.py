"""eeg2set — ZhenTec 脑电数据转 EEGLAB .set 工具包。

子命令:
    eeg2set convert      把 BDF / ZhenTecBCI CSV 转成 .set
    eeg2set check-events 校验 BDF 里的事件是否保留到对应 .set
"""

from .converters import convert_bdf, convert_csv, CsvSetConfig
from . import events

__version__ = "0.2.0b1"

__all__ = ["convert_bdf", "convert_csv", "CsvSetConfig", "events"]
