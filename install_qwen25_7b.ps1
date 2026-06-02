$ErrorActionPreference = "Stop"

. .\load_env.ps1
. .\ensure_ollama.ps1

Write-Host "Downloading qwen2.5:7b for stricter multilingual transcript correction."
Write-Host "This model is approximately 4.7 GB."
ollama pull qwen2.5:7b
Write-Host "Download complete. Set OLLAMA_MODEL=qwen2.5:7b in .env to use it."
