#Requires -Version 5.1
<#
.SYNOPSIS
  Run the benchmark matrix inside WSL2 (development-validation data only).

.DESCRIPTION
  Invokes "./pqbench run ..." inside WSL2. Benchmarks are never run
  natively on Windows: native Windows execution is refused by the CLI and
  would not produce data anyway.

  Formal mode is refused by this wrapper. WSL2 can only produce
  data_class="development-validation" with formal_data=false; formal data
  requires Linux x86_64 bare metal or a standalone Linux VM. Use
  -Mode validation (default) or -Mode auto.

.PARAMETER Distro
  WSL2 distribution name. Default: Ubuntu-24.04.

.PARAMETER Mode
  pqbench run mode: "validation" (default) or "auto". "formal" is rejected.

.PARAMETER Profile
  Toolchain profile from config/toolchains.yaml (default: the configured one).

.PARAMETER Groups
  Comma-separated TLS groups, e.g. "x25519,kyber768,x25519_kyber768".

.PARAMETER Scenarios
  Comma-separated RTT scenarios, e.g. "rtt_0ms,rtt_50ms".

.PARAMETER Algorithms
  Comma-separated KEM algorithms, e.g. "Kyber768,HQC-128".

.PARAMETER OutputDir
  Run directory. A Windows absolute path (e.g. D:\runs\my-run) is converted
  to its WSL path; relative paths are resolved inside the repository.

.PARAMETER SkipKem / SkipTls / SkipMemory / SkipPerf / NoDiscover
  Forwarded to "pqbench run" as --skip-kem / --skip-tls / --skip-memory /
  --skip-perf / --no-discover.

.PARAMETER DryRun
  Print the exact command that would run and exit.

.PARAMETER ExtraArgs
  Additional arguments appended verbatim to "pqbench run" (for example
  --iterations 30, --warmup 3, --skip-memory). Formal mode is rejected even
  when passed here.

.EXAMPLE
  .\scripts\windows\run_wsl.ps1 -Mode validation

.EXAMPLE
  .\scripts\windows\run_wsl.ps1 -Groups x25519,kyber768,x25519_kyber768 -Scenarios rtt_0ms -SkipKem -SkipMemory
#>
[CmdletBinding()]
param(
    [string]$Distro = 'Ubuntu-24.04',
    [string]$Mode = 'validation',
    [string]$Profile = '',
    [string]$Groups = '',
    [string]$Scenarios = '',
    [string]$Algorithms = '',
    [string]$OutputDir = '',
    [switch]$SkipKem,
    [switch]$SkipTls,
    [switch]$SkipMemory,
    [switch]$SkipPerf,
    [switch]$NoDiscover,
    [switch]$DryRun,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ExtraArgs = @()
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\_wsl_common.ps1"

Write-PqbDevBanner -Title 'PQ KEM TLS benchmark - WSL2 run (development-validation)'

# Hard guard: never allow formal mode through the WSL2 wrapper. WSL2 cannot
# produce formal data, and --allow-dev-environment must not be used to mask a
# "formal" run that is actually development-validation.
if ($Mode -eq 'formal') {
    [Console]::Error.WriteLine('Refusing -Mode formal: WSL2 is not formal-eligible (only Linux x86_64 bare metal or a standalone Linux VM is). Use -Mode validation or -Mode auto, or run the formal workflow on eligible hardware.')
    exit 2
}
if ($Mode -ne 'validation' -and $Mode -ne 'auto') {
    [Console]::Error.WriteLine("Invalid -Mode '$Mode'. Valid values: validation, auto (formal is refused on WSL2).")
    exit 2
}
if (Test-PqbFormalModeRequested (@('--mode', $Mode) + $ExtraArgs)) {
    [Console]::Error.WriteLine('Refusing --mode formal: WSL2 is not formal-eligible (only Linux x86_64 bare metal or a standalone Linux VM is). Use -Mode validation or -Mode auto, or run the formal workflow on eligible hardware.')
    exit 2
}
if ($ExtraArgs -contains '--allow-dev-environment') {
    [Console]::Error.WriteLine('Refusing --allow-dev-environment in the WSL2 wrapper. WSL2 runs are always development-validation; do not pass forced-formal flags through this script.')
    exit 2
}

try {
    Assert-PqbWsl -Distro $Distro
    $repoRoot = Get-PqbRepoRoot

    $argv = @('run', '--mode', $Mode)
    if ($Profile) { $argv += @('--profile', $Profile) }
    if ($Groups) { $argv += @('--groups', $Groups) }
    if ($Scenarios) { $argv += @('--scenarios', $Scenarios) }
    if ($Algorithms) { $argv += @('--algorithms', $Algorithms) }
    if ($OutputDir) {
        $outWsl = $OutputDir
        if ($OutputDir -match '^[A-Za-z]:' -or $OutputDir -match '\\') {
            $outWsl = ConvertTo-PqbWslPath -Distro $Distro -LocalPath $OutputDir
        }
        $argv += @('--output-dir', $outWsl)
    }
    if ($SkipKem) { $argv += '--skip-kem' }
    if ($SkipTls) { $argv += '--skip-tls' }
    if ($SkipMemory) { $argv += '--skip-memory' }
    if ($SkipPerf) { $argv += '--skip-perf' }
    if ($NoDiscover) { $argv += '--no-discover' }
    if ($ExtraArgs) { $argv += $ExtraArgs }

    $cmd = Format-PqbCliCommand $argv
    Write-Host 'Run mode: validation inside WSL2 -> results are tagged data_class="development-validation", formal_data=false.'
    Write-Host ''
    $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $cmd -DryRun:$DryRun
    if ($rc -eq 3) {
        Write-Host ''
        Write-Host 'Hint: exit code 3 means environment/toolchain unavailable or forbidden. Run .\scripts\windows\validate_wsl.ps1 -Smoke and see docs/BUILD.md.'
    }
    exit $rc
} catch {
    Write-Error $_
    exit 1
}
