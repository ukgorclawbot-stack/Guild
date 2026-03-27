#!/usr/bin/env python3
"""
Phase 5C: Register Orchestration Director and Swarm Tasks with Windows Task Scheduler

This script registers the Guild Orchestration Director and swarm heartbeat emission
as scheduled tasks for autonomous 24/7 operation.

Usage:
  python scripts/register_scheduled_tasks.py [--unregister] [--verify]
"""

import subprocess
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[1]

# Task configurations
TASKS = {
    "AAS-Orchestration-Director": {
        "description": "Phase 5 Guild Orchestration Director - Autonomous system orchestration",
        "script": "scripts/guild_orchestration_director.py",
        "frequency": "HOURLY",
        "interval": 1,
        "start_time": "09:00",  # Start at 9 AM
        "run_at_logon": True,
        "run_with_highest_privileges": True,
    },
    "AAS-Swarm-Heartbeat-Emitter": {
        "description": "Phase 5A Swarm Membership - Periodic heartbeat emission",
        "script": "scripts/swarm_heartbeat_emitter.py",
        "frequency": "HOURLY",
        "interval": 1,
        "start_time": "09:00",
        "run_at_logon": True,
        "run_with_highest_privileges": False,
    },
}


def _get_python_exe() -> str:
    """Get the Python executable path."""
    return sys.executable


def _get_task_action(task_name: str, script_path: Path) -> str:
    """Generate the task action XML."""
    python_exe = _get_python_exe()
    script_abs = REPO_ROOT / script_path

    return f"""
  <Actions Context="Author">
    <Exec>
      <Command>"{python_exe}"</Command>
      <Arguments>"{script_abs}"</Arguments>
      <WorkingDirectory>{REPO_ROOT}</WorkingDirectory>
    </Exec>
  </Actions>
    """.strip()


def _get_task_triggers(frequency: str, interval: int, start_time: str) -> str:
    """Generate the task trigger XML."""
    hour, minute = start_time.split(":")

    if frequency == "HOURLY":
        return f"""
  <Triggers>
    <TimeTrigger>
      <StartBoundary>2026-03-27T{hour}:{minute}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>{interval}</DaysInterval>
      </ScheduleByDay>
    </TimeTrigger>
  </Triggers>
        """.strip()
    elif frequency == "MINUTELY":
        return f"""
  <Triggers>
    <TimeTrigger>
      <StartBoundary>2026-03-27T{hour}:{minute}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByMinute>
        <Interval>{interval}</Interval>
      </ScheduleByMinute>
    </TimeTrigger>
  </Triggers>
        """.strip()
    else:
        return f"""
  <Triggers>
    <TimeTrigger>
      <StartBoundary>2026-03-27T{hour}:{minute}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </TimeTrigger>
  </Triggers>
        """.strip()


