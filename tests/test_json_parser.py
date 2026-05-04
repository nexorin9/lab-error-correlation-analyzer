"""测试 JSON Lines 解析器"""
import pytest
from datetime import datetime
from src.parsers.json_parser import JSONLinesParser


class TestJSONLinesParser:
    """JSON Lines 解析器测试"""

    def setup_method(self):
        """每个测试方法前设置解析器"""
        self.parser = JSONLinesParser()

    def test_can_parse_valid_jsonl(self):
        """测试 can_parse 能正确识别有效 JSON Lines 格式"""
        content = '{"timestamp": "2023-10-15T10:30:00", "error_code": "E001", "message": "test"}\n{"timestamp": "2023-10-15T10:30:01", "error_code": "E002", "message": "test2"}'
        assert self.parser.can_parse(content) is True

    def test_cannot_parse_empty(self):
        """测试空内容返回 False"""
        assert self.parser.can_parse("") is False
        assert self.parser.can_parse("   ") is False
        assert self.parser.can_parse("\n\n") is False

    def test_cannot_parse_non_json(self):
        """测试非 JSON 内容返回 False"""
        content = "This is plain text log\n2023-10-15 10:30:00 ERROR message"
        assert self.parser.can_parse(content) is False

    def test_parse_basic_jsonl(self):
        """测试基本 JSON Lines 解析"""
        content = '{"timestamp": "2023-10-15T10:30:00", "error_code": "E001", "message": "Connection timeout"}\n{"timestamp": "2023-10-15T10:30:01", "error_code": "E002", "message": "Database error"}'

        events = self.parser.parse(content)

        assert len(events) == 2
        assert events[0].error_code == "E001"
        assert events[0].message == "Connection timeout"
        assert events[1].error_code == "E002"

    def test_parse_different_field_names(self):
        """测试不同字段名（timestamp/ts/code/msg）"""
        content = '{"ts": "2023-10-15T10:30:00", "code": "E100", "msg": "Error message"}\n{"time": "2023-10-15T10:30:01", "level": "W001", "text": "Warning message"}'

        events = self.parser.parse(content)

        assert len(events) == 2
        assert events[0].error_code == "E100"
        assert events[0].message == "Error message"
        assert events[1].error_code == "W001"
        assert events[1].message == "Warning message"

    def test_parse_unix_timestamp(self):
        """测试 Unix 时间戳（毫秒）"""
        content = '{"timestamp": 1697369400000, "error_code": "E001", "message": "test"}'

        events = self.parser.parse(content)

        assert len(events) == 1
        assert events[0].timestamp.year == 2023
        assert events[0].timestamp.month == 10
        assert events[0].timestamp.day == 15

    def test_parse_missing_fields(self):
        """测试缺失字段时的默认值"""
        content = '{"timestamp": "2023-10-15T10:30:00"}\n{"error_code": "E001"}\n{"message": "Some message"}'

        events = self.parser.parse(content)

        assert len(events) == 3
        # 第一条：缺失 error_code 和 message
        assert events[0].error_code == "JSON_UNKNOWN_0"
        assert events[0].message == '{"timestamp": "2023-10-15T10:30:00"}'
        # 第二条：缺失 timestamp 和 message
        assert events[1].error_code == "E001"
        assert "JSON_UNKNOWN_1" not in events[1].message
        # 第三条：只有 message
        assert events[2].error_code == "JSON_UNKNOWN_2"

    def test_parse_with_source(self):
        """测试提取 source 字段"""
        content = '{"timestamp": "2023-10-15T10:30:00", "error_code": "E001", "message": "test", "source": "LIS_SERVER"}'

        events = self.parser.parse(content)

        assert len(events) == 1
        assert events[0].source == "LIS_SERVER"

    def test_parse_invalid_json_lines_skipped(self):
        """测试跳过无效的 JSON 行"""
        content = '{"timestamp": "2023-10-15T10:30:00", "error_code": "E001", "message": "valid"}\nnot valid json\n{"timestamp": "2023-10-15T10:30:02", "error_code": "E002", "message": "also valid"}'

        events = self.parser.parse(content)

        assert len(events) == 2
        assert events[0].error_code == "E001"
        assert events[1].error_code == "E002"

    def test_parse_preserve_raw_line(self):
        """测试保留原始行"""
        content = '{"timestamp": "2023-10-15T10:30:00", "error_code": "E001", "message": "raw test"}'

        events = self.parser.parse(content)

        assert len(events) == 1
        assert events[0].raw_line == content

    def test_parse_file(self, tmp_path):
        """测试文件解析"""
        log_file = tmp_path / "test.jsonl"
        log_file.write_text('{"timestamp": "2023-10-15T10:30:00", "error_code": "FILE_TEST", "message": "from file"}')

        events = self.parser.parse_file(str(log_file))

        assert len(events) == 1
        assert events[0].error_code == "FILE_TEST"