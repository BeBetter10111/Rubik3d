# Builds dist\Rubik3D and dist\Rubik3D-<version>-win64.zip. Needs Python 3.13 (64-bit).
# -SkipSmokeTest: for machines where Smart App Control blocks the unsigned exe. The zip is
# then untested: run "Rubik3D.exe --smoke-test out.png" on another machine before sharing it.
param([switch]$SkipSmokeTest)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Invoke-Checked([string]$What, [scriptblock]$Command) {
    Write-Host "== $What"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$What failed with exit code $LASTEXITCODE" }
}

# A clean environment keeps unrelated packages out of the app.
$venv = Join-Path $PSScriptRoot '.venv-build'
$python = Join-Path $venv 'Scripts\python.exe'
Invoke-Checked 'Create virtual environment' { py -3.13 -m venv --clear $venv }
Invoke-Checked 'Install dependencies' { & $python -m pip install --quiet --disable-pip-version-check -e '.[dev]' }

Write-Host '== Run tests (independent groups in parallel)'
$logs = New-Item -ItemType Directory -Force 'build\test-logs'
$groups = @('group0', 'group1', 'group2', 'group3', 'not group')
$runs = foreach ($group in $groups) {
    $log = Join-Path $logs.FullName ($group.Replace(' ', '-') + '.log')
    $process = Start-Process $python -ArgumentList "-m pytest -q -p no:cacheprovider -k `"$group`"" `
        -NoNewWindow -PassThru -RedirectStandardOutput $log
    $null = $process.Handle  # keeps ExitCode readable after the process ends
    [pscustomobject]@{ Process = $process; Log = $log }
}
$failed = $false
foreach ($run in $runs) {
    $run.Process.WaitForExit()
    Get-Content $run.Log -Tail 1
    if ($run.Process.ExitCode -ne 0) { Get-Content $run.Log; $failed = $true }
}
if ($failed) { throw 'Tests failed' }

Invoke-Checked 'Build' { & $python -m PyInstaller --noconfirm --clean --log-level WARN rubik3d.spec }

if ($SkipSmokeTest) {
    Write-Warning 'Smoke test skipped: this build has NOT been verified.'
} else {
    Write-Host '== Smoke test'
    $image = Join-Path $PSScriptRoot 'build\smoke.png'
    Remove-Item $image -ErrorAction SilentlyContinue
    try {
        $smoke = Start-Process 'dist\Rubik3D\Rubik3D.exe' -ArgumentList "--smoke-test `"$image`"" -PassThru -Wait
    } catch {
        throw "Cannot start Rubik3D.exe: $($_.Exception.Message) If Smart App Control blocks it, test on another machine or sign the exe; -SkipSmokeTest builds an untested zip."
    }
    if ($smoke.ExitCode -ne 0 -or -not (Test-Path $image)) {
        throw "Smoke test failed with exit code $($smoke.ExitCode); see build\smoke.error.txt"
    }
}

$version = & $python -c 'import rubik3d; print(rubik3d.__version__)'
Copy-Item README.md, LICENSE 'dist\Rubik3D'
$zip = "dist\Rubik3D-$version-win64.zip"
Write-Host '== Zip'
Remove-Item $zip -ErrorAction SilentlyContinue
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory(
    (Join-Path $PSScriptRoot 'dist\Rubik3D'), (Join-Path $PSScriptRoot $zip), 'Optimal', $true)
$size = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "Done: $zip ($size MB)"
