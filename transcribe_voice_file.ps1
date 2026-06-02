param(
    [Parameter(Mandatory = $true)]
    [string]$File,

    [switch]$Report
)

$ErrorActionPreference = "Stop"

. .\load_env.ps1
. .\ensure_ollama.ps1

if (-not (Test-Path -LiteralPath $File)) {
    throw "Audio file not found: $File"
}

$resolved = Resolve-Path -LiteralPath $File

if ($env:DEVICE -eq "cuda" -and -not (Get-Command "cublas64_12.dll" -ErrorAction SilentlyContinue)) {
    $cudaDll = @(
        Get-ChildItem -Path ".\.venv" -Recurse -Filter "cublas64_12.dll" -ErrorAction SilentlyContinue
        Get-ChildItem -Path "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA" -Recurse -Filter "cublas64_12.dll" -ErrorAction SilentlyContinue
    ) | Select-Object -First 1
    if (-not $cudaDll) {
        Write-Host "CUDA runtime is missing: cublas64_12.dll was not found."
        exit 1
    }
}

.\.venv\Scripts\python.exe profanity_monitor.py --file "$resolved"

if ($Report) {
    .\generate_report.ps1
}
