#Requires -Version 5.1
<#
.SYNOPSIS
  Build the pinned toolchain and/or the C harnesses inside WSL2.

.DESCRIPTION
  Runs scripts/build_toolchain.sh and scripts/build_bench.sh inside WSL2.
  Nothing is compiled or benchmarked natively on Windows.

.PARAMETER Distro
  WSL2 distribution name. Default: Ubuntu-24.04.

.PARAMETER SkipToolchain
  Only build the harnesses.

.PARAMETER SkipHarness
  Only build the pinned toolchain.

.PARAMETER DryRun
  Print the WSL commands that would run and exit.

.EXAMPLE
  .\scripts\windows\build_wsl.ps1

.EXAMPLE
  .\scripts\windows\build_wsl.ps1 -SkipToolchain
#>
[CmdletBinding()]
param(
    [string]$Distro = 'Ubuntu-24.04',
    [switch]$SkipToolchain,
    [switch]$SkipHarness,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\_wsl_common.ps1"

Write-PqbDevBanner -Title 'PQ KEM TLS benchmark - WSL2 build'

if ($SkipToolchain -and $SkipHarness) {
    Write-Error 'Both -SkipToolchain and -SkipHarness were given; nothing to build.'
    exit 2
}

try {
    Assert-PqbWsl -Distro $Distro
    $repoRoot = Get-PqbRepoRoot

    if (-not $SkipToolchain) {
        Write-Host '== Building pinned toolchain (OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0) =='
        $cmd = 'if [ ! -f scripts/build_toolchain.sh ]; then echo "ERROR: scripts/build_toolchain.sh not found"; exit 1; fi; bash scripts/build_toolchain.sh'
        $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $cmd -DryRun:$DryRun
        if ($rc -ne 0) {
            Write-Error "Toolchain build failed (exit $rc). See docs/BUILD.md troubleshooting."
            exit $rc
        }
        Write-Host ''
    }

    if (-not $SkipHarness) {
        Write-Host '== Building harnesses (kem_bench, tls_bench, libmemcount.so) =='
        $cmd = 'if [ ! -f scripts/build_bench.sh ]; then echo "ERROR: scripts/build_bench.sh not found"; exit 1; fi; bash scripts/build_bench.sh'
        $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $cmd -DryRun:$DryRun
        if ($rc -ne 0) {
            Write-Error "Harness build failed (exit $rc). See docs/BUILD.md troubleshooting."
            exit $rc
        }
        Write-Host ''
    }

    Write-Host 'Build completed. Next: .\scripts\windows\validate_wsl.ps1 -Smoke'
    exit 0
} catch {
    Write-Error $_
    exit 1
}
