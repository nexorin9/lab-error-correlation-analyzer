"""日志解析器基类"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class Event:
    """结构化日志事件"""
    timestamp: datetime
    error_code: str
    message: str
    source: Optional[str] = None
    raw_line: str = ""

    def __hash__(self):
        return hash((self.timestamp, self.error_code, self.message, self.source))


class BaseParser(ABC):
    """日志解析器抽象基类"""

    @abstractmethod
    def parse(self, content: str) -> List[Event]:
        """解析日志内容，返回事件列表"""
        pass

    @abstractmethod
    def can_parse(self, content: str) -> bool:
        """判断此解析器是否能处理给定内容"""
        pass

    def parse_file(self, file_path: str) -> List[Event]:
        """解析日志文件"""
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        return self.parse(content)