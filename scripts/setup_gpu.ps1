<#
.SYNOPSIS
    Configures optional NVIDIA CUDA (e.g., RTX 4070) acceleration inside root .venv on Windows.
.DESCRIPTION
    Falls back cleanly with clear diagnostics if no NVIDIA GPU driver is detected.
    Zero paid or cloud services used.
#>
$ErrorActionPreference = "Stop"

Write-Host "Checking NVIDIA GPU availability..." -ForegroundColor Cyan
$nvidiaSmi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $nvidiaSmi) {
    Write-Warning "nvidia-smi not found. Keeping CPU PyTorch baseline in .venv (fully supported)."
    exit 0
}

& nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Error "Root .venv not found. Create it first with uv or python -m venv .venv."
}

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uvCmd -and (Test-Path "$env:USERPROFILE\.local\bin\uv.exe")) {
    $uvCmd = "$env:USERPROFILE\.local\bin\uv.exe"
}

Write-Host "Installing PyTorch CUDA 12.4 wheel into .venv..." -ForegroundColor Green
if ($uvCmd) {
    & $uvCmd pip install --python ".venv\Scripts\python.exe" --index-url https://download.pytorch.org/whl/cu124 "torch>=2.4.0"
} else {
    & ".venv\Scripts\python.exe" -m pip install --index-url https://download.pytorch.org/whl/cu124 "torch>=2.4.0"
}

& ".venv\Scripts\python.exe" -c "import torch; print('torch:', torch.__version__, '| cuda_available:', torch.cuda.is_available(), '| device_count:', torch.cuda.device_count())"
