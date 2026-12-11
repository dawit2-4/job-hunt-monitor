# Job Hunt Monitor — daily run.
#
# Runs both crawlers, then writes the morning summary to
# daily_summary.txt in this folder (overwritten each run) and
# appends the same output to daily_run.log.
#
# Meant to be run by Windows Task Scheduler once a day, at 07:00,
# so the summary is waiting for you in the morning. See
# setup_daily_run.ps1 for the one-time setup, and README.md
# ("Daily automatic run") for the manual alternative.
#
# Requirements before this works unattended:
#   1. DATABASE_URL is set permanently for your user, e.g.
#        [Environment]::SetEnvironmentVariable("DATABASE_URL",
#          "postgresql://postgres:<your-password>@localhost:5436/jobhunt", "User")
#      (do NOT put your real password in this file — it is in a
#      public GitHub repo)
#   2. Docker Desktop is running, and the jobhunt-postgres
#      container exists (this script starts it if it is stopped)
#   3. The .venv virtual environment exists in this folder
#
# Uses crawler_html_stdlib.py, not crawler_html.py, because
# BeautifulSoup could not be installed on this machine
# (PyPI unreachable, 2026-12-10) — the stdlib version parses
# the same YC page with no extra install.

$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot

$stamp = Get-Date -Format "yyyy-MM-dd HH:mm"
$summaryFile = Join-Path $PSScriptRoot "daily_summary.txt"
$logFile = Join-Path $PSScriptRoot "daily_run.log"

# Fresh summary each run; log keeps history.
"Job Hunt Monitor — $stamp" | Out-File -FilePath $summaryFile -Encoding utf8
"" | Out-File -FilePath $summaryFile -Encoding utf8 -Append
"Job Hunt Monitor — daily run $stamp" | Out-File -FilePath $logFile -Encoding utf8 -Append

function Write-Section {
    param([string]$Title)
    "" | Out-File -FilePath $summaryFile -Encoding utf8 -Append
    "--- $Title ---" | Out-File -FilePath $summaryFile -Encoding utf8 -Append
    "" | Out-File -FilePath $summaryFile -Encoding utf8 -Append
    "--- $Title ---" | Out-File -FilePath $logFile -Encoding utf8 -Append
}

function Run-Step {
    param([string]$Title, [string[]]$Command)
    Write-Section $Title
    $rest = $Command[1..($Command.Count - 1)]
    $output = & $Command[0] @rest 2>&1 | Out-String
    $output | Out-File -FilePath $summaryFile -Encoding utf8 -Append
    $output | Out-File -FilePath $logFile -Encoding utf8 -Append
    if ($LASTEXITCODE -ne 0) {
        "($Title exited with code $LASTEXITCODE)" | Out-File -FilePath $summaryFile -Encoding utf8 -Append
        "($Title exited with code $LASTEXITCODE)" | Out-File -FilePath $logFile -Encoding utf8 -Append
    }
}

# 1. Make sure Postgres is running. Harmless if it already is:
#    `docker start` just prints the container name.
docker start jobhunt-postgres 2>&1 | Out-File -FilePath $logFile -Encoding utf8 -Append

# 2. Fail clearly (in the summary, not silently) if the database
#    connection is not configured. Task Scheduler runs
#    non-interactively, so a $env:DATABASE_URL set only in an
#    earlier PowerShell window will NOT be visible here — it must
#    be set permanently for the user (see the header above).
if (-not $env:DATABASE_URL) {
    $msg = "DATABASE_URL is not set. Set it permanently for your user, then re-run:`n" +
           '[Environment]::SetEnvironmentVariable("DATABASE_URL", "postgresql://postgres:<your-password>@localhost:5436/jobhunt", "User")'
    $msg | Out-File -FilePath $summaryFile -Encoding utf8 -Append
    $msg | Out-File -FilePath $logFile -Encoding utf8 -Append
    exit 1
}

# 3. Use the project's virtual environment.
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $msg = "No .venv found in this folder. Run once from PowerShell:`n  python -m venv .venv`n  .\.venv\Scripts\Activate.ps1`n  pip install -r requirements.txt"
    $msg | Out-File -FilePath $summaryFile -Encoding utf8 -Append
    $msg | Out-File -FilePath $logFile -Encoding utf8 -Append
    exit 1
}
& $venvPython --version 2>&1 | Out-File -FilePath $logFile -Encoding utf8 -Append

# 4. Crawl both sources, then report. Each step appends to the
#    summary, so a failure in one step does not hide the others.
Run-Step "Hacker News crawler" @($venvPython, "crawler.py")
Run-Step "Y Combinator crawler (stdlib)" @($venvPython, "crawler_html_stdlib.py")
Run-Step "Matching jobs — last 24 hours" @($venvPython, "matches_today.py")
Run-Step "Deadlines — next 30 days" @($venvPython, "deadlines.py", "--days", "30")
Run-Step "Applications waiting for a reply" @($venvPython, "waiting.py")

"Done. Summary: $summaryFile" | Out-File -FilePath $logFile -Encoding utf8 -Append
Write-Host "Done. Morning summary written to $summaryFile"
