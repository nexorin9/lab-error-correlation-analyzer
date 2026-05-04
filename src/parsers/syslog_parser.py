"""syslog 格式日志解析器"""
import re
from datetime import datetime
from typing import List, Optional

from src.parsers.base import Event, BaseParser


class SYSLogParser(BaseParser):
    """解析标准 syslog 格式的日志文件"""

    # RFC 3164 标准 syslog 格式
    # <priority>timestamp hostname tag: message
    # 示例: <133>Oct 15 10:30:00 server process[1234]: error message

    # 更通用的正则：timestamp + 可选hostname + 可选tag + message
    # 常见格式：
    # 1. RFC 3164: "Oct 15 10:30:00 hostname tag: message"
    # 2. RFC 5424: "2023-10-15T10:30:00.000Z hostname tag: message"
    # 3. 简单时间戳: "2023-10-15 10:30:00 message"
    # 4. 带毫秒: "2023-10-15 10:30:00.123 message"

    # 匹配 priority (RFC 5424)
    PRIORITY_RE = re.compile(r'^<(\d+)>')

    # RFC 3164 时间戳（月 日 时:分:秒）
    TIMESTAMP_RFC3164_RE = re.compile(
        r'^(\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})'
    )

    # ISO 8601 / RFC 3339 时间戳
    TIMESTAMP_ISO_RE = re.compile(
        r'^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)'
    )

    # 简单日期时间
    TIMESTAMP_SIMPLE_RE = re.compile(
        r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})'
    )

    # 主机名提取（第一个空白符前的单词，通常为字母/数字/点/减号）
    HOSTNAME_RE = re.compile(r'^([a-zA-Z0-9][a-zA-Z0-9.\-_]*)')

    # Tag 提取（进程名[PID]，tag 后面紧跟冒号）
    TAG_RE = re.compile(r'^(\S+?)(?:\[(\d+)\])?\s*:\s*')

    def can_parse(self, content: str) -> bool:
        """检查内容是否为syslog格式"""
        if not content or not content.strip():
            return False

        lines = content.strip().split("\n")
        if len(lines) < 1:
            return False

        for line in lines[:min(5, len(lines))]:
            line = line.strip()
            if not line:
                continue

            # 移除 priority 前缀
            if self.PRIORITY_RE.match(line):
                line = self.PRIORITY_RE.sub('', line)

            # 检查是否符合 syslog 时间戳格式
            if (self.TIMESTAMP_RFC3164_RE.match(line) or
                self.TIMESTAMP_ISO_RE.match(line) or
                self.TIMESTAMP_SIMPLE_RE.match(line)):
                return True

        return False

    def parse(self, content: str) -> List[Event]:
        """解析syslog日志内容"""
        events = []
        lines = content.strip().split("\n")
        current_year = datetime.now().year

        for line_num, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # 移除 priority 前缀
            priority = None
            priority_match = self.PRIORITY_RE.match(line)
            if priority_match:
                priority = int(priority_match.group(1))
                line = self.PRIORITY_RE.sub('', line)

            # 解析时间戳
            timestamp = None
            timestamp_str = None

            timestamp_match = self.TIMESTAMP_ISO_RE.match(line)
            if timestamp_match:
                timestamp_str = timestamp_match.group(1)
                timestamp = self._parse_timestamp(timestamp_str)
                line = line[len(timestamp_str):].strip()
            else:
                timestamp_match = self.TIMESTAMP_RFC3164_RE.match(line)
                if timestamp_match:
                    timestamp_str = timestamp_match.group(1)
                    timestamp = self._parse_rfc3164_timestamp(timestamp_str, current_year)
                    line = line[len(timestamp_str):].strip()
                else:
                    timestamp_match = self.TIMESTAMP_SIMPLE_RE.match(line)
                    if timestamp_match:
                        timestamp_str = timestamp_match.group(1)
                        timestamp = self._parse_simple_timestamp(timestamp_str)
                        line = line[len(timestamp_str):].strip()

            if timestamp is None:
                timestamp = datetime.now()

            # 解析主机名
            source = None
            hostname_match = self.HOSTNAME_RE.match(line)
            if hostname_match:
                source = hostname_match.group(1)
                line = line[len(source):].strip()

            # 解析 tag 和消息
            error_code = None
            message = line

            tag_match = self.TAG_RE.match(line)
            if tag_match:
                tag = tag_match.group(1)
                error_code = tag
                message = line[tag_match.end():].strip()

            if error_code is None:
                error_code = f"SYSLOG_UNKNOWN_{line_num}"

            if not message:
                message = "(empty message)"

            # 从 priority 提取优先级作为额外信息
            if priority is not None:
                severity = priority & 0x07
                facility = priority >> 3
                # 常见优先级: 0=emerg, 1=alert, 2=crit, 3=err, 4=warn, 5=notice, 6=info, 7=debug
                severity_names = ["EMERG", "ALERT", "CRIT", "ERR", "WARN", "NOTICE", "INFO", "DEBUG"]
                severity_name = severity_names[severity] if severity < 8 else f"PRI{priority}"
                if error_code and error_code.startswith("SYSLOG"):
                    error_code = severity_name
                message = f"[{severity_name}] {message}"

            events.append(Event(
                timestamp=timestamp,
                error_code=error_code,
                message=message,
                source=source,
                raw_line=line
            ))

        return events

    def _parse_timestamp(self, ts_str: str) -> datetime:
        """解析 ISO 格式时间戳"""
        try:
            # 移除 Z 后缀并处理时区
            ts_str = ts_str.replace("Z", "+00:00")
            if "+" in ts_str or "-" in ts_str[-6:]:
                # 有时区信息
                return datetime.fromisoformat(ts_str)
            else:
                return datetime.fromisoformat(ts_str)
        except ValueError:
            return None

    def _parse_rfc3164_timestamp(self, ts_str: str, year: int) -> datetime:
        """解析 RFC 3164 时间戳（如 'Oct 15 10:30:00'）"""
        months = {
            "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4,
            "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
            "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
        }
        try:
            parts = ts_str.split()
            if len(parts) >= 3:
                month = months.get(parts[0], 1)
                day = int(parts[1])
                time_parts = parts[2].split(":")
                hour = int(time_parts[0])
                minute = int(time_parts[1])
                second = int(time_parts[2]) if len(time_parts) > 2 else 0
                return datetime(year, month, day, hour, minute, second)
        except (ValueError, IndexError):
            pass
        return None

    def _parse_simple_timestamp(self, ts_str: str) -> datetime:
        """解析简单 YYYY-MM-DD HH:MM:SS 格式"""
        try:
            return datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None