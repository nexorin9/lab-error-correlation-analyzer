"""时间工具模块：时间戳解析、时区归一化、滑动窗口"""
import re
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Tuple
from dataclasses import dataclass


@dataclass
class TimeWindow:
    """滑动时间窗口"""
    start: datetime
    end: datetime
    window_id: int

    def contains(self, dt: datetime) -> bool:
        """检查给定时间是否在窗口内（处理 naive/aware 混合比较）"""
        # 确保窗口时间与输入时间在同一时区体系
        if dt.tzinfo is not None and self.start.tzinfo is None:
            # 窗口是 naive，输入是 aware：将窗口转为 aware（UTC）
            start_aware = self.start.replace(tzinfo=timezone.utc)
            end_aware = self.end.replace(tzinfo=timezone.utc)
            return start_aware <= dt < end_aware
        elif dt.tzinfo is None and self.start.tzinfo is not None:
            # 输入是 naive，窗口是 aware：将输入转为 aware（UTC）
            dt_aware = dt.replace(tzinfo=timezone.utc)
            return self.start <= dt_aware < self.end
        else:
            # 两者都是 naive 或都是 aware
            return self.start <= dt < self.end

    def duration_seconds(self) -> float:
        """窗口持续秒数"""
        return (self.end - self.start).total_seconds()


def parse_timestamp(ts_str: str) -> Optional[datetime]:
    """解析多种时间戳格式，返回 UTC-aware datetime 或 None"""
    if not ts_str:
        return None

    ts_str = ts_str.strip()

    # 常见格式列表
    formats = [
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S.%f",
        "%d/%m/%Y %H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
        "%Y%m%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S%z",
    ]

    # 尝试直接解析
    for fmt in formats:
        try:
            dt = datetime.strptime(ts_str, fmt)
            # 如果没有时区信息，假设是本地时间
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=None)
            return dt
        except ValueError:
            continue

    # 尝试 ISO format
    try:
        dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
        return dt
    except ValueError:
        pass

    # 正则提取常见日志时间格式
    # 格式: 2026-04-28 10:30:45.123
    patterns = [
        (r'(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?', 'ymd_hms'),
        (r'(\d{4}/\d{2}/\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?', 'ymd_hms'),
        (r'(\d{2}/\d{2}/\d{4})[T ](\d{2}:\d{2}:\d{2})', 'dmy_hms'),
    ]

    for pattern, _ in patterns:
        m = re.match(pattern, ts_str)
        if m:
            try:
                # 尝试通用解析
                if 'ymd' in pattern:
                    dt = datetime.strptime(ts_str[:19], "%Y-%m-%d %H:%M:%S")
                else:
                    dt = datetime.strptime(ts_str[:19], "%d/%m/%Y %H:%M:%S")
                return dt
            except ValueError:
                continue

    return None


def normalize_tz(dt: datetime, target_tz: Optional[str] = None) -> datetime:
    """将 datetime 归一化为 UTC 或指定时区

    Args:
        dt: 输入 datetime
        target_tz: 目标时区字符串，如 'Asia/Shanghai'，None 表示 UTC

    Returns:
        归一化后的 datetime（带时区 info）
    """
    if dt is None:
        return None

    # 如果已经有时区 info，转换为 UTC
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc)

    # 如果没有时区 info
    if target_tz:
        # 尝试加载指定时区（默认当本地时间处理后转换）
        try:
            from zoneinfo import ZoneInfo
            local_tz = ZoneInfo(target_tz)
        except ImportError:
            # Python 3.8 不支持 zoneinfo，用固定偏移
            local_tz = None

        if local_tz:
            dt_local = dt.replace(tzinfo=local_tz)
        else:
            # 假设本地时间
            dt_local = dt

        # 转为 UTC
        if hasattr(dt_local, 'astimezone'):
            return dt_local.astimezone(timezone.utc)
        return dt.replace(tzinfo=timezone.utc)
    else:
        # 转为 UTC
        if hasattr(dt, 'astimezone'):
            return dt.astimezone(timezone.utc)
        return dt.replace(tzinfo=timezone.utc)


def make_utc_aware(dt: datetime) -> datetime:
    """确保 datetime 是 UTC-aware"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_sliding_windows(
    timestamps: List[datetime],
    window_size_minutes: int = 5
) -> List[TimeWindow]:
    """根据时间戳列表创建滑动窗口

    Args:
        timestamps: 已排序的时间戳列表（UTC-aware）
        window_size_minutes: 窗口大小（分钟）

    Returns:
        TimeWindow 列表
    """
    if not timestamps:
        return []

    # 确保 timestamps 是 UTC-aware
    aware_timestamps = [make_utc_aware(ts) for ts in timestamps]

    # 找全局时间范围
    min_ts = min(aware_timestamps)
    max_ts = max(aware_timestamps)

    # 创建窗口（确保是 UTC-aware）
    windows = []
    window_id = 0
    current_start = min_ts

    window_delta = timedelta(minutes=window_size_minutes)

    while current_start <= max_ts:
        current_end = current_start + window_delta
        # 确保 start/end 是 UTC-aware
        if current_start.tzinfo is None:
            start_aware = current_start.replace(tzinfo=timezone.utc)
        else:
            start_aware = current_start.astimezone(timezone.utc)
        if current_end.tzinfo is None:
            end_aware = current_end.replace(tzinfo=timezone.utc)
        else:
            end_aware = current_end.astimezone(timezone.utc)
        window = TimeWindow(start=start_aware, end=end_aware, window_id=window_id)
        windows.append(window)
        window_id += 1
        current_start = current_end

    return windows


def assign_events_to_windows(
    timestamps: List[datetime],
    windows: List[TimeWindow]
) -> dict:
    """将时间戳分配到对应的窗口

    Args:
        timestamps: 时间戳列表
        windows: 窗口列表

    Returns:
        dict: {window_id: [timestamp indices]}
    """
    if not timestamps or not windows:
        return {}

    aware_ts = [make_utc_aware(ts) for ts in timestamps]
    result = {w.window_id: [] for w in windows}

    for idx, ts in enumerate(aware_ts):
        for window in windows:
            if window.contains(ts):
                result[window.window_id].append(idx)
                break

    return result


def split_into_windows(
    events: List,  # events with .timestamp attribute
    window_size_minutes: int = 5
) -> List[List]:
    """将事件列表切分为滑动窗口

    Args:
        events: 事件列表，每个事件有 timestamp 属性
        window_size_minutes: 窗口大小（分钟）

    Returns:
        List[窗口事件列表]
    """
    if not events:
        return []

    # 提取所有时间戳
    timestamps = [getattr(e, 'timestamp', None) for e in events]
    valid_indices = [i for i, ts in enumerate(timestamps) if ts is not None]

    if not valid_indices:
        return []

    valid_timestamps = [timestamps[i] for i in valid_indices]

    # 创建窗口
    windows = create_sliding_windows(valid_timestamps, window_size_minutes)

    # 分配事件到窗口
    window_assignment = assign_events_to_windows(valid_timestamps, windows)

    # 构建结果
    result = [[] for _ in windows]
    for wid, indices in window_assignment.items():
        result[wid] = [events[valid_indices[i]] for i in indices]

    return result