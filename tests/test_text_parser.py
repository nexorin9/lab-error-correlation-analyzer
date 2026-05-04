"""文本日志解析器测试"""
import pytest
from datetime import datetime
from src.parsers import TextLogParser, Event


class TestTextLogParser:
    """TextLogParser 单元测试"""

    def test_parse_standard_format(self):
        """测试标准格式日志解析"""
        parser = TextLogParser()
        log_content = """2026-04-28 10:30:45 [ERR001] Database connection failed
2026-04-28 10:30:46 [ERR002] Query timeout on table patient_records
2026-04-28 10:30:47 [WARN001] Retry attempt 1 for database connection"""

        events = parser.parse(log_content)
        assert len(events) == 3
        assert events[0].error_code == "ERR001"
        assert events[1].error_code == "ERR002"
        assert events[0].timestamp == datetime(2026, 4, 28, 10, 30, 45)

    def test_parse_syslog_format(self):
        """测试syslog格式日志解析"""
        parser = TextLogParser()
        log_content = """Apr 28 10:30:45 his-server [ERR]: Authentication failure
Apr 28 10:30:46 lis-analyzer CRIT_001: Disk space low"""

        events = parser.parse(log_content)
        # Syslog without year, current year is used
        assert len(events) >= 1

    def test_parse_iso_format(self):
        """测试ISO格式日志解析"""
        parser = TextLogParser()
        log_content = """2026-04-28T10:30:45 ERROR_100 Database error
2026-04-28T10:30:46 FAULT_200 Network timeout"""

        events = parser.parse(log_content)
        assert len(events) == 2

    def test_can_parse_returns_true_for_valid_content(self):
        """测试can_parse判断"""
        parser = TextLogParser()
        valid_content = """2026-04-28 10:30:45 ERROR test message
2026-04-28 10:30:46 FAULT test message"""
        assert parser.can_parse(valid_content) is True

    def test_can_parse_returns_false_for_invalid_content(self):
        """测试can_parse对无效内容返回False"""
        parser = TextLogParser()
        invalid_content = """This is not a log file
No timestamps here
Just plain text"""
        assert parser.can_parse(invalid_content) is False

    def test_parse_empty_content(self):
        """测试空内容解析"""
        parser = TextLogParser()
        events = parser.parse("")
        assert len(events) == 0

    def test_parse_lines_without_timestamp(self):
        """测试跳过无时间戳的行"""
        parser = TextLogParser()
        log_content = """2026-04-28 10:30:45 ERROR001 Error message
No timestamp here
2026-04-28 10:30:46 ERROR002 Another error"""

        events = parser.parse(log_content)
        assert len(events) == 2

    def test_event_dataclass(self):
        """测试Event数据结构"""
        ts = datetime.now()
        event = Event(timestamp=ts, error_code="ERR001", message="test", raw_line="raw")
        assert event.error_code == "ERR001"
        assert event.timestamp == ts