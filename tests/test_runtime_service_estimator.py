from __future__ import annotations

from core.runtime_service_estimator import RuntimeServiceEstimator


class _DeterministicEstimator(RuntimeServiceEstimator):
    def __init__(self, cpu_pct: float, rss_mb: float) -> None:
        super().__init__()
        self._cpu_pct = cpu_pct
        self._rss_mb = rss_mb

    def _process_snapshot(self) -> tuple[float, float]:
        return self._cpu_pct, self._rss_mb


def test_estimate_savings_enabled_services_have_positive_estimates() -> None:
    estimator = _DeterministicEstimator(cpu_pct=12.0, rss_mb=800.0)
    enabled = {
        "batch_auto_monitor": True,
        "github_loop": True,
        "ws_broadcaster": True,
        "maintenance_loop": True,
    }
    savings = estimator.estimate_savings(enabled)
    assert savings["batch_auto_monitor"]["estimated_cpu_pct"] > 0
    assert savings["batch_auto_monitor"]["estimated_ram_mb"] > 0
    assert savings["github_loop"]["estimated_cpu_pct"] > 0


def test_estimate_savings_disabled_service_reports_zero() -> None:
    estimator = _DeterministicEstimator(cpu_pct=10.0, rss_mb=500.0)
    enabled = {
        "batch_auto_monitor": True,
        "github_loop": False,
        "ws_broadcaster": True,
        "maintenance_loop": True,
    }
    savings = estimator.estimate_savings(enabled)
    assert savings["github_loop"]["estimated_cpu_pct"] == 0.0
    assert savings["github_loop"]["estimated_ram_mb"] == 0.0
