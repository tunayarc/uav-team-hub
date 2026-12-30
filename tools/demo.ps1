<#
.SYNOPSIS
Shows the site from a copy of the data. Guide: docs/DEMO.md

.DESCRIPTION
Restores a fresh backup into a temporary folder and runs the site from there. Your .env,
database and uploads are only read. Real passwords do not work in the copy; four demo
accounts do. Stop it with Ctrl+C; the folder is then deleted.

.EXAMPLE
.\tools\demo.ps1               # with the Windows hotspot on: laptop and phones
.\tools\demo.ps1 -LaptopOnly   # this laptop only, no questions
.\tools\demo.ps1 -Clean        # after a crash or a closed window: remove everything
#>
# Plain ASCII, and no syntax newer than Windows PowerShell 5.1.
[CmdletBinding()]
param(
    [string]$Address = '192.168.137.1',  # the laptop, on Windows' own hotspot
    [ValidateRange(1024, 65535)][int]$Port = 8000,
    [switch]$LaptopOnly,
    [switch]$Clean,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
trap { Write-Host "$_" -ForegroundColor Red; exit 1 }  # one plain line, after the clean-up below
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Temp = [IO.Path]::GetTempPath()
$Prefix = 'uav-demo-'
$Marker = 'uav-demo.marker'
$Rule = 'UavHubDemo'
# Not 127.0.0.1: the real site's sign-in cookie belongs to that address.
$Loopback = '127.0.0.2'

# --- what an earlier run left -----------------------------------------------------------

function Get-DemoFolder {
    Get-ChildItem -LiteralPath $Temp -Directory -Filter "$Prefix*" | Where-Object {
        -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
        (Test-Path -LiteralPath (Join-Path $_.FullName $Marker))
    }
}

function Save-Process([string]$Folder, [string]$Name, $Process) {
    "$($Process.Id) $($Process.StartTime.ToFileTimeUtc())" |
        Set-Content -LiteralPath (Join-Path $Folder "$Name.pid") -Encoding ASCII
}

function Get-SavedProcess([string]$Folder, [string]$Name) {
    # The start time too: Windows gives a number to another program later.
    $file = Join-Path $Folder "$Name.pid"
    if (-not (Test-Path -LiteralPath $file)) { return }
    $id, $started = (Get-Content -LiteralPath $file -TotalCount 1) -split ' '
    $found = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($found -and "$($found.StartTime.ToFileTimeUtc())" -eq $started) { $found }
}

function Remove-Demo([string]$Folder) {
    $server = Get-SavedProcess $Folder 'server'
    if ($server) {
        Stop-Process -InputObject $server -Force -ErrorAction SilentlyContinue
        [void]$server.WaitForExit(5000)
    }
    # The marker goes last: a folder that could only be deleted in part is still found.
    foreach ($try in 1..20) {
        Get-ChildItem -LiteralPath $Folder -Force -ErrorAction SilentlyContinue |
            Where-Object Name -ne $Marker |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        if (@(Get-ChildItem -LiteralPath $Folder -Force).Count -le 1) {
            Remove-Item -LiteralPath $Folder -Recurse -Force
            return
        }
        Start-Sleep -Milliseconds 250  # Windows frees the files a moment after the program ends
    }
    throw "Could not delete $Folder. Close the programs that use it, then run: .\tools\demo.ps1 -Clean"
}

# --- the firewall: the only step with administrator rights --------------------------------

function Test-Rule { [bool](Get-NetFirewallRule -Name $Rule -ErrorAction SilentlyContinue) }

function Start-Elevated([string]$Code) {
    # True when Windows' question was answered with Yes.
    $shell = (Get-Process -Id $PID).Path
    $bytes = [Text.Encoding]::Unicode.GetBytes($Code)
    try {
        Start-Process $shell -Verb RunAs -WindowStyle Hidden -ArgumentList @(
            '-NoProfile', '-NonInteractive', '-EncodedCommand', [Convert]::ToBase64String($bytes))
        return $true
    } catch { return $false }
}

function Wait-Rule([bool]$Present) {
    foreach ($try in 1..40) {
        if ((Test-Rule) -eq $Present) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Open-Firewall([string]$Folder) {
    # The program that listens is the interpreter behind the one in .venv.
    $program = (& $Python -c 'import sys; print(sys._base_executable)').Trim()
    $network = $Address -replace '\.\d+$', '.0/24'
    Write-Host ''
    Write-Host 'Phones need one opening in the Windows firewall. With your permission I will:'
    Write-Host "  - allow connections to $Address, port $Port, only from the hotspot ($network)"
    Write-Host '  - remove that rule by itself when the demo ends'
    Write-Host 'Windows will ask for administrator rights, for this step only.'
    Write-Host 'If you say no, the demo runs on this laptop alone.'
    if ((Read-Host 'Go on? (y/n)') -notmatch '^\s*y') { return $false }
    $quoted = $program -replace "'", "''"
    $file = (Join-Path $Folder $Marker) -replace "'", "''"
    $code = @"
`$ErrorActionPreference = 'Stop'
`$demo = Get-Process -Id $PID
Remove-NetFirewallRule -Name '$Rule' -ErrorAction SilentlyContinue
New-NetFirewallRule -Name '$Rule' -DisplayName 'UAV Team Hub demo (temporary)' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress '$Address' -LocalPort $Port -RemoteAddress '$network' -Program '$quoted'
try { while (-not `$demo.HasExited -and (Test-Path -LiteralPath '$file')) { Start-Sleep -Seconds 1 } }
finally { Remove-NetFirewallRule -Name '$Rule' }
"@
    if (-not (Start-Elevated $code)) { return $false }
    if (-not (Wait-Rule $true)) { return $false }
    $blocked = Get-NetFirewallApplicationFilter -Program $program -ErrorAction SilentlyContinue |
        Get-NetFirewallRule |
        Where-Object { $_.Action -eq 'Block' -and $_.Enabled -eq 'True' -and $_.Direction -eq 'Inbound' }
    if ($blocked) {
        Write-Warning "An older rule blocks Python, and a block always wins: '$($blocked[0].DisplayName)'. Remove it in 'Windows Defender Firewall with Advanced Security', Inbound Rules."
    }
    return $true
}

# --- -Clean -------------------------------------------------------------------------------

function Invoke-Clean {
    foreach ($folder in @(Get-DemoFolder)) {
        Remove-Demo $folder.FullName
        Write-Host "Removed $($folder.FullName)"
    }
    if (Test-Rule) { [void](Wait-Rule $false) }  # its own helper removes it within a second
    if (Test-Rule) {
        Write-Host 'The firewall rule of the demo is still there. Windows will ask for'
        Write-Host 'administrator rights, only to remove it.'
        if (Start-Elevated "Remove-NetFirewallRule -Name '$Rule'") { [void](Wait-Rule $false) }
    }
    $left = @(Get-DemoFolder | ForEach-Object FullName)
    if (Test-Rule) { $left += "the firewall rule $Rule" }
    if ($left) {
        Write-Host "STILL THERE: $($left -join ', ')"
        exit 1
    }
    Write-Host 'Nothing is left of the demo: no folder, no running site, no firewall rule.'
}

if ($Clean) { Invoke-Clean; return }

# --- start --------------------------------------------------------------------------------

function Test-Bind([string]$At) {
    # 'free', 'busy', or 'absent' when this laptop does not have the address.
    $listener = New-Object Net.Sockets.TcpListener ([Net.IPAddress]::Parse($At)), $Port
    $listener.ExclusiveAddressUse = $true
    try { $listener.Start(); $listener.Stop(); return 'free' }
    catch {
        $socket = $_.Exception.GetBaseException()
        if ($socket.SocketErrorCode -eq 'AddressNotAvailable') { return 'absent' }
        return 'busy'
    }
}

function Invoke-Manage {
    # Quiet unless it fails.
    $ErrorActionPreference = 'Continue'
    $out = & $Python (Join-Path $Root 'manage.py') @args 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { throw "manage.py $($args[0]) failed:`n$($out -join "`n")" }
    $out
}

if (-not (Test-Path -LiteralPath $Python)) { throw "There is no $Python. Set the project up first (README.md)." }
if ($Address -notmatch '^(192\.168|10\.\d{1,3}|172\.(1[6-9]|2\d|3[01])|127\.0)\.\d{1,3}\.\d{1,3}$' -or
    -not ($Address -as [Net.IPAddress])) {
    throw "$Address is not a private IPv4 address."
}
foreach ($old in @(Get-DemoFolder)) {
    if (Get-SavedProcess $old.FullName 'script') {
        throw 'A demo is running already. Stop it with Ctrl+C in its window, or run: .\tools\demo.ps1 -Clean'
    }
    Write-Host 'Cleaning up after an earlier demo that did not end properly.'
    Remove-Demo $old.FullName
}

$phones = -not $LaptopOnly
if ($phones -and (Test-Bind $Address) -eq 'absent') {
    Write-Host "This laptop does not have the address $Address, so the hotspot is off."
    Write-Host 'The demo runs on this laptop alone. For phones: Ctrl+C, turn the hotspot on, start again.'
    $phones = $false
}

$Folder = Join-Path $Temp ($Prefix + [Guid]::NewGuid().ToString('N').Substring(0, 8))
$secretBytes = New-Object byte[] 48
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
$random.GetBytes($secretBytes)
$saved = @{}
function Set-Setting([string]$Name, [string]$Value) {
    # For this process and the programs it starts. .env never overrides these.
    if (-not $saved.ContainsKey($Name)) { $saved[$Name] = [Environment]::GetEnvironmentVariable($Name) }
    [Environment]::SetEnvironmentVariable($Name, $Value)
}

$server = $null
Push-Location $Root
try {
    [void](New-Item -ItemType Directory -Path $Folder)
    [void](New-Item -ItemType File -Path (Join-Path $Folder $Marker))
    Save-Process $Folder 'script' (Get-Process -Id $PID)

    if ($phones -and $Address -notlike '127.*') { $phones = Open-Firewall $Folder }
    $at = $Loopback
    if ($phones) { $at = $Address } elseif (-not $LaptopOnly) { Write-Host 'Phones: no. This laptop: yes.' }
    if ((Test-Bind $at) -ne 'free') { throw "Port $Port is in use. Try: .\tools\demo.ps1 -Port 8010" }

    Write-Host 'Copying the data...'
    Set-Setting 'PYTHONUTF8' '1'
    Set-Setting 'SITE_ENV' 'local'
    [void](Invoke-Manage backup --to (Join-Path $Folder 'backup'))  # the last look at the real data
    $archive = Get-ChildItem -LiteralPath (Join-Path $Folder 'backup') -Filter '*.zip'
    $site = Join-Path $Folder 'site'
    [void](Invoke-Manage restore_backup $archive.FullName --to $site)
    Remove-Item -LiteralPath (Join-Path $Folder 'backup') -Recurse -Force

    [void](New-Item -ItemType Directory -Path (Join-Path $Folder 'var'))
    Set-Setting 'DATABASE_URL' ('sqlite:///' + ((Join-Path $site 'db.sqlite3') -replace '\\', '/'))
    Set-Setting 'MEDIA_ROOT' (Join-Path $site 'media')
    Set-Setting 'VAR_DIR' (Join-Path $Folder 'var')
    Set-Setting 'BACKUP_DIR' (Join-Path $Folder 'var\backups')
    Set-Setting 'SECRET_KEY' ([Convert]::ToBase64String($secretBytes))
    Set-Setting 'DEBUG' 'False'
    Set-Setting 'ALLOWED_HOSTS' $at
    Set-Setting 'ACCOUNT_DEFAULT_HTTP_PROTOCOL' 'http'
    Set-Setting 'EMAIL_BACKEND' 'django.core.mail.backends.console.EmailBackend'
    Set-Setting 'GOOGLE_CLIENT_ID' ''
    Set-Setting 'GOOGLE_CLIENT_SECRET' ''
    [void](Invoke-Manage migrate)
    [void](Invoke-Manage createcachetable)
    $logins = Invoke-Manage prepare_demo $Folder

    # --insecure only means: serve the style sheets although DEBUG is off.
    $server = Start-Process -FilePath $Python -NoNewWindow -PassThru -ArgumentList @(
        'manage.py', 'runserver', "${at}:$Port", '--noreload', '--insecure') `
        -RedirectStandardOutput (Join-Path $Folder 'mail.log') `
        -RedirectStandardError (Join-Path $Folder 'site.log')
    [void]$server.Handle  # keeps the exit code readable
    Save-Process $Folder 'server' $server

    $url = "http://${at}:$Port/"
    $up = $false
    foreach ($try in 1..60) {
        if ($server.HasExited) { break }
        try {
            [void](Invoke-WebRequest -Uri "${url}accounts/login/" -UseBasicParsing -TimeoutSec 5)
            $up = $true
            break
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $up) {
        throw "The site did not start:`n$((Get-Content -LiteralPath (Join-Path $Folder 'site.log') -Tail 15) -join "`n")"
    }
    Write-Host ''
    Write-Host "The demo is ready: $url" -ForegroundColor Green
    if ($phones) { Write-Host 'Phones: join the hotspot, then type that address, with http://' }
    Write-Host ''
    $logins | ForEach-Object { Write-Host "  $_" }
    Write-Host ''
    Write-Host 'The first account is yours. Real passwords do not work here: do not type one.'
    Write-Host 'Stop with Ctrl+C. Then run .\tools\demo.ps1 -Clean to see that nothing is left.'
    if (-not $NoBrowser) { Start-Process $url }
    while (-not $server.HasExited) { Start-Sleep -Milliseconds 500 }
    Write-Host "The site stopped by itself:`n$((Get-Content -LiteralPath (Join-Path $Folder 'site.log') -Tail 15) -join "`n")"
} finally {
    foreach ($name in @($saved.Keys)) {
        # Not SetEnvironmentVariable with $null: PowerShell passes '', and PowerShell 7 then
        # keeps an empty variable, which would win over .env.
        if ($null -eq $saved[$name]) { Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue }
        else { [Environment]::SetEnvironmentVariable($name, $saved[$name]) }
    }
    Pop-Location
    if (Test-Path -LiteralPath $Folder) {
        Remove-Demo $Folder
        Write-Host 'The demo has ended. Its copy of the data is deleted.'
    }
}
