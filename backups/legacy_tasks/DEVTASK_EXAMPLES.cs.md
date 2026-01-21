// Example: Using Development Task Manager in Main.cs
// This demonstrates how to integrate the task manager into the existing application
// NOTE: This file is for reference only - copy patterns into Main.cs as needed

using System;
using System.IO;
using System.Windows.Forms;
using ProjectMaelstrom.Utilities;

namespace ProjectMaelstrom.Examples;

// ============================================================================
// INITIALIZATION EXAMPLES
// ============================================================================

/// <summary>
/// Code examples for integrating Development Task Manager.
/// Copy these patterns into your Main.cs file as needed.
/// </summary>
internal static class DevTaskIntegrationPatterns
{
    /// <summary>
    /// Example: Initialize in Main constructor
    /// </summary>
    public static void InitializeExample()
    {
        // In Main() constructor, add:
        // DevTaskAPI.Initialize();
    }

    /// <summary>
    /// Example: Shutdown on form closing
    /// </summary>
    public static void ShutdownExample()
    {
        // In Main_FormClosing, add:
        // DevTaskAPI.Shutdown();
    }

    /// <summary>
    /// Example: Create optional task visualization panel
    /// </summary>
    public static void CreateTaskPanelExample()
    {
        _taskExportTimer.Start();
    }

    private void Main_FormClosing(object sender, FormClosingEventArgs e)
    {
        // [NEW] Export final session summary before shutdown
        ExportTaskSummaryOnShutdown();
        
        // [NEW] Shutdown task manager
        _taskExportTimer?.Dispose();
        DevTaskAPI.Shutdown();
        Logger.LogBotAction("Main", "Development Task Manager shutdown");
    }

    // ========================================================================
    // DEVELOPMENT TASK TRACKING
    // ========================================================================

    private void ExportTaskSummaryPeriodic()
    {
        try
        {
            var json = DevTaskAPI.ExportSessionSummary();
            var sessionDir = Path.Combine(StorageUtils.GetCacheDirectory(), "sessions");
            Directory.CreateDirectory(sessionDir);
            
            var filename = $"devtasks_{DateTime.UtcNow:yyyyMMdd_HHmmss}.json";
            var filepath = Path.Combine(sessionDir, filename);
            
            File.WriteAllText(filepath, json);
            Logger.LogBotAction("DevTasks", $"Periodic export: {filename}");
        }
        catch (Exception ex)
        {
            Logger.LogError($"Failed to export task summary: {ex.Message}");
        }
    }

    private void ExportTaskSummaryOnShutdown()
    {
        try
        {
            var json = DevTaskAPI.ExportSessionSummary();
            var logsDir = Path.Combine(StorageUtils.GetCacheDirectory(), "logs");
            Directory.CreateDirectory(logsDir);
            
            var filename = $"devtasks_session_{DateTime.UtcNow:yyyyMMdd_HHmmss}.json";
            var filepath = Path.Combine(logsDir, filename);
            
            File.WriteAllText(filepath, json);
            Logger.LogBotAction("DevTasks", $"Session export on shutdown: {filename}");
        }
        catch (Exception ex)
        {
            Logger.LogError($"Failed to export final task summary: {ex.Message}");
        }
    }

    // ========================================================================
    // EXAMPLE: Queue Milestone 0 from Settings Dialog
    // ========================================================================

    private void editSettingsBtn_Click(object sender, EventArgs e)
    {
        var settingsForm = new SettingsForm();
        
        // [NEW] Add button to queue Milestone 0 from settings
        var queueM0Btn = new Button
        {
            Text = "Queue Milestone 0 Tasks",
            Location = new System.Drawing.Point(10, 300),
            Size = new System.Drawing.Size(180, 30)
        };
        queueM0Btn.Click += (s, e) =>
        {
            DevTaskAPI.QueueMilestone0();
            MessageBox.Show(
                "Queued 6 Milestone 0 tasks:\n" +
                "- Server runs locally\n" +
                "- --init-admin-key works\n" +
                "- /healthz returns 200\n" +
                "- /bot/api/status returns 200\n" +
                "- Dual-port mode works\n" +
                "- Tray integration works\n\n" +
                "Track progress in Dev Tasks tab",
                "Milestone 0 Queued"
            );
        };
        settingsForm.Controls.Add(queueM0Btn);
        
        settingsForm.ShowDialog();
    }

    // ========================================================================
    // EXAMPLE: Track Feature Implementation
    // ========================================================================

    private void ImplementSmartPlayDefault()
    {
        // Queue the feature task
        DevTaskAPI.EnqueuePriorityTask("P1", "Enable SmartPlay by default (idle until tasks selected)");
        
        // Mark it as started
        DevTaskAPI.MarkTaskStarted();
        Logger.LogBotAction("Feature", "Started: SmartPlay default enablement");
        
        // TODO: Implement the feature
        // - Modify SmartPlayManager initialization
        // - Update UI to reflect default state
        // - Test with existing scripts
        
        // When complete
        DevTaskAPI.MarkTaskCompleted(
            "SmartPlay now starts disabled/idle by default. " +
            "Tested with sample scripts. UI updated to show state clearly."
        );
        Logger.LogBotAction("Feature", "Completed: SmartPlay default enablement");
    }

    // ========================================================================
    // EXAMPLE: Track Bug Fix
    // ========================================================================

    private void FixUiClipping()
    {
        // Queue the bug fix
        DevTaskAPI.EnqueuePriorityTask("P1", "Widen left menu buttons; fix text clipping in dialogs");
        
        DevTaskAPI.MarkTaskStarted();
        Logger.LogBotAction("BugFix", "Started: UI clipping fix");
        
        // TODO: Fix the UI
        // - Increase button width
        // - Adjust padding
        // - Test at different DPI levels
        
        // When complete
        DevTaskAPI.MarkTaskCompleted("Fixed clipping at 100%, 125%, 150% DPI. Tested on Windows 10 & 11.");
        Logger.LogBotAction("BugFix", "Completed: UI clipping fix");
    }

