$ErrorActionPreference = "Stop"

. .\load_env.ps1
. .\ensure_ollama.ps1

Write-Host "Downloading qwen2.5:14b for final whole-conversation correction."
Write-Host "This model is approximately 9 GB and may use system RAM in addition to GPU memory."

$installed = $false
for ($attempt = 1; $attempt -le 20; $attempt++) {
    Write-Host "Download attempt $attempt/20. Partial data should resume automatically."
    ollama pull qwen2.5:14b

    if ($LASTEXITCODE -eq 0) {
        $model = ollama list | Select-String -Pattern "^qwen2\.5:14b\s"
        if ($model) {
            $installed = $true
            break
        }
    }

    Write-Host "Download interrupted. Retrying in 15 seconds..."
    Start-Sleep -Seconds 15
}

if (-not $installed) {
    throw "qwen2.5:14b download did not finish after 20 attempts. Run this script again to continue."
}

$envPath = ".env"
$content = Get-Content -LiteralPath $envPath
$updated = $content | ForEach-Object {
    if ($_ -match "^OLLAMA_MODEL=") {
        "OLLAMA_MODEL=qwen2.5:14b"
    } else {
        $_
    }
}
$updated | Set-Content -LiteralPath $envPath -Encoding utf8

Write-Host "Download verified. Updated .env: OLLAMA_MODEL=qwen2.5:14b"
