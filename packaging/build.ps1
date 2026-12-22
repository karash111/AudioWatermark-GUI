$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
function Invoke-CheckedPython {
    python @args
    if ($LASTEXITCODE -ne 0) { throw "Python failed: $args" }
}
Invoke-CheckedPython -m pip install -r requirements.txt pyinstaller==6.22.3 zstandard==0.25.0
Copy-Item -LiteralPath payload/bin -Destination bin -Recurse
foreach ($name in 'audiowmark.exe','ffmpeg.exe','cygwin1.dll') {
    if (!(Test-Path -LiteralPath "bin/$name")) { throw "Missing $name" }
}
& .\bin\audiowmark.exe --version
if ($LASTEXITCODE) { throw 'Cannot run the bundled watermark engine' }
& .\bin\ffmpeg.exe -version
if ($LASTEXITCODE) { throw 'Cannot run the bundled converter' }
Invoke-CheckedPython -m unittest -v test_watermark
Invoke-CheckedPython -m PyInstaller --log-level WARN --clean --noconfirm AudioWatermark.spec
Invoke-CheckedPython packaging/stage.py
Invoke-CheckedPython -m PyInstaller --log-level WARN --clean --noconfirm 音频水印工具_安装程序.spec
$exe = (Resolve-Path dist/AudioWatermark-4.1.1-win64-setup.exe).Path
$test = Start-Process -FilePath $exe -ArgumentList '--verify-bundle' -PassThru -WindowStyle Hidden
if (!$test.WaitForExit(300000)) { throw 'Bundle verification timed out' }
if ($test.ExitCode -ne 0) { throw "Installer self-test failed: $($test.ExitCode)" }
New-Item -ItemType Directory -Path release | Out-Null
Copy-Item -LiteralPath $exe -Destination release
Copy-Item -LiteralPath dist/AudioWatermark-4.1.1-sources.zip -Destination release
Compress-Archive -Path payload/bin,dist/AudioWatermark/licenses,THIRD_PARTY.md,LICENSE -DestinationPath release/AudioWatermark-4.1.1-tools.zip
$hashes = Get-ChildItem release -File | ForEach-Object {
    (Get-FileHash $_.FullName).Hash.ToLower() + "  " + $_.Name
}
$hashes | Set-Content -Encoding ascii release/SHA256SUMS
Get-ChildItem release
