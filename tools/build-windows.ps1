# Builds the Windows game (64-bit, OpenGL and Vulkan) from the source in etlegacy\, and puts its parts into server\parts for the server's
# mod file. Needs: Visual Studio's C++ build tools and CMake. The Vulkan shaders are ready made (installer-mac\shaders, the same for every system).
param([string]$Game)   # where the game goes, work\win\game if nothing is said
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$src = "$root\etlegacy"; $build = "$root\work\win\build"; $spv = "$root\installer-mac\shaders"
if (-not $Game) { $Game = "$root\work\win\game" }
$env:CI = 'true'; $env:CI_ETL_DESCRIBE = (Get-Content "$root\VERSION" -Raw).Trim()
function Step($what) { if ($LASTEXITCODE) { throw "$what failed ($LASTEXITCODE)" } }

cmake -S $src -B $build -A x64 -DCROSS_COMPILE32=OFF -DBUNDLED_LIBS=ON `
    -DBUILD_SERVER=OFF -DBUILD_CLIENT=ON -DBUILD_MOD=ON -DBUILD_SERVER_MOD=ON `
    -DFEATURE_RENDERER1=ON -DFEATURE_RENDERER2=OFF -DFEATURE_RENDERER_VULKAN=ON -DRENDERER_DYNAMIC=ON "-DVK_SHADER_PREBUILT_DIR=$($spv -replace '\\','/')" `
    -DFEATURE_AUTOUPDATE=OFF -DINSTALL_EXTRA=OFF "-DCMAKE_INSTALL_PREFIX=$($game -replace '\\','/')"
Step 'CMake'
cmake --build $build --config Release --parallel; Step 'Build'
cmake --install $build --config Release; Step 'Install'
Get-ChildItem $build -Recurse -Include cgame_mp_x64.dll, ui_mp_x64.dll | Copy-Item -Destination "$root\server\parts" -Force
Get-ChildItem $game -Recurse -File | Select-Object FullName, Length | Format-Table -AutoSize
