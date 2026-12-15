#Requires -Version 5.1
<#
.SYNOPSIS
  Bootstrap the PQ KEM TLS benchmark platform inside WSL2 (Ubuntu 24.04).

.DESCRIPTION
  Checks WSL2/Ubuntu, installs the Ubuntu build dependencies, builds the pinned
  toolchain (OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0) and the
  C harnesses inside WSL2, and optionally validates the installation.

  Benchmarks are NEVER executed natively on Windows. Everything runs inside
  WSL2. WSL2 results are development-validation data only (formal_data=false)
  and can never be promoted to formal data.

.PARAMETER Distro
  WSL2 distribution name. Default: Ubuntu-24.04.

.PARAMETER SkipDeps
  Do not run apt-get (assume prerequisites are already installed).

.PARAMETER SkipToolchain
  Do not build OpenSSL/liboqs/oqs-provider (assume /opt/pqbench is ready).

.PARAMETER SkipHarness
  Do not build build/bench/bin/{kem_bench,tls_bench,libmemcount.so}.

.PARAMETER Validate
  Run "./pqbench validate" after building.

.PARAMETER Smoke
  With -Validate, also run the quick TLS/KEM smoke checks (validate --smoke).
  Implies -Validate.

.PARAMETER DryRun
  Print the WSL commands that would run and exit without executing them.

.EXAMPLE
  .\scripts\windows\bootstrap_wsl.ps1

.EXAMPLE
  .\scripts\windows\bootstrap_wsl.ps1 -Validate -Smoke
#>
[CmdletBinding()]
param(
    [string]$Distro = 'Ubuntu-24.04',
    [switch]$SkipDeps,
    [switch]$SkipToolchain,
    [switch]$SkipHarness,
    [switch]$Validate,
    [switch]$Smoke,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\_wsl_common.ps1"

Write-PqbDevBanner -Title 'PQ KEM TLS benchmark - WSL2 bootstrap'

try {
    Assert-PqbWsl -Distro $Distro
    $repoRoot = Get-PqbRepoRoot
    $wslRepo = ConvertTo-PqbWslPath -Distro $Distro -LocalPath $repoRoot
    Write-Host "Repository (Windows): $repoRoot"
    Write-Host "Repository (WSL):     $wslRepo"
    Write-Host ''

    # 1. Ubuntu / OS sanity check.
    $osName = (& wsl.exe -d $Distro -e bash -lc '. /etc/os-release 2>/dev/null; echo "$PRETTY_NAME"' | Out-String).Trim()
    Write-Host "WSL distro OS: $osName"
    if ($osName -notmatch 'Ubuntu') {
        Write-Warning "The documented and validated WSL2 target is Ubuntu 24.04; '$osName' may need different package names."
    } elseif ($osName -notmatch '24\.04') {
        Write-Warning "The documented and validated WSL2 target is Ubuntu 24.04; detected '$osName'. Build may still work but is untested."
    }
    Write-Host ''

    # 2. Install Ubuntu build prerequisites.
    if (-not $SkipDeps) {
        Write-Host '== Step 1/4: install Ubuntu build dependencies (apt-get; may prompt for sudo) =='
        $pkgs = ($script:PqbAptPackages -join ' ')
        $depsCmd = 'if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi; ' +
                   '$SUDO env DEBIAN_FRONTEND=noninteractive apt-get update -qq && ' +
                   '$SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ' + $pkgs
        $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $depsCmd -DryRun:$DryRun
        if ($rc -ne 0) {
            Write-Error "apt-get dependency installation failed (exit $rc). Run 'wsl -d $Distro' and install the packages listed in docs/BUILD.md manually, or re-run with -SkipDeps."
            exit $rc
        }
    } else {
        Write-Host '== Step 1/4: skipping apt dependencies (-SkipDeps) =='
    }
    Write-Host ''

    # 3. Build the pinned toolchain.
    if (-not $SkipToolchain) {
        Write-Host '== Step 2/4: build pinned toolchain (OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0) =='
        Write-Host '   This compiles OpenSSL from source and can take several minutes.'
        $tcCmd = 'if [ ! -f scripts/build_toolchain.sh ]; then echo "ERROR: scripts/build_toolchain.sh not found"; exit 1; fi; bash scripts/build_toolchain.sh'
        $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $tcCmd -DryRun:$DryRun
        if ($rc -ne 0) {
            Write-Error "Toolchain build failed (exit $rc). See the log output above and docs/BUILD.md troubleshooting."
            exit $rc
        }
    } else {
        Write-Host '== Step 2/4: skipping toolchain build (-SkipToolchain) =='
    }
    Write-Host ''

    # 4. Build the C harnesses.
    if (-not $SkipHarness) {
        Write-Host '== Step 3/4: build harnesses (kem_bench, tls_bench, libmemcount.so) =='
        $benchCmd = 'if [ ! -f scripts/build_bench.sh ]; then echo "ERROR: scripts/build_bench.sh not found"; exit 1; fi; bash scripts/build_bench.sh'
        $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $benchCmd -DryRun:$DryRun
        if ($rc -ne 0) {
            Write-Error "Harness build failed (exit $rc). See docs/BUILD.md troubleshooting."
            exit $rc
        }
    } else {
        Write-Host '== Step 3/4: skipping harness build (-SkipHarness) =='
    }
    Write-Host ''

    # 5. Optional validation.
    if ($Smoke) { $Validate = $true }
    if ($Validate) {
        Write-Host '== Step 4/4: validate toolchain, provider, groups and environment =='
        $valArgs = @('validate')
        if ($Smoke) { $valArgs += '--smoke' }
        $valCmd = Format-PqbCliCommand $valArgs
        $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $valCmd -DryRun:$DryRun
        if ($rc -ne 0) {
            Write-Error "Validation failed (exit $rc). See docs/BUILD.md troubleshooting."
            exit $rc
        }
    } else {
        Write-Host '== Step 4/4: skipping validation (pass -Validate or -Smoke to run it) =='
    }

    Write-Host ''
    Write-Host 'Bootstrap completed.'
    Write-Host 'Next steps (all inside WSL2; development-validation data only):'
    Write-Host "  .\scripts\windows\validate_wsl.ps1 -Smoke"
    Write-Host "  .\scripts\windows\run_wsl.ps1 -Mode validation"
    Write-Host 'See docs/WINDOWS_DEV.md and README.md.'
    exit 0
} catch {
    Write-Error $_
    exit 1
}
