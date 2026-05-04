"""事件存储模块：管理所有解析后事件的容器"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime


@dataclass
class Event:
    """统一事件结构"""
    timestamp: datetime
    error_code: str
    message: str
    source: str  # 文件来源
    raw_line: str  # 原始行

    def __hash__(self):
        return hash((self.timestamp, self.error_code, self.message, self.source))


@dataclass
class EventStore:
    """事件存储容器"""
    events: List[Event] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add(self, event: Event):
        """添加事件"""
        self.events.append(event)

    def add_batch(self, events: List[Event]):
        """批量添加事件"""
        self.events.extend(events)

    def get_all(self) -> List[Event]:
        """获取所有事件"""
        return self.events

    def sorted_by_time(self) -> List[Event]:
        """按时间排序的事件列表"""
        return sorted(self.events, key=lambda e: e.timestamp)

    def filter_by_code(self, code: str) -> List[Event]:
        """按错误码过滤"""
        return [e for e in self.events if e.error_code == code]

    def filter_by_source(self, source: str) -> List[Event]:
        """按来源过滤"""
        return [e for e in self.events if e.source == source]

    def time_range(self) -> tuple:
        """返回时间范围 (earliest, latest)"""
        if not self.events:
            return (None, None)
        sorted_events = self.sorted_by_time()
        return (sorted_events[0].timestamp, sorted_events[-1].timestamp)

    def event_count(self) -> int:
        """事件总数"""
        return len(self.events)

    def unique_codes(self) -> set:
        """所有唯一错误码"""
        return set(e.error_code for e in self.events)

    def get_events_in_range(self, start: datetime, end: datetime) -> List[Event]:
        """获取时间范围内的事件"""
        return [
            e for e in self.events
            if start <= e.timestamp < end
        ]

    def clear(self):
        """清空所有事件"""
        self.events.clear()

    def merge(self, other: 'EventStore') -> 'EventStore':
        """合并另一个 EventStore"""
        merged = EventStore(metadata={**self.metadata, **other.metadata})
        merged.add_batch(self.events)
        merged.add_batch(other.events)
        return merged

    def to_dict_list(self) -> List[Dict]:
        """转换为字典列表（用于 JSON 序列化）"""
        return [
            {
                'timestamp': e.timestamp.isoformat(),
                'error_code': e.error_code,
                'message': e.message,
                'source': e.source,
                'raw_line': e.raw_line,
            }
            for e in self.events
        ]

    @classmethod
    def from_dict_list(cls, data: List[Dict]) -> 'EventStore':
        """从字典列表创建 EventStore"""
        store = cls()
        for item in data:
            event = Event(
                timestamp=datetime.fromisoformat(item['timestamp']),
                error_code=item['error_code'],
                message=item['message'],
                source=item['source'],
                raw_line=item['raw_line'],
            )
            store.add(event)
        return store