"""文本日志解析器"""
import re
from datetime import datetime
from typing import List, Optional

from src.parsers.base import Event, BaseParser


class TextLogParser(BaseParser):
    """文本日志解析器，支持常见HIS/LIS/PACS日志格式"""

    # 常见时间戳格式的正则
    TIMESTAMP_PATTERNS = [
        # 2026-04-28 10:30:45
        (r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", "%Y-%m-%d %H:%M:%S"),
        # 2026/04/28 10:30:45
        (r"\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}", "%Y/%m/%d %H:%M:%S"),
        # 28/Apr/2026:10:30:45
        (r"\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2}", "%d/%b/%Y:%H:%M:%S"),
        # Apr 28 10:30:45
        (r"[A-Za-z]{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}", "%b %d %H:%M:%S"),
        # 2026-04-28T10:30:45
        (r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", "%Y-%m-%dT%H:%M:%S"),
        # 2026-04-28 10:30:45.123
        (r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d+", "%Y-%m-%d %H:%M:%S.%f"),
    ]

    # 错误码模式
    ERROR_CODE_PATTERNS = [
        r"\[(ERR|ERROR|FAULT|FAIL|CRIT|SEVERE)\d*\]",
        r"(ERR|ERROR|FAULT|FAIL|CRIT|SEVERE)_?\d+",
        r"<(\d+)>",
        r"\[E(\d+)\]",
        r"E\d{4,}",
    ]

    def __init__(self):
        self._timestamp_re = None
        self._error_code_re = None
        self._build_patterns()

    def _build_patterns(self):
        # 构建时间戳正则
        timestamp_groups = "|".join(f"(?P<ts{i}>{p[0]})" for i, p in enumerate(self.TIMESTAMP_PATTERNS))
        self._timestamp_re = re.compile(timestamp_groups)

        # 构建错误码正则
        error_groups = "|".join(self.ERROR_CODE_PATTERNS)
        self._error_code_re = re.compile(error_groups, re.IGNORECASE)

    def _parse_timestamp(self, line: str) -> Optional[datetime]:
        """从行中提取时间戳"""
        match = self._timestamp_re.search(line)
        if not match:
            return None

        # 获取匹配的时间戳字符串
        for i, p in enumerate(self.TIMESTAMP_PATTERNS):
            if match.group(f"ts{i}"):
                ts_str = match.group(f"ts{i}")
                try:
                    # 处理两位数月份简写
                    if ts_str[3:6] in ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]:
                        dt = datetime.strptime(ts_str, "%d %b %H:%M:%S")
                        dt = dt.replace(year=datetime.now().year)
                        return dt
                    return datetime.strptime(ts_str, p[1])
                except ValueError:
                    continue
        return None

    def _extract_error_code(self, line: str) -> str:
        """从行中提取错误码"""
        match = self._error_code_re.search(line)
        if match:
            code = match.group(0).strip("[]<>")
            return code.upper()
        return "UNKNOWN"

    def can_parse(self, content: str) -> bool:
        """判断是否能解析此内容"""
        lines = content.split("\n")[:10]
        timestamp_count = sum(1 for line in lines if self._timestamp_re.search(line))
        return timestamp_count >= 2

    def parse(self, content: str) -> List[Event]:
        """解析日志内容"""
        events = []
        lines = content.split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            ts = self._parse_timestamp(line)
            if ts is None:
                continue

            error_code = self._extract_error_code(line)
            events.append(Event(
                timestamp=ts,
                error_code=error_code,
                message=line,
                raw_line=line
            ))

        return events