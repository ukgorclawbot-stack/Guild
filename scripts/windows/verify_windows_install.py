import os
import sys
import socket
from pathlib import Path

def check_env():
    print("Checking environment...")
    if not Path(".env").exists():
        print("FAIL: .env file missing")
        return False
    print("PASS: .env file exists")
    return True

def check_modules():
    print("Checking modules...")
    modules = [
        "fastapi", "uvicorn", "pydantic", "loguru", "nats"
    ]
    failed = False
    for mod in modules:
        try:
            __import__(mod)
            print(f"PASS: {mod}")
        except ImportError:
            print(f"FAIL: {mod}")
            failed = True
    return not failed

def check_ports():
    print("Checking ports...")
    ports = [8000, 50051]
    failed = False
    for port in ports:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                print(f"PASS: Port {port} is free")
        except OSError:
            print(f"FAIL: Port {port} is already in use")
            failed = True
    return not failed

def main():
    print("=== AAS Windows Install Verification ===")
    
    ok1 = check_env()
    ok2 = check_modules()
    ok3 = check_ports()
    
    if ok1 and ok2 and ok3:
        print("\nAll checks passed successfully!")
        sys.exit(0)
    else:
        print("\nSome checks failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
