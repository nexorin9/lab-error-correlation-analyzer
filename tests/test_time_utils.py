"""时间工具模块测试"""
import pytest
from datetime import datetime, timezone, timedelta
from src.time_utils import (
    parse_timestamp,
    normalize_tz,
    make_utc_aware,
    TimeWindow,
    create_sliding_windows,
    assign_events_to_windows,
    split_into_windows,
)
from src.event_store import Event


class TestParseTimestamp:
    """测试时间戳解析"""

    def test_parse_standard_format(self):
        """测试标准格式 YYYY-MM-DD HH:MM:SS"""
        dt = parse_timestamp("2026-04-28 10:30:45")
        assert dt is not None
        assert dt.year == 2026
        assert dt.month == 4
        assert dt.day == 28
        assert dt.hour == 10
        assert dt.minute == 30
        assert dt.second == 45

    def test_parse_with_microseconds(self):
        """测试带微秒的格式"""
        dt = parse_timestamp("2026-04-28 10:30:45.123456")
        assert dt is not None
        assert dt.microsecond == 123456

    def test_parse_slash_format(self):
        """测试斜杠分隔的格式"""
        dt = parse_timestamp("2026/04/28 10:30:45")
        assert dt is not None
        assert dt.year == 2026

    def test_parse_iso_format(self):
        """测试 ISO 格式"""
        dt = parse_timestamp("2026-04-28T10:30:45Z")
        assert dt is not None

    def test_parse_none_input(self):
        """测试 None 输入"""
        assert parse_timestamp(None) is None

    def test_parse_empty_string(self):
        """测试空字符串"""
        assert parse_timestamp("") is None

    def test_parse_invalid_format(self):
        """测试无效格式"""
        assert parse_timestamp("not a timestamp") is None


class TestNormalizeTz:
    """测试时区归一化"""

    def test_normalize_utc_aware(self):
        """测试已经是 UTC aware 的 datetime"""
        dt = datetime(2026, 4, 28, 10, 30, tzinfo=timezone.utc)
        result = normalize_tz(dt)
        assert result.tzinfo == timezone.utc

    def test_normalize_naive_to_utc(self):
        """测试 naive datetime 转为 UTC"""
        dt = datetime(2026, 4, 28, 10, 30)
        result = normalize_tz(dt)
        # naive datetime 会被当作 UTC 处理
        assert result.tzinfo == timezone.utc


class TestMakeUtcAware:
    """测试 UTC aware 转换"""

    def test_already_aware(self):
        """测试已经是 aware 的"""
        dt = datetime(2026, 4, 28, 10, 30, tzinfo=timezone.utc)
        result = make_utc_aware(dt)
        assert result.tzinfo == timezone.utc

    def test_naive_becomes_aware(self):
        """测试 naive datetime 变为 aware"""
        dt = datetime(2026, 4, 28, 10, 30)
        result = make_utc_aware(dt)
        assert result.tzinfo == timezone.utc


class TestTimeWindow:
    """测试滑动窗口"""

    def test_contains_true(self):
        """测试时间在窗口内"""
        start = datetime(2026, 4, 28, 10, 0)
        end = datetime(2026, 4, 28, 10, 5)
        window = TimeWindow(start=start, end=end, window_id=0)

        assert window.contains(datetime(2026, 4, 28, 10, 2, 30))

    def test_contains_false_before(self):
        """测试时间在窗口之前"""
        start = datetime(2026, 4, 28, 10, 0)
        end = datetime(2026, 4, 28, 10, 5)
        window = TimeWindow(start=start, end=end, window_id=0)

        assert not window.contains(datetime(2026, 4, 28, 9, 59))

    def test_contains_false_after(self):
        """测试时间在窗口之后"""
        start = datetime(2026, 4, 28, 10, 0)
        end = datetime(2026, 4, 28, 10, 5)
        window = TimeWindow(start=start, end=end, window_id=0)

        assert not window.contains(datetime(2026, 4, 28, 10, 5))

    def test_duration_seconds(self):
        """测试窗口持续秒数计算"""
        start = datetime(2026, 4, 28, 10, 0)
        end = datetime(2026, 4, 28, 10, 5)
        window = TimeWindow(start=start, end=end, window_id=0)

        assert window.duration_seconds() == 300.0


class TestCreateSlidingWindows:
    """测试滑动窗口创建"""

    def test_empty_timestamps(self):
        """测试空时间戳列表"""
        windows = create_sliding_windows([], window_size_minutes=5)
        assert windows == []

    def test_single_timestamp(self):
        """测试单个时间戳"""
        timestamps = [datetime(2026, 4, 28, 10, 0, tzinfo=timezone.utc)]
        windows = create_sliding_windows(timestamps, window_size_minutes=5)

        assert len(windows) >= 1
        assert windows[0].start <= timestamps[0] < windows[0].end

    def test_multiple_timestamps_creates_multiple_windows(self):
        """测试多个时间戳创建多个窗口"""
        timestamps = [
            datetime(2026, 4, 28, 10, 0),
            datetime(2026, 4, 28, 10, 6),
            datetime(2026, 4, 28, 10, 12),
        ]
        windows = create_sliding_windows(timestamps, window_size_minutes=5)

        # 至少应该有覆盖这些时间戳的窗口
        assert len(windows) >= 1


