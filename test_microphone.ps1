param(
    [int]$Seconds = 10
)

$ErrorActionPreference = "Stop"

. .\load_env.ps1

.\.venv\Scripts\python.exe profanity_monitor.py --mic-test $Seconds
