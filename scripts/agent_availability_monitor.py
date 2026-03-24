#!/usr/bin/env python3
"""
Agent Availability Monitor: Check status of API and Local LLM providers.
Prioritizes API agents and falls back to LM Studio.
"""

import sys
import json
import urllib.request
import urllib.error
import time
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

# Constants
OPENAI_URL = "https://api.openai.com/v1/models"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models?key="
LM_STUDIO_URL = "http://localhost:1234/v1/models"
OLLAMA_URL = "http://localhost:11434/api/tags"

def load_dotenv(repo_root: Path) -> Dict[str, str]:
    env = {}
    for name in (".env", ".env.local"):
        path = repo_root / name
        if path.exists():
            try:
                for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip("'\"")
            except Exception:
                pass
    return env

def check_openai(api_key: str) -> bool:
    if not api_key: return False
    req = urllib.request.Request(OPENAI_URL, headers={"Authorization": f"Bearer {api_key}"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except:
        return False

def check_gemini(api_key: str) -> bool:
    if not api_key: return False
    # Basic check for Gemini API key validity by listing models
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return resp.status == 200
    except:
        return False

def check_local(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as resp:
            return resp.status == 200
    except:
        return False

def get_status():
    repo_root = Path(__file__).resolve().parent.parent
    env = load_dotenv(repo_root)
    
    openai_key = env.get("OPENAI_API_KEY")
    gemini_key = env.get("GEMINI_API_KEY")
    
    # Check providers
    results = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "providers": {
            "openai": {
                "status": "available" if check_openai(openai_key) else "unavailable",
                "priority": 1,
                "type": "api"
            },
            "gemini": {
                "status": "available" if check_gemini(gemini_key) else "unavailable",
                "priority": 1,
                "type": "api"
            },
            "lm_studio": {
                "status": "available" if check_local(LM_STUDIO_URL) else "unavailable",
                "priority": 2,
                "type": "local"
            },
            "ollama": {
                "status": "available" if check_local(OLLAMA_URL) else "unavailable",
                "priority": 2,
                "type": "local"
            },
        }
    }
    
    # Determine best agent
    best_provider = None
    best_priority = 999
    
    for p, data in results["providers"].items():
        if data["status"] == "available":
            if data["priority"] < best_priority:
                best_provider = p
                best_priority = data["priority"]
            
    results["best_provider"] = best_provider
    
    # Model suggestions and connection details based on best provider
    if best_provider == "openai":
        results["suggested_model"] = "gpt-4o"
        results["suggested_base_url"] = "https://api.openai.com/v1"
        results["suggested_api_key_env"] = "OPENAI_API_KEY"
    elif best_provider == "gemini":
        results["suggested_model"] = "gemini-2.0-flash"
        # Using the standard Google AI Studio endpoint or a local proxy if configured
        results["suggested_base_url"] = "https://generativelanguage.googleapis.com/v1beta/openai"
        results["suggested_api_key_env"] = "GEMINI_API_KEY"
    elif best_provider == "lm_studio":
        results["suggested_model"] = "local-model"
        results["suggested_base_url"] = "http://localhost:1234/v1"
        results["suggested_api_key_env"] = None
    elif best_provider == "ollama":
        results["suggested_model"] = "mistral"
        results["suggested_base_url"] = "http://localhost:11434/v1"
        results["suggested_api_key_env"] = None
    else:
        results["suggested_model"] = None
        results["suggested_base_url"] = None
        results["suggested_api_key_env"] = None
        
    return results

def main():
    status = get_status()
    
    # Pretty print to stdout
    print(json.dumps(status, indent=2))
    
    # Save to artifacts for consumption by policy orchestrator
    artifact_path = Path("artifacts/agent_availability_status.json")
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    
    # Also emit a simple flag file for quick shell checks
    flag_path = Path("artifacts/best_agent.txt")
    flag_path.write_text(str(status.get("best_provider", "none")), encoding="utf-8")

if __name__ == "__main__":
    main()
