# Builds Enemy Territory Reborn for Windows from its source and installs it, in one go. Double-click install.cmd, or:
#   build.ps1 [-BuildOnly] [-Yes] [-Source FOLDER] [-Target FOLDER] [-HdPack FILE] [-NoHd] [-NoShortcut]
#
# 1. Looks for what the build needs (git, CMake, Microsoft's C++ tools) and offers to install what is missing.
# 2. Gets ET: Legacy's source at our commit and puts our changes into it.
# 3. Builds the game.
# 4. Installs it with pak0.pk3, pak1.pk3 and pak2.pk3 from your own Enemy Territory (-Source, if it is not found by itself),
#    and with the textures, if hd_4x.pk3 lies in this folder or in Downloads.
# -BuildOnly stops after 3: the game is then in work\win\package. -Yes asks nothing.
param([switch]$BuildOnly, [switch]$Yes, [string]$Source, [string]$Target, [string]$HdPack, [switch]$NoHd, [switch]$NoShortcut)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot; $game = "$root\work\win\package"; $began = Get-Date
function Say($t) { Write-Host "`n$t" -ForegroundColor Cyan }
function Find($name, $places) {
    $c = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    $places | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}
function Find-VS {
    $w = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path -LiteralPath $w) { & $w -latest -products * -version '[16.0,)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath | Select-Object -First 1 }
}
function Tools {
    $script:vs = Find-VS
    $script:git = Find 'git.exe' @("$env:ProgramFiles\Git\cmd\git.exe", "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe")
    $script:cmake = Find 'cmake.exe' @("$env:ProgramFiles\CMake\bin\cmake.exe", $(if ($vs) { "$vs\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe" }))
    $m = @()
    if (-not $git) { $m += , @('Git', 'Git.Git') }
    if (-not $vs) { $m += , @("Microsoft's C++ build tools (several GB)", 'Microsoft.VisualStudio.2022.BuildTools') }
    if (-not $cmake) { $m += , @('CMake', 'Kitware.CMake') }
    , $m
}

try {
    Write-Host 'Enemy Territory Reborn: build and install'
    $missing = Tools
    if ($missing.Count) {
        Say 'Missing on this computer:'
        $missing | ForEach-Object { Write-Host "  $($_[0]): winget install $($_[1])" }
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "Install them by hand. (winget, Microsoft's App Installer, is not here to do it.)" }
        if (-not $Yes -and (Read-Host 'Install them now? Windows will ask for permission. [Y/n]') -match '^\s*n') { throw 'Stopped.' }
        foreach ($m in $missing) {
            Say $m[0]
            $more = @(); if ($m[1] -like '*BuildTools') { $more = '--override', '--passive --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended' }
            winget install --id $m[1] -e --accept-package-agreements --accept-source-agreements @more | Out-Host
        }
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
        $left = Tools
        if ($left.Count) { throw "Still missing: $(($left | ForEach-Object { $_[0] }) -join ', '). Start the computer again and then this script." }
    }
    $env:Path = "$(Split-Path $cmake);$(Split-Path $git);$env:Path"

    Say 'Source (about 200 MB the first time)'
    $dir = Split-Path $git; $bash = ''   # it comes with git, whose own program may be one or two folders deep
    while ($dir -and -not $bash) { if (Test-Path -LiteralPath "$dir\bin\bash.exe") { $bash = "$dir\bin\bash.exe" }; $dir = Split-Path $dir }
    if (-not $bash) { throw 'The bash that comes with Git was not found. Install Git for Windows from git-scm.com.' }
    & $bash "$($root -replace '\\', '/')/tools/get_source.sh" | Out-Host
    if ($LASTEXITCODE) { throw 'The source could not be loaded. Check the connection and start again.' }

    Say 'Building, a few minutes'
    if (Test-Path -LiteralPath $game) { Remove-Item -LiteralPath $game -Recurse -Force }
    $log = "$root\work\build.log"; New-Item -ItemType Directory -Force "$root\work" | Out-Null
    powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tools\build-windows.ps1" -Game $game > $log
    if ($LASTEXITCODE -or -not (Test-Path -LiteralPath "$game\etl.exe")) { Get-Content $log -Tail 25 | Out-Host; throw "Building failed. Everything it said is in $log" }
    Write-Host "Built in $([int]((Get-Date) - $began).TotalSeconds) seconds."
    if ($BuildOnly) { Write-Host $game; exit 0 }

    Say 'Installing'
    $a = @{ Package = $game }
    foreach ($n in 'Source', 'Target', 'HdPack') { $v = Get-Variable $n -ValueOnly; if ($v) { $a[$n] = $v } }
    if ($NoHd) { $a.NoHd = $true }; if ($NoShortcut) { $a.NoShortcut = $true }; if ($Yes) { $a.Quiet = $true }
    & "$root\installer\install.ps1" @a
    exit $LASTEXITCODE
} catch { Write-Host "`n$($_.Exception.Message)" -ForegroundColor Red; exit 1 }