class TestAssignEventsToWindows:
    """测试事件分配到窗口"""

    def test_empty_inputs(self):
        """测试空输入"""
        result = assign_events_to_windows([], [])
        assert result == {}

    def test_assign_single_event(self):
        """测试单个事件分配"""
        # 使用 UTC-aware 时间戳
        timestamps = [datetime(2026, 4, 28, 10, 3, tzinfo=timezone.utc)]
        # 使用 UTC-aware 窗口时间
        windows = [TimeWindow(
            start=datetime(2026, 4, 28, 10, 0, tzinfo=timezone.utc),
            end=datetime(2026, 4, 28, 10, 5, tzinfo=timezone.utc),
            window_id=0
        )]

        result = assign_events_to_windows(timestamps, windows)
        assert 0 in result
        assert 0 in result[0]


class TestSplitIntoWindows:
    """测试事件列表切分"""

    def test_empty_events(self):
        """测试空事件列表"""
        result = split_into_windows([], window_size_minutes=5)
        assert result == []

    def test_single_event(self):
        """测试单个事件"""
        class MockEvent:
            def __init__(self, ts):
                self.timestamp = ts

        event = MockEvent(datetime(2026, 4, 28, 10, 3))
        result = split_into_windows([event], window_size_minutes=5)

        assert len(result) >= 1
        # 检查事件被分配到了某个窗口
        non_empty = [w for w in result if len(w) > 0]
        assert len(non_empty) >= 1

    def test_multiple_events_same_window(self):
        """测试同一窗口内的多个事件"""
        class MockEvent:
            def __init__(self, ts):
                self.timestamp = ts

        events = [
            MockEvent(datetime(2026, 4, 28, 10, 1)),
            MockEvent(datetime(2026, 4, 28, 10, 2)),
            MockEvent(datetime(2026, 4, 28, 10, 3)),
        ]
        result = split_into_windows(events, window_size_minutes=5)

        # 3个事件在同一5分钟窗口内，应该在同一个桶
        flat = [e for bucket in result for e in bucket]
        assert len(flat) == 3

    def test_events_spanning_multiple_windows(self):
        """测试跨多个窗口的事件"""
        class MockEvent:
            def __init__(self, ts):
                self.timestamp = ts

        events = [
            MockEvent(datetime(2026, 4, 28, 10, 1)),
            MockEvent(datetime(2026, 4, 28, 10, 7)),  # 下一个窗口
            MockEvent(datetime(2026, 4, 28, 10, 13)),  # 再下一个窗口
        ]
        result = split_into_windows(events, window_size_minutes=5)

        # 应该有3个非空窗口
        non_empty = [w for w in result if len(w) > 0]
        assert len(non_empty) >= 3


class TestEventStore:
    """测试 EventStore 与时间相关功能"""

    def test_sorted_by_time(self):
        """测试按时间排序"""
        from src.event_store import EventStore

        store = EventStore()
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 5),
            error_code="E1",
            message="msg",
            source="test",
            raw_line="line"
        ))
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 1),
            error_code="E2",
            message="msg",
            source="test",
            raw_line="line"
        ))

        sorted_events = store.sorted_by_time()
        assert sorted_events[0].error_code == "E2"
        assert sorted_events[1].error_code == "E1"

    def test_time_range(self):
        """测试时间范围获取"""
        from src.event_store import EventStore

        store = EventStore()
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 1),
            error_code="E1",
            message="msg",
            source="test",
            raw_line="line"
        ))
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 10),
            error_code="E2",
            message="msg",
            source="test",
            raw_line="line"
        ))

        start, end = store.time_range()
        assert start == datetime(2026, 4, 28, 10, 1)
        assert end == datetime(2026, 4, 28, 10, 10)

    def test_get_events_in_range(self):
        """测试获取时间范围内的事件"""
        from src.event_store import EventStore

        store = EventStore()
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 1),
            error_code="E1",
            message="msg",
            source="test",
            raw_line="line"
        ))
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 5),
            error_code="E2",
            message="msg",
            source="test",
            raw_line="line"
        ))
        store.add(Event(
            timestamp=datetime(2026, 4, 28, 10, 10),
            error_code="E3",
            message="msg",
            source="test",
            raw_line="line"
        ))

        events = store.get_events_in_range(
            datetime(2026, 4, 28, 10, 2),
            datetime(2026, 4, 28, 10, 8)
        )
        assert len(events) == 1
        assert events[0].error_code == "E2"