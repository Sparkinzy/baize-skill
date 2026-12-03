$env:PYTHONIOENCODING = 'utf-8'
$script = Join-Path $PSScriptRoot 'gates.py'
if (-not (Test-Path $script)) { $repo = if ($env:BAIZE_REPO) { $env:BAIZE_REPO } else { Join-Path $env:USERPROFILE 'www\baize-skill' }; $script = Join-Path $repo 'evals\scripts\gates.py' }; if (-not (Test-Path $script)) { Write-Error "gates.py not found: $script ; set BAIZE_REPO to the baize-skill repo"; exit 2 }
python $script concurrency
exit $LASTEXITCODE