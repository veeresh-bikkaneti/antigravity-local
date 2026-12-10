# Homeport - 1-Command PowerShell Bootstrap
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $scriptDir) { $scriptDir = (Get-Location).Path }
Set-Location $scriptDir

# Guard: never set up inside a Windows system folder (System32, Program Files).
# Those folders need Admin rights, so setup half works and the first run dies oddly.
$hpRoots = @($env:WINDIR, $env:SystemRoot, $env:ProgramFiles, ${env:ProgramFiles(x86)}) | Where-Object { $_ }
foreach ($hpRoot in $hpRoots) {
    $hpFull = [System.IO.Path]::GetFullPath($hpRoot)
    if ($scriptDir -eq $hpFull -or $scriptDir.StartsWith($hpFull + "\", [System.StringComparison]::OrdinalIgnoreCase)) {
        Write-Error "[ERROR] Homeport is inside a Windows system folder (System32 / Program Files): $scriptDir. Clone it under your own folder instead: cd $HOME"
        exit 1
    }
}

# Prefer managed virtual environment Python if available
$venvPython = Join-Path $scriptDir "venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    & $venvPython run.py @args
    exit $LASTEXITCODE
}

# Check system Python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    $pythonCmd = Get-Command py -ErrorAction SilentlyContinue
}

if (-not $pythonCmd) {
    Write-Error "[ERROR] Python was not found in PATH. Install Python 3.11/3.12: winget install Python.Python.3.12"
    exit 1
}

& $pythonCmd.Source run.py @args
