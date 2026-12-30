# Builds dist\NRVL-MID-<version>-windows-x64-setup.exe. Run on Windows. Needs: .venv and Inno Setup 6.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
$root = "$PWD"
$py = "$root\.venv\Scripts\python.exe"
$env:PYINSTALLER_CONFIG_DIR = "$root\build\pyinstaller"
function Check { if ($LASTEXITCODE) { throw "last command failed ($LASTEXITCODE)" } }

$version = & $py -c "import nrvl_mid; print(nrvl_mid.__version__)"; Check
& $py scripts\notices.py; Check
New-Item -ItemType Directory -Force build | Out-Null
& $py -c "from PIL import Image; Image.open('assets/icon.png').save('build/icon.ico')"; Check
& $py -m PyInstaller --noconfirm --windowed --name "NRVL MID" --icon "$root\build\icon.ico" `
  --add-data "$root\nrvl_mid\ui:nrvl_mid/ui" --add-data "$root\nrvl_mid\THIRD_PARTY_NOTICES.txt:nrvl_mid" `
  --collect-data magika --collect-all winrt --hidden-import _pywhispercpp --exclude-module PIL.ImageMath --exclude-module PIL._imagingmath --specpath build --distpath dist --workpath build run.py; Check

# Convert one file of each main format with the packaged app. It has no console, so only the exit code counts.
$tmp = Join-Path ([IO.Path]::GetTempPath()) "nrvl-mid-selftest"
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory $tmp | Out-Null
& $py -c "import sys, pathlib; sys.path.insert(0, 'tests'); import test_core as t; d = pathlib.Path(sys.argv[1]); t.docx(d/'a.docx'); t.pdf(d/'b.pdf'); t.xlsx(d/'c.xlsx'); t.slides(d/'d.pptx'); (d/'e.html').write_text('<p>hi</p>')" $tmp; Check
$files = "a.docx", "b.pdf", "c.xlsx", "d.pptx", "e.html" | ForEach-Object { "`"$tmp\$_`"" }
$run = Start-Process "dist\NRVL MID\NRVL MID.exe" -ArgumentList (@("--selftest", "`"$tmp`"") + $files) -Wait -PassThru
if ($run.ExitCode) { throw "self-test failed" }
Remove-Item $tmp -Recurse -Force

$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 not found. Install it: winget install JRSoftware.InnoSetup" }
& $iscc "/DAppVersion=$version" installer\nrvl-mid.iss; Check
Write-Host "Built dist\NRVL-MID-$version-windows-x64-setup.exe"
