from __future__ import annotations

import os
import threading
from typing import Dict

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None


class RuntimeServiceEstimator:
    CPU_WEIGHTS = {
        "batch_auto_monitor": 0.42,
        "github_loop": 0.18,
        "ws_broadcaster": 0.25,
        "maintenance_loop": 0.15,
    }
    RAM_WEIGHTS = {
        "batch_auto_monitor": 0.45,
        "github_loop": 0.2,
        "ws_broadcaster": 0.22,
        "maintenance_loop": 0.13,
    }
    RAM_MAX_MB = {
        "batch_auto_monitor": 40.0,
        "github_loop": 20.0,
        "ws_broadcaster": 24.0,
        "maintenance_loop": 16.0,
    }
    RECLAIMABLE_RAM_FRACTION = 0.22

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._process = None
        if psutil is not None:
            try:
                self._process = psutil.Process(os.getpid())
                self._process.cpu_percent(interval=None)
            except Exception:
                self._process = None

    def _process_snapshot(self) -> tuple[float, float]:
        if self._process is None:
            return 0.0, 0.0
        with self._lock:
            try:
                cpu_raw = float(self._process.cpu_percent(interval=None))
                cores = max(1, int(os.cpu_count() or 1))
                cpu_pct = max(0.0, cpu_raw / float(cores))
                rss_bytes = float(self._process.memory_info().rss)
                rss_mb = max(0.0, rss_bytes / (1024.0 * 1024.0))
                return cpu_pct, rss_mb
            except Exception:
                return 0.0, 0.0

    def estimate_savings(
        self, enabled_map: Dict[str, bool]
    ) -> Dict[str, Dict[str, float]]:
        cpu_pct, rss_mb = self._process_snapshot()
        active_cpu_weight = sum(
            weight
            for service_id, weight in self.CPU_WEIGHTS.items()
            if bool(enabled_map.get(service_id, True))
        )
        active_ram_weight = sum(
            weight
            for service_id, weight in self.RAM_WEIGHTS.items()
            if bool(enabled_map.get(service_id, True))
        )
        reclaimable_ram_mb = max(0.0, rss_mb * self.RECLAIMABLE_RAM_FRACTION)

        estimates: Dict[str, Dict[str, float]] = {}
        for service_id in self.CPU_WEIGHTS:
            is_enabled = bool(enabled_map.get(service_id, True))
            if not is_enabled:
                estimates[service_id] = {
                    "estimated_cpu_pct": 0.0,
                    "estimated_ram_mb": 0.0,
                }
                continue

            cpu_share = 0.0
            if active_cpu_weight > 0:
                cpu_share = cpu_pct * self.CPU_WEIGHTS[service_id] / active_cpu_weight

            ram_share = 0.0
            if active_ram_weight > 0:
                ram_share = (
                    reclaimable_ram_mb
                    * self.RAM_WEIGHTS[service_id]
                    / active_ram_weight
                )
                ram_share = min(self.RAM_MAX_MB.get(service_id, ram_share), ram_share)

            estimates[service_id] = {
                "estimated_cpu_pct": round(max(0.0, cpu_share), 1),
                "estimated_ram_mb": round(max(0.0, ram_share), 1),
            }
        return estimates
