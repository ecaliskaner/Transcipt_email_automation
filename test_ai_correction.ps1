$ErrorActionPreference = "Stop"

. .\load_env.ps1
. .\ensure_ollama.ps1

.\.venv\Scripts\python.exe profanity_monitor.py --skip-email-check --text "bugun turkce karakterleri olmayan bir test cumlesi soyledim nokta"
