$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    Invoke-Checked 'py' @('-3.12','-m','venv','.venv')
}
$Python = (Resolve-Path '.venv\Scripts\python.exe').Path
Invoke-Checked $Python @('-m','pip','install','-r','requirements-build.txt')
Invoke-Checked $Python @('-m','pip','check')
Invoke-Checked $Python @('-m','pytest','-q')
Invoke-Checked $Python @('-m','PyInstaller','--noconfirm','--distpath','dist/1.0.0','--workpath','build/1.0.0','packaging/windows.spec')
$Output = 'dist\1.0.0\DataFlow'
if (-not (Test-Path "$Output\DataFlow.exe")) { throw 'Executable not found' }
if (Get-ChildItem -LiteralPath $Output -Recurse -Filter '*virtualkeyboard*') { throw 'Unexpected Qt Virtual Keyboard component' }
Copy-Item demo "$Output\demo" -Recurse -Force
Copy-Item docs "$Output\docs" -Recurse -Force
Copy-Item DEPENDENCIES.md "$Output\DEPENDENCIES.md" -Force
Copy-Item LICENSE "$Output\LICENSE" -Force
Invoke-Checked $Python @('packaging/collect_notices.py', $Output)
Write-Host 'Local validation build: dist\1.0.0\DataFlow\DataFlow.exe'
Write-Host 'Keep the entire folder together. Do not distribute before license review.'
