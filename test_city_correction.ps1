$ErrorActionPreference = "Stop"

. .\load_env.ps1
. .\ensure_ollama.ps1

.\.venv\Scripts\python.exe profanity_monitor.py --skip-email-check --text "istanbula gittim sonra sanliurfadan gelen biriyle konustum"
