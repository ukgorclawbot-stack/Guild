# Windows Setup Guide

This guide will walk you through setting up Aaroneous Automation Suite (AAS) on a fresh Windows machine.

## Prerequisites
- **Python 3.11+**: Download the installer from [python.org](https://www.python.org/downloads/windows/). Ensure you check the box that says **"Add python.exe to PATH"** during installation.
- **Git** (optional): Recommended for downloading the repository updates easily.

## Installation Steps

1. **Download AAS**: Clone the repository or extract the runtime zip payload to a directory of your choice.
   ```powershell
   git clone https://github.com/Aarogaming/AaroneousAutomationSuite.git
   cd AaroneousAutomationSuite
   ```

2. **Run the Setup Script**: Open PowerShell (preferably as Administrator) and run the setup script.
   ```powershell
   # Install only core components
   .\scripts\windows\setup_windows_env.ps1

   # Or install ALL components (including ML, UI, Automation)
   .\scripts\windows\setup_windows_env.ps1 -Full
   ```
   *Note: This script will automatically create a virtual environment (`.venv`), install dependencies, copy `.env.example` to `.env`, and create necessary data directories.*

3. **Configure Settings**: 
   Open the `.env` file in the root directory and update it with your settings, specifically filling out any missing API keys (e.g., `OPENAI_API_KEY`).

4. **Start the Hub**:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   python hub.py
   ```

## NATS Server Auto-Start
By default, `.env` contains `AAS_NATS_AUTOSTART=true`. When you start the Hub, it will automatically attempt to download the official Windows NATS binary (`nats-server.exe`) to `nats/bin/` and launch it in the background to handle inter-agent communication. No Docker required!

## Troubleshooting

### C++ Build Tools Error
If you receive a red error during PIP installation that says "Microsoft Visual C++ 14.0 or greater is required", you are missing the Windows build tools needed to compile certain Python C-extensions from source.
**Fix**: Install the Build Tools from [Visual Studio C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/). Check "Desktop development with C++" during installation.

### Port Conflicts
If you have another NATS server running, you may see port binding errors. Open `.env` and change `AGENT_BUS_URL` port, or disable autostart:
```env
AAS_NATS_AUTOSTART=false
```
