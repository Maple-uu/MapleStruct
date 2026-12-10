# MapleStruct skill installer (Windows PowerShell 5.1+ / PowerShell 7). No downloads; never changes host settings.
#
#   .\install.ps1 -Agent claude -Project C:\path\to\project                  project-level install (default action)
#   .\install.ps1 -Agent codex  -Scope user -Yes                             personal install (~/.agents/skills/maplestruct)
#   .\install.ps1 -Action update    -Agent both -Project <dir> [-Force]
#   .\install.ps1 -Action uninstall -Agent claude -Project <dir> [-PurgeData -ConfirmPurge]
#   .\install.ps1 -Action verify|status|check|version [...]
#   -DryRun shows what install/update would do.
param(
    [ValidateSet("install", "update", "uninstall", "verify", "status", "check", "version")] [string] $Action = "install",
    [ValidateSet("claude", "codex", "both")] [string] $Agent,
    [ValidateSet("project", "user")] [string] $Scope = "project",
    [string] $Project,
    [switch] $Yes,
    [switch] $Force,
    [switch] $DryRun,
    [switch] $PurgeData,
    [switch] $ConfirmPurge
)
$ErrorActionPreference = "Stop"
$manager = Join-Path $PSScriptRoot "maplestruct\scripts\skill_manager.py"
if (-not (Test-Path $manager)) { Write-Error "maplestruct\scripts\skill_manager.py not found next to install.ps1"; exit 2 }

$py = $null
foreach ($cand in @(@("python"), @("py", "-3"), @("python3"))) {
    $cmd = Get-Command $cand[0] -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }
    $rest = @(); if ($cand.Length -gt 1) { $rest = $cand[1..($cand.Length - 1)] }
    $ver = & $cmd.Source @rest -c "import sys; print(sys.version_info >= (3, 10))" 2>$null
    if ($LASTEXITCODE -eq 0 -and "$ver".Trim() -eq "True") { $py = @($cmd.Source) + $rest; break }
}
if (-not $py) { Write-Error "Python 3.10+ is required (python / py -3 not found). Install it, then rerun."; exit 2 }

$argv = @("-B", $manager, $Action)
if ($Action -in @("install", "update", "uninstall", "verify")) {
    if (-not $Agent) { Write-Error "-Agent claude|codex|both is required"; exit 2 }
    $argv += @("--host", $Agent, "--scope", $Scope)
    if ($Scope -eq "project") {
        if (-not $Project) { Write-Error "-Project <folder> is required for a project-level install (or use -Scope user -Yes)"; exit 2 }
        $argv += @("--project", (Resolve-Path -LiteralPath $Project).Path)
    }
    if ($Yes -and $Action -ne "verify") { $argv += "--yes" }
    if ($DryRun -and $Action -in @("install", "update")) { $argv += "--dry-run" }
    if ($Force -and $Action -eq "update") { $argv += "--force" }
    if ($PurgeData -and $Action -eq "uninstall") { $argv += "--purge-data" }
    if ($ConfirmPurge -and $Action -eq "uninstall") { $argv += "--confirm" }
} elseif ($Action -eq "status" -and $Project) {
    $argv += @("--project", (Resolve-Path -LiteralPath $Project).Path)
}
$exe = $py[0]; $pre = @(); if ($py.Length -gt 1) { $pre = $py[1..($py.Length - 1)] }
& $exe @pre @argv
$code = $LASTEXITCODE
if ($code -eq 2) { Write-Host "PowerShell switches: --yes = -Yes, --confirm = -ConfirmPurge, --force = -Force, --purge-data = -PurgeData" }
exit $code
