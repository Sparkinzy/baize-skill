# desk-host.ps1 - baize desk bind-address + /file traversal regression (6 checks, no external deps)
# usage: powershell -NoProfile -File evals\scripts\desk-host.ps1
# 1 default bind is 127.0.0.1 only  2 traversal outside workspace -> 404
# 3 sibling-prefix path (ROOT-x) -> 404  4 legit file -> 200  5 --host 0.0.0.0 binds all interfaces
# 6 --host with a specific nic is rejected (else --status/watchdog would silently downgrade it)
$ErrorActionPreference = 'Stop'
$cands = @((Split-Path -Parent (Split-Path -Parent $PSScriptRoot)))
if ($env:BAIZE_REPO) { $cands += $env:BAIZE_REPO }
$cands += (Join-Path $env:USERPROFILE 'www\baize-skill')
$repo = $cands | Where-Object { Test-Path (Join-Path $_ 'skills\baize\assets\desk.py') } | Select-Object -First 1
if (-not $repo) { Write-Error ("desk.py not found; tried: " + ($cands -join ' ; ') + " ; set BAIZE_REPO to the baize-skill repo"); exit 2 }
$nonce = [guid]::NewGuid().ToString('N').Substring(0, 8)
$tmp = Join-Path $env:TEMP "baize-desk-$nonce"
$sib = "$tmp-x"
$deskPy = Join-Path $tmp '.workbench\desk.py'
New-Item -ItemType Directory -Path (Join-Path $tmp '.workbench') -Force | Out-Null
New-Item -ItemType Directory -Path $sib -Force | Out-Null
Copy-Item (Join-Path $repo 'skills\baize\assets\desk.py') $deskPy
Copy-Item (Join-Path $repo 'skills\baize\assets\desk.html') (Join-Path $tmp '.workbench\desk.html')
Set-Content -Path (Join-Path $tmp 'note.md') -Value 'inside'
Set-Content -Path (Join-Path $env:TEMP "leak-$nonce.md") -Value 'outside'
Set-Content -Path (Join-Path $sib 'leak.md') -Value 'sibling'

$l = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, 0)
$l.Start(); $port = $l.LocalEndpoint.Port; $l.Stop()

function Wait-Desk {
  for ($i = 0; $i -lt 60; $i++) {
    try { if ((Invoke-WebRequest "http://127.0.0.1:$port/api/state" -UseBasicParsing -TimeoutSec 1).StatusCode -eq 200) { return $true } } catch { }
    Start-Sleep -Milliseconds 250
  }
  return $false
}
function Get-Status([string]$rel) {
  $u = "http://127.0.0.1:$port/file?path=" + [uri]::EscapeDataString($rel)
  try { return [int](Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 3).StatusCode }
  catch { if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode } else { return -1 } }
}
function Get-Bind {
  return @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | ForEach-Object { $_.LocalAddress })
}
function Stop-Desk {
  $p = Start-Process -FilePath (Get-Command python).Source -ArgumentList @($deskPy, '--stop', '--workspace', $tmp) -PassThru -Wait -WindowStyle Hidden
  return $p.ExitCode
}

$fail = 0
function Check($name, $cond, $detail) {
  if ($cond) { Write-Output "PASS $name  $detail" } else { Write-Output "FAIL $name  $detail"; $script:fail++ }
}
$proc = Start-Process -FilePath (Get-Command pythonw).Source -ArgumentList @($deskPy, '--workspace', $tmp, '--port', $port) -PassThru -WindowStyle Hidden
$up = Wait-Desk
$bind = @()
for ($i = 0; $i -lt 10; $i++) { $bind = Get-Bind; if ($bind.Count -gt 0) { break }; Start-Sleep -Milliseconds 200 }
Check 'default bind 127.0.0.1' ($up -and ($bind -contains '127.0.0.1') -and ($bind -notcontains '0.0.0.0')) ("bind=" + ($bind -join ','))
Check 'traversal outside root 404' ((Get-Status "..\leak-$nonce.md") -eq 404)
Check 'sibling-prefix 404' ((Get-Status "..\$(Split-Path $tmp -Leaf)-x\leak.md") -eq 404)
Check 'legit file 200' ((Get-Status 'note.md') -eq 200)
Stop-Desk | Out-Null

Start-Process -FilePath (Get-Command pythonw).Source -ArgumentList @($deskPy, '--workspace', $tmp, '--port', $port, '--host', '0.0.0.0', '--restart') -PassThru -WindowStyle Hidden | Out-Null
$up2 = Wait-Desk
$bind2 = Get-Bind
Check '--host 0.0.0.0 binds all' ($up2 -and ($bind2 -contains '0.0.0.0')) ("bind=" + ($bind2 -join ','))
Stop-Desk | Out-Null

$p6 = Start-Process -FilePath (Get-Command python).Source -ArgumentList @($deskPy, '--workspace', $tmp, '--port', $port, '--host', '192.168.1.5') -PassThru -Wait -WindowStyle Hidden
Check 'bogus --host rejected' ($p6.ExitCode -eq 2) ("rc=" + $p6.ExitCode)

Write-Output ''
Write-Output ("desk-host: {0}/6 PASS  tmp={1} sib={2}" -f (6 - $fail), $tmp, $sib)
if ($fail) { exit 1 } else { exit 0 }
