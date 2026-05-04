"""解析器工厂：根据文件类型自动选择合适的解析器"""
from typing import List, Optional
import os

from src.parsers.base import BaseParser, Event
from src.parsers.text_parser import TextLogParser
from src.parsers.json_parser import JSONLinesParser
from src.parsers.syslog_parser import SYSLogParser


class ParserFactory:
    """解析器工厂类"""

    def __init__(self):
        self._parsers = [
            TextLogParser(),
            JSONLinesParser(),
            SYSLogParser(),
        ]

    def get_parser(self, file_path: str, content: Optional[str] = None) -> Optional[BaseParser]:
        """根据文件路径或内容选择合适的解析器"""
        # 如果提供了内容，先尝试检测
        if content is not None:
            for parser in self._parsers:
                if parser.can_parse(content):
                    return parser

        # 否则根据文件扩展名猜测
        ext = os.path.splitext(file_path.lower())[1]

        if ext == ".json":
            return JSONLinesParser()
        elif ext in [".log", ".txt"]:
            # 先尝试内容检测
            if content is not None:
                for parser in self._parsers:
                    if parser.can_parse(content):
                        return parser
            # 默认使用文本解析器
            return TextLogParser()
        elif ext == ".syslog":
            return SYSLogParser()
        else:
            # 未知格式，尝试内容检测
            if content is not None:
                for parser in self._parsers:
                    if parser.can_parse(content):
                        return parser
            # 最后 fallback 到文本解析器
            return TextLogParser()

    def parse_file(self, file_path: str, content: Optional[str] = None) -> List[Event]:
        """解析文件，返回事件列表"""
        parser = self.get_parser(file_path, content)
        if parser is None:
            return []
        return parser.parse_file(file_path)

    def parse_content(self, content: str, parser_name: Optional[str] = None) -> List[Event]:
        """解析内容字符串"""
        if parser_name:
            parser = self._get_parser_by_name(parser_name)
            if parser:
                return parser.parse(content)

        # 自动检测
        for parser in self._parsers:
            if parser.can_parse(content):
                return parser.parse(content)

        return []

    def _get_parser_by_name(self, name: str) -> Optional[BaseParser]:
        """根据名称获取解析器"""
        name_map = {
            "text": TextLogParser,
            "json": JSONLinesParser,
            "jsonl": JSONLinesParser,
            "syslog": SYSLogParser,
        }
        cls = name_map.get(name.lower())
        if cls:
            return cls()
        return None

    def register_parser(self, parser: BaseParser):
        """注册新的解析器（优先级高于内置）"""
        self._parsers.insert(0, parser)