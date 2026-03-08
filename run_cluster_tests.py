#!/usr/bin/env python3
"""
NATS JetStream Cluster Test Runner

Usage:
    python3 run_cluster_tests.py [command] [options]

Commands:
    setup       - Start 3-node NATS cluster
    teardown    - Stop and remove cluster
    test        - Run cluster tests
    logs        - Show cluster logs
    shell       - Open shell to test container
    pause NODE  - Pause a cluster node (1, 2, or 3)
    resume NODE - Resume a paused node
    kill NODE   - Kill a cluster node

Example:
    python3 run_cluster_tests.py setup           # Start cluster
    python3 run_cluster_tests.py test            # Run tests
    python3 run_cluster_tests.py pause 2         # Pause node 2
    python3 run_cluster_tests.py resume 2        # Resume node 2
    python3 run_cluster_tests.py teardown        # Stop cluster
"""

import subprocess
import sys
import os
import time
import argparse

def run_command(cmd, check=True):
    """Run a shell command."""
    print(f"$ {' '.join(cmd)}")
    result = subprocess.run(cmd, check=check)
    return result.returncode

def setup_cluster():
    """Start 3-node NATS cluster."""
    print("Starting 3-node NATS JetStream cluster...")
    return run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "up", "-d"])

def teardown_cluster():
    """Stop and remove cluster."""
    print("Stopping NATS JetStream cluster...")
    return run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "down", "-v"])

def run_tests():
    """Run cluster tests."""
    print("Running cluster tests...")
    env = os.environ.copy()
    env["NATS_SERVERS"] = "nats://localhost:4222,nats://localhost:4223,nats://localhost:4224"
    
    result = subprocess.run([
        sys.executable, "-m", "pytest",
        "tests/test_jetstream_clustering.py",
        "-v", "--tb=short"
    ], env=env)
    
    return result.returncode

def show_logs():
    """Show cluster logs."""
    print("NATS Cluster logs:")
    run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "logs", "-f"], check=False)

def open_shell():
    """Open shell to test container."""
    print("Opening shell to test container...")
    run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "exec", "test-runner", "bash"], check=False)

def pause_node(node_id):
    """Pause a cluster node."""
    container = f"nats-server-{node_id}"
    print(f"Pausing {container}...")
    return run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "pause", container])

def resume_node(node_id):
    """Resume a paused node."""
    container = f"nats-server-{node_id}"
    print(f"Resuming {container}...")
    return run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "unpause", container])

def kill_node(node_id):
    """Kill a cluster node."""
    container = f"nats-server-{node_id}"
    print(f"Killing {container}...")
    return run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "kill", container])

def restart_node(node_id):
    """Restart a killed node."""
    container = f"nats-server-{node_id}"
    print(f"Restarting {container}...")
    return run_command(["docker-compose", "-f", "docker-compose.jetstream.yml", "up", "-d", container])

def main():
    parser = argparse.ArgumentParser(description="NATS JetStream Cluster Test Runner")
    parser.add_argument("command", nargs="?", default="help", 
                       choices=["setup", "teardown", "test", "logs", "shell", "pause", "resume", "kill", "restart", "health"])
    parser.add_argument("node", nargs="?", type=int, choices=[1, 2, 3],
                       help="Node ID (1, 2, or 3) for pause/resume/kill/restart commands")
    parser.add_argument("--no-setup", action="store_true", help="Skip cluster setup before tests")
    
    args = parser.parse_args()
    
    if args.command == "help" or args.command is None:
        print(__doc__)
        sys.exit(0)
    
    if args.command == "setup":
        sys.exit(setup_cluster())
    
    elif args.command == "teardown":
        sys.exit(teardown_cluster())
    
    elif args.command == "test":
        if not args.no_setup:
            print("Setting up cluster first...")
            setup_cluster()
            print("Waiting for cluster to be ready...")
            time.sleep(10)
        
        result = run_tests()
        
        if not args.no_setup:
            print("\nTearing down cluster...")
            teardown_cluster()
        
        sys.exit(result)
    
    elif args.command == "logs":
        sys.exit(show_logs())
    
    elif args.command == "shell":
        sys.exit(open_shell())
    
    elif args.command == "pause":
        if not args.node:
            print("Error: Node ID required for pause command")
            sys.exit(1)
        sys.exit(pause_node(args.node))
    
    elif args.command == "resume":
        if not args.node:
            print("Error: Node ID required for resume command")
            sys.exit(1)
        sys.exit(resume_node(args.node))
    
    elif args.command == "kill":
        if not args.node:
            print("Error: Node ID required for kill command")
            sys.exit(1)
        sys.exit(kill_node(args.node))
    
    elif args.command == "restart":
        if not args.node:
            print("Error: Node ID required for restart command")
            sys.exit(1)
        sys.exit(restart_node(args.node))
    
    elif args.command == "health":
        print("Checking cluster health...")
        for i in range(1, 4):
            port = 8222 if i == 1 else 8222 + (i - 1)
            url = f"http://localhost:{8221 + i}/"
            print(f"  Server {i}: {url}")
        sys.exit(0)

if __name__ == "__main__":
    main()
