param (
    [Parameter(Mandatory = $false)]
    [switch]$Dev
)

####################################################################

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Restart-Elevated {
    param ([switch]$Dev)

    if (-not $PSCommandPath) {
        Write-Output "Cannot elevate automatically. Reopen PowerShell as administrator and run .\build.ps1 again."
        exit 1
    }
    $arguments = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-File", "`"$PSCommandPath`"")
    if ($Dev) {
        $arguments += "-Dev"
    }
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList $arguments
    Write-Output "Build continues in the elevated window, see its output."
    exit 0
}

function Stop-LOLauncherProcesses {
    # A previous build may still be running from the tray and locks files under dist.
    $processes = @(Get-Process -Name "LOLauncher" -ErrorAction SilentlyContinue)
    if ($processes.Count -eq 0) {
        return
    }
    foreach ($process in $processes) {
        Write-Output "Stopping running LOLauncher.exe (PID $($process.Id))..."
        try {
            Stop-Process -Id $process.Id -Force -ErrorAction Stop
        } catch {
            Write-Output "  Failed to stop PID $($process.Id): $($_.Exception.Message)"
        }
    }
    # File handles are released slightly after the process exits.
    Start-Sleep -Milliseconds 500
}

function Remove-Folders {
    param (
        [Parameter(Mandatory=$true)]
        [string[]]$Paths,
        [int]$Attempts = 5
    )

    foreach ($Path in $Paths) {
        if (-not (Test-Path $Path)) {
            Write-Output "Skipping $Path as it does not exist."
            continue
        }
        Write-Output "Removing $Path..."
        for ($attempt = 1; $attempt -le $Attempts; $attempt++) {
            try {
                Remove-Item -Path $Path -Recurse -Force -ErrorAction Stop
                break
            } catch {
                if ($attempt -eq $Attempts) {
                    throw "Failed to remove ${Path}: $($_.Exception.Message)"
                }
                Write-Output "  Retry $attempt/$Attempts after error: $($_.Exception.Message)"
                Start-Sleep -Milliseconds (300 * $attempt)
            }
        }
    }
}

function Invoke-Native {
    param (
        [Parameter(Mandatory=$true)][string]$Description,
        [Parameter(Mandatory=$true)][scriptblock]$Command
    )

    # Native tools (uv, pyinstaller) print progress to stderr. With $ErrorActionPreference = "Stop"
    # PowerShell would treat that as a terminating error once output is redirected, so rely on the
    # exit code instead of the error stream.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Command
        $exitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    if ($exitCode -ne 0) {
        throw "$Description failed with exit code $exitCode"
    }
}

####################################################################

Write-Output "Building LOLauncher..."
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv is not installed or not on PATH, see https://docs.astral.sh/uv/"
}

Write-Output "Cleaning Up..."
Stop-LOLauncherProcesses
try {
    Remove-Folders -Paths @(".\dist", ".\build")
} catch {
    if (Test-Administrator) {
        throw
    }
    # Leftovers owned by an elevated process cannot be removed without elevation.
    Write-Output "Cleanup failed: $($_.Exception.Message)"
    Write-Output "Restarting the build script as administrator..."
    Restart-Elevated -Dev:$Dev
    Restart-Elevated -Dev:$Dev
}

Write-Output "Syncing Dependencies..."
Invoke-Native "uv sync" { uv sync --locked --python 3.11 --group dev }

Write-Output "Building Executable..."

$InstallerArgsDebug = @(
    "--noconsole",
    "--add-data",
    ".\src\assets\*.png;.\assets",
    "--add-data",
    ".\src\assets\*.ico;.\assets",
#    "--add-data",
#    ".\src\assets\*.pdf;.\assets",
    "--collect-data",
    "sv_ttk",
    "--hidden-import",
    "mouse",
    "--paths",
    ".\src",
    "--clean",
    "--icon",
    ".\src\assets\icon.ico",
    "--name",
    "LOLauncher",
    ".\src\main.py"
)

$InstallerArgs = $InstallerArgsDebug + @(
    "--log-level",
    "WARN",
    "--onefile",
    "--uac-admin"
)

if ($Dev)
{
    Invoke-Native "pyinstaller" { uv run --locked --group dev pyinstaller @InstallerArgsDebug }
}
else
{
    Invoke-Native "pyinstaller" { uv run --locked --group dev pyinstaller @InstallerArgs }
}

if ($Dev)
{
    Write-Output "Debug mode enabled, skipping compression..."
    & .\dist\LOLauncher\LOLauncher.exe
}
else
{
    Write-Output "Creating Version File..."
    Invoke-Native "create-version-file" { uv run --locked --group dev create-version-file metadata.yml --outfile file_version_info.txt }

    Write-Output "Setting Version..."
    Invoke-Native "pyi-set_version" { uv run --locked --group dev pyi-set_version .\file_version_info.txt .\dist\LOLauncher.exe }

    Write-Output "Compressing Files..."
    Compress-Archive -Path .\dist\LOLauncher.exe -DestinationPath .\dist\LOLauncher.zip
}

Write-Output "Done!"
