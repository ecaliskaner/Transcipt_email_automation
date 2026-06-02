$ErrorActionPreference = "Stop"

. .\load_env.ps1

.\.venv\Scripts\python.exe test_cuda_transcribe.py
