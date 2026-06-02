$ErrorActionPreference = "Stop"

. .\load_env.ps1

if ($env:ENABLE_AI_CORRECTION -ne "true") {
    return
}

try {
    Invoke-RestMethod -Uri "$env:OLLAMA_URL/api/tags" -Method Get -TimeoutSec 3 | Out-Null
    Write-Host "Ollama is running."
} catch {
    Write-Host "Ollama is not running. Starting Ollama in the background..."
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 5
    Invoke-RestMethod -Uri "$env:OLLAMA_URL/api/tags" -Method Get -TimeoutSec 15 | Out-Null
    Write-Host "Ollama is running."
}
