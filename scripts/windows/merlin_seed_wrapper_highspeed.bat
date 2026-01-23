@echo off
title Merlin Seed Task - HIGH SPEED MODE
echo [%date% %time%] Starting HIGH-SPEED Merlin Seed Task

cd /d "D:\Dev library\AaroneousAutomationSuite"

REM Activate virtual environment
if exist .venv\Scripts\activate.bat (
    echo [%date% %time%] Activating virtual environment
    call .venv\Scripts\activate.bat
    set PYTHON_CMD=.venv\Scripts\python.exe
) else (
    echo [%date% %time%] Using system Python
    set PYTHON_CMD=python
)

REM High-speed seeding with minimal delays
set RETRY_COUNT=0
set MAX_RETRIES=3

:RETRY_LOOP
if %RETRY_COUNT% GEQ %MAX_RETRIES% (
    echo [%date% %time%] Maximum retries reached. Exiting.
    exit /b 1
)

echo [%date% %time%] HIGH-SPEED Attempt %RETRY_COUNT% of %MAX_RETRIES%

REM Step 1: Quick model check
echo [%date% %time%] Quick model status check...
%PYTHON_CMD% scripts\check_and_load_lm_studio.py --endpoint "http://localhost:1234" >> logs\merlin_seed_task.log 2>&1
if errorlevel 1 (
    echo [%date% %time%] Model check failed, retrying in 2 minutes...
    timeout /t 120 /nobreak
    set /a RETRY_COUNT+=1
    goto RETRY_LOOP
)

REM Step 2: HIGH-SPEED seeding
echo [%date% %time%] Starting HIGH-SPEED seed generation...
%PYTHON_CMD% scripts\run_merlin_seed_until_enhanced.py --endpoint "http://localhost:1234" --prompt-set "scripts\eval\prompts_guild.json" --target 50000 --increment 1000 --repeat 13 --eta-window 5 --resource-aware --cpu-max 95 --mem-max 95 --resource-wait 2 --sleep 0.1 --delay 1 --notify-on-complete >> logs\merlin_seed_task.log 2>&1

if errorlevel 1 (
    echo [%date% %time%] HIGH-SPEED seeding failed, retrying in 2 minutes...
    timeout /t 120 /nobreak
    set /a RETRY_COUNT+=1
    goto RETRY_LOOP
) else (
    echo [%date% %time%] HIGH-SPEED seeding completed successfully!
    exit /b 0
)
