$ErrorActionPreference = "Stop"

. .\load_env.ps1

Write-Host "Checking NVIDIA driver..."
nvidia-smi

Write-Host ""
Write-Host "Checking for cublas64_12.dll..."
$cudaDll = @(
    Get-ChildItem -Path ".\.venv" -Recurse -Filter "cublas64_12.dll" -ErrorAction SilentlyContinue
    Get-ChildItem -Path "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA" -Recurse -Filter "cublas64_12.dll" -ErrorAction SilentlyContinue
) | Select-Object -First 1

if ($cudaDll) {
    Write-Host "Found: $($cudaDll.FullName)"
} else {
    Write-Host "Not found. Install nvidia-cublas-cu12 in .venv or NVIDIA CUDA Toolkit 12.x."
    exit 1
}
