[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot '../powershell/Get-DojoPrerequisites.ps1'
$originalPath = $env:PATH
$inventory = @(& $scriptPath)
if ($inventory.Count -ne 2) { throw 'Expected Git and Node.js in the inventory.' }
try {
    $env:PATH = ''
    $missing = @(& $scriptPath)
    if ($missing.Count -ne 2 -or $missing.Available -contains $true -or
        $missing[0].Install -ne 'https://git-scm.com/downloads/win' -or
        $missing[1].Install -ne 'https://nodejs.org/en/download') {
        throw 'Expected official download links when all tools are missing.'
    }
    $env:PATH = $originalPath
    $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($winget) {
        $env:PATH = Split-Path $winget.Source
        foreach ($row in (& $scriptPath)) {
            if (-not $row.Available -and $row.Install -notlike 'winget install --exact --source winget --id *') {
                throw "Expected a WinGet install command for $($row.Tool)."
            }
        }
    }
} finally {
    $env:PATH = $originalPath
}
