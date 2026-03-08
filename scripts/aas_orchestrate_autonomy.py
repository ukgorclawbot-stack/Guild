#!/usr/bin/env python3
"""
AAS Suite-Wide Autonomous Orchestrator

Coordinates all module autonomous runners and aggregates their status.
Can run modules in parallel or sequentially.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MODULES = [
    "Library",
    "Merlin",
    "Maelstrom",
    "Workbench",
    "MyFortress",
    "Guild",
    "AndroidApp",
]


def run_module_once(module_name: str, suite_root: Path, extra_args: list[str]) -> dict[str, Any]:
    """Run one module's autonomous cycle and return result."""
    module_root = suite_root / module_name
    script_name = f"{module_name.lower()}_autonomous.py"
    script_path = module_root / "scripts" / script_name
    
    if not script_path.exists():
        return {
            "module": module_name,
            "status": "not_found",
            "error": f"Script not found: {script_path}",
        }
    
    started = time.time()
    try:
        result = subprocess.run(
            [sys.executable, str(script_path), "--once"] + extra_args,
            cwd=str(module_root),
            capture_output=True,
            text=True,
            timeout=3600,
            check=False,
        )
        elapsed = time.time() - started
        
        # Parse output to get report path
        report_path = None
        for line in result.stdout.splitlines():
            if "autonomy" in line and ".json" in line:
                report_path = line.strip()
                break
        
        return {
            "module": module_name,
            "status": "ok" if result.returncode == 0 else "failed",
            "exit_code": result.returncode,
            "duration_sec": round(elapsed, 2),
            "report_path": report_path,
            "stdout_tail": result.stdout[-500:] if result.stdout else None,
            "stderr_tail": result.stderr[-500:] if result.stderr else None,
        }
    except subprocess.TimeoutExpired:
        return {
            "module": module_name,
            "status": "timeout",
            "duration_sec": 3600,
        }
    except Exception as e:
        return {
            "module": module_name,
            "status": "error",
            "error": str(e),
        }


def run_parallel(suite_root: Path, modules: list[str], extra_args: list[str], max_workers: int = 3):
    """Run multiple modules in parallel."""
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(run_module_once, mod, suite_root, extra_args): mod
            for mod in modules
        }
        for future in as_completed(futures):
            mod = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(f"✓ {mod}: {result['status']}")
            except Exception as e:
                results.append({
                    "module": mod,
                    "status": "error",
                    "error": str(e),
                })
                print(f"✗ {mod}: error")
    return results


def run_sequential(suite_root: Path, modules: list[str], extra_args: list[str]):
    """Run modules one by one."""
    results = []
    for mod in modules:
        print(f"Running {mod}...", flush=True)
        result = run_module_once(mod, suite_root, extra_args)
        results.append(result)
        print(f"  {result['status']}")
    return results


def aggregate_status(suite_root: Path) -> dict[str, Any]:
    """Aggregate status from all module autonomy runs."""
    autonomy_dir = suite_root / "runs" / "autonomy"
    if not autonomy_dir.exists():
        return {"status": "no_runs", "modules": []}
    
    module_status = {}
    for module in MODULES:
        pattern = f"{module.lower()}_cycle_*.json"
        reports = sorted(autonomy_dir.glob(pattern))
        if not reports:
            module_status[module] = {"status": "never_run"}
            continue
        
        latest = reports[-1]
        try:
            data = json.loads(latest.read_text(encoding="utf-8"))
            ok_count = sum(1 for t in data.get("tasks", []) if t.get("status") == "ok")
            failed_count = sum(1 for t in data.get("tasks", []) if t.get("status") == "failed")
            skipped_count = sum(1 for t in data.get("tasks", []) if t.get("status") == "skipped")
            
            module_status[module] = {
                "status": "ok" if failed_count == 0 else "degraded",
                "cycle_id": data.get("cycle_id"),
                "started_utc": data.get("started_utc"),
                "throttled": data.get("throttled", False),
                "tasks": {
                    "ok": ok_count,
                    "failed": failed_count,
                    "skipped": skipped_count,
                },
            }
        except Exception as e:
            module_status[module] = {"status": "error", "error": str(e)}
    
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "modules": module_status,
    }


def main():
    parser = argparse.ArgumentParser(description="AAS Suite-Wide Autonomous Orchestrator")
    parser.add_argument("--parallel", action="store_true", help="Run modules in parallel.")
    parser.add_argument("--max-workers", type=int, default=3, help="Max parallel workers.")
    parser.add_argument("--modules", nargs="+", choices=MODULES, help="Run specific modules only.")
    parser.add_argument("--status-only", action="store_true", help="Just show aggregated status.")
    parser.add_argument("--continuous", action="store_true", help="Run continuously (not implemented yet).")
    parser.add_argument("--interval-sec", type=int, default=3600, help="Interval between rounds.")
    
    # Pass-through args for module runners
    parser.add_argument("--threshold-percent", type=float, default=90.0)
    parser.add_argument("--consecutive-sec", type=int, default=30)
    parser.add_argument("--skip-heavy", action="store_true", help="Skip heavy tasks in all modules.")
    
    args, unknown = parser.parse_known_args()
    suite_root = Path(__file__).resolve().parents[1]  # Go up to AAS root
    
    if args.status_only:
        status = aggregate_status(suite_root)
        print(json.dumps(status, indent=2))
        return
    
    modules_to_run = args.modules or MODULES
    
    # Build extra args to pass through
    extra_args = []
    if args.threshold_percent != 90.0:
        extra_args.extend(["--threshold-percent", str(args.threshold_percent)])
    if args.consecutive_sec != 30:
        extra_args.extend(["--consecutive-sec", str(args.consecutive_sec)])
    if args.skip_heavy:
        extra_args.append("--skip-heavy")
    extra_args.extend(unknown)
    
    print(f"AAS Suite Orchestrator — running {len(modules_to_run)} modules")
    print(f"Mode: {'parallel' if args.parallel else 'sequential'}")
    print("=" * 80)
    
    while True:
        started = time.time()
        
        if args.parallel:
            results = run_parallel(suite_root, modules_to_run, extra_args, args.max_workers)
        else:
            results = run_sequential(suite_root, modules_to_run, extra_args)
        
        elapsed = time.time() - started
        
        print("\n" + "=" * 80)
        print(f"Round completed in {elapsed:.1f}s")
        ok_count = sum(1 for r in results if r["status"] == "ok")
        print(f"Summary: {ok_count}/{len(results)} modules ok")
        
        # Save orchestration report
        runs_dir = suite_root / "runs" / "orchestration"
        runs_dir.mkdir(parents=True, exist_ok=True)
        cycle_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report_path = runs_dir / f"orchestration_{cycle_id}.json"
        report_path.write_text(json.dumps({
            "cycle_id": cycle_id,
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "duration_sec": round(elapsed, 2),
            "mode": "parallel" if args.parallel else "sequential",
            "results": results,
        }, indent=2), encoding="utf-8")
        print(f"Report: {report_path}")
        
        if not args.continuous:
            break
        
        print(f"\nSleeping {args.interval_sec}s until next round...")
        time.sleep(args.interval_sec)


if __name__ == "__main__":
    main()
