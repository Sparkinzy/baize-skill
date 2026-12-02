$env:PYTHONIOENCODING = 'utf-8'
$script = Join-Path $PSScriptRoot 'gates.py'
if (-not (Test-Path $script)) { $script = Join-Path $env:USERPROFILE '.agents\skills\baize\evals\scripts\gates.py' }
python $script concurrency
exit $LASTEXITCODE