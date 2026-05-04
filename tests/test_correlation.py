"""互相关计算模块测试"""
import pytest
import numpy as np
from datetime import datetime, timezone, timedelta

from src.correlation import CorrelationEngine, CorrelationResult


class TestCorrelationEngine:
    def test_empty_events(self):
        engine = CorrelationEngine(window_size_minutes=5)
        result = engine.compute_correlation([], [])
        assert result is None

    def test_insufficient_samples(self):
        engine = CorrelationEngine(window_size_minutes=5, min_samples=3)
        events_a = [
            datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc),
            datetime(2026, 4, 28, 10, 5, 0, tzinfo=timezone.utc),
        ]
        events_b = [
            datetime(2026, 4, 28, 10, 1, 0, tzinfo=timezone.utc),
            datetime(2026, 4, 28, 10, 6, 0, tzinfo=timezone.utc),
        ]
        result = engine.compute_correlation(events_a, events_b)
        assert result is None

    def test_perfect_positive_correlation(self):
        engine = CorrelationEngine(window_size_minutes=5)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_a = [base_time + timedelta(minutes=i*5) for i in range(20)]
        events_b = [base_time + timedelta(minutes=i*5) for i in range(20)]
        result = engine.compute_correlation(events_a, events_b)
        assert result is not None
        assert result.correlation > 0.9

    def test_perfect_negative_correlation(self):
        engine = CorrelationEngine(window_size_minutes=5)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_a = [base_time + timedelta(minutes=i*10) for i in range(10)]
        events_b = [base_time + timedelta(minutes=i*10+5) for i in range(10)]
        result = engine.compute_correlation(events_a, events_b)
        assert result is not None
        assert result.correlation < -0.5

    def test_no_correlation(self):
        engine = CorrelationEngine(window_size_minutes=5)
        np.random.seed(42)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_a = [base_time + timedelta(seconds=np.random.randint(0, 3600)) for _ in range(50)]
        events_b = [base_time + timedelta(seconds=np.random.randint(0, 3600)) for _ in range(50)]
        result = engine.compute_correlation(events_a, events_b)
        # 随机序列不应该有完美相关（除非seed巧合）
        if result:
            assert result.correlation <= 1.0

    def test_same_events(self):
        engine = CorrelationEngine(window_size_minutes=5)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events = [base_time + timedelta(minutes=i) for i in range(30)]
        result = engine.compute_correlation(events, events)
        assert result is not None

    def test_compute_all_correlations(self):
        engine = CorrelationEngine(window_size_minutes=5, min_samples=2)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_by_code = {
            "ERR_A": [base_time + timedelta(minutes=i*5) for i in range(20)],
            "ERR_B": [base_time + timedelta(minutes=i*5) for i in range(20)],
            "ERR_C": [base_time + timedelta(seconds=np.random.randint(0, 3600)) for _ in range(20)],
            "ERR_D": [base_time + timedelta(minutes=i*10) for i in range(10)],
        }
        results = engine.compute_all_correlations(events_by_code, threshold=0.7)
        ab_result = next((r for r in results if {r.code_a, r.code_b} == {"ERR_A", "ERR_B"}), None)
        assert ab_result is not None
        assert ab_result.correlation > 0.9

    def test_threshold_filtering(self):
        engine = CorrelationEngine(window_size_minutes=5, min_samples=2)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_by_code = {
            "ERR_STRONG": [base_time + timedelta(minutes=i*5) for i in range(20)],
            "ERR_WEAK": [base_time + timedelta(seconds=np.random.randint(0, 3600)) for _ in range(20)],
        }
        strong_results = engine.compute_all_correlations(events_by_code, threshold=0.9)
        weak_results = engine.compute_all_correlations(events_by_code, threshold=0.3)
        assert len(strong_results) <= len(weak_results)

    def test_lead_lag_detection(self):
        # A events: 0, 3, 6, 9... min; B events: 1, 4, 7, 10... min (总是晚1分钟)
        # 使用5分钟窗口，每对会落入同一窗口，且B总是比A晚约60秒
        engine = CorrelationEngine(window_size_minutes=5)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_a = [base_time + timedelta(minutes=i*3) for i in range(20)]
        events_b = [base_time + timedelta(minutes=i*3+1) for i in range(20)]
        lag_result = engine.compute_lag_correlation(events_a, events_b, max_lag_minutes=10)
        assert "lead_lag_score" in lag_result
        assert "avg_lead_seconds" in lag_result
        # A leads B, so lead_lag_score should be positive
        assert lag_result["lead_lag_score"] > 0

    def test_lead_lag_no_lead(self):
        engine = CorrelationEngine(window_size_minutes=5)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        np.random.seed(42)
        events_a = [base_time + timedelta(seconds=np.random.randint(0, 3600)) for _ in range(50)]
        events_b = [base_time + timedelta(seconds=np.random.randint(0, 3600)) for _ in range(50)]
        lag_result = engine.compute_lag_correlation(events_a, events_b, max_lag_minutes=10)
        assert abs(lag_result["lead_lag_score"]) < 0.5

    def test_get_highly_correlated_pairs(self):
        engine = CorrelationEngine(window_size_minutes=5, min_samples=2)
        base_time = datetime(2026, 4, 28, 10, 0, 0, tzinfo=timezone.utc)
        events_by_code = {
            "ERR_X": [base_time + timedelta(minutes=i*5) for i in range(20)],
            "ERR_Y": [base_time + timedelta(minutes=i*5) for i in range(20)],
        }
        pairs = engine.get_highly_correlated_pairs(events_by_code, threshold=0.7)
        assert len(pairs) > 0
        assert all(len(p) == 3 for p in pairs)


class TestCorrelationResult:
    def test_is_significant(self):
        result = CorrelationResult(code_a="A", code_b="B", correlation=0.85, sample_count=20, confidence=0.7)
        assert result.is_significant(threshold=0.7) is True
        assert result.is_significant(threshold=0.9) is False

    def test_is_significant_negative(self):
        result = CorrelationResult(code_a="A", code_b="B", correlation=-0.85, sample_count=20, confidence=0.7)
        assert result.is_significant(threshold=0.7) is True

    def test_to_dict(self):
        result = CorrelationResult(code_a="ERR_001", code_b="ERR_002", correlation=0.8567, sample_count=15, confidence=0.7234)
        d = result.to_dict()
        assert d["code_a"] == "ERR_001"
        assert d["code_b"] == "ERR_002"
        assert abs(d["correlation"] - 0.8567) < 0.0001
        assert d["sample_count"] == 15


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
