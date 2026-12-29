param([string]$Mode = 'start')
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path -Parent $PSScriptRoot
$Run = Join-Path $Root '.runtime'
$UvVersion = '0.14.0'
$UvHash = '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'
$PythonVersion = '3.12.16'
$Level = if ($Mode -eq 'start') { 'app' } else { 'full' }

function Stop-WithProblem($Text) {
    Write-Host "`nPROBLEM: $Text" -ForegroundColor Red
    Write-Host 'Nothing is damaged. Fix the problem and open the same file again. It continues where it stopped.'
    exit 1
}
function Find-Python {
    $Exe = Join-Path $Run 'python\python.exe'
    if (Test-Path -LiteralPath $Exe) { $Exe }
}
function Invoke-Uv($What, [string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    & $script:Uv @Arguments
    if ($LASTEXITCODE -ne 0) { Stop-WithProblem "$What did not finish. Check the internet connection and that there is at least 2 GB of free space." }
}

trap { Stop-WithProblem $_.Exception.Message }

$LongPaths = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -ErrorAction SilentlyContinue).LongPathsEnabled
if ($LongPaths -ne 1 -and $Root.Length -gt 95) { Stop-WithProblem "The folder path is too long for Windows ($($Root.Length) characters, the limit is 95). Move the project folder to a shorter place, such as Documents." }
$Lock = New-Object System.Threading.Mutex($false, ('Local\DroughtZones' + [Math]::Abs([long]$Root.ToLower().GetHashCode())))
$Mine = $false
try { $Mine = $Lock.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $Mine = $true }
if (-not $Mine) { Stop-WithProblem 'Setup is already running in another window. Wait for it to finish.' }

$List = Join-Path $PSScriptRoot "requirements-$Level.txt"
$Marker = Join-Path $Run "ready-$Level.txt"
$Want = "$PythonVersion " + (Get-FileHash -LiteralPath $List -Algorithm SHA256).Hash
$Python = Find-Python
$Ready = $Python -and (Test-Path -LiteralPath $Marker) -and ((Get-Content -LiteralPath $Marker -Raw).Trim() -eq $Want)

if (-not $Ready) {
    Write-Host 'First-time setup. This needs the internet and takes a few minutes. Please keep this window open.'
    try {
        New-Item -ItemType Directory -Force -Path $Run | Out-Null
        $env:UV_CACHE_DIR = Join-Path $Run 'cache'
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $Run 'py'
        $env:UV_PYTHON_INSTALL_BIN = '0'
        $env:UV_PYTHON_INSTALL_REGISTRY = '0'
        $env:UV_PYTHON_PREFERENCE = 'only-managed'
        $env:UV_LINK_MODE = 'copy'
        $env:UV_NO_CONFIG = '1'
        $Uv = Join-Path $Run "uv-$UvVersion\uv.exe"
        if (-not (Test-Path -LiteralPath $Uv)) {
            Write-Host 'Step 1 of 3: getting the installer'
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $Zip = Join-Path $Run 'uv.zip'
            try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 120 -Uri "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip" -OutFile $Zip }
            catch { Stop-WithProblem 'The download did not work. Check the internet connection.' }
            if ((Get-FileHash -LiteralPath $Zip -Algorithm SHA256).Hash -ne $UvHash) { Remove-Item -LiteralPath $Zip; Stop-WithProblem 'The downloaded installer was incomplete.' }
            $Part = Join-Path $Run 'uv-part'
            if (Test-Path -LiteralPath $Part) { Remove-Item -LiteralPath $Part -Recurse -Force }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            [IO.Compression.ZipFile]::ExtractToDirectory($Zip, $Part)
            Rename-Item -LiteralPath $Part -NewName "uv-$UvVersion"
            Remove-Item -LiteralPath $Zip
        }
        Write-Host 'Step 2 of 3: installing Python inside this folder'
        if (-not $Python) {
            $Name = "cpython-$PythonVersion-windows-x86_64-none"
            Invoke-Uv 'Installing Python' @('python', 'install', $Name)
            # A short folder name keeps file paths within the Windows limit
            Move-Item -LiteralPath (Join-Path $Run "py\$Name") -Destination (Join-Path $Run 'python')
            cmd /c rmdir /s /q "$(Join-Path $Run 'py')"
        }
        $Python = Find-Python
        if (-not $Python) { Stop-WithProblem 'Python could not be installed.' }
        Write-Host 'Step 3 of 3: installing the required packages'
        Invoke-Uv 'Installing the packages' @('pip', 'install', '--python', $Python, '--system', '--break-system-packages', '--only-binary', ':all:', '-r', $List)
        Set-Content -LiteralPath $Marker -Value $Want -Encoding ASCII
        Remove-Item -LiteralPath (Join-Path $Run 'cache') -Recurse -Force -ErrorAction SilentlyContinue
        Write-Host 'Setup finished.'
    }
    catch { Stop-WithProblem $_.Exception.Message }
}
$Lock.ReleaseMutex()
$env:PYTHONUTF8 = '1'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONPATH = ''
if ($Mode -eq 'hourly') { Set-Location -LiteralPath (Join-Path $Root '5_code'); & $Python run_pipeline.py download --source hourly }
else { & $Python (Join-Path $PSScriptRoot 'launch.py') $Mode }
exit $LASTEXITCODE
