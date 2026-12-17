param(
    [string]$Tokky = "$PSScriptRoot\Tokky-NTE.dll",
    [int]$GamePid = 0,
    [string]$GameExe = "",
    [int]$ProcessTimeout = 300,
    [int]$StageTimeout = 300,
    [int]$WorldTimeout = 300,
    [switch]$NoWaitWorld
)

$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run apply.ps1 in an Administrator PowerShell."
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $python) {
    throw "Python 3.8+ not found. Install Python and ensure python.exe or py.exe is in PATH."
}

$argsList = @(
    "$PSScriptRoot\patch.py",
    "--tokky", $Tokky,
    "--process-timeout", "$ProcessTimeout",
    "--stage-timeout", "$StageTimeout",
    "--world-timeout", "$WorldTimeout"
)
if ($GamePid -gt 0) {
    $argsList += @("--pid", "$GamePid")
}
if ($GameExe) {
    $argsList += @("--game-exe", $GameExe)
}
if ($NoWaitWorld) {
    $argsList += "--no-wait-world"
}

if ($python.Name -in @("py.exe", "py")) {
    & $python.Source -3 @argsList
} else {
    & $python.Source @argsList
}
exit $LASTEXITCODE
