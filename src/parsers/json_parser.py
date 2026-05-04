"""JSON 行格式日志解析器"""
import json
from datetime import datetime
from typing import List

from src.parsers.base import Event, BaseParser


class JSONLinesParser(BaseParser):
    """解析 JSON Lines 格式的日志文件（每行一个JSON对象）"""

    # 支持的时间戳字段名
    TIMESTAMP_FIELDS = ["timestamp", "time", "@timestamp", "ts", "datetime", "date"]

    # 支持的错误码字段名
    ERROR_CODE_FIELDS = ["error_code", "code", "errcode", "level", "severity"]

    # 支持的消息字段名
    MESSAGE_FIELDS = ["message", "msg", "text", "description", "reason"]

    def can_parse(self, content: str) -> bool:
        """检查内容是否为JSON Lines格式"""
        if not content or not content.strip():
            return False
        lines = content.strip().split("\n")
        if len(lines) < 1:
            return False
        try:
            for line in lines[:min(5, len(lines))]:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if isinstance(obj, dict):
                    return True
            return False
        except (json.JSONDecodeError, TypeError):
            return False

    def parse(self, content: str) -> List[Event]:
        """解析JSON Lines日志内容"""
        events = []
        lines = content.strip().split("\n")

        for line_num, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            try:
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    continue

                # 提取时间戳
                timestamp = None
                for field in self.TIMESTAMP_FIELDS:
                    if field in obj:
                        timestamp = self._parse_timestamp(obj[field])
                        if timestamp:
                            break

                if timestamp is None:
                    # 使用当前时间作为默认值
                    timestamp = datetime.now()

                # 提取错误码
                error_code = None
                for field in self.ERROR_CODE_FIELDS:
                    if field in obj:
                        error_code = str(obj[field])
                        break

                if error_code is None:
                    error_code = f"JSON_UNKNOWN_{line_num}"

                # 提取消息
                message = None
                for field in self.MESSAGE_FIELDS:
                    if field in obj:
                        message = str(obj[field])
                        break

                if message is None:
                    message = json.dumps(obj)

                # 提取来源
                source = obj.get("source") or obj.get("logger") or obj.get("host") or None

                events.append(Event(
                    timestamp=timestamp,
                    error_code=error_code,
                    message=message,
                    source=source,
                    raw_line=line
                ))

            except (json.JSONDecodeError, ValueError, KeyError):
                # 跳过无法解析的行
                continue

        return events

    def _parse_timestamp(self, value) -> datetime:
        """解析时间戳"""
        if isinstance(value, datetime):
            return value
        if isinstance(value, (int, float)):
            # Unix 时间戳（毫秒或秒）
            ts = value
            if ts > 1e12:  # 毫秒
                ts = ts / 1000
            return datetime.fromtimestamp(ts)
        if isinstance(value, str):
            # 尝试多种格式
            formats = [
                "%Y-%m-%dT%H:%M:%S.%fZ",
                "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y/%m/%d %H:%M:%S",
                "%d/%m/%Y %H:%M:%S",
            ]
            for fmt in formats:
                try:
                    return datetime.strptime(value, fmt)
                except ValueError:
                    continue
            # 尝试ISO格式
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                pass
        return None