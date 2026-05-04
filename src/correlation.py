"""互相关计算模块：用滑动窗口Pearson相关系数计算错误类型之间的时间相关性"""
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timezone
import numpy as np
from scipy.stats import pearsonr


@dataclass
class CorrelationResult:
    """互相关结果"""
    code_a: str
    code_b: str
    correlation: float
    sample_count: int
    confidence: float  # 考虑样本量的修正相关系数

    def is_significant(self, threshold: float = 0.7) -> bool:
        return abs(self.correlation) >= threshold

    def to_dict(self) -> Dict:
        return {
            'code_a': self.code_a,
            'code_b': self.code_b,
            'correlation': round(self.correlation, 4),
            'sample_count': self.sample_count,
            'confidence': round(self.confidence, 4),
        }


class CorrelationEngine:
    """互相关计算引擎"""

    def __init__(self, window_size_minutes: float = 5.0, min_samples: int = 3):
        """
        初始化互相关引擎

        Args:
            window_size_minutes: 时间窗口大小（分钟）
            min_samples: 最小样本数（少于该值则不计算相关性）
        """
        self.window_size_minutes = window_size_minutes
        self.min_samples = min_samples
        self._window_seconds = window_size_minutes * 60

    def compute_correlation(
        self,
        events_a: List,  # List of datetime objects for code A
        events_b: List,  # List of datetime objects for code B
    ) -> Optional[CorrelationResult]:
        """
        计算两个错误码之间的时间相关性

        使用滑动窗口方法：将时间轴切分为固定窗口，统计每个窗口内
        两个错误码是否同时出现（共现），计算Pearson相关系数。

        Args:
            events_a: 错误码A的时间戳列表
            events_b: 错误码B的时间戳列表

        Returns:
            CorrelationResult 或 None（样本不足时）
        """
        if len(events_a) < self.min_samples or len(events_b) < self.min_samples:
            return None

        # 确定时间范围
        all_times = events_a + events_b
        time_min = min(all_times)
        time_max = max(all_times)

        if time_min == time_max:
            return None

        # 计算需要的窗口数
        duration_seconds = (time_max - time_min).total_seconds()
        num_windows = max(10, int(duration_seconds / self._window_seconds) + 1)

        # 将所有时间转换为秒（float）
        def to_seconds(dt):
            return (dt - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds()

        time_min_s = to_seconds(time_min)
        window_edges_s = [time_min_s + i * self._window_seconds for i in range(num_windows + 1)]

        # 统计每个窗口内的共现情况
        presence_a = np.zeros(num_windows)
        presence_b = np.zeros(num_windows)

        events_a_s = np.array([to_seconds(e) for e in events_a])
        events_b_s = np.array([to_seconds(e) for e in events_b])

        for i in range(num_windows):
            start = window_edges_s[i]
            end = window_edges_s[i + 1]

            presence_a[i] = np.any((events_a_s >= start) & (events_a_s < end))
            presence_b[i] = np.any((events_b_s >= start) & (events_b_s < end))

        # 计算Pearson相关系数
        try:
            # 处理常数向量情况（全0或全1）：当两个信号完全同步（全1或全0）时为完美相关
            if np.all(presence_a == presence_a[0]) and np.all(presence_b == presence_b[0]):
                # 两个信号都是常数（全1=完美同步，或全0=完全不出现）
                if presence_a[0] == 1.0 and presence_b[0] == 1.0:
                    # 完美正相关：两个代码总是在同一窗口出现
                    correlation = 1.0
                elif presence_a[0] == 0.0 and presence_b[0] == 0.0:
                    # 无法判断相关，样本不足
                    return None
                else:
                    # 一个全0一个全1，不可能同时出现
                    correlation = -1.0
            else:
                corr_matrix = np.corrcoef(presence_a, presence_b)
                correlation = corr_matrix[0, 1]
        except (ValueError, RuntimeWarning):
            return None

        if np.isnan(correlation):
            return None

        # 计算置信度（考虑样本量）
        n = num_windows
        if n > 5:
            confidence = abs(correlation) * np.sqrt(n / (n + 2))
        else:
            confidence = abs(correlation) * 0.5

        return CorrelationResult(
            code_a='',
            code_b='',
            correlation=correlation,
            sample_count=num_windows,
            confidence=confidence,
        )

    def compute_all_correlations(
        self,
        events_by_code: Dict[str, List],  # {error_code: [datetime, ...]}
        threshold: float = 0.7,
    ) -> List[CorrelationResult]:
        """
        计算所有错误码对之间的相关性

        Args:
            events_by_code: 按错误码分组的事件时间戳
            threshold: 相关系数阈值

        Returns:
            高度相关的错误码对列表
        """
        results = []
        codes = sorted(events_by_code.keys())

        for i, code_a in enumerate(codes):
            for code_b in codes[i + 1:]:
                result = self.compute_correlation(
                    events_by_code[code_a],
                    events_by_code[code_b],
                )
                if result:
                    result.code_a = code_a
                    result.code_b = code_b
                    if result.is_significant(threshold):
                        results.append(result)

        # 按相关系数绝对值排序
        results.sort(key=lambda x: abs(x.correlation), reverse=True)
        return results

    def get_highly_correlated_pairs(
        self,
        events_by_code: Dict[str, List],
        threshold: float = 0.7,
    ) -> List[Tuple[str, str, float]]:
        """
        获取高度相关的错误码对

        Returns:
            List of (code_a, code_b, correlation) tuples
        """
        results = self.compute_all_correlations(events_by_code, threshold)
        return [(r.code_a, r.code_b, r.correlation) for r in results]

    def compute_lag_correlation(
        self,
        events_a: List,
        events_b: List,
        max_lag_minutes: float = 10.0,
    ) -> Dict[str, float]:
        """
        计算带时间滞后的一致性（谁先谁后）

        Args:
            events_a: 错误码A的时间戳列表
            events_b: 错误码B的时间戳列表
            max_lag_minutes: 最大滞后时间（分钟）

        Returns:
            dict with 'lead_lag_score': positive=A leads B, negative=B leads A
        """
        if len(events_a) < 2 or len(events_b) < 2:
            return {'lead_lag_score': 0.0, 'avg_lead_seconds': 0.0}

        all_times = events_a + events_b
        time_min = min(all_times)
        time_max = max(all_times)
        duration_seconds = (time_max - time_min).total_seconds()

        num_windows = max(10, int(duration_seconds / self._window_seconds) + 1)
        window_size_seconds = duration_seconds / num_windows

        # 计算每个窗口内的平均时间差异
        time_diffs = []
        max_lag_seconds = max_lag_minutes * 60

        # 将所有时间转换为秒（float）
        def to_seconds(dt):
            return (dt - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds()

        time_min_s = to_seconds(time_min)
        window_edges_s = [time_min_s + i * window_size_seconds for i in range(num_windows + 1)]

        for i in range(num_windows):
            start_s = window_edges_s[i]
            end_s = window_edges_s[i + 1]

            a_in_window = [e for e in events_a if start_s <= to_seconds(e) < end_s]
            b_in_window = [e for e in events_b if start_s <= to_seconds(e) < end_s]

            if a_in_window and b_in_window:
                avg_a = sum([to_seconds(e) - start_s for e in a_in_window]) / len(a_in_window)
                avg_b = sum([to_seconds(e) - start_s for e in b_in_window]) / len(b_in_window)
                time_diffs.append(avg_a - avg_b)

        if not time_diffs:
            return {'lead_lag_score': 0.0, 'avg_lead_seconds': 0.0}

        avg_lead = sum(time_diffs) / len(time_diffs)

        # 计算领先/滞后得分：正值表示A领先B
        if abs(avg_lead) > max_lag_seconds:
            lead_lag_score = 0.0
        else:
            lead_lag_score = avg_lead / max_lag_seconds

        return {
            'lead_lag_score': lead_lag_score,
            'avg_lead_seconds': avg_lead,
        }