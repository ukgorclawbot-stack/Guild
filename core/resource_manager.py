import subprocess
import sys
import os
import time
from typing import Dict, Optional, Any
from pathlib import Path
from loguru import logger

from core.manager_health_protocol import (
    ManagerHealthContract,
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
    ValidationReport,
    ValidationResult,
    LifecycleState,
)


class ResourceManager(ManagerHealthContract, LifecycleStateMixin):
    """
    Manages the lifecycle of AAS sub-modules (Guild, Merlin, Maelstrom).
    Allows waking up modules on demand and shutting them down to save resources.
    
    Now implements ManagerHealthContract for standardized health/lifecycle reporting.
    """

    def __init__(self, root_dir: str = "."):
        LifecycleStateMixin.__init__(self)
        self.root_dir = Path(root_dir).resolve()
        self.processes: Dict[str, subprocess.Popen] = {}
        self.module_paths = {
            "guild": self.root_dir / "guild",
            "merlin": self.root_dir / "Merlin",
            "maelstrom": self.root_dir / "Maelstrom",
        }
        self._transition_state(LifecycleState.UNINITIALIZED)

    def start_module(self, module_name: str) -> bool:
        """Start a module if it's not already running."""
        module_name = module_name.lower()
        if module_name in self.processes and self.processes[module_name].poll() is None:
            logger.info(f"Module {module_name} is already running.")
            return True

        logger.info(f"Starting module: {module_name}")
        
        try:
            if module_name == "guild":
                # Guild entry point (assuming core.py or similar)
                # For now, we'll just run a dummy check or the actual entry point if known
                cmd = [sys.executable, "-m", "guild.core"] 
                cwd = self.root_dir
            elif module_name == "merlin":
                # Merlin entry point
                cmd = [sys.executable, "merlin_api_server.py"]
                cwd = self.module_paths["merlin"]
            elif module_name == "maelstrom":
                # Maelstrom entry point (assuming built executable)
                # This path might need adjustment based on build output
                exe_path = self.module_paths["maelstrom"] / "MaelstromBot.Server" / "bin" / "Debug" / "net9.0" / "MaelstromBot.Server.exe"
                if not exe_path.exists():
                     # Fallback to AutoWizard101 path if Maelstrom submodule isn't built
                     exe_path = Path("../Games/AutoWizard101/MaelstromBot.Server/bin/Debug/net9.0/MaelstromBot.Server.exe").resolve()
                
                if not exe_path.exists():
                    logger.error(f"Maelstrom executable not found at {exe_path}")
                    return False
                
                cmd = [str(exe_path)]
                cwd = exe_path.parent
            else:
                logger.error(f"Unknown module: {module_name}")
                return False

            # Launch process
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            self.processes[module_name] = proc
            logger.success(f"Module {module_name} started with PID {proc.pid}")
            return True

        except Exception as e:
            logger.error(f"Failed to start {module_name}: {e}")
            return False

    def stop_module(self, module_name: str) -> bool:
        """Stop a running module."""
        module_name = module_name.lower()
        proc = self.processes.get(module_name)
        
        if not proc:
            logger.info(f"Module {module_name} is not running.")
            return True

        logger.info(f"Stopping module: {module_name}")
        try:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            
            del self.processes[module_name]
            logger.success(f"Module {module_name} stopped.")
            return True
        except Exception as e:
            logger.error(f"Failed to stop {module_name}: {e}")
            return False

    def stop_all(self):
        """Stop all managed modules."""
        for module in list(self.processes.keys()):
            self.stop_module(module)
    
    # ============================================================================
    # ManagerHealthContract Implementation
    # ============================================================================
    
    def get_status(self) -> Dict[str, Any]:
        """Get comprehensive status using health protocol."""
        builder = StatusPayloadBuilder("ResourceManager")
        
        # Add lifecycle state
        payload = builder.with_lifecycle_state(self.get_lifecycle_state())
        
        # Add health status
        payload = payload.with_health_status(self._compute_health())
        
        # Add module statuses as metrics
        for name, proc in self.processes.items():
            is_running = proc.poll() is None
            payload = payload.with_metric(f"{name}_running", is_running)
        
        # Add total active modules
        active_count = sum(1 for proc in self.processes.values() if proc.poll() is None)
        payload = payload.with_metric("active_modules", active_count)
        payload = payload.with_metric("total_modules", len(self.processes))
        
        # Add module paths as config
        for name, path in self.module_paths.items():
            payload = payload.with_config(f"{name}_path", str(path))
        
        return payload.build()
    
    def validate(self) -> ValidationReport:
        """Validate resource manager configuration."""
        report = ValidationReport(
            result=ValidationResult.VALID,
            valid=True,
            message="ResourceManager configuration valid",
        )
        
        # Check module paths exist
        for name, path in self.module_paths.items():
            if not path.exists():
                report.add_warning(f"Module path does not exist: {name} -> {path}")
        
        # Check for zombie processes
        for name, proc in self.processes.items():
            if proc.poll() is not None:
                report.add_warning(f"Module process terminated unexpectedly: {name}")
        
        return report
    
    def health_check(self) -> HealthCheckResult:
        """Perform health check on resource manager."""
        # Check if any expected processes are down
        all_healthy = True
        for name, proc in self.processes.items():
            if proc.poll() is not None:
                all_healthy = False
                break
        
        result = HealthCheckResult(
            status=HealthStatus.HEALTHY if all_healthy else HealthStatus.DEGRADED,
            is_healthy=all_healthy,
            message="All modules operational" if all_healthy else "Some modules not running",
        )
        
        # Add individual module checks
        for name, proc in self.processes.items():
            is_running = proc.poll() is None
            result.add_check(f"{name}_running", is_running)
        
        return result
    
    def start(self) -> None:
        """Start the resource manager (lifecycle method)."""
        self._transition_state(LifecycleState.STARTING)
        logger.info("ResourceManager starting...")
        # Initialization already done in __init__
        self._transition_state(LifecycleState.RUNNING)
        logger.success("ResourceManager started")
    
    def stop(self) -> None:
        """Stop the resource manager and all modules."""
        self._transition_state(LifecycleState.STOPPING)
        logger.info("ResourceManager stopping...")
        self.stop_all()
        self._transition_state(LifecycleState.STOPPED)
        logger.success("ResourceManager stopped")
    
    def _compute_health(self) -> HealthStatus:
        """Compute current health status."""
        if not self.is_running() and not self.is_uninitialized():
            return HealthStatus.UNHEALTHY
        
        # Check if any processes are unexpectedly terminated
        failed_processes = sum(1 for proc in self.processes.values() if proc.poll() is not None)
        
        if failed_processes == 0:
            return HealthStatus.HEALTHY
        elif failed_processes < len(self.processes) / 2:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.UNHEALTHY

if __name__ == "__main__":
    # Simple test
    manager = ResourceManager()
    logger.info("Resource Manager initialized.")
    # manager.start_module("guild") # Uncomment to test
