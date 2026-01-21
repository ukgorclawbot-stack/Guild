"""
OpenCode Multi-Window Plugin for AAS

This plugin enables parallel OpenCode agent execution across multiple editor windows,
with support for labor retry mechanisms and window session management.

Features:
- Spawn multiple VSCode/editor instances
- Manage window positions and states
- Session persistence for crash recovery
- Inter-window coordination via contracts
"""

import os
import sys
import json
import time
import subprocess
import platform
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from dataclasses import dataclass, asdict
from loguru import logger

# Platform-specific window management
if platform.system() == "Windows":
    try:
        import win32gui
        import win32con
        import win32process
        WINDOWS_AVAILABLE = True
    except ImportError:
        logger.warning("pywin32 not available, using fallback window management")
        WINDOWS_AVAILABLE = False
else:
    WINDOWS_AVAILABLE = False


@dataclass
class WindowConfig:
    """Configuration for a single editor window"""
    window_id: str
    editor_path: str  # Path to editor executable (code.exe, code-insiders.exe, etc.)
    workspace_path: str
    position: Tuple[int, int]  # (x, y)
    size: Tuple[int, int]  # (width, height)
    extensions: List[str]  # VSCode extensions to load
    contract_path: Optional[str] = None
    process_id: Optional[int] = None
    hwnd: Optional[int] = None  # Windows handle


@dataclass
class MultiWindowSession:
    """Session state for multi-window orchestration"""
    session_id: str
    windows: List[WindowConfig]
    created_at: float
    last_update: float
    status: str  # "active", "paused", "completed", "failed"


class WindowManager:
    """Manages multiple editor windows for parallel OpenCode execution"""
    
    def __init__(self, session_dir: str = "artifacts/opencode_sessions"):
        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.active_windows: Dict[str, WindowConfig] = {}
        self.session: Optional[MultiWindowSession] = None
        
    def create_session(self, session_id: str, window_configs: List[WindowConfig]) -> MultiWindowSession:
        """Create a new multi-window session"""
        self.session = MultiWindowSession(
            session_id=session_id,
            windows=window_configs,
            created_at=time.time(),
            last_update=time.time(),
            status="active"
        )
        self._save_session()
        logger.info(f"Created multi-window session: {session_id} with {len(window_configs)} windows")
        return self.session
    
    def load_session(self, session_id: str) -> Optional[MultiWindowSession]:
        """Load an existing session from disk"""
        session_file = self.session_dir / f"{session_id}.json"
        if not session_file.exists():
            logger.warning(f"Session file not found: {session_file}")
            return None
        
        with open(session_file, "r") as f:
            data = json.load(f)
        
        self.session = MultiWindowSession(
            session_id=data["session_id"],
            windows=[WindowConfig(**w) for w in data["windows"]],
            created_at=data["created_at"],
            last_update=data["last_update"],
            status=data["status"]
        )
        logger.info(f"Loaded session: {session_id}")
        return self.session
    
    def _save_session(self):
        """Persist session state to disk"""
        if not self.session:
            return
        
        session_file = self.session_dir / f"{self.session.session_id}.json"
        data = {
            "session_id": self.session.session_id,
            "windows": [asdict(w) for w in self.session.windows],
            "created_at": self.session.created_at,
            "last_update": time.time(),
            "status": self.session.status
        }
        
        with open(session_file, "w") as f:
            json.dump(data, f, indent=2)
    
    def spawn_window(self, config: WindowConfig) -> bool:
        """Spawn a new editor window with the given configuration"""
        try:
            # Build command to launch editor
            cmd = [config.editor_path]
            
            # Add workspace folder
            if config.workspace_path:
                cmd.append(config.workspace_path)
            
            # Add extensions (VSCode specific)
            for ext in config.extensions:
                cmd.extend(["--install-extension", ext])
            
            # Launch the process
            logger.info(f"Spawning window {config.window_id}: {' '.join(cmd)}")
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NEW_CONSOLE if platform.system() == "Windows" else 0
            )
            
            config.process_id = process.pid
            
            # Wait a moment for window to appear
            time.sleep(2)
            
            # Try to find and position the window (Windows only)
            if WINDOWS_AVAILABLE and platform.system() == "Windows":
                hwnd = self._find_window_by_pid(process.pid)
                if hwnd:
                    config.hwnd = hwnd
                    self._set_window_position(hwnd, config.position, config.size)
            
            self.active_windows[config.window_id] = config
            logger.info(f"Window {config.window_id} spawned successfully (PID: {process.pid})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to spawn window {config.window_id}: {e}")
            return False
    
    def _find_window_by_pid(self, pid: int) -> Optional[int]:
        """Find window handle by process ID (Windows only)"""
        if not WINDOWS_AVAILABLE:
            return None
        
        def callback(hwnd, results):
            _, found_pid = win32process.GetWindowThreadProcessId(hwnd)
            if found_pid == pid and win32gui.IsWindowVisible(hwnd):
                results.append(hwnd)
            return True
        
        results = []
        win32gui.EnumWindows(callback, results)
        return results[0] if results else None
    
    def _set_window_position(self, hwnd: int, position: Tuple[int, int], size: Tuple[int, int]):
        """Set window position and size (Windows only)"""
        if not WINDOWS_AVAILABLE:
            return
        
        try:
            x, y = position
            width, height = size
            win32gui.SetWindowPos(
                hwnd, 
                win32con.HWND_TOP,
                x, y, width, height,
                win32con.SWP_SHOWWINDOW
            )
            logger.debug(f"Window positioned at ({x}, {y}) with size ({width}x{height})")
        except Exception as e:
            logger.error(f"Failed to position window: {e}")
    
    def spawn_all(self) -> Dict[str, bool]:
        """Spawn all windows in the session"""
        if not self.session:
            logger.error("No active session")
            return {}
        
        results = {}
        for window_config in self.session.windows:
            results[window_config.window_id] = self.spawn_window(window_config)
        
        return results
    
    def close_window(self, window_id: str) -> bool:
        """Close a specific window"""
        if window_id not in self.active_windows:
            logger.warning(f"Window {window_id} not found in active windows")
            return False
        
        config = self.active_windows[window_id]
        
        try:
            if config.process_id:
                # Try graceful termination first
                if platform.system() == "Windows":
                    subprocess.run(["taskkill", "/PID", str(config.process_id), "/T"], 
                                   timeout=5, check=False)
                else:
                    subprocess.run(["kill", str(config.process_id)], 
                                   timeout=5, check=False)
                
                logger.info(f"Closed window {window_id} (PID: {config.process_id})")
            
            del self.active_windows[window_id]
            return True
            
        except Exception as e:
            logger.error(f"Failed to close window {window_id}: {e}")
            return False
    
    def close_all(self):
        """Close all active windows"""
        window_ids = list(self.active_windows.keys())
        for window_id in window_ids:
            self.close_window(window_id)
        
        if self.session:
            self.session.status = "completed"
            self._save_session()


