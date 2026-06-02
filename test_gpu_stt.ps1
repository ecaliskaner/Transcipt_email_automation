$ErrorActionPreference = "Stop"

. .\load_env.ps1

Write-Host "Downloading/loading Whisper large-v3 on CUDA. The first run can take several minutes."
Write-Host "Do not press Ctrl+C unless you want to cancel the model download."

.\.venv\Scripts\python.exe download_large_v3.py
