$ErrorActionPreference = "Stop"

. .\load_env.ps1

.\.venv\Scripts\python.exe profanity_monitor.py --send-test-email
