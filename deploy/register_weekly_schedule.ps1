<#
.SYNOPSIS
    Manage the local Windows Task Scheduler trigger for KrushiVerse-AI Weekly Flywheel.
.PARAMETER Action
    Check (default), Install, or Uninstall.
#>
param(
    [ValidateSet("Check", "Install", "Uninstall")]
    [string]$Action = "Check"
)

$ErrorActionPreference = "Stop"
$TaskName = "KrushiVerseWeeklyLearningFlywheel"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = (Get-Command python -ErrorAction Stop).Source
$Arguments = "-m factory.learning.weekly_flywheel --execute --steps 350"

if ($Action -eq "Check") {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Output "NOT_INSTALLED | task=$TaskName | cmd=$PythonExe $Arguments | cwd=$RepoRoot"
        exit 0
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Output "INSTALLED | state=$($existing.State) | next_run=$($info.NextRunTime) | last_result=$($info.LastTaskResult)"
    exit 0
}

if ($Action -eq "Uninstall") {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "UNINSTALLED | task=$TaskName"
    exit 0
}

# Install weekly Sunday 07:30 IST (02:00 UTC) job
$ActionObj = New-ScheduledTaskAction -Execute $PythonExe -Argument $Arguments -WorkingDirectory $RepoRoot
$TriggerObj = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 7:30AM
$SettingsObj = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName $TaskName -Action $ActionObj -Trigger $TriggerObj -Settings $SettingsObj -Description "KrushiVerse-AI Weekly Autonomous Gap Enrichment, Retriever Refresh, 4GB SFT, ORPO & Safety Gate" -Force | Out-Null
Write-Output "INSTALLED | task=$TaskName | schedule=Sunday 07:30 AM local | cmd=$PythonExe $Arguments"
