#Requires -Version 5.1
<#
Shared helpers for the Windows -> WSL2 wrappers in scripts/windows/.

Design rules:
  * Benchmarks are NEVER executed natively on Windows. Every wrapper converts
    the repository path to its WSL path and runs the command inside WSL2.
  * WSL2 data is always development-validation data (formal_data=false) and can
    never be promoted to formal data. Formal measurements require Linux x86_64
    bare metal or a standalone Linux VM.
  * This file is ASCII-only and dot-sourced by the other scripts:
        . "$PSScriptRoot\_wsl_common.ps1"
#>

$script:PqbDefaultDistro = 'Ubuntu-24.04'

# Packages installed by bootstrap_wsl.ps1 (Ubuntu 24.04). Keep in sync with
# docker/Dockerfile and docs/BUILD.md.
$script:PqbAptPackages = @(
    'build-essential',
    'cmake',
    'ninja-build',
    'git',
    'curl',
    'ca-certificates',
    'perl',
    'pkg-config',
    'python3',
    'python3-pip',
    'python3-yaml',
    'python3-matplotlib',
    'python3-numpy',
    'iproute2',
    'iputils-ping',
    'util-linux',
    'jq',
    'time',
    'linux-tools-common',
    'linux-tools-generic'
)

function Write-PqbDevBanner {
    param(
        [string]$Title = 'PQ KEM TLS benchmark platform'
    )
    Write-Host ''
    Write-Host '=============================================================================='
    Write-Host " $Title"
    Write-Host ''
    Write-Host ' DATA CLASS WARNING'
    Write-Host '   Commands executed through these scripts run inside WSL2. WSL2 results are'
    Write-Host '   classified as data_class="development-validation" and formal_data=false.'
    Write-Host '   They can NEVER be promoted to formal data. Formal measurements require'
    Write-Host '   Linux x86_64 bare metal or a standalone Linux VM (see docs/METHODOLOGY.md).'
    Write-Host '=============================================================================='
    Write-Host ''
}

function Get-PqbRepoRoot {
    # scripts/windows/_wsl_common.ps1 -> repo root is two levels up.
    $windowsDir = Split-Path -Parent $PSScriptRoot
    $root = Split-Path -Parent $windowsDir
    if (-not (Test-Path -LiteralPath (Join-Path $root 'config\toolchains.yaml'))) {
        throw "Could not locate the repository root from '$PSScriptRoot'. Run the script from a checkout of the pq-kem-tls-bench repository."
    }
    return (Resolve-Path -LiteralPath $root).Path
}

function ConvertTo-PqbBashSingleQuoted {
    param(
        [AllowNull()]
        [AllowEmptyString()]
        [string]$Value
    )
    if ($null -eq $Value) { return "''" }
    return "'" + $Value.Replace("'", "'\''") + "'"
}

function Assert-PqbWsl {
    param(
        [string]$Distro = $script:PqbDefaultDistro
    )
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
        throw 'wsl.exe was not found. Install WSL2 with Ubuntu 24.04 first: https://learn.microsoft.com/windows/wsl/install (then: wsl --install -d Ubuntu-24.04).'
    }

    $env:WSL_UTF8 = '1'

    & wsl.exe -d $Distro -e bash -lc 'echo pqbench-wsl-ok' | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "WSL2 distro '$Distro' is not installed or failed to start. Check 'wsl -l -v' and install Ubuntu 24.04 with: wsl --install -d Ubuntu-24.04. Alternatively use the Docker path in docs/WINDOWS_DEV.md."
    }

    $kernel = (& wsl.exe -d $Distro -e uname -r | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $kernel) {
        throw "Could not read the kernel version from WSL2 distro '$Distro'."
    }
    if ($kernel -notmatch 'microsoft-standard|WSL2') {
        throw "Distro '$Distro' does not look like WSL2 (uname -r = '$kernel'). Convert it with: wsl --set-version $Distro 2"
    }
    Write-Host "WSL2 distro '$Distro' is available (kernel $kernel)."
}

function ConvertTo-PqbWslPath {
    param(
        [string]$Distro = $script:PqbDefaultDistro,
        [Parameter(Mandatory = $true)]
        [string]$LocalPath
    )
    $resolved = $LocalPath
    if (Test-Path -LiteralPath $LocalPath) {
        $resolved = (Resolve-Path -LiteralPath $LocalPath).Path
    }

    $converted = (& wsl.exe -d $Distro -e wslpath -a -u $resolved 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -eq 0 -and $converted) {
        return $converted.Trim()
    }

    # Fallback for paths that do not exist yet: map drive letters to /mnt/<drive>.
    if ($resolved -match '^([A-Za-z]):\\(.*)$') {
        $drive = $Matches[1].ToLowerInvariant()
        $rest = $Matches[2].Replace('\', '/')
        return "/mnt/$drive/$rest"
    }
    throw "Could not convert '$LocalPath' to a WSL path. Use a path on a Windows drive (for example D:\work\pq-kem-tls-bench)."
}

function Invoke-PqbWslBash {
    <#
    Run a bash command string inside the WSL2 distro with the repository as cwd.
    Output is streamed to the caller's console. Returns the bash exit code.
    Use -DryRun to print the exact command without executing it.
    #>
    param(
        [string]$Distro = $script:PqbDefaultDistro,
        [Parameter(Mandatory = $true)][string]$RepoRoot,
        [Parameter(Mandatory = $true)][string]$Command,
        [switch]$DryRun
    )
    $wslRepo = ConvertTo-PqbWslPath -Distro $Distro -LocalPath $RepoRoot
    $full = 'cd ' + (ConvertTo-PqbBashSingleQuoted $wslRepo) + ' && ' + $Command

    if ($DryRun) {
        Write-Host "[dry-run] wsl.exe -d $Distro -e bash -lc $full"
        return 0
    }

    & wsl.exe -d $Distro -e bash -lc $full
    return $LASTEXITCODE
}

function Format-PqbBashArgv {
    <#
    Turn a PowerShell string array into a safely single-quoted bash command
    fragment. Empty strings are preserved as ''.
    #>
    param(
        [AllowEmptyCollection()][string[]]$Arguments = @()
    )
    $quoted = @()
    foreach ($arg in $Arguments) {
        $quoted += (ConvertTo-PqbBashSingleQuoted $arg)
    }
    return ($quoted -join ' ')
}

function Format-PqbCliCommand {
    <#
    Build a bash command that runs the repository CLI (root ./pqbench wrapper,
    falling back to "bash ./pqbench" when the DrvFs mount carries no exec bit)
    with safely quoted arguments. Runs with the repository as cwd.
    #>
    param(
        [AllowEmptyCollection()][string[]]$Arguments = @()
    )
    $quoted = Format-PqbBashArgv $Arguments
    return 'run_pqbench() { if [ -x ./pqbench ]; then ./pqbench "$@"; else bash ./pqbench "$@"; fi; }; run_pqbench ' + $quoted
}

function Test-PqbFormalModeRequested {
    <#
    Return $true when the supplied pqbench arguments ask for formal mode.
    WSL2 can never produce formal data, so the wrappers refuse it up front
    instead of letting --allow-dev-environment silently downgrade the run.
    #>
    param(
        [AllowEmptyCollection()][string[]]$Arguments = @()
    )
    for ($i = 0; $i -lt $Arguments.Count; $i++) {
        $arg = $Arguments[$i]
        if ($arg -eq '--mode' -and ($i + 1) -lt $Arguments.Count -and $Arguments[$i + 1] -eq 'formal') {
            return $true
        }
        if ($arg -match '^--mode=formal$') {
            return $true
        }
    }
    return $false
}
