import subprocess
import sys
import os
import time
from typing import Dict, Optional
from pathlib import Path
from loguru import logger

class ResourceManager:
    """
    Manages the lifecycle of AAS sub-modules (Guild, Merlin, Maelstrom).
    Allows waking up modules on demand and shutting them down to save resources.
    """

    def __init__(self, root_dir: str = "."):
        self.root_dir = Path(root_dir).resolve()
        self.processes: Dict[str, subprocess.Popen] = {}
        self.module_paths = {
            "guild": self.root_dir / "guild",
            "merlin": self.root_dir / "Merlin",
            "maelstrom": self.root_dir / "Maelstrom",
        }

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

    def get_status(self) -> Dict[str, str]:
        """Get status of all modules."""
        status = {}
        for name, proc in self.processes.items():
            if proc.poll() is None:
                status[name] = "running"
            else:
                status[name] = "stopped"
        return status

if __name__ == "__main__":
    # Simple test
    manager = ResourceManager()
    logger.info("Resource Manager initialized.")
    # manager.start_module("guild") # Uncomment to test
