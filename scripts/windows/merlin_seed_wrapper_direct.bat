@echo off
title Merlin Seed Task - HIGH SPEED DIRECT MODE
echo [%date% %time%] Starting HIGH-SPEED Merlin Seed with Direct Model Specification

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

echo [%date% %time%] Starting HIGH-SPEED seeding with direct model specification...

REM Run seeding with specific fast models directly
%PYTHON_CMD% scripts\run_merlin_seed_batches.py --endpoint "http://localhost:1234" --teachers "zai-org/glm-4.7-flash,google/gemma-3-12b,mistralai/ministral-3-3b" --prompt-set "scripts\eval\prompts_guild.json" --repeat 13 --sleep 0.1 --delay 1 --resource-aware --cpu-max 95 --mem-max 95 --resource-wait 2 --append >> logs\merlin_seed_task.log 2>&1

if errorlevel 1 (
    echo [%date% %time%] Batch failed, trying with single fast model...
    %PYTHON_CMD% scripts\seed_merlin_distillation.py --endpoint "http://localhost:1234" --teacher "zai-org/glm-4.7-flash" --prompt-set "scripts\eval\prompts_guild.json" --repeat 50 --sleep 0.1 --resource-aware --cpu-max 95 --mem-max 95 --output "guild\data\merlin_distill_seed_direct.jsonl" --append >> logs\merlin_seed_task.log 2>&1
)

REM Merge results
echo [%date% %time%] Merging results...
%PYTHON_CMD% scripts\merge_distill_dataset.py --inputs "guild\data\merlin_distill_seed.jsonl,guild\data\merlin_distill_seed_direct.jsonl,guild\data\merlin_distill_seed_zai-org_glm-4.7-flash.jsonl,guild\data\merlin_distill_seed_google_gemma-3-12b.jsonl,guild\data\merlin_distill_seed_mistralai_ministral-3-3b.jsonl" --output-jsonl "guild\data\merlin_distill_merged.jsonl" --output-parquet "guild\data\merlin_distill_merged.parquet" >> logs\merlin_seed_task.log 2>&1

echo [%date% %time%] HIGH-SPEED seeding batch completed!
