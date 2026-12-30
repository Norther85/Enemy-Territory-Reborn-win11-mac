# Installs Enemy Territory Reborn. No game files are in this package: pak0.pk3, pak1.pk3 and pak2.pk3 are copied from the
# player's own Enemy Territory (Steam, GOG or an old one), which stays as it is. If the texture pack hd_4x.pk3 lies next to this
# file, next to the zip's folder or in Downloads, it is put in too. It is made from the game's own pictures: for people who have the game.
# Needs no administrator. To remove the game, delete its folder and the shortcut on the desktop.
param([string]$Target = "$env:USERPROFILE\Games\Enemy Territory Reborn", [string]$Source, [string]$HdPack, [string]$Package = "$PSScriptRoot\game",
      [switch]$NoHd, [switch]$Quiet, [switch]$NoShortcut)
$ErrorActionPreference = 'Stop'
$HdName = 'hd_4x.pk3'; $HdSize = 1380522914; $HdMd5 = 'f9878ea7897e3dad88693bbea7235926'
$Paks = @{ 'pak0.pk3' = '9558347f477bfbdc65b06768ce2e31d1'; 'pak1.pk3' = '2502d531f5505d920ee1129baf392925'; 'pak2.pk3' = '256da2aa10c43728f36515ddad1aa582' }

function Md5($f) { (Get-FileHash -LiteralPath $f -Algorithm MD5).Hash.ToLower() }
function Yes($question) { if ($Quiet) { return $true }; (Read-Host "$question [Y/n]") -notmatch '^\s*n' }
function Etmain($dir) {   # the folder with the three files, or nothing
    foreach ($d in $dir, "$dir\etmain") { if ($d -and -not ($Paks.Keys | Where-Object { -not (Test-Path -LiteralPath "$d\$_") })) { return $d } }
}
function Find-Game {
    $places = @()
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($steam) {
        $libs = @($steam)
        $vdf = "$steam\steamapps\libraryfolders.vdf"
        if (Test-Path -LiteralPath $vdf) { $libs += [regex]::Matches((Get-Content -LiteralPath $vdf -Raw), '"path"\s+"(.*?)"') | ForEach-Object { $_.Groups[1].Value -replace '\\\\', '\' } }
        $places += $libs | ForEach-Object { "$_\steamapps\common\Wolfenstein Enemy Territory" }
    }
    $places += Get-ChildItem 'HKLM:\SOFTWARE\WOW6432Node\GOG.com\Games' -ErrorAction SilentlyContinue |
        ForEach-Object { (Get-ItemProperty $_.PSPath).path }
    $places += "${env:ProgramFiles(x86)}\Wolfenstein - Enemy Territory", "$env:ProgramFiles\Wolfenstein - Enemy Territory", 'C:\Games\Wolfenstein - Enemy Territory', "$env:ProgramFiles\ET Legacy", "${env:ProgramFiles(x86)}\ET Legacy"
    foreach ($p in $places) { if ($p) { $e = Etmain $p; if ($e) { return $e } } }
}
function Find-Hd {
    $dirs = @($PSScriptRoot, (Split-Path $PSScriptRoot -Parent)); $d = (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads'); if ($d) { $dirs += $d.Self.Path }
    $dirs | ForEach-Object { Join-Path $_ $HdName } | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}

try {
    Write-Host "Enemy Territory Reborn`n"
    if (-not (Test-Path "$Package\etl.exe")) { throw 'The folder "game" is missing: unpack the whole zip first.' }
    if (Get-Process etl -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Target\*" }) { throw 'The game is running: close it first.' }

    if ($Source) { $from = Etmain $Source } else { $from = Etmain $Target; if (-not $from) { $from = Find-Game } }
    while (-not $from) {
        if ($Quiet) { throw 'Enemy Territory was not found.' }
        Write-Host 'Your Enemy Territory was not found. It is free on Steam: install it there first, or type its folder.'
        $a = (Read-Host 'Folder of Enemy Territory (empty: stop)').Trim('" ')
        if (-not $a) { throw 'Stopped.' }
        $from = Etmain $a
    }
    Write-Host "Your game:     $from"
    Write-Host "Installed to:  $Target"
    New-Item -ItemType Directory -Force "$Target\etmain", "$Target\legacy" | Out-Null
    Remove-Item "$Target\legacy\legacy_v*.pk3" -ErrorAction SilentlyContinue   # of an older Reborn
    Copy-Item "$Package\*" $Target -Recurse -Force
    foreach ($p in $Paks.Keys | Sort-Object) {
        $to = "$Target\etmain\$p"
        if (-not (Test-Path -LiteralPath $to)) { Copy-Item -LiteralPath "$from\$p" $to }
        if ((Md5 $to) -ne $Paks[$p]) { Remove-Item -LiteralPath $to; throw "$p is not the original one (version 2.60b): servers would refuse it. Repair your Enemy Territory and start again." }
    }

    if (-not $NoHd) {   # the game knows such a pack by the hd_ in its name; OPTIONS, SYSTEM, ADVANCED GRAPHICS turns it off
        if ($HdPack) { $pack = $HdPack } else { $pack = Find-Hd }
        $to = "$Target\etmain\$HdName"
        if ($pack -and (Get-Item -LiteralPath $pack).Length -ne $HdSize) { Write-Host "The texture pack is not whole, so it was left out. Load it again: $pack" }
        elseif ($pack -and -not ((Test-Path -LiteralPath $to) -and (Get-Item -LiteralPath $to).Length -eq $HdSize)) {
            Write-Host 'Textures:      4x pack, 1.3 GB'
            Copy-Item -LiteralPath $pack $to
            if ((Md5 $to) -ne $HdMd5) { Remove-Item -LiteralPath $to; Write-Host 'The texture pack is damaged, so it was left out. Load it again.' }
        }
        elseif (-not $pack -and -not (Test-Path -LiteralPath $to)) { Write-Host "Textures:      the original ones ($HdName is not next to this installer)" }
    }

    if (-not $NoShortcut) {
        $s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Enemy Territory Reborn.lnk')
        $s.TargetPath = "$Target\etl.exe"; $s.WorkingDirectory = $Target; $s.Save()
    }
    Write-Host "`nReady. Start it with 'Enemy Territory Reborn' on the desktop."
} catch { Write-Host "`n$($_.Exception.Message)" -ForegroundColor Red; exit 1 }
