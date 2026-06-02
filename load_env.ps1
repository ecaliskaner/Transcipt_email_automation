if (Test-Path ".env") {
    Get-Content ".env" | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) {
            return
        }

        $name, $value = $line.Split("=", 2)
        [Environment]::SetEnvironmentVariable($name.Trim(), $value.Trim().Trim('"').Trim("'"), "Process")
    }
}

# The newer Hugging Face transfer backend can stall on some Windows networks.
# Plain HTTP downloads are slower but much more predictable here.
[Environment]::SetEnvironmentVariable("HF_HUB_DISABLE_XET", "1", "Process")

$sitePackages = Join-Path $PWD ".venv\Lib\site-packages"
$cudaDllPaths = @(
    Join-Path $sitePackages "nvidia\cublas\bin"
    Join-Path $sitePackages "nvidia\cuda_nvrtc\bin"
    Join-Path $sitePackages "ctranslate2"
) | Where-Object { Test-Path $_ }

foreach ($path in $cudaDllPaths) {
    if ($env:PATH -notlike "*$path*") {
        $env:PATH = "$path;$env:PATH"
    }
}
