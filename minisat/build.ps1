# Build the vendored MiniSat with the project patches applied.
#
#   powershell -File minisat/build.ps1           # plain DPLL (default)
#   powershell -File minisat/build.ps1 -Stock    # unmodified CDCL MiniSat
#
# Output: minisat/bin/minisat-plain.exe or minisat/bin/minisat-stock.exe
#
# The upstream tree is never modified: it is copied to minisat/build/src,
# patched there, and compiled from there, so the build is reproducible.

param(
    [switch]$Stock,
    [string]$Gxx = ""
)

$ErrorActionPreference = "Stop"

$root     = Split-Path -Parent $MyInvocation.MyCommand.Path
$upstream = Join-Path $root "upstream"
$build    = Join-Path $root "build"
$src      = Join-Path $build "src"
$bin      = Join-Path $root "bin"

# --- locate a C++ compiler -------------------------------------------------
if ($Gxx -eq "") {
    foreach ($c in @("C:\msys64\ucrt64\bin\g++.exe", "C:\msys64\mingw64\bin\g++.exe")) {
        if (Test-Path $c) { $Gxx = $c; break }
    }
    if ($Gxx -eq "") { $Gxx = "g++" }   # fall back to whatever is on PATH
}
$gccDir = Split-Path -Parent $Gxx
# The mingw runtime DLLs live next to g++; cc1plus will not start without them.
if ($gccDir -ne "" -and (Test-Path $gccDir)) { $env:PATH = "$gccDir;" + $env:PATH }
Write-Host "compiler: $Gxx"

# --- fresh copy of the pristine sources ------------------------------------
if (Test-Path $build) { Remove-Item -Recurse -Force $build }
New-Item -ItemType Directory -Force $src | Out-Null
New-Item -ItemType Directory -Force $bin | Out-Null
robocopy $upstream $src /E /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -gt 7) { throw "robocopy failed with code $LASTEXITCODE" }

# --- apply patches ----------------------------------------------------------
$patches = @("0001-windows-build.patch")
if (-not $Stock) { $patches += "0002-plain-dpll.patch" }
Push-Location $src
# Keep git from discovering the *outer* project repository: inside a repo,
# 'git apply' resolves patch paths against that repo root and silently skips
# every file. With the ceiling set, build/src is treated as a plain directory.
$env:GIT_CEILING_DIRECTORIES = $build
foreach ($p in $patches) {
    $pp = Join-Path $root "patches\$p"
    Write-Host "applying $p"
    git apply --whitespace=nowarn $pp
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "failed to apply $p" }
}

# --- compile ----------------------------------------------------------------
$files = @("minisat/core/Main.cc", "minisat/core/Solver.cc",
           "minisat/utils/Options.cc", "minisat/utils/System.cc")
$name  = if ($Stock) { "minisat-stock.exe" } else { "minisat-plain.exe" }
$out   = Join-Path $bin $name

# -static: the exe must run on machines without the MSYS2 runtime on PATH.
$gccArgs = @("-std=c++98", "-O2", "-fpermissive", "-static",
             "-static-libgcc", "-static-libstdc++",
             "-D__STDC_LIMIT_MACROS", "-D__STDC_CONSTANT_MACROS", "-I.")
$gccArgs += $files
$gccArgs += @("-o", $out, "-lz")
& $Gxx @gccArgs
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { throw "compilation failed" }
Write-Host "built: $out"
