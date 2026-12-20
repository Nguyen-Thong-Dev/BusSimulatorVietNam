param(
    [string]$ProjectPath = "",
    [string[]]$GodotArgs = @(),
    [int]$TimeoutSec = 45
)

if ([string]::IsNullOrWhiteSpace($ProjectPath)) {
    $ProjectPath = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
}

$cleanArgs = @($GodotArgs | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
if ($cleanArgs.Count -eq 0) {
    [Console]::Error.WriteLine("[GUARD FAIL] Missing -GodotArgs. Refusing to prompt interactively on stdin.")
    [Console]::Error.WriteLine("Example: & 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 90 -GodotArgs @('--headless','--audio-driver','Dummy','--script','res://tests/audit/test_wave0_studio_boot.gd')")
    exit 2
}

if ($TimeoutSec -le 0) {
    [Console]::Error.WriteLine("[GUARD FAIL] -TimeoutSec must be a positive integer (got $TimeoutSec).")
    exit 2
}

$godot = "C:\Tools\Godot\Godot_v4.7.2-stable_win64_console.exe"
if (-not (Test-Path $godot)) {
    [Console]::Error.WriteLine("[GUARD FAIL] Godot binary not found at: $godot")
    exit 2
}

if (-not (Test-Path $ProjectPath)) {
    [Console]::Error.WriteLine("[GUARD FAIL] ProjectPath does not exist: $ProjectPath")
    exit 2
}

$isVersionOnly = ($cleanArgs.Count -eq 1 -and $cleanArgs[0] -eq "--version")
if ($isVersionOnly) {
    $argList = $cleanArgs
} else {
    $argList = @("--path", $ProjectPath) + $cleanArgs
}

$tmpOut = [System.IO.Path]::GetTempFileName()
$tmpErr = [System.IO.Path]::GetTempFileName()

try {
    $proc = Start-Process -FilePath $godot -ArgumentList $argList -WorkingDirectory $ProjectPath -NoNewWindow -PassThru -RedirectStandardOutput $tmpOut -RedirectStandardError $tmpErr
    $null = $proc.Handle
    $exited = $proc.WaitForExit($TimeoutSec * 1000)
    if (-not $exited) {
        try { & taskkill /PID $proc.Id /T /F 2>$null | Out-Null } catch {}
        try { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } catch {}
        if (Test-Path $tmpOut) { Get-Content $tmpOut -Raw | Write-Host }
        if (Test-Path $tmpErr) { Get-Content $tmpErr -Raw | Write-Host }
        Write-Host "[GUARD TIMEOUT] Godot exceeded ${TimeoutSec}s and was forcefully terminated!"
        exit 124
    }
    $proc.WaitForExit()
    $code = if ($null -ne $proc.ExitCode) { [int]$proc.ExitCode } else { 1 }
    $o = ""
    $e = ""
    if (Test-Path $tmpOut) {
        $o = Get-Content $tmpOut -Raw
        if ($o) { Write-Host $o.TrimEnd() }
    }
    if (Test-Path $tmpErr) {
        $e = Get-Content $tmpErr -Raw
        if ($e) { Write-Host $e.TrimEnd() }
    }
    if ($null -eq $o) { $o = "" }
    if ($null -eq $e) { $e = "" }
    if ($code -eq 0 -and (
        $e -match "SCRIPT ERROR:" -or
        $e -match "Parse Error:" -or
        $e -match "Failed to load script" -or
        $e -match "CrashHandlerException" -or
        $e -match "Vulkan device was lost" -or
        $e -match "ObjectDB instances were leaked|resources still in use at exit" -or
        $o -match "CrashHandlerException" -or
        $o -match "ObjectDB instances were leaked|resources still in use at exit"
    )) {
        $code = 1
    }
    exit $code
} finally {
    Remove-Item $tmpOut, $tmpErr -Force -ErrorAction SilentlyContinue
}
