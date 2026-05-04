"""测试 syslog 解析器"""
import pytest
from datetime import datetime
from src.parsers.syslog_parser import SYSLogParser


class TestSYSLogParser:
    """syslog 解析器测试"""

    def setup_method(self):
        """每个测试方法前设置解析器"""
        self.parser = SYSLogParser()

    def test_can_parse_rfc3164(self):
        """测试能识别 RFC 3164 格式"""
        content = "Oct 15 10:30:00 serverName process[1234]: Error message here"
        assert self.parser.can_parse(content) is True

    def test_can_parse_iso_format(self):
        """测试能识别 ISO 格式"""
        content = "2023-10-15T10:30:00.000Z serverName process: Error message"
        assert self.parser.can_parse(content) is True

    def test_cannot_parse_plain_text(self):
        """测试不能识别普通文本"""
        content = "This is just plain text without syslog format"
        assert self.parser.can_parse(content) is False

    def test_parse_rfc3164_basic(self):
        """测试解析基本 RFC 3164 格式"""
        content = "Oct 15 10:30:00 lis-server LIS[1234]: Connection timeout"

        events = self.parser.parse(content)

        assert len(events) == 1
        assert events[0].timestamp.month == 10
        assert events[0].timestamp.day == 15
        assert events[0].timestamp.hour == 10
        assert events[0].timestamp.minute == 30
        assert events[0].source == "lis-server"
        assert events[0].error_code == "LIS"
        assert events[0].message == "Connection timeout"

    def test_parse_iso_format(self):
        """测试解析 ISO 格式"""
        content = "2023-10-15T10:30:00Z pacs-server PACS: Database error"

        events = self.parser.parse(content)

        assert len(events) == 1
        assert events[0].timestamp.year == 2023
        assert events[0].timestamp.month == 10
        assert events[0].source == "pacs-server"
        assert events[0].error_code == "PACS"

    def test_parse_with_priority(self):
        """测试解析带 priority 的 RFC 5424 格式"""
        content = "<133>2023-10-15T10:30:00Z server PACS: Critical error"

        events = self.parser.parse(content)

        assert len(events) == 1
        # Tag PACS is extracted as error_code (priority 133 = facility 16, severity 5 = NOTICE)
        assert events[0].error_code == "PACS"
        assert "[NOTICE]" in events[0].message

    def test_parse_multi_line(self):
        """测试解析多行 syslog"""
        content = """Oct 15 10:30:00 server1 LIS: Error 1
Oct 15 10:30:01 server1 LIS: Error 2
Oct 15 10:30:02 server2 PACS: Error 3"""

        events = self.parser.parse(content)

        assert len(events) == 3
        assert events[0].source == "server1"
        assert events[1].source == "server1"
        assert events[2].source == "server2"

    def test_parse_empty_lines_skipped(self):
        """测试跳过空行"""
        content = """Oct 15 10:30:00 server LIS: Error 1

Oct 15 10:30:01 server LIS: Error 2"""

        events = self.parser.parse(content)

        assert len(events) == 2

    def test_parse_no_tag(self):
        """测试解析无 tag 的日志"""
        content = "Oct 15 10:30:00 server Some random message"

        events = self.parser.parse(content)

        assert len(events) == 1
        assert events[0].error_code.startswith("SYSLOG_UNKNOWN")
        assert "Some random message" in events[0].message

    def test_parse_file(self, tmp_path):
        """测试文件解析"""
        log_file = tmp_path / "test.syslog"
        log_file.write_text("Oct 15 10:30:00 test-server TEST: File parse test")

        events = self.parser.parse_file(str(log_file))

        assert len(events) == 1
        assert events[0].source == "test-server"
        assert events[0].error_code == "TEST"