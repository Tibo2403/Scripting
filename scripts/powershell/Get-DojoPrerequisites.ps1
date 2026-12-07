#requires -Version 5.1
<#
.SYNOPSIS
Checks local tools for the YesWeHack Node.js/Git Dojo and prepares install commands.
.EXAMPLE
.\scripts\powershell\Get-DojoPrerequisites.ps1 | Format-List
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$packages = [ordered]@{ 'git.exe' = 'Git.Git'; 'node.exe' = 'OpenJS.NodeJS.LTS' }
$winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue
foreach ($name in $packages.Keys) {
    $command = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $version = $null
    $nextStep = $null
    if ($command) {
        $version = & $command.Source --version
        if ($LASTEXITCODE -ne 0 -or -not ($version -match '\d+\.\d+\.\d+')) {
            throw "Could not verify the version of $name (exit code $LASTEXITCODE)."
        }
    } elseif ($winget) {
        $nextStep = "winget install --exact --source winget --id $($packages[$name])"
    } elseif ($name -eq 'git.exe') {
        $nextStep = 'https://git-scm.com/downloads/win'
    } else {
        $nextStep = 'https://nodejs.org/en/download'
    }
    [pscustomobject]@{
        Tool = $name
        Available = [bool]$command
        Version = $version
        Install = $nextStep
    }
}
