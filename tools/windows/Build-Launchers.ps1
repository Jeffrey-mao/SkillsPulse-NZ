$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $csc)) { throw 'Windows .NET Framework x64 C# compiler is required to build the native launchers.' }
$src = Join-Path $here 'Launcher.cs'
$icon = Join-Path $here 'SkillsPulse.ico'
$manifest = Join-Path $here 'app.manifest'
foreach ($build in @(@{Name='SkillsPulse.exe';Define='STARTER'},@{Name='Stop SkillsPulse.exe';Define='STOPPER'},@{Name='SkillsPulse AI.exe';Define='AI'},@{Name='SkillsPulse Maintenance.exe';Define='MAINTENANCE'})) {
    $out = Join-Path $root $build.Name
    if (Test-Path -LiteralPath $out) { throw "Refusing to overwrite existing launcher: $out" }
    & $csc /nologo /codepage:65001 /target:winexe /platform:x64 /optimize+ /reference:System.Windows.Forms.dll "/define:$($build.Define)" "/win32icon:$icon" "/win32manifest:$manifest" "/out:$out" $src
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $out)) { throw "Compile failed for $($build.Name)" }
    Get-FileHash -Algorithm SHA256 -LiteralPath $out
}
