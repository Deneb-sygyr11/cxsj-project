#Requires -Version 5.1
<#
.SYNOPSIS
  Validate the toolchain, provider, harnesses, groups and environment in WSL2.

.DESCRIPTION
  Runs "./pqbench validate" inside WSL2. WSL2 is classified as
  development-validation; formal mode is never attempted by these wrappers.

.PARAMETER Distro
  WSL2 distribution name. Default: Ubuntu-24.04.

.PARAMETER Smoke
  Also run the quick TLS/KEM smoke checks ("validate --smoke").

.PARAMETER DryRun
  Print the WSL command that would run and exit.

.PARAMETER ExtraArgs
  Additional arguments appended verbatim to "pqbench validate".

.EXAMPLE
  .\scripts\windows\validate_wsl.ps1 -Smoke
#>
[CmdletBinding()]
param(
    [string]$Distro = 'Ubuntu-24.04',
    [switch]$Smoke,
    [switch]$DryRun,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$ExtraArgs = @()
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\_wsl_common.ps1"

Write-PqbDevBanner -Title 'PQ KEM TLS benchmark - WSL2 validation'

try {
    Assert-PqbWsl -Distro $Distro
    $repoRoot = Get-PqbRepoRoot

    $argv = @('validate')
    if ($Smoke) { $argv += '--smoke' }
    if ($ExtraArgs) { $argv += $ExtraArgs }

    $cmd = Format-PqbCliCommand $argv
    $rc = Invoke-PqbWslBash -Distro $Distro -RepoRoot $repoRoot -Command $cmd -DryRun:$DryRun
    if ($rc -ne 0) {
        Write-Error "Validation failed (exit $rc). See docs/BUILD.md troubleshooting."
    }
    exit $rc
} catch {
    Write-Error $_
    exit 1
}