def multi_window_agent(contract: Dict[str, Any], log_file: Optional[str] = None) -> bool:
    """
    Main entry point for multi-window OpenCode execution.
    
    Contract schema:
    {
        "schemaName": "MultiWindowOrchestration",
        "session_id": "unique-session-id",
        "windows": [
            {
                "window_id": "window-1",
                "editor_path": "code",
                "workspace_path": "/path/to/workspace",
                "position": [0, 0],
                "size": [1920, 1080],
                "extensions": ["github.copilot"],
                "contract_path": "/path/to/task-contract.json"
            }
        ],
        "mode": "parallel" | "sequential",
        "retry_policy": {
            "max_retries": 3,
            "backoff_multiplier": 2
        }
    }
    """
    try:
        session_id = contract.get("session_id", f"session-{int(time.time())}")
        windows_data = contract.get("windows", [])
        mode = contract.get("mode", "parallel")
        
        if not windows_data:
            logger.error("No windows defined in contract")
            return False
        
        # Parse window configurations
        window_configs = []
        for w in windows_data:
            window_configs.append(WindowConfig(
                window_id=w["window_id"],
                editor_path=w.get("editor_path", "code"),  # Default to VSCode
                workspace_path=w["workspace_path"],
                position=tuple(w.get("position", [0, 0])),
                size=tuple(w.get("size", [1920, 1080])),
                extensions=w.get("extensions", []),
                contract_path=w.get("contract_path")
            ))
        
        # Create window manager and session
        manager = WindowManager()
        manager.create_session(session_id, window_configs)
        
        # Spawn windows
        logger.info(f"Spawning {len(window_configs)} windows in {mode} mode")
        results = manager.spawn_all()
        
        # Check if all windows spawned successfully
        success = all(results.values())
        
        if log_file:
            with open(log_file, "a") as f:
                f.write(f"[multi_window] Session {session_id}: {results}\n")
        
        # Note: Actual OpenCode agent invocation would happen here
        # For now, windows remain open for manual interaction
        logger.info(f"Multi-window session {session_id} active. Windows: {list(results.keys())}")
        
        return success
        
    except Exception as e:
        logger.error(f"Multi-window agent failed: {e}")
        if log_file:
            with open(log_file, "a") as f:
                f.write(f"[multi_window] Error: {e}\n")
        return False


def register_agent():
    """Register this plugin with the OpenCode adapter"""
    return "multi_window", multi_window_agent


if __name__ == "__main__":
    # Test the multi-window plugin
    test_contract = {
        "schemaName": "MultiWindowOrchestration",
        "session_id": "test-session",
        "windows": [
            {
                "window_id": "window-1",
                "editor_path": "code",
                "workspace_path": ".",
                "position": [0, 0],
                "size": [960, 1080],
                "extensions": ["github.copilot"]
            },
            {
                "window_id": "window-2",
                "editor_path": "code",
                "workspace_path": ".",
                "position": [960, 0],
                "size": [960, 1080],
                "extensions": ["github.copilot"]
            }
        ],
        "mode": "parallel"
    }
    
    multi_window_agent(test_contract, log_file="test_multi_window.log")