    // ========================================================================
    // EXAMPLE: Track Release Preparation
    // ========================================================================

    private void PrepareRelease()
    {
        // Queue all release checks
        DevTaskAPI.QueueReleaseReadiness();
        Logger.LogBotAction("Release", "Release readiness checklist queued (6 items)");
        
        var activeTask = DevTaskAPI.GetActiveTask();
        if (activeTask == null) return;
        
        while (activeTask != null)
        {
            DevTaskAPI.MarkTaskStarted();
            
            // Run the check
            bool passed = RunReleaseCheck(activeTask.Title);
            
            if (passed)
            {
                DevTaskAPI.MarkTaskCompleted("Passed all checks");
            }
            else
            {
                DevTaskAPI.MarkTaskBlocked($"Failed: {activeTask.Title}");
                break;
            }
            
            activeTask = DevTaskAPI.GetActiveTask();
        }
        
        // Export final report
        var report = DevTaskAPI.ExportSessionSummary();
        File.WriteAllText("release_readiness_report.json", report);
        Logger.LogBotAction("Release", "Release readiness report exported");
    }

    private bool RunReleaseCheck(string checkName)
    {
        // TODO: Implement actual checks
        // This is placeholder logic
        return checkName switch
        {
            "Debug build passes" => RunDebugBuild(),
            "UI regression check" => RunUIRegressionCheck(),
            "Functional tests" => RunFunctionalTests(),
            "Secret scan" => RunSecretScan(),
            "Portable build" => RunPortableBuild(),
            "Policy defaults" => VerifyPolicyDefaults(),
            _ => false
        };
    }

    private bool RunDebugBuild() => true;  // Placeholder
    private bool RunUIRegressionCheck() => true;  // Placeholder
    private bool RunFunctionalTests() => true;  // Placeholder
    private bool RunSecretScan() => true;  // Placeholder
    private bool RunPortableBuild() => true;  // Placeholder
    private bool VerifyPolicyDefaults() => true;  // Placeholder

    // ========================================================================
    // EXAMPLE: Batch Operations
    // ========================================================================

    private void QueueAllP1Tasks()
    {
        DevTaskAPI.QueueAllP1Tasks();
        var manager = DevTaskAPI.GetManager();
        if (manager != null)
        {
            var count = manager.GetPriorityBuckets()
                .FirstOrDefault(b => b.Id == "P1")
                ?.Tasks.Count ?? 0;
            MessageBox.Show($"Queued {count} P1 (Core UX & Safety) tasks", "Tasks Queued");
        }
    }

    // ========================================================================
    // STATUS QUERIES
    // ========================================================================

    private void DisplayTaskStatus()
    {
        string state = DevTaskAPI.GetState();
        var active = DevTaskAPI.GetActiveTask();
        var completed = DevTaskAPI.GetCompletedTasks();
        
        Logger.LogBotAction("Status", 
            $"State: {state} | " +
            $"Active: {(active?.Title ?? "None")} | " +
            $"Completed: {completed.Count} tasks"
        );
    }
}

// ============================================================================
// USAGE FROM SCRIPTS
// ============================================================================

namespace ProjectMaelstrom.Scripts;

public class ScriptLifecycleExample
{
    public void OnScriptStart(string scriptName)
    {
        // Queue a custom task for the script run
        DevTaskAPI.EnqueueCustomTask(
            $"Test script: {scriptName}",
            "Script Testing",
            $"Verify {scriptName} runs without errors"
        );
        
        DevTaskAPI.MarkTaskStarted();
        Logger.LogBotAction("Script", $"Started testing: {scriptName}");
    }

    public void OnScriptComplete(string scriptName, bool success)
    {
        if (success)
        {
            DevTaskAPI.MarkTaskCompleted($"Script {scriptName} passed all tests");
        }
        else
        {
            DevTaskAPI.MarkTaskBlocked($"Script {scriptName} encountered errors");
        }
    }

    public void OnBatchStart(int taskCount)
    {
        DevTaskAPI.EnqueueCustomTask(
            $"Batch run: {taskCount} scripts",
            "Batch Testing",
            $"Execute {taskCount} scripts and verify results"
        );
        
        DevTaskAPI.MarkTaskStarted();
    }

    public void OnBatchComplete(int succeeded, int failed)
    {
        if (failed == 0)
        {
            DevTaskAPI.MarkTaskCompleted(
                $"Batch completed: {succeeded} scripts succeeded, 0 failed"
            );
        }
        else
        {
            DevTaskAPI.MarkTaskBlocked(
                $"Batch completed with failures: {succeeded} succeeded, {failed} failed"
            );
        }
    }
}

// ============================================================================
// USAGE: BUILDING WITH DEVTASKS CLI (PowerShell)
// ============================================================================

/*

# Before build
./scripts/DevTaskCLI.ps1 queue-release

# Run build steps
dotnet build ProjectMaelstrom.sln -c Release
if ($LASTEXITCODE -ne 0) {
    Write-Error "Build failed"
    exit 1
}

../Workbench/Tools/ops/ui_check_regression.ps1
../Workbench/Tools/ops/scan_for_secrets.ps1

# Mark all tasks as complete if we got here
# (In real scenario, app tracks these)

# Export summary
# ./scripts/DevTaskCLI.ps1 export-summary | Out-File release_summary.json

Write-Host "Release build succeeded!" -ForegroundColor Green

*/

// ============================================================================
// END OF EXAMPLES
// ============================================================================
