# ==============================================================================
# Stock Assistant - Daily Task Scheduler Installer (NSE India)
# ==============================================================================
# Run this script as Administrator to register the daily 9:00 AM prediction runner.

$taskName = "StockAssistant_DailyPrediction"
$scriptPath = "c:\MyWork\Antigravity\Stock Assistent\run_prediction_headless.bat"
$workDir = "c:\MyWork\Antigravity\Stock Assistent"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Installing Stock Assistant Daily Task Scheduler Service..." -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Verify batch script exists
if (-not (Test-Path $scriptPath)) {
    Write-Error "Headless batch script not found at path: $scriptPath"
    exit
}

# 2. Define Action, Trigger and Settings
Write-Host "Configuring task schedule (9:00 AM Daily)..." -ForegroundColor Yellow
$Action = New-ScheduledTaskAction -Execute $scriptPath -WorkingDirectory $workDir
$Trigger = New-ScheduledTaskTrigger -Daily -At "9:00 AM"

# Ensure task can run on battery and starts ASAP if missed
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

# 3. Register Scheduled Task
Write-Host "Registering task '$taskName' in Windows Task Scheduler..." -ForegroundColor Yellow
try {
    Register-ScheduledTask -TaskName $taskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Runs Stock Assistant Daily prediction engine at 9:00 AM IST and dispatches Email & WhatsApp alerts." -Force | Out-Null
    
    Write-Host "----------------------------------------------------------" -ForegroundColor Green
    Write-Host "[OK] Task successfully registered!" -ForegroundColor Green
    Write-Host "[OK] Trigger Time: Every day at 9:00 AM local time" -ForegroundColor Green
    Write-Host "[OK] Action Path: $scriptPath" -ForegroundColor Green
    Write-Host "----------------------------------------------------------" -ForegroundColor Green
    Write-Host "To test or run manually anytime, open Windows Task Scheduler or run:" -ForegroundColor Gray
    Write-Host "Start-ScheduledTask -TaskName '$taskName'" -ForegroundColor Cyan
}
catch {
    Write-Host "[ERROR] Error: Failed to register the task." -ForegroundColor Red
    Write-Host "Please make sure you are running PowerShell as Administrator." -ForegroundColor Red
    Write-Host "Exception details: $_" -ForegroundColor Red
}

Write-Host "Press any key to exit..." -ForegroundColor Gray
