# Job Hunt Monitor - one-time setup for the daily automatic run.
#
# Run ONCE from PowerShell, from this folder:
#     .\setup_daily_run.ps1
#
# What it does:
#   * Registers a Windows Task Scheduler task named
#     "Job Hunt Monitor" that runs daily_run.ps1 every day
#     at 07:00, so the morning summary is waiting in
#     daily_summary.txt before you start.
#   * It does NOT set DATABASE_URL for you. If that is not
#     already set permanently for your user, the script below
#     stops and tells you the exact command to run first.
#     (Your real password must never go in a file in this repo.)
#
# To change the time later, open Task Scheduler, find
# "Job Hunt Monitor", and edit its trigger. To remove it:
#     Unregister-ScheduledTask -TaskName "Job Hunt Monitor" -Confirm:$false

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$taskName = "Job Hunt Monitor"
$scriptPath = Join-Path $PSScriptRoot "daily_run.ps1"

if (-not (Test-Path $scriptPath)) {
    Write-Host "daily_run.ps1 not found in $PSScriptRoot - are you in the job-hunt-monitor folder?"
    exit 1
}

# Task Scheduler runs non-interactively, so DATABASE_URL must be
# set permanently for the user, not just in one PowerShell window.
$storedUrl = [Environment]::GetEnvironmentVariable("DATABASE_URL", "User")
if (-not $storedUrl) {
    Write-Host "DATABASE_URL is not set permanently for your user yet."
    Write-Host "Run this first (replace YOUR_PASSWORD with your local Docker password),"
    Write-Host "then close and reopen PowerShell, then run .\setup_daily_run.ps1 again:"
    Write-Host ""
    Write-Host '  [Environment]::SetEnvironmentVariable("DATABASE_URL", "postgresql://postgres:YOUR_PASSWORD@localhost:5436/jobhunt", "User")'
    Write-Host ""
    Write-Host "Do not paste your real password into any file in this folder."
    exit 1
}

$taskArgs = '-ExecutionPolicy Bypass -NoProfile -File "' + $scriptPath + '"'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $taskArgs -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At 07:00
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Description "Job Hunt Monitor: crawl HN + YC daily and write the morning summary" -Force | Out-Null

Write-Host "Done. Task '$taskName' will run daily at 07:00."
Write-Host ('Test it now with:  powershell -ExecutionPolicy Bypass -File "' + $scriptPath + '"')
Write-Host "Then open daily_summary.txt in this folder to check the result."
Write-Host "To run it manually any morning:  .\daily_run.ps1"