def _get_task_xml(task_name: str, config: dict) -> str:
    """Generate the complete task XML."""
    script_path = Path(config["script"])
    triggers = _get_task_triggers(
        config["frequency"], config["interval"], config["start_time"]
    )
    action = _get_task_action(task_name, script_path)

    run_level = (
        "HighestAvailable"
        if config.get("run_with_highest_privileges")
        else "LeastPrivilege"
    )

    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Date>2026-03-27T00:00:00</Date>
    <Author>OpenCode Agent - Phase 5C</Author>
    <Version>1.0.0</Version>
    <Description>{config["description"]}</Description>
    <URI>\\AAS\\{task_name}</URI>
  </RegistrationInfo>
  <Triggers>
    <BootTrigger>
      <Enabled>{str(config.get("run_at_logon", False)).lower()}</Enabled>
    </BootTrigger>
    <TimeTrigger>
      <StartBoundary>2026-03-27T09:00:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>S-1-5-21-3623811015-3361044348-30300820-1001</UserId>
      <LogonType>Interactive</LogonType>
      <RunLevel>{run_level}</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <NetworkSettings>
      <Name>Domain Network</Name>
      <Id>1</Id>
    </NetworkSettings>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <Duration>PT10M</Duration>
      <WaitTimeout>PT1H</WaitTimeout>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>5</Priority>
    <RestartOnFailure>
      <Interval>PT30M</Interval>
      <Count>3</Count>
    </RestartOnFailure>
  </Settings>
{action}
</Task>"""

    return xml


def register_task(task_name: str, task_xml: str) -> bool:
    """Register a task with Windows Task Scheduler."""
    try:
        # Save XML to temporary file
        temp_file = Path(f".opencode/temp_{task_name}.xml")
        temp_file.parent.mkdir(parents=True, exist_ok=True)
        temp_file.write_text(task_xml, encoding="utf-16-le")

        # Register task
        cmd = [
            "schtasks",
            "/create",
            f"/tn",
            f"AAS\\{task_name}",
            f"/xml",
            str(temp_file),
            "/f",  # Force (overwrite if exists)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        temp_file.unlink()  # Clean up

        if result.returncode == 0:
            print(f"[OK] Registered task: {task_name}")
            return True
        else:
            print(f"[ERROR] Failed to register {task_name}")
            print(f"  stdout: {result.stdout}")
            print(f"  stderr: {result.stderr}")
            return False
    except Exception as e:
        print(f"[ERROR] Exception registering {task_name}: {e}")
        return False


def unregister_task(task_name: str) -> bool:
    """Unregister a task from Windows Task Scheduler."""
    try:
        cmd = [
            "schtasks",
            "/delete",
            f"/tn",
            f"AAS\\{task_name}",
            "/f",  # Force without confirmation
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode == 0:
            print(f"[OK] Unregistered task: {task_name}")
            return True
        else:
            print(f"[ERROR] Failed to unregister {task_name}")
            print(f"  stdout: {result.stdout}")
            print(f"  stderr: {result.stderr}")
            return False
    except Exception as e:
        print(f"[ERROR] Exception unregistering {task_name}: {e}")
        return False


def verify_tasks() -> bool:
    """Verify that all tasks are registered."""
    try:
        cmd = ["schtasks", "/query", "/tn", "AAS", "/fo", "list"]
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode == 0:
            print("[OK] Task Scheduler query successful")
            print(result.stdout)
            return True
        else:
            print("[ERROR] Failed to query tasks")
            print(f"  stderr: {result.stderr}")
            return False
    except Exception as e:
        print(f"[ERROR] Exception verifying tasks: {e}")
        return False


def main(argv: Optional[list] = None) -> int:
    """Main entry point."""
    if argv is None:
        argv = sys.argv[1:]

    # Parse arguments
    unregister = "--unregister" in argv
    verify = "--verify" in argv

    if unregister:
        print("Unregistering AAS scheduled tasks...")
        success = all(unregister_task(name) for name in TASKS.keys())
        return 0 if success else 1

    if verify:
        print("Verifying AAS scheduled tasks...")
        return 0 if verify_tasks() else 1

    # Register tasks
    print("Registering AAS scheduled tasks for Phase 5C...")
    print(f"Repository: {REPO_ROOT}")
    print(f"Python: {_get_python_exe()}\n")

    all_success = True
    for task_name, config in TASKS.items():
        print(f"Preparing task: {task_name}")
        xml = _get_task_xml(task_name, config)
        if not register_task(task_name, xml):
            all_success = False

    if all_success:
        print("\n[OK] All tasks registered successfully!")
        print("\nRegistered tasks:")
        for task_name, config in TASKS.items():
            print(f"  - {task_name}: {config['description']}")
        print("\nTo verify: python scripts/register_scheduled_tasks.py --verify")
        print("To unregister: python scripts/register_scheduled_tasks.py --unregister")
    else:
        print("\n[ERROR] One or more tasks failed to register")

    return 0 if all_success else 1


if __name__ == "__main__":
    raise SystemExit(main())
