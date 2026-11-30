# Windows Command Center - sauvegarde Git automatique (hook Claude Code)
# Usage : autosave.ps1 commit   -> commit local de toutes les modifications
#         autosave.ps1 push     -> commit + envoi sur GitHub
# Ne bloque jamais Claude Code : toute erreur est ignoree (exit 0).
param([string]$Mode = "commit")
$ErrorActionPreference = "SilentlyContinue"
try { [Console]::In.ReadToEnd() | Out-Null } catch {}

$root = $env:CLAUDE_PROJECT_DIR
if (-not $root) { $root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path }
Set-Location $root

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { exit 0 }
git rev-parse --is-inside-work-tree 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { exit 0 }

git add -A 2>$null | Out-Null
git diff --cached --quiet 2>$null
if ($LASTEXITCODE -ne 0) {
    $stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    git commit -q -m "auto: sauvegarde $stamp" 2>$null | Out-Null
}

if ($Mode -eq "push") {
    $remote = git remote 2>$null
    if ($remote) { git push -q 2>$null | Out-Null }
}
exit 0
